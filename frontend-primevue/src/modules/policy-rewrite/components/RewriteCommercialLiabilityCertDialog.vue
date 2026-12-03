<script setup lang="ts">
import { computed, onUnmounted, ref, useId, watch } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import ContactSelector from "@/components/contacts/ContactSelector.vue";
import type { AdditionalInterest } from "@/services/contactsApi";
import { policyRewriteApi } from "@/services/policyRewriteApi";
import {
  policyRewriteDocumentsApi,
  rewriteDocumentDisplayName,
  type RewriteCertificate,
  type RewriteCommercialLiabilityCustomCoverage,
  type RewriteGeneratedDocument,
} from "@/services/policyRewriteDocumentsApi";
import { viewNative } from "@/utils/native";
import {
  documentErrorMessage,
  documentSources,
  savedQuoteSource,
  type DocumentSource,
} from "../services/documentGeneration";

const props = defineProps<{
  modelValue: boolean;
  customerCode: string;
  quoteId: number;
  initialSourceKey?: string | undefined;
  reissueSource?: RewriteCertificate | null | undefined;
}>();
const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  generated: [document: RewriteGeneratedDocument];
}>();

const id = useId();
const sources = ref<DocumentSource[]>([]);
const sourceKey = ref<string | null>(null);
const quoteVersion = ref<number | null>(null);
const loading = ref(false);
const loadError = ref("");
const error = ref("");
const submitting = ref(false);
const opening = ref(false);
const saved = ref<RewriteGeneratedDocument | null>(null);

const certificateHolder = ref<AdditionalInterest | null>(null);
const additionalInsuredSame = ref(false);
const additionalInsured = ref<AdditionalInterest | null>(null);
const descriptionLine1 = ref("");
const descriptionLine2 = ref("");
const cancellationNoticeDays = ref("");
const deliveryEmail = ref("");
const notes = ref("");
const brokerFax = ref("");
const deletedHolderSnapshotName = ref<string | null>(null);
const deletedAdditionalInsuredSnapshotName = ref<string | null>(null);
const supersedePrevious = ref(true);
let activeRunId = 0;
let disposed = false;
onUnmounted(() => {
  disposed = true;
  activeRunId += 1;
});
const showCustomCoverages = ref(false);
const custom1 = ref<{ description: string; deductible: string; limit: string }>({
  description: "",
  deductible: "",
  limit: "",
});
const custom2 = ref<{ description: string; deductible: string; limit: string }>({
  description: "",
  deductible: "",
  limit: "",
});

const source = computed(() => sources.value.find((entry) => entry.key === sourceKey.value));
const ready = computed(
  () =>
    !loading.value &&
    !loadError.value &&
    !submitting.value &&
    !saved.value &&
    Boolean(source.value) &&
    (source.value?.kind !== "quote" || quoteVersion.value !== null),
);

function toAdditionalInterest(
  id: number | null | undefined,
  snapshot: RewriteCertificate["certificate_holder"],
): AdditionalInterest | null {
  if (!id || !snapshot?.name) return null;
  return {
    id,
    name: snapshot.name,
    address1: snapshot.address1 ?? "",
    address2: snapshot.address2 ?? "",
    city: snapshot.city ?? "",
    province: snapshot.province ?? "",
    postal_code: snapshot.postal_code ?? "",
    created_at: null,
  };
}

function resetForm() {
  const src = props.reissueSource;
  if (src) {
    certificateHolder.value = toAdditionalInterest(src.certificate_holder_id, src.certificate_holder);
    deletedHolderSnapshotName.value =
      !src.certificate_holder_id && src.certificate_holder?.name
        ? src.certificate_holder.name
        : null;
    additionalInsuredSame.value = Boolean(src.additional_insured_same_as_holder);
    additionalInsured.value = src.additional_insured_same_as_holder
      ? null
      : toAdditionalInterest(src.additional_insured_id, src.additional_insured);
    deletedAdditionalInsuredSnapshotName.value =
      !src.additional_insured_same_as_holder &&
      !src.additional_insured_id &&
      src.additional_insured?.name
        ? src.additional_insured.name
        : null;
    descriptionLine1.value = src.description_line1 ?? "";
    descriptionLine2.value = src.description_line2 ?? "";
    cancellationNoticeDays.value = src.cancellation_notice_days ?? "";
    deliveryEmail.value = src.delivery_email ?? "";
    notes.value = src.notes ?? "";
    brokerFax.value = src.broker_fax ?? "";
    supersedePrevious.value = true;
    const customs = src.custom_coverages ?? [];
    custom1.value = {
      description: String(customs[0]?.description ?? ""),
      deductible: customs[0]?.deductible != null ? String(customs[0].deductible) : "",
      limit: customs[0]?.limit != null ? String(customs[0].limit) : "",
    };
    custom2.value = {
      description: String(customs[1]?.description ?? ""),
      deductible: customs[1]?.deductible != null ? String(customs[1].deductible) : "",
      limit: customs[1]?.limit != null ? String(customs[1].limit) : "",
    };
    showCustomCoverages.value = customs.length > 0;
    return;
  }
  certificateHolder.value = null;
  deletedHolderSnapshotName.value = null;
  additionalInsuredSame.value = false;
  additionalInsured.value = null;
  deletedAdditionalInsuredSnapshotName.value = null;
  descriptionLine1.value = "";
  descriptionLine2.value = "";
  cancellationNoticeDays.value = "";
  deliveryEmail.value = "";
  notes.value = "";
  brokerFax.value = "";
  supersedePrevious.value = true;
  showCustomCoverages.value = false;
  custom1.value = { description: "", deductible: "", limit: "" };
  custom2.value = { description: "", deductible: "", limit: "" };
}

watch(
  () => [props.modelValue, props.customerCode, props.quoteId] as const,
  async ([visible, customerCode, quoteId], _previous, onCleanup) => {
    let active = true;
    activeRunId += 1;
    onCleanup(() => {
      active = false;
    });
    sources.value = [];
    sourceKey.value = null;
    quoteVersion.value = null;
    saved.value = null;
    loadError.value = "";
    error.value = "";
    resetForm();
    if (!visible) return;
    loading.value = true;
    try {
      const detail = await policyRewriteApi.getRevisions(customerCode, quoteId);
      if (!active) return;
      quoteVersion.value = detail.version;
      sources.value = [
        savedQuoteSource(quoteId, detail.status),
        ...documentSources(detail.revisions, []),
      ];
      sourceKey.value =
        sources.value.find((entry) => entry.key === props.initialSourceKey)?.key ?? "quote";
    } catch (cause) {
      if (active) {
        loadError.value = documentErrorMessage(
          cause,
          "Could not load the saved document sources. Close and reopen to try again.",
        );
      }
    } finally {
      if (active) loading.value = false;
    }
  },
  { immediate: true },
);

function close(visible: boolean) {
  if (!submitting.value && !opening.value) emit("update:modelValue", visible);
}

async function openPdf() {
  if (!saved.value || opening.value) return;
  const runId = activeRunId;
  opening.value = true;
  error.value = "";
  try {
    const document = saved.value;
    const blob = await policyRewriteDocumentsApi.viewDocument(document.id);
    if (disposed || runId !== activeRunId) return;
    await viewNative(rewriteDocumentDisplayName(document.filename), blob);
    if (!disposed && runId === activeRunId) {
      emit("update:modelValue", false);
    }
  } catch (cause) {
    if (!disposed && runId === activeRunId) {
      error.value =
        documentErrorMessage(cause, "Could not open the PDF.") +
        " The document was saved. Use Open PDF to retry without generating another copy.";
    }
  } finally {
    if (!disposed && runId === activeRunId) {
      opening.value = false;
    }
  }
}

function buildCustomCoverages(): RewriteCommercialLiabilityCustomCoverage[] {
  const rows: RewriteCommercialLiabilityCustomCoverage[] = [];
  for (const row of [custom1.value, custom2.value]) {
    const description = row.description.trim();
    const deductible = row.deductible.trim();
    const limit = row.limit.trim();
    if (description || deductible || limit) {
      rows.push({
        description: description || null,
        deductible: deductible || null,
        limit: limit || null,
      });
    }
  }
  return rows;
}

async function generate() {
  const chosen = source.value;
  const holder = certificateHolder.value;
  const version = quoteVersion.value;
  if (!ready.value || !chosen) return;
  if (chosen.kind === "quote" && version === null) return;
  const runId = activeRunId;
  const targetCustomerCode = props.customerCode;
  const targetQuoteId = props.quoteId;
  submitting.value = true;
  error.value = "";
  try {
    const sameAsHolder = Boolean(holder) && additionalInsuredSame.value;
    const base = {
      certificate_holder_id: holder?.id ?? null,
      additional_insured_same_as_holder: sameAsHolder,
      additional_insured_id: sameAsHolder
        ? null
        : (additionalInsured.value?.id ?? null),
      description_line1: descriptionLine1.value.trim() || null,
      description_line2: descriptionLine2.value.trim() || null,
      cancellation_notice_days: cancellationNoticeDays.value.trim() || null,
      custom_coverages: buildCustomCoverages(),
      ...(brokerFax.value.trim() ? { broker_fax: brokerFax.value.trim() } : {}),
      ...(notes.value.trim() ? { notes: notes.value.trim() } : {}),
      ...(deliveryEmail.value.trim() ? { delivery_email: deliveryEmail.value.trim() } : {}),
      ...(props.reissueSource
        ? {
            reissued_from_id: props.reissueSource.id,
            supersede_previous: supersedePrevious.value,
          }
        : {}),
    };
    const result = await policyRewriteDocumentsApi.generateCommercialLiabilityCertificate(
      targetCustomerCode,
      targetQuoteId,
      chosen.kind === "quote"
        ? { ...base, saved_quote: true, version: version! }
        : { ...base, revision_id: chosen.id },
    );
    if (disposed || runId !== activeRunId) return;
    saved.value = result.document;
    emit("generated", result.document);
    await openPdf();
  } catch (cause) {
    if (!disposed && runId === activeRunId) {
      error.value = documentErrorMessage(
        cause,
        "Could not generate the certificate of liability. Check your inputs and try again.",
      );
    }
  } finally {
    if (!disposed && runId === activeRunId) {
      submitting.value = false;
    }
  }
}
</script>

<template>
  <Dialog
    :visible="modelValue"
    header="Certificate of Liability Insurance"
    modal
    :style="{ width: '720px', maxWidth: 'calc(100vw - 2rem)' }"
    :closable="!submitting && !opening"
    :close-on-escape="!submitting && !opening"
    @update:visible="close"
  >
    <div v-if="loading" role="status" aria-label="Loading saved sources" class="space-y-3">
      <Skeleton height="2.5rem" /><Skeleton height="8rem" />
    </div>
    <div v-else class="space-y-4">
      <Message v-if="loadError" severity="error" :closable="false">{{ loadError }}</Message>
      <Message v-else-if="saved" severity="success" :closable="false">
        Your Certificate of Liability Insurance has been saved in Documents.
      </Message>
      <template v-else-if="sources.length">
        <p class="m-0 text-sm text-surface-700">
          Generate a standard flattened Commercial Certificate of Liability Insurance directly from
          this saved policy.
        </p>

        <div>
          <label
            :for="`${id}-source`"
            class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
          >
            Saved source
          </label>
          <Select
            v-model="sourceKey"
            :input-id="`${id}-source`"
            :options="sources"
            option-label="label"
            option-value="key"
            fluid
            :disabled="submitting"
          />
          <Message v-if="source?.reversed" severity="warn" :closable="false" class="mt-2">
            This issued change was reversed. The certificate will use that historical snapshot.
          </Message>
        </div>

        <div>
          <label
            :id="`${id}-holder-label`"
            class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
          >
            1. Certificate Holder (Optional)
          </label>
          <div role="group" :aria-labelledby="`${id}-holder-label`">
            <ContactSelector
              v-model="certificateHolder"
              placeholder="Search certificate holder name (leave blank for general proof)..."
              show-full-address
              :disabled="submitting"
            />
          </div>
          <Message
            v-if="deletedHolderSnapshotName && !certificateHolder"
            severity="warn"
            :closable="false"
            class="mt-2"
          >
            Previous holder "{{ deletedHolderSnapshotName }}" was removed from Additional Interests.
            Re-select or recreate this contact if you want them named on the reissued COI.
          </Message>
        </div>

        <div class="space-y-2 rounded-[2px] border border-surface-200 p-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <label
              :id="`${id}-add-insured-label`"
              class="block text-xs font-semibold uppercase tracking-wider text-surface-500"
            >
              7. Additional Insured (Optional)
            </label>
            <div v-if="certificateHolder" class="flex items-center gap-2">
              <Checkbox
                v-model="additionalInsuredSame"
                binary
                :input-id="`${id}-same-holder`"
                :disabled="submitting"
              />
              <label :for="`${id}-same-holder`" class="text-xs text-surface-700">
                Same as Certificate Holder
              </label>
            </div>
          </div>
          <div
            v-if="!(certificateHolder && additionalInsuredSame)"
            role="group"
            :aria-labelledby="`${id}-add-insured-label`"
          >
            <ContactSelector
              v-model="additionalInsured"
              placeholder="Search additional insured name (leave blank if none)..."
              show-full-address
              :disabled="submitting"
            />
            <Message
              v-if="deletedAdditionalInsuredSnapshotName && !additionalInsured"
              severity="warn"
              :closable="false"
              class="mt-2"
            >
              Previous Additional Insured "{{ deletedAdditionalInsuredSnapshotName }}" was removed
              from Additional Interests. Re-select if still required.
            </Message>
          </div>
          <p v-else class="m-0 text-xs text-surface-500">
            The Certificate Holder's name and mailing address will also appear in Box 7 (Additional
            Insured).
          </p>
        </div>

        <div class="grid grid-cols-1 gap-3 md:grid-cols-6">
          <div class="md:col-span-6">
            <label
              :for="`${id}-desc-1`"
              class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
            >
              3. Certificate Description — Line 2 (Optional)
            </label>
            <InputText
              :id="`${id}-desc-1`"
              v-model="descriptionLine1"
              placeholder="e.g. Project / location / contract reference"
              class="w-full"
              size="small"
              :disabled="submitting"
            />
            <p class="m-0 mt-1 text-xs text-surface-500">
              Line 1 is always populated directly from the saved policy Description of Operations.
            </p>
          </div>
          <div class="md:col-span-4">
            <label
              :for="`${id}-desc-2`"
              class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
            >
              Certificate Description — Line 3 (Optional)
            </label>
            <InputText
              :id="`${id}-desc-2`"
              v-model="descriptionLine2"
              placeholder="Additional certificate wording"
              class="w-full"
              size="small"
              :disabled="submitting"
            />
          </div>
          <div class="md:col-span-2">
            <label
              :for="`${id}-cancel-days`"
              class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
            >
              5. Notice of Cancellation (Days)
            </label>
            <InputText
              :id="`${id}-cancel-days`"
              v-model="cancellationNoticeDays"
              placeholder="Auto (e.g. 30)"
              maxlength="10"
              class="w-full"
              size="small"
              :disabled="submitting"
            />
          </div>
          <div class="md:col-span-6">
            <label
              :for="`${id}-delivery-email`"
              class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
            >
              Delivery Email (Optional — saved for COI tracking &amp; renewal carryover)
            </label>
            <InputText
              :id="`${id}-delivery-email`"
              v-model="deliveryEmail"
              type="email"
              placeholder="certificates@holder.com"
              class="w-full"
              size="small"
              :disabled="submitting"
            />
          </div>
          <div
            v-if="reissueSource"
            class="md:col-span-6 flex items-center gap-2 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2"
          >
            <Checkbox
              v-model="supersedePrevious"
              binary
              :input-id="`${id}-supersede`"
              :disabled="submitting"
            />
            <label :for="`${id}-supersede`" class="text-xs text-surface-700">
              Mark previous certificate (#{{ reissueSource.id }}) as superseded once this reissue is
              generated
            </label>
          </div>
        </div>

        <div>
          <Button
            :label="showCustomCoverages ? 'Hide custom CGL lines' : 'Add custom CGL lines (optional)'"
            :icon="showCustomCoverages ? 'pi pi-chevron-up' : 'pi pi-plus'"
            text
            size="small"
            severity="secondary"
            :disabled="submitting"
            @click="showCustomCoverages = !showCustomCoverages"
          />
          <div
            v-if="showCustomCoverages"
            class="mt-2 space-y-2 rounded-[2px] border border-surface-200 p-3"
          >
            <div class="grid grid-cols-1 gap-2 md:grid-cols-12">
              <div class="md:col-span-6">
                <InputText
                  v-model="custom1.description"
                  placeholder="Custom coverage 1 description"
                  aria-label="Custom coverage 1 description"
                  class="w-full"
                  size="small"
                  :disabled="submitting"
                />
              </div>
              <div class="md:col-span-3">
                <InputText
                  v-model="custom1.deductible"
                  placeholder="Deductible"
                  aria-label="Custom coverage 1 deductible"
                  class="w-full"
                  size="small"
                  :disabled="submitting"
                />
              </div>
              <div class="md:col-span-3">
                <InputText
                  v-model="custom1.limit"
                  placeholder="Limit"
                  aria-label="Custom coverage 1 limit"
                  class="w-full"
                  size="small"
                  :disabled="submitting"
                />
              </div>
            </div>
            <div class="grid grid-cols-1 gap-2 md:grid-cols-12">
              <div class="md:col-span-6">
                <InputText
                  v-model="custom2.description"
                  placeholder="Custom coverage 2 description"
                  aria-label="Custom coverage 2 description"
                  class="w-full"
                  size="small"
                  :disabled="submitting"
                />
              </div>
              <div class="md:col-span-3">
                <InputText
                  v-model="custom2.deductible"
                  placeholder="Deductible"
                  aria-label="Custom coverage 2 deductible"
                  class="w-full"
                  size="small"
                  :disabled="submitting"
                />
              </div>
              <div class="md:col-span-3">
                <InputText
                  v-model="custom2.limit"
                  placeholder="Limit"
                  aria-label="Custom coverage 2 limit"
                  class="w-full"
                  size="small"
                  :disabled="submitting"
                />
              </div>
            </div>
          </div>
        </div>
      </template>
      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
    </div>
    <template #footer>
      <Button
        label="Close"
        severity="secondary"
        :disabled="submitting || opening"
        @click="close(false)"
      />
      <Button
        v-if="saved"
        label="Open PDF"
        icon="pi pi-external-link"
        :loading="opening"
        @click="openPdf"
      />
      <Button
        v-else
        label="Generate certificate"
        icon="pi pi-verified"
        :disabled="!ready"
        :loading="submitting"
        @click="generate"
      />
    </template>
  </Dialog>
</template>

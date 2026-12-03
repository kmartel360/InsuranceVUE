<script setup lang="ts">
import { computed, onUnmounted, ref, useId, watch } from "vue";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import {
  policyRewriteApi,
  type PolicyRewriteChange,
  type PolicyRewriteChanges,
  type RewriteAutoContract,
} from "@/services/policyRewriteApi";
import {
  policyRewriteDocumentsApi,
  rewriteDocumentDisplayName,
  type RewriteGeneratedDocument,
} from "@/services/policyRewriteDocumentsApi";
import { downloadNative, viewNative } from "@/utils/native";
import { documentErrorMessage } from "../services/documentGeneration";
import { historyEffectiveDate } from "../services/transactionHistory";

const props = defineProps<{
  visible: boolean;
  customerCode: string;
  quoteId: number;
  changeId?: number | null;
  changeStatus?: string;
  effectiveAt?: string;
  initialNote?: string | null;
  hasRemovedDriver?: boolean;
}>();

const emit = defineEmits<{
  "update:visible": [value: boolean];
  generated: [document: RewriteGeneratedDocument];
}>();

const idPrefix = useId();
const loadingChanges = ref(false);
const changesData = ref<PolicyRewriteChanges<unknown> | null>(null);
const selectedChangeId = ref<number | null>(null);

const note = ref("");
const driverRemovalReason = ref("");
const opcf28aChoice = ref<"unset" | "no" | "yes">("unset");
const busyAction = ref<"view" | "download" | null>(null);
const savedDocument = ref<RewriteGeneratedDocument | null>(null);
const error = ref("");
let activeRunId = 0;
let disposed = false;
onUnmounted(() => {
  disposed = true;
  activeRunId += 1;
});

const busy = computed(() => busyAction.value !== null);
const pickerMode = computed(() => props.changeId == null);

const eligibleChanges = computed<PolicyRewriteChange<unknown>[]>(() =>
  (changesData.value?.changes ?? [])
    .filter((row) => row.status === "draft" || row.status === "issued")
    .sort((a, b) => {
      const timeDiff = Date.parse(b.effective_at) - Date.parse(a.effective_at);
      if (!Number.isNaN(timeDiff) && timeDiff !== 0) return timeDiff;
      return b.id - a.id;
    }),
);

const changeOptions = computed(() =>
  eligibleChanges.value.map((row) => ({
    label: `${historyEffectiveDate(row.effective_at)} · ${row.status === "issued" ? "Issued" : "Draft"}${row.notes ? ` — ${row.notes.slice(0, 48)}` : ""}`,
    value: row.id,
  })),
);

const pickedChange = computed<PolicyRewriteChange<unknown> | null>(
  () => eligibleChanges.value.find((row) => row.id === selectedChangeId.value) ?? null,
);

const activeChangeId = computed(() => props.changeId ?? pickedChange.value?.id ?? null);
const activeStatus = computed(() => props.changeStatus ?? pickedChange.value?.status ?? "draft");
const activeEffectiveAt = computed(
  () => props.effectiveAt ?? pickedChange.value?.effective_at ?? "",
);

function isAutoContractData(value: unknown): value is RewriteAutoContract {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const rec = value as Record<string, unknown>;
  return Array.isArray(rec.vehicles) && Array.isArray(rec.drivers);
}

const activeHasRemovedDriver = computed(() => {
  if (!pickerMode.value) return Boolean(props.hasRemovedDriver);
  const current = pickedChange.value;
  if (!current || !changesData.value) return false;
  const beforeSnap = current.source_change_id
    ? changesData.value.changes.find((row) => row.id === current.source_change_id)
        ?.contract_snapshot
    : changesData.value.opening_contract;
  const beforeData = beforeSnap?.contract_data;
  const afterData = current.contract_snapshot?.contract_data;
  if (!isAutoContractData(beforeData) || !isAutoContractData(afterData)) return false;
  const driverKey = (driver: RewriteAutoContract["drivers"][number]) =>
    driver.member_id != null
      ? `m:${driver.member_id}`
      : driver.licence_number
        ? `l:${driver.licence_number.toUpperCase()}`
        : `n:${driver.first_name ?? ""}|${driver.last_name ?? ""}`;
  const afterKeys = new Set(afterData.drivers.map(driverKey));
  return beforeData.drivers.some((driver) => !afterKeys.has(driverKey(driver)));
});

const opcf28aOptions = [
  { label: "Do not include on letter", value: "unset" },
  { label: "Not required (e.g., former employee)", value: "no" },
  { label: "Required — signed OPCF 28A to follow", value: "yes" },
];

watch(
  () => [props.visible, props.customerCode, props.quoteId, props.changeId] as const,
  async ([open, customerCode, quoteId], _prev, onCleanup) => {
    let active = true;
    activeRunId += 1;
    onCleanup(() => {
      active = false;
    });
    savedDocument.value = null;
    if (!open) return;
    driverRemovalReason.value = "";
    opcf28aChoice.value = "unset";
    error.value = "";
    if (pickerMode.value) {
      changesData.value = null;
      selectedChangeId.value = null;
      note.value = "";
      loadingChanges.value = true;
      try {
        const loaded = await policyRewriteApi.listChanges<unknown>(customerCode, quoteId);
        if (!active) return;
        changesData.value = loaded;
        const first = eligibleChanges.value[0] ?? null;
        selectedChangeId.value = first?.id ?? null;
        note.value = first?.notes ?? "";
      } catch (cause: unknown) {
        if (active) {
          error.value = documentErrorMessage(cause, "Could not load policy changes.");
        }
      } finally {
        if (active) loadingChanges.value = false;
      }
    } else {
      note.value = props.initialNote ?? "";
    }
  },
  { immediate: true },
);

watch(selectedChangeId, (nextId) => {
  if (!pickerMode.value || nextId == null) return;
  const match = eligibleChanges.value.find((row) => row.id === nextId);
  note.value = match?.notes ?? "";
  driverRemovalReason.value = "";
  opcf28aChoice.value = "unset";
});

function close() {
  if (busy.value) return;
  emit("update:visible", false);
}

async function deliverSavedDocument(doc: RewriteGeneratedDocument, mode: "view" | "download") {
  const runId = activeRunId;
  busyAction.value = mode;
  error.value = "";
  try {
    const filename = rewriteDocumentDisplayName(doc.filename);
    if (mode === "view") {
      const blob = await policyRewriteDocumentsApi.viewDocument(doc.id);
      if (disposed || runId !== activeRunId) return;
      await viewNative(filename, blob);
    } else {
      const blob = await policyRewriteDocumentsApi.downloadDocument(doc.id);
      if (disposed || runId !== activeRunId) return;
      await downloadNative(filename, blob);
    }
    if (!disposed && runId === activeRunId) {
      emit("update:visible", false);
    }
  } catch (cause: unknown) {
    if (!disposed && runId === activeRunId) {
      error.value =
        documentErrorMessage(cause, "Could not open the generated PDF.") +
        " The document was already saved in Documents — use Open PDF or Download PDF to retry without creating a duplicate.";
    }
  } finally {
    if (!disposed && runId === activeRunId) {
      busyAction.value = null;
    }
  }
}

async function generate(mode: "view" | "download") {
  if (busy.value || activeChangeId.value == null) return;
  if (savedDocument.value) {
    await deliverSavedDocument(savedDocument.value, mode);
    return;
  }
  const runId = activeRunId;
  busyAction.value = mode;
  error.value = "";
  try {
    const trimmedNote = note.value.trim();
    const trimmedReason = driverRemovalReason.value.trim();
    const result = await policyRewriteDocumentsApi.generatePolicyChangeLetter(
      props.customerCode,
      props.quoteId,
      activeChangeId.value,
      {
        note: trimmedNote || "",
        ...(activeHasRemovedDriver.value
          ? {
              driver_removal_reason: trimmedReason || null,
              opcf_28a_required:
                opcf28aChoice.value === "unset" ? null : opcf28aChoice.value === "yes",
            }
          : {}),
      },
    );
    if (disposed || runId !== activeRunId) return;
    savedDocument.value = result.document;
    emit("generated", result.document);
  } catch (cause: unknown) {
    if (!disposed && runId === activeRunId) {
      error.value = documentErrorMessage(
        cause,
        "The policy change letter could not be generated.",
      );
      busyAction.value = null;
    }
    return;
  }
  await deliverSavedDocument(savedDocument.value, mode);
}
</script>

<template>
  <Dialog
    :visible="visible"
    header="Policy Change Letter"
    modal
    :closable="!busy"
    :close-on-escape="!busy"
    :style="{ width: '36rem', maxWidth: 'calc(100vw - 2rem)' }"
    @update:visible="!busy && emit('update:visible', $event)"
  >
    <div class="space-y-4">
      <div v-if="loadingChanges" class="space-y-2" role="status" aria-label="Loading changes">
        <Skeleton height="2.2rem" border-radius="2px" />
        <Skeleton height="2.2rem" border-radius="2px" />
      </div>

      <template v-else>
        <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
        <Message v-if="savedDocument" severity="success" :closable="false">
          Policy Change Request PDF has been saved in Documents.
        </Message>

        <template v-if="pickerMode && !savedDocument">
          <Message v-if="!eligibleChanges.length && !error" severity="info" :closable="false">
            No draft or issued policy changes were found for this policy yet. Start or issue a
            policy change first, then generate its change letter here.
          </Message>
          <div v-else-if="eligibleChanges.length" class="flex flex-col gap-1 text-sm text-surface-700">
            <label :for="`${idPrefix}-change`">Policy Change</label>
            <Select
              :input-id="`${idPrefix}-change`"
              v-model="selectedChangeId"
              :options="changeOptions"
              option-label="label"
              option-value="value"
              :disabled="busy"
              fluid
            />
          </div>
        </template>

        <div
          v-else-if="!savedDocument && activeChangeId != null"
          class="flex flex-wrap items-center gap-2 text-sm text-surface-700"
        >
          <Tag
            :value="activeStatus === 'issued' ? 'Issued' : 'Draft'"
            :severity="activeStatus === 'issued' ? 'success' : 'info'"
          />
          <span v-if="activeEffectiveAt">
            Effective {{ historyEffectiveDate(activeEffectiveAt) }}
          </span>
        </div>

        <template v-if="!savedDocument && activeChangeId != null">
          <p class="m-0 text-sm text-surface-600">
            Generates the All-Risks branded Policy Change Request PDF from the before/after change
            details and saves it directly into this policy's folder (visible under Documents).
          </p>

          <div class="flex flex-col gap-1 text-sm text-surface-700">
            <label :for="`${idPrefix}-note`">Short Broker Note (optional)</label>
            <InputText
              :id="`${idPrefix}-note`"
              v-model="note"
              :disabled="busy"
              maxlength="1000"
              placeholder="Leave blank to omit the note box from the letter"
              fluid
            />
          </div>

          <template v-if="activeHasRemovedDriver">
            <div class="flex flex-col gap-1 text-sm text-surface-700">
              <label :for="`${idPrefix}-reason`">Reason for Driver Removal (optional)</label>
              <InputText
                :id="`${idPrefix}-reason`"
                v-model="driverRemovalReason"
                :disabled="busy"
                maxlength="250"
                placeholder="e.g. Employment ended, no longer in household"
                fluid
              />
            </div>

            <div class="flex flex-col gap-1 text-sm text-surface-700">
              <label :for="`${idPrefix}-opcf28a`">OPCF 28A Exclusion Status (optional)</label>
              <Select
                :input-id="`${idPrefix}-opcf28a`"
                v-model="opcf28aChoice"
                :options="opcf28aOptions"
                option-label="label"
                option-value="value"
                :disabled="busy"
                fluid
              />
            </div>
          </template>
        </template>
      </template>
    </div>

    <template #footer>
      <Button
        :label="savedDocument ? 'Close' : 'Cancel'"
        severity="secondary"
        text
        :disabled="busy"
        @click="close"
      />
      <Button
        v-if="activeChangeId != null"
        :label="savedDocument ? 'Open PDF' : 'Generate & View PDF'"
        icon="pi pi-eye"
        severity="secondary"
        outlined
        :loading="busyAction === 'view'"
        :disabled="busy || loadingChanges"
        @click="generate('view')"
      />
      <Button
        v-if="activeChangeId != null"
        :label="savedDocument ? 'Download PDF' : 'Generate & Download PDF'"
        icon="pi pi-download"
        :loading="busyAction === 'download'"
        :disabled="busy || loadingChanges"
        @click="generate('download')"
      />
    </template>
  </Dialog>
</template>

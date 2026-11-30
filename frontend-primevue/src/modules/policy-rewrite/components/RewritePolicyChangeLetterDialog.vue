<script setup lang="ts">
import { computed, ref, watch } from "vue";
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
  type RewriteGeneratedDocument,
} from "@/services/policyRewriteDocumentsApi";
import { downloadNative, viewNative } from "@/utils/native";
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

const loadingChanges = ref(false);
const changesData = ref<PolicyRewriteChanges<unknown> | null>(null);
const selectedChangeId = ref<number | null>(null);

const note = ref("");
const driverRemovalReason = ref("");
const opcf28aChoice = ref<"unset" | "no" | "yes">("unset");
const busyAction = ref<"view" | "download" | null>(null);
const error = ref("");

const busy = computed(() => busyAction.value !== null);
const pickerMode = computed(() => props.changeId == null);

const eligibleChanges = computed<PolicyRewriteChange<unknown>[]>(() =>
  (changesData.value?.changes ?? []).filter(
    (row) => row.status === "draft" || row.status === "issued",
  ),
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

async function loadPolicyChanges() {
  loadingChanges.value = true;
  error.value = "";
  try {
    changesData.value = await policyRewriteApi.listChanges<unknown>(
      props.customerCode,
      props.quoteId,
    );
    const first = eligibleChanges.value[0] ?? null;
    selectedChangeId.value = first?.id ?? null;
    note.value = first?.notes ?? "";
  } catch (cause: unknown) {
    const response = cause as { response?: { data?: { message?: string } } };
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not load policy changes.");
  } finally {
    loadingChanges.value = false;
  }
}

watch(
  () => props.visible,
  (open) => {
    if (!open) return;
    driverRemovalReason.value = "";
    opcf28aChoice.value = "unset";
    error.value = "";
    if (pickerMode.value) {
      changesData.value = null;
      selectedChangeId.value = null;
      note.value = "";
      void loadPolicyChanges();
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

async function generate(mode: "view" | "download") {
  if (busy.value || activeChangeId.value == null) return;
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
    if (mode === "view") {
      const blob = await policyRewriteDocumentsApi.viewDocument(result.document.id);
      await viewNative(result.document.filename, blob);
    } else {
      const blob = await policyRewriteDocumentsApi.downloadDocument(result.document.id);
      await downloadNative(result.document.filename, blob);
    }
    emit("generated", result.document);
    emit("update:visible", false);
  } catch (cause: unknown) {
    const response = cause as { response?: { data?: { message?: string } } };
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error
        ? cause.message
        : "The policy change letter could not be generated.");
  } finally {
    busyAction.value = null;
  }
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

        <template v-if="pickerMode">
          <Message v-if="!eligibleChanges.length && !error" severity="info" :closable="false">
            No draft or issued policy changes were found for this policy yet. Start or issue a
            policy change first, then generate its change letter here.
          </Message>
          <label v-else-if="eligibleChanges.length" class="flex flex-col gap-1 text-sm text-surface-700">
            <span>Policy Change</span>
            <Select
              v-model="selectedChangeId"
              :options="changeOptions"
              option-label="label"
              option-value="value"
              :disabled="busy"
              fluid
            />
          </label>
        </template>

        <div
          v-else-if="activeChangeId != null"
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

        <template v-if="activeChangeId != null">
          <p class="m-0 text-sm text-surface-600">
            Generates the All-Risks branded Policy Change Request PDF from the before/after change
            details and saves it directly into this policy's folder (visible under Documents).
          </p>

          <label class="flex flex-col gap-1 text-sm text-surface-700">
            <span>Short Broker Note (optional)</span>
            <InputText
              v-model="note"
              :disabled="busy"
              maxlength="1000"
              placeholder="Leave blank to omit the note box from the letter"
              fluid
            />
          </label>

          <template v-if="activeHasRemovedDriver">
            <label class="flex flex-col gap-1 text-sm text-surface-700">
              <span>Reason for Driver Removal (optional)</span>
              <InputText
                v-model="driverRemovalReason"
                :disabled="busy"
                maxlength="250"
                placeholder="e.g. Employment ended, no longer in household"
                fluid
              />
            </label>

            <label class="flex flex-col gap-1 text-sm text-surface-700">
              <span>OPCF 28A Exclusion Status (optional)</span>
              <Select
                v-model="opcf28aChoice"
                :options="opcf28aOptions"
                option-label="label"
                option-value="value"
                :disabled="busy"
                fluid
              />
            </label>
          </template>
        </template>
      </template>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" text :disabled="busy" @click="close" />
      <Button
        v-if="activeChangeId != null"
        label="Generate & View PDF"
        icon="pi pi-eye"
        severity="secondary"
        outlined
        :loading="busyAction === 'view'"
        :disabled="busy || loadingChanges"
        @click="generate('view')"
      />
      <Button
        v-if="activeChangeId != null"
        label="Generate & Download PDF"
        icon="pi pi-download"
        :loading="busyAction === 'download'"
        :disabled="busy || loadingChanges"
        @click="generate('download')"
      />
    </template>
  </Dialog>
</template>

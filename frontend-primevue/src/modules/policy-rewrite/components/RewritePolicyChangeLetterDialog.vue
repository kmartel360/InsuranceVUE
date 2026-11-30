<script setup lang="ts">
import { ref, watch } from "vue";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Tag from "primevue/tag";
import {
  policyRewriteDocumentsApi,
  type RewriteGeneratedDocument,
} from "@/services/policyRewriteDocumentsApi";
import { downloadNative } from "@/utils/native";
import { historyEffectiveDate } from "../services/transactionHistory";

const props = defineProps<{
  visible: boolean;
  customerCode: string;
  quoteId: number;
  changeId: number;
  changeStatus: string;
  effectiveAt: string;
  initialNote?: string | null;
  hasRemovedDriver?: boolean;
}>();

const emit = defineEmits<{
  "update:visible": [value: boolean];
  generated: [document: RewriteGeneratedDocument];
}>();

const note = ref("");
const driverRemovalReason = ref("");
const opcf28aChoice = ref<"unset" | "no" | "yes">("unset");
const busy = ref(false);
const error = ref("");

const opcf28aOptions = [
  { label: "Do not include on letter", value: "unset" },
  { label: "Not required (e.g., former employee)", value: "no" },
  { label: "Required — signed OPCF 28A to follow", value: "yes" },
];

watch(
  () => props.visible,
  (open) => {
    if (!open) return;
    note.value = props.initialNote ?? "";
    driverRemovalReason.value = "";
    opcf28aChoice.value = "unset";
    error.value = "";
  },
  { immediate: true },
);

function close() {
  if (busy.value) return;
  emit("update:visible", false);
}

async function generate() {
  if (busy.value) return;
  busy.value = true;
  error.value = "";
  try {
    const trimmedNote = note.value.trim();
    const trimmedReason = driverRemovalReason.value.trim();
    const result = await policyRewriteDocumentsApi.generatePolicyChangeLetter(
      props.customerCode,
      props.quoteId,
      props.changeId,
      {
        note: trimmedNote || "",
        ...(props.hasRemovedDriver
          ? {
              driver_removal_reason: trimmedReason || null,
              opcf_28a_required:
                opcf28aChoice.value === "unset" ? null : opcf28aChoice.value === "yes",
            }
          : {}),
      },
    );
    const blob = await policyRewriteDocumentsApi.downloadDocument(result.document.id);
    await downloadNative(result.document.filename, blob);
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
    busy.value = false;
  }
}
</script>

<template>
  <Dialog
    :visible="visible"
    header="Generate Policy Change Letter"
    modal
    :closable="!busy"
    :close-on-escape="!busy"
    :style="{ width: '34rem', maxWidth: 'calc(100vw - 2rem)' }"
    @update:visible="!busy && emit('update:visible', $event)"
  >
    <div class="space-y-4">
      <div class="flex flex-wrap items-center gap-2 text-sm text-surface-700">
        <span class="font-semibold text-surface-900">Change #{{ changeId }}</span>
        <Tag
          :value="changeStatus === 'issued' ? 'Issued' : 'Draft'"
          :severity="changeStatus === 'issued' ? 'success' : 'info'"
        />
        <span>· Effective {{ historyEffectiveDate(effectiveAt) }}</span>
      </div>

      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>

      <p class="m-0 text-sm text-surface-600">
        Generates a concise All-Risks branded PDF from the before/after change details and saves a
        copy to the policy's Documents tab.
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

      <template v-if="hasRemovedDriver">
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
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" :disabled="busy" @click="close" />
      <Button
        label="Generate & Download PDF"
        icon="pi pi-file-pdf"
        :loading="busy"
        :disabled="busy"
        @click="generate"
      />
    </template>
  </Dialog>
</template>

<template>
  <Dialog
    v-model:visible="visible"
    :header="emailLog?.subject || 'Email Details'"
    :style="{ width: '640px', maxWidth: '96vw' }"
    modal
    data-testid="email-activity-viewer-dialog"
  >
    <div v-if="loading" class="flex justify-center py-8">
      <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
    </div>

    <div v-else-if="!emailLog" class="py-6 text-center text-sm text-surface-500">
      No detailed email body is attached to this activity.
    </div>

    <div v-else class="space-y-4 pt-1 text-sm">
      <!-- Header metadata -->
      <div class="rounded border border-surface-200 bg-surface-50/70 p-3 text-xs space-y-1">
        <div class="flex items-center justify-between gap-2 flex-wrap">
          <Tag
            :value="emailLog.direction === 'inbound' ? 'Inbound Email' : 'Outbound Email'"
            :severity="emailLog.direction === 'inbound' ? 'info' : 'secondary'"
            class="text-[11px]"
          />
          <span class="text-surface-500 tabular-nums">
            {{ formatDate(emailLog.sent_at || emailLog.created_at) }}
          </span>
        </div>
        <div v-if="emailLog.from_email || emailLog.from_name" class="text-surface-700">
          <span class="font-semibold">From:</span>
          {{
            emailLog.from_name && emailLog.from_email
              ? `${emailLog.from_name} <${emailLog.from_email}>`
              : emailLog.from_email || emailLog.from_name
          }}
        </div>
        <div v-if="emailLog.to_email" class="text-surface-700">
          <span class="font-semibold">To:</span> {{ emailLog.to_email }}
        </div>
        <div v-if="emailLog.cc_emails?.length" class="text-surface-600">
          <span class="font-semibold">CC:</span> {{ emailLog.cc_emails.join(", ") }}
        </div>
      </div>

      <!-- Plain-text body (never raw unsanitized HTML) -->
      <pre
        class="m-0 max-h-80 overflow-y-auto whitespace-pre-wrap rounded border border-surface-200 bg-surface-0 p-3 font-sans text-xs leading-relaxed text-surface-800"
        >{{ emailLog.body_text || "(Empty body)" }}</pre
      >

      <!-- Attachments -->
      <div v-if="emailLog.attachments?.length" class="space-y-1.5">
        <div class="text-xs font-semibold uppercase tracking-wider text-surface-500">
          Attachments
        </div>
        <div class="space-y-1">
          <div
            v-for="(att, idx) in emailLog.attachments"
            :key="idx"
            class="flex items-center justify-between gap-2 rounded border border-surface-200 px-2.5 py-1.5 text-xs"
          >
            <div class="flex items-center gap-2 min-w-0">
              <i class="pi pi-paperclip text-surface-400" />
              <span class="truncate font-medium text-surface-800">{{ att.filename || "Attachment" }}</span>
              <Tag
                v-if="att.saved_to_documents"
                value="Saved in Documents"
                severity="success"
                class="text-[10px]"
              />
            </div>
            <Button
              v-if="att.document_id"
              label="Open"
              icon="pi pi-eye"
              size="small"
              text
              class="h-6! px-2! text-xs!"
              @click="openDocument(att.document_id, att.filename || 'document')"
            />
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <Button
        v-if="emailLog?.has_raw_file"
        label="Download Original"
        icon="pi pi-download"
        size="small"
        severity="secondary"
        outlined
        :loading="downloadingRaw"
        @click="downloadOriginal"
      />
      <Button label="Close" size="small" @click="visible = false" />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, watch } from "vue";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import Tag from "primevue/tag";
import { useToast } from "primevue/usetoast";
import { documentsApi } from "@/services/documentsApi";
import { emailIntakeApi, type EmailLogRecord } from "@/services/emailIntakeApi";
import { formatDate } from "@/utils/formatters";
import { downloadNative, viewNative } from "@/utils/native";

const props = defineProps<{
  activityId: number | null;
}>();

const visible = defineModel<boolean>({ default: false });
const toast = useToast();

const loading = ref(false);
const downloadingRaw = ref(false);
const emailLog = ref<EmailLogRecord | null>(null);

watch(
  () => [visible.value, props.activityId] as const,
  async ([isOpen, actId]) => {
    if (!isOpen || !actId) return;
    loading.value = true;
    emailLog.value = null;
    try {
      emailLog.value = await emailIntakeApi.getByActivity(actId);
    } catch {
      emailLog.value = null;
    } finally {
      loading.value = false;
    }
  },
);

async function openDocument(documentId: number, filename: string) {
  try {
    const blob = await documentsApi.view(documentId);
    await viewNative(filename, blob);
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Could not open document", life: 3000 });
  }
}

async function downloadOriginal() {
  if (!emailLog.value) return;
  downloadingRaw.value = true;
  try {
    const blob = await emailIntakeApi.downloadRaw(emailLog.value.id);
    const filename = emailLog.value.raw_filename || `email_${emailLog.value.id}.eml`;
    const saved = await downloadNative(filename, blob);
    if (saved) {
      toast.add({ severity: "success", summary: "Saved", detail: saved, life: 4000 });
    }
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not download archived email",
      life: 3000,
    });
  } finally {
    downloadingRaw.value = false;
  }
}
</script>

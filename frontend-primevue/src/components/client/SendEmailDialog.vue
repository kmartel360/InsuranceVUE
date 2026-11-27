<template>
  <Dialog
    v-model:visible="visible"
    :header="`Send Email — ${clientName}`"
    :style="{ width: '680px', maxWidth: '95vw' }"
    modal
    @hide="reset"
  >
    <div class="flex flex-col gap-4">
      <!-- To -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >To</label
        >
        <InputText v-model="form.to" class="w-full" placeholder="recipient@example.com" />
      </div>

      <!-- Template picker -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Template
          <span class="text-surface-400 font-normal normal-case tracking-normal">(optional)</span>
        </label>
        <Select
          v-model="selectedTemplateKey"
          :options="templateOptions"
          option-label="label"
          option-value="value"
          placeholder="— Blank email —"
          show-clear
          class="w-full"
          :loading="loadingTemplates"
          @change="onTemplateChange"
        />
      </div>

      <!-- Subject -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >Subject</label
        >
        <InputText v-model="form.subject" class="w-full" placeholder="Email subject" />
      </div>

      <!-- Body -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Body
          <span
            v-if="previewLoading"
            class="text-surface-400 font-normal normal-case tracking-normal ml-2"
          >
            <i class="pi pi-spin pi-spinner text-xs" /> Loading preview…
          </span>
        </label>
        <Textarea
          v-model="form.body"
          rows="14"
          class="w-full text-sm"
          placeholder="Compose your message…"
          auto-resize
        />
      </div>

      <!-- Attachment -->
      <div
        v-if="document"
        class="flex items-center gap-2 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2"
      >
        <i class="pi pi-paperclip text-surface-400 shrink-0" />
        <span class="text-sm font-semibold text-surface-900 flex-1 truncate">{{
          document.filename
        }}</span>
        <span v-if="!isInTauri" class="text-xs text-amber-600">
          <i class="pi pi-exclamation-triangle" /> Attachment requires the desktop app
        </span>
      </div>
    </div>

    <template #footer>
      <div class="flex justify-end gap-2">
        <Button label="Cancel" severity="secondary" @click="visible = false" />
        <Button
          :label="document && isInTauri ? 'Open in Outlook' : 'Open in Mail App'"
          :icon="
            sending
              ? 'pi pi-spin pi-spinner'
              : document && isInTauri
                ? 'pi pi-envelope'
                : 'pi pi-external-link'
          "
          :disabled="!form.to || sending"
          :loading="sending"
          @click="openMailApp"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, watch, computed } from "vue";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import Button from "primevue/button";
import { useToast } from "primevue/usetoast";
import { emailTemplatesApi, type EmailTemplate } from "@/services/emailTemplatesApi";
import { api } from "@/services/api";
import { isTauri, openEmailCompose, blobToBase64 } from "@/utils/tauri";

const props = defineProps<{
  customerCode: string;
  clientName: string;
  clientEmail?: string | undefined;
  document?: { id: number; filename: string } | null;
}>();

const visible = defineModel<boolean>("visible", { required: true });
const toast = useToast();

const isInTauri = isTauri();
const sending = ref(false);

const form = ref({ to: "", subject: "", body: "" });

// Templates
const templates = ref<EmailTemplate[]>([]);
const loadingTemplates = ref(false);
const selectedTemplateKey = ref<string | null>(null);
const previewLoading = ref(false);

const templateOptions = computed(() =>
  templates.value.map((t) => ({ label: t.name, value: t.key })),
);

// Load templates once when dialog opens
watch(visible, async (open) => {
  if (!open) return;
  // Pre-fill To
  form.value.to = props.clientEmail ?? "";
  // Load template list
  if (templates.value.length === 0) {
    loadingTemplates.value = true;
    try {
      const res = await emailTemplatesApi.getAll({ per_page: 100 });
      templates.value = res.data.data;
    } catch {
      // Non-fatal — user can still compose blank
    } finally {
      loadingTemplates.value = false;
    }
  }
});

async function onTemplateChange() {
  if (!selectedTemplateKey.value) {
    // Cleared — reset body/subject
    form.value.subject = "";
    form.value.body = "";
    return;
  }
  previewLoading.value = true;
  try {
    const res = await emailTemplatesApi.preview(selectedTemplateKey.value, {
      customer_code: props.customerCode,
      use_sample_data: false,
    });
    form.value.subject = res.data.subject;
    form.value.body = res.data.body;
  } catch {
    // Fall back to raw template text
    const tpl = templates.value.find((t) => t.key === selectedTemplateKey.value);
    if (tpl) {
      form.value.subject = tpl.subject;
      form.value.body = tpl.body;
    }
  } finally {
    previewLoading.value = false;
  }
}

async function openMailApp() {
  if (props.document && isInTauri) {
    // Tauri desktop path: fetch file → base64 → open Outlook compose with attachment
    sending.value = true;
    try {
      const response = await api.get(`/documents/${props.document.id}/download`, {
        responseType: "blob",
      });
      const fileData = await blobToBase64(response.data as Blob);
      await openEmailCompose({
        to: form.value.to.trim(),
        subject: form.value.subject.trim(),
        body: form.value.body.trim(),
        fileName: props.document.filename,
        fileData,
      });
      visible.value = false;
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      // If Outlook is unavailable the error string contains the temp path
      if (msg.includes("saved to:")) {
        const pathMatch = msg.match(/saved to:\s*(.+)$/);
        toast.add({
          severity: "warn",
          summary: "Outlook unavailable",
          detail: `Outlook could not be opened. The file was saved to: ${pathMatch?.[1] ?? "temp folder"}.`,
          life: 10000,
        });
      } else {
        toast.add({ severity: "error", summary: "Error", detail: msg, life: 6000 });
      }
    } finally {
      sending.value = false;
    }
    return;
  }

  // Browser / no-attachment fallback: open mailto: link
  const to = encodeURIComponent(form.value.to.trim());
  const subject = encodeURIComponent(form.value.subject.trim());
  const body = encodeURIComponent(form.value.body.trim());
  window.location.href = `mailto:${to}?subject=${subject}&body=${body}`;
  visible.value = false;
}

function reset() {
  form.value = { to: "", subject: "", body: "" };
  selectedTemplateKey.value = null;
  sending.value = false;
}
</script>

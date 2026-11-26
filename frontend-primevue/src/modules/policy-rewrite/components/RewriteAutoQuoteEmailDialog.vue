<script setup lang="ts">
import { computed, ref, watch } from "vue";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import { useToast } from "primevue/usetoast";
import {
  policyRewriteApi,
  type RewriteAutoQuoteProposalSource,
} from "@/services/policyRewriteApi";
import { downloadNative } from "@/utils/native";
import { isTauri, openEmailCompose, blobToBase64 } from "@/utils/tauri";

const props = defineProps<{
  modelValue: boolean;
  customerCode: string;
  quoteId: number;
  contractType?: "auto" | "home";
  initialSourceKey?: string | undefined;
}>();
const emit = defineEmits<{ "update:modelValue": [value: boolean] }>();

const isHome = computed(() => props.contractType === "home");
const lineLabel = computed(() => (isHome.value ? "Home" : "Auto"));

const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit("update:modelValue", value),
});

let toast: ReturnType<typeof useToast> | null = null;
try {
  toast = useToast();
} catch {
  toast = null;
}

const isInTauri = isTauri();
const loading = ref(false);
const loadError = ref("");
const sending = ref(false);
const downloadingPdf = ref(false);
const form = ref({
  to: "",
  subject: "",
  body: "",
  filename: "",
  insuredName: "",
});

function proposalSource(): RewriteAutoQuoteProposalSource {
  const key = props.initialSourceKey ?? "";
  if (key.startsWith("revision:")) {
    const revId = Number(key.slice("revision:".length));
    if (Number.isSafeInteger(revId) && revId > 0) {
      return { revision_id: revId };
    }
  }
  return { saved_quote: true };
}

async function loadDraft() {
  loading.value = true;
  loadError.value = "";
  try {
    const draft = isHome.value
      ? await policyRewriteApi.getHomeQuoteProposalEmailDraft(
          props.customerCode,
          props.quoteId,
          proposalSource(),
        )
      : await policyRewriteApi.getAutoQuoteProposalEmailDraft(
          props.customerCode,
          props.quoteId,
          proposalSource(),
        );
    form.value = {
      to: draft.to,
      subject: draft.subject,
      body: draft.body,
      filename: draft.filename,
      insuredName: draft.insured_name,
    };
  } catch (cause: unknown) {
    const response = cause as { response?: { data?: { message?: string } } };
    loadError.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not load the quote email draft.");
  } finally {
    loading.value = false;
  }
}

watch(
  () => [
    props.modelValue,
    props.customerCode,
    props.quoteId,
    props.contractType,
    props.initialSourceKey,
  ],
  ([open]) => {
    if (open) {
      void loadDraft();
    }
  },
  { immediate: true },
);

async function copyBody() {
  try {
    await navigator.clipboard.writeText(form.value.body);
    toast?.add({
      severity: "success",
      summary: "Email copied",
      detail: "The email message has been copied to your clipboard.",
      life: 3000,
    });
  } catch {
    toast?.add({
      severity: "error",
      summary: "Copy failed",
      detail: "Could not copy to clipboard.",
      life: 4000,
    });
  }
}

async function downloadAttachment() {
  if (downloadingPdf.value) return;
  downloadingPdf.value = true;
  try {
    const { blob, filename } = isHome.value
      ? await policyRewriteApi.downloadHomeQuoteProposal(
          props.customerCode,
          props.quoteId,
          proposalSource(),
        )
      : await policyRewriteApi.downloadAutoQuoteProposal(
          props.customerCode,
          props.quoteId,
          proposalSource(),
        );
    const savedMessage = await downloadNative(filename, blob);
    if (savedMessage) {
      toast?.add({
        severity: "success",
        summary: "Quote proposal downloaded",
        detail: savedMessage,
        life: 5000,
      });
    }
  } catch (cause: unknown) {
    const response = cause as { response?: { data?: { message?: string } } };
    const message =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not download the quote proposal PDF.");
    toast?.add({ severity: "error", summary: "Download failed", detail: message, life: 6000 });
  } finally {
    downloadingPdf.value = false;
  }
}

async function openMailApp() {
  if (sending.value || !form.value.to.trim()) return;
  if (isInTauri) {
    sending.value = true;
    try {
      const { blob, filename } = isHome.value
        ? await policyRewriteApi.downloadHomeQuoteProposal(
            props.customerCode,
            props.quoteId,
            proposalSource(),
          )
        : await policyRewriteApi.downloadAutoQuoteProposal(
            props.customerCode,
            props.quoteId,
            proposalSource(),
          );
      const fileData = await blobToBase64(blob);
      await openEmailCompose({
        to: form.value.to.trim(),
        subject: form.value.subject.trim(),
        body: form.value.body.trim(),
        fileName: form.value.filename || filename,
        fileData,
      });
      visible.value = false;
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      if (msg.includes("saved to:")) {
        const pathMatch = msg.match(/saved to:\s*(.+)$/);
        toast?.add({
          severity: "warn",
          summary: "Outlook unavailable",
          detail: `Outlook could not be opened. The PDF was saved to: ${pathMatch?.[1] ?? "temp folder"}.`,
          life: 10000,
        });
      } else {
        toast?.add({ severity: "error", summary: "Email compose failed", detail: msg, life: 6000 });
      }
    } finally {
      sending.value = false;
    }
    return;
  }

  const to = encodeURIComponent(form.value.to.trim());
  const subject = encodeURIComponent(form.value.subject.trim());
  const body = encodeURIComponent(form.value.body.trim());
  window.location.href = `mailto:${to}?subject=${subject}&body=${body}`;
  visible.value = false;
}

function reset() {
  loadError.value = "";
  sending.value = false;
  downloadingPdf.value = false;
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    :header="
      form.insuredName
        ? `Email ${lineLabel} Quote — ${form.insuredName}`
        : `Email ${lineLabel} Quote Proposal`
    "
    :style="{ width: '700px', maxWidth: '96vw' }"
    modal
    :closable="!sending"
    :close-on-escape="!sending"
    @hide="reset"
  >
    <div v-if="loading" class="space-y-3 py-2" role="status" aria-label="Loading quote email draft">
      <Skeleton height="2.25rem" />
      <Skeleton height="2.25rem" />
      <Skeleton height="16rem" />
    </div>

    <div v-else-if="loadError" class="space-y-3 py-2">
      <Message severity="error" :closable="false">{{ loadError }}</Message>
      <Button label="Retry" icon="pi pi-refresh" severity="secondary" @click="loadDraft" />
    </div>

    <div v-else class="flex flex-col gap-4">
      <div>
        <label
          for="quote-email-to"
          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
        >
          To
        </label>
        <InputText
          id="quote-email-to"
          v-model="form.to"
          class="w-full"
          placeholder="client@example.com"
          :disabled="sending"
        />
      </div>

      <div>
        <label
          for="quote-email-subject"
          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
        >
          Subject
        </label>
        <InputText
          id="quote-email-subject"
          v-model="form.subject"
          class="w-full"
          placeholder="Email subject"
          :disabled="sending"
        />
      </div>

      <div>
        <label
          for="quote-email-body"
          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
        >
          Message
        </label>
        <Textarea
          id="quote-email-body"
          v-model="form.body"
          rows="15"
          class="w-full font-mono text-sm"
          placeholder="Compose your quote email…"
          auto-resize
          :disabled="sending"
        />
      </div>

      <div
        class="flex flex-wrap items-center gap-2 rounded-lg border border-surface-200 bg-surface-50 px-3 py-2"
      >
        <i class="pi pi-paperclip text-surface-400 shrink-0" />
        <span class="text-sm font-semibold text-surface-900 flex-1 truncate">
          {{ form.filename || `${lineLabel} Quote Proposal - Quote ${quoteId}.pdf` }}
        </span>
        <span v-if="!isInTauri" class="text-xs text-amber-700">
          <i class="pi pi-info-circle mr-1" />Download &amp; attach manually in browser
        </span>
        <Button
          label="Download PDF"
          icon="pi pi-download"
          size="small"
          severity="secondary"
          text
          :loading="downloadingPdf"
          :disabled="downloadingPdf || sending"
          @click="downloadAttachment"
        />
      </div>
    </div>

    <template #footer>
      <div class="flex items-center justify-between w-full gap-2">
        <Button
          label="Copy email"
          icon="pi pi-copy"
          severity="secondary"
          text
          :disabled="loading || !!loadError || !form.body"
          @click="copyBody"
        />
        <div class="flex items-center gap-2">
          <Button label="Cancel" severity="secondary" :disabled="sending" @click="visible = false" />
          <Button
            :label="isInTauri ? 'Open in Outlook' : 'Open in Mail App'"
            :icon="isInTauri ? 'pi pi-envelope' : 'pi pi-external-link'"
            :disabled="loading || !!loadError || !form.to.trim() || sending"
            :loading="sending"
            @click="openMailApp"
          />
        </div>
      </div>
    </template>
  </Dialog>
</template>

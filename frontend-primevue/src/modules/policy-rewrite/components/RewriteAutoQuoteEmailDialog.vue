<script setup lang="ts">
import { computed, ref, watch } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import Textarea from "primevue/textarea";
import { useToast } from "primevue/usetoast";
import {
  buildOutlookWebComposeUrl,
  emailTemplatesApi,
  type EmailDeliveryCapabilities,
  type EmailQuoteProposalAttachment,
} from "@/services/emailTemplatesApi";
import {
  policyRewriteApi,
  type RewriteAutoQuoteProposalSource,
} from "@/services/policyRewriteApi";
import { downloadNative } from "@/utils/native";
import { deliverEmlBlob, openMailto } from "@/utils/emailDelivery";
import { blobToBase64, canOpenOutlookClassic, openOutlookCompose } from "@/utils/platform";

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

const hasOutlookClassic = canOpenOutlookClassic();
const loading = ref(false);
const loadError = ref("");
const sending = ref(false);
const exportingEml = ref(false);
const sendingSmtp = ref(false);
const downloadingPdf = ref(false);
const polishing = ref(false);
const logToActivity = ref(true);
const capabilities = ref<EmailDeliveryCapabilities | null>(null);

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

function buildQuoteProposalAttachment(): EmailQuoteProposalAttachment {
  const src = proposalSource();
  if ("revision_id" in src) {
    return {
      quote_id: props.quoteId,
      kind: isHome.value ? "home" : "auto",
      revision_id: src.revision_id,
      saved_quote: false,
      version: null,
    };
  }
  return {
    quote_id: props.quoteId,
    kind: isHome.value ? "home" : "auto",
    revision_id: null,
    saved_quote: Boolean(src.saved_quote ?? true),
    version: src.version ?? null,
  };
}

async function loadCapabilities() {
  if (capabilities.value) return;
  try {
    const res = await emailTemplatesApi.getDeliveryCapabilities();
    capabilities.value = res.data;
  } catch {
    // Non-fatal
  }
}

async function loadDraft() {
  loading.value = true;
  loadError.value = "";
  void loadCapabilities();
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

async function logExternalIfChecked(deliveryMethod: "outlook_web" | "outlook_desktop" | "mailto") {
  if (!logToActivity.value) return;
  try {
    await emailTemplatesApi.logExternal({
      delivery_method: deliveryMethod,
      to_email: form.value.to.trim(),
      subject: form.value.subject.trim() || `${lineLabel.value} Quote Proposal`,
      body: form.value.body,
      customer_code: props.customerCode,
      policy_id: props.quoteId,
      attachments: [
        {
          filename: form.value.filename || `${lineLabel.value} Quote Proposal.pdf`,
          source: isHome.value ? "home_quote_proposal" : "auto_quote_proposal",
        },
      ],
      log_activity: true,
    });
  } catch {
    // Non-fatal
  }
}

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

async function downloadOutlookEml() {
  if (exportingEml.value || !form.value.subject.trim()) return;
  exportingEml.value = true;
  try {
    const res = await emailTemplatesApi.exportEml({
      to_email: form.value.to.trim(),
      subject: form.value.subject.trim(),
      body: form.value.body,
      customer_code: props.customerCode,
      policy_id: props.quoteId,
      quote_proposal: buildQuoteProposalAttachment(),
      use_branded_html: true,
      log_activity: logToActivity.value,
    });
    const blob = new Blob([res.data], { type: "message/rfc822" });
    const disposition = String(res.headers?.["content-disposition"] ?? "");
    const match = disposition.match(/filename="?([^"]+)"?/i);
    const filename = match?.[1] || `${lineLabel.value}_Quote_Draft.eml`;

    const mode = await deliverEmlBlob(filename, blob);

    toast?.add({
      severity: "success",
      summary: mode === "opened" ? "Opened Outlook draft" : "Outlook draft downloaded",
      detail:
        mode === "opened"
          ? "Outlook opened with the Quote Proposal PDF already attached."
          : `Double-click ${filename} to open in Outlook with the Quote Proposal PDF already attached.`,
      life: 5500,
    });
    visible.value = false;
  } catch (err: unknown) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast?.add({
      severity: "error",
      summary: "Export failed",
      detail: e.response?.data?.error ?? e.message ?? "Could not build Outlook .eml draft.",
      life: 5000,
    });
  } finally {
    exportingEml.value = false;
  }
}

async function sendInApp() {
  if (sendingSmtp.value || !form.value.to.trim() || !form.value.subject.trim()) return;
  sendingSmtp.value = true;
  try {
    const res = await emailTemplatesApi.send({
      to_email: form.value.to.trim(),
      subject: form.value.subject.trim(),
      body: form.value.body.trim(),
      customer_code: props.customerCode,
      policy_id: props.quoteId,
      quote_proposal: buildQuoteProposalAttachment(),
      use_branded_html: true,
      log_activity: logToActivity.value,
    });
    toast?.add({
      severity: "success",
      summary: "Quote email sent",
      detail: res.data.message || `Sent quote proposal to ${form.value.to.trim()}.`,
      life: 4000,
    });
    visible.value = false;
  } catch (err: unknown) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast?.add({
      severity: "error",
      summary: "Send failed",
      detail: e.response?.data?.error ?? e.message ?? "Could not send quote email.",
      life: 5000,
    });
  } finally {
    sendingSmtp.value = false;
  }
}

async function openOutlookWeb() {
  const url = buildOutlookWebComposeUrl({
    to: form.value.to.trim(),
    subject: form.value.subject.trim(),
    body: form.value.body.trim(),
  });
  window.open(url, "_blank", "noopener,noreferrer");
  await logExternalIfChecked("outlook_web");
  toast?.add({
    severity: "info",
    summary: "Opened in Outlook Web",
    detail: "Attach the downloaded PDF manually, or use Outlook Draft (.eml) to embed the PDF automatically.",
    life: 5000,
  });
  visible.value = false;
}

async function polishWithGemini() {
  if (polishing.value || !form.value.body.trim()) return;
  polishing.value = true;
  try {
    const res = await emailTemplatesApi.aiAssist({
      mode: "polish",
      instruction: "",
      subject: form.value.subject,
      body: form.value.body,
      category: "quote_proposal",
      tone: "professional",
      customer_code: props.customerCode,
      policy_id: props.quoteId,
      preserve_variables: false,
    });
    if (res.data.subject) form.value.subject = res.data.subject;
    if (res.data.body) form.value.body = res.data.body;
    toast?.add({
      severity: "success",
      summary: "Polished with Gemini",
      detail: "Review numbers and coverage details before sending.",
      life: 3000,
    });
  } catch (err: unknown) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast?.add({
      severity: "error",
      summary: "Gemini Polish failed",
      detail: e.response?.data?.error ?? e.message ?? "Could not polish email.",
      life: 4500,
    });
  } finally {
    polishing.value = false;
  }
}

async function openMailApp() {
  if (sending.value || !form.value.to.trim()) return;
  if (hasOutlookClassic) {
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
      await openOutlookCompose({
        to: form.value.to.trim(),
        subject: form.value.subject.trim(),
        body: form.value.body.trim(),
        fileName: form.value.filename || filename,
        fileData,
      });
      visible.value = false;
      void logExternalIfChecked("outlook_desktop");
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

  await openMailto(form.value.to.trim(), form.value.subject.trim(), form.value.body.trim());
  visible.value = false;
  void logExternalIfChecked("mailto");
}

function reset() {
  loadError.value = "";
  sending.value = false;
  exportingEml.value = false;
  sendingSmtp.value = false;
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
    :style="{ width: '760px', maxWidth: '96vw' }"
    modal
    :closable="!sending && !sendingSmtp && !exportingEml"
    :close-on-escape="!sending && !sendingSmtp && !exportingEml"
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

    <div v-else class="flex flex-col gap-3.5">
      <div>
        <label
          for="quote-email-to"
          class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
        >
          To
        </label>
        <InputText
          id="quote-email-to"
          v-model="form.to"
          size="small"
          class="w-full"
          placeholder="client@example.com"
          :disabled="sending || sendingSmtp"
        />
      </div>

      <div>
        <label
          for="quote-email-subject"
          class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
        >
          Subject
        </label>
        <InputText
          id="quote-email-subject"
          v-model="form.subject"
          size="small"
          class="w-full"
          placeholder="Email subject"
          :disabled="sending || sendingSmtp"
        />
      </div>

      <div>
        <div class="flex items-center justify-between mb-1">
          <label
            for="quote-email-body"
            class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider block"
          >
            Message
          </label>
          <Button
            v-if="capabilities?.gemini_connected"
            label="Polish with Gemini"
            icon="pi pi-sparkles"
            severity="secondary"
            text
            size="small"
            :loading="polishing"
            :disabled="polishing || !form.body.trim()"
            @click="polishWithGemini"
          />
        </div>
        <Textarea
          id="quote-email-body"
          v-model="form.body"
          rows="13"
          class="w-full text-sm leading-relaxed"
          placeholder="Compose your quote email…"
          auto-resize
          :disabled="sending || sendingSmtp"
        />
      </div>

      <div
        class="flex flex-wrap items-center gap-2 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2"
      >
        <i class="pi pi-file-pdf text-primary-600 shrink-0" />
        <span class="text-sm font-semibold text-surface-900 flex-1 truncate">
          {{ form.filename || `${lineLabel} Quote Proposal - Quote ${quoteId}.pdf` }}
        </span>
        <span v-if="!hasOutlookClassic" class="text-xs text-surface-500">
          Embedded automatically in Outlook Draft (.eml) &amp; In-App Send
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
      <div class="flex flex-wrap items-center justify-between w-full gap-2">
        <div class="flex items-center gap-3">
          <Button
            label="Copy email"
            icon="pi pi-copy"
            severity="secondary"
            size="small"
            text
            :disabled="loading || !!loadError || !form.body"
            @click="copyBody"
          />
          <label class="inline-flex items-center gap-1.5 text-xs text-surface-600 cursor-pointer">
            <Checkbox v-model="logToActivity" binary input-id="quote-email-log-activity" />
            <span>Log to Activity</span>
          </label>
        </div>

        <div class="flex flex-wrap items-center gap-1.5">
          <Button
            label="Cancel"
            severity="secondary"
            text
            size="small"
            :disabled="sending || sendingSmtp || exportingEml"
            @click="visible = false"
          />
          <Button
            label="Outlook Web"
            icon="pi pi-external-link"
            severity="secondary"
            outlined
            size="small"
            :disabled="loading || !!loadError || !form.body || sending"
            @click="openOutlookWeb"
          />
          <Button
            :label="hasOutlookClassic ? 'Open Outlook Draft' : 'Outlook Draft (.eml)'"
            :icon="hasOutlookClassic ? 'pi pi-external-link' : 'pi pi-download'"
            severity="secondary"
            outlined
            size="small"
            :loading="exportingEml"
            :disabled="loading || !!loadError || !form.subject.trim() || exportingEml"
            @click="downloadOutlookEml"
          />
          <Button
            :label="hasOutlookClassic ? 'Open in Outlook' : 'Open in Mail App'"
            :icon="hasOutlookClassic ? 'pi pi-envelope' : 'pi pi-external-link'"
            :severity="capabilities?.smtp_configured ? 'secondary' : undefined"
            :outlined="Boolean(capabilities?.smtp_configured)"
            size="small"
            :disabled="loading || !!loadError || !form.to.trim() || sending"
            :loading="sending"
            @click="openMailApp"
          />
          <Button
            v-if="capabilities?.smtp_configured"
            label="Send In-App"
            icon="pi pi-send"
            size="small"
            :loading="sendingSmtp"
            :disabled="loading || !!loadError || !form.to.trim() || !form.subject.trim() || sendingSmtp"
            @click="sendInApp"
          />
        </div>
      </div>
    </template>
  </Dialog>
</template>

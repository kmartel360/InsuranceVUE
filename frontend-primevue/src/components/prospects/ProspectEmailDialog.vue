<template>
  <Dialog
    v-model:visible="visible"
    :header="`Email — ${record.prospect.display_name}`"
    :style="{ width: '680px', maxWidth: '96vw' }"
    modal
    :closable="!sending"
    :close-on-escape="!sending"
    @hide="reset"
  >
    <div class="flex flex-col gap-3.5 pt-1">
      <Message v-if="isDoNotSolicit" severity="error" :closable="false">
        This prospect is marked <strong>Do Not Solicit (CASL)</strong>. Outreach emails are blocked.
      </Message>

      <!-- To -->
      <div>
        <label class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >To</label
        >
        <InputText
          v-model="form.to"
          size="small"
          class="w-full"
          placeholder="recipient@example.com"
          :disabled="sending || mailOpened"
        />
      </div>

      <!-- Template picker -->
      <div>
        <label class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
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
          size="small"
          class="w-full"
          :loading="loadingTemplates"
          :disabled="sending || mailOpened"
          @change="onTemplateChange"
        />
      </div>

      <!-- Unresolved variables warning -->
      <div
        v-if="unresolvedVariables.length > 0"
        class="flex items-start gap-2 rounded-[2px] border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900"
      >
        <i class="pi pi-exclamation-triangle text-amber-600 mt-0.5 shrink-0" />
        <div>
          <span class="font-semibold">Unfilled placeholders:</span>
          <span class="ml-1">{{ unresolvedVariables.join(", ") }}</span>
        </div>
      </div>

      <!-- Subject -->
      <div>
        <label class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >Subject</label
        >
        <InputText
          v-model="form.subject"
          size="small"
          class="w-full"
          placeholder="Email subject"
          :disabled="sending || mailOpened"
        />
      </div>

      <!-- Body -->
      <div>
        <label class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Body
          <span class="text-[11px] text-surface-400 font-normal normal-case tracking-normal ml-2">
            Auto-fills {first_name}, {current_insurer}, {x_date}, {lob}, {broker_name},
            {broker_signature}
          </span>
        </label>
        <Textarea
          v-model="form.body"
          rows="10"
          class="w-full text-sm leading-relaxed"
          placeholder="Compose your message…"
          auto-resize
          :disabled="sending || mailOpened"
        />
      </div>

      <!-- Re-X-Date toggle -->
      <div
        class="flex items-center justify-between rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2.5"
      >
        <div>
          <label for="prospect-next-year-follow-up" class="text-sm font-semibold text-surface-900">
            Schedule next-year follow-up
          </label>
          <p class="text-xs text-surface-500 m-0 mt-0.5">
            Sets the prospect's follow-up date to <strong>{{ nextYearXDate }}</strong
            >. Quote dates and saved reviews stay unchanged.
          </p>
        </div>
        <ToggleSwitch
          v-model="scheduleFollowUp"
          input-id="prospect-next-year-follow-up"
          :disabled="sending || mailOpened"
        />
      </div>
      <Message v-if="conflict" severity="warn" :closable="false">
        The prospect or quote changed. Close this dialog and reload X-Dates before retrying.
      </Message>
    </div>

    <template #footer>
      <div class="flex flex-wrap items-center justify-between w-full gap-2">
        <Button
          icon="pi pi-copy"
          label="Copy body"
          severity="secondary"
          size="small"
          text
          @click="copyBody"
        />
        <div class="flex flex-wrap items-center gap-1.5">
          <Button
            label="Cancel"
            severity="secondary"
            size="small"
            text
            :disabled="sending"
            @click="visible = false"
          />
          <Button
            v-if="!mailOpened"
            label="Outlook Web"
            icon="pi pi-external-link"
            severity="secondary"
            outlined
            size="small"
            :disabled="isDoNotSolicit || !form.to || sending || conflict || loadingTemplates"
            @click="sendViaOutlookWeb"
          />
          <Button
            v-if="!mailOpened"
            label="Outlook Draft (.eml)"
            icon="pi pi-download"
            severity="secondary"
            outlined
            size="small"
            :loading="exportingEml"
            :disabled="isDoNotSolicit || !form.subject || sending || conflict || loadingTemplates || exportingEml"
            @click="sendViaEml"
          />
          <Button
            v-if="capabilities?.smtp_configured && !mailOpened"
            label="Send In-App"
            icon="pi pi-send"
            size="small"
            :disabled="isDoNotSolicit || !form.to || !form.subject || !form.body || sending || conflict || loadingTemplates"
            :loading="sending"
            @click="sendViaSmtp"
          />
          <Button
            :label="mailOpened ? 'Save follow-up' : 'Open in Mail App'"
            icon="pi pi-envelope"
            :severity="capabilities?.smtp_configured && !mailOpened ? 'secondary' : undefined"
            :outlined="Boolean(capabilities?.smtp_configured && !mailOpened)"
            size="small"
            :disabled="isDoNotSolicit || !form.to || sending || conflict || loadingTemplates"
            :loading="sending"
            @click="send"
          />
        </div>
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { isAxiosError } from "axios";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Textarea from "primevue/textarea";
import ToggleSwitch from "primevue/toggleswitch";
import { useToast } from "primevue/usetoast";
import {
  buildOutlookWebComposeUrl,
  emailTemplatesApi,
  type EmailDeliveryCapabilities,
  type EmailSignatureData,
  type EmailTemplate,
} from "@/services/emailTemplatesApi";
import { prospectsApi, type XDateRecord } from "@/services/prospectsApi";
import { openMailto } from "@/utils/emailDelivery";

const props = defineProps<{ modelValue: boolean; record: XDateRecord }>();
const emit = defineEmits<{ "update:modelValue": [val: boolean]; sent: [] }>();

const toast = useToast();
const isDoNotSolicit = computed(() => Boolean(props.record.prospect.do_not_solicit));
const visible = ref(props.modelValue);
watch(
  () => props.modelValue,
  (v) => (visible.value = v),
);
watch(visible, (v) => emit("update:modelValue", v));

const sending = ref(false);
const exportingEml = ref(false);
const scheduleFollowUp = ref(true);
const conflict = ref(false);
const mailOpened = ref(false);
const form = ref({ to: "", subject: "", body: "" });
const templates = ref<EmailTemplate[]>([]);
const loadingTemplates = ref(false);
const selectedTemplateKey = ref<string | null>(null);
const capabilities = ref<EmailDeliveryCapabilities | null>(null);
const signatureData = ref<EmailSignatureData | null>(null);

// ── Next-year x_date for the toggle label ───────────────────────────────────

const nextYearXDate = computed(() => {
  const xd = props.record.x_date || props.record.start_date;
  if (!xd) return "—";
  const [year, month, day] = xd.split("-").map(Number);
  if (!year || !month || !day) return "—";
  const lastDay = new Date(Date.UTC(year + 1, month, 0)).getUTCDate();
  return `${year + 1}-${String(month).padStart(2, "0")}-${String(Math.min(day, lastDay)).padStart(2, "0")}`;
});

// ── Template options: prospect renewal templates first ──────────────────────

const templateOptions = computed(() =>
  templates.value.map((t) => ({
    label: t.key.startsWith("prospect_xdate") || t.category === "prospect_xdate" ? `★ ${t.name}` : t.name,
    value: t.key,
  })),
);

const unresolvedVariables = computed(() => {
  const combined = `${form.value.subject}\n${form.value.body}`;
  return Array.from(new Set(combined.match(/\{[a-zA-Z0-9_]+\}/g) ?? []));
});

// ── Variable context ────────────────────────────────────────────────────────

function splitName(displayName: string): { first: string; last: string } {
  const cleaned = displayName.trim();
  if (!cleaned) return { first: "", last: "" };
  if (cleaned.includes(",")) {
    const [lastPart, firstPart] = cleaned.split(",", 2).map((s) => s.trim());
    return { first: (firstPart || "").split(/\s+/)[0] || "", last: lastPart || "" };
  }
  const parts = cleaned.split(/\s+/);
  return { first: parts[0] || "", last: parts.length > 1 ? parts[parts.length - 1] || "" : "" };
}

function buildContext(): Record<string, string> {
  const r = props.record;
  const p = r.prospect;
  const { first, last } = splitName(p.display_name ?? "");
  const premium = r.premium != null ? Number(r.premium) : null;
  const qp =
    premium != null ? ` at $${premium.toLocaleString("en-CA", { minimumFractionDigits: 2 })}` : "";
  const insurer = r.insurance_company_name ?? "";
  const xDateVal = r.x_date ?? r.start_date ?? "";
  const brokerName = capabilities.value?.broker_name ?? signatureData.value?.broker_name ?? "";
  const brokerEmail = capabilities.value?.broker_email ?? signatureData.value?.broker_email ?? "";
  const brokerSig = signatureData.value?.signature ?? brokerName;

  return {
    name: p.display_name ?? "",
    client_name: p.display_name ?? "",
    first_name: first || p.display_name || "",
    last_name: last,
    current_insurer: insurer || "your current insurer",
    insurer_name: insurer,
    insurance_company_name: insurer,
    x_date: xDateVal,
    xdate_expiry: xDateVal,
    expiry_date: r.expiry_date ?? xDateVal,
    days_remaining: String(r.days_remaining ?? ""),
    quoted_premium: premium != null ? `$${premium.toFixed(2)}` : "",
    quoted_premium_line: qp,
    lob: r.line_of_business_name.toUpperCase(),
    xdate_line: r.line_of_business_name,
    line_of_business: r.line_of_business_name,
    broker_name: brokerName,
    broker_first_name: brokerName ? brokerName.split(/\s+/)[0] || "" : "",
    broker_email: brokerEmail,
    brokerage_name: capabilities.value?.brokerage_name ?? "",
    broker_signature: brokerSig,
  };
}

function substituteVars(text: string): string {
  const ctx = buildContext();
  let out = text;
  for (const [k, v] of Object.entries(ctx)) {
    out = out.replaceAll(`{${k}}`, v);
  }
  return out;
}

// ── Lifecycle ───────────────────────────────────────────────────────────────

watch(
  visible,
  async (open) => {
    if (!open) return;
    const emails = props.record.prospect.emails ?? [];
    form.value.to = emails[0]?.email ?? "";
    form.value.subject = `Your ${props.record.line_of_business_name.toUpperCase()} renewal — ${props.record.start_date}`;
    form.value.body = "";

    const metaTasks: Promise<unknown>[] = [];
    if (
      !capabilities.value &&
      typeof emailTemplatesApi.getDeliveryCapabilities === "function"
    ) {
      metaTasks.push(
        emailTemplatesApi
          .getDeliveryCapabilities()
          .then((res) => {
            capabilities.value = res.data;
          })
          .catch(() => {}),
      );
    }
    if (!signatureData.value && typeof emailTemplatesApi.getSignature === "function") {
      metaTasks.push(
        emailTemplatesApi
          .getSignature()
          .then((res) => {
            signatureData.value = res.data;
          })
          .catch(() => {}),
      );
    }

    if (templates.value.length === 0) {
      loadingTemplates.value = true;
      try {
        const [tplRes] = await Promise.all([
          emailTemplatesApi.getAll({ per_page: 200 }),
          ...metaTasks,
        ]);
        templates.value = [
          ...tplRes.data.data.filter(
            (t) => t.key.startsWith("prospect_xdate") || t.category === "prospect_xdate",
          ),
          ...tplRes.data.data.filter(
            (t) => !t.key.startsWith("prospect_xdate") && t.category !== "prospect_xdate",
          ),
        ];
        const def = templates.value.find((t) => t.key === "prospect_xdate_30");
        if (def) {
          selectedTemplateKey.value = def.key;
          form.value.subject = substituteVars(def.subject);
          form.value.body = substituteVars(def.body);
        }
      } catch {
        toast.add({
          severity: "warn",
          summary: "Templates unavailable",
          detail: "Could not load email templates. You can still compose the message manually.",
          life: 5000,
        });
      } finally {
        loadingTemplates.value = false;
      }
    } else {
      await Promise.all(metaTasks);
      const targetKey = selectedTemplateKey.value ?? "prospect_xdate_30";
      const tpl = templates.value.find((t) => t.key === targetKey);
      if (tpl) {
        selectedTemplateKey.value = tpl.key;
        form.value.subject = substituteVars(tpl.subject);
        form.value.body = substituteVars(tpl.body);
      }
    }
  },
  { immediate: true },
);

function onTemplateChange() {
  if (!selectedTemplateKey.value) {
    form.value.subject = "";
    form.value.body = "";
    return;
  }
  const tpl = templates.value.find((t) => t.key === selectedTemplateKey.value);
  if (tpl) {
    form.value.subject = substituteVars(tpl.subject);
    form.value.body = substituteVars(tpl.body);
  }
}

function reset() {
  selectedTemplateKey.value = null;
  form.value = { to: "", subject: "", body: "" };
  scheduleFollowUp.value = true;
  conflict.value = false;
  mailOpened.value = false;
}

// ── Copy body ───────────────────────────────────────────────────────────────

async function copyBody() {
  try {
    await navigator.clipboard.writeText(form.value.body);
    toast.add({
      severity: "success",
      summary: "Copied",
      detail: "Body copied to clipboard",
      life: 2000,
    });
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Could not copy", life: 3000 });
  }
}

function buildProspectLogCommand() {
  return {
    subject: form.value.subject,
    version: props.record.prospect.version,
    quoteId: props.record.id,
    quoteVersion: props.record.version,
    scheduleFollowUp: scheduleFollowUp.value,
  };
}

function handleFollowUpError(err: unknown, openedAlready: boolean) {
  conflict.value = isAxiosError(err) && err.response?.status === 409;
  const message = isAxiosError<{ message?: string; error?: string }>(err)
    ? (err.response?.data.message ?? err.response?.data.error ?? err.message)
    : err instanceof Error
      ? err.message
      : "Could not save the prospect follow-up.";
  toast.add({
    severity: "error",
    summary: openedAlready ? "Mail opened; follow-up not saved" : "Could not open email",
    detail: conflict.value
      ? `${message} Close this dialog and reload X-Dates before retrying.`
      : message,
    life: 6000,
  });
}

// ── Send via Mail App (existing behavior preserved) ─────────────────────────

async function send() {
  if (!form.value.to || sending.value || conflict.value) return;
  sending.value = true;
  const command = buildProspectLogCommand();
  const prospectId = props.record.prospect.id;
  try {
    if (!mailOpened.value) {
      await openMailto(form.value.to, form.value.subject, form.value.body);
      mailOpened.value = true;
    }
    const saved = await prospectsApi.logEmail(prospectId, command);

    toast.add({
      severity: "success",
      summary: "Email opened",
      detail: command.scheduleFollowUp
        ? `Mail app opened and prospect follow-up set to ${saved.follow_up_date}`
        : "Mail app opened and note recorded",
      life: 4000,
    });

    emit("sent");
    visible.value = false;
  } catch (err: unknown) {
    handleFollowUpError(err, mailOpened.value);
  } finally {
    sending.value = false;
  }
}

// ── Send via Outlook Web ────────────────────────────────────────────────────

async function sendViaOutlookWeb() {
  if (!form.value.to || sending.value || conflict.value) return;
  sending.value = true;
  const command = buildProspectLogCommand();
  try {
    const url = buildOutlookWebComposeUrl({
      to: form.value.to.trim(),
      subject: form.value.subject.trim(),
      body: form.value.body.trim(),
    });
    window.open(url, "_blank", "noopener,noreferrer");
    mailOpened.value = true;
    const saved = await prospectsApi.logEmail(props.record.prospect.id, command);
    toast.add({
      severity: "success",
      summary: "Opened in Outlook Web",
      detail: command.scheduleFollowUp
        ? `Outlook Web opened and follow-up set to ${saved.follow_up_date}`
        : "Outlook Web opened and note recorded",
      life: 4000,
    });
    emit("sent");
    visible.value = false;
  } catch (err: unknown) {
    handleFollowUpError(err, mailOpened.value);
  } finally {
    sending.value = false;
  }
}

// ── Send via Outlook Draft (.eml) ───────────────────────────────────────────

async function sendViaEml() {
  if (!form.value.subject || sending.value || exportingEml.value || conflict.value) return;
  exportingEml.value = true;
  sending.value = true;
  const command = buildProspectLogCommand();
  try {
    const res = await emailTemplatesApi.exportEml({
      to_email: form.value.to.trim(),
      subject: form.value.subject.trim(),
      body: form.value.body,
      customer_code: props.record.client_customer_code || undefined,
      policy_id: props.record.id,
      template_key: selectedTemplateKey.value ?? undefined,
      use_branded_html: true,
      log_activity: false,
    });
    const blob = new Blob([res.data], { type: "message/rfc822" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `prospect_${props.record.prospect.id}_draft.eml`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);

    mailOpened.value = true;
    const saved = await prospectsApi.logEmail(props.record.prospect.id, command);
    toast.add({
      severity: "success",
      summary: "Outlook draft downloaded",
      detail: command.scheduleFollowUp
        ? `Draft ready to open in Outlook; follow-up set to ${saved.follow_up_date}`
        : "Draft ready to open in Outlook and note recorded",
      life: 4500,
    });
    emit("sent");
    visible.value = false;
  } catch (err: unknown) {
    handleFollowUpError(err, mailOpened.value);
  } finally {
    exportingEml.value = false;
    sending.value = false;
  }
}

// ── Send In-App (SMTP) ──────────────────────────────────────────────────────

async function sendViaSmtp() {
  if (!form.value.to || sending.value || conflict.value) return;
  sending.value = true;
  const command = buildProspectLogCommand();
  try {
    await emailTemplatesApi.send({
      to_email: form.value.to.trim(),
      subject: form.value.subject.trim(),
      body: form.value.body.trim(),
      customer_code: props.record.client_customer_code || undefined,
      policy_id: props.record.id,
      template_key: selectedTemplateKey.value ?? undefined,
      use_branded_html: true,
      log_activity: true,
    });
    mailOpened.value = true;
    const saved = await prospectsApi.logEmail(props.record.prospect.id, command);
    toast.add({
      severity: "success",
      summary: "Email sent",
      detail: command.scheduleFollowUp
        ? `Email sent and prospect follow-up set to ${saved.follow_up_date}`
        : `Email sent to ${form.value.to.trim()}`,
      life: 4000,
    });
    emit("sent");
    visible.value = false;
  } catch (err: unknown) {
    handleFollowUpError(err, mailOpened.value);
  } finally {
    sending.value = false;
  }
}
</script>

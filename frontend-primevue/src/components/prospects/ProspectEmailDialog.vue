<template>
  <Dialog
    v-model:visible="visible"
    :header="`Email — ${record.prospect.display_name}`"
    :style="{ width: '640px', maxWidth: '96vw' }"
    modal
    :closable="!sending"
    :close-on-escape="!sending"
    @hide="reset"
  >
    <div class="flex flex-col gap-4 pt-1">
      <!-- To -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >To</label
        >
        <InputText
          v-model="form.to"
          class="w-full"
          placeholder="recipient@example.com"
          :disabled="sending || mailOpened"
        />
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
          :disabled="sending || mailOpened"
          @change="onTemplateChange"
        />
      </div>

      <!-- Subject -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >Subject</label
        >
        <InputText
          v-model="form.subject"
          class="w-full"
          placeholder="Email subject"
          :disabled="sending || mailOpened"
        />
      </div>

      <!-- Body -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Body
          <span class="text-xs text-surface-400 font-normal normal-case tracking-normal ml-2">
            Variables: {name} {first_name} {x_date} {quoted_premium} {lob} {days_remaining}
          </span>
        </label>
        <Textarea
          v-model="form.body"
          rows="10"
          class="w-full font-mono text-sm"
          placeholder="Compose your message…"
          auto-resize
          :disabled="sending || mailOpened"
        />
      </div>

      <!-- Re-X-Date toggle -->
      <div
        class="flex items-center justify-between rounded-lg border border-surface-200 bg-surface-50 px-3 py-2.5"
      >
        <div>
          <label for="prospect-next-year-follow-up" class="text-sm font-semibold text-surface-900">
            Schedule next-year follow-up
          </label>
          <p class="text-sm text-surface-500 m-0">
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
      <div class="flex items-center justify-between w-full gap-2">
        <Button
          icon="pi pi-copy"
          label="Copy body"
          severity="secondary"
          size="small"
          text
          @click="copyBody"
        />
        <div class="flex gap-2">
          <Button
            label="Cancel"
            severity="secondary"
            size="small"
            text
            :disabled="sending"
            @click="visible = false"
          />
          <Button
            :label="mailOpened ? 'Save follow-up' : 'Open in Mail App'"
            icon="pi pi-envelope"
            size="small"
            :disabled="!form.to || sending || conflict || loadingTemplates"
            :loading="sending"
            @click="send"
          />
        </div>
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { isAxiosError } from "axios";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import ToggleSwitch from "primevue/toggleswitch";
import Message from "primevue/message";
import { useToast } from "primevue/usetoast";
import { emailTemplatesApi, type EmailTemplate } from "@/services/emailTemplatesApi";
import { prospectsApi, type XDateRecord } from "@/services/prospectsApi";
import { openMailto } from "@/utils/tauri";

const props = defineProps<{ modelValue: boolean; record: XDateRecord }>();
const emit = defineEmits<{ "update:modelValue": [val: boolean]; sent: [] }>();

const toast = useToast();
const visible = ref(props.modelValue);
watch(
  () => props.modelValue,
  (v) => (visible.value = v),
);
watch(visible, (v) => emit("update:modelValue", v));

const sending = ref(false);
const scheduleFollowUp = ref(true);
const conflict = ref(false);
const mailOpened = ref(false);
const form = ref({ to: "", subject: "", body: "" });
const templates = ref<EmailTemplate[]>([]);
const loadingTemplates = ref(false);
const selectedTemplateKey = ref<string | null>(null);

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
    label: t.key.startsWith("prospect_xdate") ? `★ ${t.name}` : t.name,
    value: t.key,
  })),
);

// ── Variable context ────────────────────────────────────────────────────────

function buildContext() {
  const r = props.record;
  const p = r.prospect;
  const premium = r.premium != null ? Number(r.premium) : null;
  const qp =
    premium != null ? ` at $${premium.toLocaleString("en-CA", { minimumFractionDigits: 2 })}` : "";
  return {
    name: p.display_name ?? "",
    first_name: p.display_name ?? "",
    last_name: "",
    x_date: r.x_date ?? r.start_date ?? "",
    days_remaining: String(r.days_remaining ?? ""),
    quoted_premium: premium != null ? `$${premium.toFixed(2)}` : "",
    quoted_premium_line: qp,
    lob: r.line_of_business_name.toUpperCase(),
    broker_name: "", // User fills this in the template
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
    // Pre-fill To
    const emails = props.record.prospect.emails ?? [];
    form.value.to = emails[0]?.email ?? "";
    // Default subject
    form.value.subject = `Your ${props.record.line_of_business_name.toUpperCase()} renewal — ${props.record.start_date}`;
    form.value.body = "";

    // Load templates sorted: prospect_xdate first, then the rest
    if (templates.value.length === 0) {
      loadingTemplates.value = true;
      try {
        const res = await emailTemplatesApi.getAll({ per_page: 200 });
        templates.value = [
          ...res.data.data.filter((t) => t.key.startsWith("prospect_xdate")),
          ...res.data.data.filter((t) => !t.key.startsWith("prospect_xdate")),
        ];
        // Auto-select the 30-day renewal template if present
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
      // Re-apply substitution if already loaded
      const tpl = templates.value.find((t) => t.key === selectedTemplateKey.value);
      if (tpl) {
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

// ── Send ─────────────────────────────────────────────────────────────────────

async function send() {
  if (!form.value.to || sending.value || conflict.value) return;
  sending.value = true;
  const command = {
    subject: form.value.subject,
    version: props.record.prospect.version,
    quoteId: props.record.id,
    quoteVersion: props.record.version,
    scheduleFollowUp: scheduleFollowUp.value,
  };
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
    conflict.value = isAxiosError(err) && err.response?.status === 409;
    const message = isAxiosError<{ message?: string }>(err)
      ? (err.response?.data.message ?? err.message)
      : err instanceof Error
        ? err.message
        : "Could not save the prospect follow-up.";
    toast.add({
      severity: "error",
      summary: mailOpened.value ? "Mail opened; follow-up not saved" : "Could not open email",
      detail: conflict.value
        ? `${message} Close this dialog and reload X-Dates before retrying.`
        : message,
      life: 6000,
    });
  } finally {
    sending.value = false;
  }
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    :header="`Email — ${record.prospect.display_name}`"
    :style="{ width: '640px', maxWidth: '96vw' }"
    modal
    @hide="reset"
  >
    <div class="flex flex-col gap-4 pt-1">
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
          <span class="text-xs text-surface-400 font-normal normal-case tracking-normal ml-2">
            Variables: {name} {first_name} {x_date} {current_insurer} {quoted_premium} {lob}
            {days_remaining}
          </span>
        </label>
        <Textarea
          v-model="form.body"
          rows="10"
          class="w-full font-mono text-sm"
          placeholder="Compose your message…"
          auto-resize
        />
      </div>

      <!-- Re-X-Date toggle -->
      <div
        class="flex items-center justify-between rounded-lg border border-surface-200 bg-surface-50 px-3 py-2.5"
      >
        <div>
          <p class="text-sm font-semibold text-surface-900 m-0">Advance X-Date to next year</p>
          <p class="text-xs text-surface-500 m-0">
            Updates this quote's X-date to
            <strong>{{ nextYearXDate }}</strong> after sending so it resurfaces automatically next
            year.
          </p>
        </div>
        <ToggleSwitch v-model="reXDate" />
      </div>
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
          <Button label="Cancel" severity="secondary" size="small" text @click="visible = false" />
          <Button
            label="Open in Mail App"
            icon="pi pi-envelope"
            size="small"
            :disabled="!form.to || sending"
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
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import ToggleSwitch from "primevue/toggleswitch";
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
const reXDate = ref(true);
const form = ref({ to: "", subject: "", body: "" });
const templates = ref<EmailTemplate[]>([]);
const loadingTemplates = ref(false);
const selectedTemplateKey = ref<string | null>(null);

// ── Next-year x_date for the toggle label ───────────────────────────────────

const nextYearXDate = computed(() => {
  const xd = props.record.x_date;
  if (!xd) return "—";
  const d = new Date(xd);
  return `${d.getFullYear() + 1}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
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
  const qp =
    r.quoted_premium != null
      ? ` at $${Number(r.quoted_premium).toLocaleString("en-CA", { minimumFractionDigits: 2 })}`
      : "";
  return {
    name: p.display_name ?? "",
    first_name: (p as unknown as { first_name?: string }).first_name ?? p.display_name ?? "",
    last_name: (p as unknown as { last_name?: string }).last_name ?? "",
    x_date: r.x_date ?? "",
    days_remaining: String(r.days_remaining ?? ""),
    current_insurer: r.current_insurer ?? "your current insurer",
    quoted_premium: r.quoted_premium != null ? `$${Number(r.quoted_premium).toFixed(2)}` : "",
    quoted_premium_line: qp,
    lob: r.lob?.toUpperCase() ?? "",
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

watch(visible, async (open) => {
  if (!open) return;
  // Pre-fill To
  const emails = props.record.prospect.emails ?? [];
  form.value.to = (emails[0] as { email?: string })?.email ?? "";
  // Default subject
  form.value.subject = `Your ${props.record.lob.toUpperCase()} renewal — ${props.record.x_date}`;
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
      // Non-fatal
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
});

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
  reXDate.value = true;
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
  if (!form.value.to) return;
  sending.value = true;
  try {
    // 1. Open local mail client
    await openMailto(form.value.to, form.value.subject, form.value.body);

    // 2. Log the email send on the prospect (note + optional re-x-date)
    await prospectsApi.logEmail(props.record.prospect.id, {
      subject: form.value.subject,
      quoteId: props.record.id,
      reXDate: reXDate.value,
    });

    toast.add({
      severity: "success",
      summary: "Email opened",
      detail: reXDate.value
        ? `Mail app opened and X-date advanced to ${nextYearXDate.value}`
        : "Mail app opened and note recorded",
      life: 4000,
    });

    emit("sent");
    visible.value = false;
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Unknown error";
    toast.add({ severity: "error", summary: "Error", detail: msg, life: 4000 });
  } finally {
    sending.value = false;
  }
}
</script>

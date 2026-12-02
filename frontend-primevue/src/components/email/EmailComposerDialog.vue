<template>
  <Dialog
    v-model:visible="visible"
    :header="resolvedHeader"
    :style="{ width: '780px', maxWidth: '96vw' }"
    modal
    :draggable="false"
    @hide="onHide"
  >
    <div class="flex flex-col gap-3.5">
      <!-- Recipient block -->
      <div class="rounded-[2px] border border-surface-200 bg-surface-0 p-3 flex flex-col gap-2.5">
        <div class="flex items-end gap-2">
          <div class="flex-1 min-w-0">
            <label
              class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500 mb-1"
            >
              To
            </label>
            <InputText
              v-model="form.to"
              size="small"
              class="w-full"
              placeholder="recipient@example.com"
            />
          </div>
          <Button
            :label="showCcBcc ? 'Hide CC/BCC' : 'CC / BCC'"
            severity="secondary"
            text
            size="small"
            class="shrink-0"
            @click="showCcBcc = !showCcBcc"
          />
        </div>

        <!-- Quick recipient chips from Account & Members -->
        <div v-if="resolvedSuggestions.length > 0" class="flex flex-wrap items-center gap-1.5">
          <span class="text-[11px] text-surface-500 mr-0.5">Contacts:</span>
          <button
            v-for="item in resolvedSuggestions"
            :key="item.email"
            type="button"
            class="inline-flex items-center gap-1 rounded-[4px] border px-2 py-0.5 text-[11px] transition-colors cursor-pointer"
            :class="
              form.to.trim().toLowerCase() === item.email.toLowerCase()
                ? 'border-primary-400 bg-primary-50 text-primary-800 font-medium'
                : 'border-surface-200 bg-surface-50 text-surface-700 hover:border-surface-300'
            "
            :title="`Click to set To (${item.email}); Shift+Click to add to CC`"
            @click="onSuggestionClick($event, item.email)"
          >
            <span>{{ item.label }}</span>
            <span class="text-surface-400">&lt;{{ item.email }}&gt;</span>
          </button>
        </div>

        <!-- Optional CC / BCC -->
        <div v-if="showCcBcc" class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-1">
          <div>
            <label
              class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500 mb-1"
            >
              CC
              <span class="font-normal normal-case tracking-normal text-surface-400"
                >(comma-separated)</span
              >
            </label>
            <InputText
              v-model="form.ccText"
              size="small"
              class="w-full"
              placeholder="spouse@example.com, co-insured@example.com"
            />
          </div>
          <div>
            <label
              class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500 mb-1"
            >
              BCC
            </label>
            <InputText
              v-model="form.bccText"
              size="small"
              class="w-full"
              placeholder="archive@brokerage.ca"
            />
          </div>
        </div>
      </div>

      <!-- Template selector & Gemini Assist toolbar -->
      <div class="rounded-[2px] border border-surface-200 bg-surface-50 p-2.5 flex flex-col gap-2">
        <div class="flex flex-wrap items-center gap-2">
          <Select
            v-model="selectedCategoryFilter"
            :options="categoryFilterOptions"
            option-label="label"
            option-value="value"
            size="small"
            class="w-40"
            aria-label="Filter templates by category"
          />
          <Select
            v-model="selectedTemplateKey"
            :options="filteredTemplateOptions"
            option-label="label"
            option-value="value"
            placeholder="Insert template (optional)…"
            show-clear
            filter
            size="small"
            class="flex-1 min-w-[200px]"
            :loading="loadingTemplates || previewLoading"
            @change="onTemplateChange"
          />
          <Button
            :label="showAiBar ? 'Hide Gemini' : 'Gemini Assist'"
            icon="pi pi-sparkles"
            severity="secondary"
            outlined
            size="small"
            @click="showAiBar = !showAiBar"
          />
          <SelectButton
            v-model="editorView"
            :options="viewModeOptions"
            option-label="label"
            option-value="value"
            size="small"
            :allow-empty="false"
            @change="onViewModeChange"
          />
        </div>

        <!-- Gemini Assist inline bar -->
        <div
          v-if="showAiBar"
          class="rounded-[2px] border border-surface-200 bg-surface-0 p-2.5 flex flex-col gap-2"
        >
          <div
            v-if="capabilities && !capabilities.gemini_connected"
            class="flex items-center justify-between gap-2 text-xs text-surface-600"
          >
            <span>
              <i class="pi pi-info-circle text-surface-400 mr-1" />
              Connect your Google Gemini API key in Account Settings to draft or polish emails.
            </span>
          </div>
          <template v-else>
            <div class="flex flex-wrap items-center gap-2">
              <InputText
                v-model="aiInstruction"
                size="small"
                class="flex-1 min-w-[220px]"
                placeholder="Optional note for Gemini (e.g. ask for signed form by Friday, keep it friendly)…"
                @keyup.enter="runAiAssist('draft')"
              />
              <Button
                label="Draft"
                icon="pi pi-sparkles"
                size="small"
                :loading="aiLoadingMode === 'draft'"
                :disabled="aiBusy"
                @click="runAiAssist('draft')"
              />
              <Button
                label="Polish"
                severity="secondary"
                outlined
                size="small"
                :loading="aiLoadingMode === 'polish'"
                :disabled="aiBusy || !form.body.trim()"
                @click="runAiAssist('polish')"
              />
              <Button
                label="Shorten"
                severity="secondary"
                outlined
                size="small"
                :loading="aiLoadingMode === 'shorten'"
                :disabled="aiBusy || !form.body.trim()"
                @click="runAiAssist('shorten')"
              />
              <Button
                label="Friendlier"
                severity="secondary"
                outlined
                size="small"
                :loading="aiLoadingMode === 'friendlier'"
                :disabled="aiBusy || !form.body.trim()"
                @click="runAiAssist('friendlier')"
              />
            </div>
          </template>
        </div>
      </div>

      <!-- Unresolved merge variable warning -->
      <div
        v-if="unresolvedVariables.length > 0"
        class="flex items-start gap-2 rounded-[2px] border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900"
      >
        <i class="pi pi-exclamation-triangle text-amber-600 mt-0.5 shrink-0" />
        <div class="min-w-0">
          <span class="font-semibold">Unfilled placeholders detected:</span>
          <span class="ml-1">{{ unresolvedVariables.join(", ") }}</span>
          <span class="block text-amber-800/90 mt-0.5">
            Replace or remove these placeholders before sending.
          </span>
        </div>
      </div>

      <!-- Subject -->
      <div>
        <label
          class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500 mb-1"
        >
          Subject
        </label>
        <InputText v-model="form.subject" size="small" class="w-full" placeholder="Email subject" />
      </div>

      <!-- Body editor OR Branded HTML Preview -->
      <div v-if="editorView === 'edit'">
        <div class="flex items-center justify-between mb-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Message
          </label>
          <div class="flex items-center gap-3">
            <label class="inline-flex items-center gap-1.5 text-xs text-surface-600 cursor-pointer">
              <Checkbox v-model="useBrandedHtml" binary input-id="composer-branded-html" />
              <span>Branded HTML wrapper</span>
            </label>
          </div>
        </div>
        <Textarea
          v-model="form.body"
          rows="11"
          class="w-full text-sm leading-relaxed"
          placeholder="Compose your email…"
          auto-resize
        />
      </div>

      <div v-else class="flex flex-col gap-2">
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            HTML Email Preview
          </span>
          <label class="inline-flex items-center gap-1.5 text-xs text-surface-600 cursor-pointer">
            <Checkbox
              v-model="useBrandedHtml"
              binary
              input-id="composer-branded-html-preview"
              @change="refreshHtmlPreview"
            />
            <span>Branded brokerage header &amp; footer</span>
          </label>
        </div>
        <div
          class="rounded-[2px] border border-surface-200 bg-surface-50 overflow-hidden"
          style="min-height: 290px"
        >
          <div
            v-if="htmlPreviewLoading"
            class="flex items-center justify-center h-[290px] text-xs text-surface-500 gap-2"
          >
            <i class="pi pi-spin pi-spinner" />
            <span>Rendering preview…</span>
          </div>
          <iframe
            v-else
            :srcdoc="renderedHtmlPreview"
            sandbox=""
            title="Email HTML preview"
            class="w-full h-[310px] border-0 bg-white block"
          />
        </div>
      </div>

      <!-- Attachments panel -->
      <div
        v-if="hasAttachmentControls"
        class="rounded-[2px] border border-surface-200 bg-surface-50 p-2.5 flex flex-col gap-2"
      >
        <div class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-1.5">
            <i class="pi pi-paperclip text-xs text-surface-500" />
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Attachments
            </span>
            <span class="text-xs text-surface-400 tabular-nums">({{ totalAttachmentCount }})</span>
          </div>
          <Button
            v-if="customerCode && allowDocumentPicker"
            :label="showDocPicker ? 'Done' : 'Attach Client Document'"
            icon="pi pi-plus"
            severity="secondary"
            text
            size="small"
            :loading="loadingDocuments"
            @click="toggleDocPicker"
          />
        </div>

        <!-- Attached items list -->
        <div v-if="totalAttachmentCount > 0" class="flex flex-wrap gap-1.5">
          <span
            v-if="quoteProposal"
            class="inline-flex items-center gap-1.5 rounded-[4px] border border-primary-200 bg-primary-50 px-2.5 py-1 text-xs font-medium text-primary-900"
          >
            <i class="pi pi-file-pdf text-primary-600 text-xs" />
            <span class="truncate max-w-[260px]">
              {{ quoteProposalFilename || "Quote Proposal PDF" }}
            </span>
          </span>

          <span
            v-for="doc in selectedDocuments"
            :key="doc.id"
            class="inline-flex items-center gap-1.5 rounded-[4px] border border-surface-200 bg-surface-0 px-2.5 py-1 text-xs text-surface-800"
          >
            <i class="pi pi-file text-surface-400 text-xs" />
            <span class="truncate max-w-[220px]">{{ doc.filename }}</span>
            <button
              type="button"
              class="text-surface-400 hover:text-surface-700 cursor-pointer border-0 bg-transparent p-0 leading-none"
              aria-label="Remove attachment"
              @click="removeDocument(doc.id)"
            >
              <i class="pi pi-times text-[10px]" />
            </button>
          </span>
        </div>

        <p v-else class="m-0 text-xs text-surface-500">
          No attachments selected. Attachments embed automatically into Outlook
          <code>.eml</code> drafts and In-App sends.
        </p>

        <!-- Account document picker -->
        <div
          v-if="showDocPicker"
          class="rounded-[2px] border border-surface-200 bg-surface-0 max-h-40 overflow-y-auto divide-y divide-surface-100"
        >
          <div v-if="accountDocuments.length === 0" class="p-3 text-xs text-surface-500">
            No documents stored on this account yet.
          </div>
          <label
            v-for="doc in accountDocuments"
            :key="doc.id"
            class="flex items-center gap-2.5 px-3 py-1.5 text-xs hover:bg-surface-50 cursor-pointer"
          >
            <Checkbox
              :model-value="selectedDocumentIds.includes(doc.id)"
              binary
              @update:model-value="toggleDocument(doc.id)"
            />
            <span class="flex-1 truncate font-medium text-surface-800">{{ doc.filename }}</span>
            <span v-if="doc.category?.name" class="text-[11px] text-surface-400 shrink-0">
              {{ doc.category.name }}
            </span>
          </label>
        </div>

        <p v-if="totalAttachmentCount > 0" class="m-0 text-[11px] text-surface-500">
          <i class="pi pi-info-circle text-surface-400 mr-1" />
          <strong>Download Outlook Draft (.eml)</strong> embeds all PDFs &amp; HTML formatting
          directly into Classic Outlook. Outlook Web / Mailto links do not support browser file
          attachments.
        </p>
      </div>

      <!-- Optional custom slot (e.g. Prospect follow-up toggle) -->
      <slot name="extra-options" />
    </div>

    <template #footer>
      <div class="flex flex-wrap items-center justify-between gap-3 w-full">
        <div class="flex items-center gap-2">
          <label
            v-if="customerCode"
            class="inline-flex items-center gap-1.5 text-xs text-surface-600 cursor-pointer"
          >
            <Checkbox v-model="logToActivity" binary input-id="composer-log-activity" />
            <span>Log to Account Activity</span>
          </label>
        </div>

        <div class="flex flex-wrap items-center justify-end gap-1.5">
          <Button label="Cancel" severity="secondary" text size="small" @click="visible = false" />
          <Button
            label="Copy Formatted"
            icon="pi pi-copy"
            severity="secondary"
            outlined
            size="small"
            :loading="copyingFormatted"
            :disabled="!form.subject.trim() && !form.body.trim()"
            v-tooltip.top="'Copies branded HTML + plain text for pasting into Outlook Web or New Outlook'"
            @click="copyDraft"
          />
          <Button
            label="Outlook Web"
            icon="pi pi-external-link"
            :severity="primaryMethod === 'outlook_web' ? undefined : 'secondary'"
            :outlined="primaryMethod !== 'outlook_web'"
            size="small"
            :disabled="!form.subject.trim() && !form.body.trim()"
            @click="openInOutlookWeb"
          />
          <Button
            :label="hasOutlookClassic && primaryDesktopAttachment ? 'Open in Outlook' : 'Mail App'"
            icon="pi pi-envelope"
            :severity="primaryMethod === 'mailto' ? undefined : 'secondary'"
            :outlined="primaryMethod !== 'mailto'"
            size="small"
            :loading="desktopBusy"
            :disabled="!form.to.trim() || desktopBusy"
            @click="openInMailApp"
          />
          <Button
            :label="hasOutlookClassic ? 'Open Outlook Draft' : 'Outlook Draft (.eml)'"
            :icon="hasOutlookClassic ? 'pi pi-external-link' : 'pi pi-download'"
            :severity="primaryMethod === 'outlook_eml' ? undefined : 'secondary'"
            :outlined="primaryMethod !== 'outlook_eml'"
            size="small"
            :loading="exportingEml"
            :disabled="!form.subject.trim() || exportingEml"
            @click="downloadOutlookEml"
          />
          <Button
            v-if="capabilities?.smtp_configured"
            label="Send In-App"
            icon="pi pi-send"
            :severity="primaryMethod === 'smtp' ? undefined : 'secondary'"
            :outlined="primaryMethod !== 'smtp'"
            size="small"
            :loading="sendingSmtp"
            :disabled="!form.to.trim() || !form.subject.trim() || !form.body.trim() || sendingSmtp"
            @click="sendInApp"
          />
        </div>
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import SelectButton from "primevue/selectbutton";
import Textarea from "primevue/textarea";
import { useToast } from "primevue/usetoast";

import { api } from "@/services/api";
import { documentsApi, type ClientDocument } from "@/services/documentsApi";
import {
  EMAIL_CATEGORIES,
  buildOutlookWebComposeUrl,
  emailTemplatesApi,
  type EmailAiAssistRequest,
  type EmailCategory,
  type EmailDeliveryCapabilities,
  type EmailQuoteProposalAttachment,
  type EmailTemplate,
} from "@/services/emailTemplatesApi";
import {
  copyFormattedEmail,
  deliverEmlBlob,
  getPreferredEmailMethod,
  openMailto,
  type PreferredEmailMethod,
} from "@/utils/emailDelivery";
import { blobToBase64, canOpenOutlookClassic, openOutlookCompose } from "@/utils/platform";

export interface RecipientSuggestion {
  label: string;
  email: string;
}

const props = withDefaults(
  defineProps<{
    customerCode?: string | null | undefined;
    clientName?: string | undefined;
    initialTo?: string | undefined;
    recipientSuggestions?: RecipientSuggestion[] | undefined;
    policyId?: number | null | undefined;
    defaultCategory?: EmailCategory | null | undefined;
    initialTemplateKey?: string | null | undefined;
    initialSubject?: string | undefined;
    initialBody?: string | undefined;
    extraContext?: Record<string, unknown> | null | undefined;
    initialDocument?: { id: number; filename: string } | null | undefined;
    quoteProposal?: EmailQuoteProposalAttachment | null | undefined;
    quoteProposalFilename?: string | null | undefined;
    allowDocumentPicker?: boolean | undefined;
    headerTitle?: string | undefined;
  }>(),
  {
    customerCode: null,
    clientName: "",
    initialTo: "",
    recipientSuggestions: () => [],
    policyId: null,
    defaultCategory: null,
    initialTemplateKey: null,
    initialSubject: "",
    initialBody: "",
    extraContext: null,
    initialDocument: null,
    quoteProposal: null,
    quoteProposalFilename: null,
    allowDocumentPicker: true,
    headerTitle: "",
  },
);

const emit = defineEmits<{
  sent: [
    payload: {
      deliveryMethod: string;
      emailLogId?: number | null | undefined;
      activityId?: number | null | undefined;
    },
  ];
}>();

const visible = defineModel<boolean>("visible", { required: true });
let toast: ReturnType<typeof useToast> | null = null;
try {
  toast = useToast();
} catch {
  toast = null;
}
const hasOutlookClassic = canOpenOutlookClassic();

const form = ref({
  to: "",
  ccText: "",
  bccText: "",
  subject: "",
  body: "",
});

const showCcBcc = ref(false);
const useBrandedHtml = ref(true);
const logToActivity = ref(true);

const editorView = ref<"edit" | "preview">("edit");
const viewModeOptions = [
  { label: "Compose", value: "edit" },
  { label: "HTML Preview", value: "preview" },
];
const renderedHtmlPreview = ref("");
const htmlPreviewLoading = ref(false);

// Capabilities & templates
const capabilities = ref<EmailDeliveryCapabilities | null>(null);
const templates = ref<EmailTemplate[]>([]);
const loadingTemplates = ref(false);
const selectedCategoryFilter = ref<string>("all");
const selectedTemplateKey = ref<string | null>(null);
const previewLoading = ref(false);

// Gemini assist
const showAiBar = ref(false);
const aiInstruction = ref("");
const aiLoadingMode = ref<EmailAiAssistRequest["mode"] | null>(null);
const aiBusy = computed(() => aiLoadingMode.value !== null);

// Attachments
const accountDocuments = ref<ClientDocument[]>([]);
const loadingDocuments = ref(false);
const showDocPicker = ref(false);
const selectedDocumentIds = ref<number[]>([]);
const extraKnownDocs = ref<Record<number, { id: number; filename: string }>>({});

// Delivery action states
const sendingSmtp = ref(false);
const exportingEml = ref(false);
const desktopBusy = ref(false);
const copyingFormatted = ref(false);
const preferredMethod = ref<PreferredEmailMethod>(getPreferredEmailMethod());

const primaryMethod = computed<PreferredEmailMethod>(() => {
  if (preferredMethod.value === "smtp" && !capabilities.value?.smtp_configured) {
    return "outlook_eml";
  }
  return preferredMethod.value;
});

const resolvedHeader = computed(() => {
  if (props.headerTitle) return props.headerTitle;
  return props.clientName ? `Compose Email — ${props.clientName}` : "Compose Email";
});

const categoryFilterOptions = computed(() => [
  { label: "All Categories", value: "all" },
  ...EMAIL_CATEGORIES,
]);

const filteredTemplateOptions = computed(() => {
  const cat = selectedCategoryFilter.value;
  return templates.value
    .filter((t) => cat === "all" || (t.category || "general") === cat)
    .map((t) => ({
      label: t.name,
      value: t.key,
    }));
});

const resolvedSuggestions = computed<RecipientSuggestion[]>(() => {
  const seen = new Set<string>();
  const out: RecipientSuggestion[] = [];
  for (const item of props.recipientSuggestions ?? []) {
    const email = (item.email || "").trim();
    if (!email || seen.has(email.toLowerCase())) continue;
    seen.add(email.toLowerCase());
    out.push({ label: item.label || email, email });
  }
  return out;
});

const unresolvedVariables = computed<string[]>(() => {
  const combined = `${form.value.subject}\n${form.value.body}`;
  const matches = combined.match(/\{[a-zA-Z0-9_]+\}/g) ?? [];
  return Array.from(new Set(matches));
});

const selectedDocuments = computed(() => {
  const docMap = new Map<number, { id: number; filename: string }>();
  for (const d of accountDocuments.value) {
    docMap.set(d.id, { id: d.id, filename: d.filename });
  }
  for (const [idStr, d] of Object.entries(extraKnownDocs.value)) {
    const id = Number(idStr);
    if (!docMap.has(id)) docMap.set(id, d);
  }
  return selectedDocumentIds.value
    .map((id) => docMap.get(id))
    .filter((d): d is { id: number; filename: string } => Boolean(d));
});

const totalAttachmentCount = computed(
  () => selectedDocuments.value.length + (props.quoteProposal ? 1 : 0),
);

const hasAttachmentControls = computed(
  () => Boolean(props.quoteProposal) || Boolean(props.initialDocument) || Boolean(props.customerCode && props.allowDocumentPicker),
);

const primaryDesktopAttachment = computed(() => selectedDocuments.value[0] ?? null);

function parseEmailList(raw: string): string[] {
  return raw
    .split(/[;,]/)
    .map((s) => s.trim())
    .filter(Boolean);
}

function onSuggestionClick(event: MouseEvent, email: string) {
  if (event.shiftKey) {
    showCcBcc.value = true;
    const current = parseEmailList(form.value.ccText);
    if (!current.some((e) => e.toLowerCase() === email.toLowerCase())) {
      current.push(email);
      form.value.ccText = current.join(", ");
    }
    return;
  }
  form.value.to = email;
}

function toggleDocument(docId: number) {
  if (selectedDocumentIds.value.includes(docId)) {
    selectedDocumentIds.value = selectedDocumentIds.value.filter((id) => id !== docId);
  } else {
    selectedDocumentIds.value = [...selectedDocumentIds.value, docId];
  }
}

function removeDocument(docId: number) {
  selectedDocumentIds.value = selectedDocumentIds.value.filter((id) => id !== docId);
}

async function toggleDocPicker() {
  showDocPicker.value = !showDocPicker.value;
  if (showDocPicker.value && props.customerCode && accountDocuments.value.length === 0) {
    loadingDocuments.value = true;
    try {
      accountDocuments.value = await documentsApi.list(props.customerCode);
    } catch {
      toast?.add({
        severity: "warn",
        summary: "Documents unavailable",
        detail: "Could not load account documents.",
        life: 3500,
      });
    } finally {
      loadingDocuments.value = false;
    }
  }
}

async function loadInitialData() {
  const tasks: Promise<unknown>[] = [];

  if (!capabilities.value) {
    tasks.push(
      emailTemplatesApi
        .getDeliveryCapabilities()
        .then((res) => {
          capabilities.value = res.data;
        })
        .catch(() => {
          /* non-fatal */
        }),
    );
  }

  if (templates.value.length === 0) {
    loadingTemplates.value = true;
    tasks.push(
      emailTemplatesApi
        .getAll({ per_page: 200 })
        .then((res) => {
          templates.value = res.data.data;
        })
        .catch(() => {
          /* non-fatal */
        })
        .finally(() => {
          loadingTemplates.value = false;
        }),
    );
  }

  await Promise.all(tasks);
}

watch(visible, async (open) => {
  if (!open) return;
  editorView.value = "edit";
  showDocPicker.value = false;
  showCcBcc.value = false;
  logToActivity.value = Boolean(props.customerCode);
  preferredMethod.value = getPreferredEmailMethod();

  form.value = {
    to: props.initialTo || resolvedSuggestions.value[0]?.email || "",
    ccText: "",
    bccText: "",
    subject: props.initialSubject || "",
    body: props.initialBody || "",
  };

  selectedCategoryFilter.value = props.defaultCategory ?? "all";
  selectedTemplateKey.value = props.initialTemplateKey ?? null;

  accountDocuments.value = [];
  extraKnownDocs.value = {};
  selectedDocumentIds.value = [];
  if (props.initialDocument) {
    extraKnownDocs.value[props.initialDocument.id] = props.initialDocument;
    selectedDocumentIds.value = [props.initialDocument.id];
  }

  await loadInitialData();

  if (props.initialTemplateKey && !props.initialBody) {
    await onTemplateChange();
  }
});

async function onTemplateChange() {
  if (!selectedTemplateKey.value) {
    return;
  }
  previewLoading.value = true;
  try {
    const res = await emailTemplatesApi.preview(selectedTemplateKey.value, {
      customer_code: props.customerCode ?? undefined,
      policy_id: props.policyId ?? undefined,
      use_sample_data: !props.customerCode && !props.policyId,
      extra_context: props.extraContext,
      use_branded_html: useBrandedHtml.value,
    });
    form.value.subject = res.data.subject;
    form.value.body = res.data.body;
    renderedHtmlPreview.value = res.data.html_body || "";
  } catch {
    const tpl = templates.value.find((t) => t.key === selectedTemplateKey.value);
    if (tpl) {
      form.value.subject = tpl.subject;
      form.value.body = tpl.body;
    }
  } finally {
    previewLoading.value = false;
  }
}

async function refreshHtmlPreview() {
  htmlPreviewLoading.value = true;
  try {
    const res = await emailTemplatesApi.renderAdHoc({
      subject: form.value.subject,
      body: form.value.body,
      customer_code: props.customerCode ?? undefined,
      policy_id: props.policyId ?? undefined,
      use_sample_data: false,
      extra_context: props.extraContext,
      use_branded_html: useBrandedHtml.value,
    });
    renderedHtmlPreview.value = res.data.html_body || "";
  } catch {
    renderedHtmlPreview.value = "<p style='font-family:sans-serif;padding:16px'>Could not render preview.</p>";
  } finally {
    htmlPreviewLoading.value = false;
  }
}

function onViewModeChange() {
  if (editorView.value === "preview") {
    refreshHtmlPreview();
  }
}

async function runAiAssist(mode: EmailAiAssistRequest["mode"]) {
  aiLoadingMode.value = mode;
  try {
    const res = await emailTemplatesApi.aiAssist({
      mode,
      instruction: aiInstruction.value.trim(),
      subject: form.value.subject,
      body: form.value.body,
      category: (props.defaultCategory ?? "general") as EmailAiAssistRequest["category"],
      tone: mode === "friendlier" ? "warm" : "professional",
      customer_code: props.customerCode ?? undefined,
      policy_id: props.policyId ?? undefined,
      preserve_variables: false,
    });
    if (res.data.subject) form.value.subject = res.data.subject;
    if (res.data.body) form.value.body = res.data.body;
    if (editorView.value === "preview") {
      await refreshHtmlPreview();
    }
    toast?.add({
      severity: "success",
      summary: "Gemini draft ready",
      detail: "Review and edit the message before sending.",
      life: 2500,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast?.add({
      severity: "error",
      summary: "Gemini Assist failed",
      detail: e.response?.data?.error ?? e.message ?? "Could not generate email draft.",
      life: 4500,
    });
  } finally {
    aiLoadingMode.value = null;
  }
}

async function logExternalIfChecked(
  deliveryMethod: "outlook_web" | "outlook_desktop" | "mailto" | "copied",
) {
  if (!logToActivity.value || !props.customerCode) return null;
  try {
    const res = await emailTemplatesApi.logExternal({
      delivery_method: deliveryMethod,
      to_email: form.value.to.trim(),
      cc_emails: parseEmailList(form.value.ccText),
      bcc_emails: parseEmailList(form.value.bccText),
      subject: form.value.subject.trim() || "(No subject)",
      body: form.value.body,
      customer_code: props.customerCode,
      policy_id: props.policyId ?? undefined,
      template_key: selectedTemplateKey.value ?? undefined,
      attachments: [
        ...(props.quoteProposal
          ? [{ filename: props.quoteProposalFilename || "Quote_Proposal.pdf", source: "quote_proposal" }]
          : []),
        ...selectedDocuments.value.map((d) => ({
          filename: d.filename,
          document_id: d.id,
          source: "document",
        })),
      ],
      log_activity: true,
    });
    return res.data;
  } catch {
    return null;
  }
}

async function sendInApp() {
  sendingSmtp.value = true;
  try {
    const res = await emailTemplatesApi.send({
      to_email: form.value.to.trim(),
      cc_emails: parseEmailList(form.value.ccText),
      bcc_emails: parseEmailList(form.value.bccText),
      subject: form.value.subject.trim(),
      body: form.value.body.trim(),
      customer_code: props.customerCode ?? undefined,
      policy_id: props.policyId ?? undefined,
      template_key: selectedTemplateKey.value ?? undefined,
      document_ids: selectedDocumentIds.value,
      quote_proposal: props.quoteProposal ?? undefined,
      use_branded_html: useBrandedHtml.value,
      log_activity: logToActivity.value,
    });
    toast?.add({
      severity: "success",
      summary: "Email sent",
      detail: res.data.message || `Email sent to ${form.value.to.trim()}`,
      life: 3500,
    });
    emit("sent", {
      deliveryMethod: "smtp",
      emailLogId: res.data.email_log_id,
      activityId: res.data.activity_id,
    });
    visible.value = false;
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast?.add({
      severity: "error",
      summary: "Send failed",
      detail: e.response?.data?.error ?? e.message ?? "Could not send email.",
      life: 5000,
    });
  } finally {
    sendingSmtp.value = false;
  }
}

async function downloadOutlookEml() {
  exportingEml.value = true;
  try {
    const res = await emailTemplatesApi.exportEml({
      to_email: form.value.to.trim(),
      cc_emails: parseEmailList(form.value.ccText),
      bcc_emails: parseEmailList(form.value.bccText),
      subject: form.value.subject.trim(),
      body: form.value.body,
      customer_code: props.customerCode ?? undefined,
      policy_id: props.policyId ?? undefined,
      template_key: selectedTemplateKey.value ?? undefined,
      document_ids: selectedDocumentIds.value,
      quote_proposal: props.quoteProposal ?? undefined,
      use_branded_html: useBrandedHtml.value,
      log_activity: logToActivity.value,
    });

    const blob = new Blob([res.data], { type: "message/rfc822" });
    const disposition = String(res.headers?.["content-disposition"] ?? "");
    const match = disposition.match(/filename="?([^"]+)"?/i);
    const filename = match?.[1] || "email_draft.eml";

    const mode = await deliverEmlBlob(filename, blob);

    toast?.add({
      severity: "success",
      summary: mode === "opened" ? "Opened Outlook draft" : "Outlook draft downloaded",
      detail:
        mode === "opened"
          ? "Outlook draft opened with formatting and attachments ready to send."
          : `Double-click ${filename} to open it in Outlook with formatting and attachments ready to send.`,
      life: 5000,
    });
    emit("sent", { deliveryMethod: "outlook_eml" });
    visible.value = false;
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast?.add({
      severity: "error",
      summary: "Export failed",
      detail: e.response?.data?.error ?? e.message ?? "Could not generate Outlook .eml draft.",
      life: 5000,
    });
  } finally {
    exportingEml.value = false;
  }
}

async function openInOutlookWeb() {
  const url = buildOutlookWebComposeUrl({
    to: form.value.to.trim(),
    cc: parseEmailList(form.value.ccText),
    bcc: parseEmailList(form.value.bccText),
    subject: form.value.subject.trim(),
    body: form.value.body.trim(),
  });
  window.open(url, "_blank", "noopener,noreferrer");
  const logged = await logExternalIfChecked("outlook_web");
  toast?.add({
    severity: "info",
    summary: "Opened in Outlook Web",
    detail:
      totalAttachmentCount.value > 0
        ? "Note: attach downloaded PDFs manually in Outlook Web, or use Outlook Draft (.eml)."
        : "Compose window opened in Outlook on the web.",
    life: 4000,
  });
  emit("sent", {
    deliveryMethod: "outlook_web",
    emailLogId: logged?.email_log_id,
    activityId: logged?.activity_id,
  });
  visible.value = false;
}

async function openInMailApp() {
  if (hasOutlookClassic && primaryDesktopAttachment.value) {
    desktopBusy.value = true;
    try {
      const response = await api.get(`/documents/${primaryDesktopAttachment.value.id}/download`, {
        responseType: "blob",
      });
      const fileData = await blobToBase64(response.data as Blob);
      await openOutlookCompose({
        to: form.value.to.trim(),
        subject: form.value.subject.trim(),
        body: form.value.body.trim(),
        fileName: primaryDesktopAttachment.value.filename,
        fileData,
      });
      const logged = await logExternalIfChecked("outlook_desktop");
      emit("sent", {
        deliveryMethod: "outlook_desktop",
        emailLogId: logged?.email_log_id,
        activityId: logged?.activity_id,
      });
      visible.value = false;
      return;
    } catch (err) {
      toast?.add({
        severity: "warn",
        summary: "Could not open Outlook automatically",
        detail: String(err),
        life: 6000,
      });
      return;
    } finally {
      desktopBusy.value = false;
    }
  }

  try {
    await openMailto(form.value.to.trim(), form.value.subject.trim(), form.value.body.trim());
    const logged = await logExternalIfChecked("mailto");
    emit("sent", {
      deliveryMethod: "mailto",
      emailLogId: logged?.email_log_id,
      activityId: logged?.activity_id,
    });
    visible.value = false;
  } catch (err) {
    toast?.add({
      severity: "error",
      summary: "Could not open email client",
      detail: String(err),
      life: 5000,
    });
  }
}

async function copyDraft() {
  copyingFormatted.value = true;
  try {
    let htmlBody = renderedHtmlPreview.value;
    if (!htmlBody && form.value.body.trim()) {
      try {
        const res = await emailTemplatesApi.renderAdHoc({
          subject: form.value.subject,
          body: form.value.body,
          customer_code: props.customerCode ?? null,
          policy_id: props.policyId ?? null,
          use_sample_data: false,
          extra_context: props.extraContext ?? null,
          use_branded_html: useBrandedHtml.value,
        });
        htmlBody = res.data.html_body || "";
        renderedHtmlPreview.value = htmlBody;
      } catch {
        htmlBody = "";
      }
    }
    const mode = await copyFormattedEmail(form.value.body, htmlBody || null);
    const logged = await logExternalIfChecked("copied");
    toast?.add({
      severity: "success",
      summary: mode === "rich" ? "Formatted email copied" : "Copied to clipboard",
      detail:
        mode === "rich"
          ? "Press Ctrl+V in Outlook Web or New Outlook to paste with full formatting."
          : "Email body copied as plain text.",
      life: 3000,
    });
    emit("sent", {
      deliveryMethod: "copied",
      emailLogId: logged?.email_log_id,
      activityId: logged?.activity_id,
    });
  } catch {
    toast?.add({
      severity: "error",
      summary: "Copy failed",
      detail: "Clipboard access was blocked by the browser.",
      life: 3500,
    });
  } finally {
    copyingFormatted.value = false;
  }
}

function onHide() {
  aiInstruction.value = "";
  showAiBar.value = false;
  editorView.value = "edit";
}
</script>

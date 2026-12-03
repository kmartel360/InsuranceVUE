<template>
  <Dialog
    v-model:visible="visible"
    header="Log Email to Activities"
    :style="{ width: '680px', maxWidth: '96vw' }"
    modal
    data-testid="email-intake-dialog"
    @hide="reset"
  >
    <div class="space-y-4 pt-1">
      <!-- Mode Toggle (File Drop vs Quick Paste) -->
      <div class="flex items-center justify-between gap-2 flex-wrap">
        <div class="inline-flex rounded border border-surface-200 bg-surface-50 p-0.5 text-xs">
          <button
            type="button"
            class="px-3 py-1 rounded-[2px] font-medium transition-colors cursor-pointer"
            :class="
              mode === 'file'
                ? 'bg-primary text-primary-contrast'
                : 'text-surface-600 hover:bg-surface-100'
            "
            @click="mode = 'file'"
          >
            <i class="pi pi-envelope mr-1 text-[11px]" />
            .eml / .msg File
          </button>
          <button
            type="button"
            class="px-3 py-1 rounded-[2px] font-medium transition-colors cursor-pointer"
            :class="
              mode === 'paste'
                ? 'bg-primary text-primary-contrast'
                : 'text-surface-600 hover:bg-surface-100'
            "
            @click="mode = 'paste'"
          >
            <i class="pi pi-align-left mr-1 text-[11px]" />
            Quick Paste
          </button>
        </div>
        <span v-if="parsing" class="text-xs text-primary flex items-center gap-1.5">
          <i class="pi pi-spin pi-spinner" />
          Parsing email &amp; matching client…
        </span>
      </div>

      <!-- FILE MODE: Dropzone / File Summary -->
      <template v-if="mode === 'file'">
        <div
          v-if="!parsedEmail"
          class="border-2 border-dashed rounded-[2px] p-6 text-center cursor-pointer transition-colors"
          :class="
            dragOver
              ? 'border-primary bg-primary/[0.04]'
              : 'border-surface-300 hover:border-primary/60 hover:bg-surface-50'
          "
          @click="fileInput?.click()"
          @dragover.prevent="dragOver = true"
          @dragleave.prevent="dragOver = false"
          @drop.prevent="onDropInDialog"
        >
          <i class="pi pi-envelope text-3xl text-surface-400 mb-2 block" />
          <p class="text-sm text-surface-700 font-medium m-0">
            Drop an .eml or .msg email here, or click to browse
          </p>
          <p class="text-xs text-surface-400 m-0 mt-1">
            Automatically matches the client &amp; policy and lets you save attachments to Documents.
          </p>
        </div>

        <div
          v-else
          class="rounded border border-surface-200 bg-surface-50/70 p-3 text-xs space-y-1.5"
        >
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <div class="font-semibold text-sm text-surface-900 break-words">
                {{ parsedEmail.subject }}
              </div>
              <div class="text-surface-600 mt-0.5">
                <span class="font-medium">From:</span>
                {{
                  parsedEmail.from_name
                    ? `${parsedEmail.from_name} <${parsedEmail.from_email}>`
                    : parsedEmail.from_email || "Unknown"
                }}
              </div>
              <div v-if="parsedEmail.to_emails.length" class="text-surface-500">
                <span class="font-medium">To:</span> {{ parsedEmail.to_emails.join(", ") }}
              </div>
              <div v-if="parsedEmail.sent_at" class="text-surface-500 tabular-nums">
                <span class="font-medium">Sent:</span> {{ formatDate(parsedEmail.sent_at) }}
              </div>
            </div>
            <Button
              label="Change File"
              icon="pi pi-refresh"
              text
              size="small"
              severity="secondary"
              @click="clearFile"
            />
          </div>

          <details v-if="parsedEmail.body_text" class="pt-1">
            <summary class="cursor-pointer text-primary font-medium select-none">
              Preview email body
            </summary>
            <pre
              class="mt-1.5 max-h-40 overflow-y-auto whitespace-pre-wrap rounded border border-surface-200 bg-surface-0 p-2 font-sans text-xs text-surface-700 m-0"
              >{{ parsedEmail.body_text }}</pre
            >
          </details>
        </div>

        <input
          ref="fileInput"
          type="file"
          class="hidden"
          accept=".eml,.msg"
          @change="onFilePicked"
        />
      </template>

      <!-- PASTE MODE -->
      <template v-else>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              From Email
            </label>
            <InputText
              v-model="manualFromEmail"
              size="small"
              class="w-full"
              placeholder="client@example.com"
              @blur="refreshSelectedAccountEnrichment"
            />
          </div>
          <div>
            <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              Subject <span class="text-red-500">*</span>
            </label>
            <InputText
              v-model="manualSubject"
              size="small"
              class="w-full"
              placeholder="e.g. RE: Renewal confirmation"
            />
          </div>
        </div>
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Email Body <span class="text-red-500">*</span>
          </label>
          <Textarea
            v-model="manualBodyText"
            rows="4"
            class="w-full"
            size="small"
            placeholder="Paste the email text here..."
          />
        </div>
      </template>

      <!-- MATCHING & ACCOUNT SELECTION -->
      <div class="rounded border border-surface-200 p-3 space-y-3">
        <div class="flex items-center justify-between gap-2 flex-wrap">
          <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
            Account &amp; Policy <span class="text-red-500">*</span>
          </span>
          <Tag
            v-if="activeMatchBadge"
            :value="activeMatchBadge.label"
            :severity="activeMatchBadge.severity"
            class="text-[11px]"
          />
        </div>

        <!-- Suggested matches pills (when parsed found 1+ candidates) -->
        <div v-if="matches.length > 0" class="flex flex-wrap gap-1.5">
          <button
            v-for="m in matches"
            :key="m.customer_code"
            type="button"
            class="inline-flex items-center gap-1.5 rounded border px-2 py-1 text-xs transition-colors cursor-pointer"
            :class="
              selectedCustomerCode === m.customer_code
                ? 'border-primary bg-primary/10 text-primary font-semibold'
                : 'border-surface-200 bg-surface-0 text-surface-700 hover:border-primary/40'
            "
            @click="selectMatchCandidate(m)"
          >
            <span>{{ m.account_name }} ({{ m.customer_code }})</span>
            <span class="text-[10px] opacity-75">· {{ m.match_reasons[0] ?? m.confidence }}</span>
          </button>
        </div>

        <!-- Search & select any Account -->
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label class="block text-xs text-surface-500 mb-1">
              {{ matches.length > 0 ? "Or search another account" : "Search & select account" }}
            </label>
            <AutoComplete
              v-model="accountSearchQuery"
              :suggestions="accountSuggestions"
              option-label="label"
              placeholder="Type name or 6-digit code..."
              size="small"
              class="w-full"
              input-class="w-full"
              data-testid="email-intake-account-search"
              @complete="searchAccounts"
              @item-select="onAccountAutocompleteSelect"
            />
            <div v-if="selectedAccountContext" class="mt-1 text-xs text-surface-700 font-medium">
              Selected: {{ selectedAccountContext.account_name }} ({{
                selectedAccountContext.customer_code
              }})
            </div>
          </div>

          <div>
            <label class="block text-xs text-surface-500 mb-1">Policy (optional)</label>
            <Select
              v-model="selectedPolicyId"
              :options="policyOptions"
              option-label="label"
              option-value="value"
              placeholder="Account-level (no specific policy)"
              size="small"
              class="w-full"
              show-clear
              :disabled="!selectedAccountContext"
              :loading="loadingEnrichment"
            />
          </div>
        </div>

        <!-- Duplicate Warning -->
        <Message
          v-if="selectedAccountContext?.duplicate_log_id"
          severity="warn"
          :closable="false"
          class="text-xs"
        >
          This exact email was already logged on this account
          <template v-if="selectedAccountContext.duplicate_logged_at">
            ({{ formatDate(selectedAccountContext.duplicate_logged_at) }})
          </template>
          . You can cancel or log again if needed.
        </Message>

        <!-- CONTACT ENRICHMENT BOX (when sender email/phone isn't on the selected Account/Member) -->
        <div
          v-if="
            selectedAccountContext &&
            (selectedAccountContext.missing_emails.length > 0 ||
              selectedAccountContext.missing_phones.length > 0)
          "
          data-testid="email-intake-contact-enrichment"
          class="rounded border border-emerald-200 bg-emerald-50/60 dark:border-emerald-800/60 dark:bg-emerald-950/30 p-3 space-y-2.5"
        >
          <div class="flex items-center gap-1.5 text-xs font-semibold text-emerald-900 dark:text-emerald-200">
            <i class="pi pi-user-plus text-emerald-600" />
            <span>Update customer contact info from this email</span>
          </div>

          <div
            v-if="selectedAccountContext.missing_emails.length > 0"
            class="flex flex-col gap-2"
          >
            <label class="flex items-center gap-2 text-xs text-surface-800 cursor-pointer">
              <Checkbox v-model="saveMissingEmail" binary />
              <span>
                Add
                <strong class="font-semibold">{{ chosenMissingEmail }}</strong>
                to customer emails
              </span>
            </label>

            <div v-if="saveMissingEmail" class="grid grid-cols-1 sm:grid-cols-3 gap-2 pl-6">
              <Select
                v-if="selectedAccountContext.missing_emails.length > 1"
                v-model="chosenMissingEmail"
                :options="selectedAccountContext.missing_emails"
                size="small"
                class="w-full text-xs"
              />
              <Select
                v-model="contactTargetMemberId"
                :options="memberTargetOptions"
                option-label="label"
                option-value="value"
                size="small"
                class="w-full text-xs"
                placeholder="Save to..."
              />
              <Select
                v-model="contactEmailType"
                :options="emailTypeOptions"
                option-label="label"
                option-value="value"
                size="small"
                class="w-full text-xs"
              />
            </div>
          </div>

          <div v-if="selectedAccountContext.missing_phones.length > 0" class="flex items-center gap-2">
            <label class="flex items-center gap-2 text-xs text-surface-700 cursor-pointer">
              <Checkbox v-model="saveMissingPhone" binary />
              <span>
                Also add signature phone
                <strong class="font-semibold">{{ selectedAccountContext.missing_phones[0] }}</strong>
              </span>
            </label>
          </div>
        </div>
      </div>

      <!-- ACTIVITY SETTINGS (Default Closed, toggleable to Open + follow-up date) -->
      <div class="rounded border border-surface-200 p-3 space-y-3">
        <div class="flex items-center justify-between gap-2 flex-wrap">
          <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
            Activity Timeline Entry
          </span>
          <div class="inline-flex rounded border border-surface-200 bg-surface-50 p-0.5 text-xs">
            <button
              type="button"
              class="px-2.5 py-0.5 rounded-[2px] font-medium cursor-pointer"
              :class="
                activityStatus === 'closed'
                  ? 'bg-surface-700 text-white'
                  : 'text-surface-600 hover:bg-surface-100'
              "
              @click="activityStatus = 'closed'"
            >
              Closed (Logged)
            </button>
            <button
              type="button"
              class="px-2.5 py-0.5 rounded-[2px] font-medium cursor-pointer"
              :class="
                activityStatus === 'open'
                  ? 'bg-amber-600 text-white'
                  : 'text-surface-600 hover:bg-surface-100'
              "
              @click="activityStatus = 'open'"
            >
              Open (Follow-Up)
            </button>
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div :class="activityStatus === 'open' ? '' : 'sm:col-span-2'">
            <label class="block text-xs text-surface-500 mb-1">Activity Title</label>
            <InputText
              v-model="activityTitle"
              size="small"
              class="w-full"
              placeholder="Email: Subject..."
            />
          </div>
          <div v-if="activityStatus === 'open'" class="grid grid-cols-2 gap-2">
            <div>
              <label class="block text-xs text-surface-500 mb-1">Follow-Up Date</label>
              <InputText v-model="followUpDate" type="date" size="small" class="w-full" />
            </div>
            <div>
              <label class="block text-xs text-surface-500 mb-1">Priority</label>
              <Select
                v-model="activityPriority"
                :options="priorityOptions"
                option-label="label"
                option-value="value"
                size="small"
                class="w-full"
              />
            </div>
          </div>
        </div>

        <div>
          <label class="block text-xs text-surface-500 mb-1">Broker Note (optional)</label>
          <Textarea
            v-model="brokerNotes"
            rows="2"
            size="small"
            class="w-full"
            placeholder="Add internal E&O context or next steps..."
            auto-resize
          />
        </div>
      </div>

      <!-- ATTACHMENTS → DOCUMENTS FILING -->
      <div
        v-if="parsedEmail && parsedEmail.attachments.length > 0"
        class="rounded border border-surface-200 p-3 space-y-2"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
            Save Attachments to Documents ({{ checkedAttachmentsCount }} /
            {{ parsedEmail.attachments.length }})
          </span>
        </div>

        <div class="space-y-2 max-h-48 overflow-y-auto">
          <div
            v-for="att in parsedEmail.attachments"
            :key="att.index"
            class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded border border-surface-200 bg-surface-50/60 px-2.5 py-2 text-xs"
          >
            <label class="flex items-center gap-2 min-w-0 cursor-pointer">
              <Checkbox
                v-model="attachmentSelections[att.index]!.checked"
                binary
                :disabled="!att.allowed_for_documents"
              />
              <div class="min-w-0">
                <div class="font-medium text-surface-900 truncate">{{ att.filename }}</div>
                <div class="text-[11px] text-surface-500">
                  {{ formatSize(att.size) }}
                  <span v-if="att.is_inline_signature_image" class="ml-1 text-amber-600">
                    · Likely email signature image
                  </span>
                  <span v-else-if="!att.allowed_for_documents" class="ml-1 text-red-500">
                    · Unsupported file type
                  </span>
                </div>
              </div>
            </label>
            <Select
              v-if="attachmentSelections[att.index]?.checked"
              v-model="attachmentSelections[att.index]!.categoryId"
              :options="categories"
              option-label="name"
              option-value="id"
              placeholder="Document category..."
              size="small"
              class="w-full sm:w-48 shrink-0 text-xs"
            />
          </div>
        </div>
      </div>

      <!-- Error -->
      <p v-if="errorMessage" class="text-xs text-red-500 m-0 flex items-center gap-1">
        <i class="pi pi-exclamation-circle" />
        {{ errorMessage }}
      </p>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" size="small" text @click="visible = false" />
      <Button
        :label="saving ? 'Logging…' : 'Log Email'"
        icon="pi pi-check"
        size="small"
        :loading="saving"
        :disabled="!canSubmit || saving || parsing"
        data-testid="email-intake-submit"
        @click="submit"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import AutoComplete, { type AutoCompleteCompleteEvent, type AutoCompleteOptionSelectEvent } from "primevue/autocomplete";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";
import { useToast } from "primevue/usetoast";
import { api } from "@/services/api";
import { getClientDocumentCategories } from "@/services/documentCategoriesApi";
import {
  CLASSIC_OUTLOOK_BROWSER_DROP_HINT,
  emailIntakeApi,
  looksLikeClassicOutlookDragText,
  type EmailAccountEnrichmentContext,
  type EmailAccountMatchCandidate,
  type ParsedEmailPayload,
} from "@/services/emailIntakeApi";
import { formatDate } from "@/utils/formatters";

interface Props {
  initialFile?: File | null;
  currentCustomerCode?: string | null;
  currentQuoteId?: number | null;
}

const props = withDefaults(defineProps<Props>(), {
  initialFile: null,
  currentCustomerCode: null,
  currentQuoteId: null,
});

const emit = defineEmits<{
  (e: "ingested", detail: { customerCode: string; activityId: number; savedDocs: number }): void;
}>();

const visible = defineModel<boolean>({ default: false });
const toast = useToast();

const mode = ref<"file" | "paste">("file");
const fileInput = ref<HTMLInputElement | null>(null);
const dragOver = ref(false);
const activeFile = ref<File | null>(null);
const parsing = ref(false);
const saving = ref(false);
const loadingEnrichment = ref(false);
const errorMessage = ref("");

const parsedEmail = ref<ParsedEmailPayload | null>(null);
const matches = ref<EmailAccountMatchCandidate[]>([]);
const selectedAccountContext = ref<EmailAccountEnrichmentContext | null>(null);
const selectedCustomerCode = ref<string | null>(null);
const selectedPolicyId = ref<number | null>(null);

// Manual account autocomplete
interface AccountSuggestion {
  customer_code: string;
  name: string;
  label: string;
}
const accountSearchQuery = ref<string | AccountSuggestion>("");
const accountSuggestions = ref<AccountSuggestion[]>([]);

// Contact enrichment selections
const saveMissingEmail = ref(false);
const chosenMissingEmail = ref("");
const contactTargetMemberId = ref<number | null>(null);
const contactEmailType = ref<"primary" | "personal" | "work" | "other">("personal");
const saveMissingPhone = ref(false);

// Activity settings (default closed per user preference)
const activityTitle = ref("");
const activityStatus = ref<"closed" | "open">("closed");
const activityPriority = ref<"low" | "medium" | "high" | "urgent">("medium");
const followUpDate = ref("");
const brokerNotes = ref("");

// Manual paste fields
const manualFromEmail = ref("");
const manualSubject = ref("");
const manualBodyText = ref("");

// Attachments → Documents
const categories = ref<Array<{ id: number; name: string }>>([]);
const attachmentSelections = ref<
  Record<number, { checked: boolean; categoryId: number | null }>
>({});

const emailTypeOptions = [
  { label: "Personal Email", value: "personal" },
  { label: "Work Email", value: "work" },
  { label: "Primary Email", value: "primary" },
  { label: "Other Email", value: "other" },
];

const priorityOptions = [
  { label: "Low", value: "low" },
  { label: "Medium", value: "medium" },
  { label: "High", value: "high" },
  { label: "Urgent", value: "urgent" },
];

const policyOptions = computed(() =>
  (selectedAccountContext.value?.policies ?? []).map((p) => ({
    value: p.id,
    label: p.label,
  })),
);

const memberTargetOptions = computed(() => [
  {
    value: null,
    label: `Account (${selectedAccountContext.value?.account_name ?? "General"})`,
  },
  ...(selectedAccountContext.value?.members ?? []).map((m) => ({
    value: m.id,
    label: `${m.name}${m.is_primary ? " (Primary)" : ""}`,
  })),
]);

const activeMatchBadge = computed<{
  label: string;
  severity: "success" | "info" | "warn" | "secondary";
} | null>(() => {
  if (!selectedCustomerCode.value) return null;
  const hit = matches.value.find((m) => m.customer_code === selectedCustomerCode.value);
  if (!hit) return { label: "Selected manually", severity: "secondary" };
  if (hit.confidence === "high") {
    return { label: hit.match_reasons[0] ?? "High-confidence match", severity: "success" };
  }
  if (hit.confidence === "medium") {
    return { label: hit.match_reasons[0] ?? "Suggested match", severity: "info" };
  }
  return { label: "Current page context", severity: "secondary" };
});

const checkedAttachmentsCount = computed(
  () => Object.values(attachmentSelections.value).filter((s) => s.checked).length,
);

const canSubmit = computed(() => {
  if (!selectedCustomerCode.value) return false;
  if (mode.value === "file") {
    if (!parsedEmail.value) return false;
    // Every checked attachment must have a category selected
    for (const sel of Object.values(attachmentSelections.value)) {
      if (sel.checked && !sel.categoryId) return false;
    }
    return true;
  }
  return manualSubject.value.trim().length > 0 && manualBodyText.value.trim().length > 0;
});

async function loadCategoriesIfNeeded() {
  if (categories.value.length > 0) return;
  try {
    const all = await getClientDocumentCategories();
    categories.value = all.filter((c) => c.is_active);
  } catch {
    // non-fatal
  }
}

function defaultCategoryId(): number | null {
  const general = categories.value.find(
    (c) =>
      c.name.toLowerCase() === "general documents" || c.name.toLowerCase() === "general forms",
  );
  return general?.id ?? categories.value[0]?.id ?? null;
}

function applyEnrichmentContext(ctx: EmailAccountEnrichmentContext, matchedPolicyId?: number | null) {
  selectedAccountContext.value = ctx;
  selectedCustomerCode.value = ctx.customer_code;
  selectedPolicyId.value =
    matchedPolicyId ?? (props.currentCustomerCode === ctx.customer_code ? props.currentQuoteId : null);

  if (ctx.missing_emails.length > 0) {
    chosenMissingEmail.value = ctx.missing_emails[0]!;
    // Auto-check save-email when the broker had to manually select the account or matched by name/policy
    saveMissingEmail.value = true;
    const primaryMember = ctx.members.find((m) => m.is_primary);
    contactTargetMemberId.value = primaryMember ? primaryMember.id : null;
  } else {
    chosenMissingEmail.value = "";
    saveMissingEmail.value = false;
    contactTargetMemberId.value = null;
  }
  saveMissingPhone.value = false;
}

function selectMatchCandidate(candidate: EmailAccountMatchCandidate) {
  applyEnrichmentContext(candidate, candidate.matched_policy_id);
  accountSearchQuery.value = `${candidate.account_name} (${candidate.customer_code})`;
}

async function handleParseFile(file: File) {
  errorMessage.value = "";
  activeFile.value = file;
  parsing.value = true;
  await loadCategoriesIfNeeded();
  try {
    const res = await emailIntakeApi.parseFile(file, {
      currentCustomerCode: props.currentCustomerCode,
      currentQuoteId: props.currentQuoteId,
    });
    parsedEmail.value = res.parsed;
    matches.value = res.matches;
    activityTitle.value = `Email: ${res.parsed.subject}`.slice(0, 256);

    const defCat = defaultCategoryId();
    const nextSel: Record<number, { checked: boolean; categoryId: number | null }> = {};
    for (const att of res.parsed.attachments) {
      nextSel[att.index] = {
        checked: att.allowed_for_documents && !att.is_inline_signature_image,
        categoryId: defCat,
      };
    }
    attachmentSelections.value = nextSel;

    if (res.matches.length > 0 && res.matches[0]) {
      selectMatchCandidate(res.matches[0]);
    } else if (props.currentCustomerCode) {
      await loadAccountEnrichment(props.currentCustomerCode);
    }
  } catch (err: unknown) {
    const msg = (err as { response?: { data?: { message?: string; error?: string } } })?.response
      ?.data;
    errorMessage.value = msg?.message ?? msg?.error ?? "Could not parse email file.";
    activeFile.value = null;
    parsedEmail.value = null;
  } finally {
    parsing.value = false;
  }
}

async function loadAccountEnrichment(customerCode: string) {
  loadingEnrichment.value = true;
  try {
    const candidateEmails = parsedEmail.value
      ? [
          parsedEmail.value.from_email,
          ...parsedEmail.value.to_emails,
          ...parsedEmail.value.cc_emails,
        ].filter(Boolean)
      : manualFromEmail.value.trim()
        ? [manualFromEmail.value.trim()]
        : [];
    const candidatePhones = parsedEmail.value?.signature_phones ?? [];
    const ctx = await emailIntakeApi.getAccountEnrichment({
      customer_code: customerCode,
      candidate_emails: candidateEmails,
      candidate_phones: candidatePhones,
      message_id: parsedEmail.value?.message_id ?? null,
      content_hash: parsedEmail.value?.content_hash ?? null,
    });
    applyEnrichmentContext(ctx);
  } catch {
    errorMessage.value = "Could not load account details.";
  } finally {
    loadingEnrichment.value = false;
  }
}

function refreshSelectedAccountEnrichment() {
  if (selectedCustomerCode.value && mode.value === "paste") {
    void loadAccountEnrichment(selectedCustomerCode.value);
  }
}

async function searchAccounts(event: AutoCompleteCompleteEvent) {
  const q = (event.query ?? "").trim();
  try {
    const { data } = await api.get("/accounts", {
      params: { search: q, per_page: 12, "filter[active]": true },
    });
    const rows = Array.isArray(data) ? data : (data.data ?? []);
    accountSuggestions.value = rows.map((a: { customer_code: string; name: string }) => ({
      customer_code: a.customer_code,
      name: a.name,
      label: `${a.name} (${a.customer_code})`,
    }));
  } catch {
    accountSuggestions.value = [];
  }
}

function onAccountAutocompleteSelect(event: AutoCompleteOptionSelectEvent) {
  const chosen = event.value as AccountSuggestion | null;
  if (!chosen?.customer_code) return;
  const existingMatch = matches.value.find((m) => m.customer_code === chosen.customer_code);
  if (existingMatch) {
    selectMatchCandidate(existingMatch);
  } else {
    void loadAccountEnrichment(chosen.customer_code);
  }
}

function onFilePicked(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (file) {
    void handleParseFile(file);
    input.value = "";
  }
}

function onDropInDialog(event: DragEvent) {
  dragOver.value = false;
  const file = event.dataTransfer?.files?.[0];
  if (file) {
    void handleParseFile(file);
    return;
  }
  const text = event.dataTransfer?.getData("text/plain") ?? "";
  if (looksLikeClassicOutlookDragText(text)) {
    errorMessage.value = CLASSIC_OUTLOOK_BROWSER_DROP_HINT;
  }
}

function clearFile() {
  activeFile.value = null;
  parsedEmail.value = null;
  matches.value = [];
  attachmentSelections.value = {};
  errorMessage.value = "";
  if (fileInput.value) fileInput.value.value = "";
}

async function submit() {
  if (!canSubmit.value || !selectedCustomerCode.value) return;
  errorMessage.value = "";
  saving.value = true;
  try {
    const selectedAtts = Object.entries(attachmentSelections.value)
      .filter(([, sel]) => sel.checked && sel.categoryId)
      .map(([idx, sel]) => ({
        index: Number(idx),
        document_category_id: Number(sel.categoryId),
      }));

    const wantContactUpdate =
      (saveMissingEmail.value && chosenMissingEmail.value) ||
      (saveMissingPhone.value && selectedAccountContext.value?.missing_phones[0]);

    const result = await emailIntakeApi.ingest(
      {
        customer_code: selectedCustomerCode.value,
        policy_id: selectedPolicyId.value,
        activity_title:
          activityTitle.value.trim() ||
          (mode.value === "paste" ? `Email: ${manualSubject.value.trim()}` : null),
        activity_status: activityStatus.value,
        activity_priority: activityPriority.value,
        follow_up_date: activityStatus.value === "open" && followUpDate.value ? followUpDate.value : null,
        broker_notes: brokerNotes.value.trim() || null,
        selected_attachments: mode.value === "file" ? selectedAtts : [],
        contact_update: wantContactUpdate
          ? {
              member_id: contactTargetMemberId.value,
              add_email: saveMissingEmail.value ? chosenMissingEmail.value : null,
              email_type: contactEmailType.value,
              add_phone:
                saveMissingPhone.value && selectedAccountContext.value?.missing_phones[0]
                  ? selectedAccountContext.value.missing_phones[0]
                  : null,
            }
          : null,
        ...(mode.value === "paste"
          ? {
              manual_from_email: manualFromEmail.value.trim() || null,
              manual_subject: manualSubject.value.trim(),
              manual_body_text: manualBodyText.value.trim(),
            }
          : {}),
      },
      mode.value === "file" ? activeFile.value : null,
    );

    const parts = ["Email logged to Activities"];
    if (result.saved_documents.length > 0) {
      parts.push(
        `${result.saved_documents.length} attachment${result.saved_documents.length === 1 ? "" : "s"} saved to Documents`,
      );
    }
    if (result.contact_enrichment.updated) {
      parts.push(`contact updated (${result.contact_enrichment.target})`);
    }

    toast.add({
      severity: "success",
      summary: "Email Logged",
      detail: parts.join(" · "),
      life: 5000,
    });

    const detail = {
      customerCode: selectedCustomerCode.value,
      activityId: result.activity_id,
      savedDocs: result.saved_documents.length,
    };
    emit("ingested", detail);
    window.dispatchEvent(new CustomEvent("insure:email-ingested", { detail }));
    visible.value = false;
  } catch (err: unknown) {
    const msg = (err as { response?: { data?: { message?: string; error?: string } } })?.response
      ?.data;
    errorMessage.value = msg?.message ?? msg?.error ?? "Could not log email. Please try again.";
  } finally {
    saving.value = false;
  }
}

watch(visible, async (open) => {
  if (!open) return;
  await loadCategoriesIfNeeded();
  if (props.initialFile) {
    mode.value = "file";
    await handleParseFile(props.initialFile);
  } else if (props.currentCustomerCode && !selectedCustomerCode.value) {
    await loadAccountEnrichment(props.currentCustomerCode);
  }
});

watch(
  () => props.initialFile,
  (file) => {
    if (visible.value && file && file !== activeFile.value) {
      mode.value = "file";
      void handleParseFile(file);
    }
  },
);

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function reset() {
  mode.value = "file";
  activeFile.value = null;
  parsedEmail.value = null;
  matches.value = [];
  selectedAccountContext.value = null;
  selectedCustomerCode.value = null;
  selectedPolicyId.value = null;
  accountSearchQuery.value = "";
  accountSuggestions.value = [];
  saveMissingEmail.value = false;
  chosenMissingEmail.value = "";
  contactTargetMemberId.value = null;
  contactEmailType.value = "personal";
  saveMissingPhone.value = false;
  activityTitle.value = "";
  activityStatus.value = "closed";
  activityPriority.value = "medium";
  followUpDate.value = "";
  brokerNotes.value = "";
  manualFromEmail.value = "";
  manualSubject.value = "";
  manualBodyText.value = "";
  attachmentSelections.value = {};
  errorMessage.value = "";
  dragOver.value = false;
  if (fileInput.value) fileInput.value.value = "";
}
</script>

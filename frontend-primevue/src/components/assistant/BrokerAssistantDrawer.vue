<template>
  <Drawer
    v-model:visible="visibleModel"
    position="right"
    :modal="false"
    :dismissable="false"
    :style="{ width: 'min(500px, 96vw)' }"
    class="broker-assistant-drawer"
    data-testid="broker-assistant-drawer"
  >
    <template #header>
      <div class="flex items-center justify-between gap-2 w-full pr-2">
        <div class="flex items-center gap-2 min-w-0">
          <div
            class="flex h-7 w-7 shrink-0 items-center justify-center rounded bg-primary/10 text-primary"
          >
            <i class="pi pi-sparkles text-xs" aria-hidden="true" />
          </div>
          <div class="min-w-0">
            <div class="text-sm font-semibold text-surface-900 leading-tight truncate">
              Broker AI Assistant
            </div>
            <div class="text-[11px] text-surface-500 leading-tight truncate">
              Ontario UW Manuals &amp; Page-Aware Helper
            </div>
          </div>
        </div>
        <div class="flex items-center gap-1 shrink-0">
          <span
            v-if="status?.model"
            class="hidden sm:inline-flex items-center rounded border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[10px] font-medium text-surface-600"
            :title="`Active Gemini model (${status.key_source} key)`"
          >
            {{ status.model }}
          </span>
          <Button
            v-if="thread.length > 0"
            icon="pi pi-trash"
            text
            size="small"
            severity="secondary"
            class="h-7! w-7!"
            aria-label="Clear conversation"
            v-tooltip.bottom="'Clear chat'"
            data-testid="assistant-clear-btn"
            @click="clearConversation"
          />
        </div>
      </div>
    </template>

    <div class="flex flex-col h-full min-h-0 -mx-2">
      <!-- Status / Configuration Alert -->
      <div
        v-if="statusError"
        class="mx-2 mb-2 rounded border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
      >
        {{ statusError }}
      </div>

      <div
        v-else-if="status && !status.configured"
        class="mx-2 mb-2 rounded border border-amber-200 bg-amber-50 px-3 py-2.5 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200"
        data-testid="assistant-unconfigured-banner"
      >
        <div class="font-semibold mb-1">Connect your Google Gemini API key</div>
        <p class="m-0 mb-2 leading-relaxed">
          The Broker AI Assistant uses the same Google AI Studio key as Social Content. Connect your
          key in Account Settings to start chatting.
        </p>
        <Button
          label="Open Account Settings"
          icon="pi pi-cog"
          size="small"
          severity="warn"
          outlined
          @click="goToAccountSettings"
        />
      </div>

      <!-- Context & Manual Filter Bar -->
      <div
        class="mx-2 mb-2 rounded border border-surface-200 bg-surface-50/70 p-2.5 flex flex-col gap-2 dark:bg-surface-900/50"
      >
        <!-- Active Page Context & Correspondence Chips -->
        <div class="flex items-center justify-between gap-2 flex-wrap">
          <div v-if="hasPageEntity" class="flex items-center gap-1.5 flex-wrap">
            <button
              type="button"
              class="inline-flex items-center gap-1.5 rounded border px-2 py-1 text-[11px] font-medium transition-colors cursor-pointer"
              :class="
                includePageContext
                  ? 'border-primary/40 bg-primary/10 text-primary'
                  : 'border-surface-300 bg-surface-0 text-surface-500 line-through'
              "
              :title="
                includePageContext
                  ? 'Active page context enabled (RBAC-scoped & PII-redacted). Click to exclude.'
                  : 'Page context excluded. Click to include active page.'
              "
              data-testid="assistant-page-context-toggle"
              @click="includePageContext = !includePageContext"
            >
              <i class="pi pi-shield text-[11px]" aria-hidden="true" />
              <span>{{ pageContextBadgeLabel }}</span>
              <span class="opacity-70">· PII redacted</span>
            </button>
            <button
              v-if="includePageContext"
              type="button"
              class="inline-flex items-center gap-1 rounded border px-2 py-1 text-[11px] font-medium transition-colors cursor-pointer"
              :class="
                includeCorrespondence
                  ? 'border-emerald-400/50 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                  : 'border-surface-300 bg-surface-0 text-surface-500 line-through'
              "
              :title="
                includeCorrespondence
                  ? 'Account emails & activity notes included (PII-redacted). Click to exclude.'
                  : 'Account emails & notes excluded. Click to search correspondence.'
              "
              data-testid="assistant-correspondence-toggle"
              @click="includeCorrespondence = !includeCorrespondence"
            >
              <i class="pi pi-envelope text-[10px]" aria-hidden="true" />
              <span>Emails &amp; notes</span>
            </button>
          </div>
          <span
            v-else
            class="inline-flex items-center gap-1.5 text-[11px] text-surface-500"
            data-testid="assistant-no-page-context"
          >
            <i class="pi pi-compass text-[11px]" aria-hidden="true" />
            <span>No account/policy open — UW &amp; general mode</span>
          </span>

          <!-- Mode Selector -->
          <div class="inline-flex rounded border border-surface-200 bg-surface-0 p-0.5 text-[11px]">
            <button
              v-for="opt in modeOptions"
              :key="opt.value"
              type="button"
              class="px-2 py-0.5 rounded-[2px] font-medium transition-colors cursor-pointer"
              :class="
                mode === opt.value
                  ? 'bg-primary text-primary-contrast'
                  : 'text-surface-600 hover:bg-surface-100'
              "
              @click="mode = opt.value"
            >
              {{ opt.label }}
            </button>
          </div>
        </div>

        <!-- Line & Carrier Filters -->
        <div class="grid grid-cols-1 gap-1.5 sm:grid-cols-5">
          <div class="sm:col-span-2">
            <Select
              v-model="selectedLine"
              :options="lineFilterOptions"
              option-label="label"
              option-value="value"
              size="small"
              class="w-full text-xs"
              :disabled="mode === 'page_context'"
              data-testid="assistant-line-select"
            />
          </div>
          <div class="sm:col-span-3 flex items-center gap-1.5">
            <MultiSelect
              v-model="selectedCarriers"
              :options="carrierOptions"
              option-label="label"
              option-value="value"
              :placeholder="carrierPlaceholder"
              :max-selected-labels="2"
              size="small"
              class="w-full text-xs"
              display="chip"
              :disabled="mode === 'page_context'"
              data-testid="assistant-carrier-select"
            />
          </div>
        </div>
      </div>

      <!-- Messages Area -->
      <div
        ref="messagesEl"
        class="flex-1 min-h-0 overflow-y-auto px-2 py-1 flex flex-col gap-3"
        data-testid="assistant-messages"
      >
        <!-- Empty State + Quick Prompts -->
        <div v-if="thread.length === 0" class="my-auto py-4 px-1 flex flex-col gap-3">
          <div class="text-center">
            <div
              class="mx-auto mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-primary/10 text-primary"
            >
              <i class="pi pi-sparkles text-base" aria-hidden="true" />
            </div>
            <h3 class="text-sm font-semibold text-surface-900 m-0 mb-1">
              Ask about Ontario UW rules or this page
            </h3>
            <p class="text-xs text-surface-500 m-0 leading-relaxed">
              Searches {{ status?.manuals.length ?? 11 }} Ontario insurer manuals with exact page
              citations and reads your open account or policy safely with PII redacted.
            </p>
          </div>

          <div class="flex flex-col gap-1.5">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500 px-1">
              Suggested Prompts
            </div>
            <button
              v-for="prompt in quickPrompts"
              :key="prompt"
              type="button"
              class="text-left rounded border border-surface-200 bg-surface-0 px-3 py-2 text-xs text-surface-700 hover:border-primary/50 hover:bg-primary/5 transition-colors cursor-pointer"
              :disabled="sending || (status !== null && !status.configured)"
              data-testid="assistant-quick-prompt"
              @click="submitPrompt(prompt)"
            >
              <i class="pi pi-arrow-right text-[10px] text-primary mr-1.5" aria-hidden="true" />
              <span>{{ prompt }}</span>
            </button>
          </div>
        </div>

        <!-- Conversation Turns -->
        <template v-for="entry in thread" :key="entry.id">
          <!-- User Message -->
          <div v-if="entry.role === 'user'" class="flex justify-end">
            <div
              class="max-w-[88%] rounded-lg bg-primary px-3 py-2 text-xs text-primary-contrast whitespace-pre-wrap leading-relaxed shadow-xs"
            >
              {{ entry.content }}
            </div>
          </div>

          <!-- Assistant Message -->
          <div v-else class="flex flex-col gap-1.5 items-start">
            <div
              class="w-full rounded-lg border border-surface-200 bg-surface-0 px-3 py-2.5 text-xs text-surface-800 leading-relaxed shadow-xs dark:bg-surface-900"
            >
              <!-- Safe Structured Markdown Rendering -->
              <div class="flex flex-col gap-2">
                <template
                  v-for="(block, bIdx) in parseAssistantMarkdown(entry.content)"
                  :key="bIdx"
                >
                  <div
                    v-if="block.kind === 'heading'"
                    class="font-semibold text-surface-900 mt-1"
                    :class="block.level <= 2 ? 'text-[13px]' : 'text-xs'"
                  >
                    <template v-for="(seg, sIdx) in block.segments" :key="sIdx">
                      <strong v-if="seg.kind === 'strong'" class="font-semibold">{{
                        seg.text
                      }}</strong>
                      <code
                        v-else-if="seg.kind === 'code'"
                        class="rounded bg-surface-100 px-1 py-0.5 font-mono text-[11px]"
                        >{{ seg.text }}</code
                      >
                      <span
                        v-else-if="seg.kind === 'citation'"
                        class="inline-flex items-center rounded bg-primary/10 px-1.5 py-0.5 text-[10px] font-semibold text-primary"
                        >{{ seg.text }}</span
                      >
                      <span v-else>{{ seg.text }}</span>
                    </template>
                  </div>

                  <p v-else-if="block.kind === 'paragraph'" class="m-0">
                    <template v-for="(seg, sIdx) in block.segments" :key="sIdx">
                      <strong v-if="seg.kind === 'strong'" class="font-semibold text-surface-900">{{
                        seg.text
                      }}</strong>
                      <code
                        v-else-if="seg.kind === 'code'"
                        class="rounded bg-surface-100 px-1 py-0.5 font-mono text-[11px]"
                        >{{ seg.text }}</code
                      >
                      <span
                        v-else-if="seg.kind === 'citation'"
                        class="inline-flex items-center rounded bg-primary/10 px-1.5 py-0.5 text-[10px] font-semibold text-primary mx-0.5"
                        >{{ seg.text }}</span
                      >
                      <span v-else>{{ seg.text }}</span>
                    </template>
                  </p>

                  <component
                    :is="block.ordered ? 'ol' : 'ul'"
                    v-else-if="block.kind === 'list'"
                    class="m-0 pl-4 flex flex-col gap-1"
                    :class="block.ordered ? 'list-decimal' : 'list-disc'"
                  >
                    <li v-for="(item, iIdx) in block.items" :key="iIdx">
                      <template v-for="(seg, sIdx) in item" :key="sIdx">
                        <strong
                          v-if="seg.kind === 'strong'"
                          class="font-semibold text-surface-900"
                          >{{ seg.text }}</strong
                        >
                        <code
                          v-else-if="seg.kind === 'code'"
                          class="rounded bg-surface-100 px-1 py-0.5 font-mono text-[11px]"
                          >{{ seg.text }}</code
                        >
                        <span
                          v-else-if="seg.kind === 'citation'"
                          class="inline-flex items-center rounded bg-primary/10 px-1.5 py-0.5 text-[10px] font-semibold text-primary mx-0.5"
                          >{{ seg.text }}</span
                        >
                        <span v-else>{{ seg.text }}</span>
                      </template>
                    </li>
                  </component>

                  <pre
                    v-else-if="block.kind === 'codeblock'"
                    class="m-0 overflow-x-auto rounded bg-surface-100 p-2 font-mono text-[11px] text-surface-800 dark:bg-surface-800"
                    >{{ block.text }}</pre
                  >
                </template>
              </div>

              <!-- Reply Meta + Copy Button -->
              <div
                class="mt-2.5 pt-2 border-t border-surface-100 flex items-center justify-between gap-2 flex-wrap"
              >
                <div class="flex items-center gap-1.5 flex-wrap text-[10px] text-surface-500">
                  <span
                    v-if="entry.pageContextUsed"
                    class="inline-flex items-center gap-1 rounded bg-surface-100 px-1.5 py-0.5 font-medium text-surface-600"
                  >
                    <i class="pi pi-shield text-[9px]" aria-hidden="true" />
                    Account {{ entry.pageContextUsed.customer_code }}
                    <template v-if="entry.pageContextUsed.quote_id">
                      · #{{ entry.pageContextUsed.quote_id }}
                    </template>
                  </span>
                  <span v-if="entry.citations && entry.citations.length > 0">
                    {{ entry.citations.length }} manual source{{
                      entry.citations.length === 1 ? "" : "s"
                    }}
                  </span>
                  <span v-if="entry.correspondenceCitations && entry.correspondenceCitations.length > 0">
                    · {{ entry.correspondenceCitations.length }} email/activity note{{
                      entry.correspondenceCitations.length === 1 ? "" : "s"
                    }}
                  </span>
                </div>

                <Button
                  :icon="copiedId === entry.id ? 'pi pi-check' : 'pi pi-copy'"
                  :label="copiedId === entry.id ? 'Copied' : 'Copy'"
                  text
                  size="small"
                  severity="secondary"
                  class="h-6! px-1.5! text-[11px]!"
                  data-testid="assistant-copy-btn"
                  @click="copyReply(entry)"
                />
              </div>

              <!-- Underwriting Manual Citations Accordion -->
              <div
                v-if="entry.citations && entry.citations.length > 0"
                class="mt-2 pt-2 border-t border-surface-100"
                data-testid="assistant-citations"
              >
                <button
                  type="button"
                  class="flex items-center gap-1.5 text-[11px] font-semibold text-primary hover:underline cursor-pointer bg-transparent border-0 p-0"
                  @click="toggleCitations(entry.id)"
                >
                  <i
                    class="pi text-[10px]"
                    :class="
                      expandedCitations.has(entry.id) ? 'pi-chevron-down' : 'pi-chevron-right'
                    "
                    aria-hidden="true"
                  />
                  <span>
                    {{ expandedCitations.has(entry.id) ? "Hide" : "Show" }} underwriting manual
                    excerpts ({{ entry.citations.length }})
                  </span>
                </button>

                <div v-if="expandedCitations.has(entry.id)" class="mt-2 flex flex-col gap-1.5">
                  <div
                    v-for="(cite, cIdx) in entry.citations"
                    :key="`${cite.filename}-${cite.page}-${cIdx}`"
                    class="rounded border border-surface-200 bg-surface-50 p-2 text-[11px] dark:bg-surface-800/60"
                  >
                    <div class="flex items-center justify-between gap-2 mb-1">
                      <span class="font-semibold text-surface-900">
                        {{ cite.carrier }}
                        <template v-if="cite.line_category_label">
                          · {{ cite.line_category_label }}
                        </template>
                        · Page {{ cite.page }}
                      </span>
                      <div class="flex items-center gap-1.5 shrink-0">
                        <Button
                          v-if="cite.manual_id"
                          label="Open PDF"
                          icon="pi pi-file-pdf"
                          text
                          size="small"
                          class="h-5! px-1.5! text-[10px]!"
                          data-testid="assistant-citation-open-pdf"
                          @click="openManualPdf(cite)"
                        />
                        <span
                          v-else
                          class="text-[10px] text-surface-500 truncate max-w-[160px]"
                        >
                          {{ cite.filename }}
                        </span>
                      </div>
                    </div>
                    <p class="m-0 text-surface-600 leading-snug">{{ cite.excerpt }}</p>
                  </div>
                </div>
              </div>

              <!-- Account Correspondence & Activity Citations Accordion -->
              <div
                v-if="entry.correspondenceCitations && entry.correspondenceCitations.length > 0"
                class="mt-2 pt-2 border-t border-surface-100"
                data-testid="assistant-correspondence-citations"
              >
                <button
                  type="button"
                  class="flex items-center gap-1.5 text-[11px] font-semibold text-emerald-700 dark:text-emerald-300 hover:underline cursor-pointer bg-transparent border-0 p-0"
                  @click="toggleCorrespondence(entry.id)"
                >
                  <i
                    class="pi text-[10px]"
                    :class="
                      expandedCorrespondence.has(entry.id) ? 'pi-chevron-down' : 'pi-chevron-right'
                    "
                    aria-hidden="true"
                  />
                  <span>
                    {{ expandedCorrespondence.has(entry.id) ? "Hide" : "Show" }} redacted email &amp;
                    activity excerpts ({{ entry.correspondenceCitations.length }})
                  </span>
                </button>

                <div
                  v-if="expandedCorrespondence.has(entry.id)"
                  class="mt-2 flex flex-col gap-1.5"
                >
                  <div
                    v-for="(item, cIdx) in entry.correspondenceCitations"
                    :key="`${item.kind}-${item.id}-${cIdx}`"
                    class="rounded border border-emerald-200/70 bg-emerald-50/40 p-2 text-[11px] dark:border-emerald-900/50 dark:bg-emerald-950/20"
                  >
                    <div class="flex items-center justify-between gap-2 mb-1">
                      <span class="font-semibold text-surface-900 truncate">
                        {{ correspondenceKindLabel(item.kind) }}
                        <template v-if="item.date"> · {{ item.date }}</template>
                      </span>
                      <span class="text-[10px] text-surface-500 truncate max-w-[180px]">
                        {{ item.title }}
                      </span>
                    </div>
                    <p class="m-0 text-surface-600 leading-snug">{{ item.excerpt }}</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </template>

        <!-- Loading indicator -->
        <div
          v-if="sending"
          class="flex items-center gap-2 rounded-lg border border-surface-200 bg-surface-50 px-3 py-2 text-xs text-surface-600"
          data-testid="assistant-loading"
        >
          <i class="pi pi-spin pi-spinner text-primary text-xs" aria-hidden="true" />
          <span>Searching manuals &amp; drafting response…</span>
        </div>

        <!-- Inline Error -->
        <div
          v-if="chatError"
          class="rounded border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
          data-testid="assistant-error"
        >
          {{ chatError }}
        </div>
      </div>

      <!-- Composer -->
      <div class="mt-2 mx-2 pt-2 border-t border-surface-200 flex flex-col gap-1.5">
        <div class="flex items-end gap-2">
          <Textarea
            v-model="draftInput"
            rows="2"
            auto-resize
            placeholder="Ask about UW rules, OPCFs, or this account/policy…"
            class="flex-1 text-xs max-h-32"
            :disabled="sending || (status !== null && !status.configured)"
            data-testid="assistant-input"
            @keydown.enter.exact.prevent="handleSend"
          />
          <Button
            icon="pi pi-send"
            size="small"
            class="h-9! w-9! shrink-0"
            aria-label="Send message"
            :loading="sending"
            :disabled="!canSend"
            data-testid="assistant-send-btn"
            @click="handleSend"
          />
        </div>
        <div class="flex items-center justify-between text-[10px] text-surface-400 px-0.5">
          <span>Read-only · PII automatically redacted</span>
          <span>Verify binding authority with insurer</span>
        </div>
      </div>
    </div>
  </Drawer>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import { useRoute, useRouter, type RouteLocationNormalizedLoaded } from "vue-router";
import Button from "primevue/button";
import Drawer from "primevue/drawer";
import MultiSelect from "primevue/multiselect";
import Select from "primevue/select";
import Textarea from "primevue/textarea";
import {
  getBrokerAssistantStatus,
  sendBrokerAssistantChat,
  viewBrokerAssistantManualPdf,
  type BrokerAssistantCitation,
  type BrokerAssistantCorrespondenceCitation,
  type BrokerAssistantMode,
  type BrokerAssistantPageContextInput,
  type BrokerAssistantPageContextSummary,
  type BrokerAssistantStatus,
} from "@/services/brokerAssistantApi";
import { UNDERWRITING_LINE_OPTIONS } from "@/services/underwritingManualsApi";
import { parseAssistantMarkdown } from "@/utils/assistantMarkdown";
import { viewNative } from "@/utils/native";

interface ThreadEntry {
  id: number;
  role: "user" | "assistant";
  content: string;
  citations?: BrokerAssistantCitation[];
  correspondenceCitations?: BrokerAssistantCorrespondenceCitation[];
  pageContextUsed?: BrokerAssistantPageContextSummary | null;
}

const props = defineProps<{ visible: boolean }>();
const emit = defineEmits<{ "update:visible": [value: boolean] }>();

const route = useRoute();
const router = useRouter();

const visibleModel = computed({
  get: () => props.visible,
  set: (value: boolean) => emit("update:visible", value),
});

const status = ref<BrokerAssistantStatus | null>(null);
const statusLoading = ref(false);
const statusError = ref<string | null>(null);

const mode = ref<BrokerAssistantMode>("auto");
const selectedLine = ref<string>("all");
const selectedCarriers = ref<string[]>([]);
const includePageContext = ref(true);
const includeCorrespondence = ref(true);

const lineFilterOptions: Array<{ label: string; value: string }> = [
  { label: "All Lines", value: "all" },
  ...UNDERWRITING_LINE_OPTIONS.map((opt) => ({ label: opt.label, value: opt.value })),
];

const thread = ref<ThreadEntry[]>([]);
const draftInput = ref("");
const sending = ref(false);
const chatError = ref<string | null>(null);
const copiedId = ref<number | null>(null);
const expandedCitations = ref<Set<number>>(new Set());
const expandedCorrespondence = ref<Set<number>>(new Set());
const messagesEl = ref<HTMLElement | null>(null);

let nextEntryId = 1;

const modeOptions: Array<{ label: string; value: BrokerAssistantMode }> = [
  { label: "Auto", value: "auto" },
  { label: "UW Manuals", value: "underwriting" },
  { label: "Page Only", value: "page_context" },
];

function extractRoutePageContext(
  currentRoute: RouteLocationNormalizedLoaded,
): BrokerAssistantPageContextInput {
  const name = currentRoute.name ? String(currentRoute.name) : null;
  const path = currentRoute.path || null;

  let customerCode: string | null = null;
  let quoteId: number | null = null;

  const rawCustomerCode = currentRoute.params.customerCode;
  if (typeof rawCustomerCode === "string" && rawCustomerCode.trim()) {
    customerCode = rawCustomerCode.trim();
  } else if (name === "account-detail" && typeof currentRoute.params.id === "string") {
    customerCode = currentRoute.params.id.trim();
  }

  const rawQuoteId = currentRoute.params.quoteId;
  if (typeof rawQuoteId === "string" && /^\d+$/.test(rawQuoteId.trim())) {
    quoteId = Number.parseInt(rawQuoteId.trim(), 10);
  }

  return {
    route_name: name,
    route_path: path,
    customer_code: customerCode,
    quote_id: quoteId,
  };
}

const activePageContext = computed<BrokerAssistantPageContextInput>(() =>
  extractRoutePageContext(route),
);

const hasPageEntity = computed(() => Boolean(activePageContext.value.customer_code));

const pageContextBadgeLabel = computed(() => {
  const ctx = activePageContext.value;
  if (!ctx.customer_code) return "";
  if (ctx.quote_id) {
    return `Account ${ctx.customer_code} · Policy #${ctx.quote_id}`;
  }
  return `Account ${ctx.customer_code}`;
});

const carrierOptions = computed<Array<{ label: string; value: string }>>(() => {
  const manuals = (status.value?.manuals ?? []).filter(
    (m) => selectedLine.value === "all" || m.line_category === selectedLine.value,
  );
  const byCarrier = new Map<string, number>();
  for (const m of manuals) {
    byCarrier.set(m.carrier, (byCarrier.get(m.carrier) ?? 0) + 1);
  }
  return Array.from(byCarrier.entries())
    .sort((a, b) => a[0].localeCompare(b[0]))
    .map(([carrier, count]) => ({
      label: count > 1 ? `${carrier} (${count} manuals)` : carrier,
      value: carrier,
    }));
});

const carrierPlaceholder = computed(() => {
  const count = carrierOptions.value.length;
  return count > 0 ? `All ${count} Ontario UW manuals` : "All Ontario UW manuals";
});

const quickPrompts = computed<string[]>(() => {
  const ctx = activePageContext.value;
  if (ctx.customer_code && ctx.quote_id) {
    return [
      "Review this policy for underwriting gaps, missing endorsements, or application flags.",
      "Check Ontario carrier underwriting rules for this risk profile.",
      "Draft a clear, friendly client summary email for this policy.",
      "What endorsements or coverages should I double-check before binding?",
    ];
  }
  if (ctx.customer_code) {
    return [
      "Summarize this account's policies and open follow-ups.",
      "What cross-sell opportunities or coverage gaps should I review with this client?",
      "Compare Ontario carrier rules for 2 minor convictions and 1 at-fault accident.",
    ];
  }
  return [
    "Compare Ontario carrier rules for 2 minor convictions and 1 at-fault accident.",
    "Which Ontario carriers offer winter tire discounts and what are the requirements?",
    "What are carrier underwriting guidelines for rideshare, delivery, or business use?",
    "Explain OPCF 43, OPCF 20, and OPCF 44R in plain language for a client.",
  ];
});

const canSend = computed(() => {
  if (sending.value) return false;
  if (status.value !== null && !status.value.configured) return false;
  return draftInput.value.trim().length > 0;
});

async function loadStatus() {
  if (statusLoading.value) return;
  statusLoading.value = true;
  statusError.value = null;
  try {
    status.value = await getBrokerAssistantStatus();
  } catch (err: unknown) {
    const msg =
      (err as { response?: { data?: { message?: string; error?: string } } })?.response?.data
        ?.message ??
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Could not check Gemini assistant status.";
    statusError.value = msg;
  } finally {
    statusLoading.value = false;
  }
}

watch(
  () => props.visible,
  (isOpen) => {
    if (isOpen && status.value === null) {
      void loadStatus();
    }
  },
  { immediate: true },
);

async function scrollToBottom() {
  await nextTick();
  if (messagesEl.value) {
    messagesEl.value.scrollTop = messagesEl.value.scrollHeight;
  }
}

function submitPrompt(promptText: string) {
  draftInput.value = promptText;
  void handleSend();
}

async function handleSend() {
  const question = draftInput.value.trim();
  if (!question || sending.value) return;
  if (status.value !== null && !status.value.configured) return;

  chatError.value = null;
  draftInput.value = "";

  const userEntry: ThreadEntry = {
    id: nextEntryId++,
    role: "user",
    content: question,
  };
  thread.value.push(userEntry);
  await scrollToBottom();

  sending.value = true;
  try {
    const response = await sendBrokerAssistantChat({
      messages: thread.value.map((m) => ({ role: m.role, content: m.content })),
      mode: mode.value,
      carriers: selectedCarriers.value,
      line_categories: selectedLine.value !== "all" ? [selectedLine.value] : [],
      include_page_context: includePageContext.value && hasPageEntity.value,
      include_correspondence:
        includePageContext.value && includeCorrespondence.value && hasPageEntity.value,
      page_context: includePageContext.value ? activePageContext.value : null,
    });

    thread.value.push({
      id: nextEntryId++,
      role: "assistant",
      content: response.reply,
      citations: response.citations,
      correspondenceCitations: response.correspondence_citations ?? [],
      pageContextUsed: response.page_context_used ?? null,
    });
  } catch (err: unknown) {
    const msg =
      (err as { response?: { data?: { message?: string; error?: string } } })?.response?.data
        ?.message ??
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "The assistant could not answer right now. Please try again.";
    chatError.value = msg;
  } finally {
    sending.value = false;
    await scrollToBottom();
  }
}

function toggleCitations(entryId: number) {
  const next = new Set(expandedCitations.value);
  if (next.has(entryId)) {
    next.delete(entryId);
  } else {
    next.add(entryId);
  }
  expandedCitations.value = next;
}

function toggleCorrespondence(entryId: number) {
  const next = new Set(expandedCorrespondence.value);
  if (next.has(entryId)) {
    next.delete(entryId);
  } else {
    next.add(entryId);
  }
  expandedCorrespondence.value = next;
}

function correspondenceKindLabel(kind: BrokerAssistantCorrespondenceCitation["kind"]): string {
  if (kind === "inbound_email") return "Inbound Email";
  if (kind === "outbound_email") return "Outbound Email";
  return "Activity";
}

async function copyReply(entry: ThreadEntry) {
  try {
    await navigator.clipboard.writeText(entry.content);
    copiedId.value = entry.id;
    window.setTimeout(() => {
      if (copiedId.value === entry.id) copiedId.value = null;
    }, 1800);
  } catch {
    // Ignore clipboard rejection in restricted contexts.
  }
}

function clearConversation() {
  thread.value = [];
  chatError.value = null;
  expandedCitations.value = new Set();
  expandedCorrespondence.value = new Set();
}

async function openManualPdf(cite: BrokerAssistantCitation) {
  if (!cite.manual_id) return;
  try {
    const blob = await viewBrokerAssistantManualPdf(cite.manual_id);
    await viewNative(cite.filename || `${cite.carrier}_manual.pdf`, blob);
  } catch {
    chatError.value = "Could not open the underwriting manual PDF.";
  }
}

function goToAccountSettings() {
  emit("update:visible", false);
  void router.push("/account-settings");
}
</script>

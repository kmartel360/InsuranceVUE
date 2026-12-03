<template>
  <div class="space-y-4">
    <!-- Summary & filter strip -->
    <section class="im-panel p-3.5">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap items-center gap-1.5" role="group" aria-label="Filter queue">
          <button
            v-for="pill in filterPills"
            :key="pill.value"
            type="button"
            :aria-pressed="activeFilter === pill.value"
            :class="[
              'inline-flex items-center gap-1.5 rounded-[2px] border px-2.5 py-1.5 text-xs font-medium transition-colors cursor-pointer',
              activeFilter === pill.value
                ? 'border-navy-900 bg-navy-900 text-white font-semibold dark:border-surface-0 dark:bg-surface-0 dark:text-surface-900'
                : pill.value === 'overdue' && pill.count > 0
                  ? 'border-red-200 bg-red-50 text-red-700 hover:border-red-300 dark:border-red-800/60 dark:bg-red-950/40 dark:text-red-300'
                  : 'border-surface-200 bg-surface-0 text-surface-700 hover:bg-surface-50 hover:text-surface-900',
            ]"
            @click="selectFilter(pill.value)"
          >
            <i :class="['pi text-[11px]', pill.icon]" />
            <span>{{ pill.label }}</span>
            <span
              :class="[
                'ml-0.5 rounded-[2px] px-1.5 py-0.5 text-[10px] leading-none font-semibold tabular-nums',
                activeFilter === pill.value
                  ? 'bg-white/20 text-white dark:bg-surface-900/20 dark:text-surface-900'
                  : pill.value === 'overdue' && pill.count > 0
                    ? 'bg-red-600 text-white'
                    : 'border border-surface-200 bg-surface-50 text-surface-600',
              ]"
            >
              {{ pill.count }}
            </span>
          </button>
        </div>

        <div class="flex items-center gap-2">
          <IconField>
            <InputIcon class="pi pi-search" />
            <InputText
              v-model="search"
              placeholder="Filter client, policy, title…"
              size="small"
              class="w-56"
            />
          </IconField>
          <Button
            icon="pi pi-refresh"
            size="small"
            severity="secondary"
            outlined
            class="h-8! w-8!"
            :loading="loading"
            aria-label="Refresh work queue"
            @click="refresh"
          />
        </div>
      </div>
    </section>

    <!-- Loading -->
    <div v-if="loading && !loaded" class="space-y-3">
      <Skeleton v-for="n in 4" :key="n" height="4.25rem" />
    </div>

    <!-- Error -->
    <Message v-else-if="error" severity="error" :closable="false">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span>{{ error }}</span>
        <Button label="Retry" icon="pi pi-refresh" size="small" severity="secondary" @click="refresh" />
      </div>
    </Message>

    <!-- Empty -->
    <section v-else-if="visibleItems.length === 0" class="im-panel p-10 text-center space-y-2">
      <i class="pi pi-check-circle text-3xl text-emerald-600 block" />
      <p class="text-sm font-semibold text-surface-900 m-0">
        {{
          search.trim()
            ? "No queue items match your search"
            : activeFilter === "all"
              ? "All caught up"
              : "Nothing in this category right now"
        }}
      </p>
      <p class="text-xs text-surface-500 m-0">
        Pending financials, open activities, renewals within {{ rules.renewal_window_days }} days,
        and X-dates will appear here automatically.
      </p>
    </section>

    <!-- Grouped queue sections -->
    <template v-else>
      <section v-for="section in sections" :key="section.key" class="im-panel overflow-hidden">
        <div class="im-panel-header flex-wrap">
          <div class="flex items-center gap-2">
            <span
              v-if="section.key === 'overdue'"
              class="h-1.5 w-1.5 shrink-0 rounded-none bg-red-600"
            />
            <span
              :class="[
                'text-[11px] font-semibold uppercase tracking-wider',
                section.key === 'overdue' ? 'text-red-600 dark:text-red-400' : 'text-surface-500',
              ]"
            >
              {{ section.title }}
            </span>
            <span
              :class="[
                'rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold tabular-nums',
                section.key === 'overdue'
                  ? 'border-red-200 bg-red-50 text-red-700 dark:border-red-800/60 dark:bg-red-950/40 dark:text-red-300'
                  : 'border-surface-200 bg-surface-0 text-surface-600',
              ]"
            >
              {{ section.items.length }}
            </span>
          </div>
          <span class="text-xs text-surface-400">{{ section.hint }}</span>
        </div>

        <div class="p-4 divide-y divide-surface-100">
          <div
            v-for="item in section.items"
            :key="item.id"
            class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
          >
            <!-- Left: category + title + metadata -->
            <div class="flex items-start gap-3 min-w-0 flex-1">
              <Tag
                :value="kindMeta[item.kind].shortLabel"
                :severity="kindMeta[item.kind].severity"
                class="shrink-0 mt-0.5 text-xs"
              />
              <div class="min-w-0 flex-1">
                <div class="flex flex-wrap items-center gap-x-2 gap-y-0.5">
                  <button
                    v-if="item.kind === 'activity' && !item.customer_code"
                    type="button"
                    class="text-sm font-semibold text-surface-900 hover:text-primary hover:underline truncate bg-transparent border-0 p-0 cursor-pointer text-left"
                    @click="emit('edit-activity', item.meta.activity_id)"
                  >
                    {{ item.title }}
                  </button>
                  <RouterLink
                    v-else
                    :to="targetRoute(item)"
                    class="text-sm font-semibold text-surface-900 hover:text-primary hover:underline truncate no-underline"
                  >
                    {{ item.title }}
                  </RouterLink>
                  <span class="text-xs text-surface-400">&middot;</span>
                  <RouterLink
                    v-if="item.customer_code"
                    :to="`/accounts/${encodeURIComponent(item.customer_code)}`"
                    class="text-xs font-semibold text-primary hover:underline truncate no-underline"
                  >
                    {{ item.client_name || item.customer_code }}
                  </RouterLink>
                  <span v-else class="text-xs text-surface-500">General task</span>
                </div>
                <p v-if="item.subtitle" class="text-xs text-surface-500 m-0 mt-0.5 truncate">
                  {{ item.subtitle }}
                </p>
              </div>
            </div>

            <!-- Right: timing badge + direct action -->
            <div class="flex items-center gap-1.5 shrink-0 self-end sm:self-center">
              <div class="text-right mr-1">
                <p
                  class="text-xs font-semibold tabular-nums m-0"
                  :class="
                    item.urgency === 'overdue'
                      ? 'text-red-600 dark:text-red-400'
                      : item.urgency === 'due_soon'
                        ? 'text-amber-800 dark:text-amber-400'
                        : 'text-surface-500'
                  "
                >
                  {{ timingLabel(item) }}
                </p>
                <p v-if="item.due_date" class="text-[11px] tabular-nums text-surface-400 m-0">
                  {{ fmtDate(item.due_date) }}
                </p>
              </div>

              <!-- Activity inline actions -->
              <template v-if="item.kind === 'activity'">
                <Button
                  v-if="canWriteClients"
                  icon="pi pi-check"
                  label="Close"
                  size="small"
                  severity="success"
                  outlined
                  @click="openCloseDialog(item)"
                />
                <Button
                  v-if="canWriteClients"
                  icon="pi pi-pencil"
                  size="small"
                  severity="secondary"
                  text
                  class="h-7! w-7!"
                  aria-label="Edit activity"
                  @click="emit('edit-activity', item.meta.activity_id)"
                />
              </template>

              <!-- Renewal inline status + actions -->
              <template v-else-if="item.kind === 'renewal'">
                <Select
                  :model-value="item.meta.renewal_status"
                  :options="renewalStatusOptions"
                  option-label="label"
                  option-value="value"
                  size="small"
                  class="w-36"
                  :disabled="!canWriteRenewals || savingRenewalIds.has(item.meta.quote_id)"
                  @change="
                    (event: { value: RewriteRenewalStatus }) =>
                      updateRenewalStatus(item, event.value)
                  "
                />
                <Button
                  v-if="canRenewQueueItem(item)"
                  label="Renew"
                  icon="pi pi-refresh"
                  size="small"
                  :loading="loadingRenewalId === item.meta.quote_id"
                  :disabled="loadingRenewalId !== null"
                  @click="openRenewalDialog(item)"
                />
                <Button
                  icon="pi pi-arrow-right"
                  size="small"
                  severity="secondary"
                  text
                  class="h-7! w-7!"
                  aria-label="Open renewal policy"
                  @click="navigateTo(item)"
                />
              </template>

              <!-- Pending financial direct deep-link -->
              <template v-else-if="item.kind === 'pending_financial'">
                <Button
                  label="Confirm Financials"
                  icon="pi pi-arrow-right"
                  icon-pos="right"
                  size="small"
                  severity="warn"
                  outlined
                  @click="navigateTo(item)"
                />
              </template>

              <!-- X-Date inline actions + deep-link -->
              <template v-else-if="item.kind === 'x_date'">
                <Button
                  v-if="canWriteClients"
                  label="Next Year"
                  icon="pi pi-calendar-plus"
                  size="small"
                  severity="secondary"
                  outlined
                  :loading="savingXDateIds.has(item.meta.quote_id)"
                  :disabled="savingXDateIds.has(item.meta.quote_id)"
                  @click="handleXDateAction(item, 'next_year')"
                />
                <Button
                  v-if="canWriteClients"
                  label="Ignore"
                  icon="pi pi-eye-slash"
                  size="small"
                  severity="secondary"
                  text
                  :disabled="savingXDateIds.has(item.meta.quote_id)"
                  @click="handleXDateAction(item, 'ignore')"
                />
                <Button
                  icon="pi pi-arrow-right"
                  size="small"
                  severity="secondary"
                  text
                  class="h-7! w-7!"
                  aria-label="Open prospect"
                  @click="navigateTo(item)"
                />
              </template>
            </div>
          </div>
        </div>
      </section>
    </template>

    <CloseActivityDialog
      :visible="showCloseDialog"
      :activity="closingTarget"
      @update:visible="showCloseDialog = $event"
      @closed="onActivityClosed"
    />

    <RewritePolicyActionDialog
      v-if="showRenewalDialog && selectedRenewalPolicy"
      :policy="selectedRenewalPolicy"
      :customer-code="selectedRenewalCustomerCode"
      action="renew"
      @renewed="onPolicyRenewed"
      @saved="onRenewalSaved"
      @close="closeRenewalDialog"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Tag from "primevue/tag";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import CloseActivityDialog, { type CloseActivityTarget } from "@/components/CloseActivityDialog.vue";
import RewritePolicyActionDialog from "@/modules/policy-rewrite/components/RewritePolicyActionDialog.vue";
import { policyUiError } from "@/modules/policy-rewrite/services/policyPresentation";
import {
  canInitiateRenewal,
  canRenewPolicy,
  canWritePolicy,
} from "@/modules/policy-rewrite/services/renewalEligibility";
import {
  policyRewriteApi,
  type PolicyRewriteLineQuote,
  type RewriteAutoContract,
} from "@/services/policyRewriteApi";
import {
  policyRewriteRenewalsApi,
  type RewriteRenewalStatus,
} from "@/services/policyRewriteRenewalsApi";
import { useAuthStore } from "@/stores/auth";
import { prospectsApi, type XDateAction } from "@/services/prospectsApi";
import {
  WORK_QUEUE_KIND_META,
  formatWorkQueueTiming,
  notifyWorkQueueUpdated,
  resolveWorkQueueTargetRoute,
  workQueueApi,
  type WorkQueueCounts,
  type WorkQueueItem,
  type WorkQueueKind,
} from "@/services/workQueueApi";
import { fmtDate } from "@/utils/datetime";

export type WorkQueueFilter = "all" | "overdue" | WorkQueueKind;

const props = withDefaults(
  defineProps<{
    initialFilter?: WorkQueueFilter;
  }>(),
  {
    initialFilter: "all",
  },
);

const emit = defineEmits<{
  updated: [counts: WorkQueueCounts];
  "filter-change": [filter: WorkQueueFilter];
  "edit-activity": [activityId: number];
}>();

const router = useRouter();
const toast = useToast();
const auth = useAuthStore();
const canWriteRenewals = computed(() => canWritePolicy(auth));
const canStartRenewal = computed(() => canInitiateRenewal(auth));
const canWriteClients = computed(() =>
  typeof auth.hasPermission === "function" ? auth.hasPermission("clients.write") : false,
);

const kindMeta = WORK_QUEUE_KIND_META;
const activeFilter = ref<WorkQueueFilter>(props.initialFilter);
const search = ref("");
const loading = ref(false);
const loaded = ref(false);
const error = ref<string | null>(null);
const items = ref<WorkQueueItem[]>([]);
const rules = ref({
  renewal_window_days: 20,
  pending_financial_overdue_days: 30,
  x_date_window_days: 45,
});
const counts = ref<WorkQueueCounts>({
  total: 0,
  overdue: 0,
  due_soon: 0,
  open: 0,
  by_kind: {
    pending_financial: 0,
    activity: 0,
    renewal: 0,
    x_date: 0,
  },
});

const savingRenewalIds = ref(new Set<number>());
const savingXDateIds = ref(new Set<number>());
const loadingRenewalId = ref<number | null>(null);
const showRenewalDialog = ref(false);
const selectedRenewalPolicy = ref<PolicyRewriteLineQuote | null>(null);
const selectedRenewalCustomerCode = ref("");
const showCloseDialog = ref(false);
const closingTarget = ref<CloseActivityTarget | null>(null);
let loadSeq = 0;
let mounted = true;
onBeforeUnmount(() => {
  mounted = false;
});

const renewalStatusOptions: Array<{ label: string; value: RewriteRenewalStatus }> = [
  { label: "Pending", value: "pending" },
  { label: "Contacted", value: "contacted" },
  { label: "Quoted", value: "quoted" },
  { label: "Lost", value: "lost" },
  { label: "Non-Renewed", value: "non_renewed" },
];

watch(
  () => props.initialFilter,
  (next) => {
    if (next && next !== activeFilter.value) activeFilter.value = next;
  },
);

const filterPills = computed<
  Array<{ value: WorkQueueFilter; label: string; icon: string; count: number }>
>(() => [
  { value: "all", label: "All", icon: "pi-inbox", count: counts.value.total },
  {
    value: "overdue",
    label: "Needs Attention",
    icon: "pi-exclamation-triangle",
    count: counts.value.overdue,
  },
  {
    value: "pending_financial",
    label: "Pending Financials",
    icon: kindMeta.pending_financial.icon,
    count: counts.value.by_kind.pending_financial,
  },
  {
    value: "activity",
    label: "Activities",
    icon: kindMeta.activity.icon,
    count: counts.value.by_kind.activity,
  },
  {
    value: "renewal",
    label: `Renewals (${rules.value.renewal_window_days}d)`,
    icon: kindMeta.renewal.icon,
    count: counts.value.by_kind.renewal,
  },
  {
    value: "x_date",
    label: "X-Dates",
    icon: kindMeta.x_date.icon,
    count: counts.value.by_kind.x_date,
  },
]);

const visibleItems = computed(() => {
  const q = search.value.trim().toLowerCase();
  return items.value.filter((item) => {
    if (activeFilter.value === "overdue" && item.urgency !== "overdue") return false;
    if (
      activeFilter.value !== "all" &&
      activeFilter.value !== "overdue" &&
      item.kind !== activeFilter.value
    ) {
      return false;
    }
    if (!q) return true;
    const haystack = [item.title, item.subtitle, item.client_name, item.customer_code, item.policy_number]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
    return haystack.includes(q);
  });
});

const sections = computed(() => {
  const urgent = visibleItems.value.filter((item) => item.urgency === "overdue");
  const upcoming = visibleItems.value.filter((item) => item.urgency !== "overdue");
  const out: Array<{ key: "overdue" | "upcoming"; title: string; hint: string; items: WorkQueueItem[] }> =
    [];
  if (urgent.length) {
    out.push({
      key: "overdue",
      title: "Needs Attention",
      hint: `Overdue activities, financials pending ${rules.value.pending_financial_overdue_days}+ days, urgent renewals, overdue X-dates`,
      items: urgent,
    });
  }
  if (upcoming.length) {
    out.push({
      key: "upcoming",
      title: "Upcoming & Open",
      hint: "Sorted by soonest date",
      items: upcoming,
    });
  }
  return out;
});

function selectFilter(filter: WorkQueueFilter) {
  activeFilter.value = filter;
  emit("filter-change", filter);
}

function targetRoute(item: WorkQueueItem) {
  return resolveWorkQueueTargetRoute(item);
}

function timingLabel(item: WorkQueueItem) {
  return formatWorkQueueTiming(item);
}

function navigateTo(item: WorkQueueItem) {
  void router.push(resolveWorkQueueTargetRoute(item));
}

function openCloseDialog(item: Extract<WorkQueueItem, { kind: "activity" }>) {
  closingTarget.value = {
    id: item.meta.activity_id,
    title: item.title,
    client_name: item.client_name,
  };
  showCloseDialog.value = true;
}

async function onActivityClosed() {
  await refresh();
}

function canRenewQueueItem(item: Extract<WorkQueueItem, { kind: "renewal" }>): boolean {
  return Boolean(item.customer_code && canStartRenewal.value);
}

async function openRenewalDialog(item: Extract<WorkQueueItem, { kind: "renewal" }>) {
  if (!item.customer_code || loadingRenewalId.value !== null) return;
  const quoteId = item.meta.quote_id;
  loadingRenewalId.value = quoteId;
  try {
    const loaded = await policyRewriteApi.getQuote<RewriteAutoContract | Record<string, unknown>>(
      item.customer_code,
      quoteId,
    );
    if (!mounted) return;
    if (!canRenewPolicy(loaded)) {
      toast.add({
        severity: "warn",
        summary: "Cannot renew policy",
        detail: "This policy cannot be renewed in its current state. Reloading queue.",
        life: 3500,
      });
      await refresh();
      return;
    }
    selectedRenewalPolicy.value = loaded;
    selectedRenewalCustomerCode.value = item.customer_code;
    showRenewalDialog.value = true;
  } catch (cause: unknown) {
    if (!mounted) return;
    toast.add({
      severity: "error",
      summary: "Could not load policy",
      detail: policyUiError(cause),
      life: 4500,
    });
  } finally {
    if (mounted) loadingRenewalId.value = null;
  }
}

function closeRenewalDialog() {
  showRenewalDialog.value = false;
  selectedRenewalPolicy.value = null;
}

function onPolicyRenewed(renewal: PolicyRewriteLineQuote) {
  toast.add({
    severity: "success",
    summary: "Policy renewed",
    detail: renewal.policy_number
      ? `${renewal.policy_number} renewal term issued.`
      : "Renewal term issued.",
    life: 3000,
  });
}

async function onRenewalSaved() {
  await refresh();
}

async function updateRenewalStatus(
  item: Extract<WorkQueueItem, { kind: "renewal" }>,
  nextStatus: RewriteRenewalStatus,
) {
  if (nextStatus === item.meta.renewal_status) return;
  const quoteId = item.meta.quote_id;
  savingRenewalIds.value = new Set([...savingRenewalIds.value, quoteId]);
  try {
    await policyRewriteRenewalsApi.updateStatus(quoteId, {
      version: item.meta.version,
      renewal_status: nextStatus,
    });
    toast.add({ severity: "success", summary: "Renewal status updated", life: 2200 });
    await refresh();
  } catch (cause: unknown) {
    toast.add({
      severity: "error",
      summary: "Update failed",
      detail: policyUiError(cause),
      life: 3500,
    });
    await refresh();
  } finally {
    const next = new Set(savingRenewalIds.value);
    next.delete(quoteId);
    savingRenewalIds.value = next;
  }
}

async function handleXDateAction(
  item: Extract<WorkQueueItem, { kind: "x_date" }>,
  action: XDateAction,
) {
  const quoteId = item.meta.quote_id;
  savingXDateIds.value = new Set([...savingXDateIds.value, quoteId]);
  try {
    const result = await prospectsApi.actOnXDate(quoteId, {
      version: item.meta.version,
      action,
    });
    toast.add({
      severity: "success",
      summary: action === "next_year" ? "Deferred to next year" : "X-Date ignored",
      detail:
        action === "next_year"
          ? `Follow-up moved to ${fmtDate(result.x_date)}. Draft quote kept unchanged.`
          : "Removed from X-Dates. Draft quote kept on the prospect.",
      life: 3000,
    });
    await refresh();
  } catch (cause: unknown) {
    toast.add({
      severity: "error",
      summary: "Update failed",
      detail: policyUiError(cause),
      life: 3500,
    });
    await refresh();
  } finally {
    const next = new Set(savingXDateIds.value);
    next.delete(quoteId);
    savingXDateIds.value = next;
  }
}

async function refresh() {
  const seq = ++loadSeq;
  loading.value = true;
  error.value = null;
  try {
    const data = await workQueueApi.get();
    if (seq !== loadSeq || !mounted) return;
    items.value = data.items;
    counts.value = data.counts;
    if (data.rules) rules.value = data.rules;
    loaded.value = true;
    emit("updated", data.counts);
    notifyWorkQueueUpdated(data.counts);
  } catch {
    if (seq !== loadSeq || !mounted) return;
    error.value = "Unable to load work queue.";
  } finally {
    if (seq === loadSeq && mounted) loading.value = false;
  }
}

defineExpose({ refresh });

onMounted(() => {
  void refresh();
});
</script>

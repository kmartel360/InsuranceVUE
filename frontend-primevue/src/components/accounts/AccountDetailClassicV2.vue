<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRouter, useRoute } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Menu from "primevue/menu";
import Message from "primevue/message";
import Textarea from "primevue/textarea";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import type { MenuItem } from "primevue/menuitem";
import {
  accountsApi,
  type AccountMember,
  type AddressEntry,
  type Client,
} from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import type { PolicyRewriteLineQuote } from "@/services/policyRewriteApi";
import { activitiesApi, type ClientActivity } from "@/services/activitiesApi";
import { useTabStore } from "@/stores/tabs";
import { useAuthStore } from "@/stores/auth";
import { formatCurrency, formatDate } from "@/utils/formatters";
import AccountMembersRail from "@/components/accounts/AccountMembersRail.vue";
import AccountEmailsTab, {
  type ReuseEmailDraft,
} from "@/components/accounts/AccountEmailsTab.vue";
import ClientQuotesTab from "@/components/accounts/ClientQuotesTab.vue";
import ClientActivitiesTab from "@/components/accounts/ClientActivitiesTab.vue";
import ClientDocumentsTab from "@/components/accounts/ClientDocumentsTab.vue";
import RewriteAccountPoliciesCards from "@/modules/policy-rewrite/components/RewriteAccountPoliciesCards.vue";
import ActivityDialog from "@/components/ActivityDialog.vue";
import CloseActivityDialog from "@/components/CloseActivityDialog.vue";

const props = defineProps<{
  client: Client;
  customerCode: string;
  issuedRewritePolicies: PolicyRewriteLineQuote[];
  unissuedRewriteQuotes: PolicyRewriteLineQuote[];
  rewriteLoading: boolean;
  rewriteLoadError: string;
  activeTab: string;
  supportingDataWarning: string | null;
  overflowActionItems: MenuItem[];
  addressStreet: string | null;
  clientAddress: AddressEntry | null;
  clientNotes: string | null;
}>();

const emit = defineEmits<{
  (e: "update:activeTab", tab: string): void;
  (e: "back"): void;
  (e: "edit-account"): void;
  (e: "send-email", email?: string): void;
  (e: "reuse-email", draft: ReuseEmailDraft): void;
  (e: "open-change-code"): void;
  (e: "add-member"): void;
  (e: "edit-member", member: AccountMember): void;
  (e: "edit-link", member: AccountMember): void;
  (e: "reload"): void;
  (e: "quotes-reload", switchTo?: string): void;
  (e: "retry-supporting-data"): void;
  (e: "document-send-email", doc: { id: number; filename: string }): void;
  (e: "client-changed"): void;
}>();

const router = useRouter();
const route = useRoute();
const tabStore = useTabStore();
const authStore = useAuthStore();
const toast = useToast();

const can = (key: string) => {
  const ownerId = props.client.writing_user_id ?? null;
  if (typeof authStore.canManageOwned === "function") {
    return authStore.canManageOwned(key, ownerId);
  }
  if (ownerId != null && authStore.user?.id === ownerId) return true;
  return typeof authStore.hasPermission === "function" ? authStore.hasPermission(key) : true;
};
const isAdmin = computed(
  () =>
    authStore.isAdmin ||
    (authStore.user?.roles ?? []).some((role) => role.name.toLowerCase() === "admin"),
);
const canWriteClient = computed(() => can("clients.write"));
const canWritePolicies = computed(() => can("policies.write"));

const membersRailRef = ref<InstanceType<typeof AccountMembersRail>>();
const documentsTabRef = ref<InstanceType<typeof ClientDocumentsTab>>();
const activitiesTabRef = ref<InstanceType<typeof ClientActivitiesTab>>();
const emailsTabRef = ref<InstanceType<typeof AccountEmailsTab>>();
const newQuoteMenuRef = ref<InstanceType<typeof Menu>>();
const overflowMenuRef = ref<InstanceType<typeof Menu>>();

const accountMembers = computed<AccountMember[]>(
  () => membersRailRef.value?.accountMembers ?? [],
);
const entityMember = computed(
  () => accountMembers.value.find((m) => m.member_type === "entity") ?? null,
);

// ── Inline Header Identity & Contact Details ─────────────────────────────────

const accountInitials = computed(() => {
  const words = (props.client.name || "")
    .replace(/&/g, " ")
    .split(/\s+/)
    .filter((w) => /[A-Za-z0-9]/.test(w));
  if (words.length >= 2) return `${words[0]![0]}${words[1]![0]}`.toUpperCase();
  return (props.client.name || "AC").slice(0, 2).toUpperCase();
});

const cityLine = computed(() => {
  const city = props.clientAddress?.city ?? props.client.city;
  const prov = props.clientAddress?.province ?? props.client.province;
  const postal = props.clientAddress?.postal_code ?? props.client.postal_code;
  const cityProv = [city, prov].filter(Boolean).join(", ");
  return [cityProv, postal].filter(Boolean).join(" ") || null;
});

const formattedFullAddress = computed(() => {
  return [props.addressStreet, cityLine.value].filter(Boolean).join(", ") || null;
});

const primaryPhone = computed(() => {
  const primaryMember =
    accountMembers.value.find((m) => m.is_primary && m.phones?.length) ??
    accountMembers.value.find((m) => m.phones?.length);
  if (primaryMember?.phones?.[0]?.number) return primaryMember.phones[0].number;
  if (props.client.primary_phone) return props.client.primary_phone;
  return props.client.phones?.[0]?.number ?? null;
});

const clientSinceYear = computed(() => {
  if (!props.client.created_at) return null;
  const dt = new Date(props.client.created_at);
  return Number.isNaN(dt.getTime()) ? null : dt.getFullYear();
});

// ── New Quote Dropdown Menu ──────────────────────────────────────────────────

function navigateNewQuote(routeName: string) {
  tabStore.pendingNewTab = true;
  void router.push({
    name: routeName,
    params: { customerCode: props.customerCode },
    query: { returnTo: route.fullPath },
  });
}

const newQuoteMenuItems = computed<MenuItem[]>(() => {
  if (!props.client.policy_rewrite_global_enabled) {
    return [
      {
        label: "Open Quotes Tab",
        icon: "pi pi-clock",
        command: () => emit("update:activeTab", "quotes"),
      },
    ];
  }
  return [
    {
      label: "Auto Policy Quote",
      icon: "pi pi-car",
      command: () => navigateNewQuote("policy-rewrite-auto-quote-new"),
    },
    {
      label: "Home / Property Quote",
      icon: "pi pi-home",
      command: () => navigateNewQuote("policy-rewrite-home-quote-new"),
    },
    {
      label: "Commercial Policy Quote",
      icon: "pi pi-building",
      command: () => navigateNewQuote("policy-rewrite-commercial-quote-new"),
    },
    {
      label: "Garage Auto Quote",
      icon: "pi pi-car",
      command: () => navigateNewQuote("policy-rewrite-garage-auto-quote-new"),
    },
  ];
});

// ── KPI Calculations (v2.0: Total Commission replaces Next Renewal) ──────────

const activePolicies = computed(() =>
  props.issuedRewritePolicies.filter(
    (p) =>
      !p.is_historical_stub &&
      p.recorded_status !== "cancelled" &&
      p.term_state !== "expired" &&
      p.term_state !== "cancelled",
  ),
);

const totalInForcePremium = computed(() => {
  let sum = 0;
  let hasIncomplete = false;
  for (const p of activePolicies.value) {
    if (p.opening_premium_unrecorded) {
      hasIncomplete = true;
      continue;
    }
    if (p.financial_summary) {
      if (p.financial_summary.premium_complete && p.financial_summary.net_term_premium != null) {
        sum += Number(p.financial_summary.net_term_premium);
      } else {
        hasIncomplete = true;
      }
    } else if (p.premium != null) {
      sum += Number(p.premium);
    }
  }
  return { sum, hasIncomplete };
});

const activeLobSummary = computed(() => {
  const uniqueLobs = [...new Set(activePolicies.value.map((p) => p.line_of_business_name))];
  if (!uniqueLobs.length) return "No active policies";
  const count = activePolicies.value.length;
  const label = count === 1 ? "1 active policy" : `${count} active policies`;
  return `${label} · ${uniqueLobs.slice(0, 3).join(", ")}`;
});

const totalAccountCommission = computed(() => {
  let confirmedSum = 0;
  let confirmedCount = 0;
  let pendingCount = 0;

  for (const p of activePolicies.value) {
    const tx = p.transaction;
    if (tx?.status === "confirmed" && tx.agent_amount != null) {
      confirmedSum += Number(tx.agent_amount);
      confirmedCount += 1;
    } else if (tx?.status === "pending" || (p.financial_summary?.pending_transactions ?? 0) > 0) {
      pendingCount += 1;
    }
  }

  if (confirmedCount === 0 && pendingCount === 0 && props.client.total_commission != null) {
    return {
      sum: Number(props.client.total_commission),
      hasConfirmed: true,
      hasPending: false,
      pendingCount: 0,
    };
  }

  return {
    sum: confirmedSum,
    hasConfirmed: confirmedCount > 0,
    hasPending: pendingCount > 0,
    pendingCount,
  };
});

const attentionItems = computed(() => {
  let count = 0;
  let firstPolicyId: number | null = null;
  let firstPolicyNumber: string | null = null;
  let label = "No pending items";

  for (const p of props.issuedRewritePolicies) {
    if (p.is_historical_stub) continue;
    const pendingTx = p.financial_summary
      ? (p.financial_summary.pending_transactions ?? 0)
      : p.transaction?.status === "pending"
        ? 1
        : 0;
    const issues = pendingTx + (p.opening_premium_unrecorded ? 1 : 0);
    if (issues > 0) {
      count += issues;
      if (firstPolicyId == null) {
        firstPolicyId = p.id;
        firstPolicyNumber = p.policy_number ?? `Policy #${p.id}`;
        label = pendingTx > 0 ? "Pending transaction financials" : "Opening premium unrecorded";
      }
    }
  }
  return { count, firstPolicyId, firstPolicyNumber, label };
});

const focusPolicyId = ref<number | null>(null);

function focusPendingAttention() {
  emit("update:activeTab", "policies");
  if (attentionItems.value.firstPolicyId != null) {
    focusPolicyId.value = null;
    queueMicrotask(() => {
      focusPolicyId.value = attentionItems.value.firstPolicyId;
    });
  }
}

// ── Live Open Activities (KPI + Right Rail Follow-Ups) ───────────────────────

const openActivities = ref<ClientActivity[]>([]);
const openActivitiesTotal = ref(0);
const openActivitiesLoading = ref(false);
let openActivitiesSeq = 0;
const showActivityDialog = ref(false);
const showCloseActivityDialog = ref(false);
const activityToClose = ref<{ id: number; title: string; client_name?: string | null } | null>(
  null,
);
const activityTabFilter = ref<string>("all");

const priorityOpenCount = computed(
  () => openActivities.value.filter((a) => a.priority === "urgent" || a.priority === "high").length,
);
const railFollowUps = computed(() => openActivities.value.slice(0, 3));
const showAttentionBanner = computed(
  () =>
    !props.rewriteLoading &&
    (attentionItems.value.count > 0 || openActivitiesTotal.value > 0),
);

async function loadOpenActivities() {
  if (!props.customerCode) return;
  const seq = ++openActivitiesSeq;
  openActivitiesLoading.value = true;
  try {
    const res = await activitiesApi.list({
      "filter[client_customer_code_eq]": props.customerCode,
      "filter[status_eq]": "open",
      sort: "created_at",
      order: "desc",
      limit: 25,
    });
    if (seq !== openActivitiesSeq) return;
    openActivities.value = res.data ?? [];
    openActivitiesTotal.value = res.total ?? openActivities.value.length;
  } catch {
    if (seq !== openActivitiesSeq) return;
    openActivities.value = [];
    openActivitiesTotal.value = 0;
  } finally {
    if (seq === openActivitiesSeq) openActivitiesLoading.value = false;
  }
}

function jumpToOpenActivities() {
  activityTabFilter.value = "open";
  emit("update:activeTab", "activities");
  activitiesTabRef.value?.setFilter?.("open");
}

function onActivityCreatedFromHeader() {
  showActivityDialog.value = false;
  void loadOpenActivities();
  activitiesTabRef.value?.load?.();
}

function promptCloseFollowUp(activity: ClientActivity) {
  activityToClose.value = {
    id: activity.id,
    title: activity.title,
    client_name: props.client.name,
  };
  showCloseActivityDialog.value = true;
}

function onRailActivityClosed() {
  void loadOpenActivities();
  activitiesTabRef.value?.load?.();
}

// ── Inline Account Notes Editor & Collapsible Rail Cards ─────────────────────

const followUpsExpanded = ref(true);
const notesExpanded = ref(true);
const editingNotes = ref(false);
const notesDraft = ref("");
const savingNotes = ref(false);

function startEditingNotes() {
  notesDraft.value = props.clientNotes ?? "";
  notesExpanded.value = true;
  editingNotes.value = true;
}

function cancelEditingNotes() {
  editingNotes.value = false;
}

async function saveInlineNotes() {
  if (savingNotes.value) return;
  savingNotes.value = true;
  const trimmed = notesDraft.value.trim() || null;
  try {
    const useEntityNotes =
      props.client.customer_type === "commercial" &&
      entityMember.value != null &&
      Boolean(entityMember.value.notes);

    if (useEntityNotes && entityMember.value) {
      await membersApi.update(entityMember.value.id, {
        notes: trimmed,
        version: entityMember.value.version,
      });
    } else {
      await accountsApi.update(props.client.customer_code, {
        notes: trimmed,
        version: props.client.version,
      });
    }
    editingNotes.value = false;
    toast.add({ severity: "success", summary: "Notes saved", life: 2500 });
    emit("client-changed");
  } catch {
    toast.add({
      severity: "error",
      summary: "Could not save notes",
      detail: "Please reload and try again.",
      life: 4000,
    });
  } finally {
    savingNotes.value = false;
  }
}

async function copyAddress() {
  if (!formattedFullAddress.value) return;
  try {
    await navigator.clipboard?.writeText(formattedFullAddress.value);
    toast.add({
      severity: "success",
      summary: "Address copied",
      detail: formattedFullAddress.value,
      life: 2000,
    });
  } catch {
    // Clipboard unavailable
  }
}

const currentTabValue = computed(() =>
  ["policies", "quotes", "activities", "documents", "emails"].includes(props.activeTab)
    ? props.activeTab
    : "policies",
);

watch(
  () => props.customerCode,
  () => {
    editingNotes.value = false;
    focusPolicyId.value = null;
    void loadOpenActivities();
  },
);

onMounted(() => {
  void loadOpenActivities();
});

defineExpose({
  accountMembers,
  loadMembers: () => membersRailRef.value?.loadMembers?.(),
  openUploadDocument: () => documentsTabRef.value?.openUpload?.(),
  refreshActivities: () => {
    void loadOpenActivities();
    activitiesTabRef.value?.load?.();
    emailsTabRef.value?.load?.();
  },
});
</script>

<template>
  <div class="classic-v2-root space-y-3.5">
    <!-- Full-Width Top Notification Banners -->
    <Message v-if="supportingDataWarning" severity="warn" :closable="false">
      <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <span class="text-sm leading-6 text-surface-700">{{ supportingDataWarning }}</span>
        <Button
          label="Retry supporting data"
          severity="secondary"
          outlined
          size="small"
          @click="emit('retry-supporting-data')"
        />
      </div>
    </Message>

    <div v-if="showAttentionBanner" class="im-alert-bar">
      <div class="flex items-center gap-2 min-w-0">
        <span class="h-1.5 w-1.5 shrink-0 rounded-none bg-amber-500" />
        <span class="truncate">
          <strong class="font-semibold">Action needed:</strong>
          <template v-if="attentionItems.count > 0">
            {{ attentionItems.count }} {{ attentionItems.label.toLowerCase() }}
            <template v-if="attentionItems.firstPolicyNumber">
              on <strong class="font-semibold">{{ attentionItems.firstPolicyNumber }}</strong>
            </template>
          </template>
          <template v-if="attentionItems.count > 0 && openActivities.length > 0">
            &middot;
          </template>
          <template v-if="openActivities.length > 0">
            {{ openActivities.length }} open
            {{ openActivities.length === 1 ? "follow-up" : "follow-ups" }}
            <template v-if="priorityOpenCount > 0">
              ({{ priorityOpenCount }} high/urgent)
            </template>
          </template>
        </span>
      </div>
      <div class="flex items-center gap-3 shrink-0">
        <button
          v-if="attentionItems.count > 0"
          type="button"
          class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-current hover:underline"
          @click="focusPendingAttention"
        >
          Review policy &rarr;
        </button>
        <button
          v-if="openActivities.length > 0"
          type="button"
          class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-current hover:underline"
          @click="jumpToOpenActivities"
        >
          View activities &rarr;
        </button>
      </div>
    </div>

    <!-- 1. CLASSIC COMPACT ACCOUNT HEADER (Design Language v2.0: 2px panel, 4px controls, 0px status dot) -->
    <header class="im-panel p-4">
      <div class="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
        <!-- Left Identity -->
        <div class="flex items-start gap-3 min-w-0">
          <Button
            icon="pi pi-arrow-left"
            text
            severity="secondary"
            size="small"
            class="h-8! w-8! shrink-0 mt-0.5 rounded!"
            aria-label="Back"
            @click="emit('back')"
          />

          <div
            class="hidden sm:flex h-10 w-10 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50 text-xs font-bold text-surface-700"
          >
            {{ accountInitials }}
          </div>

          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-2">
              <h2 class="m-0 text-xl font-semibold leading-tight tracking-tight text-surface-900">
                {{ client.name }}
              </h2>
              <span
                class="inline-flex items-center gap-1.5 rounded-[2px] border px-2 py-0.5 text-[11px] font-semibold"
                :class="
                  client.active
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300'
                    : 'border-red-200 bg-red-50 text-red-600 dark:border-red-800/60 dark:bg-red-950/50 dark:text-red-300'
                "
              >
                <span
                  class="h-1.5 w-1.5 shrink-0 rounded-none"
                  :class="client.active ? 'bg-emerald-600' : 'bg-red-600'"
                />
                {{ client.active ? "Active" : "Inactive" }}
              </span>
              <span
                class="rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[11px] font-semibold text-surface-600"
              >
                {{ client.customer_type === "commercial" ? "Commercial" : "Personal" }}
              </span>
              <span
                v-if="client.is_prospect"
                class="rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[11px] font-semibold text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/35 dark:text-amber-300"
              >
                Prospect
              </span>
              <button
                v-if="isAdmin"
                type="button"
                class="cursor-pointer rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-600 transition-colors hover:border-surface-300 hover:bg-surface-100 hover:text-surface-900"
                v-tooltip.top="'Change customer code'"
                @click="emit('open-change-code')"
              >
                #{{ client.customer_code }}
              </button>
              <span
                v-else
                class="rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-600"
              >
                #{{ client.customer_code }}
              </span>
            </div>

            <!-- Inline primary phone & client since -->
            <div
              v-if="primaryPhone || clientSinceYear"
              class="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs text-surface-500"
            >
              <a
                v-if="primaryPhone"
                :href="'tel:' + primaryPhone"
                class="inline-flex items-center gap-1 font-semibold tabular-nums text-surface-800 hover:text-primary no-underline"
              >
                {{ primaryPhone }}
              </a>
              <span v-if="primaryPhone && clientSinceYear" class="text-surface-300">&middot;</span>
              <span v-if="clientSinceYear">Client since {{ clientSinceYear }}</span>
            </div>
          </div>
        </div>

        <!-- Right Classic Promoted Actions -->
        <div class="flex flex-wrap items-center gap-1.5 shrink-0">
          <template v-if="canWritePolicies">
            <Button
              label="New Quote"
              icon="pi pi-plus"
              size="small"
              class="h-8!"
              @click="newQuoteMenuRef?.toggle($event)"
            />
            <Menu ref="newQuoteMenuRef" :model="newQuoteMenuItems" popup />
          </template>
          <Button
            v-if="canWriteClient"
            label="Log Activity"
            icon="pi pi-list-check"
            severity="secondary"
            outlined
            size="small"
            class="h-8!"
            @click="showActivityDialog = true"
          />
          <Button
            label="Email"
            icon="pi pi-envelope"
            severity="secondary"
            outlined
            size="small"
            class="h-8!"
            @click="emit('send-email')"
          />
          <Button
            v-if="canWriteClient"
            label="Edit"
            icon="pi pi-pencil"
            severity="secondary"
            outlined
            size="small"
            class="h-8!"
            @click="emit('edit-account')"
          />
          <template v-if="overflowActionItems.length">
            <Button
              icon="pi pi-ellipsis-v"
              severity="secondary"
              outlined
              size="small"
              class="h-8! w-8!"
              aria-label="More actions"
              v-tooltip.top="'More actions'"
              @click="overflowMenuRef?.toggle($event)"
            />
            <Menu ref="overflowMenuRef" :model="overflowActionItems" popup />
          </template>
        </div>
      </div>
    </header>

    <!-- 2. JOINED HAIRLINE 4-CELL KPI STRIP (Design Language v2.0 + Total Commission) -->
    <section
      aria-label="Account summary"
      class="im-kpi-strip grid-cols-2 lg:grid-cols-4"
    >
      <!-- In-Force Premium -->
      <button
        type="button"
        class="im-kpi-cell cursor-pointer border-none text-left transition-colors hover:bg-surface-50"
        @click="emit('update:activeTab', 'policies')"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            In-Force Premium
          </span>
          <span
            v-if="totalInForcePremium.hasIncomplete"
            class="rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/35 dark:text-amber-300"
          >
            Partial
          </span>
        </div>
        <div class="mt-1 text-xl font-bold tabular-nums text-surface-900">
          {{ rewriteLoading ? "—" : formatCurrency(totalInForcePremium.sum) }}
        </div>
        <div class="mt-0.5 text-xs text-surface-500 truncate">
          {{ rewriteLoading ? "Loading policies..." : activeLobSummary }}
        </div>
      </button>

      <!-- Total Commission -->
      <button
        type="button"
        class="im-kpi-cell cursor-pointer border-none text-left transition-colors hover:bg-surface-50"
        @click="emit('update:activeTab', 'policies')"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Total Commission
          </span>
          <span
            v-if="totalAccountCommission.hasPending"
            class="rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/35 dark:text-amber-300"
          >
            {{ totalAccountCommission.pendingCount }} pending
          </span>
        </div>
        <div class="mt-1 text-xl font-bold tabular-nums text-surface-900">
          <template v-if="rewriteLoading">—</template>
          <template v-else-if="!totalAccountCommission.hasConfirmed && totalAccountCommission.hasPending">
            Pending
          </template>
          <template v-else>
            {{ formatCurrency(totalAccountCommission.sum) }}
          </template>
        </div>
        <div class="mt-0.5 text-xs text-surface-500 truncate">
          Confirmed net broker commission
        </div>
      </button>

      <!-- Open Activities -->
      <button
        type="button"
        class="im-kpi-cell cursor-pointer border-none text-left transition-colors hover:bg-surface-50"
        @click="jumpToOpenActivities"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Open Activities
          </span>
          <span
            class="h-1.5 w-1.5 shrink-0 rounded-none"
            :class="openActivitiesTotal ? 'bg-amber-500' : 'bg-emerald-600'"
          />
        </div>
        <div class="mt-1 text-xl font-bold tabular-nums text-surface-900">
          {{ openActivitiesLoading ? "—" : `${openActivitiesTotal} open` }}
        </div>
        <div class="mt-0.5 text-xs text-surface-500 truncate">
          <template v-if="openActivitiesTotal">
            {{
              priorityOpenCount
                ? `${priorityOpenCount} high/urgent priority`
                : openActivities[0]?.title
            }}
          </template>
          <template v-else>All caught up</template>
        </div>
      </button>

      <!-- Needs Attention -->
      <button
        type="button"
        class="im-kpi-cell cursor-pointer border-none text-left transition-colors hover:bg-surface-50"
        @click="focusPendingAttention"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Needs Attention
          </span>
          <span
            class="rounded-[2px] border px-1.5 py-0.5 text-[10px] font-semibold"
            :class="
              attentionItems.count
                ? 'border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/35 dark:text-amber-300'
                : 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/35 dark:text-emerald-300'
            "
          >
            {{ attentionItems.count ? "Action" : "Clear" }}
          </span>
        </div>
        <div
          class="mt-1 text-xl font-bold tabular-nums"
          :class="
            rewriteLoading
              ? 'text-surface-500'
              : attentionItems.count
                ? 'text-amber-700 dark:text-amber-400'
                : 'text-surface-900'
          "
        >
          {{
            rewriteLoading
              ? "—"
              : attentionItems.count
                ? `${attentionItems.count} pending`
                : "All clear"
          }}
        </div>
        <div class="mt-0.5 text-xs text-surface-500 truncate">
          {{ rewriteLoading ? "Checking financials..." : attentionItems.label }}
        </div>
      </button>
    </section>

    <!-- 3. CLASSIC TWO-COLUMN 8 / 4 MASTER-DETAIL WORKSPACE (Design Language v2.0) -->
    <div class="grid grid-cols-1 gap-3.5 xl:grid-cols-12 items-start">
      <!-- LEFT 8 COLS: Primary Tabbed Workbench -->
      <div class="xl:col-span-8 im-panel overflow-hidden">
        <Tabs
          :value="currentTabValue"
          class="classic-v2-tabs"
          @update:value="emit('update:activeTab', String($event))"
        >
          <TabList>
            <Tab value="policies">
              <i class="pi pi-shield mr-1.5 text-xs" />Policies
              <span
                class="ml-1.5 rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-600"
              >
                {{ issuedRewritePolicies.length }}
              </span>
            </Tab>
            <Tab value="quotes">
              <i class="pi pi-clock mr-1.5 text-xs" />Quotes
              <span
                v-if="unissuedRewriteQuotes.length"
                class="ml-1.5 rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-600"
              >
                {{ unissuedRewriteQuotes.length }}
              </span>
            </Tab>
            <Tab value="activities">
              <i class="pi pi-list-check mr-1.5 text-xs" />Activities
              <span
                v-if="openActivitiesTotal"
                class="ml-1.5 rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/35 dark:text-amber-300"
              >
                {{ openActivitiesTotal }}
              </span>
            </Tab>
            <Tab value="documents">
              <i class="pi pi-folder mr-1.5 text-xs" />Documents
            </Tab>
            <Tab value="emails">
              <i class="pi pi-envelope mr-1.5 text-xs" />Emails
            </Tab>
          </TabList>

          <TabPanels>
            <TabPanel value="policies">
              <RewriteAccountPoliciesCards
                :policies="issuedRewritePolicies"
                :customer-code="customerCode"
                :account-owner-id="client.writing_user_id"
                :loading="rewriteLoading"
                :error="rewriteLoadError"
                :focus-policy-id="focusPolicyId"
                @reload="emit('reload')"
                @new-quote="emit('update:activeTab', 'quotes')"
              />
            </TabPanel>

            <TabPanel value="quotes">
              <ClientQuotesTab
                :customer-code="customerCode"
                :client="client"
                :rewrite-quotes="unissuedRewriteQuotes"
                :rewrite-loading="rewriteLoading"
                :rewrite-load-error="rewriteLoadError"
                @reload="emit('quotes-reload', $event)"
              />
            </TabPanel>

            <TabPanel value="activities">
              <ClientActivitiesTab
                ref="activitiesTabRef"
                :key="customerCode"
                :customer-code="customerCode"
                :client-name="client.name"
                :initial-filter="activityTabFilter"
                @changed="loadOpenActivities"
              />
            </TabPanel>

            <TabPanel value="documents">
              <ClientDocumentsTab
                ref="documentsTabRef"
                :key="customerCode"
                :customer-code="customerCode"
                :account-owner-id="client.writing_user_id"
                @send-email="emit('document-send-email', $event)"
              />
            </TabPanel>

            <TabPanel value="emails">
              <AccountEmailsTab
                ref="emailsTabRef"
                :key="customerCode"
                :customer-code="customerCode"
                :can-write="canWriteClient"
                @compose="emit('send-email')"
                @reuse="emit('reuse-email', $event)"
              />
            </TabPanel>
          </TabPanels>
        </Tabs>
      </div>

      <!-- RIGHT 4 COLS: Classic Persistent Context Rail (v2.0 2px Architectural Panels) -->
      <aside class="xl:col-span-4 space-y-3.5">
        <!-- 1. Household / Contacts -->
        <div class="classic-v2-rail-wrapper">
          <AccountMembersRail
            ref="membersRailRef"
            :key="customerCode"
            :customer-code="customerCode"
            :customer-type="client.customer_type"
            :account-owner-id="client.writing_user_id"
            @add-member="emit('add-member')"
            @edit-member="emit('edit-member', $event)"
            @edit-link="emit('edit-link', $event)"
            @email-member="emit('send-email', $event)"
            @client-changed="emit('client-changed')"
          />
        </div>

        <!-- 2. Compact Mailing Address -->
        <section class="im-panel overflow-hidden">
          <div class="im-panel-header">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Mailing Address
            </span>
            <button
              v-if="formattedFullAddress"
              type="button"
              class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
              @click="copyAddress"
            >
              Copy
            </button>
          </div>
          <div class="p-3.5">
            <div v-if="addressStreet || cityLine" class="text-xs leading-relaxed">
              <p v-if="addressStreet" class="m-0 font-semibold text-surface-900">
                {{ addressStreet }}
              </p>
              <p v-if="cityLine" class="m-0 text-surface-500">{{ cityLine }}</p>
            </div>
            <p v-else class="m-0 text-xs text-surface-400">No address on file</p>
          </div>
        </section>

        <!-- 3. Open Follow-Ups (Collapsible) -->
        <section class="im-panel overflow-hidden">
          <div class="im-panel-header" :class="{ 'border-b-0!': !followUpsExpanded }">
            <button
              type="button"
              class="flex flex-1 cursor-pointer items-center gap-1.5 border-none bg-transparent p-0 text-left"
              :aria-expanded="followUpsExpanded"
              aria-label="Toggle Open Follow-Ups"
              @click="followUpsExpanded = !followUpsExpanded"
            >
              <i
                class="pi text-[10px] text-surface-400"
                :class="followUpsExpanded ? 'pi-chevron-down' : 'pi-chevron-right'"
              />
              <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                Open Follow-Ups ({{ openActivities.length }})
              </span>
            </button>
            <button
              type="button"
              class="shrink-0 cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
              @click.stop="jumpToOpenActivities"
            >
              View all
            </button>
          </div>

          <template v-if="followUpsExpanded">
            <div v-if="openActivitiesLoading" class="flex justify-center py-4">
              <i class="pi pi-spin pi-spinner text-surface-400" />
            </div>

            <div v-else-if="railFollowUps.length" class="divide-y divide-surface-200">
              <div
                v-for="act in railFollowUps"
                :key="act.id"
                class="flex items-start justify-between gap-2.5 p-3.5"
              >
                <div class="min-w-0">
                  <p class="m-0 text-xs font-semibold leading-snug text-surface-900">
                    {{ act.title }}
                  </p>
                  <div class="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-surface-500">
                    <span
                      class="font-semibold capitalize"
                      :class="
                        act.priority === 'urgent'
                          ? 'text-red-600'
                          : act.priority === 'high'
                            ? 'text-amber-700 dark:text-amber-400'
                            : 'text-surface-500'
                      "
                    >
                      {{ act.priority }}
                    </span>
                    <span v-if="act.follow_up_date">
                      &middot; Due {{ formatDate(act.follow_up_date) }}
                    </span>
                    <span v-else>&middot; {{ formatDate(act.created_at) }}</span>
                  </div>
                </div>
                <Button
                  v-if="canWriteClient"
                  label="Close"
                  size="small"
                  severity="secondary"
                  outlined
                  class="h-7! shrink-0 px-2! text-xs!"
                  @click="promptCloseFollowUp(act)"
                />
              </div>
            </div>

            <div v-else class="flex items-center justify-between gap-2 p-3.5">
              <p class="m-0 text-xs text-surface-500">No open follow-ups.</p>
              <Button
                v-if="canWriteClient"
                label="Log Activity"
                icon="pi pi-plus"
                size="small"
                severity="secondary"
                text
                class="h-7! text-xs!"
                @click="showActivityDialog = true"
              />
            </div>
          </template>
        </section>

        <!-- 4. Inline Account Notes (Collapsible) -->
        <section class="im-panel overflow-hidden">
          <div class="im-panel-header" :class="{ 'border-b-0!': !notesExpanded }">
            <button
              type="button"
              class="flex flex-1 cursor-pointer items-center gap-1.5 border-none bg-transparent p-0 text-left"
              :aria-expanded="notesExpanded"
              aria-label="Toggle Account Notes"
              @click="notesExpanded = !notesExpanded"
            >
              <i
                class="pi text-[10px] text-surface-400"
                :class="notesExpanded ? 'pi-chevron-down' : 'pi-chevron-right'"
              />
              <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                Account Notes
              </span>
            </button>
            <button
              v-if="canWriteClient && !editingNotes"
              type="button"
              class="shrink-0 cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
              @click.stop="startEditingNotes"
            >
              {{ clientNotes ? "Edit" : "Add note" }}
            </button>
          </div>
          <div v-if="notesExpanded" class="p-3.5">
            <template v-if="!editingNotes">
              <p
                v-if="clientNotes"
                class="m-0 whitespace-pre-wrap text-xs leading-relaxed text-surface-700"
              >
                {{ clientNotes }}
              </p>
              <p v-else class="m-0 text-xs text-surface-400">No account notes recorded yet.</p>
            </template>
            <div v-else class="space-y-2">
              <Textarea
                v-model="notesDraft"
                rows="4"
                auto-resize
                class="w-full text-xs!"
                placeholder="Add brokerage notes for this account..."
              />
              <div class="flex justify-end gap-1.5">
                <Button
                  label="Cancel"
                  size="small"
                  severity="secondary"
                  text
                  :disabled="savingNotes"
                  @click="cancelEditingNotes"
                />
                <Button
                  label="Save"
                  icon="pi pi-check"
                  size="small"
                  :loading="savingNotes"
                  @click="saveInlineNotes"
                />
              </div>
            </div>
          </div>
        </section>
      </aside>
    </div>

    <ActivityDialog
      v-model:visible="showActivityDialog"
      :prefilled-client-code="customerCode"
      @saved="onActivityCreatedFromHeader"
    />
    <CloseActivityDialog
      :visible="showCloseActivityDialog"
      :activity="activityToClose"
      @update:visible="showCloseActivityDialog = $event"
      @closed="onRailActivityClosed"
    />
  </div>
</template>

<style scoped>
.classic-v2-tabs :deep(.p-tablist-content) {
  overflow-x: auto;
  scrollbar-width: none;
}

.classic-v2-tabs :deep(.p-tablist-content::-webkit-scrollbar) {
  display: none;
}

.classic-v2-tabs :deep(.p-tablist-tab-list) {
  min-width: max-content;
  padding-inline: 0.5rem;
}

.classic-v2-tabs :deep(.p-tab) {
  min-height: 2.6rem;
  white-space: nowrap;
}

.classic-v2-rail-wrapper :deep(> section) {
  border-radius: 2px !important;
}
</style>

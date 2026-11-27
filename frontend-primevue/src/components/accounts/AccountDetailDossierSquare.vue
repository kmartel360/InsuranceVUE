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
  (e: "send-email"): void;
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
const canWriteClient = computed(() => can("clients.write"));
const canWritePolicies = computed(() => can("policies.write"));

const membersRailRef = ref<InstanceType<typeof AccountMembersRail>>();
const documentsTabRef = ref<InstanceType<typeof ClientDocumentsTab>>();
const activitiesTabRef = ref<InstanceType<typeof ClientActivitiesTab>>();
const newQuoteMenuRef = ref<InstanceType<typeof Menu>>();
const overflowMenuRef = ref<InstanceType<typeof Menu>>();

const accountMembers = computed<AccountMember[]>(
  () => membersRailRef.value?.accountMembers ?? [],
);
const entityMember = computed(
  () => accountMembers.value.find((m) => m.member_type === "entity") ?? null,
);

// ── Dossier identity & contact details ───────────────────────────────────────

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

const primaryEmail = computed(() => {
  if (props.client.customer_type === "commercial" && entityMember.value?.emails?.length) {
    return entityMember.value.emails[0]?.email ?? null;
  }
  const primaryMember =
    accountMembers.value.find((m) => m.is_primary && m.emails?.length) ??
    accountMembers.value.find((m) => m.emails?.length);
  if (primaryMember?.emails?.[0]?.email) return primaryMember.emails[0].email;
  if (props.client.primary_email) return props.client.primary_email;
  return props.client.emails?.[0]?.email ?? null;
});

const clientSinceYear = computed(() => {
  if (!props.client.created_at) return null;
  const dt = new Date(props.client.created_at);
  return Number.isNaN(dt.getTime()) ? null : dt.getFullYear();
});

// ── New Quote dropdown menu ──────────────────────────────────────────────────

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

// ── Dossier 2x2 Snapshot KPIs (with Total Commission replacing Next Renewal) ─

const activePolicies = computed(() =>
  props.issuedRewritePolicies.filter(
    (p) =>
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

  // Fallback to account-level total_commission when no confirmed rewrite transactions exist yet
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
        if (pendingTx > 0) label = "Pending financial confirmation";
        else label = "Opening premium unrecorded";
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
    requestAnimationFrame(() => {
      focusPolicyId.value = attentionItems.value.firstPolicyId;
    });
  }
}

// ── Open Activities & Follow-Ups ─────────────────────────────────────────────

const openActivities = ref<ClientActivity[]>([]);
const openActivitiesLoading = ref(false);
const activityTabFilter = ref<string>("all");
const showActivityDialog = ref(false);
const showCloseActivityDialog = ref(false);
const activityToClose = ref<ClientActivity | null>(null);

async function loadOpenActivities() {
  if (!props.customerCode) return;
  openActivitiesLoading.value = true;
  try {
    const res = await activitiesApi.list({
      "filter[client_customer_code_eq]": props.customerCode,
      "filter[status_eq]": "open",
      sort: "created_at",
      order: "desc",
      limit: 25,
    });
    openActivities.value = res.data ?? [];
  } catch {
    openActivities.value = [];
  } finally {
    openActivitiesLoading.value = false;
  }
}

const priorityOpenCount = computed(
  () => openActivities.value.filter((a) => a.priority === "high" || a.priority === "urgent").length,
);

const upcomingFollowUps = computed(() => openActivities.value.slice(0, 4));

const showAttentionBanner = computed(
  () =>
    !props.rewriteLoading &&
    (attentionItems.value.count > 0 || openActivities.value.length > 0),
);

function jumpToOpenActivities() {
  activityTabFilter.value = "open";
  emit("update:activeTab", "activities");
  activitiesTabRef.value?.setFilter?.("open");
}

function promptCloseFollowUp(act: ClientActivity) {
  activityToClose.value = act;
  showCloseActivityDialog.value = true;
}

async function onActivityClosed() {
  await loadOpenActivities();
  activitiesTabRef.value?.load?.();
}

async function onActivityCreated() {
  showActivityDialog.value = false;
  await loadOpenActivities();
  activitiesTabRef.value?.load?.();
}

// ── Inline Account Notes editing ─────────────────────────────────────────────

const editingNotes = ref(false);
const notesDraft = ref("");
const savingNotes = ref(false);

function startEditingNotes() {
  notesDraft.value = props.clientNotes ?? "";
  editingNotes.value = true;
}

function cancelEditingNotes() {
  editingNotes.value = false;
  notesDraft.value = "";
}

async function saveInlineNotes() {
  savingNotes.value = true;
  try {
    const trimmed = notesDraft.value.trim() || null;
    if (props.client.customer_type === "commercial" && entityMember.value) {
      await membersApi.update(entityMember.value.id, {
        notes: trimmed,
        version: entityMember.value.version,
      });
    } else {
      await accountsApi.update(props.customerCode, {
        notes: trimmed,
        version: props.client.version,
      });
    }
    editingNotes.value = false;
    toast.add({ severity: "success", summary: "Notes saved", life: 2500 });
    emit("client-changed");
  } catch (err: unknown) {
    const e = err as { response?: { data?: { message?: string } } };
    toast.add({
      severity: "error",
      summary: "Could not save notes",
      detail: e?.response?.data?.message ?? "Please try again.",
      life: 4000,
    });
  } finally {
    savingNotes.value = false;
  }
}

async function copyText(label: string, value: string | null) {
  if (!value) return;
  try {
    await navigator.clipboard?.writeText(value);
    toast.add({ severity: "success", summary: `${label} copied`, detail: value, life: 2000 });
  } catch {
    // Clipboard unavailable
  }
}

// ── Lifecycle & exposed methods ──────────────────────────────────────────────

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
  openGenerateDocument: () => documentsTabRef.value?.openGenerate?.(),
  openUploadDocument: () => documentsTabRef.value?.openUpload?.(),
});
</script>

<template>
  <div class="square-dossier-root space-y-3">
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

    <div
      v-if="showAttentionBanner"
      class="flex flex-wrap items-center justify-between gap-2.5 rounded-none border border-amber-200 border-l-[3px] border-l-amber-500 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-800"
    >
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
          class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-amber-800 hover:underline"
          @click="focusPendingAttention"
        >
          Review policy &rarr;
        </button>
        <button
          v-if="openActivities.length > 0"
          type="button"
          class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-amber-800 hover:underline"
          @click="jumpToOpenActivities"
        >
          Open tasks &rarr;
        </button>
      </div>
    </div>

    <div class="grid grid-cols-1 gap-4 xl:grid-cols-[316px_minmax(0,1fr)] items-start">
    <!-- ── LEFT PINNED SQUARE ACCOUNT DOSSIER ───────────────────────────── -->
    <aside class="space-y-3.5 xl:sticky xl:top-4">
      <!-- Profile + Quick Actions + 2x2 Snapshot + Contacts -->
      <section
        aria-label="Account dossier"
        class="rounded-none border border-surface-200 bg-surface-0"
      >
        <div class="p-4">
          <div class="mb-2.5 flex items-center justify-between gap-2">
            <button
              type="button"
              class="inline-flex cursor-pointer items-center gap-1 border-none bg-transparent p-0 text-xs font-semibold text-surface-500 hover:text-surface-900"
              aria-label="Back to accounts"
              @click="emit('back')"
            >
              <i class="pi pi-arrow-left text-[11px]" />
              Accounts
            </button>
            <div class="flex flex-wrap items-center gap-1">
              <span
                class="inline-flex items-center gap-1.5 rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold"
                :class="
                  client.active
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                    : 'border-red-200 bg-red-50 text-red-600'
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
                class="rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[11px] font-semibold text-amber-800"
              >
                Prospect
              </span>
            </div>
          </div>

          <div class="flex items-center gap-3 min-w-0">
            <div
              class="flex h-10 w-10 shrink-0 items-center justify-center rounded-none border border-surface-200 bg-surface-50 text-sm font-bold text-surface-700"
            >
              {{ accountInitials }}
            </div>
            <div class="min-w-0 flex-1">
              <h2 class="m-0 break-words text-lg font-semibold leading-snug tracking-tight text-surface-900">
                {{ client.name }}
              </h2>
              <div class="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-surface-500">
                <button
                  v-if="canWriteClient"
                  type="button"
                  class="cursor-pointer rounded-[2px] border border-transparent bg-transparent px-1 py-0 text-xs tabular-nums text-surface-500 transition-colors hover:border-surface-200 hover:text-surface-900"
                  v-tooltip.top="'Change customer code'"
                  @click="emit('open-change-code')"
                >
                  #{{ client.customer_code }}
                </button>
                <span v-else class="tabular-nums">#{{ client.customer_code }}</span>
                <template v-if="clientSinceYear">
                  <span class="text-surface-300">&middot;</span>
                  <span>Since {{ clientSinceYear }}</span>
                </template>
              </div>
            </div>
          </div>

          <!-- Quick Action Bar -->
          <div class="mt-3.5 flex items-center gap-1.5">
            <template v-if="canWritePolicies">
              <Button
                label="New Quote"
                icon="pi pi-plus"
                size="small"
                class="h-8! flex-1 rounded-[2px]! text-xs!"
                @click="newQuoteMenuRef?.toggle($event)"
              />
              <Menu ref="newQuoteMenuRef" :model="newQuoteMenuItems" popup />
            </template>
            <Button
              icon="pi pi-envelope"
              severity="secondary"
              outlined
              size="small"
              class="h-8! w-8! shrink-0 rounded-[2px]!"
              aria-label="Send email"
              v-tooltip.top="'Send email'"
              @click="emit('send-email')"
            />
            <Button
              v-if="canWriteClient"
              icon="pi pi-pencil"
              severity="secondary"
              outlined
              size="small"
              class="h-8! w-8! shrink-0 rounded-[2px]!"
              aria-label="Edit account"
              v-tooltip.top="'Edit account'"
              @click="emit('edit-account')"
            />
            <template v-if="overflowActionItems.length">
              <Button
                icon="pi pi-ellipsis-h"
                severity="secondary"
                outlined
                size="small"
                class="h-8! w-8! shrink-0 rounded-[2px]!"
                aria-label="More actions"
                v-tooltip.top="'More actions'"
                @click="overflowMenuRef?.toggle($event)"
              />
              <Menu ref="overflowMenuRef" :model="overflowActionItems" popup />
            </template>
          </div>
        </div>

        <!-- Hairline-Divided 2x2 Snapshot Grid -->
        <div
          aria-label="Account summary"
          class="grid grid-cols-2 gap-px border-y border-surface-200 bg-surface-200"
        >
          <!-- In-Force Premium -->
          <button
            type="button"
            class="cursor-pointer border-none bg-surface-0 px-3.5 py-2.5 text-left transition-colors hover:bg-surface-50"
            @click="emit('update:activeTab', 'policies')"
          >
            <div class="flex items-center justify-between gap-1">
              <span class="text-[10px] font-semibold uppercase tracking-wider text-surface-500">
                In-Force Prem.
              </span>
              <span
                v-if="totalInForcePremium.hasIncomplete"
                class="rounded-[2px] border border-amber-200 bg-amber-50 px-1 text-[10px] font-semibold text-amber-800"
              >
                Partial
              </span>
            </div>
            <div class="mt-0.5 text-sm font-bold tabular-nums text-surface-900">
              {{ rewriteLoading ? "—" : formatCurrency(totalInForcePremium.sum) }}
            </div>
          </button>

          <!-- Total Commission (replaces Next Renewal) -->
          <button
            type="button"
            class="cursor-pointer border-none bg-surface-0 px-3.5 py-2.5 text-left transition-colors hover:bg-surface-50"
            @click="emit('update:activeTab', 'policies')"
          >
            <div class="flex items-center justify-between gap-1">
              <span class="text-[10px] font-semibold uppercase tracking-wider text-surface-500">
                Total Comm.
              </span>
              <span
                v-if="totalAccountCommission.hasPending"
                class="rounded-[2px] border border-amber-200 bg-amber-50 px-1 text-[10px] font-semibold text-amber-800"
                :title="`${totalAccountCommission.pendingCount} active ${totalAccountCommission.pendingCount === 1 ? 'policy has' : 'policies have'} pending financials`"
              >
                Pending
              </span>
            </div>
            <div class="mt-0.5 text-sm font-bold tabular-nums text-surface-900">
              <template v-if="rewriteLoading">—</template>
              <template v-else-if="!totalAccountCommission.hasConfirmed && totalAccountCommission.hasPending">
                Pending
              </template>
              <template v-else>
                {{ formatCurrency(totalAccountCommission.sum) }}
              </template>
            </div>
          </button>

          <!-- Active Policies -->
          <button
            type="button"
            class="cursor-pointer border-none bg-surface-0 px-3.5 py-2.5 text-left transition-colors hover:bg-surface-50"
            @click="emit('update:activeTab', 'policies')"
          >
            <div class="text-[10px] font-semibold uppercase tracking-wider text-surface-500">
              Active Policies
            </div>
            <div class="mt-0.5 text-sm font-bold tabular-nums text-surface-900">
              {{
                rewriteLoading
                  ? "—"
                  : `${activePolicies.length} ${activePolicies.length === 1 ? "policy" : "policies"}`
              }}
            </div>
          </button>

          <!-- Needs Attention -->
          <button
            type="button"
            class="cursor-pointer border-none bg-surface-0 px-3.5 py-2.5 text-left transition-colors hover:bg-surface-50"
            @click="focusPendingAttention"
          >
            <div class="text-[10px] font-semibold uppercase tracking-wider text-surface-500">
              Attention
            </div>
            <div
              class="mt-0.5 text-sm font-bold tabular-nums"
              :class="
                rewriteLoading
                  ? 'text-surface-500'
                  : attentionItems.count
                    ? 'text-amber-700'
                    : 'text-emerald-700'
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
          </button>
        </div>

        <!-- Single-Source Contact Details -->
        <div class="space-y-2.5 p-4 text-xs">
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <div class="text-[10px] font-semibold uppercase tracking-wider text-surface-500">
                Primary Phone
              </div>
              <a
                v-if="primaryPhone"
                :href="'tel:' + primaryPhone"
                class="mt-0.5 block font-semibold tabular-nums text-surface-900 no-underline hover:text-primary"
              >
                {{ primaryPhone }}
              </a>
              <span v-else class="mt-0.5 block text-surface-400">Not on file</span>
            </div>
            <button
              v-if="primaryPhone"
              type="button"
              class="cursor-pointer border-none bg-transparent p-0 text-[11px] font-semibold text-surface-500 hover:text-surface-900 hover:underline"
              @click="copyText('Phone', primaryPhone)"
            >
              Copy
            </button>
          </div>

          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <div class="text-[10px] font-semibold uppercase tracking-wider text-surface-500">
                Email
              </div>
              <button
                v-if="primaryEmail"
                type="button"
                class="mt-0.5 block max-w-full cursor-pointer truncate border-none bg-transparent p-0 text-left text-xs font-medium text-surface-700 hover:text-surface-900 hover:underline"
                @click="emit('send-email')"
              >
                {{ primaryEmail }}
              </button>
              <span v-else class="mt-0.5 block text-surface-400">Not on file</span>
            </div>
            <button
              v-if="primaryEmail"
              type="button"
              class="cursor-pointer border-none bg-transparent p-0 text-[11px] font-semibold text-surface-500 hover:text-surface-900 hover:underline"
              @click="copyText('Email', primaryEmail)"
            >
              Copy
            </button>
          </div>

          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <div class="text-[10px] font-semibold uppercase tracking-wider text-surface-500">
                Mailing Address
              </div>
              <div v-if="addressStreet || cityLine" class="mt-0.5 leading-snug">
                <div v-if="addressStreet" class="font-medium text-surface-900">
                  {{ addressStreet }}
                </div>
                <div v-if="cityLine" class="text-surface-500">{{ cityLine }}</div>
              </div>
              <span v-else class="mt-0.5 block text-surface-400">Not on file</span>
            </div>
            <button
              v-if="formattedFullAddress"
              type="button"
              class="cursor-pointer border-none bg-transparent p-0 text-[11px] font-semibold text-surface-500 hover:text-surface-900 hover:underline"
              @click="copyText('Address', formattedFullAddress)"
            >
              Copy
            </button>
          </div>
        </div>
      </section>

      <!-- Household / Contacts Rail (Squared) -->
      <div class="square-rail-wrapper">
        <AccountMembersRail
          ref="membersRailRef"
          :key="customerCode"
          :customer-code="customerCode"
          :customer-type="client.customer_type"
          :account-owner-id="client.writing_user_id"
          @add-member="emit('add-member')"
          @edit-member="emit('edit-member', $event)"
          @edit-link="emit('edit-link', $event)"
          @client-changed="emit('client-changed')"
        />
      </div>

      <!-- Inline Account Notes -->
      <section class="rounded-none border border-surface-200 bg-surface-0">
        <div
          class="flex items-center justify-between border-b border-surface-200 bg-surface-50/70 px-4 py-2.5"
        >
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Account Notes
          </span>
          <button
            v-if="canWriteClient && !editingNotes"
            type="button"
            class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
            @click="startEditingNotes"
          >
            {{ clientNotes ? "Edit" : "Add note" }}
          </button>
        </div>
        <div class="p-4">
          <template v-if="!editingNotes">
            <p
              v-if="clientNotes"
              class="m-0 whitespace-pre-wrap text-xs leading-relaxed text-surface-700"
            >
              {{ clientNotes }}
            </p>
            <p v-else class="m-0 text-xs text-surface-400">
              No account notes recorded yet.
            </p>
          </template>
          <div v-else class="space-y-2">
            <Textarea
              v-model="notesDraft"
              rows="4"
              auto-resize
              class="w-full rounded-[2px]! text-xs!"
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
                class="rounded-[2px]!"
                :loading="savingNotes"
                @click="saveInlineNotes"
              />
            </div>
          </div>
        </div>
      </section>
    </aside>

    <!-- ── RIGHT WIDE WORKSPACE ─────────────────────────────────────────── -->
    <div class="min-w-0 space-y-4">
      <!-- Primary Tabbed Workspace (Full height on right) -->
      <section class="rounded-none border border-surface-200 bg-surface-0 overflow-hidden">
        <Tabs
          :value="activeTab"
          class="square-dossier-tabs"
          @update:value="emit('update:activeTab', String($event))"
        >
          <div
            class="flex flex-wrap items-center justify-between gap-2 border-b border-surface-200 bg-surface-50/70 pr-3"
          >
            <TabList class="flex-1">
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
                  v-if="openActivities.length"
                  class="ml-1.5 rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-amber-800"
                >
                  {{ openActivities.length }}
                </span>
              </Tab>
              <Tab value="documents">
                <i class="pi pi-folder mr-1.5 text-xs" />Documents
              </Tab>
            </TabList>

            <Button
              v-if="canWriteClient"
              label="Log Activity"
              icon="pi pi-plus"
              severity="secondary"
              outlined
              size="small"
              class="h-7! shrink-0 rounded-[2px]! text-xs!"
              @click="showActivityDialog = true"
            />
          </div>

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
                :initial-filter="activityTabFilter ?? undefined"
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
          </TabPanels>
        </Tabs>
      </section>

      <!-- Upcoming Follow-Ups Strip (shown below non-activity tabs) -->
      <section
        v-if="activeTab !== 'activities'"
        class="rounded-none border border-surface-200 bg-surface-0"
      >
        <div
          class="flex items-center justify-between border-b border-surface-200 bg-surface-50/70 px-4 py-2.5"
        >
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Upcoming Follow-Ups
          </span>
          <button
            type="button"
            class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
            @click="jumpToOpenActivities"
          >
            All activities &rarr;
          </button>
        </div>

        <div v-if="openActivitiesLoading" class="flex justify-center py-4">
          <i class="pi pi-spin pi-spinner text-surface-400" />
        </div>

        <div v-else-if="upcomingFollowUps.length" class="divide-y divide-surface-100">
          <div
            v-for="act in upcomingFollowUps"
            :key="act.id"
            class="flex items-start justify-between gap-3 px-4 py-3"
          >
            <div class="min-w-0">
              <p class="m-0 text-xs font-semibold leading-snug text-surface-900">
                {{ act.title }}
              </p>
              <div class="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-surface-500">
                <span
                  class="font-semibold capitalize"
                  :class="
                    act.priority === 'urgent'
                      ? 'text-red-600'
                      : act.priority === 'high'
                        ? 'text-amber-700'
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
              class="h-7! shrink-0 rounded-[2px]! px-2.5! text-xs!"
              @click="promptCloseFollowUp(act)"
            />
          </div>
        </div>

        <div v-else class="flex items-center justify-between gap-2 px-4 py-3">
          <p class="m-0 text-xs text-surface-500">No open follow-ups.</p>
          <Button
            v-if="canWriteClient"
            label="Log Activity"
            icon="pi pi-plus"
            size="small"
            severity="secondary"
            text
            class="h-7! rounded-[2px]! text-xs!"
            @click="showActivityDialog = true"
          />
        </div>
      </section>
    </div>
    </div>

    <!-- Shared Quick Activity Dialogs -->
    <ActivityDialog
      v-model:visible="showActivityDialog"
      :prefilled-client-code="customerCode"
      @saved="onActivityCreated"
    />
    <CloseActivityDialog
      :visible="showCloseActivityDialog"
      :activity="activityToClose"
      @update:visible="showCloseActivityDialog = $event"
      @closed="onActivityClosed"
    />
  </div>
</template>

<style scoped>
/* Enforce crisp 2px architectural panel corners across nested rails & tab panels */
.square-rail-wrapper :deep(> section) {
  border-radius: 2px !important;
}

.square-dossier-tabs :deep(.p-tablist-tab-list) {
  background: transparent;
  border-bottom: none;
  min-width: max-content;
  padding-inline: 0.5rem;
}

.square-dossier-tabs :deep(.p-tablist-content) {
  overflow-x: auto;
  scrollbar-width: none;
}

.square-dossier-tabs :deep(.p-tablist-content::-webkit-scrollbar) {
  display: none;
}

.square-dossier-tabs :deep(.p-tab) {
  min-height: 2.65rem;
  white-space: nowrap;
  border-radius: 0;
}

.square-dossier-tabs :deep(.p-tabpanels) {
  border-radius: 0;
}

.square-dossier-root :deep(.rounded-xl),
.square-dossier-root :deep(.rounded-lg) {
  border-radius: 2px !important;
}
</style>

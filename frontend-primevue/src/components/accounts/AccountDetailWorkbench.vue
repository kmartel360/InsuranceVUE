<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRouter, useRoute } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Menu from "primevue/menu";
import Message from "primevue/message";
import Textarea from "primevue/textarea";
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
const quickHouseholdMembers = computed(() =>
  accountMembers.value.filter((m) => m.member_type !== "entity"),
);

// ── Collapsible Right Notes/Tasks Rail ───────────────────────────────────────

const NOTES_RAIL_STORAGE_KEY = "account_detail_workbench_hide_notes_rail";
function readNotesRailHidden(): boolean {
  try {
    return localStorage.getItem(NOTES_RAIL_STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}
const notesRailHidden = ref(readNotesRailHidden());
function toggleNotesRail() {
  notesRailHidden.value = !notesRailHidden.value;
  try {
    localStorage.setItem(NOTES_RAIL_STORAGE_KEY, notesRailHidden.value ? "1" : "0");
  } catch {
    // Storage unavailable
  }
}

// ── Active Vertical Section ──────────────────────────────────────────────────

const validSections = new Set(["policies", "quotes", "household", "activities", "documents"]);
const activeSection = computed(() =>
  validSections.has(props.activeTab) ? props.activeTab : "policies",
);
function selectSection(section: string) {
  emit("update:activeTab", section);
}

// ── Top Rail Identity & Contact Details ──────────────────────────────────────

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

function memberDisplayName(m: AccountMember): string {
  if (m.member_type === "entity") return m.company_name ?? "(entity)";
  return [m.first_name, m.last_name].filter(Boolean).join(" ") || "(unnamed)";
}

function memberRoleSubtitle(m: AccountMember): string {
  const role =
    m.member_type === "insured"
      ? m.is_primary
        ? "Primary"
        : "Insured"
      : props.customerCode && props.client.customer_type === "commercial"
        ? "Contact"
        : "Driver / Dependent";
  const phone = m.phones?.[0]?.number;
  return phone ? `${role} · ${phone}` : role;
}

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
        label: "Open Quotes",
        icon: "pi pi-clock",
        command: () => selectSection("quotes"),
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

// ── Hairline 4-Cell KPI Strip Calculations ───────────────────────────────────

const activePolicies = computed(() =>
  props.issuedRewritePolicies.filter(
    (p) =>
      p.recorded_status !== "cancelled" &&
      p.term_state !== "expired" &&
      p.term_state !== "cancelled",
  ),
);

const activeLobSummary = computed(() => {
  const uniqueLobs = [...new Set(activePolicies.value.map((p) => p.line_of_business_name))];
  if (!uniqueLobs.length) return "No active policies";
  const count = activePolicies.value.length;
  const label = count === 1 ? "1 active policy" : `${count} active policies`;
  return `${label} · ${uniqueLobs.slice(0, 3).join(", ")}`;
});

const activeInsurerSummary = computed(() => {
  const insurers = [
    ...new Set(activePolicies.value.map((p) => p.insurance_company_name).filter(Boolean)),
  ];
  return insurers.length ? insurers.slice(0, 3).join(", ") : "No active carriers";
});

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
        label = pendingTx > 0 ? "Pending financial confirmation" : "Opening premium unrecorded";
      }
    }
  }
  return { count, firstPolicyId, firstPolicyNumber, label };
});

const focusPolicyId = ref<number | null>(null);

function focusPendingAttention() {
  selectSection("policies");
  if (attentionItems.value.firstPolicyId != null) {
    focusPolicyId.value = null;
    requestAnimationFrame(() => {
      focusPolicyId.value = attentionItems.value.firstPolicyId;
    });
  }
}

// ── Open Activities & Right Rail Tasks ───────────────────────────────────────

const openActivities = ref<ClientActivity[]>([]);
const openActivitiesLoading = ref(false);
const activityTabFilter = ref<string>("all");
const showActivityDialog = ref(false);
const showCloseActivityDialog = ref(false);
const activityToClose = ref<{ id: number; title: string; client_name?: string | null } | null>(
  null,
);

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
const railFollowUps = computed(() => openActivities.value.slice(0, 4));
const showAttentionBanner = computed(
  () =>
    !props.rewriteLoading &&
    (attentionItems.value.count > 0 || openActivities.value.length > 0),
);

function jumpToOpenActivities() {
  activityTabFilter.value = "open";
  selectSection("activities");
  activitiesTabRef.value?.setFilter?.("open");
}

function promptCloseFollowUp(act: ClientActivity) {
  activityToClose.value = {
    id: act.id,
    title: act.title,
    client_name: props.client.name,
  };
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

// ── Inline Account Notes Editor ──────────────────────────────────────────────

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
  if (savingNotes.value) return;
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
  openGenerateDocument: () => {
    selectSection("documents");
    documentsTabRef.value?.openGenerate?.();
  },
  openUploadDocument: () => {
    selectSection("documents");
    documentsTabRef.value?.openUpload?.();
  },
});
</script>

<template>
  <div class="workbench-v2 space-y-3">
    <!-- Full-Width Top Banners -->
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
          Open tasks &rarr;
        </button>
      </div>
    </div>

    <!-- Enhanced Top Rail: Identity + Full Contact & Address Details + Attached Hairline 4-Cell KPI Strip -->
    <header class="im-panel overflow-hidden">
      <div class="p-4">
        <div class="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
          <!-- Left Identity & Full Contact Strip -->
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
                  class="rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[11px] font-semibold text-amber-800"
                >
                  Prospect
                </span>
                <button
                  v-if="canWriteClient"
                  type="button"
                  class="cursor-pointer rounded-[2px] border border-transparent bg-transparent px-1 py-0 text-xs tabular-nums text-surface-500 transition-colors hover:border-surface-200 hover:text-surface-900"
                  v-tooltip.top="'Change customer code'"
                  @click="emit('open-change-code')"
                >
                  #{{ client.customer_code }}
                </button>
                <span v-else class="text-xs tabular-nums text-surface-500">
                  #{{ client.customer_code }}
                </span>
              </div>

              <!-- Full Contact & Address Metadata Row -->
              <div
                class="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs text-surface-500"
              >
                <span v-if="primaryPhone" class="inline-flex items-center gap-1">
                  <a
                    :href="'tel:' + primaryPhone"
                    class="font-semibold tabular-nums text-surface-800 no-underline hover:text-primary"
                  >
                    {{ primaryPhone }}
                  </a>
                  <button
                    type="button"
                    class="cursor-pointer border-none bg-transparent p-0 text-[11px] font-medium text-surface-400 hover:text-surface-800 hover:underline"
                    aria-label="Copy phone"
                    @click="copyText('Phone', primaryPhone)"
                  >
                    Copy
                  </button>
                </span>

                <template v-if="primaryEmail">
                  <span v-if="primaryPhone" class="text-surface-300">&middot;</span>
                  <span class="inline-flex items-center gap-1">
                    <button
                      type="button"
                      class="cursor-pointer border-none bg-transparent p-0 text-xs font-medium text-surface-700 hover:text-surface-900 hover:underline"
                      @click="emit('send-email')"
                    >
                      {{ primaryEmail }}
                    </button>
                    <button
                      type="button"
                      class="cursor-pointer border-none bg-transparent p-0 text-[11px] font-medium text-surface-400 hover:text-surface-800 hover:underline"
                      aria-label="Copy email"
                      @click="copyText('Email', primaryEmail)"
                    >
                      Copy
                    </button>
                  </span>
                </template>

                <template v-if="formattedFullAddress">
                  <span v-if="primaryPhone || primaryEmail" class="text-surface-300">&middot;</span>
                  <span class="inline-flex items-center gap-1">
                    <span class="font-medium text-surface-700">{{ formattedFullAddress }}</span>
                    <button
                      type="button"
                      class="cursor-pointer border-none bg-transparent p-0 text-[11px] font-medium text-surface-400 hover:text-surface-800 hover:underline"
                      aria-label="Copy address"
                      @click="copyText('Address', formattedFullAddress)"
                    >
                      Copy
                    </button>
                  </span>
                </template>

                <template v-if="clientSinceYear">
                  <span
                    v-if="primaryPhone || primaryEmail || formattedFullAddress"
                    class="text-surface-300"
                    >&middot;</span
                  >
                  <span>Client since {{ clientSinceYear }}</span>
                </template>
              </div>
            </div>
          </div>

          <!-- Right Action Controls -->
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
              label="Email"
              icon="pi pi-envelope"
              severity="secondary"
              outlined
              size="small"
              class="h-8!"
              @click="emit('send-email')"
            />
            <Button
              :label="notesRailHidden ? 'Show Notes Rail' : 'Hide Notes Rail'"
              :icon="notesRailHidden ? 'pi pi-angle-double-left' : 'pi pi-angle-double-right'"
              severity="secondary"
              outlined
              size="small"
              class="h-8! hidden xl:inline-flex"
              @click="toggleNotesRail"
            />
            <Button
              v-if="canWriteClient"
              icon="pi pi-pencil"
              severity="secondary"
              outlined
              size="small"
              class="h-8! w-8!"
              aria-label="Edit account"
              v-tooltip.top="'Edit account'"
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
      </div>

      <!-- Attached Hairline 4-Cell Summary Strip -->
      <section
        aria-label="Account summary"
        class="grid grid-cols-2 gap-px border-t border-surface-200 bg-surface-200 lg:grid-cols-4"
      >
        <button
          type="button"
          class="im-kpi-cell cursor-pointer border-none text-left transition-colors hover:bg-surface-50"
          @click="selectSection('policies')"
        >
          <div class="flex items-center justify-between gap-2">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              In-Force Premium
            </span>
            <span
              v-if="totalInForcePremium.hasIncomplete"
              class="rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800"
            >
              Partial
            </span>
          </div>
          <div class="mt-1 text-lg font-bold tabular-nums text-surface-900">
            {{ rewriteLoading ? "—" : formatCurrency(totalInForcePremium.sum) }}
          </div>
          <div class="mt-0.5 truncate text-xs text-surface-500">
            {{ rewriteLoading ? "Loading policies..." : activeLobSummary }}
          </div>
        </button>

        <button
          type="button"
          class="im-kpi-cell cursor-pointer border-none text-left transition-colors hover:bg-surface-50"
          @click="selectSection('policies')"
        >
          <div class="flex items-center justify-between gap-2">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Total Commission
            </span>
            <span
              v-if="totalAccountCommission.hasPending"
              class="rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800"
            >
              {{ totalAccountCommission.pendingCount }} pending
            </span>
          </div>
          <div class="mt-1 text-lg font-bold tabular-nums text-surface-900">
            <template v-if="rewriteLoading">—</template>
            <template v-else-if="!totalAccountCommission.hasConfirmed && totalAccountCommission.hasPending">
              Pending
            </template>
            <template v-else>
              {{ formatCurrency(totalAccountCommission.sum) }}
            </template>
          </div>
          <div class="mt-0.5 truncate text-xs text-surface-500">
            Confirmed net broker commission
          </div>
        </button>

        <button
          type="button"
          class="im-kpi-cell cursor-pointer border-none text-left transition-colors hover:bg-surface-50"
          @click="selectSection('policies')"
        >
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Active Policies
          </div>
          <div class="mt-1 text-lg font-bold tabular-nums text-surface-900">
            {{
              rewriteLoading
                ? "—"
                : `${activePolicies.length} ${activePolicies.length === 1 ? "policy" : "policies"}`
            }}
          </div>
          <div class="mt-0.5 truncate text-xs text-surface-500">
            {{ rewriteLoading ? "Loading carriers..." : activeInsurerSummary }}
          </div>
        </button>

        <button
          type="button"
          class="im-kpi-cell cursor-pointer border-none text-left transition-colors hover:bg-surface-50"
          @click="focusPendingAttention"
        >
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Attention
          </div>
          <div
            class="mt-1 text-lg font-bold tabular-nums"
            :class="
              rewriteLoading
                ? 'text-surface-500'
                : attentionItems.count
                  ? 'text-amber-700 dark:text-amber-400'
                  : 'text-emerald-700 dark:text-emerald-400'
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
          <div class="mt-0.5 truncate text-xs text-surface-500">
            {{ rewriteLoading ? "Checking financials..." : attentionItems.label }}
          </div>
        </button>
      </section>
    </header>

    <!-- 3-Zone Workbench Grid -->
    <div
      class="grid grid-cols-1 gap-3.5 items-start"
      :class="
        notesRailHidden
          ? 'xl:grid-cols-[194px_minmax(0,1fr)]'
          : 'xl:grid-cols-[194px_minmax(0,1fr)_264px]'
      "
    >
      <!-- Zone 1: Left Vertical Account Section Nav + Compact Household Quick-List -->
      <aside class="space-y-3.5">
        <nav class="im-panel overflow-hidden" aria-label="Account sections">
          <button
            type="button"
            class="flex w-full cursor-pointer items-center justify-between border-0 border-b border-l-2 border-surface-100 px-3 py-2.5 text-left text-xs transition-colors"
            :class="
              activeSection === 'policies'
                ? 'border-l-navy-900 bg-surface-50 font-semibold text-surface-900 dark:border-l-surface-0'
                : 'border-l-transparent bg-transparent font-medium text-surface-600 hover:bg-surface-50 hover:text-surface-900'
            "
            @click="selectSection('policies')"
          >
            <span>Policies</span>
            <span
              class="rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-600"
            >
              {{ issuedRewritePolicies.length }}
            </span>
          </button>

          <button
            type="button"
            class="flex w-full cursor-pointer items-center justify-between border-0 border-b border-l-2 border-surface-100 px-3 py-2.5 text-left text-xs transition-colors"
            :class="
              activeSection === 'quotes'
                ? 'border-l-navy-900 bg-surface-50 font-semibold text-surface-900 dark:border-l-surface-0'
                : 'border-l-transparent bg-transparent font-medium text-surface-600 hover:bg-surface-50 hover:text-surface-900'
            "
            @click="selectSection('quotes')"
          >
            <span>Quotes</span>
            <span
              class="rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-600"
            >
              {{ unissuedRewriteQuotes.length }}
            </span>
          </button>

          <button
            type="button"
            class="flex w-full cursor-pointer items-center justify-between border-0 border-b border-l-2 border-surface-100 px-3 py-2.5 text-left text-xs transition-colors"
            :class="
              activeSection === 'household'
                ? 'border-l-navy-900 bg-surface-50 font-semibold text-surface-900 dark:border-l-surface-0'
                : 'border-l-transparent bg-transparent font-medium text-surface-600 hover:bg-surface-50 hover:text-surface-900'
            "
            @click="selectSection('household')"
          >
            <span>{{ client.customer_type === "commercial" ? "Contacts" : "Household" }}</span>
            <span
              class="rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-600"
            >
              {{ accountMembers.length }}
            </span>
          </button>

          <button
            type="button"
            class="flex w-full cursor-pointer items-center justify-between border-0 border-b border-l-2 border-surface-100 px-3 py-2.5 text-left text-xs transition-colors"
            :class="
              activeSection === 'activities'
                ? 'border-l-navy-900 bg-surface-50 font-semibold text-surface-900 dark:border-l-surface-0'
                : 'border-l-transparent bg-transparent font-medium text-surface-600 hover:bg-surface-50 hover:text-surface-900'
            "
            @click="selectSection('activities')"
          >
            <span>Activities</span>
            <span
              class="rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold tabular-nums"
              :class="
                openActivities.length
                  ? 'border-amber-200 bg-amber-50 text-amber-800'
                  : 'border-surface-200 bg-surface-0 text-surface-600'
              "
            >
              {{ openActivities.length }}
            </span>
          </button>

          <button
            type="button"
            class="flex w-full cursor-pointer items-center justify-between border-0 border-l-2 px-3 py-2.5 text-left text-xs transition-colors"
            :class="
              activeSection === 'documents'
                ? 'border-l-navy-900 bg-surface-50 font-semibold text-surface-900 dark:border-l-surface-0'
                : 'border-l-transparent bg-transparent font-medium text-surface-600 hover:bg-surface-50 hover:text-surface-900'
            "
            @click="selectSection('documents')"
          >
            <span>Documents</span>
          </button>
        </nav>

        <!-- Compact Household Quick-Reference (no duplicate contact/address block) -->
        <section class="im-panel overflow-hidden">
          <div class="im-panel-header px-3! py-2!">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              {{ client.customer_type === "commercial" ? "Contacts" : "Household" }} ({{
                quickHouseholdMembers.length
              }})
            </span>
            <button
              v-if="canWriteClient"
              type="button"
              class="cursor-pointer border-none bg-transparent p-0 text-[11px] font-semibold text-surface-700 hover:text-surface-900 hover:underline"
              @click="emit('add-member')"
            >
              + Add
            </button>
          </div>
          <div v-if="quickHouseholdMembers.length" class="divide-y divide-surface-100">
            <button
              v-for="m in quickHouseholdMembers"
              :key="m.id"
              type="button"
              class="block w-full cursor-pointer border-none bg-transparent px-3 py-2 text-left transition-colors hover:bg-surface-50"
              @click="emit('edit-member', m)"
            >
              <div class="truncate text-xs font-semibold text-surface-900">
                {{ memberDisplayName(m) }}
              </div>
              <div class="mt-0.5 truncate text-[11px] tabular-nums text-surface-500">
                {{ memberRoleSubtitle(m) }}
              </div>
            </button>
          </div>
          <div v-else class="px-3 py-3 text-xs text-surface-400">No members linked yet.</div>
        </section>
      </aside>

      <!-- Zone 2: Wide Center Workspace -->
      <section class="im-panel min-w-0 overflow-hidden">
        <!-- Policies Section -->
        <div v-show="activeSection === 'policies'">
          <div class="im-panel-header">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Issued Policies ({{ activePolicies.length }} Active)
            </span>
            <Button
              v-if="canWriteClient"
              label="Log Activity"
              icon="pi pi-plus"
              severity="secondary"
              outlined
              size="small"
              class="h-7! text-xs!"
              @click="showActivityDialog = true"
            />
          </div>
          <div class="p-3.5">
            <RewriteAccountPoliciesCards
              :policies="issuedRewritePolicies"
              :customer-code="customerCode"
              :account-owner-id="client.writing_user_id"
              :loading="rewriteLoading"
              :error="rewriteLoadError"
              :focus-policy-id="focusPolicyId"
              @reload="emit('reload')"
              @new-quote="selectSection('quotes')"
            />
          </div>
        </div>

        <!-- Quotes Section -->
        <div v-show="activeSection === 'quotes'">
          <div class="im-panel-header">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Open Quotes ({{ unissuedRewriteQuotes.length }})
            </span>
          </div>
          <div class="p-3.5">
            <ClientQuotesTab
              :customer-code="customerCode"
              :client="client"
              :rewrite-quotes="unissuedRewriteQuotes"
              :rewrite-loading="rewriteLoading"
              :rewrite-load-error="rewriteLoadError"
              @reload="emit('quotes-reload', $event)"
            />
          </div>
        </div>

        <!-- Household / Contacts Section (always mounted via v-show so membersRailRef stays live) -->
        <div v-show="activeSection === 'household'" class="workbench-members-pane">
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

        <!-- Activities Section -->
        <div v-show="activeSection === 'activities'">
          <div class="im-panel-header">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Activities ({{ openActivities.length }} Open)
            </span>
          </div>
          <div class="p-3.5">
            <ClientActivitiesTab
              ref="activitiesTabRef"
              :key="customerCode"
              :customer-code="customerCode"
              :client-name="client.name"
              :initial-filter="activityTabFilter"
              @changed="loadOpenActivities"
            />
          </div>
        </div>

        <!-- Documents Section -->
        <div v-show="activeSection === 'documents'">
          <div class="im-panel-header">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Account Documents
            </span>
          </div>
          <div class="p-3.5">
            <ClientDocumentsTab
              ref="documentsTabRef"
              :key="customerCode"
              :customer-code="customerCode"
              :account-owner-id="client.writing_user_id"
              @send-email="emit('document-send-email', $event)"
            />
          </div>
        </div>
      </section>

      <!-- Zone 3: Collapsible Right Context Rail (Open Tasks + Account Notes) -->
      <aside v-if="!notesRailHidden" class="space-y-3.5" data-testid="workbench-right-rail">
        <section class="im-panel overflow-hidden">
          <div class="im-panel-header px-3! py-2!">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Open Tasks ({{ openActivities.length }})
            </span>
            <button
              v-if="canWriteClient"
              type="button"
              class="cursor-pointer border-none bg-transparent p-0 text-[11px] font-semibold text-surface-700 hover:text-surface-900 hover:underline"
              @click="showActivityDialog = true"
            >
              + Log
            </button>
          </div>

          <div v-if="openActivitiesLoading" class="flex justify-center py-4">
            <i class="pi pi-spin pi-spinner text-surface-400" />
          </div>

          <div v-else-if="railFollowUps.length" class="divide-y divide-surface-100">
            <div
              v-for="act in railFollowUps"
              :key="act.id"
              class="flex items-start justify-between gap-2 px-3 py-2.5"
            >
              <div class="min-w-0">
                <p class="m-0 text-xs font-semibold leading-snug text-surface-900">
                  {{ act.title }}
                </p>
                <div class="mt-0.5 flex flex-wrap items-center gap-1 text-[11px] text-surface-500">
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
                  <span v-if="act.follow_up_date">&middot; {{ formatDate(act.follow_up_date) }}</span>
                  <span v-else>&middot; {{ formatDate(act.created_at) }}</span>
                </div>
              </div>
              <Button
                v-if="canWriteClient"
                label="Close"
                size="small"
                severity="secondary"
                outlined
                class="h-6! shrink-0 px-2! text-[11px]!"
                @click="promptCloseFollowUp(act)"
              />
            </div>
          </div>

          <div v-else class="px-3 py-3 text-xs text-surface-400">No open tasks.</div>
        </section>

        <section class="im-panel overflow-hidden">
          <div class="im-panel-header px-3! py-2!">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Notes
            </span>
            <button
              v-if="canWriteClient && !editingNotes"
              type="button"
              class="cursor-pointer border-none bg-transparent p-0 text-[11px] font-semibold text-surface-700 hover:text-surface-900 hover:underline"
              @click="startEditingNotes"
            >
              {{ clientNotes ? "Edit" : "Add" }}
            </button>
          </div>
          <div class="p-3">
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
.workbench-members-pane :deep(> section) {
  border: none !important;
  border-radius: 0 !important;
}
</style>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRouter, useRoute } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Menu from "primevue/menu";
import Message from "primevue/message";
import Tag from "primevue/tag";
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

// ── Inline header metadata ───────────────────────────────────────────────────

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

// ── KPI calculations ─────────────────────────────────────────────────────────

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

const activeLobSummary = computed(() => {
  const uniqueLobs = [...new Set(activePolicies.value.map((p) => p.line_of_business_name))];
  if (!uniqueLobs.length) return "No active policies";
  const count = activePolicies.value.length;
  const label = count === 1 ? "1 active policy" : `${count} active policies`;
  return `${label} · ${uniqueLobs.slice(0, 3).join(", ")}`;
});

const nextRenewal = computed(() => {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const candidates = activePolicies.value
    .filter((p) => Boolean(p.expiry_date))
    .map((p) => {
      const expiry = new Date(p.expiry_date + "T00:00:00");
      const days = Math.ceil((expiry.getTime() - today.getTime()) / (24 * 60 * 60 * 1000));
      return { policy: p, days };
    })
    .filter((item) => !Number.isNaN(item.days))
    .sort((a, b) => a.days - b.days);
  return candidates[0] ?? null;
});

const attentionItems = computed(() => {
  let count = 0;
  let firstPolicyId: number | null = null;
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
        if (pendingTx > 0) label = "Pending transaction financials";
        else label = "Opening premium unrecorded";
      }
    }
  }
  return { count, firstPolicyId, label };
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
const openActivitiesLoading = ref(false);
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

function jumpToOpenActivities() {
  activityTabFilter.value = "open";
  emit("update:activeTab", "activities");
  activitiesTabRef.value?.setFilter("open");
}

function onActivityCreatedFromHeader() {
  showActivityDialog.value = false;
  void loadOpenActivities();
  activitiesTabRef.value?.load();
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
  activitiesTabRef.value?.load();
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

// Expose members + document dialog openers to parent AccountDetailPage
defineExpose({
  accountMembers,
  loadMembers: () => membersRailRef.value?.loadMembers(),
  openGenerateDocument: () => documentsTabRef.value?.openGenerate(),
  openUploadDocument: () => documentsTabRef.value?.openUpload(),
});
</script>

<template>
  <div class="space-y-4">
    <!-- 1. COMPACT ACCOUNT HEADER -->
    <header class="rounded-[2px] border border-surface-200 bg-surface-0 p-4">
      <div class="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
        <!-- Left identity -->
        <div class="flex items-start gap-3 min-w-0">
          <Button
            icon="pi pi-arrow-left"
            text
            rounded
            severity="secondary"
            class="h-9 w-9 shrink-0 mt-0.5"
            aria-label="Back"
            @click="emit('back')"
          />

          <div
            class="hidden sm:flex h-11 w-11 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50 text-sm font-bold text-surface-700"
          >
            {{ accountInitials }}
          </div>

          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-2">
              <h2 class="m-0 text-xl font-semibold leading-tight tracking-tight text-surface-900">
                {{ client.name }}
              </h2>
              <span
                class="inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-semibold"
                :class="
                  client.active
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                    : 'border-red-200 bg-red-50 text-red-600'
                "
              >
                <span
                  class="h-1.5 w-1.5 rounded-full shrink-0"
                  :class="client.active ? 'bg-emerald-500' : 'bg-red-500'"
                />
                {{ client.active ? "Active" : "Inactive" }}
              </span>
              <Tag
                :value="client.customer_type === 'commercial' ? 'Commercial' : 'Personal'"
                severity="secondary"
                class="text-xs!"
              />
              <Tag v-if="client.is_prospect" value="Prospect" severity="warn" class="text-xs!" />
              <button
                v-if="canWriteClient"
                type="button"
                class="rounded border border-transparent bg-transparent px-1.5 py-0.5 tabular-nums text-xs text-surface-500 hover:border-surface-200 hover:text-surface-900 transition-colors cursor-pointer"
                v-tooltip.top="'Change customer code'"
                @click="emit('open-change-code')"
              >
                #{{ client.customer_code }}
              </button>
              <span v-else class="px-1.5 py-0.5 tabular-nums text-xs text-surface-500">
                #{{ client.customer_code }}
              </span>
            </div>

            <!-- Inline primary address, phone, client since -->
            <div class="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-surface-500">
              <span v-if="formattedFullAddress" class="inline-flex items-center gap-1.5">
                <i class="pi pi-map-marker text-xs text-surface-400" />
                <span class="text-surface-700">{{ formattedFullAddress }}</span>
                <button
                  type="button"
                  class="border-none bg-transparent p-0.5 text-surface-400 hover:text-surface-700 cursor-pointer"
                  title="Copy address"
                  aria-label="Copy address"
                  @click="copyAddress"
                >
                  <i class="pi pi-copy text-xs" />
                </button>
              </span>
              <span v-if="formattedFullAddress && primaryPhone" class="text-surface-300">·</span>
              <a
                v-if="primaryPhone"
                :href="'tel:' + primaryPhone"
                class="inline-flex items-center gap-1.5 font-medium tabular-nums text-surface-700 hover:text-primary no-underline"
              >
                <i class="pi pi-phone text-xs text-surface-400" />
                {{ primaryPhone }}
              </a>
              <template v-if="clientSinceYear">
                <span class="text-surface-300">·</span>
                <span>Client since {{ clientSinceYear }}</span>
              </template>
            </div>
          </div>
        </div>

        <!-- Right promoted actions -->
        <div class="flex flex-wrap items-center gap-2 shrink-0">
          <template v-if="canWritePolicies">
            <Button
              label="New Quote"
              icon="pi pi-plus"
              size="small"
              class="h-9"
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
            class="h-9"
            @click="showActivityDialog = true"
          />
          <Button
            label="Email"
            icon="pi pi-envelope"
            severity="secondary"
            outlined
            size="small"
            class="h-9"
            @click="emit('send-email')"
          />
          <Button
            v-if="canWriteClient"
            label="Edit"
            icon="pi pi-pencil"
            severity="secondary"
            outlined
            size="small"
            class="h-9"
            @click="emit('edit-account')"
          />
          <template v-if="overflowActionItems.length">
            <Button
              icon="pi pi-ellipsis-v"
              severity="secondary"
              outlined
              size="small"
              class="h-9 w-9"
              aria-label="More actions"
              v-tooltip.top="'More actions'"
              @click="overflowMenuRef?.toggle($event)"
            />
            <Menu ref="overflowMenuRef" :model="overflowActionItems" popup />
          </template>
        </div>
      </div>
    </header>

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

    <!-- 2. AT-A-GLANCE KPI STRIP -->
    <section
      aria-label="Account summary"
      class="grid grid-cols-2 gap-3 lg:grid-cols-4"
    >
      <!-- In-Force Premium -->
      <button
        type="button"
        class="rounded-[2px] border border-surface-200 bg-surface-0 p-3.5 text-left hover:bg-surface-50 transition-colors cursor-pointer"
        @click="emit('update:activeTab', 'policies')"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
            In-Force Premium
          </span>
          <Tag
            v-if="totalInForcePremium.hasIncomplete"
            value="Partial"
            severity="warn"
            class="text-xs!"
          />
        </div>
        <div class="mt-1.5 text-xl font-bold tabular-nums text-surface-900">
          {{ rewriteLoading ? "—" : formatCurrency(totalInForcePremium.sum) }}
        </div>
        <div class="mt-0.5 text-xs text-surface-500 truncate">
          {{ rewriteLoading ? "Loading policies..." : activeLobSummary }}
        </div>
      </button>

      <!-- Next Renewal -->
      <button
        type="button"
        class="rounded-[2px] border border-surface-200 bg-surface-0 p-3.5 text-left hover:bg-surface-50 transition-colors cursor-pointer"
        @click="emit('update:activeTab', 'policies')"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
            Next Renewal
          </span>
          <Tag
            v-if="nextRenewal"
            :value="`${nextRenewal.days}d`"
            :severity="nextRenewal.days <= 45 ? 'warn' : 'secondary'"
            class="text-xs! tabular-nums"
          />
        </div>
        <div class="mt-1.5 text-xl font-bold tabular-nums text-surface-900">
          {{ nextRenewal ? formatDate(nextRenewal.policy.expiry_date) : "—" }}
        </div>
        <div class="mt-0.5 text-xs text-surface-500 truncate">
          {{
            nextRenewal
              ? `${nextRenewal.policy.line_of_business_name} · ${nextRenewal.policy.insurance_company_name}`
              : "No upcoming renewals"
          }}
        </div>
      </button>

      <!-- Open Activities -->
      <button
        type="button"
        class="rounded-[2px] border border-surface-200 bg-surface-0 p-3.5 text-left hover:bg-surface-50 transition-colors cursor-pointer"
        @click="jumpToOpenActivities"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
            Open Activities
          </span>
          <span
            class="h-2 w-2 rounded-full shrink-0"
            :class="openActivities.length ? 'bg-amber-500' : 'bg-emerald-500'"
          />
        </div>
        <div class="mt-1.5 text-xl font-bold tabular-nums text-surface-900">
          {{ openActivitiesLoading ? "—" : `${openActivities.length} open` }}
        </div>
        <div class="mt-0.5 text-xs text-surface-500 truncate">
          <template v-if="openActivities.length">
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
        class="rounded-[2px] border border-surface-200 bg-surface-0 p-3.5 text-left hover:bg-surface-50 transition-colors cursor-pointer"
        @click="focusPendingAttention"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
            Needs Attention
          </span>
          <Tag
            :value="attentionItems.count ? 'Action' : 'Clear'"
            :severity="attentionItems.count ? 'warn' : 'success'"
            class="text-xs!"
          />
        </div>
        <div class="mt-1.5 text-xl font-bold tabular-nums text-surface-900">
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

    <!-- 3. TWO-COLUMN MASTER-DETAIL WORKSPACE -->
    <div class="grid grid-cols-1 gap-4 xl:grid-cols-12 items-start">
      <!-- LEFT PRIMARY WORKBENCH (Policies / Quotes / Activities / Documents above the fold) -->
      <div class="xl:col-span-8 rounded-[2px] border border-surface-200 bg-surface-0 overflow-hidden">
        <Tabs
          :value="activeTab"
          class="redesigned-detail-tabs"
          @update:value="emit('update:activeTab', String($event))"
        >
          <TabList>
            <Tab value="policies">
              <i class="pi pi-shield mr-1.5" />Policies
              <span
                class="ml-1.5 rounded-full bg-surface-100 px-2 py-0.5 text-xs tabular-nums text-surface-500"
              >
                {{ issuedRewritePolicies.length }}
              </span>
            </Tab>
            <Tab value="quotes">
              <i class="pi pi-clock mr-1.5" />Quotes
              <span
                v-if="unissuedRewriteQuotes.length"
                class="ml-1.5 rounded-full bg-surface-100 px-2 py-0.5 text-xs tabular-nums text-surface-500"
              >
                {{ unissuedRewriteQuotes.length }}
              </span>
            </Tab>
            <Tab value="activities">
              <i class="pi pi-list-check mr-1.5" />Activities
              <span
                v-if="openActivities.length"
                class="ml-1.5 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold tabular-nums text-amber-800"
              >
                {{ openActivities.length }}
              </span>
            </Tab>
            <Tab value="documents">
              <i class="pi pi-folder mr-1.5" />Documents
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
          </TabPanels>
        </Tabs>
      </div>

      <!-- RIGHT PERSISTENT CONTEXT RAIL -->
      <aside class="xl:col-span-4 space-y-4">
        <!-- Household / Contacts -->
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

        <!-- Open Follow-Ups widget -->
        <section class="rounded-[2px] border border-surface-200 bg-surface-0 overflow-hidden">
          <div class="flex items-center justify-between border-b border-surface-200 px-4 py-3">
            <div class="flex items-center gap-2">
              <i class="pi pi-bell text-xs text-surface-500" />
              <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
                Open Follow-Ups
              </span>
            </div>
            <button
              type="button"
              class="border-none bg-transparent p-0 text-xs font-medium text-primary hover:underline cursor-pointer"
              @click="jumpToOpenActivities"
            >
              View all
            </button>
          </div>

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
                <p class="m-0 text-xs font-semibold text-surface-900 leading-snug">
                  {{ act.title }}
                </p>
                <div class="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-surface-500">
                  <span
                    class="font-semibold capitalize"
                    :class="
                      act.priority === 'urgent'
                        ? 'text-red-600'
                        : act.priority === 'high'
                          ? 'text-amber-600'
                          : 'text-surface-500'
                    "
                  >
                    {{ act.priority }}
                  </span>
                  <span v-if="act.follow_up_date">
                    · Due {{ formatDate(act.follow_up_date) }}
                  </span>
                  <span v-else>· {{ formatDate(act.created_at) }}</span>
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

          <div v-else class="flex items-center justify-between gap-2 p-4">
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
        </section>

        <!-- Inline Account Notes -->
        <section class="rounded-[2px] border border-surface-200 bg-surface-0 overflow-hidden">
          <div class="flex items-center justify-between border-b border-surface-200 px-4 py-3">
            <div class="flex items-center gap-2">
              <i class="pi pi-file-edit text-xs text-surface-500" />
              <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
                Account Notes
              </span>
            </div>
            <button
              v-if="canWriteClient && !editingNotes"
              type="button"
              class="border-none bg-transparent p-0 text-xs font-medium text-primary hover:underline cursor-pointer"
              @click="startEditingNotes"
            >
              {{ clientNotes ? "Edit" : "Add note" }}
            </button>
          </div>
          <div class="p-4">
            <template v-if="!editingNotes">
              <p
                v-if="clientNotes"
                class="m-0 text-xs leading-relaxed text-surface-700 whitespace-pre-wrap"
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

        <!-- Compact Mailing Address -->
        <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-2">
          <div class="flex items-center justify-between">
            <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
              Mailing Address
            </span>
            <button
              v-if="formattedFullAddress"
              type="button"
              class="border-none bg-transparent p-0 text-xs font-medium text-primary hover:underline cursor-pointer"
              @click="copyAddress"
            >
              Copy
            </button>
          </div>
          <div v-if="addressStreet || cityLine" class="text-xs leading-relaxed">
            <p v-if="addressStreet" class="m-0 font-medium text-surface-900">
              {{ addressStreet }}
            </p>
            <p v-if="cityLine" class="m-0 text-surface-500">{{ cityLine }}</p>
          </div>
          <p v-else class="m-0 text-xs text-surface-400">No address on file</p>
        </section>
      </aside>
    </div>

    <!-- Quick Activity Dialogs (shared with Header + Rail) -->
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
.redesigned-detail-tabs :deep(.p-tablist-content) {
  overflow-x: auto;
  scrollbar-width: none;
}

.redesigned-detail-tabs :deep(.p-tablist-content::-webkit-scrollbar) {
  display: none;
}

.redesigned-detail-tabs :deep(.p-tablist-tab-list) {
  min-width: max-content;
  padding-inline: 0.5rem;
}

.redesigned-detail-tabs :deep(.p-tab) {
  min-height: 2.75rem;
  white-space: nowrap;
}
</style>

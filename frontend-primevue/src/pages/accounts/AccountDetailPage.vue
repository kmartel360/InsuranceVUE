<template>
  <div class="space-y-3">
    <PageLoadState :loading="loading" :error="error" :on-retry="load">
      <template #loading>
        <div class="space-y-5">
          <div class="flex items-start justify-between gap-4 flex-wrap">
            <div class="space-y-2">
              <Skeleton height="2rem" width="18rem" />
              <Skeleton height="1rem" width="24rem" />
            </div>
            <Skeleton height="2.25rem" width="8rem" />
          </div>
          <Skeleton height="6rem" />
          <div class="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <Skeleton class="lg:col-span-2" height="18rem" />
            <div class="space-y-4">
              <Skeleton height="10rem" />
              <Skeleton height="10rem" />
            </div>
          </div>
          <Skeleton height="26rem" />
        </div>
      </template>

      <div v-if="client" class="space-y-2">
        <!-- A/B/C/D Layout Test Switcher -->
        <div
          data-testid="account-detail-ab-switcher"
          class="flex flex-wrap items-center justify-end gap-2"
        >
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-400">
            Layout test
          </span>
          <div
            class="inline-flex flex-wrap rounded border border-surface-200 bg-surface-100 p-0.5"
            role="group"
            aria-label="Client detail layout variant"
          >
            <button
              v-for="opt in layoutOptions"
              :key="opt.id"
              type="button"
              class="cursor-pointer rounded-[2px] border-none px-2 py-0.5 text-xs transition-colors"
              :class="
                layoutVariant === opt.id
                  ? 'bg-surface-0 font-semibold text-surface-900'
                  : 'bg-transparent font-medium text-surface-500 hover:text-surface-900'
              "
              :aria-pressed="layoutVariant === opt.id"
              @click="setLayoutVariant(opt.id)"
            >
              {{ opt.label }}
            </button>
          </div>
        </div>

        <component
          :is="activeLayoutComponent"
          ref="redesignedRef"
          :client="client"
          :customer-code="customerCode"
          :issued-rewrite-policies="issuedRewritePolicies"
          :unissued-rewrite-quotes="unissuedRewriteQuotes"
          :rewrite-loading="rewriteLoading"
          :rewrite-load-error="rewriteLoadError"
          :active-tab="activeTab"
          :supporting-data-warning="supportingDataWarning"
          :overflow-action-items="overflowActionItems"
          :address-street="addressStreet"
          :client-address="clientAddress"
          :client-notes="clientNotes"
          @update:active-tab="activeTab = $event"
          @back="router.back()"
          @edit-account="showClientDrawer = true"
          @send-email="sendEmail"
          @open-change-code="openChangeCodeDialog"
          @add-member="openAddMember"
          @edit-member="openEditMember"
          @edit-link="openLinkEdit"
          @reload="load"
          @quotes-reload="onQuotesReload"
          @retry-supporting-data="loadSupportingData"
          @document-send-email="onDocumentSendEmail"
          @client-changed="refreshClientAndMembers"
        />

        <ClientEditDrawer
          v-model="showClientDrawer"
          :client="client"
          @request-change-code="openChangeCodeDialog"
          @request-merge="showMergeDialog = true"
          @request-toggle-active="
            client?.active ? (showDeactivateDialog = true) : toggleClientActive()
          "
          @saved="onClientSaved"
        />

        <ShortRateCalculatorDialog v-model="showShortRateCalculator" />

        <MemberEditDrawer
          v-model="showMemberDrawer"
          :customer-code="customerCode"
          :account-version="client.version"
          :customer-type="client.customer_type"
          :all-members="accountMembers"
          :relationship-types="relationshipTypes"
          :create-seed="memberCreateSeed"
          @saved="onMemberCreated"
        />

        <MemberLinkEditDialog
          v-model:visible="showLinkEditDialog"
          :member="linkEditMember"
          :customer-code="customerCode"
          :customer-type="client.customer_type"
          :relationship-types="relationshipTypes"
          @saved="onMemberLinkSaved"
        />

        <MemberFinderDialog
          v-model="showMemberFinder"
          :title="client.customer_type === 'commercial' ? 'Find Contact' : 'Find Member'"
          :exclude-member-ids="accountMembers.map((m) => m.id)"
          @select="onMemberFinderSelect"
          @create-new="onMemberFinderCreateNew"
        />

        <!-- Send Email dialog -->
        <SendEmailDialog
          v-if="client"
          v-model:visible="showEmailDialog"
          :customer-code="customerCode"
          :client-name="client.name"
          :client-email="clientPrimaryEmail"
          :document="emailDoc"
          @hide="emailDoc = null"
        />

        <!-- Change Customer Code dialog -->
        <Dialog
          v-model:visible="showChangeCodeDialog"
          header="Change Customer Code"
          :style="{ width: dialogWidth }"
          :modal="true"
        >
          <div class="space-y-4 pt-1">
            <p class="text-sm text-surface-700 m-0">
              This will update the customer code and all related records (policies, documents,
              activities, etc.).
            </p>
            <div>
              <label
                class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                >Current Code</label
              >
              <p class="text-sm font-semibold text-surface-900 m-0">{{ client.customer_code }}</p>
            </div>
            <div>
              <label
                class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
              >
                New Code <span class="text-red-500">*</span>
                <span class="ml-1 font-normal normal-case text-surface-500">(6 digits)</span>
              </label>
              <InputText
                v-model="newCode"
                placeholder="123456"
                class="w-full"
                size="small"
                maxlength="6"
                autofocus
              />
              <p v-if="changeCodeError" class="text-xs text-red-500 mt-1 m-0">
                {{ changeCodeError }}
              </p>
            </div>
          </div>
          <template #footer>
            <Button label="Cancel" severity="secondary" @click="showChangeCodeDialog = false" />
            <Button
              label="Change Code"
              icon="pi pi-check"
              severity="warning"
              :loading="changeCodeLoading"
              @click="submitChangeCode"
            />
          </template>
        </Dialog>

        <!-- Merge Client dialog -->
        <MergeClientDialog
          v-if="client"
          v-model:visible="showMergeDialog"
          :target-code="customerCode"
          :target-name="client.name"
          @merged="onMerged"
        />

        <!-- Deactivate Client confirmation -->
        <Dialog
          v-model:visible="showDeactivateDialog"
          header="Deactivate Client"
          :style="{ width: dialogWidth }"
          :modal="true"
        >
          <div class="space-y-4 pt-1">
            <p class="text-sm text-surface-700 m-0">
              Are you sure you want to deactivate <strong>{{ client?.name }}</strong
              >? They will no longer appear in active client lists.
            </p>
            <div
              v-if="activePolicyCount > 0"
              class="rounded-[2px] border border-amber-200 border-l-[3px] border-l-amber-500 bg-amber-50 px-4 py-3"
            >
              <p class="text-sm font-semibold text-amber-800 m-0">
                <i class="pi pi-exclamation-triangle mr-1.5" />{{ activePolicyCount }} active
                {{ activePolicyCount === 1 ? "policy" : "policies" }}
              </p>
              <p class="text-sm leading-6 text-amber-700 m-0 mt-1">
                This client has active policies. Deactivating will not cancel them.
              </p>
            </div>
            <Message v-if="rewriteLoading || rewriteLoadError" severity="warn" :closable="false">
              Policy status could not yet be confirmed. Deactivating this account will not cancel
              its policies.
            </Message>
          </div>
          <template #footer>
            <Button label="Cancel" severity="secondary" @click="showDeactivateDialog = false" />
            <Button
              label="Deactivate"
              icon="pi pi-user-minus"
              severity="danger"
              :loading="deactivateLoading"
              @click="toggleClientActive"
            />
          </template>
        </Dialog>
        <TestAccountResetDialog
          v-if="isAdmin"
          v-model="showTestResetDialog"
          :customer-code="customerCode"
          @marked="onTestAccountMarked"
          @reset="onTestAccountReset"
        />
      </div>
    </PageLoadState>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onActivated, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import PageLoadState from "@/components/ui/PageLoadState.vue";
import {
  accountsApi,
  type Client,
  type AccountMember,
  type MemberRelationshipType,
  type MemberSearchResult,
} from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import { api } from "@/services/api";
import { prospectsApi } from "@/services/prospectsApi";
import ClientEditDrawer from "@/components/accounts/ClientEditDrawer.vue";
import MemberEditDrawer from "@/components/accounts/MemberEditDrawer.vue";
import MemberLinkEditDialog from "@/components/accounts/MemberLinkEditDialog.vue";
import MemberFinderDialog from "@/components/members/MemberFinderDialog.vue";
import SendEmailDialog from "@/components/client/SendEmailDialog.vue";
import AccountDetailRedesigned from "@/components/accounts/AccountDetailRedesigned.vue";
import AccountDetailDossierSquare from "@/components/accounts/AccountDetailDossierSquare.vue";
import AccountDetailWorkbench from "@/components/accounts/AccountDetailWorkbench.vue";
import AccountDetailClassicV2 from "@/components/accounts/AccountDetailClassicV2.vue";
import ShortRateCalculatorDialog from "@/components/insurance/ShortRateCalculatorDialog.vue";
import { policyRewriteApi, type PolicyRewriteLineQuote } from "@/services/policyRewriteApi";
import MergeClientDialog from "@/components/accounts/MergeClientDialog.vue";
import TestAccountResetDialog from "@/components/accounts/TestAccountResetDialog.vue";
import {
  type TestAccountResetResult,
  type TestAccountResetState,
} from "@/services/testAccountResetApi";
import { useTabStore } from "@/stores/tabs";
import { saveRecentClient, removeRecentClient } from "@/utils/recentClients";
import { usePageTab } from "@/composables/usePageTab";
import { useAuthStore } from "@/stores/auth";

// Page state
const route = useRoute();
const router = useRouter();
const toast = useToast();
const authStore = useAuthStore();
const { setTabTitle } = usePageTab();

const client = ref<Client | null>(null);
const loading = ref(false);
const error = ref<string | null>(null);
const activeTab = ref("policies");
const showShortRateCalculator = ref(false);
const rewriteRecords = ref<PolicyRewriteLineQuote[]>([]);
const rewriteLoading = ref(false);
const rewriteLoadError = ref("");
const issuedRewritePolicies = computed(() =>
  rewriteRecords.value.filter((row) => row.status === "issued"),
);
const unissuedRewriteQuotes = computed(() =>
  rewriteRecords.value.filter((row) => row.status === "quote" || row.status === "withdrawn"),
);
let rewriteRequest = 0;
let accountRequest = 0;
const isAdmin = computed(
  () =>
    authStore.isAdmin ||
    (authStore.user?.roles ?? []).some((role) => role.name.toLowerCase() === "admin"),
);
const canPermission = (key: string) => {
  const ownerId = client.value?.writing_user_id ?? null;
  if (typeof authStore.canManageOwned === "function") {
    return authStore.canManageOwned(key, ownerId);
  }
  if (ownerId != null && authStore.user?.id === ownerId) return true;
  return typeof authStore.hasPermission === "function" ? authStore.hasPermission(key) : true;
};

// Stable ref — only updated when on account-detail to prevent mid-navigation remounts of child components
const customerCode = ref(route.params["id"] as string);
const dialogWidth = "min(420px, calc(100vw - 2rem))";

// A/B/C/D layout switcher state (persisted locally for side-by-side comparison)
type AccountDetailLayoutVariant = "a" | "b" | "c" | "d";
const AB_LAYOUT_STORAGE_KEY = "account_detail_ab_layout";
const layoutOptions: Array<{ id: AccountDetailLayoutVariant; label: string }> = [
  { id: "a", label: "A · Current" },
  { id: "b", label: "B · Square Dossier" },
  { id: "c", label: "C · 3-Zone Workbench" },
  { id: "d", label: "D · Classic v2.0" },
];
function readInitialLayoutVariant(): AccountDetailLayoutVariant {
  try {
    const saved = localStorage.getItem(AB_LAYOUT_STORAGE_KEY);
    if (saved === "a" || saved === "b" || saved === "c" || saved === "d") return saved;
    return "a";
  } catch {
    return "a";
  }
}
const layoutVariant = ref<AccountDetailLayoutVariant>(readInitialLayoutVariant());
const activeLayoutComponent = computed(() => {
  switch (layoutVariant.value) {
    case "b":
      return AccountDetailDossierSquare;
    case "c":
      return AccountDetailWorkbench;
    case "d":
      return AccountDetailClassicV2;
    default:
      return AccountDetailRedesigned;
  }
});
function setLayoutVariant(variant: AccountDetailLayoutVariant) {
  layoutVariant.value = variant;
  if (variant !== "c" && activeTab.value === "household") {
    activeTab.value = "policies";
  }
  try {
    localStorage.setItem(AB_LAYOUT_STORAGE_KEY, variant);
  } catch {
    // Storage unavailable
  }
}

// Template refs
const redesignedRef = ref<
  | InstanceType<typeof AccountDetailRedesigned>
  | InstanceType<typeof AccountDetailDossierSquare>
  | InstanceType<typeof AccountDetailWorkbench>
  | InstanceType<typeof AccountDetailClassicV2>
>();

// Derived from members rail
const accountMembers = computed<AccountMember[]>(
  () => redesignedRef.value?.accountMembers ?? [],
);
const entityMember = computed(
  () => accountMembers.value.find((m) => m.member_type === "entity") ?? null,
);

// Derived from client
const emails = computed(() => {
  if (client.value?.customer_type === "commercial" && entityMember.value?.emails?.length) {
    return entityMember.value.emails;
  }
  if (client.value?.emails?.length) return client.value.emails;
  if (client.value?.primary_email) return [{ type: "email", email: client.value.primary_email }];
  return [];
});

const clientPrimaryEmail = computed<string | undefined>(() => emails.value[0]?.email ?? undefined);
const clientNotes = computed(() => {
  if (client.value?.customer_type === "commercial" && entityMember.value?.notes) {
    return entityMember.value.notes;
  }
  return client.value?.notes ?? null;
});

const clientAddress = computed(() => {
  if (client.value?.customer_type === "commercial" && entityMember.value?.addresses?.length) {
    return (
      entityMember.value.addresses.find((a) => a.is_primary) ?? entityMember.value.addresses[0]!
    );
  }
  return null;
});

const addressStreet = computed(() => {
  const c = client.value;
  if (!c) return null;
  if (c.customer_type === "commercial" && entityMember.value) {
    const addr =
      entityMember.value.addresses?.find((a) => a.is_primary) ?? entityMember.value.addresses?.[0];
    if (addr?.address1) return [addr.address1, addr.address2].filter(Boolean).join(", ") || null;
  }
  return [c.address1, c.address2].filter(Boolean).join(", ") || null;
});

// Dialogs
const showClientDrawer = ref(false);
const showMemberDrawer = ref(false);
const showMemberFinder = ref(false);
const memberCreateSeed = ref<{ first_name: string; last_name: string; dob: string | null } | null>(
  null,
);
const showLinkEditDialog = ref(false);
const linkEditMember = ref<AccountMember | null>(null);
const relationshipTypes = ref<MemberRelationshipType[]>([]);
const relationshipTypesError = ref<string | null>(null);
const showEmailDialog = ref(false);
const emailDoc = ref<{ id: number; filename: string } | null>(null);
const showChangeCodeDialog = ref(false);
const changeCodeLoading = ref(false);
const newCode = ref("");
const changeCodeError = ref("");

const showMergeDialog = ref(false);
const showTestResetDialog = ref(false);

const showDeactivateDialog = ref(false);
const deactivateLoading = ref(false);

const activePolicyCount = computed(
  () =>
    issuedRewritePolicies.value.filter(
      (policy) => policy.in_force === true || policy.term_state === "future",
    ).length,
);
const supportingDataWarning = computed(() => {
  return relationshipTypesError.value;
});

// Focused overflow menu — gated by IAM permissions
const overflowActionItems = computed(() => {
  const toolItems = [
    {
      label: "Calculate Short Rate",
      icon: "pi pi-calculator",
      command: () => {
        showShortRateCalculator.value = true;
      },
    },
    ...(canPermission("documents.generate")
      ? [
          {
            label: "Generate Document",
            icon: "pi pi-file-export",
            command: () => {
              activeTab.value = "documents";
              redesignedRef.value?.openGenerateDocument();
            },
          },
        ]
      : []),
    ...(canPermission("documents.upload")
      ? [
          {
            label: "Upload Document",
            icon: "pi pi-upload",
            command: () => {
              activeTab.value = "documents";
              redesignedRef.value?.openUploadDocument();
            },
          },
        ]
      : []),
  ];

  const adminItems = [
    ...(canPermission("clients.write")
      ? [
          {
            label: client.value?.is_prospect ? "Convert to Client" : "Mark as Prospect",
            icon: client.value?.is_prospect ? "pi pi-arrow-right-arrow-left" : "pi pi-user-plus",
            command: () => toggleProspectStatus(),
          },
          {
            label: "Change Customer Code",
            icon: "pi pi-hashtag",
            command: () => openChangeCodeDialog(),
          },
        ]
      : []),
    ...(canPermission("clients.merge")
      ? [
          {
            label: "Merge Client",
            icon: "pi pi-sitemap",
            command: () => {
              showMergeDialog.value = true;
            },
          },
        ]
      : []),
    ...(canPermission("clients.delete")
      ? [
          {
            label: client.value?.active ? "Deactivate Client" : "Activate Client",
            icon: client.value?.active ? "pi pi-user-minus" : "pi pi-user-plus",
            command: () =>
              client.value?.active ? (showDeactivateDialog.value = true) : toggleClientActive(),
          },
        ]
      : []),
  ];

  return [
    { label: "Tools & Documents", items: toolItems },
    ...(adminItems.length ? [{ separator: true }, { label: "Account Admin", items: adminItems }] : []),
  ];
});

// Handlers
const tabStore = useTabStore();

function onTestAccountMarked(state: Pick<TestAccountResetState, "is_test_data" | "version">) {
  if (client.value) {
    client.value.is_test_data = state.is_test_data;
    client.value.version = state.version;
  }
}

async function onTestAccountReset(result: TestAccountResetResult) {
  const code = customerCode.value;
  showTestResetDialog.value = false;
  try {
    removeRecentClient(code);
  } catch (cause) {
    console.warn("Could not remove deleted test account from recent clients", cause);
    toast.add({
      severity: "warn",
      summary: "Recent list could not be updated",
      detail: "The test account was deleted. Your browser's recent list may still contain it.",
      life: 6000,
    });
  }
  const accountTabs = tabStore.tabs.filter((tab) =>
    new RegExp(`^/accounts/${code}(?:/|[?#]|$)`).test(tab.path),
  );
  for (const tab of accountTabs) {
    tabStore.close(tab.key);
  }
  toast.add({
    severity: result.cleanup_pending ? "warn" : "success",
    summary: result.cleanup_pending
      ? "Account deleted; file cleanup pending"
      : "Test account permanently deleted",
    detail: result.cleanup_pending
      ? `Reset ${result.reset_id}. Use pending test file cleanup on the Admin page. Do not repeat account deletion.`
      : "Owned records and files were removed. Shared records and audit history were retained.",
    life: result.cleanup_pending ? 15000 : 6000,
  });
  await router.replace(result.cleanup_pending ? "/admin" : "/dashboard");
}

async function refreshClientAndMembers() {
  await Promise.all([load(), redesignedRef.value?.loadMembers?.()]);
}

function openAddMember() {
  memberCreateSeed.value = null;
  showMemberFinder.value = true;
}

function openEditMember(member: AccountMember) {
  // Editing a member's own details now happens on their global Profile Page.
  router.push(`/members/${member.id}`);
}

function openLinkEdit(member: AccountMember) {
  // Only this account's role fields (member_type/relationship/is_primary)
  // are editable here — everything else lives on the Profile Page.
  linkEditMember.value = member;
  showLinkEditDialog.value = true;
}

async function onMemberFinderSelect(m: MemberSearchResult) {
  showMemberFinder.value = false;
  if (!client.value) return;
  const isCommercial = client.value?.customer_type === "commercial";
  try {
    const linked = await membersApi.linkToAccount(customerCode.value, {
      member_id: m.id,
      member_type: isCommercial ? "contact" : "insured",
      is_primary: false,
      account_version: client.value.version,
    });
    await refreshClientAndMembers();
    // Open the small role-edit dialog on the freshly-linked member so the
    // user can adjust its role (member_type/relationship/is_primary) for
    // this account.
    linkEditMember.value = linked;
    showLinkEditDialog.value = true;
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Could not link member",
      detail: err?.response?.data?.message ?? "This member may already be linked to this account.",
      life: 4000,
    });
  }
}

function onMemberFinderCreateNew(seed: {
  first_name: string;
  last_name: string;
  dob: string | null;
}) {
  showMemberFinder.value = false;
  memberCreateSeed.value = seed;
  showMemberDrawer.value = true;
}

async function onClientSaved(_updated: Client) {
  await refreshClientAndMembers();
}

async function onMemberCreated(member: AccountMember) {
  showMemberDrawer.value = false;
  await refreshClientAndMembers();
  // Contact info, addresses, and Google sync are filled in on the Profile Page.
  router.push(`/members/${member.id}`);
}

async function onMemberLinkSaved(_member: AccountMember) {
  showLinkEditDialog.value = false;
  await refreshClientAndMembers();
}

function onQuotesReload(switchTo?: string) {
  if (switchTo) activeTab.value = switchTo;
  load();
}

function sendEmail() {
  emailDoc.value = null;
  showEmailDialog.value = true;
}

function onDocumentSendEmail(doc: { id: number; filename: string }) {
  emailDoc.value = doc;
  showEmailDialog.value = true;
}

function openChangeCodeDialog() {
  newCode.value = "";
  changeCodeError.value = "";
  showChangeCodeDialog.value = true;
}

async function toggleProspectStatus() {
  if (!client.value) return;
  const wasProspect = client.value.is_prospect;
  try {
    if (wasProspect) {
      // Converting a prospect to a client is a pure state flip on the same record.
      await prospectsApi.convert(client.value.customer_code, client.value.version);
    } else {
      await accountsApi.update(client.value.customer_code, {
        is_prospect: true,
        lifecycle_status: "new",
        prospect_stage: null,
        version: client.value.version,
      });
    }
    await load();
    toast.add({
      severity: "success",
      summary: wasProspect ? "Converted to Client" : "Marked as Prospect",
      detail: `${client.value.name} is now ${wasProspect ? "a client" : "a prospect"}.`,
      life: 3000,
    });
  } catch (err) {
    const e = err as { response?: { data?: { message?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Update failed",
      detail: e.response?.data?.message ?? e.message ?? "Unknown error",
      life: 5000,
    });
  }
}

async function toggleClientActive() {
  if (!client.value) return;
  const willBeActive = !client.value.active;
  deactivateLoading.value = true;
  try {
    await accountsApi.update(client.value.customer_code, {
      active: willBeActive,
      version: client.value.version,
    });
    client.value.active = willBeActive;
    showDeactivateDialog.value = false;
    toast.add({
      severity: willBeActive ? "success" : "warn",
      summary: willBeActive ? "Client Activated" : "Client Deactivated",
      detail: `${client.value.name} has been ${willBeActive ? "activated" : "deactivated"}.`,
      life: 3000,
    });
  } catch (err) {
    const e = err as { response?: { data?: { message?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Update failed",
      detail: e.response?.data?.message ?? e.message ?? "Unknown error",
      life: 5000,
    });
  } finally {
    deactivateLoading.value = false;
  }
}

function onMerged() {
  toast.add({
    severity: "success",
    summary: "Clients Merged",
    detail: "The source client has been merged and deleted.",
    life: 4000,
  });
  // Navigate to dashboard (AccountsPage was retired in favor of GlobalSearch)
  void router.push("/dashboard");
}

async function submitChangeCode() {
  changeCodeError.value = "";
  const trimmed = newCode.value.trim();
  if (!/^\d{6}$/.test(trimmed)) {
    changeCodeError.value = "Must be exactly 6 digits.";
    return;
  }
  if (trimmed === client.value?.customer_code) {
    changeCodeError.value = "New code must be different from the current code.";
    return;
  }
  if (!client.value) return;
  changeCodeLoading.value = true;
  try {
    const { data } = await api.post(`/accounts/${client.value.customer_code}/change-code`, {
      new_customer_code: trimmed,
      version: client.value.version,
    });
    showChangeCodeDialog.value = false;
    toast.add({
      severity: "success",
      summary: "Code Changed",
      detail: `Customer code changed from ${data.old_code} to ${data.new_code}.`,
      life: 4000,
    });
    await router.replace({ name: "account-detail", params: { id: trimmed } });
    await load();
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string }; status?: number } })?.response;
    if (resp?.status === 409) {
      changeCodeError.value = `Code ${trimmed} is already in use by another client.`;
    } else {
      changeCodeError.value = resp?.data?.error ?? "Failed to change customer code.";
    }
  } finally {
    changeCodeLoading.value = false;
  }
}

// Data loading
async function load() {
  const request = ++accountRequest;
  const code = customerCode.value;
  loading.value = true;
  error.value = null;
  try {
    const [account] = await Promise.all([
      accountsApi.get(code, ["policies", "events"]),
      loadRewriteRecords(),
    ]);
    if (request !== accountRequest || code !== customerCode.value) return;
    client.value = account;
    if (client.value) {
      const rec: import("@/utils/recentClients").RecentClientRecord = {
        customer_code: client.value.customer_code,
        name: client.value.name,
      };
      if (client.value.city) rec.city = client.value.city;
      if (client.value.province) rec.province = client.value.province;
      saveRecentClient(rec);
      setTabTitle(client.value.name);
    }
  } catch (e: unknown) {
    if (request !== accountRequest || code !== customerCode.value) return;
    error.value = e instanceof Error ? e.message : "Failed to load client";
  } finally {
    if (request === accountRequest) loading.value = false;
  }
}

async function loadRewriteRecords() {
  const request = ++rewriteRequest;
  const code = customerCode.value;
  rewriteLoading.value = true;
  rewriteLoadError.value = "";
  rewriteRecords.value = [];
  try {
    const records = await policyRewriteApi.listQuotes(code);
    if (request === rewriteRequest && code === customerCode.value) rewriteRecords.value = records;
  } catch (cause: unknown) {
    if (request !== rewriteRequest || code !== customerCode.value) return;
    const response = cause as { response?: { data?: { message?: string } } };
    rewriteLoadError.value =
      response.response?.data?.message ?? "Could not load policy-rewrite quotes and policies.";
  } finally {
    if (request === rewriteRequest) rewriteLoading.value = false;
  }
}

async function loadSupportingData() {
  relationshipTypesError.value = null;
  try {
    relationshipTypes.value = await membersApi.listRelationshipTypes();
  } catch {
    relationshipTypes.value = [];
    relationshipTypesError.value = "Relationship types could not be loaded.";
  }
}

// Only sync customerCode and reload when actually navigating between client detail pages
watch(
  () => route.params["id"] as string,
  (newId) => {
    if (route.name === "account-detail" && newId) {
      customerCode.value = newId;
      void load();
    }
  },
);

onMounted(() => {
  const tabParam = route.query.tab;
  if (typeof tabParam === "string" && tabParam)
    activeTab.value = tabParam === "financials" ? "policies" : tabParam;
  void load();
  void loadSupportingData();
});

let firstActivation = true;
onActivated(() => {
  if (firstActivation) {
    firstActivation = false;
    return;
  }
  if (route.name === "account-detail") {
    const tab = route.query.tab;
    if (typeof tab === "string" && tab) activeTab.value = tab === "financials" ? "policies" : tab;
    void load();
  }
});
watch(
  () => route.query.tab,
  (tab) => {
    if (route.name === "account-detail" && typeof tab === "string" && tab)
      activeTab.value = tab === "financials" ? "policies" : tab;
  },
);
</script>

<script setup lang="ts">
import { computed, onActivated, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Menu from "primevue/menu";
import type { MenuItem } from "primevue/menuitem";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import {
  policyRewriteApi,
  type PolicyRewriteQuote,
  type PolicyRewriteRevisionDetail,
} from "@/services/policyRewriteApi";
import { useTabStore } from "@/stores/tabs";
import { useAuthStore } from "@/stores/auth";
import { formatCurrency, formatDate } from "@/utils/formatters";
import { currentIssuedRevision } from "../services/policyPresentation";
import RewritePolicyInformationSnapshot from "../components/RewritePolicyInformationSnapshot.vue";
import RewriteHomeContractSnapshot from "../components/RewriteHomeContractSnapshot.vue";
import RewritePolicyDocumentsPanel from "../components/RewritePolicyDocumentsPanel.vue";
import RewriteDocumentActions from "../components/RewriteDocumentActions.vue";
import RewritePolicyServicing from "../components/RewritePolicyServicing.vue";
import RewritePolicyRenewButton from "../components/RewritePolicyRenewButton.vue";
import EmailComposerDialog from "@/components/email/EmailComposerDialog.vue";
import { accountsApi } from "@/services/accountsApi";
import { documentContextForQuote } from "../services/documentGeneration";
import {
  normalizeRewriteHomeContract,
  type RewriteHomeContract,
} from "../services/homeReferenceApi";

const props = defineProps<{ customerCode: string; quoteId: string }>();
const router = useRouter();
const tabs = useTabStore();
const auth = useAuthStore();
const loading = ref(true);
const error = ref("");
const quote = ref<PolicyRewriteQuote<RewriteHomeContract> | null>(null);
const revisions = ref<PolicyRewriteRevisionDetail<RewriteHomeContract> | null>(null);
const activeTab = ref("policy-information");
const documentsRefresh = ref(0);
const renewRef = ref<InstanceType<typeof RewritePolicyRenewButton>>();
const servicingRef = ref<InstanceType<typeof RewritePolicyServicing>>();
const moreMenuRef = ref();
const showPolicyEmailDialog = ref(false);
const policyEmailTo = ref("");
const policyEmailClientName = ref("");

async function openPolicyEmail() {
  policyEmailTo.value = "";
  policyEmailClientName.value = `Account ${props.customerCode}`;
  try {
    const account = await accountsApi.get(props.customerCode);
    policyEmailTo.value = account.primary_email ?? account.emails?.[0]?.email ?? "";
    policyEmailClientName.value = account.name || `Account ${props.customerCode}`;
  } catch {
    // Non-fatal
  }
  showPolicyEmailDialog.value = true;
}

function canStrict(permissionKey: string): boolean {
  return typeof auth.hasPermission === "function" ? auth.hasPermission(permissionKey) : true;
}

function canPolicy(permissionKey: string): boolean {
  const ownerId = quote.value?.writing_user_id ?? null;
  if (typeof auth.canManageOwned === "function") {
    return auth.canManageOwned(permissionKey, ownerId);
  }
  return typeof auth.hasPermission === "function" ? auth.hasPermission(permissionKey) : true;
}

const isHistoricalStub = computed(() => Boolean(quote.value?.is_historical_stub));

const moreMenuItems = computed<MenuItem[]>(() => {
  if (!quote.value || quote.value.status !== "issued") return [];
  const groups: MenuItem[] = [];

  if (isHistoricalStub.value) {
    if (renewRef.value?.issuedRenewal) {
      groups.push({
        label: "Policy Lifecycle",
        items: [
          {
            label: "View Renewal",
            icon: "pi pi-arrow-right",
            command: () => renewRef.value?.openIssuedRenewal(),
          },
        ],
      });
    }
    if (canPolicy("policies.edit_transactions")) {
      if (groups.length > 0) groups.push({ separator: true });
      groups.push({
        label: "Corrections & Servicing",
        items: [
          {
            label: "Edit Transactions",
            icon: "pi pi-file-edit",
            command: () => servicingRef.value?.open("transaction"),
          },
        ],
      });
    }
    return groups;
  }

  const lifecycleItems: MenuItem[] = [];
  if (renewRef.value?.issuedRenewal) {
    lifecycleItems.push({
      label: "View Renewal",
      icon: "pi pi-arrow-right",
      command: () => renewRef.value?.openIssuedRenewal(),
    });
  } else if (renewRef.value?.canWrite === true && renewRef.value?.eligible === true) {
    lifecycleItems.push({
      label: "Renew Policy",
      icon: "pi pi-refresh",
      command: () => void renewRef.value?.openRenew(),
    });
  }
  if (canStrict("policies.write") || canStrict("policies.cancel")) {
    lifecycleItems.push({
      label: "Policy Changes / Lifecycle",
      icon: "pi pi-history",
      command: () => {
        void router.push({
          name: "policy-rewrite-home-changes",
          params: { customerCode: props.customerCode, quoteId: props.quoteId },
        });
      },
    });
  }
  if (lifecycleItems.length > 0) {
    groups.push({ label: "Policy Lifecycle", items: lifecycleItems });
  }

  const servicingItems: MenuItem[] = [];
  if (canPolicy("policies.edit_policy_number")) {
    servicingItems.push({
      label: "Edit Policy Number",
      icon: "pi pi-hashtag",
      command: () => servicingRef.value?.open("number"),
    });
  }
  if (canPolicy("policies.edit_transactions")) {
    servicingItems.push({
      label: "Edit Transactions",
      icon: "pi pi-file-edit",
      command: () => servicingRef.value?.open("transaction"),
    });
  }
  if (servicingItems.length > 0) {
    if (groups.length > 0) groups.push({ separator: true });
    groups.push({ label: "Corrections & Servicing", items: servicingItems });
  }

  if (auth.isAdmin && snapshot.value) {
    if (groups.length > 0) groups.push({ separator: true });
    groups.push({
      label: "Admin Maintenance",
      items: [
        {
          label: "Edit Assets",
          icon: "pi pi-pencil",
          command: () => {
            void router.push({
              name: "policy-rewrite-home-assets",
              params: { customerCode: props.customerCode, quoteId: props.quoteId },
            });
          },
        },
      ],
    });
  }
  return groups;
});

function toggleMoreMenu(event: Event) {
  moreMenuRef.value?.toggle(event);
}

const issuedRevision = computed(
  () => currentIssuedRevision(revisions.value?.revisions ?? []) ?? null,
);
const snapshot = computed(() => {
  if (!quote.value) return null;
  return quote.value.status === "issued"
    ? (issuedRevision.value?.contract_snapshot ?? null)
    : quote.value;
});
const contract = computed(() =>
  snapshot.value ? normalizeRewriteHomeContract(snapshot.value.contract_data) : null,
);
const statusLabel = computed(() =>
  isHistoricalStub.value
    ? "Historical stub"
    : quote.value?.status === "issued"
      ? "Issued"
      : quote.value?.status === "withdrawn"
        ? "Withdrawn"
        : "Quote",
);

let loadSeq = 0;

async function load() {
  const seq = ++loadSeq;
  const targetPath = router.currentRoute.value.fullPath;
  loading.value = true;
  error.value = "";
  quote.value = null;
  revisions.value = null;
  activeTab.value = "policy-information";
  try {
    const id = Number(props.quoteId);
    if (!Number.isSafeInteger(id) || id < 1) throw new Error("This Home policy link is invalid.");
    const [loadedQuote, loadedRevisions] = await Promise.all([
      policyRewriteApi.getQuote<RewriteHomeContract>(props.customerCode, id),
      policyRewriteApi.getRevisions<RewriteHomeContract>(props.customerCode, id),
    ]);
    if (seq !== loadSeq) return;
    if (loadedQuote.contract_type !== "home" && loadedQuote.coverage_type !== "home")
      throw new Error("This quote does not use a Home contract.");
    const saved =
      loadedQuote.status === "issued"
        ? currentIssuedRevision(loadedRevisions.revisions)?.contract_snapshot
        : loadedQuote;
    if (saved) normalizeRewriteHomeContract(saved.contract_data);
    quote.value = loadedQuote;
    revisions.value = loadedRevisions;
    tabs.setTitle(
      targetPath,
      `${loadedQuote.policy_number || `Home quote ${id}`} · Contract`,
    );
  } catch (cause: unknown) {
    if (seq !== loadSeq) return;
    const response = cause as { response?: { data?: { message?: string } } };
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not load the saved Home contract.");
  } finally {
    if (seq === loadSeq) loading.value = false;
  }
}

function backToPolicies() {
  const tab = quote.value?.status === "issued" ? "policies" : "quotes";
  return router.push(`/accounts/${encodeURIComponent(props.customerCode)}?tab=${tab}`);
}

onMounted(() => void load());
watch(
  () => [props.customerCode, props.quoteId],
  () => void load(),
);
let firstActivation = true;
onActivated(() => {
  if (firstActivation) {
    firstActivation = false;
  } else {
    void load();
  }
});
</script>

<template>
  <div class="space-y-4">
    <div v-if="loading" class="space-y-4" role="status" aria-label="Loading Home contract">
      <Skeleton height="3rem" border-radius="2px" />
      <Skeleton height="18rem" border-radius="2px" />
    </div>
    <div v-else-if="error" class="space-y-4">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <div class="flex flex-wrap gap-2">
        <Button label="Back to policies" severity="secondary" @click="backToPolicies" />
        <Button label="Retry" icon="pi pi-refresh" severity="secondary" @click="load" />
      </div>
    </div>
    <template v-else-if="quote">
      <!-- Clean Policy Header Card -->
      <header class="im-panel overflow-hidden">
        <div class="flex flex-wrap items-start justify-between gap-3 px-4 py-3.5">
          <div class="flex min-w-0 items-start gap-2.5">
            <Button
              icon="pi pi-arrow-left"
              aria-label="Back to account policies"
              text
              severity="secondary"
              size="small"
              class="mt-0.5 h-8! w-8! shrink-0"
              @click="backToPolicies"
            />
            <div class="min-w-0">
              <div class="flex flex-wrap items-center gap-2">
                <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
                  {{ quote.policy_number || `Home quote ${quote.id}` }}
                </h2>
                <Tag
                  :value="statusLabel"
                  :severity="
                    !isHistoricalStub && quote.status === 'issued' ? 'success' : 'secondary'
                  "
                />
              </div>
              <p class="m-0 mt-1 text-xs text-surface-500">
                {{ quote.line_of_business_name }}
                <template v-if="quote.insurance_company_name">
                  &middot; {{ quote.insurance_company_name }}
                </template>
                &middot;
                {{
                  contract
                    ? `${contract.locations.length} insured location${contract.locations.length === 1 ? "" : "s"}`
                    : "Home"
                }}
                &middot; Account {{ customerCode }}
              </p>
            </div>
          </div>

          <!-- Compact Header Controls -->
          <div class="flex flex-wrap items-center gap-2">
            <Button
              v-if="!isHistoricalStub"
              icon="pi pi-envelope"
              label="Email"
              severity="secondary"
              outlined
              size="small"
              aria-label="Email client about this policy"
              @click="openPolicyEmail"
            />
            <RewriteDocumentActions
              v-if="!isHistoricalStub"
              :customer-code="customerCode"
              :quote-id="quote.id"
              :context="documentContextForQuote(quote)"
              :initial-source-key="
                quote.status === 'issued' &&
                issuedRevision &&
                ['issue', 'change_issue'].includes(issuedRevision.revision_type)
                  ? `revision:${issuedRevision.id}`
                  : 'quote'
              "
              menu-mode
              quote-proposal
              home-binder
              :policy-change-letter="quote.status === 'issued'"
              @generated="documentsRefresh++"
            />
            <Button
              v-if="quote.status === 'issued' && moreMenuItems.length > 0"
              icon="pi pi-ellipsis-h"
              severity="secondary"
              outlined
              size="small"
              aria-label="More policy actions"
              @click="toggleMoreMenu"
            />
            <Menu ref="moreMenuRef" :model="moreMenuItems" popup />

            <RewritePolicyRenewButton
              v-if="quote.status === 'issued'"
              ref="renewRef"
              :customer-code="customerCode"
              :quote-id="quote.id"
              :policy="quote"
              hide-trigger
              @saved="load"
            />
            <RewritePolicyServicing
              v-if="quote.status === 'issued'"
              ref="servicingRef"
              :customer-code="customerCode"
              :quote-id="quote.id"
              :version="quote.version"
              hide-triggers
              @saved="load"
            />
          </div>
        </div>

        <!-- Compact Hairline Metadata Strip -->
        <div
          v-if="snapshot"
          class="grid grid-cols-2 gap-px border-t border-surface-200 bg-surface-200 lg:grid-cols-4"
        >
          <div class="bg-surface-0 px-4 py-2.5">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Policy Term
            </div>
            <div class="mt-0.5 text-xs font-semibold tabular-nums text-surface-900">
              {{ formatDate(snapshot.start_date) }} – {{ formatDate(snapshot.expiry_date) }}
            </div>
          </div>
          <div class="bg-surface-0 px-4 py-2.5">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Term Premium
            </div>
            <div class="mt-0.5 text-xs font-semibold tabular-nums text-surface-900">
              {{ snapshot.premium !== null ? formatCurrency(snapshot.premium) : "—" }}
            </div>
          </div>
          <div class="bg-surface-0 px-4 py-2.5">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Insurer
            </div>
            <div class="mt-0.5 text-xs font-semibold text-surface-900">
              {{ quote.insurance_company_name || snapshot.commission_basis?.company?.name || "—" }}
            </div>
          </div>
          <div class="bg-surface-0 px-4 py-2.5">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Insured Locations
            </div>
            <div class="mt-0.5 text-xs font-semibold tabular-nums text-surface-900">
              {{
                contract
                  ? `${contract.locations.length} location${contract.locations.length === 1 ? "" : "s"}`
                  : "—"
              }}
            </div>
          </div>
        </div>
      </header>

      <Message
        v-if="quote.status === 'issued' && !issuedRevision"
        severity="error"
        :closable="false"
      >
        The issued Home snapshot is missing. Current draft data is not substituted for the saved
        contract.
      </Message>
      <Message v-if="isHistoricalStub" severity="info" :closable="false">
        Historical stub created during legacy import to anchor prior-term endorsement transactions.
        Coverage details, policy changes, renewals, cancellations, and document generation do not
        apply.
      </Message>
      <template v-if="snapshot">
        <Tabs v-model:value="activeTab">
          <TabList class="overflow-x-auto">
            <Tab value="policy-information">Policy Information</Tab>
            <Tab v-if="contract && !isHistoricalStub" value="property"
              >Property &amp; Coverages ({{ contract.locations.length }})</Tab
            >
            <Tab v-if="quote.status === 'issued' && !isHistoricalStub" value="documents"
              >Documents</Tab
            >
          </TabList>
          <TabPanels>
            <TabPanel value="policy-information" class="pt-4">
              <RewritePolicyInformationSnapshot
                :snapshot="snapshot"
                :current-policy-number="quote.policy_number"
                :show-missing-address-warning="!isHistoricalStub"
              />
            </TabPanel>
            <TabPanel v-if="contract && !isHistoricalStub" value="property" class="pt-4">
              <RewriteHomeContractSnapshot :contract="contract" />
            </TabPanel>
            <TabPanel v-if="quote.status === 'issued' && !isHistoricalStub" value="documents" class="pt-4">
              <RewritePolicyDocumentsPanel
                v-if="activeTab === 'documents'"
                :refresh-key="documentsRefresh"
                :customer-code="customerCode"
                :quote-id="quote.id"
                contract-type="home"
                :line-of-business-id="snapshot.line_of_business_id"
              />
            </TabPanel>
          </TabPanels>
        </Tabs>
      </template>
    </template>

    <EmailComposerDialog
      v-if="showPolicyEmailDialog && quote"
      v-model:visible="showPolicyEmailDialog"
      :customer-code="customerCode"
      :client-name="policyEmailClientName"
      :initial-to="policyEmailTo"
      :policy-id="quote.id"
      default-category="policy_servicing"
      :header-title="`Email Client — ${quote.policy_number || 'Home Policy'}`"
    />
  </div>
</template>

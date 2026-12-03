<script setup lang="ts">
import { computed, onActivated, onMounted, ref } from "vue";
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
  type PolicyRewriteFormBundle,
  type PolicyRewriteFormContract,
  type PolicyRewriteQuote,
  type PolicyRewriteRevisionDetail,
  type RewriteCommercialContract,
  type RewriteContractSnapshot,
  isCommercialContract,
} from "@/services/policyRewriteApi";
import PolicyRewriteCoverageFormEditor from "../components/PolicyRewriteCoverageFormEditor.vue";
import { useAuthStore } from "@/stores/auth";
import { useTabStore } from "@/stores/tabs";
import { formatCurrency, formatDate } from "@/utils/formatters";
import RewritePolicyInformationSnapshot from "../components/RewritePolicyInformationSnapshot.vue";
import RewritePolicyDocumentsPanel from "../components/RewritePolicyDocumentsPanel.vue";
import RewritePolicyCertificatesPanel from "../components/RewritePolicyCertificatesPanel.vue";
import RewriteDocumentActions from "../components/RewriteDocumentActions.vue";
import RewritePolicyServicing from "../components/RewritePolicyServicing.vue";
import RewritePolicyRenewButton from "../components/RewritePolicyRenewButton.vue";
import { documentContextForQuote } from "../services/documentGeneration";
import RewriteCommercialBrokerDeclaration from "../components/RewriteCommercialBrokerDeclaration.vue";
import RewriteCommercialCustomerInformation from "../components/RewriteCommercialCustomerInformation.vue";
import RewriteCommercialOperations from "../components/RewriteCommercialOperations.vue";
import RewriteCommercialNonLocationCoverages from "../components/RewriteCommercialNonLocationCoverages.vue";
import RewriteCommercialLiability from "../components/RewriteCommercialLiability.vue";
import RewriteCommercialLocations from "../components/RewriteCommercialLocations.vue";

const props = defineProps<{ customerCode: string; quoteId: string; commercial?: boolean }>();
const router = useRouter();
const auth = useAuthStore();
const tabs = useTabStore();
const quote = ref<PolicyRewriteQuote<Record<string, unknown>> | null>(null);
const bundle = ref<PolicyRewriteFormBundle | null>(null);
const revisions = ref<PolicyRewriteRevisionDetail<PolicyRewriteFormContract> | null>(null);
const commercialSnapshot = ref<RewriteContractSnapshot<RewriteCommercialContract> | null>(null);
const commercialContract = computed(() => {
  const value = commercialSnapshot.value?.contract_data;
  return isCommercialContract(value) ? value : null;
});
const canReadDocuments = computed(() =>
  typeof auth.hasPermission === "function" ? auth.hasPermission("documents.read") : true,
);
const commercialLocationCount = computed(() => commercialContract.value?.locations?.length ?? 0);
const activeTab = ref("policy-information");
const documentsRefresh = ref(0);
const selectedLocation = ref<string | null>(null);
const loading = ref(true);
const converting = ref(false);
const error = ref("");
const renewRef = ref<InstanceType<typeof RewritePolicyRenewButton>>();
const servicingRef = ref<InstanceType<typeof RewritePolicyServicing>>();
const moreMenuRef = ref();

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
  } else if (renewRef.value?.canWrite !== false && renewRef.value?.eligible !== false) {
    lifecycleItems.push({
      label: "Renew Policy",
      icon: "pi pi-refresh",
      command: () => void renewRef.value?.openRenew(),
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

  if (auth.isAdmin) {
    if (groups.length > 0) groups.push({ separator: true });
    groups.push({
      label: "Admin Maintenance",
      items: [
        {
          label: "Edit Assets",
          icon: "pi pi-pencil",
          command: () => openAssets(),
        },
      ],
    });
  }

  return groups;
});

function toggleMoreMenu(event: Event) {
  moreMenuRef.value?.toggle(event);
}
const actionError = ref("");
const canConvertToGarageAuto = computed(
  () =>
    Boolean(props.commercial) &&
    quote.value?.contract_type === "commercial" &&
    quote.value?.coverage_type === "garage_auto" &&
    quote.value?.recorded_status !== "cancelled" &&
    quote.value?.cancellation_effective_at == null,
);
const formSnapshot = ref<RewriteContractSnapshot<PolicyRewriteFormContract> | null>(null);
const snapshot = computed(
  () =>
    commercialSnapshot.value ??
    formSnapshot.value ??
    revisions.value?.revisions.find(
      (revision) =>
        revision.revision_type === "change_issue" && revision.change_status === "issued",
    )?.contract_snapshot ??
    revisions.value?.revisions.find((revision) => revision.revision_type === "issue")
      ?.contract_snapshot ??
    null,
);

let loadSeq = 0;

async function load() {
  const seq = ++loadSeq;
  const targetPageKey = router.currentRoute?.value?.fullPath ?? window.location.pathname;
  loading.value = true;
  error.value = "";
  actionError.value = "";
  formSnapshot.value = null;
  try {
    const id = Number(props.quoteId);
    if (!Number.isSafeInteger(id) || id < 1) throw new Error("This policy link is invalid.");
    const loadedQuote = await policyRewriteApi.getQuote<Record<string, unknown>>(
      props.customerCode,
      id,
    );
    if (seq !== loadSeq) return;
    if (loadedQuote.contract_type !== (props.commercial ? "commercial" : "form")) {
      throw new Error("This policy is not supported by this viewer.");
    }
    if (loadedQuote.status === "withdrawn") {
      throw new Error("This quote was withdrawn and cannot be viewed as an issued policy.");
    }
    if (loadedQuote.status !== "issued") {
      await router.replace({
        name: props.commercial
          ? "policy-rewrite-commercial-quote-edit"
          : "policy-rewrite-form-quote-edit",
        params: { customerCode: props.customerCode, quoteId: id },
      });
      return;
    }
    quote.value = loadedQuote;
    if (props.commercial) {
      const current = await policyRewriteApi.listChanges<RewriteCommercialContract>(
        props.customerCode,
        id,
      );
      if (seq !== loadSeq) return;
      if (!isCommercialContract(current.latest_contract.contract_data))
        throw new Error("The current commercial contract is unavailable.");
      commercialSnapshot.value = current.latest_contract;
    } else {
      const [formBundle, loadedRevisions, currentFormChanges] = await Promise.all([
        policyRewriteApi.getQuoteCoverageForm(id),
        policyRewriteApi.getRevisions<PolicyRewriteFormContract>(props.customerCode, id),
        Promise.resolve(
          policyRewriteApi.listChanges<PolicyRewriteFormContract>(props.customerCode, id),
        ).catch(() => null),
      ]);
      if (seq !== loadSeq) return;
      bundle.value = formBundle;
      revisions.value = loadedRevisions;
      formSnapshot.value = currentFormChanges?.latest_contract ?? null;
    }
    tabs.setTitle(
      targetPageKey,
      `${props.commercial ? "Commercial" : "Coverage Form"} Policy · ${loadedQuote.policy_number ?? loadedQuote.id}`,
    );
  } catch (cause) {
    if (seq !== loadSeq) return;
    const response = cause as { response?: { data?: { message?: string } } };
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "The policy could not be loaded.");
  } finally {
    if (seq === loadSeq) loading.value = false;
  }
}
function openAssets() {
  void router.push({
    name: props.commercial ? "policy-rewrite-commercial-assets" : "policy-rewrite-form-assets",
    params: { customerCode: props.customerCode, quoteId: props.quoteId },
  });
}
function openChanges() {
  tabs.pendingNewTab = true;
  void router.push({
    name: props.commercial ? "policy-rewrite-commercial-changes" : "policy-rewrite-form-changes",
    params: { customerCode: props.customerCode, quoteId: props.quoteId },
  });
}
function back() {
  void router.push(`/accounts/${encodeURIComponent(props.customerCode)}?tab=policies`);
}
async function switchToGarageAutoForm() {
  if (!quote.value || converting.value) return;
  converting.value = true;
  actionError.value = "";
  try {
    await policyRewriteApi.convertContractType(props.customerCode, quote.value.id, {
      version: quote.value.version,
      target_contract_type: "garage_auto",
    });
    await router.replace({
      name: "policy-rewrite-garage-auto-detail",
      params: { customerCode: props.customerCode, quoteId: String(quote.value.id) },
    });
  } catch (cause: unknown) {
    const response = cause as { response?: { data?: { message?: string } } };
    actionError.value =
      response.response?.data?.message ??
      (cause instanceof Error
        ? cause.message
        : "Could not switch this policy to the Garage Auto form.");
  } finally {
    converting.value = false;
  }
}

onMounted(() => void load());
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
    <div v-if="loading" class="space-y-4" role="status" aria-label="Loading commercial policy">
      <Skeleton height="3rem" border-radius="2px" />
      <Skeleton height="18rem" border-radius="2px" />
    </div>
    <div v-else-if="error" class="space-y-3">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <div class="flex flex-wrap gap-2">
        <Button label="Back to account" severity="secondary" size="small" @click="back" />
        <Button
          label="Retry"
          icon="pi pi-refresh"
          severity="secondary"
          size="small"
          @click="load"
        />
      </div>
    </div>
    <template v-else-if="quote && (commercialContract || bundle?.contract_data)">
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
              @click="back"
            />
            <div class="min-w-0">
              <div class="flex flex-wrap items-center gap-2">
                <h2 class="m-0 text-xl font-semibold tracking-tight tabular-nums text-surface-900">
                  {{ quote.policy_number || `Policy ${quote.id}` }}
                </h2>
                <Tag
                  :severity="isHistoricalStub ? 'secondary' : 'success'"
                  :value="isHistoricalStub ? 'Historical stub' : 'Issued'"
                />
              </div>
              <p class="m-0 mt-1 text-xs text-surface-500">
                {{ quote.line_of_business_name }}
                <template v-if="quote.insurance_company_name">
                  &middot; {{ quote.insurance_company_name }}
                </template>
                <template v-if="commercialContract">
                  &middot; {{ commercialLocationCount }} insured
                  {{ commercialLocationCount === 1 ? "location" : "locations" }}
                </template>
                &middot; Account {{ customerCode }}
              </p>
            </div>
          </div>

          <!-- 3 Focused Header Controls -->
          <div class="flex flex-wrap items-center gap-2">
            <Button
              v-if="!isHistoricalStub"
              label="Policy Change"
              icon="pi pi-file-edit"
              size="small"
              @click="openChanges"
            />
            <RewriteDocumentActions
              v-if="!isHistoricalStub"
              :customer-code="customerCode"
              :quote-id="quote.id"
              :context="documentContextForQuote(quote)"
              initial-source-key="quote"
              menu-mode
              :commercial-liability-cert="Boolean(commercial)"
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

            <!-- Headless dialog hosts triggered via More Actions menu -->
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
              {{
                snapshot.premium !== null && snapshot.premium !== ""
                  ? formatCurrency(snapshot.premium)
                  : "—"
              }}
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
              {{ commercialContract ? "Insured Locations" : "Coverage Form" }}
            </div>
            <div class="mt-0.5 text-xs font-semibold tabular-nums text-surface-900">
              <template v-if="commercialContract">
                {{ commercialLocationCount }}
                {{ commercialLocationCount === 1 ? "location" : "locations" }}
                <span v-if="snapshot.named_insureds.length > 0" class="font-normal text-surface-500">
                  &middot; {{ snapshot.named_insureds.length }} named
                  {{ snapshot.named_insureds.length === 1 ? "insured" : "insureds" }}
                </span>
              </template>
              <template v-else>
                {{ bundle?.form.name || "—" }}
              </template>
            </div>
          </div>
        </div>
      </header>

      <Message v-if="actionError" severity="error" :closable="false">
        {{ actionError }}
      </Message>

      <Message v-if="quote.is_historical_stub" severity="info" :closable="false">
        Historical stub created during legacy import to anchor prior-term endorsement transactions.
        Coverage details, policy changes, renewals, cancellations, and document generation do not
        apply.
      </Message>

      <Message
        v-if="canConvertToGarageAuto && !quote.is_historical_stub"
        severity="info"
        :closable="false"
      >
        <div class="flex flex-wrap items-center justify-between gap-3">
          <span>
            The <strong>{{ quote.line_of_business_name }}</strong> line of business is configured
            for the <strong>Garage Auto (OAF 4)</strong> coverage form, while this saved policy
            still uses the Commercial contract format.
          </span>
          <Button
            v-if="auth.isAdmin"
            label="Switch to Garage Auto Form"
            icon="pi pi-arrow-right-arrow-left"
            size="small"
            :loading="converting"
            @click="switchToGarageAutoForm"
          />
        </div>
      </Message>

      <Tabs v-model:value="activeTab">
        <TabList class="overflow-x-auto">
          <Tab value="policy-information">Policy Information</Tab>
          <template v-if="!quote.is_historical_stub">
            <Tab v-if="commercialContract && commercialSnapshot" value="customer-information">
              Customer Information
            </Tab>
            <template v-if="commercialContract">
              <Tab value="operations">Operations</Tab>
              <Tab value="location-information">Location Information</Tab>
              <Tab value="location-coverage">Location Coverage</Tab>
              <Tab value="non-location-coverages">Non-Location Coverages</Tab>
              <Tab value="liability">Liability</Tab>
            </template>
            <Tab v-else-if="bundle?.contract_data" value="coverage">Coverage</Tab>
            <Tab v-if="commercialContract && canReadDocuments" value="certificates">
              Certificates (COIs)
            </Tab>
            <Tab v-if="canReadDocuments" value="documents">Documents</Tab>
          </template>
        </TabList>
        <TabPanels>
          <TabPanel value="policy-information" class="pt-4">
            <RewritePolicyInformationSnapshot
              v-if="snapshot"
              :snapshot="snapshot"
              :current-policy-number="quote.policy_number"
              :show-missing-address-warning="!quote.is_historical_stub"
            />
            <Message v-else severity="error" :closable="false">
              The issued policy information snapshot is missing. Current quote data is not
              substituted.
            </Message>
            <RewriteCommercialBrokerDeclaration
              v-if="commercialContract"
              :model-value="commercialContract.broker_declaration"
              :broker="commercialSnapshot?.document_details?.broker_information ?? quote.broker_information"
              readonly
              class="mt-4"
            />
          </TabPanel>
          <TabPanel
            v-if="commercialContract && commercialSnapshot"
            value="customer-information"
            class="pt-4"
          >
            <RewriteCommercialCustomerInformation
              :model-value="commercialContract"
              :named-insured-names="
                commercialSnapshot.named_insureds.map(
                  (row) =>
                    row.company_name || [row.first_name, row.last_name].filter(Boolean).join(' '),
                )
              "
              readonly
            />
          </TabPanel>
          <TabPanel v-if="commercialContract" value="operations" class="pt-4">
            <RewriteCommercialOperations :model-value="commercialContract" readonly />
          </TabPanel>
          <TabPanel v-if="commercialContract" value="location-information" class="pt-4">
            <RewriteCommercialLocations
              :model-value="commercialContract"
              v-model:selection="selectedLocation"
              mode="information"
              readonly
            />
          </TabPanel>
          <TabPanel v-if="commercialContract" value="location-coverage" class="pt-4">
            <RewriteCommercialLocations
              :model-value="commercialContract"
              v-model:selection="selectedLocation"
              mode="coverage"
              readonly
            />
          </TabPanel>
          <TabPanel v-if="commercialContract" value="non-location-coverages" class="pt-4">
            <RewriteCommercialNonLocationCoverages :model-value="commercialContract" readonly />
          </TabPanel>
          <TabPanel v-if="commercialContract" value="liability" class="pt-4">
            <RewriteCommercialLiability :model-value="commercialContract" readonly />
          </TabPanel>
          <TabPanel v-if="bundle?.contract_data" value="coverage" class="pt-4">
            <PolicyRewriteCoverageFormEditor
              :form="bundle.form"
              :model-value="bundle.contract_data"
              :source-context="bundle.source_context"
              readonly
            />
          </TabPanel>
          <TabPanel v-if="commercialContract && canReadDocuments" value="certificates" class="pt-4">
            <RewritePolicyCertificatesPanel
              v-if="activeTab === 'certificates'"
              :refresh-key="documentsRefresh"
              :customer-code="customerCode"
              :quote-id="quote.id"
              :quote-version="quote.version"
              :policy-number="quote.policy_number"
              :policy-start-date="quote.start_date"
              :policy-expiry-date="quote.expiry_date"
              :policy-status="quote.recorded_status ?? quote.status"
              @changed="documentsRefresh++"
            />
          </TabPanel>
          <TabPanel v-if="canReadDocuments" value="documents" class="pt-4">
            <RewritePolicyDocumentsPanel
              v-if="activeTab === 'documents'"
              :refresh-key="documentsRefresh"
              :customer-code="customerCode"
              :quote-id="quote.id"
              :contract-type="commercialContract ? 'commercial' : 'form'"
              :line-of-business-id="quote.line_of_business_id"
              :form-id="bundle?.contract_data?.form_id ?? null"
              :form-version="bundle?.contract_data?.form_version ?? null"
            />
          </TabPanel>
        </TabPanels>
      </Tabs>
    </template>
  </div>
</template>

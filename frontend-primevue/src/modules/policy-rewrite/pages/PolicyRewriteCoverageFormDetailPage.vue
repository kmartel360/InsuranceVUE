<script setup lang="ts">
import { computed, onActivated, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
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
import RewritePolicyInformationSnapshot from "../components/RewritePolicyInformationSnapshot.vue";
import RewritePolicyDocumentsPanel from "../components/RewritePolicyDocumentsPanel.vue";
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
const activeTab = ref("policy-information");
const documentsRefresh = ref(0);
const selectedLocation = ref<string | null>(null);
const loading = ref(true);
const converting = ref(false);
const error = ref("");
const canConvertToGarageAuto = computed(
  () =>
    Boolean(props.commercial) &&
    quote.value?.contract_type === "commercial" &&
    quote.value?.coverage_type === "garage_auto",
);
const pageKey = window.location.pathname;
const snapshot = computed(
  () =>
    commercialSnapshot.value ??
    revisions.value?.revisions.find(
      (revision) =>
        revision.revision_type === "change_issue" && revision.change_status === "issued",
    )?.contract_snapshot ??
    revisions.value?.revisions.find((revision) => revision.revision_type === "issue")
      ?.contract_snapshot ??
    null,
);

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const id = Number(props.quoteId);
    if (!Number.isSafeInteger(id) || id < 1) throw new Error("This policy link is invalid.");
    const loadedQuote = await policyRewriteApi.getQuote<Record<string, unknown>>(
      props.customerCode,
      id,
    );
    if (loadedQuote.contract_type !== (props.commercial ? "commercial" : "form")) {
      throw new Error("This policy is not supported by this viewer.");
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
      if (!isCommercialContract(current.latest_contract.contract_data))
        throw new Error("The current commercial contract is unavailable.");
      commercialSnapshot.value = current.latest_contract;
    } else {
      const [formBundle, loadedRevisions] = await Promise.all([
        policyRewriteApi.getQuoteCoverageForm(id),
        policyRewriteApi.getRevisions<PolicyRewriteFormContract>(props.customerCode, id),
      ]);
      bundle.value = formBundle;
      revisions.value = loadedRevisions;
    }
    tabs.setTitle(pageKey, `Commercial Policy · ${loadedQuote.policy_number ?? loadedQuote.id}`);
  } catch (cause) {
    const response = cause as { response?: { data?: { message?: string } } };
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "The policy could not be loaded.");
  } finally {
    loading.value = false;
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
  error.value = "";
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
    error.value =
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
      <header class="im-panel flex flex-wrap items-center justify-between gap-3 px-4 py-3.5">
        <div class="flex items-center gap-2.5">
          <Button
            icon="pi pi-arrow-left"
            aria-label="Back to account policies"
            text
            severity="secondary"
            size="small"
            @click="back"
          />
          <div>
            <h2 class="text-xl font-semibold tracking-tight tabular-nums text-surface-900 m-0">
              {{ quote.policy_number || `Policy ${quote.id}` }}
            </h2>
            <p class="text-xs text-surface-500 m-0 mt-0.5">
              {{ quote.line_of_business_name }} · {{ quote.insurance_company_name }}
            </p>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <Tag
            :severity="quote.is_historical_stub ? 'secondary' : 'success'"
            :value="quote.is_historical_stub ? 'Historical stub' : 'Issued'"
          />
          <Button
            v-if="!quote.is_historical_stub"
            label="Policy changes"
            icon="pi pi-file-edit"
            severity="secondary"
            size="small"
            @click="openChanges"
          />
          <RewritePolicyRenewButton
            v-if="quote.status === 'issued' && !quote.is_historical_stub"
            :customer-code="customerCode"
            :quote-id="quote.id"
            :policy="quote"
            @saved="load"
          />
          <Button
            v-if="auth.isAdmin && !quote.is_historical_stub"
            label="Edit assets"
            icon="pi pi-pencil"
            severity="secondary"
            size="small"
            @click="openAssets"
          />
          <RewriteDocumentActions
            v-if="!quote.is_historical_stub"
            :customer-code="customerCode"
            :quote-id="quote.id"
            :context="documentContextForQuote(quote)"
            initial-source-key="quote"
            commercial-liability-cert
            @generated="documentsRefresh++"
          />
          <RewritePolicyServicing
            v-if="!quote.is_historical_stub"
            :customer-code="customerCode"
            :quote-id="quote.id"
            :version="quote.version"
            @saved="load"
          />
        </div>
      </header>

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
            <Tab v-if="commercial" value="customer-information">Customer Information</Tab>
            <template v-if="commercial">
              <Tab value="operations">Operations</Tab>
              <Tab value="location-information">Location Information</Tab>
              <Tab value="location-coverage">Location Coverage</Tab>
              <Tab value="non-location-coverages">Non-Location Coverages</Tab>
              <Tab value="liability">Liability</Tab>
            </template>
            <Tab v-else value="coverage">Coverage</Tab>
            <Tab value="documents">Documents</Tab>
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
              :broker="quote.broker_information"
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
          <TabPanel value="documents" class="pt-4">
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

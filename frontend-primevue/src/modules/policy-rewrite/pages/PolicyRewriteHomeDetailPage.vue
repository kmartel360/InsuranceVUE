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
  type PolicyRewriteQuote,
  type PolicyRewriteRevisionDetail,
} from "@/services/policyRewriteApi";
import { useTabStore } from "@/stores/tabs";
import { useAuthStore } from "@/stores/auth";
import { currentIssuedRevision } from "../services/policyPresentation";
import RewritePolicyInformationSnapshot from "../components/RewritePolicyInformationSnapshot.vue";
import RewriteHomeContractSnapshot from "../components/RewriteHomeContractSnapshot.vue";
import RewritePolicyDocumentsPanel from "../components/RewritePolicyDocumentsPanel.vue";
import RewriteDocumentActions from "../components/RewriteDocumentActions.vue";
import RewritePolicyServicing from "../components/RewritePolicyServicing.vue";
import RewritePolicyRenewButton from "../components/RewritePolicyRenewButton.vue";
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
  quote.value?.status === "issued"
    ? "Issued"
    : quote.value?.status === "withdrawn"
      ? "Withdrawn"
      : "Quote",
);

async function load() {
  loading.value = true;
  error.value = "";
  quote.value = null;
  revisions.value = null;
  try {
    const id = Number(props.quoteId);
    if (!Number.isSafeInteger(id) || id < 1) throw new Error("This Home policy link is invalid.");
    const [loadedQuote, loadedRevisions] = await Promise.all([
      policyRewriteApi.getQuote<RewriteHomeContract>(props.customerCode, id),
      policyRewriteApi.getRevisions<RewriteHomeContract>(props.customerCode, id),
    ]);
    if (loadedQuote.coverage_type !== "home")
      throw new Error("This quote does not use a Home contract.");
    const saved =
      loadedQuote.status === "issued"
        ? currentIssuedRevision(loadedRevisions.revisions)?.contract_snapshot
        : loadedQuote;
    if (saved) normalizeRewriteHomeContract(saved.contract_data);
    quote.value = loadedQuote;
    revisions.value = loadedRevisions;
    tabs.setTitle(
      router.currentRoute.value.fullPath,
      `${loadedQuote.policy_number || `Home quote ${id}`} · Contract`,
    );
  } catch (cause: unknown) {
    const response = cause as { response?: { data?: { message?: string } } };
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not load the saved Home contract.");
  } finally {
    loading.value = false;
  }
}

function backToPolicies() {
  return router.push(`/accounts/${encodeURIComponent(props.customerCode)}?tab=policies`);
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
  <div class="space-y-5">
    <div v-if="loading" class="space-y-4" role="status" aria-label="Loading Home contract">
      <Skeleton height="3rem" />
      <Skeleton height="18rem" />
    </div>
    <div v-else-if="error" class="space-y-4">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <div class="flex flex-wrap gap-2">
        <Button label="Back to policies" severity="secondary" @click="backToPolicies" />
        <Button label="Retry" icon="pi pi-refresh" severity="secondary" @click="load" />
      </div>
    </div>
    <template v-else-if="quote">
      <header class="flex flex-wrap items-start justify-between gap-3">
        <div class="flex items-start gap-3">
          <Button
            icon="pi pi-arrow-left"
            aria-label="Back to account policies"
            text
            rounded
            severity="secondary"
            size="small"
            @click="backToPolicies"
          />
          <div>
            <h2 class="m-0 text-2xl font-bold text-surface-900">
              {{ quote.policy_number || `Home quote ${quote.id}` }}
            </h2>
            <p class="m-0 mt-0.5 text-sm text-surface-500">
              {{ quote.line_of_business_name }} ·
              {{
                contract
                  ? `${contract.locations.length} insured location${contract.locations.length === 1 ? "" : "s"}`
                  : "Home"
              }}
            </p>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <Tag
            :value="statusLabel"
            :severity="quote.status === 'issued' ? 'success' : 'secondary'"
          />
          <Button
            v-if="auth.isAdmin && quote.status === 'issued' && snapshot"
            label="Edit assets"
            icon="pi pi-pencil"
            severity="secondary"
            @click="
              router.push({
                name: 'policy-rewrite-home-assets',
                params: { customerCode, quoteId },
              })
            "
          />
          <RewritePolicyRenewButton
            v-if="quote.status === 'issued'"
            :customer-code="customerCode"
            :quote-id="quote.id"
            :policy="quote"
            @saved="load"
          />
          <RewriteDocumentActions
            :customer-code="customerCode"
            :quote-id="quote.id"
            :context="documentContextForQuote(quote)"
            :initial-source-key="
              quote.status === 'issued' && issuedRevision ? `revision:${issuedRevision.id}` : 'quote'
            "
            quote-proposal
            @generated="documentsRefresh++"
          />
          <RewritePolicyServicing
            v-if="quote.status === 'issued'"
            :customer-code="customerCode"
            :quote-id="quote.id"
            :version="quote.version"
            @saved="load"
          />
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
      <template v-if="snapshot">
        <Tabs v-model:value="activeTab">
          <TabList class="overflow-x-auto">
            <Tab value="policy-information">Policy Information</Tab>
            <Tab v-if="contract" value="property"
              >Property &amp; Coverages ({{ contract.locations.length }})</Tab
            >
            <Tab v-if="quote.status === 'issued'" value="documents">Documents</Tab>
          </TabList>
          <TabPanels>
            <TabPanel value="policy-information" class="pt-4">
              <RewritePolicyInformationSnapshot
                :snapshot="snapshot"
                :current-policy-number="quote.policy_number"
                show-missing-address-warning
              />
            </TabPanel>
            <TabPanel v-if="contract" value="property" class="pt-4">
              <RewriteHomeContractSnapshot :contract="contract" />
            </TabPanel>
            <TabPanel v-if="quote.status === 'issued'" value="documents" class="pt-4">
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
  </div>
</template>

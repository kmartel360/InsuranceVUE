<script setup lang="ts">
import { onActivated, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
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
  type RewriteContractSnapshot,
} from "@/services/policyRewriteApi";
import { isCommercialContract, type RewriteCommercialContract } from "@/services/policyRewriteApi";
import RewriteCommercialBrokerDeclaration from "../components/RewriteCommercialBrokerDeclaration.vue";
import RewriteCommercialCustomerInformation from "../components/RewriteCommercialCustomerInformation.vue";
import RewriteCommercialOperations from "../components/RewriteCommercialOperations.vue";
import RewriteCommercialNonLocationCoverages from "../components/RewriteCommercialNonLocationCoverages.vue";
import RewriteCommercialLiability from "../components/RewriteCommercialLiability.vue";
import RewriteCommercialLocations from "../components/RewriteCommercialLocations.vue";
import { useAuthStore } from "@/stores/auth";
import PolicyRewriteCoverageFormEditor from "../components/PolicyRewriteCoverageFormEditor.vue";
import RewritePolicyInformationSnapshot from "../components/RewritePolicyInformationSnapshot.vue";

const props = defineProps<{ customerCode: string; quoteId: string; commercial?: boolean }>();
const router = useRouter();
const auth = useAuthStore();
const quote = ref<PolicyRewriteQuote<Record<string, unknown>> | null>(null);
const bundle = ref<PolicyRewriteFormBundle | null>(null);
const contract = ref<PolicyRewriteFormContract | null>(null);
const commercialContract = ref<RewriteCommercialContract | null>(null);
const commercialSnapshot = ref<RewriteContractSnapshot<RewriteCommercialContract> | null>(null);
const activeTab = ref("policy-information");
const selectedLocation = ref<string | null>(null);
const namedInsuredNames = ref<string[]>([]);
const loading = ref(true);
const saving = ref(false);
const error = ref("");
const conflict = ref(false);
let completed = false;
let loadSeq = 0;

async function load() {
  const seq = ++loadSeq;
  completed = false;
  loading.value = true;
  error.value = "";
  conflict.value = false;
  quote.value = null;
  bundle.value = null;
  contract.value = null;
  commercialContract.value = null;
  commercialSnapshot.value = null;
  activeTab.value = "policy-information";
  selectedLocation.value = null;
  namedInsuredNames.value = [];
  try {
    if (!auth.isAdmin)
      throw new Error("Administrator access is required to correct policy assets.");
    const id = Number(props.quoteId);
    if (!Number.isSafeInteger(id) || id < 1) throw new Error("This policy link is invalid.");
    const loadedQuote = await policyRewriteApi.getQuote<Record<string, unknown>>(
      props.customerCode,
      id,
    );
    if (seq !== loadSeq) return;
    if (
      loadedQuote.contract_type !== (props.commercial ? "commercial" : "form") ||
      loadedQuote.status !== "issued"
    ) {
      throw new Error("Only issued policies supported by this editor can be corrected here.");
    }
    if (loadedQuote.is_historical_stub) {
      throw new Error("Historical stub terms are read-only and cannot have assets edited.");
    }
    quote.value = loadedQuote;
    if (props.commercial) {
      const current = await policyRewriteApi.listChanges<RewriteCommercialContract>(
        props.customerCode,
        id,
      );
      if (seq !== loadSeq) return;
      if (current.version !== loadedQuote.version)
        throw new Error("The policy changed while loading. Reload before correcting assets.");
      if (!isCommercialContract(current.latest_contract.contract_data))
        throw new Error("The current commercial contract is unavailable.");
      commercialContract.value = current.latest_contract.contract_data;
      commercialSnapshot.value = current.latest_contract;
      namedInsuredNames.value = current.latest_contract.named_insureds.map(
        (row) => row.company_name || [row.first_name, row.last_name].filter(Boolean).join(" "),
      );
    } else {
      const formBundle = await policyRewriteApi.getQuoteCoverageForm(id);
      if (seq !== loadSeq) return;
      if (!formBundle.contract_data || formBundle.quote_version == null) {
        throw new Error("The current issued contract snapshot is unavailable.");
      }
      if (formBundle.quote_version !== loadedQuote.version) {
        throw new Error("The policy changed while loading. Reload before correcting assets.");
      }
      bundle.value = formBundle;
      contract.value = formBundle.contract_data;
    }
  } catch (cause) {
    if (seq !== loadSeq) return;
    const response = cause as { response?: { status?: number; data?: { message?: string } } };
    conflict.value = response.response?.status === 409;
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "The policy assets could not be loaded.");
  } finally {
    if (seq === loadSeq) loading.value = false;
  }
}
async function save() {
  const data = commercialContract.value ?? contract.value;
  if (!quote.value || !data) return;
  saving.value = true;
  error.value = "";
  conflict.value = false;
  try {
    await policyRewriteApi.correctAssets(props.customerCode, quote.value.id, {
      version: quote.value.version,
      contract_data: data,
    });
    completed = true;
    await router.replace({
      name: props.commercial ? "policy-rewrite-commercial-detail" : "policy-rewrite-form-detail",
      params: { customerCode: props.customerCode, quoteId: props.quoteId },
    });
  } catch (cause) {
    const response = cause as { response?: { status?: number; data?: { message?: string } } };
    conflict.value = response.response?.status === 409;
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "The policy assets could not be saved.");
  } finally {
    saving.value = false;
  }
}
function cancel() {
  void router.push({
    name: props.commercial ? "policy-rewrite-commercial-detail" : "policy-rewrite-form-detail",
    params: { customerCode: props.customerCode, quoteId: props.quoteId },
  });
}
onMounted(() => void load());
onActivated(() => {
  if (completed) void load();
});
</script>

<template>
  <div class="space-y-4">
    <div v-if="loading" class="space-y-4" role="status" aria-label="Loading policy assets">
      <Skeleton height="3rem" border-radius="2px" />
      <Skeleton height="18rem" border-radius="2px" />
    </div>
    <div v-else-if="error && !bundle && !commercialContract" class="space-y-3">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <div class="flex flex-wrap gap-2">
        <Button label="Back to policy" severity="secondary" size="small" @click="cancel" />
        <Button
          label="Retry"
          icon="pi pi-refresh"
          severity="secondary"
          size="small"
          @click="load"
        />
      </div>
    </div>
    <template v-else-if="quote && (commercialContract || (bundle && contract))">
      <header class="im-panel flex flex-wrap items-center justify-between gap-3 px-4 py-3.5">
        <div>
          <h2 class="text-xl font-semibold tracking-tight text-surface-900 m-0">
            Correct policy assets
          </h2>
          <p class="text-xs tabular-nums text-surface-500 m-0 mt-0.5">
            {{ quote.policy_number || `Policy ${quote.id}` }} · {{ quote.line_of_business_name }}
          </p>
        </div>
        <Button
          label="Back to policy"
          icon="pi pi-arrow-left"
          severity="secondary"
          text
          size="small"
          @click="cancel"
        />
      </header>

      <Message severity="info" :closable="false">
        This is an audited correction to the current contract record. It does not create a policy
        change or alter premium, commission, or financial transactions.
      </Message>
      <Message v-if="error" severity="error" :closable="false">
        {{ error }}
        <Button
          v-if="conflict"
          label="Reload current assets"
          icon="pi pi-refresh"
          text
          size="small"
          @click="load"
        />
      </Message>

      <Tabs v-if="commercialContract" v-model:value="activeTab">
        <TabList class="overflow-x-auto">
          <Tab value="policy-information">Policy Information</Tab>
          <Tab value="customer-information">Customer Information</Tab>
          <Tab value="operations">Operations</Tab>
          <Tab value="location-information">Location Information</Tab>
          <Tab value="location-coverage">Location Coverage</Tab>
          <Tab value="non-location-coverages">Non-Location Coverages</Tab>
          <Tab value="liability">Liability</Tab>
        </TabList>
        <TabPanels>
          <TabPanel value="policy-information" class="pt-4">
            <RewritePolicyInformationSnapshot
              v-if="commercialSnapshot"
              :snapshot="commercialSnapshot"
              show-missing-address-warning
            />
            <RewriteCommercialBrokerDeclaration
              v-model="commercialContract.broker_declaration"
              :broker="quote.broker_information"
              :readonly="saving || conflict"
              class="mt-4"
            />
          </TabPanel>
          <TabPanel value="customer-information" class="pt-4">
            <RewriteCommercialCustomerInformation
              v-model="commercialContract"
              :named-insured-names="namedInsuredNames"
              :readonly="saving || conflict"
            />
          </TabPanel>
          <TabPanel value="operations" class="pt-4">
            <RewriteCommercialOperations
              v-model="commercialContract"
              :readonly="saving || conflict"
            />
          </TabPanel>
          <TabPanel value="location-information" class="pt-4">
            <RewriteCommercialLocations
              v-model="commercialContract"
              v-model:selection="selectedLocation"
              mode="information"
              :readonly="saving || conflict"
            />
          </TabPanel>
          <TabPanel value="location-coverage" class="pt-4">
            <RewriteCommercialLocations
              v-model="commercialContract"
              v-model:selection="selectedLocation"
              mode="coverage"
              :readonly="saving || conflict"
            />
          </TabPanel>
          <TabPanel value="non-location-coverages" class="pt-4">
            <RewriteCommercialNonLocationCoverages
              v-model="commercialContract"
              :readonly="saving || conflict"
            />
          </TabPanel>
          <TabPanel value="liability" class="pt-4">
            <RewriteCommercialLiability
              v-model="commercialContract"
              :readonly="saving || conflict"
            />
          </TabPanel>
        </TabPanels>
      </Tabs>
      <PolicyRewriteCoverageFormEditor
        v-else-if="bundle && contract"
        v-model="contract"
        :form="bundle.form"
        :source-context="bundle.source_context"
        :readonly="saving || conflict"
      />

      <div class="im-panel flex flex-wrap justify-end gap-2 px-4 py-3">
        <Button
          label="Cancel"
          severity="secondary"
          size="small"
          :disabled="saving"
          @click="cancel"
        />
        <Button
          label="Save correction"
          icon="pi pi-check"
          size="small"
          :loading="saving"
          :disabled="saving || conflict"
          @click="save"
        />
      </div>
    </template>
  </div>
</template>

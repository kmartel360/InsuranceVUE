<script setup lang="ts">
import { computed, onActivated, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Textarea from "primevue/textarea";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import { useConfirm } from "primevue/useconfirm";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import {
  defaultRewritePolicyInformation,
  policyRewriteApi,
  type PolicyRewriteAgreementOption,
  type PolicyRewriteFormBundle,
  type PolicyRewriteFormContract,
  type PolicyRewriteQuote,
  type PolicyRewriteQuoteOptions,
  type RewritePolicyInformationDraft,
  rewritePolicyInformationFromDraft,
  defaultCommercialContract,
  isCommercialContract,
  type RewriteCommercialContract,
} from "@/services/policyRewriteApi";
import { useTabStore } from "@/stores/tabs";
import PolicyRewriteCoverageFormEditor from "../components/PolicyRewriteCoverageFormEditor.vue";
import RewritePolicyInformationPanel from "../components/RewritePolicyInformationPanel.vue";
import RewriteCommercialBrokerDeclaration from "../components/RewriteCommercialBrokerDeclaration.vue";
import RewriteCommercialCustomerInformation from "../components/RewriteCommercialCustomerInformation.vue";
import RewriteCommercialNonLocationCoverages from "../components/RewriteCommercialNonLocationCoverages.vue";
import RewriteCommercialLiability from "../components/RewriteCommercialLiability.vue";
import RewriteCommercialLocations from "../components/RewriteCommercialLocations.vue";
import RewriteCommercialOperations from "../components/RewriteCommercialOperations.vue";
import RewriteDocumentActions from "../components/RewriteDocumentActions.vue";

const props = defineProps<{ customerCode: string; quoteId?: string; commercial?: boolean }>();
const route = useRoute();
const router = useRouter();
const tabs = useTabStore();
const confirm = useConfirm();
const pageKey = route.fullPath;
const requestedReturn = typeof route.query.returnTo === "string" ? route.query.returnTo : "";
const resolvedReturn = requestedReturn.startsWith("/accounts/")
  ? router.resolve(requestedReturn)
  : null;
const returnTo =
  resolvedReturn?.name === "account-detail" && resolvedReturn.params.id === props.customerCode
    ? requestedReturn
    : `/accounts/${encodeURIComponent(props.customerCode)}?tab=quotes`;

const account = ref<Account | null>(null);
const members = ref<AccountMember[]>([]);
type QuoteContract = PolicyRewriteFormContract | RewriteCommercialContract;
const quote = ref<PolicyRewriteQuote<QuoteContract> | null>(null);
const documentContext = computed(() => {
  const saved = quote.value;
  if (!saved) return null;
  return {
    lineOfBusinessId: saved.line_of_business_id,
    ...(isCommercialContract(saved.contract_data)
      ? { contractType: "commercial" as const }
      : {
          contractType: "form" as const,
          formId: saved.contract_data.form_id,
          formVersion: saved.contract_data.form_version,
        }),
  };
});
const options = ref<PolicyRewriteQuoteOptions | null>(null);
const bundle = ref<PolicyRewriteFormBundle | null>(null);
const contract = ref<PolicyRewriteFormContract | null>(null);
const commercialContract = ref<RewriteCommercialContract>(defaultCommercialContract());
const namedInsuredNames = computed(() =>
  policyInformationDraft.value.named_insured_ids.map((id) => {
    const member = members.value.find((row) => row.id === id);
    return (
      member?.company_name ||
      [member?.first_name, member?.last_name].filter(Boolean).join(" ") ||
      `Member ${id}`
    );
  }),
);
const broker = computed(() => quote.value?.broker_information ?? options.value?.broker_information);
const lineOfBusinessId = ref<number | null>(null);
const agreementId = ref<number | null>(null);
const activeTab = ref("policy-information");
const selectedLocation = ref<string | null>(null);
const policyInformationDraft = ref<RewritePolicyInformationDraft>({
  ...defaultRewritePolicyInformation(),
  policy_number: "",
  insurance_company_id: null,
  start_date: null,
  expiry_date: null,
  premium: null,
  named_insured_ids: [],
});
const notes = ref("");
const loading = ref(true);
const saving = ref(false);
const converting = ref(false);
const error = ref("");
const formError = ref("");
const canConvertToGarageAuto = computed(
  () =>
    Boolean(props.commercial) &&
    quote.value?.status === "quote" &&
    quote.value?.contract_type === "commercial" &&
    quote.value?.coverage_type === "garage_auto",
);
let completed = false;
let formRequest = 0;

const agreements = computed(() => options.value?.agreements ?? []);
const selectedAgreement = computed<PolicyRewriteAgreementOption | null>(
  () => agreementOptions.value.find((item) => item.id === agreementId.value) ?? null,
);
const lineOptions = computed(() => options.value?.lines_of_business ?? []);
const companyChoices = computed(() => {
  const choices = new Map<number, string>();
  for (const agreement of agreements.value) {
    if (
      agreement.line_of_business_id === lineOfBusinessId.value &&
      agreement.insurance_company_id &&
      agreement.insurance_company_name
    ) {
      choices.set(agreement.insurance_company_id, agreement.insurance_company_name);
    }
  }
  if (
    quote.value &&
    quote.value.line_of_business_id === lineOfBusinessId.value &&
    !choices.has(quote.value.insurance_company_id)
  ) {
    choices.set(quote.value.insurance_company_id, quote.value.insurance_company_name);
  }
  const selectedCompanyId = policyInformationDraft.value.insurance_company_id;
  if (selectedCompanyId && !choices.has(selectedCompanyId)) {
    choices.set(selectedCompanyId, `Insurer ${selectedCompanyId}`);
  }
  return [...choices].map(([id, name]) => ({ id, name }));
});
const agreementOptions = computed(() =>
  agreements.value
    .filter(
      (agreement) =>
        agreement.line_of_business_id === lineOfBusinessId.value &&
        agreement.insurance_company_id === policyInformationDraft.value.insurance_company_id,
    )
    .map((agreement) => ({
      ...agreement,
      disabled: !agreement.eligible,
      display: `${agreement.label ?? "Agreement"} · ${(agreement.commission_rate * 100).toFixed(2)}%${agreement.eligible ? "" : " · unavailable"}`,
    })),
);
const renewalIdentity = computed(() => Boolean(quote.value?.renewal_of_id));

function dateToIso(value: Date | null) {
  if (!value || Number.isNaN(value.getTime())) return "";
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}
function isoToDate(value: string) {
  const [year, month, day] = value.split("-").map(Number);
  return new Date(year, month - 1, day);
}
function today() {
  const now = new Date();
  return new Date(now.getFullYear(), now.getMonth(), now.getDate());
}
function oneYearAfter(date: Date) {
  const result = new Date(date);
  result.setFullYear(result.getFullYear() + 1);
  return result;
}
function emptyContract(form: PolicyRewriteFormBundle["form"]): PolicyRewriteFormContract {
  return {
    schema_version: 1,
    form_id: form.id,
    form_version: form.version,
    policy_answers: {},
    policy_specialty_pages: [],
    locations: [
      {
        location_id: crypto.randomUUID(),
        address: {
          address1: null,
          address2: null,
          city: null,
          province: null,
          postal_code: null,
        },
        answers: {},
        specialty_pages: [],
      },
    ],
  };
}
let optionsRequest = 0;
let loadSeq = 0;
async function loadOptions(forDate: Date) {
  const req = ++optionsRequest;
  const loaded = await policyRewriteApi.quoteOptions(
    props.customerCode,
    dateToIso(forDate),
    props.commercial ? "commercial" : "form",
  );
  if (req !== optionsRequest) return;
  options.value = loaded;
  formError.value = "";
}
async function loadRenewalAgreements(renewal: PolicyRewriteQuote<QuoteContract>) {
  if (!renewal.renewal_of_id) return;
  const renewalOptions = await policyRewriteApi.renewalOptions(
    props.customerCode,
    renewal.renewal_of_id,
  );
  const currentOptions = options.value;
  if (!currentOptions) throw new Error("Quote options are unavailable for this renewal.");
  const agreements = renewalOptions.agreements.map((item) => {
    if (item.eligible && !item.commission_basis) {
      throw new Error(`Renewal agreement ${item.id} did not include its commission basis.`);
    }
    return {
      id: item.id,
      insurance_company_id: renewal.insurance_company_id,
      insurance_company_name: renewal.insurance_company_name,
      line_of_business_id: renewal.line_of_business_id,
      line_of_business_name: renewal.line_of_business_name,
      label: item.commission_basis?.company.label ?? null,
      commission_rate: item.commission_basis ? Number(item.commission_basis.company.rate) : 0,
      eligible: item.eligible,
      eligibility_error: item.eligibility_error ?? null,
    };
  });
  options.value = { ...currentOptions, agreements };
}
async function loadLineForm(lineId: number) {
  const request = ++formRequest;
  bundle.value = null;
  contract.value = null;
  formError.value = "";
  try {
    const loaded = await policyRewriteApi.getLineCoverageForm(props.customerCode, lineId);
    if (request !== formRequest) return;
    bundle.value = loaded;
    contract.value = loaded.contract_data ?? emptyContract(loaded.form);
  } catch (cause) {
    if (request !== formRequest) return;
    const response = cause as { response?: { data?: { message?: string } } };
    formError.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "The assigned form could not be loaded.");
  }
}
function formHasAnswers(value: PolicyRewriteFormContract | null) {
  if (!value) return false;
  return (
    Object.keys(value.policy_answers).length > 0 ||
    value.policy_specialty_pages.length > 0 ||
    value.locations.some(
      (location) =>
        Object.keys(location.answers).length > 0 ||
        location.specialty_pages.length > 0 ||
        Object.values(location.address).some((part) => Boolean(part?.trim())),
    )
  );
}
async function applyLineChange(id: number | null) {
  lineOfBusinessId.value = id;
  agreementId.value = null;
  policyInformationDraft.value.insurance_company_id = null;
  activeTab.value = "policy-information";
  if (id == null) {
    formRequest += 1;
    bundle.value = null;
    contract.value = null;
    return;
  }
  if (props.commercial) return;
  await loadLineForm(id);
}
function lineChanged(id: number | null) {
  if (id === lineOfBusinessId.value || quote.value) return;
  if (props.commercial || !formHasAnswers(contract.value)) {
    void applyLineChange(id);
    return;
  }
  confirm.require({
    header: "Change line of business?",
    message: "Changing the line loads a different form and discards the answers entered here.",
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Change line",
    rejectLabel: "Keep current form",
    accept: () => void applyLineChange(id),
  });
}
function updatePolicyInformation(value: RewritePolicyInformationDraft) {
  const previousCompanyId = policyInformationDraft.value.insurance_company_id;
  const startDateChanged = value.start_date !== policyInformationDraft.value.start_date;
  const companyChanged = value.insurance_company_id !== previousCompanyId;
  if (
    startDateChanged &&
    value.start_date &&
    value.expiry_date &&
    isoToDate(value.expiry_date) <= isoToDate(value.start_date)
  ) {
    value.expiry_date = dateToIso(oneYearAfter(isoToDate(value.start_date)));
  }
  policyInformationDraft.value = value;
  if (
    companyChanged &&
    selectedAgreement.value?.insurance_company_id !== value.insurance_company_id
  ) {
    agreementId.value = null;
  }
  if (!startDateChanged) return;
  const start = value.start_date ? isoToDate(value.start_date) : null;
  if (!start || Number.isNaN(start.getTime())) return;
  void loadOptions(start).catch((cause) => {
    const response = cause as { response?: { data?: { message?: string } } };
    formError.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Quote options could not be refreshed.");
  });
}
async function load() {
  const seq = ++loadSeq;
  completed = false;
  loading.value = true;
  error.value = "";
  formError.value = "";
  activeTab.value = "policy-information";
  selectedLocation.value = null;
  try {
    const quoteId = props.quoteId == null ? null : Number(props.quoteId);
    if (quoteId != null && (!Number.isSafeInteger(quoteId) || quoteId < 1)) {
      throw new Error("This policy quote link is invalid.");
    }
    const [loadedAccount, loadedMembers] = await Promise.all([
      accountsApi.get(props.customerCode),
      membersApi.listForAccount(props.customerCode),
    ]);
    if (seq !== loadSeq) return;
    account.value = loadedAccount;
    members.value = loadedMembers;
    if (quoteId === null) {
      const start = today();
      policyInformationDraft.value = {
        ...defaultRewritePolicyInformation(),
        policy_number: "",
        insurance_company_id: null,
        start_date: dateToIso(start),
        expiry_date: dateToIso(oneYearAfter(start)),
        premium: null,
        named_insured_ids: [],
      };
      quote.value = null;
      commercialContract.value = defaultCommercialContract();
      notes.value = "";
      lineOfBusinessId.value = null;
      agreementId.value = null;
      await loadOptions(start);
      if (seq !== loadSeq) return;
      bundle.value = null;
      contract.value = null;
    } else {
      const loadedQuote = await policyRewriteApi.getQuote<QuoteContract>(
        props.customerCode,
        quoteId,
      );
      if (seq !== loadSeq) return;
      if (loadedQuote.contract_type !== (props.commercial ? "commercial" : "form")) {
        throw new Error("This quote is not supported by this editor.");
      }
      if (loadedQuote.status !== "quote") {
        throw new Error("Only unissued quotes can be edited.");
      }
      quote.value = loadedQuote;
      if (props.commercial) {
        if (!isCommercialContract(loadedQuote.contract_data))
          throw new Error("The commercial contract is invalid.");
        commercialContract.value = loadedQuote.contract_data;
      } else {
        const formBundle = await policyRewriteApi.getQuoteCoverageForm(quoteId);
        if (seq !== loadSeq) return;
        if (isCommercialContract(loadedQuote.contract_data))
          throw new Error("The builder-form contract is invalid.");
        bundle.value = formBundle;
        contract.value = formBundle.contract_data ?? loadedQuote.contract_data;
      }
      lineOfBusinessId.value = loadedQuote.line_of_business_id;
      agreementId.value = loadedQuote.commission_agreement_id;
      policyInformationDraft.value = {
        ...defaultRewritePolicyInformation(),
        ...loadedQuote.policy_information,
        policy_number: loadedQuote.policy_number ?? "",
        insurance_company_id: loadedQuote.insurance_company_id,
        start_date: loadedQuote.start_date,
        expiry_date: loadedQuote.expiry_date,
        premium: loadedQuote.premium,
        named_insured_ids: loadedQuote.named_insureds.map((row) => row.member_id),
      };
      notes.value = loadedQuote.notes ?? "";
      await loadOptions(isoToDate(loadedQuote.start_date));
      if (seq !== loadSeq) return;
      await loadRenewalAgreements(loadedQuote);
      if (seq !== loadSeq) return;
    }
    tabs.setTitle(
      pageKey,
      `${quote.value ? "Edit" : "New"} ${props.commercial ? "Commercial" : "Coverage Form"} Quote · ${loadedAccount.name}`,
    );
  } catch (cause) {
    if (seq !== loadSeq) return;
    const response = cause as { response?: { data?: { message?: string } } };
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not load the policy quote workspace.");
  } finally {
    if (seq === loadSeq) loading.value = false;
  }
}
function payload() {
  const selected = selectedAgreement.value;
  const dataContract = props.commercial ? commercialContract.value : contract.value;
  if (
    !selected?.eligible ||
    selected.insurance_company_id !== policyInformationDraft.value.insurance_company_id ||
    !lineOfBusinessId.value ||
    !dataContract
  ) {
    return null;
  }
  const draft = policyInformationDraft.value;
  return {
    insurance_company_id: selected.insurance_company_id,
    line_of_business_id: lineOfBusinessId.value,
    commission_agreement_id: selected.id,
    start_date: draft.start_date ?? "",
    expiry_date: draft.expiry_date ?? "",
    named_insured_ids: draft.named_insured_ids,
    contract_data: dataContract,
    ...(props.commercial ? { contract_type: "commercial" as const } : {}),
    policy_information: rewritePolicyInformationFromDraft(draft),
    policy_number: draft.policy_number.trim() || null,
    premium: draft.premium,
    notes: notes.value.trim() || null,
  };
}
async function save() {
  error.value = "";
  formError.value = "";
  const data = payload();
  if (!data) {
    formError.value = props.commercial
      ? "Choose a commercial line and an eligible insurer agreement."
      : "Choose a line, an eligible insurer agreement, and load its form.";
    return;
  }
  if (policyInformationDraft.value.named_insured_ids.length === 0) {
    formError.value = "Select at least one named insured.";
    return;
  }
  saving.value = true;
  try {
    if (quote.value) {
      await policyRewriteApi.updateQuote(props.customerCode, quote.value.id, {
        ...data,
        version: quote.value.version,
      });
    } else {
      await policyRewriteApi.createQuote(props.customerCode, data);
    }
    await returnToAccount();
  } catch (cause) {
    const response = cause as { response?: { data?: { message?: string } } };
    formError.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "The quote could not be saved.");
  } finally {
    saving.value = false;
  }
}
async function returnToAccount() {
  completed = true;
  await router.push(returnTo);
  tabs.close(pageKey);
}
async function switchToGarageAutoForm() {
  if (!quote.value || converting.value) return;
  converting.value = true;
  formError.value = "";
  try {
    await policyRewriteApi.convertContractType(props.customerCode, quote.value.id, {
      version: quote.value.version,
      target_contract_type: "garage_auto",
    });
    await router.replace({
      name: "policy-rewrite-garage-auto-quote-edit",
      params: { customerCode: props.customerCode, quoteId: String(quote.value.id) },
      query: route.query,
    });
  } catch (cause: unknown) {
    const response = cause as { response?: { data?: { message?: string } } };
    formError.value =
      response.response?.data?.message ??
      (cause instanceof Error
        ? cause.message
        : "Could not switch this quote to the Garage Auto form.");
  } finally {
    converting.value = false;
  }
}

onMounted(() => void load());
onActivated(() => {
  if (completed) void load();
});
</script>

<template>
  <div class="space-y-4">
    <div v-if="loading" class="space-y-4" role="status" aria-label="Loading commercial quote">
      <Skeleton height="3rem" border-radius="2px" />
      <Skeleton height="22rem" border-radius="2px" />
    </div>
    <div v-else-if="error" class="space-y-3">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <div class="flex flex-wrap gap-2">
        <Button label="Back to quotes" severity="secondary" size="small" @click="returnToAccount" />
        <Button
          label="Retry"
          icon="pi pi-refresh"
          severity="secondary"
          size="small"
          @click="load"
        />
      </div>
    </div>
    <template v-else-if="account">
      <header class="im-panel flex flex-wrap items-center justify-between gap-3 px-4 py-3.5">
        <div class="flex items-center gap-2.5">
          <Button
            icon="pi pi-arrow-left"
            aria-label="Back to account quotes"
            text
            severity="secondary"
            size="small"
            class="h-8! w-8! shrink-0"
            :disabled="saving"
            @click="returnToAccount"
          />
          <div>
            <h2 class="text-xl font-semibold tracking-tight text-surface-900 m-0">
              {{
                quote
                  ? commercial
                    ? "Edit Commercial Quote"
                    : "Edit Coverage Form Quote"
                  : commercial
                    ? "New Commercial Quote"
                    : "New Coverage Form Quote"
              }}
            </h2>
            <p class="text-xs text-surface-500 m-0 mt-0.5">
              {{ commercial ? "Commercial core" : "Coverage Builder Rewrite" }} · {{ account.name }}
            </p>
          </div>
        </div>
        <RewriteDocumentActions
          v-if="quote"
          :customer-code="customerCode"
          :quote-id="quote.id"
          :context="documentContext"
          initial-source-key="quote"
          menu-mode
          :commercial-liability-cert="Boolean(commercial)"
          :disabled="saving"
        />
      </header>

      <Message v-if="formError" severity="error" :closable="false">{{ formError }}</Message>
      <Message v-if="canConvertToGarageAuto" severity="info" :closable="false">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <span>
            This quote's line of business is configured for the
            <strong>Garage Auto (OAF 4)</strong> coverage form, while this draft still uses the
            Commercial contract format.
          </span>
          <Button
            label="Switch to Garage Auto Form"
            icon="pi pi-arrow-right-arrow-left"
            size="small"
            :loading="converting"
            :disabled="saving"
            @click="switchToGarageAutoForm"
          />
        </div>
      </Message>

      <Tabs v-model:value="activeTab">
        <TabList class="overflow-x-auto">
          <Tab value="policy-information">Policy Information</Tab>
          <Tab v-if="commercial" value="customer-information">Customer Information</Tab>
          <Tab v-if="commercial" value="operations">Operations</Tab>
          <Tab v-if="commercial" value="location-information">Location Information</Tab>
          <Tab v-if="commercial" value="location-coverage">Location Coverage</Tab>
          <Tab v-if="commercial" value="non-location-coverages">Non-Location Coverages</Tab>
          <Tab v-if="commercial" value="liability">Liability</Tab>
          <Tab v-if="bundle && contract" value="coverage">Coverage</Tab>
        </TabList>
        <TabPanels>
          <TabPanel value="policy-information" class="pt-4">
            <RewritePolicyInformationPanel
              :model-value="policyInformationDraft"
              :account="account"
              :members="members"
              :company-choices="companyChoices"
              :renewal-identity="renewalIdentity"
              :show-save="false"
              hide-risk-address
              @update:model-value="updatePolicyInformation"
            >
              <template #line>
                <div class="flex flex-col gap-1">
                  <label
                    for="rewrite-form-line"
                    class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1"
                    >Line of business</label
                  >
                  <Select
                    input-id="rewrite-form-line"
                    :model-value="lineOfBusinessId"
                    :options="lineOptions"
                    option-label="name"
                    option-value="id"
                    placeholder="Choose a line"
                    size="small"
                    :disabled="!!quote || saving"
                    class="w-full"
                    @update:model-value="lineChanged"
                  />
                </div>
              </template>
              <template #agreement>
                <div class="flex flex-col gap-1">
                  <label
                    for="rewrite-form-agreement"
                    class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1"
                    >Insurer agreement</label
                  >
                  <Select
                    input-id="rewrite-form-agreement"
                    v-model="agreementId"
                    :options="agreementOptions"
                    option-label="display"
                    option-value="id"
                    option-disabled="disabled"
                    placeholder="Choose an agreement"
                    size="small"
                    :disabled="
                      !policyInformationDraft.insurance_company_id || renewalIdentity || saving
                    "
                    class="w-full"
                  />
                  <small
                    v-if="selectedAgreement && !selectedAgreement.eligible"
                    class="text-red-600 dark:text-red-400"
                  >
                    {{ selectedAgreement.eligibility_error }}
                  </small>
                  <small
                    v-else-if="
                      policyInformationDraft.insurance_company_id &&
                      !agreementOptions.some((agreement) => agreement.eligible)
                    "
                    class="text-red-600 dark:text-red-400"
                  >
                    No eligible agreement is available for this insurer and effective date.
                  </small>
                </div>
              </template>
              <RewriteCommercialBrokerDeclaration
                v-if="commercial"
                v-model="commercialContract.broker_declaration"
                :broker="broker"
                :readonly="saving"
              />
            </RewritePolicyInformationPanel>
            <div class="im-panel mt-4 p-4">
              <div class="flex max-w-3xl flex-col gap-1">
                <label
                  for="rewrite-form-notes"
                  class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider"
                  >Internal notes</label
                >
                <Textarea id="rewrite-form-notes" v-model="notes" rows="3" class="w-full" />
              </div>
            </div>
            <Message
              v-if="!commercial && lineOfBusinessId && !bundle && !formError"
              severity="info"
              :closable="false"
              class="mt-4"
            >
              Loading the published form…
            </Message>
          </TabPanel>
          <TabPanel v-if="commercial" value="customer-information" class="pt-4">
            <RewriteCommercialCustomerInformation
              v-model="commercialContract"
              :named-insured-names="namedInsuredNames"
              :postal-address="account"
              :readonly="saving"
            />
          </TabPanel>
          <TabPanel v-if="commercial" value="operations" class="pt-4">
            <RewriteCommercialOperations v-model="commercialContract" :readonly="saving" />
          </TabPanel>
          <TabPanel v-if="commercial" value="location-information" class="pt-4">
            <RewriteCommercialLocations
              v-model="commercialContract"
              v-model:selection="selectedLocation"
              mode="information"
              :readonly="saving"
            />
          </TabPanel>
          <TabPanel v-if="commercial" value="location-coverage" class="pt-4">
            <RewriteCommercialLocations
              v-model="commercialContract"
              v-model:selection="selectedLocation"
              mode="coverage"
              :readonly="saving"
            />
          </TabPanel>
          <TabPanel v-if="commercial" value="non-location-coverages" class="pt-4">
            <RewriteCommercialNonLocationCoverages
              v-model="commercialContract"
              :readonly="saving"
            />
          </TabPanel>
          <TabPanel v-if="commercial" value="liability" class="pt-4">
            <RewriteCommercialLiability v-model="commercialContract" :readonly="saving" />
          </TabPanel>
          <TabPanel v-if="bundle && contract" value="coverage" class="pt-4">
            <PolicyRewriteCoverageFormEditor
              v-model="contract"
              :form="bundle.form"
              :source-context="bundle.source_context"
            />
          </TabPanel>
        </TabPanels>
      </Tabs>

      <div class="im-panel flex flex-wrap justify-end gap-2 px-4 py-3">
        <Button
          label="Cancel"
          severity="secondary"
          size="small"
          :disabled="saving"
          @click="returnToAccount"
        />
        <Button
          label="Save quote"
          icon="pi pi-check"
          size="small"
          :loading="saving"
          :disabled="(!commercial && (!bundle || !contract)) || !selectedAgreement?.eligible"
          @click="save"
        />
      </div>
    </template>
  </div>
</template>

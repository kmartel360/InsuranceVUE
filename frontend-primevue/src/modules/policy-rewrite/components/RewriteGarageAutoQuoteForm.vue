<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import AutoComplete from "primevue/autocomplete";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import RadioButton from "primevue/radiobutton";
import Select from "primevue/select";
import Tab from "primevue/tab";
import TabList from "primevue/tablist";
import TabPanel from "primevue/tabpanel";
import TabPanels from "primevue/tabpanels";
import Tabs from "primevue/tabs";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";
import type { Account, AccountMember } from "@/services/accountsApi";
import { additionalInterestsApi, type AdditionalInterest } from "@/services/contactsApi";
import {
  defaultRewritePolicyInformation,
  policyRewriteApi,
  type PolicyRewriteAgreementOption,
  type PolicyRewriteQuote,
  type PolicyRewriteQuoteInput,
  type RewritePolicyInformation,
  type RewritePolicyInformationDraft,
} from "@/services/policyRewriteApi";
import { formatCurrency } from "@/utils/formatters";
import PolicyInformationPanel from "./RewritePolicyInformationPanel.vue";
import {
  computeGarageAdvancePremiumSum,
  defaultGarageLocation,
  defaultGarageLossRow,
  defaultGarageRemarkRow,
  defaultSection5LocationCoverage,
  defaultSection6LocationCoverage,
  GARAGE_BENEFIT_CONDITION_OPTIONS,
  GARAGE_BUSINESS_TYPE_OPTIONS,
  GARAGE_DEDUCTIBLE_PRESETS,
  GARAGE_INCOME_REPLACEMENT_PRESETS,
  GARAGE_LIABILITY_LIMIT_PRESETS,
  GARAGE_MED_REHAB_OPTIONS,
  GARAGE_SECTION_5_RATING_BASIS_OPTIONS,
  GARAGE_SECTION_5_SUBSECTION_OPTIONS,
  garageLocationLetter,
  normalizeGarageAutoContract,
  type GarageAccidentBenefitRow,
  type GarageBusinessType,
  type GarageSection5Subsection,
  type RewriteGarageAutoContract,
} from "../services/garageAutoContract";

interface GarageQuoteDraft {
  contract: RewriteGarageAutoContract;
  startDate: Date;
  expiryDate: Date;
  namedInsuredIds: number[];
  policyNumber: string;
  premium: number | null;
  statementMonth: string;
  notes: string;
}

const props = defineProps<{
  customerCode: string;
  members: AccountMember[];
  quote?: PolicyRewriteQuote<RewriteGarageAutoContract> | null;
  account: Account;
  assetCorrection?: boolean;
  changeDraft?: {
    save: (payload: PolicyRewriteQuoteInput<RewriteGarageAutoContract>) => Promise<void>;
    issue?: (payload: PolicyRewriteQuoteInput<RewriteGarageAutoContract>) => Promise<void>;
  };
}>();

const emit = defineEmits<{
  cancel: [];
  saved: [action?: "issue"];
  busy: [value: boolean];
  reload: [];
}>();

function todayLocal() {
  const now = new Date();
  return new Date(now.getFullYear(), now.getMonth(), now.getDate());
}

function isoToDate(value: string) {
  const [year, month, day] = value.split("-").map(Number);
  return new Date(year, month - 1, day);
}

function dateToIso(value: Date | null) {
  if (!value || Number.isNaN(value.getTime())) return "";
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function initialExpiry(start: Date) {
  const expiry = new Date(start);
  expiry.setFullYear(expiry.getFullYear() + 1);
  return expiry;
}

function initialDraft(
  quote?: PolicyRewriteQuote<RewriteGarageAutoContract> | null,
): GarageQuoteDraft {
  const start = quote ? isoToDate(quote.start_date) : todayLocal();
  return {
    contract: normalizeGarageAutoContract(quote?.contract_data),
    startDate: start,
    expiryDate: quote ? isoToDate(quote.expiry_date) : initialExpiry(start),
    namedInsuredIds: quote?.named_insureds.map((member) => member.member_id) ?? [],
    policyNumber: quote?.policy_number ?? "",
    premium: quote?.premium ?? null,
    statementMonth: quote?.statement_month ?? "",
    notes: quote?.notes ?? "",
  };
}

const form = reactive<GarageQuoteDraft>(initialDraft(props.quote));
const agreements = ref<PolicyRewriteAgreementOption[]>([]);
const lineOptions = ref<Array<{ id: number; name: string }>>([]);
const lineOfBusinessId = ref<number | null>(props.quote?.line_of_business_id ?? null);
const agreementId = ref<number | null>(props.quote?.commission_agreement_id ?? null);
const companyId = ref<number | null>(props.quote?.insurance_company_id ?? null);
const information = ref<RewritePolicyInformation>({
  ...defaultRewritePolicyInformation(),
  ...props.quote?.policy_information,
});
const lienholderSuggestions = ref<AdditionalInterest[]>([]);
const activeTab = ref("policy-information");
const loadingOptions = ref(false);
const saving = ref(false);
const saveAction = ref<"draft" | "issue">("draft");
const conflict = ref(false);
const formError = ref("");
const optionError = ref("");
let optionsRequest = 0;

const busy = computed(() => saving.value);
watch(busy, (value) => emit("busy", value), { immediate: true });

const filteredAgreements = computed(() =>
  lineOfBusinessId.value == null
    ? agreements.value
    : agreements.value.filter((item) => item.line_of_business_id === lineOfBusinessId.value),
);

const companyChoices = computed(() => {
  const choices = new Map<number, string>();
  for (const agreement of filteredAgreements.value) {
    if (agreement.insurance_company_id && agreement.insurance_company_name) {
      choices.set(agreement.insurance_company_id, agreement.insurance_company_name);
    }
  }
  if (props.quote && !choices.has(props.quote.insurance_company_id)) {
    choices.set(props.quote.insurance_company_id, props.quote.insurance_company_name);
  }
  if (companyId.value && !choices.has(companyId.value)) {
    choices.set(companyId.value, `Insurer ${companyId.value}`);
  }
  return [...choices].map(([id, name]) => ({ id, name }));
});

const agreementOptions = computed(() =>
  filteredAgreements.value
    .filter((item) => companyId.value == null || item.insurance_company_id === companyId.value)
    .map((item) => ({
      ...item,
      disabled: !item.eligible,
      display: `${item.label ?? "Agreement"} · ${(item.commission_rate * 100).toFixed(2)}%${item.eligible ? "" : " · unavailable"}`,
    })),
);

const selectedAgreement = computed(
  () => filteredAgreements.value.find((item) => item.id === agreementId.value) ?? null,
);

const policyInformationDraft = computed<RewritePolicyInformationDraft>({
  get: () => ({
    ...information.value,
    policy_number: form.policyNumber,
    insurance_company_id: companyId.value,
    start_date: dateToIso(form.startDate),
    expiry_date: dateToIso(form.expiryDate),
    premium: form.premium,
    named_insured_ids: form.namedInsuredIds,
  }),
  set: (value) => {
    const previousStart = dateToIso(form.startDate);
    const previousCompany = companyId.value;
    information.value = {
      mailing_same_as_account: value.mailing_same_as_account,
      mailing_address1: value.mailing_address1,
      mailing_address2: value.mailing_address2,
      mailing_city: value.mailing_city,
      mailing_province: value.mailing_province,
      mailing_postal_code: value.mailing_postal_code,
      risk_same_as_mailing: true,
      risk_address1: null,
      risk_address2: null,
      risk_city: null,
      risk_province: null,
      risk_postal_code: null,
    };
    form.policyNumber = value.policy_number;
    companyId.value = value.insurance_company_id;
    form.premium = value.premium;
    form.namedInsuredIds = [...value.named_insured_ids];
    if (value.start_date) {
      const nextStart = isoToDate(value.start_date);
      form.startDate = nextStart;
      if (value.start_date !== previousStart) {
        if (!value.expiry_date || isoToDate(value.expiry_date) <= nextStart) {
          form.expiryDate = initialExpiry(nextStart);
        } else {
          form.expiryDate = isoToDate(value.expiry_date);
        }
        void loadOptions();
      } else if (value.expiry_date) {
        form.expiryDate = isoToDate(value.expiry_date);
      }
    } else if (value.expiry_date) {
      form.expiryDate = isoToDate(value.expiry_date);
    }
    if (value.insurance_company_id !== previousCompany) {
      const matching = agreementOptions.value.filter((item) => item.eligible);
      agreementId.value = matching.length === 1 ? matching[0]!.id : null;
    }
  },
});

const calculatedAdvanceSum = computed(() => computeGarageAdvancePremiumSum(form.contract));

async function loadOptions() {
  if (props.changeDraft) return;
  const start = dateToIso(form.startDate);
  if (!start) return;
  const request = ++optionsRequest;
  loadingOptions.value = true;
  optionError.value = "";
  try {
    const result = await policyRewriteApi.quoteOptions(props.customerCode, start, "garage_auto");
    if (request !== optionsRequest) return;
    lineOptions.value = result.lines_of_business;
    agreements.value = result.agreements;
    if (lineOfBusinessId.value == null && result.lines_of_business.length === 1) {
      lineOfBusinessId.value = result.lines_of_business[0]!.id;
    }
    if (props.quote?.renewal_of_id) {
      const renewalOptions = await policyRewriteApi.renewalOptions(
        props.customerCode,
        props.quote.renewal_of_id,
      );
      if (request !== optionsRequest) return;
      agreements.value = renewalOptions.agreements.map((item) => ({
        id: item.id,
        insurance_company_id: props.quote!.insurance_company_id,
        insurance_company_name: props.quote!.insurance_company_name,
        line_of_business_id: props.quote!.line_of_business_id,
        line_of_business_name: props.quote!.line_of_business_name,
        label: item.commission_basis?.company.label ?? null,
        commission_rate: item.commission_basis ? Number(item.commission_basis.company.rate) : 0,
        eligible: item.eligible,
        eligibility_error: item.eligibility_error ?? null,
      }));
    }
    if (
      agreementId.value != null &&
      !filteredAgreements.value.some((item) => item.id === agreementId.value)
    ) {
      agreementId.value = null;
    }
  } catch (cause: unknown) {
    if (request !== optionsRequest) return;
    const response = cause as { response?: { data?: { message?: string } } };
    optionError.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not load Garage Auto insurer agreements.");
  } finally {
    if (request === optionsRequest) loadingOptions.value = false;
  }
}

function onLineChange(nextLineId: number | null) {
  lineOfBusinessId.value = nextLineId;
  companyId.value = null;
  agreementId.value = null;
}

// ─── Item 1 Locations (kept in sync with Section 5 & Section 6) ──────────────

function addLocation() {
  if (form.contract.locations.length >= 26) return;
  const loc = defaultGarageLocation();
  form.contract.locations.push(loc);
  form.contract.section_5_owned_automobiles.location_coverages.push(
    defaultSection5LocationCoverage(loc.location_id),
  );
  form.contract.section_6_customers_automobiles.specified_perils_locations.push(
    defaultSection6LocationCoverage(loc.location_id),
  );
}

function removeLocation(locationId: string) {
  if (form.contract.locations.length <= 1) return;
  form.contract.locations = form.contract.locations.filter(
    (loc) => loc.location_id !== locationId,
  );
  form.contract.section_5_owned_automobiles.location_coverages =
    form.contract.section_5_owned_automobiles.location_coverages.filter(
      (row) => row.location_id !== locationId,
    );
  form.contract.section_6_customers_automobiles.specified_perils_locations =
    form.contract.section_6_customers_automobiles.specified_perils_locations.filter(
      (row) => row.location_id !== locationId,
    );
}

function locationSummary(locationId: string) {
  const index = form.contract.locations.findIndex((loc) => loc.location_id === locationId);
  if (index < 0) return "";
  const loc = form.contract.locations[index]!;
  const street = [loc.address1, loc.city].filter(Boolean).join(", ");
  return street ? `(${garageLocationLetter(index)}) ${street}` : `(${garageLocationLetter(index)})`;
}

// ─── Business types & Section 5 subsections ──────────────────────────────────

function toggleBusinessType(type: GarageBusinessType, checked: boolean) {
  const current = form.contract.business.business_types;
  if (checked && !current.includes(type)) {
    current.push(type);
  } else if (!checked) {
    form.contract.business.business_types = current.filter((item) => item !== type);
  }
}

function toggleSection5Subsection(
  locationId: string,
  subsection: GarageSection5Subsection,
  checked: boolean,
) {
  const row = form.contract.section_5_owned_automobiles.location_coverages.find(
    (item) => item.location_id === locationId,
  );
  if (!row) return;
  if (checked && !row.subsections_insured.includes(subsection)) {
    row.subsections_insured.push(subsection);
  } else if (!checked) {
    row.subsections_insured = row.subsections_insured.filter((item) => item !== subsection);
  }
}

// ─── Section 2 simple optional benefit rows metadata ─────────────────────────

type SimpleBenefitKey =
  | "optional_catastrophic_impairment"
  | "non_earner"
  | "lost_educational_expenses"
  | "expenses_of_visitors"
  | "damage_to_personal_items"
  | "death"
  | "funeral"
  | "dependant_care"
  | "indexation";

const simpleBenefitRows: Array<{
  key: SimpleBenefitKey;
  label: string;
  hint?: string;
  defaultLimit?: number;
}> = [
  {
    key: "optional_catastrophic_impairment",
    label: "Optional Catastrophic Impairment",
    hint: "Additional $1,000,000 added to Standard or Optional Medical, Rehab & Attendant Care",
    defaultLimit: 1_000_000,
  },
  { key: "non_earner", label: "Non-Earner" },
  { key: "lost_educational_expenses", label: "Lost Educational Expenses" },
  { key: "expenses_of_visitors", label: "Expenses of Visitors" },
  {
    key: "damage_to_personal_items",
    label: "Damage to Personal Items",
    hint: "Clothing, prescription eyewear, dentures, hearing aids, etc.",
  },
  { key: "death", label: "Death" },
  { key: "funeral", label: "Funeral" },
  { key: "dependant_care", label: "Dependant Care" },
  { key: "indexation", label: "Indexation (Consumer Price Index)" },
];

function benefitRow(key: SimpleBenefitKey): GarageAccidentBenefitRow {
  return form.contract.section_2_accident_benefits[key];
}

function toggleSimpleBenefit(key: SimpleBenefitKey, checked: boolean, defaultLimit?: number) {
  const row = benefitRow(key);
  row.included = checked;
  if (checked && row.limit == null && defaultLimit != null) {
    row.limit = defaultLimit;
  }
}

// ─── Lienholder search ───────────────────────────────────────────────────────

async function searchLienholders(event: { query: string }) {
  try {
    const result = await additionalInterestsApi.list({ search: event.query, per_page: 20 });
    lienholderSuggestions.value = result.data ?? [];
  } catch {
    lienholderSuggestions.value = [];
  }
}

function selectLienholder(event: { value: AdditionalInterest | string }) {
  if (typeof event.value === "string") {
    form.contract.lienholder.name = event.value;
    return;
  }
  const contact = event.value;
  form.contract.lienholder.name = contact.name ?? null;
  form.contract.lienholder.address =
    [contact.address1, contact.address2].filter(Boolean).join(", ") || null;
  form.contract.lienholder.city = contact.city ?? null;
  form.contract.lienholder.province = contact.province ?? null;
  form.contract.lienholder.postal_code = contact.postal_code ?? null;
}

// ─── Losses & Remarks repeaters ──────────────────────────────────────────────

function addLossRow() {
  if (form.contract.losses.length >= 50) return;
  form.contract.losses.push(defaultGarageLossRow());
}

function removeLossRow(id: string) {
  form.contract.losses = form.contract.losses.filter((row) => row.id !== id);
}

function addRemarkRow() {
  if (form.contract.remarks.length >= 50) return;
  form.contract.remarks.push(defaultGarageRemarkRow());
}

function removeRemarkRow(id: string) {
  form.contract.remarks = form.contract.remarks.filter((row) => row.id !== id);
}

// ─── Clean & Submit Payload ──────────────────────────────────────────────────

function cleanText(value: string | null | undefined): string | null {
  if (value == null) return null;
  const trimmed = value.trim();
  return trimmed === "" ? null : trimmed;
}

function buildContractPayload(): RewriteGarageAutoContract {
  const c = form.contract;
  return {
    schema_version: 1,
    application: {
      new_policy: c.application.new_policy,
      replacing_policy_number: cleanText(c.application.replacing_policy_number),
      language_preferred: c.application.language_preferred,
      from_time: cleanText(c.application.from_time),
      from_meridiem: c.application.from_meridiem,
      to_time: cleanText(c.application.to_time),
    },
    locations: c.locations.map((loc) => ({
      location_id: loc.location_id,
      address1: cleanText(loc.address1),
      address2: cleanText(loc.address2),
      city: cleanText(loc.city),
      province: cleanText(loc.province),
      postal_code: cleanText(loc.postal_code),
      building: Boolean(loc.building),
      lot: Boolean(loc.lot),
    })),
    business: {
      business_types: [...c.business.business_types],
      description: cleanText(c.business.description),
      estimated_total_payroll: c.business.estimated_total_payroll,
      full_time_employees: c.business.full_time_employees,
      part_time_employees: c.business.part_time_employees,
    },
    section_1_liability: { ...c.section_1_liability },
    section_2_accident_benefits: {
      standard_benefits_included: c.section_2_accident_benefits.standard_benefits_included,
      standard_advance_premium: c.section_2_accident_benefits.standard_advance_premium,
      medical_rehab_attendant_care: { ...c.section_2_accident_benefits.medical_rehab_attendant_care },
      optional_catastrophic_impairment: {
        ...c.section_2_accident_benefits.optional_catastrophic_impairment,
      },
      income_replacement: { ...c.section_2_accident_benefits.income_replacement },
      non_earner: { ...c.section_2_accident_benefits.non_earner },
      caregiver: { ...c.section_2_accident_benefits.caregiver },
      lost_educational_expenses: { ...c.section_2_accident_benefits.lost_educational_expenses },
      expenses_of_visitors: { ...c.section_2_accident_benefits.expenses_of_visitors },
      housekeeping_home_maintenance: {
        ...c.section_2_accident_benefits.housekeeping_home_maintenance,
      },
      damage_to_personal_items: { ...c.section_2_accident_benefits.damage_to_personal_items },
      death: { ...c.section_2_accident_benefits.death },
      funeral: { ...c.section_2_accident_benefits.funeral },
      dependant_care: { ...c.section_2_accident_benefits.dependant_care },
      indexation: { ...c.section_2_accident_benefits.indexation },
    },
    section_3_uninsured_auto: { ...c.section_3_uninsured_auto },
    section_4_dcpd: { ...c.section_4_dcpd },
    section_5_owned_automobiles: {
      collision_upset: { ...c.section_5_owned_automobiles.collision_upset },
      rating_basis: c.section_5_owned_automobiles.rating_basis,
      rating_basis_other: cleanText(c.section_5_owned_automobiles.rating_basis_other),
      location_coverages: c.section_5_owned_automobiles.location_coverages.map((row) => ({
        ...row,
        subsections_insured: [...row.subsections_insured],
      })),
    },
    section_6_customers_automobiles: {
      collision_upset: { ...c.section_6_customers_automobiles.collision_upset },
      specified_perils_locations: c.section_6_customers_automobiles.specified_perils_locations.map(
        (row) => ({ ...row }),
      ),
    },
    endorsements: { ...c.endorsements },
    lienholder: {
      name: cleanText(c.lienholder.name),
      address: cleanText(c.lienholder.address),
      city: cleanText(c.lienholder.city),
      province: cleanText(c.lienholder.province),
      postal_code: cleanText(c.lienholder.postal_code),
    },
    premium_summary: { ...c.premium_summary },
    prior_insurance_history: {
      cancelled_declined_refused: c.prior_insurance_history.cancelled_declined_refused,
      insurer_name: cleanText(c.prior_insurance_history.insurer_name),
      policy_number: cleanText(c.prior_insurance_history.policy_number),
      details: cleanText(c.prior_insurance_history.details),
    },
    losses: c.losses.map((row) => ({
      ...row,
      loss_date: cleanText(row.loss_date),
      details: cleanText(row.details),
    })),
    recent_auto_insurance: {
      insurer: cleanText(c.recent_auto_insurance.insurer),
      policy_number: cleanText(c.recent_auto_insurance.policy_number),
      expiry_date: cleanText(c.recent_auto_insurance.expiry_date),
    },
    remarks: c.remarks.map((row) => ({
      id: row.id,
      item_no: cleanText(row.item_no),
      text: cleanText(row.text),
    })),
  };
}

function buildPayload(): PolicyRewriteQuoteInput<RewriteGarageAutoContract> {
  if (!props.changeDraft && !selectedAgreement.value?.eligible) {
    throw new Error("Select an eligible Garage Auto insurer agreement.");
  }
  if (props.changeDraft && !props.quote) {
    throw new Error("Reload the issued Garage Auto policy before editing a change.");
  }
  const agreement = selectedAgreement.value;
  const source = props.quote;
  const insuranceCompanyId = agreement?.insurance_company_id ?? source?.insurance_company_id;
  const lobId = agreement?.line_of_business_id ?? source?.line_of_business_id;
  const commissionAgreementId = agreement?.id ?? source?.commission_agreement_id;
  if (insuranceCompanyId == null || lobId == null || commissionAgreementId == null) {
    throw new Error("Select an eligible Garage Auto insurer agreement.");
  }
  if (!form.namedInsuredIds.length) {
    activeTab.value = "policy-information";
    throw new Error("Select at least one named insured before saving.");
  }
  return {
    insurance_company_id: insuranceCompanyId,
    line_of_business_id: lobId,
    commission_agreement_id: commissionAgreementId,
    start_date: dateToIso(form.startDate),
    expiry_date: dateToIso(form.expiryDate),
    named_insured_ids: [...form.namedInsuredIds],
    contract_data: buildContractPayload(),
    policy_information: {
      ...information.value,
      risk_same_as_mailing: true,
      risk_address1: null,
      risk_address2: null,
      risk_city: null,
      risk_province: null,
      risk_postal_code: null,
    },
    policy_number: props.changeDraft
      ? (source?.policy_number ?? null)
      : cleanText(form.policyNumber),
    premium: props.changeDraft ? (source?.premium ?? null) : form.premium,
    statement_month: props.changeDraft
      ? (source?.statement_month ?? null)
      : cleanText(form.statementMonth),
    notes: props.changeDraft ? (source?.notes ?? null) : cleanText(form.notes),
  };
}

async function save(action: "draft" | "issue" = "draft") {
  if (busy.value || conflict.value) return;
  if (action === "issue" && !props.changeDraft?.issue) return;
  saveAction.value = action;
  formError.value = "";
  const startDate = dateToIso(form.startDate);
  const expiryDate = dateToIso(form.expiryDate);
  if (
    !startDate ||
    !expiryDate ||
    new Date(`${expiryDate}T00:00:00`) <= new Date(`${startDate}T00:00:00`)
  ) {
    formError.value = "Expiry date must be after the effective date.";
    activeTab.value = "policy-information";
    return;
  }
  let quotePayload: PolicyRewriteQuoteInput<RewriteGarageAutoContract>;
  try {
    quotePayload = buildPayload();
  } catch (cause: unknown) {
    formError.value =
      cause instanceof Error ? cause.message : "Complete the required quote details.";
    return;
  }
  saving.value = true;
  try {
    if (props.changeDraft) {
      if (action === "issue") {
        if (!props.changeDraft.issue) {
          throw new Error("Issue Change is unavailable. Save the draft instead.");
        }
        await props.changeDraft.issue(quotePayload);
      } else {
        await props.changeDraft.save(quotePayload);
      }
    } else if (props.quote) {
      await policyRewriteApi.updateQuote(props.customerCode, props.quote.id, {
        ...quotePayload,
        version: props.quote.version,
      });
    } else {
      await policyRewriteApi.createQuote(props.customerCode, quotePayload);
    }
    emit("saved", action === "issue" ? "issue" : undefined);
  } catch (cause: unknown) {
    const response = cause as {
      response?: { status?: number; data?: { message?: string } };
    };
    conflict.value = response.response?.status === 409;
    formError.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not save this Garage Auto quote.");
  } finally {
    saving.value = false;
  }
}

onMounted(() => void loadOptions());
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <slot name="heading" />
      <div class="flex flex-wrap items-center justify-end gap-2">
        <Button
          label="Cancel"
          severity="secondary"
          outlined
          size="small"
          :disabled="busy"
          @click="emit('cancel')"
        />
        <Button
          :label="
            assetCorrection
              ? 'Save assets'
              : changeDraft
                ? 'Save change draft'
                : quote
                  ? 'Save changes'
                  : 'Save as Quote'
          "
          icon="pi pi-check"
          size="small"
          :loading="saving && saveAction === 'draft'"
          :disabled="busy || conflict || (!changeDraft && !selectedAgreement?.eligible)"
          @click="save()"
        />
        <Button
          v-if="changeDraft?.issue"
          label="Issue Change"
          icon="pi pi-send"
          size="small"
          severity="secondary"
          outlined
          :loading="saving && saveAction === 'issue'"
          :disabled="busy || conflict"
          @click="save('issue')"
        />
      </div>
    </div>

    <Message v-if="formError" severity="error" :closable="false">
      {{ formError }}
      <Button
        v-if="conflict"
        label="Reload quote and discard local edits"
        text
        size="small"
        class="ml-2"
        @click="emit('reload')"
      />
    </Message>
    <Message v-if="optionError" severity="error" :closable="false">
      {{ optionError }}
      <Button
        label="Retry"
        icon="pi pi-refresh"
        text
        size="small"
        class="ml-2"
        :loading="loadingOptions"
        @click="loadOptions"
      />
    </Message>
    <Message
      v-if="!changeDraft && !loadingOptions && !optionError && lineOptions.length === 0"
      severity="warn"
      :closable="false"
    >
      No active Line of Business is configured with the Garage Auto coverage form. Assign the Garage
      Auto Coverage Form in Admin → Lines of Business first.
    </Message>

    <fieldset :disabled="busy" class="m-0 min-w-0 border-0 p-0">
      <Tabs v-model:value="activeTab">
        <TabList class="overflow-x-auto">
          <Tab value="policy-information">Policy Information</Tab>
          <Tab value="premises-business">Premises &amp; Business</Tab>
          <Tab value="liability-ab">Liability &amp; Accident Benefits</Tab>
          <Tab value="owned-customers">Owned &amp; Customers' Autos</Tab>
          <Tab value="history-remarks">History &amp; Remarks</Tab>
          <slot name="extra-tabs" />
        </TabList>

        <TabPanels>
          <!-- ─── TAB 1: POLICY INFORMATION & OAF 4 APPLICATION HEADER ─────── -->
          <TabPanel value="policy-information" class="pt-4 space-y-5">
            <PolicyInformationPanel
              v-model="policyInformationDraft"
              :account="account"
              :members="members"
              :company-choices="companyChoices"
              :locked-identity="!!changeDraft"
              :renewal-identity="!!quote?.renewal_of_id"
              hide-risk-address
              @save-draft="save()"
            >
              <template v-if="lineOptions.length > 1 && !changeDraft" #line>
                <div class="flex flex-col gap-1">
                  <label
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >
                    Line of Business
                  </label>
                  <Select
                    :model-value="lineOfBusinessId"
                    :options="lineOptions"
                    option-label="name"
                    option-value="id"
                    placeholder="Select Garage Auto line..."
                    class="w-full"
                    :disabled="Boolean(quote)"
                    @update:model-value="onLineChange"
                  />
                </div>
              </template>
              <template #agreement>
                <div class="flex flex-col gap-1">
                  <label
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >
                    Insurer Agreement
                  </label>
                  <Select
                    v-model="agreementId"
                    :options="agreementOptions"
                    option-label="display"
                    option-value="id"
                    option-disabled="disabled"
                    :loading="loadingOptions"
                    :disabled="Boolean(changeDraft)"
                    placeholder="Select insurer agreement..."
                    class="w-full"
                  />
                  <small v-if="selectedAgreement?.eligibility_error" class="text-red-600">
                    {{ selectedAgreement.eligibility_error }}
                  </small>
                </div>
              </template>
            </PolicyInformationPanel>

            <!-- OAF 4 Application Header & Policy Period Times -->
            <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-4">
              <div>
                <h3 class="m-0 text-sm font-semibold text-surface-900">
                  OAF 4 Application Details &amp; Policy Period
                </h3>
                <p class="m-0 mt-0.5 text-xs text-surface-500">
                  Header details from Ontario Application for Automobile Insurance — Garage Form
                  (OAF 4).
                </p>
              </div>
              <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div class="flex items-center gap-2 pt-5">
                  <Checkbox
                    v-model="form.contract.application.new_policy"
                    binary
                    input-id="oaf4-new-policy"
                  />
                  <label for="oaf4-new-policy" class="text-sm text-surface-700 cursor-pointer">
                    New Policy
                  </label>
                </div>

                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Replacing Policy No.
                  </label>
                  <InputText
                    v-model="form.contract.application.replacing_policy_number"
                    placeholder="Prior policy number"
                    class="w-full"
                  />
                </div>

                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Language Preferred
                  </label>
                  <div class="flex items-center gap-4 pt-2">
                    <label class="flex items-center gap-1.5 text-sm text-surface-700 cursor-pointer">
                      <RadioButton
                        v-model="form.contract.application.language_preferred"
                        input-id="oaf4-lang-en"
                        value="english"
                      />
                      <span>English</span>
                    </label>
                    <label class="flex items-center gap-1.5 text-sm text-surface-700 cursor-pointer">
                      <RadioButton
                        v-model="form.contract.application.language_preferred"
                        input-id="oaf4-lang-fr"
                        value="french"
                      />
                      <span>French</span>
                    </label>
                  </div>
                </div>

                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    From Time (Local)
                  </label>
                  <div class="flex items-center gap-2">
                    <InputText
                      v-model="form.contract.application.from_time"
                      placeholder="12:01"
                      class="w-24 tabular-nums"
                    />
                    <Select
                      v-model="form.contract.application.from_meridiem"
                      :options="[
                        { label: 'AM', value: 'am' },
                        { label: 'PM', value: 'pm' },
                      ]"
                      option-label="label"
                      option-value="value"
                      class="w-24"
                    />
                  </div>
                </div>

                <div v-if="!changeDraft" class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Statement Month
                  </label>
                  <InputText v-model="form.statementMonth" type="month" class="w-full" />
                </div>

                <div v-if="!changeDraft" class="sm:col-span-2 lg:col-span-3 flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Internal Notes
                  </label>
                  <Textarea v-model="form.notes" rows="2" auto-resize class="w-full" />
                </div>
              </div>
            </section>
          </TabPanel>

          <!-- ─── TAB 2: PREMISES & BUSINESS (ITEMS 1, 3, 4) ───────────────── -->
          <TabPanel value="premises-business" class="pt-4 space-y-5">
            <!-- Item 1: Premises Locations -->
            <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-4">
              <div class="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 class="m-0 text-sm font-semibold text-surface-900">
                    1. Business Premises &amp; Other Locations
                  </h3>
                  <p class="m-0 mt-0.5 text-xs text-surface-500">
                    Location (A) is the Full Business Address. Add (B), (C), (D)… for other premises
                    where business is conducted, showing each building and lot separately.
                  </p>
                </div>
                <Button
                  label="Add Location"
                  icon="pi pi-plus"
                  size="small"
                  severity="secondary"
                  outlined
                  :disabled="form.contract.locations.length >= 26"
                  @click="addLocation"
                />
              </div>

              <div class="space-y-3">
                <div
                  v-for="(loc, idx) in form.contract.locations"
                  :key="loc.location_id"
                  class="rounded-[2px] border border-surface-200 bg-surface-50 p-3 space-y-3"
                >
                  <div class="flex flex-wrap items-center justify-between gap-2">
                    <div class="flex items-center gap-2">
                      <Tag
                        :value="`Location (${garageLocationLetter(idx)})`"
                        :severity="idx === 0 ? 'info' : 'secondary'"
                      />
                      <span class="text-xs text-surface-500">
                        {{
                          idx === 0
                            ? "Full Business Address"
                            : "Other premises where business is conducted"
                        }}
                      </span>
                    </div>
                    <div class="flex items-center gap-4">
                      <label class="flex items-center gap-1.5 text-sm text-surface-700 cursor-pointer">
                        <Checkbox v-model="loc.building" binary :input-id="`loc-bldg-${idx}`" />
                        <span>Building</span>
                      </label>
                      <label class="flex items-center gap-1.5 text-sm text-surface-700 cursor-pointer">
                        <Checkbox v-model="loc.lot" binary :input-id="`loc-lot-${idx}`" />
                        <span>Lot</span>
                      </label>
                      <Button
                        v-if="form.contract.locations.length > 1"
                        icon="pi pi-trash"
                        text
                        rounded
                        size="small"
                        severity="danger"
                        :aria-label="`Remove Location ${garageLocationLetter(idx)}`"
                        @click="removeLocation(loc.location_id)"
                      />
                    </div>
                  </div>

                  <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
                    <div class="lg:col-span-2 flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                        Street Address *
                      </label>
                      <InputText
                        v-model="loc.address1"
                        placeholder="Street number & name"
                        class="w-full"
                      />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                        Unit / Suite
                      </label>
                      <InputText v-model="loc.address2" placeholder="Optional" class="w-full" />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                        City *
                      </label>
                      <InputText v-model="loc.city" placeholder="City" class="w-full" />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                        Province
                      </label>
                      <InputText v-model="loc.province" placeholder="ON" class="w-full" />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                        Postal Code
                      </label>
                      <InputText v-model="loc.postal_code" placeholder="A1A 1A1" class="w-full" />
                    </div>
                  </div>
                </div>
              </div>
            </section>

            <!-- Item 3: Business Description -->
            <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-4">
              <div>
                <h3 class="m-0 text-sm font-semibold text-surface-900">
                  3. Business Operations (Automobiles Used in Connection With)
                </h3>
                <p class="m-0 mt-0.5 text-xs text-surface-500">
                  Specify whether automobile dealer, repair garage, service station, storage garage
                  or parking lot and describe all other business conducted at the Item 1 locations.
                  <strong>NOTE:</strong> This form should not be used for rental or leasing
                  exposures.
                </p>
              </div>

              <div class="flex flex-wrap gap-x-6 gap-y-2">
                <label
                  v-for="opt in GARAGE_BUSINESS_TYPE_OPTIONS"
                  :key="opt.value"
                  class="flex items-center gap-2 text-sm text-surface-700 cursor-pointer"
                >
                  <Checkbox
                    :input-id="`biz-${opt.value}`"
                    binary
                    :model-value="form.contract.business.business_types.includes(opt.value)"
                    @update:model-value="toggleBusinessType(opt.value, Boolean($event))"
                  />
                  <span>{{ opt.label }}</span>
                </label>
              </div>

              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                  Detailed Business Description
                </label>
                <Textarea
                  v-model="form.contract.business.description"
                  rows="3"
                  auto-resize
                  placeholder="Describe all business operations conducted at the locations specified in Item 1..."
                  class="w-full"
                />
              </div>
            </section>

            <!-- Item 4: Basis of Rating, Payroll & Employees -->
            <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-4">
              <div>
                <h3 class="m-0 text-sm font-semibold text-surface-900">
                  4. Basis of Rating, Payroll &amp; Employees
                </h3>
                <p class="m-0 mt-0.5 text-xs text-surface-500">
                  The basis of rating and calculation of the premium payable shall be in accordance
                  with the premium computation statement attached hereto.
                </p>
              </div>

              <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Estimated Total Payroll (Policy Period)
                  </label>
                  <InputNumber
                    v-model="form.contract.business.estimated_total_payroll"
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    :min="0"
                    :min-fraction-digits="0"
                    class="w-full tabular-nums"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Full-Time Employees (incl. Proprietors &amp; Officers)
                  </label>
                  <InputNumber
                    v-model="form.contract.business.full_time_employees"
                    :min="0"
                    :use-grouping="false"
                    class="w-full tabular-nums"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Part-Time Employees (incl. Proprietors &amp; Officers)
                  </label>
                  <InputNumber
                    v-model="form.contract.business.part_time_employees"
                    :min="0"
                    :use-grouping="false"
                    class="w-full tabular-nums"
                  />
                </div>
              </div>
            </section>
          </TabPanel>

          <!-- ─── TAB 3: LIABILITY & ACCIDENT BENEFITS (SECTIONS 1–4) ──────── -->
          <TabPanel value="liability-ab" class="pt-4 space-y-5">
            <!-- Section 1: Third Party Liability -->
            <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-4">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 class="m-0 text-sm font-semibold text-surface-900">
                    Section 1 — Third Party Liability
                  </h3>
                  <p class="m-0 mt-0.5 text-xs text-surface-500">
                    Standard mandatory Ontario coverage. Enter an inclusive limit or split Bodily
                    Injury / Property Damage limits.
                  </p>
                </div>
                <Tag value="Standard Mandatory" severity="success" />
              </div>

              <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                <div class="flex flex-col gap-1.5">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Third Party Inclusive Limit
                  </label>
                  <InputNumber
                    v-model="form.contract.section_1_liability.inclusive_limit"
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    :min="0"
                    :min-fraction-digits="0"
                    class="w-full tabular-nums"
                  />
                  <div class="flex flex-wrap gap-1">
                    <Button
                      v-for="preset in GARAGE_LIABILITY_LIMIT_PRESETS"
                      :key="preset"
                      :label="`$${preset / 1_000_000}M`"
                      size="small"
                      :severity="
                        form.contract.section_1_liability.inclusive_limit === preset
                          ? 'primary'
                          : 'secondary'
                      "
                      :outlined="form.contract.section_1_liability.inclusive_limit !== preset"
                      @click="form.contract.section_1_liability.inclusive_limit = preset"
                    />
                  </div>
                </div>

                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Bodily Injury Limit (Optional Split)
                  </label>
                  <InputNumber
                    v-model="form.contract.section_1_liability.bodily_injury_limit"
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    :min="0"
                    :min-fraction-digits="0"
                    class="w-full tabular-nums"
                  />
                </div>

                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Bodily Injury Premium
                  </label>
                  <InputNumber
                    v-model="form.contract.section_1_liability.bodily_injury_premium"
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    :min="0"
                    :min-fraction-digits="2"
                    class="w-full tabular-nums"
                  />
                </div>

                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Property Damage Limit (Optional Split)
                  </label>
                  <InputNumber
                    v-model="form.contract.section_1_liability.property_damage_limit"
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    :min="0"
                    :min-fraction-digits="0"
                    class="w-full tabular-nums"
                  />
                </div>

                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Property Damage Premium
                  </label>
                  <InputNumber
                    v-model="form.contract.section_1_liability.property_damage_premium"
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    :min="0"
                    :min-fraction-digits="2"
                    class="w-full tabular-nums"
                  />
                </div>

                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Section 1 Advance Premium
                  </label>
                  <InputNumber
                    v-model="form.contract.section_1_liability.advance_premium"
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    :min="0"
                    :min-fraction-digits="2"
                    class="w-full tabular-nums"
                  />
                </div>
              </div>
            </section>

            <!-- Section 2: Accident Benefits -->
            <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-4">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 class="m-0 text-sm font-semibold text-surface-900">
                    Section 2 — Accident Benefits
                  </h3>
                  <p class="m-0 mt-0.5 text-xs text-surface-500">
                    Standard Statutory Accident Benefits plus Optional and Increased Accident
                    Benefits (OAF 4 Page 3).
                  </p>
                </div>
                <div class="flex items-center gap-3">
                  <Tag value="Standard Benefits Included" severity="success" />
                  <div class="flex items-center gap-2">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                      Standard Advance Premium
                    </label>
                    <InputNumber
                      v-model="form.contract.section_2_accident_benefits.standard_advance_premium"
                      mode="currency"
                      currency="CAD"
                      locale="en-CA"
                      :min="0"
                      :min-fraction-digits="2"
                      class="w-36 tabular-nums"
                    />
                  </div>
                </div>
              </div>

              <div class="overflow-x-auto border border-surface-200 rounded-[2px]">
                <table class="w-full border-collapse text-sm">
                  <thead>
                    <tr class="bg-surface-50 border-b border-surface-200 text-left">
                      <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500">
                        Optional / Increased Benefit
                      </th>
                      <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500 w-52">
                        Selection / Limit
                      </th>
                      <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500 w-36">
                        Premium
                      </th>
                      <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500 w-36">
                        Advance Premium
                      </th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-surface-100">
                    <!-- Medical, Rehabilitation & Attendant Care -->
                    <tr>
                      <td class="px-3 py-2.5 align-top">
                        <div class="font-medium text-surface-900">
                          Medical, Rehabilitation &amp; Attendant Care
                        </div>
                        <div class="text-xs text-surface-500">
                          Supplementary ($130,000 / $1,000,000)
                        </div>
                      </td>
                      <td class="px-3 py-2 align-top space-y-1.5">
                        <Select
                          v-model="
                            form.contract.section_2_accident_benefits.medical_rehab_attendant_care
                              .option
                          "
                          :options="GARAGE_MED_REHAB_OPTIONS"
                          option-label="label"
                          option-value="value"
                          class="w-full"
                          size="small"
                        />
                        <InputNumber
                          v-if="
                            form.contract.section_2_accident_benefits.medical_rehab_attendant_care
                              .option !== 'standard'
                          "
                          v-model="
                            form.contract.section_2_accident_benefits.medical_rehab_attendant_care
                              .limit
                          "
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="0"
                          placeholder="Limit $"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="
                            form.contract.section_2_accident_benefits.medical_rehab_attendant_care
                              .premium
                          "
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="2"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="
                            form.contract.section_2_accident_benefits.medical_rehab_attendant_care
                              .advance_premium
                          "
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="2"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                    </tr>

                    <!-- Income Replacement -->
                    <tr>
                      <td class="px-3 py-2.5 align-top">
                        <label class="flex items-start gap-2 cursor-pointer">
                          <Checkbox
                            v-model="
                              form.contract.section_2_accident_benefits.income_replacement.included
                            "
                            binary
                            input-id="ab-income-replacement"
                            class="mt-0.5"
                          />
                          <div>
                            <div class="font-medium text-surface-900">Income Replacement</div>
                            <div class="text-xs text-surface-500">Up to $ per week</div>
                          </div>
                        </label>
                      </td>
                      <td class="px-3 py-2 align-top space-y-1.5">
                        <InputNumber
                          v-model="
                            form.contract.section_2_accident_benefits.income_replacement
                              .weekly_limit
                          "
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="0"
                          placeholder="Up to $/wk"
                          class="w-full tabular-nums"
                          size="small"
                        />
                        <div class="flex flex-wrap gap-1">
                          <Button
                            v-for="wk in GARAGE_INCOME_REPLACEMENT_PRESETS"
                            :key="wk"
                            :label="`$${wk}`"
                            size="small"
                            severity="secondary"
                            outlined
                            @click="
                              form.contract.section_2_accident_benefits.income_replacement.included = true;
                              form.contract.section_2_accident_benefits.income_replacement.weekly_limit =
                                wk;
                            "
                          />
                        </div>
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="
                            form.contract.section_2_accident_benefits.income_replacement.premium
                          "
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="2"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="
                            form.contract.section_2_accident_benefits.income_replacement
                              .advance_premium
                          "
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="2"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                    </tr>

                    <!-- Caregiver (with Catastrophic Only / An Impairment) -->
                    <tr>
                      <td class="px-3 py-2.5 align-top">
                        <label class="flex items-start gap-2 cursor-pointer">
                          <Checkbox
                            v-model="form.contract.section_2_accident_benefits.caregiver.included"
                            binary
                            input-id="ab-caregiver"
                            class="mt-0.5"
                          />
                          <div>
                            <div class="font-medium text-surface-900">Caregiver</div>
                            <div class="flex flex-wrap gap-3 mt-1">
                              <label
                                v-for="cond in GARAGE_BENEFIT_CONDITION_OPTIONS"
                                :key="cond.value"
                                class="flex items-center gap-1.5 text-xs text-surface-700 cursor-pointer"
                              >
                                <RadioButton
                                  v-model="
                                    form.contract.section_2_accident_benefits.caregiver.condition
                                  "
                                  :input-id="`ab-caregiver-${cond.value}`"
                                  :value="cond.value"
                                />
                                <span>{{ cond.label }}</span>
                              </label>
                            </div>
                          </div>
                        </label>
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="form.contract.section_2_accident_benefits.caregiver.limit"
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="0"
                          placeholder="Limit $"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="form.contract.section_2_accident_benefits.caregiver.premium"
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="2"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="
                            form.contract.section_2_accident_benefits.caregiver.advance_premium
                          "
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="2"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                    </tr>

                    <!-- Housekeeping & Home Maintenance (with Catastrophic Only / An Impairment) -->
                    <tr>
                      <td class="px-3 py-2.5 align-top">
                        <label class="flex items-start gap-2 cursor-pointer">
                          <Checkbox
                            v-model="
                              form.contract.section_2_accident_benefits
                                .housekeeping_home_maintenance.included
                            "
                            binary
                            input-id="ab-housekeeping"
                            class="mt-0.5"
                          />
                          <div>
                            <div class="font-medium text-surface-900">
                              Housekeeping &amp; Home Maintenance
                            </div>
                            <div class="flex flex-wrap gap-3 mt-1">
                              <label
                                v-for="cond in GARAGE_BENEFIT_CONDITION_OPTIONS"
                                :key="cond.value"
                                class="flex items-center gap-1.5 text-xs text-surface-700 cursor-pointer"
                              >
                                <RadioButton
                                  v-model="
                                    form.contract.section_2_accident_benefits
                                      .housekeeping_home_maintenance.condition
                                  "
                                  :input-id="`ab-housekeeping-${cond.value}`"
                                  :value="cond.value"
                                />
                                <span>{{ cond.label }}</span>
                              </label>
                            </div>
                          </div>
                        </label>
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="
                            form.contract.section_2_accident_benefits.housekeeping_home_maintenance
                              .limit
                          "
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="0"
                          placeholder="Limit $"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="
                            form.contract.section_2_accident_benefits.housekeeping_home_maintenance
                              .premium
                          "
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="2"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="
                            form.contract.section_2_accident_benefits.housekeeping_home_maintenance
                              .advance_premium
                          "
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="2"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                    </tr>

                    <!-- Remaining Optional Accident Benefits Rows -->
                    <tr v-for="item in simpleBenefitRows" :key="item.key">
                      <td class="px-3 py-2.5 align-top">
                        <label class="flex items-start gap-2 cursor-pointer">
                          <Checkbox
                            :input-id="`ab-${item.key}`"
                            binary
                            :model-value="benefitRow(item.key).included"
                            class="mt-0.5"
                            @update:model-value="
                              toggleSimpleBenefit(item.key, Boolean($event), item.defaultLimit)
                            "
                          />
                          <div>
                            <div class="font-medium text-surface-900">{{ item.label }}</div>
                            <div v-if="item.hint" class="text-xs text-surface-500">
                              {{ item.hint }}
                            </div>
                          </div>
                        </label>
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="benefitRow(item.key).limit"
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="0"
                          placeholder="Limit $"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="benefitRow(item.key).premium"
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="2"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="benefitRow(item.key).advance_premium"
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="2"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </section>

            <!-- Section 3 & Section 4 -->
            <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-3">
                <div class="flex items-center justify-between gap-2">
                  <h3 class="m-0 text-sm font-semibold text-surface-900">
                    Section 3 — Uninsured Automobile Coverage
                  </h3>
                  <Tag value="Statutory Included" severity="success" />
                </div>
                <p class="m-0 text-xs text-surface-500">
                  Limits are as stated in Section 3 of the policy.
                </p>
                <div class="flex flex-col gap-1 max-w-60">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Advance Premium
                  </label>
                  <InputNumber
                    v-model="form.contract.section_3_uninsured_auto.advance_premium"
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    :min="0"
                    :min-fraction-digits="2"
                    class="w-full tabular-nums"
                  />
                </div>
              </section>

              <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-3">
                <div class="flex items-center justify-between gap-2">
                  <h3 class="m-0 text-sm font-semibold text-surface-900">
                    Section 4 — Direct Compensation – Property Damage
                  </h3>
                  <Tag value="Statutory Included" severity="success" />
                </div>
                <p class="m-0 text-xs text-surface-500">
                  Deductible applicable to each separate automobile. Contains a partial payment of
                  recovery clause if a deductible is specified.
                </p>
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div class="flex flex-col gap-1.5">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                      Deductible per Automobile
                    </label>
                    <InputNumber
                      v-model="form.contract.section_4_dcpd.deductible"
                      mode="currency"
                      currency="CAD"
                      locale="en-CA"
                      :min="0"
                      :min-fraction-digits="0"
                      class="w-full tabular-nums"
                    />
                    <div class="flex flex-wrap gap-1">
                      <Button
                        v-for="ded in GARAGE_DEDUCTIBLE_PRESETS"
                        :key="ded"
                        :label="`$${ded}`"
                        size="small"
                        :severity="
                          form.contract.section_4_dcpd.deductible === ded ? 'primary' : 'secondary'
                        "
                        :outlined="form.contract.section_4_dcpd.deductible !== ded"
                        @click="form.contract.section_4_dcpd.deductible = ded"
                      />
                    </div>
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                      Advance Premium
                    </label>
                    <InputNumber
                      v-model="form.contract.section_4_dcpd.advance_premium"
                      mode="currency"
                      currency="CAD"
                      locale="en-CA"
                      :min="0"
                      :min-fraction-digits="2"
                      class="w-full tabular-nums"
                    />
                  </div>
                </div>
              </section>
            </div>
          </TabPanel>

          <!-- ─── TAB 4: OWNED & CUSTOMERS' AUTOS (SECTIONS 5, 6, OEF 81) ──── -->
          <TabPanel value="owned-customers" class="pt-4 space-y-5">
            <!-- Section 5: Loss of or Damage to Owned Automobiles -->
            <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-4">
              <div>
                <h3 class="m-0 text-sm font-semibold text-surface-900">
                  Section 5 — Loss of or Damage to Owned Automobiles
                </h3>
                <p class="m-0 mt-0.5 text-xs text-surface-500">
                  This policy contains a partial payment loss clause. The Limit of Liability for
                  each automobile is ACV at time of loss not exceeding actual cost.
                </p>
              </div>

              <!-- 5.1.1 Collision or Upset -->
              <div
                class="rounded-[2px] border border-surface-200 bg-surface-50 p-3 grid grid-cols-1 sm:grid-cols-3 gap-4 items-end"
              >
                <label class="flex items-center gap-2 text-sm font-medium text-surface-900 cursor-pointer pb-2">
                  <Checkbox
                    v-model="form.contract.section_5_owned_automobiles.collision_upset.included"
                    binary
                    input-id="sec5-collision"
                  />
                  <span>5.1.1 Collision or Upset</span>
                </label>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Deductible per Separate Automobile
                  </label>
                  <InputNumber
                    v-model="form.contract.section_5_owned_automobiles.collision_upset.deductible"
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    :min="0"
                    :min-fraction-digits="0"
                    class="w-full tabular-nums"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Advance Premium
                  </label>
                  <InputNumber
                    v-model="
                      form.contract.section_5_owned_automobiles.collision_upset.advance_premium
                    "
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    :min="0"
                    :min-fraction-digits="2"
                    class="w-full tabular-nums"
                  />
                </div>
              </div>

              <!-- Rating Basis for 5.1.2, 5.1.3, 5.1.4 -->
              <div class="space-y-2">
                <div class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                  Premium under subsections 5.1.2, 5.1.3 &amp; 5.1.4 calculated on:
                </div>
                <div class="flex flex-wrap items-center gap-5">
                  <label
                    v-for="basis in GARAGE_SECTION_5_RATING_BASIS_OPTIONS"
                    :key="basis.value"
                    class="flex items-center gap-2 text-sm text-surface-700 cursor-pointer"
                  >
                    <RadioButton
                      v-model="form.contract.section_5_owned_automobiles.rating_basis"
                      :input-id="`sec5-basis-${basis.value}`"
                      :value="basis.value"
                    />
                    <span>{{ basis.label }}</span>
                  </label>
                  <InputText
                    v-if="form.contract.section_5_owned_automobiles.rating_basis === 'other'"
                    v-model="form.contract.section_5_owned_automobiles.rating_basis_other"
                    placeholder="Specify other rating basis"
                    class="w-64"
                    size="small"
                  />
                </div>
              </div>

              <!-- Per-Location Subsections Table -->
              <div class="overflow-x-auto border border-surface-200 rounded-[2px]">
                <table class="w-full border-collapse text-sm">
                  <thead>
                    <tr class="bg-surface-50 border-b border-surface-200 text-left">
                      <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500 min-w-44">
                        Location (Item 1)
                      </th>
                      <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500 min-w-64">
                        Subsections Insured
                      </th>
                      <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500 w-40">
                        Limit of Liability
                      </th>
                      <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500 w-36">
                        Deductible
                      </th>
                      <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500 w-36">
                        Advance Premium
                      </th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-surface-100">
                    <tr
                      v-for="row in form.contract.section_5_owned_automobiles.location_coverages"
                      :key="row.location_id"
                    >
                      <td class="px-3 py-2.5 align-top font-medium text-surface-900">
                        {{ locationSummary(row.location_id) }}
                      </td>
                      <td class="px-3 py-2 align-top">
                        <div class="flex flex-col gap-1">
                          <label
                            v-for="sub in GARAGE_SECTION_5_SUBSECTION_OPTIONS"
                            :key="sub.value"
                            class="flex items-center gap-1.5 text-xs text-surface-700 cursor-pointer"
                          >
                            <Checkbox
                              :input-id="`sec5-${row.location_id}-${sub.value}`"
                              binary
                              :model-value="row.subsections_insured.includes(sub.value)"
                              @update:model-value="
                                toggleSection5Subsection(row.location_id, sub.value, Boolean($event))
                              "
                            />
                            <span>{{ sub.label }}</span>
                          </label>
                        </div>
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="row.limit_of_liability"
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="0"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="row.deductible"
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="0"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                      <td class="px-3 py-2 align-top">
                        <InputNumber
                          v-model="row.advance_premium"
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="2"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </section>

            <!-- Section 6: Liability for Damage to a Customer's Automobile -->
            <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-4">
              <div>
                <h3 class="m-0 text-sm font-semibold text-surface-900">
                  Section 6 — Liability for Damage to a Customer's Automobile
                </h3>
                <p class="m-0 mt-0.5 text-xs text-surface-500">
                  While in the care, custody or control of the applicant (OAF 4 Page 5).
                </p>
              </div>

              <!-- 6.1 Collision or Upset -->
              <div
                class="rounded-[2px] border border-surface-200 bg-surface-50 p-3 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 items-end"
              >
                <label class="flex items-center gap-2 text-sm font-medium text-surface-900 cursor-pointer pb-2">
                  <Checkbox
                    v-model="form.contract.section_6_customers_automobiles.collision_upset.included"
                    binary
                    input-id="sec6-collision"
                  />
                  <span>6.1 Collision or Upset</span>
                </label>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Limit per Customer's Auto
                  </label>
                  <InputNumber
                    v-model="
                      form.contract.section_6_customers_automobiles.collision_upset
                        .limit_per_automobile
                    "
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    :min="0"
                    :min-fraction-digits="0"
                    class="w-full tabular-nums"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Deductible per Occurrence
                  </label>
                  <InputNumber
                    v-model="
                      form.contract.section_6_customers_automobiles.collision_upset.deductible
                    "
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    :min="0"
                    :min-fraction-digits="0"
                    class="w-full tabular-nums"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Advance Premium
                  </label>
                  <InputNumber
                    v-model="
                      form.contract.section_6_customers_automobiles.collision_upset.advance_premium
                    "
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    :min="0"
                    :min-fraction-digits="2"
                    class="w-full tabular-nums"
                  />
                </div>
              </div>

              <!-- 6.4 Specified Perils (excluding open lot theft) -->
              <div>
                <div class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                  6.4 Specified Perils (excluding open lot theft) — Per Location
                </div>
                <div class="overflow-x-auto border border-surface-200 rounded-[2px]">
                  <table class="w-full border-collapse text-sm">
                    <thead>
                      <tr class="bg-surface-50 border-b border-surface-200 text-left">
                        <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500 min-w-44">
                          Location (Item 1)
                        </th>
                        <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500 w-24">
                          Included
                        </th>
                        <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500 w-36">
                          Max Customers' Autos
                        </th>
                        <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500 w-40">
                          Limit Any One Occurrence
                        </th>
                        <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500 w-36">
                          Deductible
                        </th>
                        <th class="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-surface-500 w-36">
                          Advance Premium
                        </th>
                      </tr>
                    </thead>
                    <tbody class="divide-y divide-surface-100">
                      <tr
                        v-for="row in form.contract.section_6_customers_automobiles
                          .specified_perils_locations"
                        :key="row.location_id"
                      >
                        <td class="px-3 py-2 font-medium text-surface-900">
                          {{ locationSummary(row.location_id) }}
                        </td>
                        <td class="px-3 py-2">
                          <Checkbox
                            v-model="row.included"
                            binary
                            :input-id="`sec6-inc-${row.location_id}`"
                          />
                        </td>
                        <td class="px-3 py-2">
                          <InputNumber
                            v-model="row.max_customers_automobiles"
                            :min="0"
                            :use-grouping="false"
                            class="w-full tabular-nums"
                            size="small"
                          />
                        </td>
                        <td class="px-3 py-2">
                          <InputNumber
                            v-model="row.limit_any_one_occurrence"
                            mode="currency"
                            currency="CAD"
                            locale="en-CA"
                            :min="0"
                            :min-fraction-digits="0"
                            class="w-full tabular-nums"
                            size="small"
                          />
                        </td>
                        <td class="px-3 py-2">
                          <InputNumber
                            v-model="row.deductible"
                            mode="currency"
                            currency="CAD"
                            locale="en-CA"
                            :min="0"
                            :min-fraction-digits="0"
                            class="w-full tabular-nums"
                            size="small"
                          />
                        </td>
                        <td class="px-3 py-2">
                          <InputNumber
                            v-model="row.advance_premium"
                            mode="currency"
                            currency="CAD"
                            locale="en-CA"
                            :min="0"
                            :min-fraction-digits="2"
                            class="w-full tabular-nums"
                            size="small"
                          />
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </div>
            </section>

            <!-- Endorsements (O.E.F. 71, 77, 81), Lienholder & Premium Summary -->
            <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-4">
                <div>
                  <h3 class="m-0 text-sm font-semibold text-surface-900">
                    Garage Endorsements (O.E.F. 71 · 77 · 81)
                  </h3>
                  <p class="m-0 mt-0.5 text-xs text-surface-500">
                    Select applicable Ontario Garage Automobile Policy endorsements.
                  </p>
                </div>

                <!-- O.E.F. 71 -->
                <div class="rounded-[2px] border border-surface-200 bg-surface-50 p-3 space-y-1.5">
                  <label class="flex items-start gap-2 text-sm text-surface-900 cursor-pointer">
                    <Checkbox
                      v-model="form.contract.endorsements.oef_71_included"
                      binary
                      input-id="oef71-included"
                      class="mt-0.5"
                    />
                    <div>
                      <div class="font-medium">O.E.F. 71 — Excluding Owned Automobiles</div>
                      <div class="text-xs text-surface-500">
                        Excludes coverage for automobiles owned by the insured under this policy.
                      </div>
                    </div>
                  </label>
                </div>

                <!-- O.E.F. 77 -->
                <div class="rounded-[2px] border border-surface-200 bg-surface-50 p-3 space-y-3">
                  <label class="flex items-start gap-2 text-sm text-surface-900 cursor-pointer">
                    <Checkbox
                      v-model="form.contract.endorsements.oef_77_included"
                      binary
                      input-id="oef77-included"
                      class="mt-0.5"
                    />
                    <div>
                      <div class="font-medium">
                        O.E.F. 77 — Liability for Comprehensive Damage to a Customer's Automobile
                      </div>
                      <div class="text-xs text-surface-500">
                        Extends Section 6 customer's automobile liability to Comprehensive perils.
                      </div>
                    </div>
                  </label>
                  <div
                    v-if="form.contract.endorsements.oef_77_included"
                    class="grid grid-cols-1 sm:grid-cols-3 gap-3"
                  >
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                        Limit
                      </label>
                      <InputNumber
                        v-model="form.contract.endorsements.oef_77_limit"
                        mode="currency"
                        currency="CAD"
                        locale="en-CA"
                        :min="0"
                        :min-fraction-digits="0"
                        class="w-full tabular-nums"
                        size="small"
                      />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                        Deductible
                      </label>
                      <InputNumber
                        v-model="form.contract.endorsements.oef_77_deductible"
                        mode="currency"
                        currency="CAD"
                        locale="en-CA"
                        :min="0"
                        :min-fraction-digits="0"
                        class="w-full tabular-nums"
                        size="small"
                      />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                        Advance Premium
                      </label>
                      <InputNumber
                        v-model="form.contract.endorsements.oef_77_advance_premium"
                        mode="currency"
                        currency="CAD"
                        locale="en-CA"
                        :min="0"
                        :min-fraction-digits="2"
                        class="w-full tabular-nums"
                        size="small"
                      />
                    </div>
                  </div>
                </div>

                <!-- O.E.F. 81 -->
                <div class="rounded-[2px] border border-surface-200 bg-surface-50 p-3 space-y-3">
                  <div class="text-sm font-medium text-surface-900">
                    O.E.F. 81 — Garage Family Protection Endorsement
                  </div>
                  <div class="flex flex-wrap items-center gap-5">
                    <label class="flex items-center gap-2 text-sm text-surface-700 cursor-pointer">
                      <RadioButton
                        v-model="form.contract.endorsements.oef_81_included"
                        input-id="oef81-yes"
                        :value="true"
                      />
                      <span>Yes</span>
                    </label>
                    <label class="flex items-center gap-2 text-sm text-surface-700 cursor-pointer">
                      <RadioButton
                        v-model="form.contract.endorsements.oef_81_included"
                        input-id="oef81-no"
                        :value="false"
                      />
                      <span>No</span>
                    </label>
                  </div>

                  <div v-if="form.contract.endorsements.oef_81_included" class="space-y-3">
                    <label class="flex items-center gap-2 text-sm text-surface-700 cursor-pointer">
                      <Checkbox
                        v-model="form.contract.endorsements.oef_81_same_as_section_1"
                        binary
                        input-id="oef81-same-sec1"
                      />
                      <span>Limits are the same as in Section 1</span>
                    </label>
                    <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div
                        v-if="!form.contract.endorsements.oef_81_same_as_section_1"
                        class="flex flex-col gap-1"
                      >
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                        >
                          O.E.F. 81 Limit
                        </label>
                        <InputNumber
                          v-model="form.contract.endorsements.oef_81_limit"
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="0"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </div>
                      <div class="flex flex-col gap-1">
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                        >
                          O.E.F. 81 Advance Premium
                        </label>
                        <InputNumber
                          v-model="form.contract.endorsements.oef_81_advance_premium"
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min="0"
                          :min-fraction-digits="2"
                          class="w-full tabular-nums"
                          size="small"
                        />
                      </div>
                    </div>
                  </div>
                </div>

                <div class="border-t border-surface-200 pt-3 space-y-3">
                  <h4 class="m-0 text-xs font-semibold uppercase tracking-wider text-surface-500">
                    Advance Premium Summary
                  </h4>
                  <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                        Minimum Retained Premium
                      </label>
                      <InputNumber
                        v-model="form.contract.premium_summary.minimum_retained_premium"
                        mode="currency"
                        currency="CAD"
                        locale="en-CA"
                        :min="0"
                        :min-fraction-digits="2"
                        class="w-full tabular-nums"
                      />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                        Total Advance Premium
                      </label>
                      <InputNumber
                        v-model="form.contract.premium_summary.total_advance_premium"
                        mode="currency"
                        currency="CAD"
                        locale="en-CA"
                        :min="0"
                        :min-fraction-digits="2"
                        class="w-full tabular-nums"
                      />
                      <div
                        v-if="calculatedAdvanceSum != null"
                        class="flex items-center justify-between text-xs text-surface-500"
                      >
                        <span class="tabular-nums">
                          Sum of sections: {{ formatCurrency(calculatedAdvanceSum) }}
                        </span>
                        <Button
                          label="Apply"
                          text
                          size="small"
                          class="!py-0 !px-1 text-xs"
                          @click="
                            form.contract.premium_summary.total_advance_premium =
                              calculatedAdvanceSum
                          "
                        />
                      </div>
                    </div>
                  </div>
                </div>
              </section>

              <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-3">
                <div>
                  <h3 class="m-0 text-sm font-semibold text-surface-900">
                    Lienholder / Mortgagee (Sections 4 &amp; 5)
                  </h3>
                  <p class="m-0 mt-0.5 text-xs text-surface-500">
                    Name and address of the lienholder or mortgagee to whom, jointly with the
                    applicant, loss under Sections 4 and 5 is payable.
                  </p>
                </div>

                <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div class="sm:col-span-2 flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                      Lienholder / Mortgagee Name
                    </label>
                    <AutoComplete
                      v-model="form.contract.lienholder.name"
                      :suggestions="lienholderSuggestions"
                      option-label="name"
                      placeholder="Search directory or type name..."
                      class="w-full"
                      input-class="w-full"
                      @complete="searchLienholders"
                      @item-select="selectLienholder"
                    />
                  </div>
                  <div class="sm:col-span-2 flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                      Street Address
                    </label>
                    <InputText v-model="form.contract.lienholder.address" class="w-full" />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                      City
                    </label>
                    <InputText v-model="form.contract.lienholder.city" class="w-full" />
                  </div>
                  <div class="grid grid-cols-2 gap-2">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                        Province
                      </label>
                      <InputText v-model="form.contract.lienholder.province" class="w-full" />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                        Postal Code
                      </label>
                      <InputText v-model="form.contract.lienholder.postal_code" class="w-full" />
                    </div>
                  </div>
                </div>
              </section>
            </div>
          </TabPanel>

          <!-- ─── TAB 5: HISTORY & REMARKS (ITEMS 6, 7, 8) ─────────────────── -->
          <TabPanel value="history-remarks" class="pt-4 space-y-5">
            <!-- Item 6: Prior Cancellation / Declination -->
            <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-3">
              <div>
                <h3 class="m-0 text-sm font-semibold text-surface-900">
                  6. Prior Cancellation, Declination or Refusal to Renew (3 Years)
                </h3>
                <p class="m-0 mt-0.5 text-xs text-surface-500">
                  Has any insurer cancelled, declined or refused to renew any insurance related to
                  the business of the applicant within the three years preceding this application?
                </p>
              </div>
              <div class="flex flex-wrap items-center gap-5">
                <label class="flex items-center gap-2 text-sm text-surface-700 cursor-pointer">
                  <RadioButton
                    v-model="form.contract.prior_insurance_history.cancelled_declined_refused"
                    input-id="item6-no"
                    :value="false"
                  />
                  <span>No</span>
                </label>
                <label class="flex items-center gap-2 text-sm text-surface-700 cursor-pointer">
                  <RadioButton
                    v-model="form.contract.prior_insurance_history.cancelled_declined_refused"
                    input-id="item6-yes"
                    :value="true"
                  />
                  <span>Yes</span>
                </label>
              </div>
              <div
                v-if="form.contract.prior_insurance_history.cancelled_declined_refused"
                class="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1"
              >
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Name of Insurer
                  </label>
                  <InputText
                    v-model="form.contract.prior_insurance_history.insurer_name"
                    class="w-full"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Policy Number
                  </label>
                  <InputText
                    v-model="form.contract.prior_insurance_history.policy_number"
                    class="w-full"
                  />
                </div>
                <div class="sm:col-span-2 flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Details
                  </label>
                  <Textarea
                    v-model="form.contract.prior_insurance_history.details"
                    rows="2"
                    auto-resize
                    class="w-full"
                  />
                </div>
              </div>
            </section>

            <!-- Item 7: 6-Year Losses / Claims History -->
            <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-3">
              <div class="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 class="m-0 text-sm font-semibold text-surface-900">
                    7. Accidents, Losses or Claims (Past 6 Years)
                  </h3>
                  <p class="m-0 mt-0.5 text-xs text-surface-500">
                    Particulars of all accidents, losses or claims arising out of the ownership, use
                    or operation of any automobile by the applicant or in connection with the
                    business within six years preceding this application.
                  </p>
                </div>
                <Button
                  label="Add Loss"
                  icon="pi pi-plus"
                  size="small"
                  severity="secondary"
                  outlined
                  @click="addLossRow"
                />
              </div>

              <div
                v-if="form.contract.losses.length === 0"
                class="text-sm text-surface-500 py-3 text-center border border-dashed border-surface-200 rounded-[2px]"
              >
                No losses recorded in the past 6 years.
              </div>

              <div v-else class="overflow-x-auto border border-surface-200 rounded-[2px]">
                <table class="w-full border-collapse text-xs">
                  <thead>
                    <tr class="bg-surface-50 border-b border-surface-200 text-left">
                      <th class="px-2 py-2 font-semibold uppercase tracking-wider text-surface-500 min-w-36">
                        Loss Date
                      </th>
                      <th class="px-2 py-2 font-semibold uppercase tracking-wider text-surface-500 min-w-24">
                        BI $
                      </th>
                      <th class="px-2 py-2 font-semibold uppercase tracking-wider text-surface-500 min-w-24">
                        PD $
                      </th>
                      <th class="px-2 py-2 font-semibold uppercase tracking-wider text-surface-500 min-w-24">
                        AB $
                      </th>
                      <th class="px-2 py-2 font-semibold uppercase tracking-wider text-surface-500 min-w-24">
                        DC-PD $
                      </th>
                      <th class="px-2 py-2 font-semibold uppercase tracking-wider text-surface-500 min-w-24">
                        UA $
                      </th>
                      <th class="px-2 py-2 font-semibold uppercase tracking-wider text-surface-500 min-w-24">
                        Coll Owned $
                      </th>
                      <th class="px-2 py-2 font-semibold uppercase tracking-wider text-surface-500 min-w-24">
                        Coll Cust. $
                      </th>
                      <th class="px-2 py-2 font-semibold uppercase tracking-wider text-surface-500 min-w-24">
                        Comp/SP Owned $
                      </th>
                      <th class="px-2 py-2 font-semibold uppercase tracking-wider text-surface-500 min-w-24">
                        Comp/SP Cust. $
                      </th>
                      <th class="px-2 py-2 font-semibold uppercase tracking-wider text-surface-500 min-w-44">
                        Particulars
                      </th>
                      <th class="px-2 py-2 w-10" />
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-surface-100">
                    <tr v-for="loss in form.contract.losses" :key="loss.id">
                      <td class="p-1.5">
                        <InputText v-model="loss.loss_date" type="date" size="small" class="w-full" />
                      </td>
                      <td class="p-1.5">
                        <InputNumber
                          v-model="loss.bi_amount"
                          :min="0"
                          :min-fraction-digits="0"
                          size="small"
                          input-class="w-20 tabular-nums"
                        />
                      </td>
                      <td class="p-1.5">
                        <InputNumber
                          v-model="loss.pd_amount"
                          :min="0"
                          :min-fraction-digits="0"
                          size="small"
                          input-class="w-20 tabular-nums"
                        />
                      </td>
                      <td class="p-1.5">
                        <InputNumber
                          v-model="loss.ab_amount"
                          :min="0"
                          :min-fraction-digits="0"
                          size="small"
                          input-class="w-20 tabular-nums"
                        />
                      </td>
                      <td class="p-1.5">
                        <InputNumber
                          v-model="loss.dcpd_amount"
                          :min="0"
                          :min-fraction-digits="0"
                          size="small"
                          input-class="w-20 tabular-nums"
                        />
                      </td>
                      <td class="p-1.5">
                        <InputNumber
                          v-model="loss.ua_amount"
                          :min="0"
                          :min-fraction-digits="0"
                          size="small"
                          input-class="w-20 tabular-nums"
                        />
                      </td>
                      <td class="p-1.5">
                        <InputNumber
                          v-model="loss.coll_owned_amount"
                          :min="0"
                          :min-fraction-digits="0"
                          size="small"
                          input-class="w-20 tabular-nums"
                        />
                      </td>
                      <td class="p-1.5">
                        <InputNumber
                          v-model="loss.coll_customer_amount"
                          :min="0"
                          :min-fraction-digits="0"
                          size="small"
                          input-class="w-20 tabular-nums"
                        />
                      </td>
                      <td class="p-1.5">
                        <InputNumber
                          v-model="loss.comp_sp_owned_amount"
                          :min="0"
                          :min-fraction-digits="0"
                          size="small"
                          input-class="w-20 tabular-nums"
                        />
                      </td>
                      <td class="p-1.5">
                        <InputNumber
                          v-model="loss.comp_sp_customer_amount"
                          :min="0"
                          :min-fraction-digits="0"
                          size="small"
                          input-class="w-20 tabular-nums"
                        />
                      </td>
                      <td class="p-1.5">
                        <InputText
                          v-model="loss.details"
                          size="small"
                          placeholder="Details"
                          class="w-full"
                        />
                      </td>
                      <td class="p-1.5 text-center">
                        <Button
                          icon="pi pi-trash"
                          text
                          rounded
                          size="small"
                          severity="danger"
                          aria-label="Remove loss row"
                          @click="removeLossRow(loss.id)"
                        />
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </section>

            <!-- Item 8: Most Recent Auto Insurance & Remarks -->
            <section class="rounded-[2px] border border-surface-200 bg-surface-0 p-4 space-y-4">
              <div>
                <h3 class="m-0 text-sm font-semibold text-surface-900">
                  8. Applicant's Most Recent Auto Insurance &amp; Remarks
                </h3>
              </div>

              <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Insurer
                  </label>
                  <InputText v-model="form.contract.recent_auto_insurance.insurer" class="w-full" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Policy #
                  </label>
                  <InputText
                    v-model="form.contract.recent_auto_insurance.policy_number"
                    class="w-full"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Expiry Date
                  </label>
                  <InputText
                    v-model="form.contract.recent_auto_insurance.expiry_date"
                    type="date"
                    class="w-full"
                  />
                </div>
              </div>

              <div class="border-t border-surface-200 pt-3 space-y-3">
                <div class="flex items-center justify-between gap-2">
                  <h4 class="m-0 text-xs font-semibold uppercase tracking-wider text-surface-500">
                    Remarks / Endorsements (e.g. OPCF 77)
                  </h4>
                  <Button
                    label="Add Remark"
                    icon="pi pi-plus"
                    size="small"
                    severity="secondary"
                    outlined
                    @click="addRemarkRow"
                  />
                </div>

                <div
                  v-if="form.contract.remarks.length === 0"
                  class="text-sm text-surface-500 py-2"
                >
                  No remarks added.
                </div>

                <div v-else class="space-y-2">
                  <div
                    v-for="remark in form.contract.remarks"
                    :key="remark.id"
                    class="grid grid-cols-1 sm:grid-cols-[120px_1fr_auto] gap-2 items-start"
                  >
                    <InputText
                      v-model="remark.item_no"
                      placeholder="Item No."
                      size="small"
                      class="w-full"
                    />
                    <Textarea
                      v-model="remark.text"
                      rows="1"
                      auto-resize
                      placeholder="Remark or endorsement (e.g. OPCF 77)"
                      class="w-full"
                    />
                    <Button
                      icon="pi pi-trash"
                      text
                      rounded
                      size="small"
                      severity="danger"
                      aria-label="Remove remark"
                      @click="removeRemarkRow(remark.id)"
                    />
                  </div>
                </div>
              </div>
            </section>
          </TabPanel>

          <slot name="extra-panels" />
        </TabPanels>
      </Tabs>
    </fieldset>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import AutoComplete from "primevue/autocomplete";
import Select from "primevue/select";
import Tabs from "primevue/tabs";
import Tab from "primevue/tab";
import TabList from "primevue/tablist";
import TabPanel from "primevue/tabpanel";
import TabPanels from "primevue/tabpanels";
import Textarea from "primevue/textarea";
import { useToast } from "primevue/usetoast";
import type { Account, AccountMember } from "@/services/accountsApi";
import { additionalInterestsApi, type AdditionalInterest } from "@/services/contactsApi";
import {
  policyRewriteApi,
  type PolicyRewriteAgreementOption,
  type PolicyRewriteQuote,
  type PolicyRewriteQuoteInput,
  type RewritePolicyInformation,
  type RewritePolicyInformationDraft,
  defaultRewritePolicyInformation,
} from "@/services/policyRewriteApi";
import PolicyInformationPanel from "./RewritePolicyInformationPanel.vue";
import RewriteHomePropertyField from "./RewriteHomePropertyField.vue";
import {
  homeReferenceApi,
  type RewriteHomeCatalogueItem,
  type RewriteHomeContract,
  type RewriteHomeCoverage,
  type RewriteHomeLocation,
  type RewriteHomeMortgage,
  type RewriteHomePolicyType,
  type RewriteHomeProperty,
  type RewriteHomeQuotePreview,
  normalizeRewriteHomeContract,
} from "../services/homeReferenceApi";

type HomePropertyDraft = RewriteHomeProperty & Record<string, string | number | boolean | null>;
type HomeCoverageDraft = RewriteHomeCoverage;
interface HomeLocationDraft {
  location_id: string;
  policy_type: RewriteHomePolicyType | null;
  property: HomePropertyDraft;
  coverages: HomeCoverageDraft[];
  mortgages: RewriteHomeMortgage[];
  allowedCoverageCodes?: string[];
}
interface HomeQuoteDraft {
  locations: HomeLocationDraft[];
  activeLocationId: string;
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
  quote?: PolicyRewriteQuote<RewriteHomeContract> | null;
  account: Account;
  assetCorrection?: boolean;
  changeDraft?: {
    save: (payload: PolicyRewriteQuoteInput<RewriteHomeContract>) => Promise<void>;
    issue?: (payload: PolicyRewriteQuoteInput<RewriteHomeContract>) => Promise<void>;
  };
}>();
const emit = defineEmits<{
  cancel: [];
  saved: [action?: "issue"];
  busy: [value: boolean];
  reload: [];
}>();

const policyTypes = [
  { value: "homeowner", label: "Homeowner" },
  { value: "condo", label: "Condo" },
  { value: "tenant", label: "Tenant" },
] satisfies Array<{ value: RewriteHomePolicyType; label: string }>;
const coverageStatuses: Array<{ value: RewriteHomeCoverage["status"]; label: string }> = [
  { value: "unknown", label: "Not determined" },
  { value: "included", label: "Included" },
  { value: "unavailable", label: "Not offered" },
];
const booleanOptions: Array<{ value: boolean | null; label: string }> = [
  { value: null, label: "Not recorded" },
  { value: true, label: "Yes" },
  { value: false, label: "No" },
];

function todayLocal() {
  const today = new Date();
  return new Date(today.getFullYear(), today.getMonth(), today.getDate());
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

function emptyProperty(): HomePropertyDraft {
  return {
    risk_address: null,
    risk_city: null,
    risk_province: null,
    risk_postal_code: null,
    year_built: null,
    construction_type: null,
    roof_type: null,
    roof_year: null,
    square_footage: null,
    num_stories: null,
    num_full_baths: null,
    num_half_baths: null,
    occupancy_type: null,
    structure_type: null,
    dwelling_occupied_since: null,
    mortgage_count: null,
    family_count: null,
    number_of_units: null,
    in_law_suite: null,
    basement_present: null,
    garage_type: null,
    garage_spaces: null,
    basement_area_sqft: null,
    finished_basement_percent: null,
    metres_to_hydrant: null,
    kilometres_to_firehall: null,
    coverage_type: null,
    single_limit: null,
    replacement_cost_guaranteed: null,
    dwelling_limit: null,
    detached_structures: null,
    improvements_limit: null,
    loss_assessment: null,
    unit_owners_protection: null,
    contents_limit: null,
    contents_deductible: null,
    additional_living: null,
    liability_limit: null,
    base_deductible: null,
    water_damage_deductible: null,
    all_risk_contents: null,
    all_peril_deductible: null,
  };
}

let locationIdSequence = 0;

function newLocationId() {
  if (typeof globalThis.crypto?.randomUUID === "function") {
    return globalThis.crypto.randomUUID();
  }
  locationIdSequence += 1;
  return `location-${Date.now()}-${locationIdSequence}`;
}

function emptyLocation(): HomeLocationDraft {
  return {
    location_id: newLocationId(),
    policy_type: null,
    property: emptyProperty(),
    coverages: [],
    mortgages: [],
  };
}

function toNumberOrNull(value: unknown): number | null {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value === "string" && value.trim() !== "") {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
}

function locationFromContract(location: RewriteHomeLocation): HomeLocationDraft {
  const property: HomePropertyDraft = {
    ...emptyProperty(),
    ...location.property,
    dwelling_limit: toNumberOrNull(location.property.dwelling_limit),
    detached_structures: toNumberOrNull(location.property.detached_structures),
    improvements_limit: toNumberOrNull(location.property.improvements_limit),
    loss_assessment: toNumberOrNull(location.property.loss_assessment),
    contents_limit: toNumberOrNull(location.property.contents_limit),
    contents_deductible: toNumberOrNull(location.property.contents_deductible),
    additional_living: toNumberOrNull(location.property.additional_living),
    liability_limit: toNumberOrNull(location.property.liability_limit),
    base_deductible:
      toNumberOrNull(location.property.base_deductible) ??
      toNumberOrNull(location.property.all_peril_deductible) ??
      toNumberOrNull(location.property.contents_deductible) ??
      toNumberOrNull(
        location.coverages.find((coverage) => coverage.code === "all_peril_deductible")?.deductible,
      ) ??
      null,
    water_damage_deductible: toNumberOrNull(location.property.water_damage_deductible),
    all_peril_deductible: toNumberOrNull(location.property.all_peril_deductible),
  };
  return {
    location_id: location.location_id,
    policy_type: location.policy_type,
    property,
    mortgages: (location.mortgages ?? []).map((mortgage) => ({ ...mortgage })),
    coverages: location.coverages
      .filter((coverage) => coverage.code !== "all_peril_deductible")
      .map((coverage) => ({
        ...coverage,
        code: coverage.code === "all_risk_contents" ? "other:all_risk_contents" : coverage.code,
        limit_amount: toNumberOrNull(coverage.limit_amount),
        deductible: toNumberOrNull(coverage.deductible),
        premium: toNumberOrNull(coverage.premium),
        source_pages: [...coverage.source_pages],
      })),
  };
}

function initialForm(quote?: PolicyRewriteQuote<RewriteHomeContract> | null): HomeQuoteDraft {
  const start = quote ? isoToDate(quote.start_date) : todayLocal();
  const contract = quote ? normalizeRewriteHomeContract(quote.contract_data) : null;
  const locations = contract?.locations.length
    ? contract.locations.map(locationFromContract)
    : [emptyLocation()];
  return {
    locations,
    activeLocationId: locations[0]!.location_id,
    startDate: start,
    expiryDate: quote ? isoToDate(quote.expiry_date) : initialExpiry(start),
    namedInsuredIds: quote?.named_insureds.map((member) => member.member_id) ?? [],
    policyNumber: quote?.policy_number ?? "",
    premium: quote?.premium ?? null,
    statementMonth: quote?.statement_month ?? "",
    notes: quote?.notes ?? "",
  };
}

const form = reactive<HomeQuoteDraft>(initialForm(props.quote));
const toast = useToast();
const mortgageSuggestions = ref<AdditionalInterest[]>([]);
const activeLocation = computed(() =>
  form.locations.find((location) => location.location_id === form.activeLocationId)!,
);
const policyType = computed<RewriteHomePolicyType | null>({
  get: () => activeLocation.value.policy_type,
  set: (value) => {
    activeLocation.value.policy_type = value;
  },
});
const allLocationsHaveTypes = computed(() =>
  form.locations.every((location) => location.policy_type !== null),
);
const initialLocationIdsWithType = computed(() => {
  const contract = props.quote ? normalizeRewriteHomeContract(props.quote.contract_data) : null;
  return new Set(
    (contract?.locations ?? [])
      .filter((location) => location.policy_type !== null)
      .map((location) => location.location_id),
  );
});
const hasOnlyUnrecordedEmptyLocation = computed(
  () =>
    Boolean(props.changeDraft) &&
    form.locations.length === 1 &&
    form.locations[0]!.policy_type === null &&
    locationIsEmpty(form.locations[0]!),
);
const locationTypeReady = computed(
  () =>
    hasOnlyUnrecordedEmptyLocation.value ||
    (allLocationsHaveTypes.value &&
      Boolean(policyType.value) &&
      Boolean(catalogue.value) &&
      catalogue.value?.selected_policy_type === policyType.value),
);
const locationOptions = computed(() =>
  form.locations.map((location, index) => {
    const address = location.property.risk_address?.trim();
    const typeLabel = policyTypes.find((item) => item.value === location.policy_type)?.label;
    return {
      label: `Location ${index + 1} · ${address || typeLabel || "New location"}`,
      value: location.location_id,
    };
  }),
);
const catalogue = ref<Awaited<ReturnType<typeof homeReferenceApi.getCoverageCatalogue>> | null>(
  null,
);
const agreements = ref<PolicyRewriteAgreementOption[]>([]);
const agreementId = ref<number | null>(props.quote?.commission_agreement_id ?? null);
const refreshAccountAddress = ref(false);
const information = ref<RewritePolicyInformation>({
  ...defaultRewritePolicyInformation(),
  ...props.quote?.policy_information,
});
const companyId = ref<number | null>(props.quote?.insurance_company_id ?? null);
const loadingCatalogue = ref(false);
const loadingOptions = ref(false);
const importing = ref(false);
const saving = ref(false);
const conflict = ref(false);
const activeTab = ref("policy-information");
const formError = ref("");
const optionError = ref("");
const importError = ref("");
const importWarnings = ref<string[]>([]);
const importPreview = ref<RewriteHomeQuotePreview | null>(null);
const locationToRemove = ref<string | null>(null);
const importPolicyTypeLabel = computed(() => {
  const policyType = importPreview.value?.policy_type;
  return policyTypes.find((item) => item.value === policyType)?.label ?? "";
});
const pdfInput = ref<HTMLInputElement | null>(null);
let catalogueRequest = 0;
let optionsRequest = 0;
let mortgageSearchSeq = 0;
let suppressCatalogueWatch = false;

const selectedAgreement = computed(
  () => agreements.value.find((agreement) => agreement.id === agreementId.value) ?? null,
);
const eligibleAgreements = computed(() =>
  agreements.value.filter((agreement) => agreement.eligible),
);
const policyInformationDraft = computed<RewritePolicyInformationDraft>({
  get: () => ({
    ...information.value,
    policy_number: form.policyNumber,
    insurance_company_id: companyId.value,
    start_date: dateToIso(form.startDate),
    expiry_date: dateToIso(form.expiryDate),
    premium: form.premium,
    named_insured_ids: [...form.namedInsuredIds],
  }),
  set: (value) => {
    const {
      policy_number,
      insurance_company_id,
      start_date,
      expiry_date,
      premium,
      named_insured_ids,
      ...addresses
    } = value;
    form.policyNumber = policy_number;
    form.startDate = start_date ? isoToDate(start_date) : new Date(NaN);
    form.expiryDate = expiry_date ? isoToDate(expiry_date) : new Date(NaN);
    form.premium = premium;
    form.namedInsuredIds = [...named_insured_ids];
    information.value = addresses;
    if (companyId.value !== insurance_company_id) {
      companyId.value = insurance_company_id;
      agreementId.value = null;
      const choices = eligibleAgreements.value.filter(
        (item) => item.insurance_company_id === insurance_company_id,
      );
      if (choices.length === 1) agreementId.value = choices[0].id;
    }
  },
});
const companyChoices = computed(() => {
  const choices = new Map(
    agreements.value.map((item) => [
      item.insurance_company_id,
      { id: item.insurance_company_id, name: item.insurance_company_name ?? "Unnamed insurer" },
    ]),
  );
  if (props.quote && !choices.has(props.quote.insurance_company_id)) {
    choices.set(props.quote.insurance_company_id, {
      id: props.quote.insurance_company_id,
      name: props.quote.insurance_company_name ?? "Previously selected insurer",
    });
  }
  return [...choices.values()];
});
const agreementOptions = computed(() =>
  agreements.value
    .filter((agreement) => !companyId.value || agreement.insurance_company_id === companyId.value)
    .map((agreement) => ({
      label: [
        agreement.insurance_company_name,
        agreement.line_of_business_name,
        agreement.label,
        `${(agreement.commission_rate * 100).toFixed(2)}%`,
        agreement.eligible ? "" : "(not eligible)",
      ]
        .filter(Boolean)
        .join(" · "),
      value: agreement.id,
      disabled: !agreement.eligible,
    })),
);
const propertyFields = computed(
  () => catalogue.value?.property_fields.filter((field) => field.key) ?? [],
);
const riskAddressKeys = ["risk_address", "risk_city", "risk_province", "risk_postal_code"];
const baseHomeInformationKeys = [
  "replacement_cost_guaranteed",
  "occupancy_type",
  "dwelling_occupied_since",
  "family_count",
  "metres_to_hydrant",
  "kilometres_to_firehall",
];
const riskAddressFields = computed(() => fieldsInOrder(riskAddressKeys));
const baseHomeInformationFields = computed(() => fieldsInOrder(baseHomeInformationKeys));
const remainingPropertyFields = computed(() => {
  const groupedKeys = new Set([...riskAddressKeys, ...baseHomeInformationKeys]);
  return propertyFields.value.filter((field) => !groupedKeys.has(field.key ?? ""));
});
const policyFields = computed(
  () => catalogue.value?.policy_fields.filter((field) => field.key) ?? [],
);
const coverageItems = computed(() => catalogue.value?.coverages ?? []);
const isRentalProperty = computed(
  () => activeLocation.value.property.occupancy_type === "rental_property",
);
const endorsementItems = computed(() => catalogue.value?.endorsements ?? []);
const endorsementCodes = computed(
  () => new Set(endorsementItems.value.map(coverageCode).filter((code): code is string => !!code)),
);
const extraCoverages = computed(() =>
  activeLocation.value.coverages.filter((coverage) => coverage.code.startsWith("other:")),
);
const busy = computed(
  () => saving.value || importing.value || loadingCatalogue.value || loadingOptions.value,
);
const saveAction = ref<"draft" | "issue">("draft");

function coverageCode(item: RewriteHomeCatalogueItem) {
  return item.source_code ?? item.code ?? item.key ?? null;
}

function coverageDisplayLabel(item: RewriteHomeCatalogueItem) {
  return coverageCode(item) === "additional_living" && isRentalProperty.value
    ? "Rental Income"
    : item.label;
}

function coverageFor(item: RewriteHomeCatalogueItem) {
  const code = coverageCode(item);
  if (!code) return null;
  return activeLocation.value.coverages.find((coverage) => coverage.code === code) ?? null;
}

const propertyLimitByCoverage: Record<string, string> = {
  dwelling: "dwelling_limit",
  detached_structures: "detached_structures",
  contents: "contents_limit",
  additional_living: "additional_living",
  liability: "liability_limit",
  improvements: "improvements_limit",
  loss_assessment: "loss_assessment",
};

function addCatalogueRows(result: NonNullable<typeof catalogue.value>) {
  const endorsementCodes = new Set(
    result.endorsements.map(coverageCode).filter((code): code is string => !!code),
  );
  const allowedCodes = new Set(
    [...result.coverages, ...result.endorsements]
      .map(coverageCode)
      .filter((code): code is string => !!code),
  );
  activeLocation.value.allowedCoverageCodes = [...allowedCodes];
  const byCode = new Map(
    activeLocation.value.coverages.map((coverage) => [coverage.code, coverage]),
  );
  for (const item of [...result.coverages, ...result.endorsements]) {
    const code = coverageCode(item);
    if (!code) continue;
    const required = item.required === true;
    const propertyKey = propertyLimitByCoverage[code];
    const propertyLimit = propertyKey ? numberFieldValue(propertyKey) : null;
    const existing = byCode.get(code);
    if (existing) {
      if (required) existing.status = "included";
      else if (endorsementCodes.has(code) && existing.status !== "included") {
        existing.status = "unavailable";
      }
      if (existing.limit_amount == null && propertyLimit != null) {
        existing.limit_amount = propertyLimit;
      }
      continue;
    }
    const row: HomeCoverageDraft = {
      code,
      label:
        code === "additional_living" &&
        activeLocation.value.property.occupancy_type === "rental_property"
          ? "Rental Income"
          : item.label,
      status: required ? "included" : endorsementCodes.has(code) ? "unavailable" : "unknown",
      limit_amount: propertyLimit,
      deductible: null,
      premium: null,
      source_pages: [],
    };
    activeLocation.value.coverages.push(row);
    byCode.set(code, row);
  }
}

async function loadCatalogue(policyType: RewriteHomePolicyType | null) {
  const currentRequest = ++catalogueRequest;
  loadingCatalogue.value = true;
  formError.value = "";
  try {
    const result = await homeReferenceApi.getCoverageCatalogue(policyType ?? undefined);
    if (catalogueRequest !== currentRequest) return result;
    catalogue.value = result;
    if (policyType) addCatalogueRows(result);
    return result;
  } catch (cause: unknown) {
    if (catalogueRequest !== currentRequest) return null;
    const response = cause as { response?: { data?: { message?: string } } };
    formError.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not load Home coverage definitions.");
    catalogue.value = null;
    return null;
  } finally {
    if (catalogueRequest === currentRequest) loadingCatalogue.value = false;
  }
}

async function loadOptions() {
  const currentRequest = ++optionsRequest;
  if (props.quote?.renewal_of_id) {
    const saved = props.quote;
    const rawRate = Number(saved.commission_basis?.company?.rate);
    agreements.value = [
      {
        id: saved.commission_agreement_id,
        insurance_company_id: saved.insurance_company_id,
        insurance_company_name: saved.insurance_company_name,
        line_of_business_id: saved.line_of_business_id,
        line_of_business_name: saved.line_of_business_name,
        label: saved.commission_basis?.company?.label ?? "Renewal Agreement",
        commission_rate: Number.isFinite(rawRate) ? rawRate : 0,
        eligible: true,
        eligibility_error: null,
      },
    ];
    agreementId.value = saved.commission_agreement_id;
    companyId.value = saved.insurance_company_id;
    optionError.value = "";
    loadingOptions.value = false;
    return;
  }
  const startDate = dateToIso(form.startDate);
  if (!startDate) {
    agreements.value = [];
    optionError.value = "Enter a valid effective date to load insurer agreements.";
    return;
  }
  loadingOptions.value = true;
  optionError.value = "";
  try {
    const result = await policyRewriteApi.quoteOptions(props.customerCode, startDate, "home");
    if (optionsRequest !== currentRequest) return;
    agreements.value = result.agreements;
    if (
      agreementId.value != null &&
      !result.agreements.some((agreement) => agreement.id === agreementId.value)
    ) {
      agreementId.value = null;
    }
    if (!agreementId.value && eligibleAgreements.value.length === 1) {
      agreementId.value = eligibleAgreements.value[0]?.id ?? null;
    }
  } catch (cause: unknown) {
    if (optionsRequest !== currentRequest) return;
    const response = cause as { response?: { data?: { message?: string } } };
    optionError.value =
      response.response?.data?.message ?? "Could not load Home insurer agreements.";
    agreements.value = [];
  } finally {
    if (optionsRequest === currentRequest) loadingOptions.value = false;
  }
}

watch(
  () => [form.activeLocationId, activeLocation.value.policy_type] as const,
  ([, value]) => {
    if (suppressCatalogueWatch) return;
    void loadCatalogue(value);
  },
);
watch(
  () => dateToIso(form.startDate),
  () => {
    if (!props.changeDraft) void loadOptions();
  },
);
watch(busy, (value) => emit("busy", value));
watch(agreementId, () => {
  if (selectedAgreement.value) companyId.value = selectedAgreement.value.insurance_company_id;
});
onMounted(() => {
  void loadCatalogue(policyType.value);
  if (!props.changeDraft) void loadOptions();
});

function fieldValue(key: string) {
  return activeLocation.value.property[key] ?? null;
}

function numberFieldValue(key: string) {
  return toNumberOrNull(activeLocation.value.property[key]);
}

function setFieldValue(key: string, value: string | number | boolean | null) {
  if (key === "dwelling_occupied_since" && typeof value === "string" && !value.trim()) {
    activeLocation.value.property[key] = null;
    return;
  }
  activeLocation.value.property[key] = value;
}

function propertyFieldLabel(field: RewriteHomeCatalogueItem) {
  const labels: Record<string, string> = {
    replacement_cost_guaranteed: "Guaranteed Replacement Cost",
    occupancy_type: "Occupancy Type",
    dwelling_occupied_since: "Occupied Since",
    family_count: "Number of Families",
  };
  return labels[field.key ?? ""] ?? field.label;
}

function fieldsInOrder(keys: string[]) {
  const fields = new Map(propertyFields.value.map((field) => [field.key, field]));
  return keys.flatMap((key) => {
    const field = fields.get(key);
    return field ? [field] : [];
  });
}

function mortgageHasDetails(mortgage: RewriteHomeMortgage) {
  return [
    mortgage.name,
    mortgage.address,
    mortgage.city,
    mortgage.province,
    mortgage.postal_code,
  ].some((value) => value?.trim());
}

function addMortgage() {
  activeLocation.value.mortgages.push({
    name: "",
    address: null,
    city: null,
    province: null,
    postal_code: null,
  });
}

function removeMortgage(index: number) {
  activeLocation.value.mortgages.splice(index, 1);
}

async function searchMortgageCompanies(event: { query: string }) {
  const seq = ++mortgageSearchSeq;
  try {
    const result = await additionalInterestsApi.list({ search: event.query, per_page: 20 });
    if (seq !== mortgageSearchSeq) return;
    mortgageSuggestions.value = result.data;
  } catch (error: unknown) {
    if (seq !== mortgageSearchSeq) return;
    mortgageSuggestions.value = [];
    const response = error as { response?: { data?: { message?: string } } };
    toast.add({
      severity: "error",
      summary: "Could not load mortgage companies",
      detail:
        response.response?.data?.message ?? "Try the search again or enter the name manually.",
      life: 5000,
    });
  }
}

function updateMortgageName(index: number, value: unknown) {
  if (typeof value === "string") {
    const current = activeLocation.value.mortgages[index]!;
    if (current.name !== value) {
      current.name = value;
      current.address = null;
      current.city = null;
      current.province = null;
      current.postal_code = null;
    }
  }
}

function selectMortgageCompany(index: number, interest: AdditionalInterest) {
  const address = [interest.address1, interest.address2].filter(Boolean).join(", ");
  activeLocation.value.mortgages[index] = {
    name: interest.name,
    address: address || null,
    city: interest.city,
    province: interest.province,
    postal_code: interest.postal_code,
  };
}

function mortgagePayload(location: HomeLocationDraft) {
  const incomplete = location.mortgages.some(
    (mortgage) => mortgageHasDetails(mortgage) && !mortgage.name.trim(),
  );
  if (incomplete) {
    form.activeLocationId = location.location_id;
    activeTab.value = "property";
    throw new Error("Enter a mortgage company name for each mortgage with details.");
  }
  return location.mortgages
    .filter((mortgage) => mortgage.name.trim())
    .map((mortgage) => ({
      name: mortgage.name.trim(),
      address: mortgage.address?.trim() || null,
      city: mortgage.city?.trim() || null,
      province: mortgage.province?.trim() || null,
      postal_code: mortgage.postal_code?.trim() || null,
    }));
}

function coverageValue(row: HomeCoverageDraft, key: "limit_amount" | "deductible") {
  return toNumberOrNull(row[key]);
}

function updateCoverageValue(
  code: string,
  key: "limit_amount" | "deductible",
  value: number | null,
) {
  const row = activeLocation.value.coverages.find((coverage) => coverage.code === code);
  if (row) row[key] = value;
  const propertyKey = propertyLimitByCoverage[code];
  if (propertyKey && key === "limit_amount") {
    activeLocation.value.property[propertyKey] = value;
  }
}

const deductibleValues = [500, 1000, 1500, 2000, 2500, 5000];

function formatCurrency(value: number) {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    maximumFractionDigits: 0,
  }).format(value);
}

function policyFieldOptions(field: RewriteHomeCatalogueItem) {
  const options = [
    { label: field.empty_label ?? "Not recorded", value: null },
    ...(field.values ?? []).map((value) => ({ label: formatCurrency(value), value })),
  ];
  const current = numberFieldValue(field.key ?? "");
  if (current != null && !options.some((option) => option.value === current)) {
    options.push({ label: `${formatCurrency(current)} (from source)`, value: current });
  }
  return options;
}

function deductibleOptions(row: HomeCoverageDraft) {
  const base = numberFieldValue("base_deductible");
  const current = toNumberOrNull(row.deductible);
  const options: Array<{ label: string; value: number | null }> = [
    {
      label:
        base == null
          ? "Use base deductible (not recorded)"
          : `Use base deductible (${formatCurrency(base)})`,
      value: null,
    },
    ...deductibleValues.map((value) => ({ label: formatCurrency(value), value })),
  ];
  if (current != null && !options.some((option) => option.value === current)) {
    options.push({
      label: `${formatCurrency(current)} (from source)`,
      value: current,
    });
  }
  return options;
}

function limitOptions(item: RewriteHomeCatalogueItem, row: HomeCoverageDraft) {
  const current = toNumberOrNull(row.limit_amount);
  const options: Array<{ label: string; value: number | null }> = [
    { label: "Not recorded", value: null },
    ...(item.limit_presets ?? []).map((value) => ({ label: formatCurrency(value), value })),
  ];
  if (current != null && !options.some((option) => option.value === current)) {
    options.push({
      label: `${formatCurrency(current)} (from source)`,
      value: current,
    });
  }
  return options;
}

function updateCoverageStatus(code: string, value: string | null | undefined) {
  if (value !== "unknown" && value !== "included" && value !== "unavailable") return;
  const row = activeLocation.value.coverages.find((coverage) => coverage.code === code);
  if (row) row.status = value;
}

function updateEndorsementStatus(code: string, taken: unknown) {
  if (typeof taken !== "boolean") return;
  updateCoverageStatus(code, taken ? "included" : "unavailable");
}

function locationIsEmpty(location: HomeLocationDraft) {
  if (location.mortgages.length) return false;
  if (Object.values(location.property).some((value) => value !== null && value !== "")) {
    return false;
  }
  if (!location.coverages.length) return true;
  if (catalogue.value?.selected_policy_type !== location.policy_type) return false;
  const definitions = [...catalogue.value.coverages, ...catalogue.value.endorsements];
  return location.coverages.every((coverage) => {
    const definition = definitions.find((item) => coverageCode(item) === coverage.code);
    const defaultStatus = definition?.required
      ? "included"
      : endorsementCodes.value.has(coverage.code)
        ? "unavailable"
        : "unknown";
    return (
      coverage.status === defaultStatus &&
      coverage.limit_amount == null &&
      coverage.deductible == null &&
      coverage.premium == null &&
      coverage.source_pages.length === 0 &&
      !coverage.notes
    );
  });
}

function addLocation() {
  const location = emptyLocation();
  form.locations.push(location);
  form.activeLocationId = location.location_id;
  locationToRemove.value = null;
}

function requestRemoveLocation() {
  if (form.locations.length > 1) locationToRemove.value = activeLocation.value.location_id;
}

function removeLocation() {
  const locationId = locationToRemove.value;
  if (!locationId || form.locations.length <= 1) return;
  const index = form.locations.findIndex((location) => location.location_id === locationId);
  if (index < 0) {
    locationToRemove.value = null;
    return;
  }
  const [removed] = form.locations.splice(index, 1);
  if (form.activeLocationId === removed?.location_id) {
    form.activeLocationId =
      form.locations[Math.max(0, index - 1)]?.location_id ?? form.locations[0]!.location_id;
  }
  locationToRemove.value = null;
}

function parseImportedCoverage(
  row: RewriteHomeCoverage,
  allowedCodes: Set<string>,
): HomeCoverageDraft {
  const code = allowedCodes.has(row.code)
    ? row.code
    : row.code.startsWith("other:")
      ? row.code
      : `other:${row.code}`;
  return { ...row, code, source_pages: [...row.source_pages] };
}

async function importPdf(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = "";
  if (!file) return;
  importError.value = "";
  importWarnings.value = [];
  importing.value = true;
  try {
    importPreview.value = await homeReferenceApi.parseQuote(file);
  } catch (cause: unknown) {
    const response = cause as { response?: { data?: { message?: string } } };
    importError.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not parse this Home quote PDF.");
  } finally {
    importing.value = false;
  }
}

async function applyImport() {
  const preview = importPreview.value;
  if (!preview) return;
  const targetLocation =
    props.assetCorrection || locationIsEmpty(activeLocation.value)
      ? activeLocation.value
      : emptyLocation();
  const isNewLocation = !form.locations.includes(targetLocation);
  const firstLocationImport = form.locations.length === 1 && !isNewLocation;
  if (isNewLocation) form.locations.push(targetLocation);
  const policyType = preview.policy_type ?? targetLocation.policy_type;
  suppressCatalogueWatch = true;
  let importCatalogue: Awaited<ReturnType<typeof homeReferenceApi.getCoverageCatalogue>> | null =
    null;
  try {
    form.activeLocationId = targetLocation.location_id;
    targetLocation.policy_type = policyType;
    importCatalogue =
      catalogue.value?.selected_policy_type === policyType
        ? catalogue.value
        : await loadCatalogue(policyType);
  } finally {
    suppressCatalogueWatch = false;
  }
  if (!importCatalogue) {
    formError.value = "Load the Home coverage definitions before applying this import.";
    return;
  }
  const allowedCodes = new Set(
    [...importCatalogue.coverages, ...importCatalogue.endorsements]
      .map(coverageCode)
      .filter((code): code is string => !!code),
  );
  const importedCodes = new Set(preview.coverages.map((row) => row.code));
  targetLocation.property = { ...targetLocation.property, ...preview.property };
  targetLocation.coverages = preview.coverages.map((row) =>
    parseImportedCoverage(row, allowedCodes),
  );
  if (policyType) addCatalogueRows(importCatalogue);
  if (firstLocationImport && !props.assetCorrection) {
    if (preview.term.effective_date) form.startDate = isoToDate(preview.term.effective_date);
    if (preview.term.expiry_date) form.expiryDate = isoToDate(preview.term.expiry_date);
    if (preview.premium.annual != null) form.premium = preview.premium.annual;
  }
  const missingRequired = policyType
    ? importCatalogue.coverages
        .filter((item) => item.required)
        .filter((item) => {
          const code = coverageCode(item);
          return !!code && !importedCodes.has(code);
        })
        .map((item) => item.label)
    : [];
  importWarnings.value = [
    ...preview.warnings,
    ...(missingRequired.length
      ? [
          `Required coverages not found in the PDF were added as Included with no amount assumed: ${missingRequired.join(", ")}. Review them against the source.`,
        ]
      : []),
  ];
  importPreview.value = null;
  activeTab.value = "property";
  formError.value = "";
}

function payload(): PolicyRewriteQuoteInput<RewriteHomeContract> {
  const omitEmptyUnrecordedLocation = hasOnlyUnrecordedEmptyLocation.value;
  if (!omitEmptyUnrecordedLocation) {
    if (!allLocationsHaveTypes.value) {
      activeTab.value = "property";
      throw new Error("Choose a Home policy type for every insured location before saving.");
    }
    if (!policyType.value) {
      activeTab.value = "property";
      throw new Error("Choose Homeowner, Condo, or Tenant before saving.");
    }
    if (!catalogue.value || catalogue.value.selected_policy_type !== policyType.value) {
      throw new Error("Load the Home coverage definitions before saving.");
    }
  }
  if (!props.changeDraft && !selectedAgreement.value?.eligible) {
    throw new Error("Select an eligible Home insurer agreement.");
  }
  if (props.changeDraft && !props.quote) {
    throw new Error("Reload the issued Home policy before editing a change.");
  }
  const agreement = selectedAgreement.value;
  const source = props.quote;
  const insuranceCompanyId = agreement?.insurance_company_id ?? source?.insurance_company_id;
  const lineOfBusinessId = agreement?.line_of_business_id ?? source?.line_of_business_id;
  const commissionAgreementId = agreement?.id ?? source?.commission_agreement_id;
  if (insuranceCompanyId == null || lineOfBusinessId == null || commissionAgreementId == null) {
    throw new Error("Select an eligible Home insurer agreement.");
  }
  return {
    insurance_company_id: insuranceCompanyId,
    line_of_business_id: lineOfBusinessId,
    commission_agreement_id: commissionAgreementId,
    start_date: dateToIso(form.startDate),
    expiry_date: dateToIso(form.expiryDate),
    named_insured_ids: [...form.namedInsuredIds],
    contract_data: {
      schema_version: 2,
      locations: omitEmptyUnrecordedLocation
        ? []
        : form.locations.map((location) => {
        const covByCode = new Map(location.coverages.map((coverage) => [coverage.code, coverage]));
        const syncedLimit = (code: string) => {
          const row = covByCode.get(code);
          return row && row.status === "included" ? row.limit_amount : null;
        };
        const uopRow = covByCode.get("unit_owners_protection");
        const isHomeowner = location.policy_type === "homeowner";
        const isCondo = location.policy_type === "condo";
        const isRental = location.property.occupancy_type === "rental_property";
        const occupiedSince =
          typeof location.property.dwelling_occupied_since === "string" &&
          !location.property.dwelling_occupied_since.trim()
            ? null
            : location.property.dwelling_occupied_since;
        return {
          location_id: location.location_id,
          policy_type: location.policy_type!,
          property: {
            ...location.property,
            dwelling_occupied_since: occupiedSince,
            dwelling_limit: isHomeowner ? syncedLimit("dwelling") : null,
            detached_structures: isHomeowner ? syncedLimit("detached_structures") : null,
            contents_limit: syncedLimit("contents"),
            additional_living: syncedLimit("additional_living"),
            liability_limit: syncedLimit("liability"),
            improvements_limit: isCondo ? syncedLimit("improvements") : null,
            loss_assessment: isCondo ? syncedLimit("loss_assessment") : null,
            unit_owners_protection: isCondo
              ? uopRow?.status === "included"
                ? true
                : uopRow?.status === "unavailable"
                  ? false
                  : (location.property.unit_owners_protection ?? null)
              : null,
            contents_deductible: null,
            all_peril_deductible: null,
            all_risk_contents: null,
          },
          mortgages: mortgagePayload(location),
          coverages: location.coverages
            .filter(
              (coverage) =>
                !location.allowedCoverageCodes ||
                location.allowedCoverageCodes.includes(coverage.code) ||
                coverage.code.startsWith("other:"),
            )
            .map((coverage) => ({
              ...coverage,
              label:
                coverage.code === "additional_living"
                  ? isRental
                    ? "Rental Income"
                    : "Additional Living Expenses"
                  : coverage.label,
              limit_amount: coverage.status === "unavailable" ? null : coverage.limit_amount,
              deductible: coverage.status === "unavailable" ? null : coverage.deductible,
              premium: coverage.status === "unavailable" ? null : coverage.premium,
              source_pages: [...coverage.source_pages],
            })),
        };
      }),
    },
    // Home risk location lives on the Property tab, not in policy information (unless correcting assets).
    policy_information: props.assetCorrection
      ? { ...information.value }
      : {
          ...information.value,
          risk_same_as_mailing: true,
          risk_address1: null,
          risk_address2: null,
          risk_city: null,
          risk_province: null,
          risk_postal_code: null,
        },
    ...(refreshAccountAddress.value ? { refresh_account_address: true } : {}),
    policy_number: props.changeDraft
      ? (source?.policy_number ?? null)
      : form.policyNumber.trim() || null,
    premium: props.changeDraft ? (source?.premium ?? null) : form.premium,
    statement_month: props.changeDraft
      ? (source?.statement_month ?? null)
      : form.statementMonth || null,
    notes: props.changeDraft ? (source?.notes ?? null) : form.notes.trim() || null,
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
  let quotePayload: PolicyRewriteQuoteInput<RewriteHomeContract>;
  try {
    quotePayload = payload();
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
      response?: { status?: number; data?: { message?: string; details?: unknown } };
    };
    conflict.value = response.response?.status === 409;
    formError.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not save this Home quote.");
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <slot name="heading" />
      <div class="flex flex-wrap items-center justify-end gap-2">
        <input
          ref="pdfInput"
          type="file"
          accept=".pdf,application/pdf"
          class="hidden"
          aria-label="Home quote PDF"
          :disabled="busy"
          @change="importPdf"
        />
        <Button
          v-if="!changeDraft || assetCorrection"
          label="Import from PDF"
          icon="pi pi-upload"
          severity="secondary"
          outlined
          size="small"
          :loading="importing"
          :disabled="busy"
          @click="pdfInput?.click()"
        />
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
          :disabled="
            busy ||
            conflict ||
            !locationTypeReady ||
            (!changeDraft && !selectedAgreement?.eligible)
          "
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
          :disabled="busy || conflict || !locationTypeReady"
          @click="save('issue')"
        />
      </div>
    </div>

    <Message v-if="importError" severity="error" :closable="false">{{ importError }}</Message>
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
    <Message v-if="importWarnings.length" severity="warn" :closable="false">
      <p class="m-0 mb-2">Review the imported details; extraction can be incomplete.</p>
      <ul class="m-0 pl-4">
        <li v-for="warning in importWarnings" :key="warning">{{ warning }}</li>
      </ul>
    </Message>

    <section
      v-if="importPreview"
      class="im-panel space-y-3 p-4"
      aria-label="Home quote import preview"
    >
      <div>
        <h3 class="m-0 text-sm font-semibold text-surface-900">PDF import preview</h3>
        <p class="m-0 mt-1 text-sm text-surface-700">
          {{ importPreview.carrier || "Carrier not identified" }}
          <span v-if="importPreview.policy_type"> · {{ importPolicyTypeLabel }} </span>
          · {{ importPreview.coverages.length }} coverage item(s)
        </p>
        <p v-if="assetCorrection" class="m-0 mt-2 text-sm text-surface-700">
          Applying replaces the selected location's property details and coverages, keeping its
          location identity and mortgages. Other locations, policy information, premium and
          commission are unchanged. Review the assets before saving.
        </p>
        <p v-else class="m-0 mt-2 text-sm text-surface-700">
          Applying adds the extracted property as a location without replacing existing locations.
          Term and annual premium are filled only when importing the first location. It does not
          save the quote or select an insurer agreement.
        </p>
      </div>
      <div class="flex flex-wrap gap-x-5 gap-y-1 text-sm tabular-nums text-surface-700">
        <span>Annual premium: {{ importPreview.premium.annual ?? "Not identified" }}</span>
        <span>Tax: {{ importPreview.premium.tax ?? "Not identified" }}</span>
        <span>Total: {{ importPreview.premium.total ?? "Not identified" }}</span>
      </div>
      <Message v-if="importPreview.warnings.length" severity="warn" :closable="false">
        <ul class="m-0 pl-4">
          <li v-for="warning in importPreview.warnings" :key="warning">{{ warning }}</li>
        </ul>
      </Message>
      <div class="flex flex-wrap gap-2">
        <Button
          label="Apply extracted details"
          icon="pi pi-check"
          size="small"
          :disabled="busy"
          @click="applyImport"
        />
        <Button
          label="Discard preview"
          severity="secondary"
          text
          size="small"
          :disabled="busy"
          @click="importPreview = null"
        />
      </div>
    </section>

    <fieldset :disabled="busy" class="m-0 min-w-0 border-0 p-0">
      <Tabs v-model:value="activeTab">
        <TabList class="overflow-x-auto">
          <Tab value="policy-information">Policy Information</Tab>
          <Tab value="property">Property</Tab>
          <slot name="extra-tabs" />
        </TabList>
        <TabPanels>
          <TabPanel value="policy-information" class="pt-4">
            <PolicyInformationPanel
              v-model="policyInformationDraft"
              v-model:refresh-account-address="refreshAccountAddress"
              :account="account"
              :members="members"
              :company-choices="companyChoices"
              :saved-addresses="quote?.resolved_addresses ?? null"
              :locked-identity="!!changeDraft"
              :locked-insureds="assetCorrection"
              :renewal-identity="!!quote?.renewal_of_id"
              :hide-risk-address="!assetCorrection"
              @save-draft="save()"
            >
              <template #agreement>
                <div class="flex flex-col gap-1">
                  <label
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                    >Insurer agreement</label
                  >
                  <Select
                    v-model="agreementId"
                    :options="agreementOptions"
                    option-label="label"
                    option-value="value"
                    option-disabled="disabled"
                    placeholder="Select an eligible insurer agreement"
                    :loading="loadingOptions"
                    :disabled="!!changeDraft || !!quote?.renewal_of_id"
                    class="w-full"
                  />
                  <p v-if="optionError" class="text-sm text-red-700 m-0">{{ optionError }}</p>
                  <Button
                    v-if="optionError"
                    label="Retry agreements"
                    text
                    size="small"
                    :loading="loadingOptions"
                    @click="loadOptions"
                  />
                  <p
                    v-else-if="selectedAgreement && !selectedAgreement.eligible"
                    class="text-sm text-red-700 m-0"
                  >
                    {{ selectedAgreement.eligibility_error || "This agreement is not eligible." }}
                  </p>
                  <p
                    v-else-if="!loadingOptions && !eligibleAgreements.length"
                    class="text-sm text-amber-700 m-0"
                  >
                    No eligible Home {{ quote?.renewal_of_id ? "RWL" : "NBS" }} agreement chain
                    applies to this account and date.
                  </p>
                </div>
              </template>
              <div v-if="!changeDraft" class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Statement month</label
                >
                <InputText v-model="form.statementMonth" type="month" class="w-full" />
                <p class="text-sm text-surface-500 m-0">
                  Optional before issue. Without it, the financial transaction remains pending.
                </p>
              </div>
              <div v-if="!changeDraft" class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Notes</label
                >
                <Textarea v-model="form.notes" rows="3" class="w-full" />
              </div>
            </PolicyInformationPanel>
          </TabPanel>

          <TabPanel value="property" class="pt-4">
            <section class="space-y-5">
              <div class="flex flex-wrap items-end justify-between gap-4">
                <div>
                  <h3 class="m-0 text-base font-semibold text-surface-900">Insured Locations</h3>
                  <p class="m-0 mt-1 text-sm text-surface-700">
                    Each location has its own home type, property details, coverages, and
                    deductibles.
                  </p>
                </div>
                <div class="flex flex-wrap items-end gap-2">
                  <div class="flex min-w-0 sm:min-w-64 flex-1 flex-col gap-1">
                    <label
                      class="text-xs font-semibold uppercase tracking-wider text-surface-500"
                      for="home-location-select"
                    >
                      Insured location
                    </label>
                    <Select
                      v-model="form.activeLocationId"
                      input-id="home-location-select"
                      :options="locationOptions"
                      option-label="label"
                      option-value="value"
                      class="w-full"
                    />
                  </div>
                  <Button
                    label="Add location"
                    icon="pi pi-plus"
                    severity="secondary"
                    outlined
                    size="small"
                    @click="addLocation"
                  />
                  <Button
                    v-if="form.locations.length > 1"
                    label="Remove location"
                    icon="pi pi-trash"
                    severity="danger"
                    text
                    size="small"
                    @click="requestRemoveLocation"
                  />
                </div>
              </div>
              <Message
                v-if="locationToRemove === activeLocation.location_id"
                severity="warn"
                :closable="false"
              >
                Remove this location and all of its property and coverage details from the draft?
                <div class="mt-2 flex gap-2">
                  <Button
                    label="Remove location"
                    icon="pi pi-trash"
                    severity="danger"
                    size="small"
                    @click="removeLocation"
                  />
                  <Button
                    label="Keep location"
                    severity="secondary"
                    text
                    size="small"
                    @click="locationToRemove = null"
                  />
                </div>
              </Message>
              <div class="flex flex-wrap items-end justify-between gap-4">
                <div class="flex min-w-60 flex-col gap-1">
                  <label
                    class="text-xs font-semibold uppercase tracking-wider text-surface-500"
                    for="home-policy-type"
                  >
                    Home type for this location
                  </label>
                  <Select
                    v-model="policyType"
                    input-id="home-policy-type"
                    :options="catalogue?.policy_types ?? policyTypes"
                    option-label="label"
                    option-value="value"
                    placeholder="Choose a policy type"
                    class="w-full"
                    :disabled="
                      !!changeDraft &&
                      !assetCorrection &&
                      initialLocationIdsWithType.has(activeLocation.location_id)
                    "
                  />
                </div>
              </div>
              <Message severity="info" :closable="false">
                The risk address is captured separately for each location. Current Account addresses
                are not substituted into saved contract snapshots.
              </Message>
              <div
                v-if="loadingCatalogue"
                class="space-y-3"
                role="status"
                aria-label="Loading property fields"
              >
                <div class="h-10 animate-pulse rounded-[2px] bg-surface-200" />
                <div class="h-10 animate-pulse rounded-[2px] bg-surface-200" />
              </div>
              <div v-else-if="catalogue" class="home-property-edit-columns">
                <div class="flex min-w-0 flex-col gap-6">
                  <section aria-label="Risk Address">
                    <h4 class="m-0 mb-2 text-xs font-semibold uppercase text-surface-500">
                      Risk Address
                    </h4>
                    <div class="home-property-field-list">
                      <RewriteHomePropertyField
                        v-for="field in riskAddressFields"
                        :key="field.key!"
                        :field="field"
                        :input-id="`home-property-${field.key}`"
                        :label="propertyFieldLabel(field)"
                        :model-value="fieldValue(field.key!)"
                        :boolean-options="booleanOptions"
                        @update:model-value="setFieldValue(field.key!, $event)"
                      />
                    </div>
                  </section>

                  <section aria-label="Base Home Information">
                    <h4 class="m-0 mb-2 text-xs font-semibold uppercase text-surface-500">
                      Base Home Information
                    </h4>
                    <div class="home-property-field-list">
                      <RewriteHomePropertyField
                        v-for="field in baseHomeInformationFields"
                        :key="field.key!"
                        :field="field"
                        :input-id="`home-property-${field.key}`"
                        :label="propertyFieldLabel(field)"
                        :model-value="fieldValue(field.key!)"
                        :boolean-options="booleanOptions"
                        @update:model-value="setFieldValue(field.key!, $event)"
                      />
                    </div>
                  </section>

                  <section aria-label="Mortgage companies">
                    <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
                      <h4 class="m-0 text-xs font-semibold uppercase text-surface-500">
                        Mortgage Companies
                      </h4>
                      <Button
                        label="Add mortgage"
                        icon="pi pi-plus"
                        severity="secondary"
                        outlined
                        size="small"
                        @click="addMortgage"
                      />
                    </div>
                    <div v-if="activeLocation.mortgages.length" class="home-property-field-list">
                      <div
                        v-for="(mortgage, index) in activeLocation.mortgages"
                        :key="index"
                        class="home-property-field-row"
                      >
                        <label class="home-mortgage-label" :for="`home-mortgage-${index}`">
                          Mortgage {{ index + 1 }}
                        </label>
                        <div class="home-mortgage-control">
                          <AutoComplete
                            :model-value="mortgage.name"
                            :suggestions="mortgageSuggestions"
                            option-label="name"
                            :input-id="`home-mortgage-${index}`"
                            :aria-label="`Mortgage company ${index + 1}`"
                            placeholder="Search or enter company"
                            fluid
                            @complete="searchMortgageCompanies"
                            @item-select="selectMortgageCompany(index, $event.value)"
                            @update:model-value="updateMortgageName(index, $event)"
                          />
                          <small
                            v-if="
                              mortgage.address ||
                              mortgage.city ||
                              mortgage.province ||
                              mortgage.postal_code
                            "
                            class="mt-1 block truncate text-xs text-surface-500"
                            >{{
                              [
                                mortgage.address,
                                mortgage.city,
                                mortgage.province,
                                mortgage.postal_code,
                              ]
                                .filter(Boolean)
                                .join(", ")
                            }}</small
                          >
                        </div>
                        <Button
                          icon="pi pi-times"
                          text
                          severity="danger"
                          size="small"
                          class="h-7! w-7!"
                          :aria-label="`Remove mortgage company ${index + 1}`"
                          @click="removeMortgage(index)"
                        />
                      </div>
                    </div>
                    <p v-else class="m-0 text-sm text-surface-500">
                      No mortgage companies recorded.
                    </p>
                  </section>
                </div>

                <div class="flex min-w-0 flex-col gap-5">
                  <section aria-label="Location Deductibles">
                    <h4 class="m-0 mb-2 text-xs font-semibold uppercase text-surface-500">
                      Location Deductibles
                    </h4>
                    <p class="mb-2 mt-0 text-xs text-surface-600">
                      Endorsements use the base deductible unless a separate value is recorded.
                    </p>
                    <div class="home-property-field-list">
                      <div
                        v-for="field in policyFields"
                        :key="field.key"
                        class="home-property-field-row"
                      >
                        <label
                          class="home-property-field-label"
                          :for="`home-policy-field-${field.key}`"
                        >
                          {{ field.label }}
                        </label>
                        <Select
                          :model-value="numberFieldValue(field.key!)"
                          :options="policyFieldOptions(field)"
                          option-label="label"
                          option-value="value"
                          :input-id="`home-policy-field-${field.key}`"
                          :aria-label="field.label"
                          fluid
                          @update:model-value="setFieldValue(field.key!, $event ?? null)"
                        />
                      </div>
                    </div>
                  </section>

                  <Message
                    v-if="!policyType"
                    severity="info"
                    :closable="false"
                    class="home-coverage-message"
                  >
                    Choose a Home type to load applicable coverages and endorsements.
                  </Message>
                  <template v-else>
                    <section aria-label="Coverages">
                      <div class="mb-2">
                        <h4 class="m-0 text-xs font-semibold uppercase text-surface-500">
                          Coverages
                        </h4>
                        <p class="mb-0 mt-1 text-xs text-surface-600">
                          Always-included coverages are required for this home type.
                        </p>
                      </div>
                      <div class="home-property-field-list">
                        <div
                          v-for="item in coverageItems"
                          :key="coverageCode(item) ?? item.label"
                          class="home-property-field-row home-coverage-row"
                        >
                          <span class="home-property-field-label">{{
                            coverageDisplayLabel(item)
                          }}</span>
                          <div class="home-coverage-controls">
                            <span
                              v-if="item.required"
                              class="home-coverage-required text-emerald-700 dark:text-emerald-400"
                            >
                              Always included
                            </span>
                            <Select
                              v-if="!item.required && coverageFor(item)"
                              :model-value="coverageFor(item)!.status"
                              :options="coverageStatuses"
                              option-label="label"
                              option-value="value"
                              :aria-label="`${coverageDisplayLabel(item)} selection`"
                              fluid
                              @update:model-value="
                                updateCoverageStatus(coverageFor(item)!.code, $event)
                              "
                            />
                            <Select
                              v-if="coverageFor(item) && item.limit_presets?.length"
                              :model-value="coverageValue(coverageFor(item)!, 'limit_amount')"
                              :options="limitOptions(item, coverageFor(item)!)"
                              option-label="label"
                              option-value="value"
                              :aria-label="`${coverageDisplayLabel(item)} limit`"
                              fluid
                              @update:model-value="
                                updateCoverageValue(
                                  coverageFor(item)!.code,
                                  'limit_amount',
                                  $event ?? null,
                                )
                              "
                            />
                            <InputNumber
                              v-else-if="coverageFor(item) && item.kind === 'limit'"
                              :model-value="coverageValue(coverageFor(item)!, 'limit_amount')"
                              mode="currency"
                              currency="CAD"
                              locale="en-CA"
                              :min="0"
                              :aria-label="`${coverageDisplayLabel(item)} limit`"
                              fluid
                              @update:model-value="
                                updateCoverageValue(coverageFor(item)!.code, 'limit_amount', $event)
                              "
                            />
                          </div>
                        </div>
                        <p
                          v-if="!coverageItems.length"
                          class="m-0 px-3 py-2 text-sm text-surface-700"
                        >
                          No coverages are defined for this home type.
                        </p>
                      </div>
                    </section>

                    <section aria-label="Endorsements">
                      <div class="mb-2">
                        <h4 class="m-0 text-xs font-semibold uppercase text-surface-500">
                          Endorsements
                        </h4>
                        <p class="mb-0 mt-1 text-xs text-surface-600">
                          Check endorsements that are taken. Unchecked or unrecognized in the PDF
                          means declined.
                        </p>
                      </div>
                      <div class="home-property-field-list">
                        <div
                          v-for="item in endorsementItems"
                          :key="coverageCode(item) ?? item.label"
                          class="home-endorsement-row"
                        >
                          <div class="home-endorsement-heading">
                            <Checkbox
                              v-if="coverageFor(item)"
                              :input-id="`home-endorsement-${coverageFor(item)!.code}`"
                              :model-value="coverageFor(item)!.status === 'included'"
                              :aria-label="`Take ${item.label}`"
                              binary
                              @update:model-value="
                                updateEndorsementStatus(coverageFor(item)!.code, $event)
                              "
                            />
                            <label
                              v-if="coverageFor(item)"
                              class="home-endorsement-label"
                              :for="`home-endorsement-${coverageFor(item)!.code}`"
                            >
                              {{ item.label }}
                            </label>
                          </div>
                          <div
                            v-if="
                              coverageFor(item)?.status === 'included' && item.value_fields?.length
                            "
                            class="home-endorsement-values"
                          >
                            <InputNumber
                              v-if="item.value_fields.includes('limit')"
                              :model-value="coverageValue(coverageFor(item)!, 'limit_amount')"
                              mode="currency"
                              currency="CAD"
                              locale="en-CA"
                              :min="0"
                              :aria-label="`${item.label} limit`"
                              placeholder="Limit"
                              fluid
                              @update:model-value="
                                updateCoverageValue(coverageFor(item)!.code, 'limit_amount', $event)
                              "
                            />
                            <Select
                              v-if="item.value_fields.includes('deductible')"
                              :model-value="coverageValue(coverageFor(item)!, 'deductible')"
                              :options="deductibleOptions(coverageFor(item)!)"
                              option-label="label"
                              option-value="value"
                              :aria-label="`${item.label} deductible`"
                              fluid
                              @update:model-value="
                                updateCoverageValue(
                                  coverageFor(item)!.code,
                                  'deductible',
                                  $event ?? null,
                                )
                              "
                            />
                          </div>
                        </div>
                        <p
                          v-if="!endorsementItems.length"
                          class="m-0 px-3 py-2 text-sm text-surface-700"
                        >
                          No endorsements are defined for this home type.
                        </p>
                      </div>
                    </section>

                    <section v-if="extraCoverages.length" aria-label="Other source coverages">
                      <div class="mb-2">
                        <h4 class="m-0 text-xs font-semibold uppercase text-surface-500">
                          Other Source Coverages
                        </h4>
                        <p class="mb-0 mt-1 text-xs text-surface-600">
                          Unclassified source rows are retained for review.
                        </p>
                      </div>
                      <div class="home-property-field-list">
                        <div
                          v-for="row in extraCoverages"
                          :key="row.code"
                          class="home-property-field-row"
                        >
                          <span class="home-property-field-label">
                            {{ row.label }}
                            <small class="block text-xs text-surface-500">{{ row.code }}</small>
                          </span>
                          <Select
                            :model-value="row.status"
                            :options="coverageStatuses"
                            option-label="label"
                            option-value="value"
                            :aria-label="`${row.label} selection`"
                            fluid
                            @update:model-value="updateCoverageStatus(row.code, $event)"
                          />
                        </div>
                      </div>
                    </section>
                  </template>
                </div>
              </div>

              <section
                v-if="catalogue && remainingPropertyFields.length"
                aria-label="Other Property Information"
                class="home-property-wide-section"
              >
                <h4 class="m-0 mb-2 text-xs font-semibold uppercase text-surface-500">
                  Other Property Information
                </h4>
                <div class="home-property-field-list home-property-wide-list">
                  <RewriteHomePropertyField
                    v-for="field in remainingPropertyFields"
                    :key="field.key!"
                    :field="field"
                    :input-id="`home-property-${field.key}`"
                    :label="propertyFieldLabel(field)"
                    :model-value="fieldValue(field.key!)"
                    :boolean-options="booleanOptions"
                    @update:model-value="setFieldValue(field.key!, $event)"
                  />
                </div>
              </section>

              <p v-if="catalogue && !propertyFields.length" class="m-0 text-sm text-surface-700">
                Choose a Home type for this location to load property fields.
              </p>
              <Message v-else-if="!catalogue" severity="error" :closable="false">
                Home property definitions could not be loaded. Retry the workspace before saving.
                <Button
                  label="Retry"
                  icon="pi pi-refresh"
                  severity="secondary"
                  text
                  size="small"
                  @click="loadCatalogue(policyType)"
                />
              </Message>
            </section>
          </TabPanel>

          <slot name="extra-panels" />
        </TabPanels>
      </Tabs>
    </fieldset>
  </div>
</template>

<style scoped>
.home-property-edit-columns {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 1.5rem;
  padding: 1rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 2px;
  background: var(--p-surface-50);
}

.home-property-field-list {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid var(--p-content-border-color);
  border-radius: 2px;
  background: var(--p-content-background);
}

.home-property-field-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  min-height: 38px;
  padding: 0.4rem 0.65rem;
  border-bottom: 1px solid var(--p-content-border-color);
}

.home-property-field-row:last-child {
  border-bottom: 0;
}

.home-property-field-label {
  flex: 1;
  min-width: 0;
  font-size: 0.8rem;
  color: var(--p-text-color);
}

.home-property-field-row > :deep(.p-select) {
  flex: 0 1 58%;
  width: 58%;
  min-width: 0;
}

.home-coverage-controls {
  display: grid;
  flex: 0 1 58%;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  align-items: center;
  gap: 0.5rem;
  min-width: 0;
}

.home-coverage-required {
  font-size: 0.8rem;
  font-weight: 600;
  white-space: nowrap;
}

.home-endorsement-row {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding: 0.55rem 0.65rem;
  border-bottom: 1px solid var(--p-content-border-color);
}

.home-endorsement-row:last-child {
  border-bottom: 0;
}

.home-endorsement-heading {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.home-endorsement-label {
  flex: 1;
  min-width: 0;
  font-size: 0.8rem;
  color: var(--p-text-color);
  cursor: pointer;
}

.home-endorsement-values {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(8rem, 1fr));
  gap: 0.5rem;
}

.home-property-wide-section {
  width: 100%;
}

.home-property-wide-list {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
}

.home-mortgage-label {
  flex: 1;
  min-width: 0;
  font-size: 0.8rem;
  color: var(--p-text-color);
}

.home-mortgage-control {
  flex: 0 1 58%;
  min-width: 0;
}

.home-mortgage-control :deep(.p-inputtext) {
  min-width: 0;
  padding: 0.3rem 0.45rem;
  font-size: 0.8rem;
}

@media (min-width: 1280px) {
  .home-property-edit-columns {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  }

  .home-property-wide-list {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>

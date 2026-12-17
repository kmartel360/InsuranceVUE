<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, toRaw, watch } from "vue";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import DatePicker from "primevue/datepicker";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Tab from "primevue/tab";
import TabList from "primevue/tablist";
import TabPanel from "primevue/tabpanel";
import TabPanels from "primevue/tabpanels";
import Tabs from "primevue/tabs";
import Textarea from "primevue/textarea";
import VehicleCard from "@/modules/policy-rewrite/components/RewriteAutoVehicleCard.vue";
import ApplicationRemarks from "@/modules/policy-rewrite/components/RewriteAutoApplicationRemarks.vue";
import CommercialSupplement from "@/modules/policy-rewrite/components/RewriteAutoCommercialSupplement.vue";
import FleetSchedule from "@/modules/policy-rewrite/components/RewriteAutoFleetSchedule.vue";
import DriverCard from "@/modules/policy-rewrite/components/RewriteAutoDriverCard.vue";
import {
  exportFleetVehiclesCsv,
  fleetScheduleCsvTemplate,
  parseFleetVehiclesCsv,
} from "@/modules/policy-rewrite/services/fleetCsv";
import VehicleCoverageGrid from "@/modules/policy-rewrite/components/RewriteAutoVehicleCoverageGrid.vue";
import AutoQuoteImportPreview from "@/modules/policy-rewrite/components/RewriteAutoQuoteImportPreview.vue";
import type { AutoQuoteImportMode } from "@/modules/policy-rewrite/services/autoEditor";
import PolicyInformationPanel from "@/modules/policy-rewrite/components/RewritePolicyInformationPanel.vue";
import MemberFinderDialog from "@/components/members/MemberFinderDialog.vue";
import { validateDriverAssignments } from "@/modules/policy-rewrite/services/autoDriverAssignments";
import {
  newDriver,
  newVehicle,
  type AutoVehicle,
  type AutoDriver,
  type AutoVehicleCoverage,
  type AutoEndorsementPackage,
  type AppliedQuoteResult,
} from "@/modules/policy-rewrite/services/autoEditor";
import { autoReferenceApi } from "@/modules/policy-rewrite/services/autoReferenceApi";
import {
  accountsApi,
  type Account,
  type AccountMember,
  type MemberSearchResult,
} from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import {
  policyRewriteApi,
  type RewritePolicyInformationDraft,
  type PolicyRewriteAgreementOption,
  type PolicyRewriteQuote,
  type PolicyRewriteQuoteInput,
  type RewriteAutoCoverage,
  type RewriteAutoEndorsementPackage,
  type RewriteAutoDriver,
  type RewriteAutoVehicle,
  type RewriteAutoApplicationRemarks,
  type RewriteAutoCommercialVehicleSupplement,
  type RewriteAutoFleetSchedule,
  mapRewriteAutoPdf,
  type RewriteAutoPdfImport,
  rewriteCoveragesForEditor,
  rewriteCoveragesFromEditor,
  recordedRewriteCoveragesForEditor,
  defaultRewritePolicyInformation,
  type RewritePolicyInformation,
  REWRITE_LICENCE_CLASSES,
  isRewriteLicenceClass,
} from "@/services/policyRewriteApi";
import {
  autoCoverageCatalogueApi,
  type AutoCoverageCatalogue,
} from "@/modules/policy-rewrite/services/autoCoverageCatalogueApi";
import {
  newCatalogueCoverages,
  catalogueCoverageErrors,
  applyOwnershipCoverageRequirements,
} from "@/modules/policy-rewrite/services/autoCoverageCompatibility";
import { todayAppDateIso } from "@/utils/datetime";

const props = defineProps<{
  customerCode: string;
  members: AccountMember[];
  quote?: PolicyRewriteQuote | null;
  account?: Account;
  assetCorrection?: boolean;
  changeDraft?: {
    effectiveDate: string;
    save: (payload: PolicyRewriteQuoteInput) => Promise<void>;
    issue?: (payload: PolicyRewriteQuoteInput) => Promise<void>;
  };
}>();
const emit = defineEmits<{
  cancel: [];
  saved: [action?: "issue"];
  busy: [value: boolean];
  reload: [];
}>();

const toast = useToast();
const activeTab = ref("policy-information");
const saving = ref(false);
const saveAction = ref<"draft" | "issue">("draft");
const importing = ref(false);
const linkingDriver = ref<string | null>(null);
const memberConflict = ref(false);
const quoteConflict = ref(false);
const refreshingMembers = ref(false);
const loadingDriverHistory = ref(false);
const showIdentityConfirmation = ref(false);
const identitySaveNotice = ref("");
const busy = computed(
  () =>
    saving.value ||
    importing.value ||
    !!linkingDriver.value ||
    refreshingMembers.value ||
    loadingDriverHistory.value ||
    showLinkMember.value ||
    showCreateDriverMember.value ||
    showCandidateChooser.value ||
    showIdentityConfirmation.value,
);
const localMembers = ref([...props.members]);
const accountVersion = ref(props.account?.version ?? null);
const pdfInput = ref<HTMLInputElement | null>(null);
const importPreview = ref<RewriteAutoPdfImport | null>(null);
const sourcePreview = ref<AppliedQuoteResult | null>(null);
const importError = ref("");
const importWarnings = ref<string[]>([]);
const pendingDrivers = ref<
  Array<RewriteAutoPdfImport["unmatchedDrivers"][number] & { accountRole: "contact" | "insured" }>
>([]);
const loadingOptions = ref(false);
const optionError = ref("");
const agreements = ref<PolicyRewriteAgreementOption[]>([]);
const agreementId = ref<number | null>(null);
const formError = ref("");
const coverageNotice = ref("");
const catalogue = ref<AutoCoverageCatalogue | null>(null);
const information = ref<RewritePolicyInformation>(defaultRewritePolicyInformation());
const refreshAccountAddress = ref(false);
const companyId = ref<number | null>(null);
const perVehicleImport = ref<number | null>(null);
const sourceVehicleIndex = ref<number | null>(null);
const showDriverFinder = ref(false);
const showCreateDriverMember = ref(false);
const createDriverMemberIndex = ref<number | null>(null);
const createDriverMemberError = ref("");
const createDriverMemberForm = reactive({
  firstName: "",
  lastName: "",
  dob: null as Date | null,
  memberType: "contact" as "insured" | "contact",
});
const driverMemberTypeOptions = computed(() =>
  props.account?.customer_type === "commercial"
    ? [
        { label: "Contact (Person at company)", value: "contact" as const },
        { label: "Insured (Named on policies)", value: "insured" as const },
      ]
    : [
        { label: "Insured (Account holder)", value: "insured" as const },
        {
          label: "Dependent / Contact (e.g. child, occasional driver)",
          value: "contact" as const,
        },
      ],
);
const candidateDrivers = ref<AutoDriver[]>([]);
const candidateTarget = ref<RewriteAutoDriver | null>(null);
const selectedGlobalMember = ref<MemberSearchResult | null>(null);
const showLinkMember = ref(false);
let resolveMemberLink: ((value: boolean) => void) | null = null;

type QuoteCoverageForm = Omit<
  RewriteAutoCoverage,
  "limit_amount" | "deductible" | "quoted_premium"
> & {
  limit_amount: number | null;
  deductible: number | null;
  quoted_premium?: number | null;
};
type QuoteVehicleForm = Omit<
  RewriteAutoVehicle,
  | "year"
  | "coverages"
  | "endorsement_packages"
  | "purchase_price"
  | "pleasure_pct"
  | "business_pct"
  | "quoted_premium"
> & {
  year: number | null;
  purchase_price: number | null;
  pleasure_pct: number | null;
  business_pct: number | null;
  quoted_premium: number | null;
  coverages: QuoteCoverageForm[];
  endorsement_packages: AutoEndorsementPackage[];
};
interface AutoQuoteForm {
  applicationRemarks: RewriteAutoApplicationRemarks;
  commercialVehicleSupplement: RewriteAutoCommercialVehicleSupplement;
  fleetSchedule: RewriteAutoFleetSchedule;
  startDate: Date;
  expiryDate: Date;
  namedInsuredIds: number[];
  policyNumber: string;
  premium: number | null;
  statementMonth: string;
  notes: string;
  vehicles: QuoteVehicleForm[];
  drivers: RewriteAutoDriver[];
}
interface DriverIdentity {
  first_name: string;
  last_name: string;
  dob: string | null;
}
interface MemberIdentityChange {
  memberId: number;
  memberVersion: number;
  before: DriverIdentity;
  after: DriverIdentity;
  patch: Partial<DriverIdentity>;
}
const identityBaselines = new Map<number, DriverIdentity>();
const identityChanges = ref<MemberIdentityChange[]>([]);
const identityFields = [
  { key: "first_name", label: "First name" },
  { key: "last_name", label: "Last name" },
  { key: "dob", label: "Birth date" },
] as const;

function todayLocal() {
  return isoToDate(todayAppDateIso());
}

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

function normalizePackages(
  packages?: Array<RewriteAutoEndorsementPackage | AutoEndorsementPackage> | null,
): AutoEndorsementPackage[] {
  return (packages ?? []).map((pack) => ({
    code: pack.code,
    label: pack.label ?? null,
    items: [...(pack.items ?? [])],
    coverage_codes: [...(pack.coverage_codes ?? [])],
    quoted_premium: pack.quoted_premium == null ? null : Number(pack.quoted_premium),
  }));
}

function emptyVehicle(commercial = false): QuoteVehicleForm {
  const { id: _id, added_date: _addedDate, vehicle_uuid, coverages, ...fields } = newVehicle();
  return {
    ...fields,
    vehicle_key: `vehicle-${vehicle_uuid}`,
    ownership: "owned",
    purchase_price: null,
    purchase_date: null,
    purchase_condition: null,
    km_at_purchase: null,
    annual_km: null,
    km_one_way: null,
    business_km: 0,
    lienholder_name: null,
    lienholder_address: null,
    lienholder_city: null,
    lienholder_province: null,
    lienholder_postal: null,
    is_commercial: commercial,
    use_class: null,
    pleasure_pct: null,
    business_pct: null,
    normal_radius: null,
    max_radius: null,
    gvw: null,
    class_rating: null,
    liability_star: null,
    collision_star: null,
    quoted_premium: null,
    endorsement_packages: [],
    coverages: rewriteCoveragesFromEditor(
      catalogue.value ? newCatalogueCoverages(catalogue.value, "owned") : [],
    ).map((coverage) => ({
      ...coverage,
      limit_amount: coverage.limit_amount == null ? null : Number(coverage.limit_amount),
      deductible: coverage.deductible == null ? null : Number(coverage.deductible),
      quoted_premium: coverage.quoted_premium == null ? null : Number(coverage.quoted_premium),
    })),
  };
}

function buildInitialForm(): AutoQuoteForm {
  const start = todayLocal();
  const expiry = new Date(start);
  expiry.setFullYear(expiry.getFullYear() + 1);
  const firstInsured = localMembers.value.find((member) =>
    ["insured", "entity"].includes(member.member_type),
  );
  const firstMember = localMembers.value.find((member) => member.member_type !== "entity");
  return {
    applicationRemarks: {},
    commercialVehicleSupplement: {},
    fleetSchedule: {},
    startDate: start,
    expiryDate: expiry,
    namedInsuredIds: firstInsured ? [firstInsured.id] : [],
    policyNumber: "",
    premium: null as number | null,
    statementMonth: "",
    notes: "",
    vehicles: [emptyVehicle()],
    drivers: firstMember
      ? [
          historyDriver({
            ...newDriver(),
            member_id: firstMember.id,
            first_name: firstMember.first_name ?? "",
            last_name: firstMember.last_name ?? "",
            date_of_birth: firstMember.dob,
          }),
        ]
      : [],
  };
}

const form = reactive<AutoQuoteForm>(buildInitialForm());
const savedPrintFingerprint = ref("");
function printFingerprint() {
  return JSON.stringify({
    form,
    information: information.value,
    companyId: companyId.value,
    agreementId: agreementId.value,
  });
}
const remarksChanged = computed(() => printFingerprint() !== savedPrintFingerprint.value);
function pruneVehicleRemarks() {
  const records = form.applicationRemarks.vehicle_records ?? [];
  const retained = records.filter((row) =>
    form.vehicles.some((vehicle) => vehicle.vehicle_key === row.vehicle_key),
  );
  if (retained.length !== records.length)
    form.applicationRemarks = { ...form.applicationRemarks, vehicle_records: retained };
  return records.length - retained.length;
}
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
const memberOptions = computed(() =>
  localMembers.value.map((member) => ({
    label:
      member.company_name ||
      [member.first_name, member.last_name].filter(Boolean).join(" ") ||
      `Member ${member.id}`,
    value: member.id,
    memberType: member.member_type,
  })),
);
const eligibleAgreements = computed(() => agreements.value.filter((item) => item.eligible));
const selectedAgreement = computed(
  () => agreements.value.find((item) => item.id === agreementId.value) ?? null,
);
const isCommercialAuto = computed(
  () =>
    selectedAgreement.value?.line_of_business_segment === "commercial" ||
    props.quote?.line_of_business_segment === "commercial" ||
    form.vehicles.some((v) => v.is_commercial) ||
    Object.keys(form.commercialVehicleSupplement).length > 0 ||
    Object.keys(form.fleetSchedule).length > 0,
);
const isFleetAuto = computed(() => {
  const lobName = (
    selectedAgreement.value?.line_of_business_name ||
    props.quote?.line_of_business_name ||
    ""
  ).toLowerCase();
  return (
    lobName.includes("fleet") ||
    Object.keys(form.fleetSchedule).length > 0 ||
    (isCommercialAuto.value && form.vehicles.length >= 5)
  );
});

const fleetCsvInput = ref<HTMLInputElement | null>(null);
const fleetCsvNotice = ref("");

function downloadCsvBlob(content: string, filename: string) {
  const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function downloadFleetCsvTemplate() {
  downloadCsvBlob(fleetScheduleCsvTemplate(), "fleet-schedule-template.csv");
}

function exportFleetScheduleCsv() {
  const name = form.policyNumber.trim()
    ? `fleet-schedule-${form.policyNumber.trim()}.csv`
    : "fleet-schedule.csv";
  downloadCsvBlob(exportFleetVehiclesCsv(form.vehicles), name);
}

const MAX_FLEET_CSV_BYTES = 5 * 1024 * 1024;
const MAX_IMPORT_PDF_BYTES = 25 * 1024 * 1024;

function pruneRemovedVehicleFromDrivers(removedKey: string) {
  for (const driver of form.drivers) {
    if (driver.vehicle_assignments) {
      driver.vehicle_assignments = driver.vehicle_assignments.filter(
        (entry) => entry.vehicle_key !== removedKey,
      );
      const roles = new Set(driver.vehicle_assignments.map((entry) => entry.role));
      driver.role = roles.size === 1 ? driver.vehicle_assignments[0]!.role : null;
      const principals = driver.vehicle_assignments.filter((entry) => entry.role === "principal");
      driver.principal_vehicle_key = principals.length === 1 ? principals[0]!.vehicle_key : null;
    } else if (driver.principal_vehicle_key === removedKey) {
      driver.principal_vehicle_key = null;
    }
  }
  for (const pending of pendingDrivers.value) {
    if (pending.details.vehicle_assignments) {
      pending.details.vehicle_assignments = pending.details.vehicle_assignments.filter(
        (entry) => entry.vehicle_key !== removedKey,
      );
    }
    if (pending.details.principal_vehicle_key === removedKey) {
      pending.details.principal_vehicle_key = null;
    }
  }
}

async function importFleetCsv(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = "";
  if (!file) return;
  fleetCsvNotice.value = "";
  if (!file.name.toLowerCase().endsWith(".csv")) {
    fleetCsvNotice.value = "Please select a CSV file (.csv).";
    return;
  }
  if (file.size === 0 || file.size > MAX_FLEET_CSV_BYTES) {
    fleetCsvNotice.value = "CSV file must be non-empty and 5 MB or smaller.";
    return;
  }
  let text: string;
  try {
    text = await file.text();
  } catch {
    fleetCsvNotice.value = "Could not read the selected CSV file.";
    return;
  }
  const existingVins = new Set(form.vehicles.map((v) => (v.vin || "").toUpperCase()).filter(Boolean));
  const parsed = parseFleetVehiclesCsv(text, existingVins);
  if (parsed.errors.length && !parsed.vehicles.length) {
    fleetCsvNotice.value = parsed.errors.join(" ");
    return;
  }
  const starterKey =
    form.vehicles.length === 1 && !form.vehicles[0].make.trim() && !form.vehicles[0].model.trim()
      ? form.vehicles[0].vehicle_key
      : null;
  const imported: QuoteVehicleForm[] = parsed.vehicles.map((row) => {
    const base = emptyVehicle(row.is_commercial);
    const coverages = catalogue.value
      ? rewriteCoveragesFromEditor(
          applyOwnershipCoverageRequirements(
            recordedRewriteCoveragesForEditor(base.coverages),
            catalogue.value,
            row.ownership,
          ),
          base.coverages,
        ).map((coverage) => ({
          ...coverage,
          limit_amount: coverage.limit_amount == null ? null : Number(coverage.limit_amount),
          deductible: coverage.deductible == null ? null : Number(coverage.deductible),
          quoted_premium: coverage.quoted_premium == null ? null : Number(coverage.quoted_premium),
        }))
      : base.coverages;
    return {
      ...base,
      year: row.year,
      make: row.make,
      model: row.model,
      trim: row.trim,
      vin: row.vin,
      plate: row.plate,
      gvw: row.gvw,
      purchase_price: row.purchase_price,
      ownership: row.ownership,
      use_code: row.use_code,
      normal_radius: row.normal_radius,
      max_radius: row.max_radius,
      annual_km: row.annual_km,
      is_commercial: row.is_commercial,
      lienholder_name: row.lienholder_name,
      coverages,
    };
  });
  if (starterKey) {
    form.vehicles = imported;
    pruneRemovedVehicleFromDrivers(starterKey);
    pruneVehicleRemarks();
  } else {
    form.vehicles = [...form.vehicles, ...imported];
  }
  if (Object.keys(form.fleetSchedule).length > 0) {
    applyBlanketFleetCoverages(form.fleetSchedule, false);
  }
  const parts = [`Imported ${imported.length} vehicle(s) from CSV.`];
  if (parsed.warnings.length) parts.push(parsed.warnings.slice(0, 3).join(" "));
  if (parsed.errors.length) parts.push(`Skipped ${parsed.errors.length} invalid row(s).`);
  fleetCsvNotice.value = parts.join(" ");
}

function applyBlanketFleetCoverages(schedule: RewriteAutoFleetSchedule, notify = true) {
  const tpl = schedule.blanket_tpl_limit != null ? Number(schedule.blanket_tpl_limit) : null;
  const apDed =
    schedule.blanket_all_perils_deductible != null
      ? Number(schedule.blanket_all_perils_deductible)
      : null;
  const colDed =
    schedule.blanket_collision_deductible != null
      ? Number(schedule.blanket_collision_deductible)
      : null;
  const compDed =
    schedule.blanket_comprehensive_deductible != null
      ? Number(schedule.blanket_comprehensive_deductible)
      : null;
  const basis = schedule.endorsement_basis ?? null;

  for (const vehicle of form.vehicles) {
    const byCode = new Map(vehicle.coverages.map((c) => [c.coverage_code, { ...c }]));
    const dcpdDeclined = byCode.get("dcpd")?.state === "excluded";
    const ensure = (
      code: string,
      patch: {
        state?: "unknown" | "included" | "excluded";
        limit_amount?: number | null;
        deductible?: number | null;
      },
    ) => {
      const prev = byCode.get(code) ?? {
        coverage_code: code,
        state: "included" as const,
        limit_amount: null,
        deductible: null,
        quoted_premium: null,
        notes: null,
      };
      byCode.set(code, { ...prev, ...patch });
    };
    if (tpl != null) ensure("tpl", { state: "included", limit_amount: tpl });
    if (apDed != null) {
      if (!dcpdDeclined) {
        ensure("all_perils", { state: "included", deductible: apDed });
        if (byCode.has("collision")) ensure("collision", { state: "excluded" });
        if (byCode.has("comprehensive")) ensure("comprehensive", { state: "excluded" });
        if (byCode.has("specified_perils")) ensure("specified_perils", { state: "excluded" });
      }
    } else {
      if (colDed != null && !dcpdDeclined) {
        ensure("collision", { state: "included", deductible: colDed });
        if (byCode.has("all_perils")) ensure("all_perils", { state: "excluded" });
      }
      if (compDed != null) {
        ensure("comprehensive", { state: "included", deductible: compDed });
        if (byCode.has("all_perils")) ensure("all_perils", { state: "excluded" });
        if (byCode.has("specified_perils")) ensure("specified_perils", { state: "excluded" });
      }
    }
    if (basis === "opcf_21b_blanket") {
      ensure("opcf_21b", { state: "included" });
      if (byCode.has("opcf_21a")) ensure("opcf_21a", { state: "excluded" });
    } else if (basis === "opcf_21a_monthly_reporting") {
      ensure("opcf_21a", { state: "included" });
      if (byCode.has("opcf_21b")) ensure("opcf_21b", { state: "excluded" });
    }
    vehicle.coverages = [...byCode.values()];
  }
  if (notify) {
    toast.add({
      severity: "success",
      summary: "Blanket coverages applied",
      detail: `Applied blanket fleet coverages to ${form.vehicles.length} vehicle(s).`,
      life: 3500,
    });
  }
}
const agreementOptions = computed(() =>
  agreements.value
    .filter((item) => !companyId.value || item.insurance_company_id === companyId.value)
    .map((item) => ({
      label: [
        item.insurance_company_name,
        item.line_of_business_name,
        item.label,
        `${(item.commission_rate * 100).toFixed(2)}%`,
        item.eligible ? "" : "(not eligible)",
      ]
        .filter(Boolean)
        .join(" · "),
      value: item.id,
      disabled: !item.eligible,
    })),
);

function vehicleForm(vehicle: RewriteAutoVehicle, imported = false): QuoteVehicleForm {
  const normalized = imported
    ? rewriteCoveragesFromEditor(rewriteCoveragesForEditor(vehicle.coverages, vehicle.ownership))
    : vehicle.coverages;
  const converted = normalized.some((coverage) => {
    const stored = vehicle.coverages.find((row) => row.coverage_code === coverage.coverage_code);
    return (
      !stored ||
      stored.state !== coverage.state ||
      (stored.limit_amount == null && coverage.limit_amount != null) ||
      (stored.deductible == null && coverage.deductible != null) ||
      (coverage.coverage_code === "accident_benefits" && stored.notes !== coverage.notes)
    );
  });
  if (converted)
    coverageNotice.value =
      "Coverage defaults applied to this draft: mandatory coverages are included with standard benefits and limits; undetermined optional coverages are not included. Review the checkboxes before saving. No changes are persisted until you save.";
  else if (vehicle.coverages.some((coverage) => coverage.state === "unknown"))
    coverageNotice.value =
      "Some coverage selections are unrecorded. Stored values have been preserved; review before saving.";
  return {
    ...vehicle,
    purchase_price: vehicle.purchase_price == null ? null : Number(vehicle.purchase_price),
    pleasure_pct: vehicle.pleasure_pct == null ? null : Number(vehicle.pleasure_pct),
    business_pct: vehicle.business_pct == null ? null : Number(vehicle.business_pct),
    quoted_premium: vehicle.quoted_premium == null ? null : Number(vehicle.quoted_premium),
    endorsement_packages: normalizePackages(vehicle.endorsement_packages),
    coverages: normalized.map((coverage) => ({
      ...coverage,
      endorsements: coverage.endorsements?.map((item) => ({ ...item })) ?? [],
      limit_amount: coverage.limit_amount == null ? null : Number(coverage.limit_amount),
      deductible: coverage.deductible == null ? null : Number(coverage.deductible),
      quoted_premium: coverage.quoted_premium == null ? null : Number(coverage.quoted_premium),
    })),
  };
}

async function importPdf(event: Event) {
  const input = event.target;
  if (!(input instanceof HTMLInputElement)) return;
  const file = input.files?.[0];
  if (!file || importing.value || saving.value) return;
  perVehicleImport.value = null;
  await parsePdf(file);
  input.value = "";
}

async function parsePdf(file: File) {
  importError.value = "";
  importPreview.value = null;
  sourcePreview.value = null;
  if (!file.name.toLowerCase().endsWith(".pdf")) {
    importError.value = "Choose an Applied Rating Services PDF file.";
    return;
  }
  if (file.size === 0 || file.size > MAX_IMPORT_PDF_BYTES) {
    importError.value = "PDF file must be non-empty and 25 MB or smaller.";
    return;
  }
  importing.value = true;

  try {
    const result = await policyRewriteApi.parseAutoQuotePdf(file);
    importPreview.value = mapRewriteAutoPdf(result, localMembers.value);
    sourcePreview.value = result;
    if (perVehicleImport.value != null) {
      const target = form.vehicles[perVehicleImport.value];
      const matched = result.vehicles.findIndex(
        (vehicle) => target?.vin && vehicle.vin === target.vin,
      );
      sourceVehicleIndex.value = matched >= 0 ? matched : result.vehicles.length === 1 ? 0 : null;
    }
  } catch (error: unknown) {
    const response = error as { response?: { data?: { message?: string; error?: string } } };
    importError.value =
      response.response?.data?.message ??
      response.response?.data?.error ??
      (error instanceof Error
        ? error.message
        : "Could not import this PDF. No quote changes were applied.");
  } finally {
    importing.value = false;
  }
}

async function importVehiclePdf(index: number, file: File) {
  if (busy.value) return;
  perVehicleImport.value = index;
  await parsePdf(file);
}

async function applyPdfImport(mode: AutoQuoteImportMode = "replace") {
  const imported = importPreview.value;
  if (!imported) return;
  importError.value = "";
  if (perVehicleImport.value != null) {
    const index = perVehicleImport.value;
    const source =
      sourceVehicleIndex.value == null ? null : imported.vehicles[sourceVehicleIndex.value];
    const original = form.vehicles[index];
    if (!source || !original) {
      importError.value = "Select the source PDF vehicle before applying. The draft is unchanged.";
      return;
    }
    const mapped = vehicleForm(source, sourcePreview.value?.schema_version !== 2);
    form.vehicles[index] = {
      ...original,
      class_rating: mapped.class_rating ?? null,
      liability_star: mapped.liability_star ?? null,
      collision_star: mapped.collision_star ?? null,
      quoted_premium: mapped.quoted_premium,
      coverages: mapped.coverages,
      endorsement_packages: mapped.endorsement_packages,
    };
    importWarnings.value = [
      ...imported.warnings,
      "Missing PDF fields remain unrecorded. Review limits and checkboxes.",
    ];
    if (pruneVehicleRemarks())
      importWarnings.value.push(
        "Vehicle-specific application remarks for replaced vehicles were cleared; policy-wide remarks were retained.",
      );
    importPreview.value = null;
    perVehicleImport.value = null;
    activeTab.value = "vehicles";
    return;
  }
  if (mode === "append") {
    const isLegacySchema = sourcePreview.value?.schema_version !== 2;
    form.vehicles.push(...imported.vehicles.map((vehicle) => vehicleForm(vehicle, isLegacySchema)));
    const ids = new Set(form.drivers.map((driver) => driver.member_id));
    const duplicate = imported.drivers.filter((driver) => ids.has(driver.member_id));
    if (duplicate.length)
      importWarnings.value.push(
        "Drivers already on the draft were not duplicated. Review their existing assignments.",
      );
    form.drivers.push(...imported.drivers.filter((driver) => !ids.has(driver.member_id)));
    pendingDrivers.value.push(
      ...imported.unmatchedDrivers.map((driver) => ({ ...driver, accountRole: "contact" as const })),
    );
    importWarnings.value.push(...imported.warnings);
    importPreview.value = null;
    sourcePreview.value = null;
    activeTab.value = "vehicles";
    return;
  }
  const isLegacySchema = sourcePreview.value?.schema_version !== 2;
  const oldStart = dateToIso(form.startDate);
  const defaultExpiry = isoToDate(oldStart);
  defaultExpiry.setFullYear(defaultExpiry.getFullYear() + 1);
  importing.value = true;
  try {
    if (!props.assetCorrection && imported.effectiveDate) {
      const parsedEffective = isoToDate(imported.effectiveDate);
      if (!Number.isNaN(parsedEffective.getTime())) {
        const adjustExpiry = dateToIso(form.expiryDate) === dateToIso(defaultExpiry);
        form.startDate = parsedEffective;
        if (adjustExpiry) {
          const nextExpiry = new Date(parsedEffective);
          nextExpiry.setFullYear(nextExpiry.getFullYear() + 1);
          form.expiryDate = nextExpiry;
        }
      }
    }
    if (imported.vehicles.length)
      form.vehicles = imported.vehicles.map((vehicle) => vehicleForm(vehicle, isLegacySchema));
    form.drivers = imported.drivers;
    pendingDrivers.value = imported.unmatchedDrivers.map((driver) => ({
      ...driver,
      accountRole: "contact",
    }));
    if (!props.assetCorrection) {
      form.namedInsuredIds = imported.namedInsuredIds;
      form.premium = imported.premium;
    }
    importWarnings.value = [
      ...imported.warnings,
      ...(props.assetCorrection
        ? []
        : ["Review the expiry date: the PDF parser does not extract it."]),
      "Missing PDF fields remain unrecorded. Review limits and checkboxes.",
    ];
    if (pruneVehicleRemarks())
      importWarnings.value.push(
        "Vehicle-specific application remarks for replaced vehicles were cleared; policy-wide remarks were retained.",
      );
    formError.value = "";
    importPreview.value = null;
    if (props.assetCorrection) {
      sourcePreview.value = null;
      activeTab.value = "vehicles";
      return;
    }
    agreementId.value = null;
    await loadOptions();
    const carrier = imported.carrier?.trim().toLowerCase();
    const matches = agreements.value.filter(
      (agreement) => carrier && agreement.insurance_company_name?.trim().toLowerCase() === carrier,
    );
    const companyIds = new Set(matches.map((agreement) => agreement.insurance_company_id));
    const eligibleMatches = matches.filter((agreement) => agreement.eligible);
    companyId.value = companyIds.size === 1 ? matches[0].insurance_company_id : null;
    agreementId.value =
      companyIds.size === 1 && eligibleMatches.length === 1 ? eligibleMatches[0].id : null;
    if (companyIds.size !== 1) {
      importWarnings.value.push(
        `Select the insurance company and an eligible agreement for the imported carrier: ${imported.carrier || "not identified"}.`,
      );
    } else if (eligibleMatches.length !== 1) {
      importWarnings.value.push(
        `Select an eligible insurer agreement for the imported carrier: ${imported.carrier || "not identified"}.`,
      );
    }
    toast.add({
      severity: "success",
      summary: "PDF imported",
      detail: "Draft populated. Review the imported information before saving.",
      life: 4000,
    });
  } finally {
    importing.value = false;
  }
}

function linkImportedDriver(key: string) {
  const pending = pendingDrivers.value.find((driver) => driver.key === key);
  if (!pending?.memberId) return;
  if (form.drivers.some((driver) => driver.member_id === pending.memberId)) {
    formError.value = "That member is already listed as a driver. Select a different member.";
    return;
  }
  form.drivers.push({ ...pending.details, member_id: pending.memberId });
  pendingDrivers.value = pendingDrivers.value.filter((driver) => driver.key !== key);
  formError.value = "";
}

async function createImportedMember(key: string) {
  const pending = pendingDrivers.value.find((driver) => driver.key === key);
  if (!pending || busy.value) return;
  if (!pending.firstName.trim() || !pending.lastName.trim()) {
    formError.value = "Enter the imported driver's first and last names before creating a member.";
    return;
  }
  if (!accountVersion.value) {
    formError.value = "Reload the account before creating a member.";
    return;
  }
  linkingDriver.value = key;
  memberConflict.value = false;

  try {
    const member = await membersApi.linkToAccount(props.customerCode, {
      first_name: pending.firstName.trim(),
      last_name: pending.lastName.trim(),
      dob: pending.details.date_of_birth || null,
      member_type: pending.accountRole,
      is_primary: false,
      account_version: accountVersion.value,
    });
    localMembers.value.push(member);
    pending.memberId = member.id;
    linkImportedDriver(key);
    accountVersion.value = member.account_version ?? null;
    toast.add({
      severity: "success",
      summary: "Member created and linked",
      detail: "The member is saved to this account. The quote remains an unsaved draft.",
      life: 5000,
    });
    if (!accountVersion.value)
      accountVersion.value = (await accountsApi.get(props.customerCode)).version;
  } catch (error: unknown) {
    const response = error as { response?: { status?: number; data?: { message?: string } } };
    memberConflict.value = response.response?.status === 409;
    formError.value =
      response.response?.data?.message ??
      "Could not finish creating and linking the member. Review the account before retrying.";
  } finally {
    linkingDriver.value = null;
  }
}

async function reloadMemberContext() {
  if (busy.value) return;
  refreshingMembers.value = true;

  try {
    const [account, members] = await Promise.all([
      accountsApi.get(props.customerCode),
      membersApi.listForAccount(props.customerCode),
    ]);
    accountVersion.value = account.version;
    localMembers.value = members;
    memberConflict.value = false;
    formError.value = "";
    toast.add({
      severity: "info",
      summary: "Account members reloaded",
      detail: "Review the imported driver and member selection before trying again.",
      life: 5000,
    });
  } catch (error: unknown) {
    const response = error as { response?: { data?: { message?: string } } };
    formError.value =
      response.response?.data?.message ??
      "Could not reload account members. The draft has been preserved.";
  } finally {
    refreshingMembers.value = false;
  }
}

function resetForm() {
  Object.assign(form, buildInitialForm());
  agreementId.value = null;
  formError.value = "";
  optionError.value = "";
  agreements.value = [];
  information.value = { ...defaultRewritePolicyInformation(), ...props.quote?.policy_information };
  companyId.value = props.quote?.insurance_company_id ?? null;
  if (props.quote) {
    form.applicationRemarks = structuredClone(
      toRaw(props.quote.contract_data.application_remarks ?? {}),
    );
    form.commercialVehicleSupplement = structuredClone(
      toRaw(props.quote.contract_data.commercial_vehicle_supplement ?? {}),
    );
    form.fleetSchedule = structuredClone(toRaw(props.quote.contract_data.fleet_schedule ?? {}));
    form.startDate = isoToDate(props.quote.start_date);
    form.expiryDate = isoToDate(props.quote.expiry_date);
    form.namedInsuredIds = props.quote.named_insureds.map((member) => member.member_id);
    form.policyNumber = props.quote.policy_number ?? "";
    form.premium = props.quote.premium;
    form.statementMonth = props.quote.statement_month ?? "";
    form.notes = props.quote.notes ?? "";
    form.vehicles = props.quote.contract_data.vehicles.map((vehicle) => vehicleForm(vehicle));
    form.drivers = props.quote.contract_data.drivers.map((driver) => ({
      ...driver,
      convictions: driver.convictions?.map((item) => ({ ...item })) ?? [],
      claims: driver.claims?.map((item) => ({ ...item })) ?? [],
      lapses: driver.lapses?.map((item) => ({ ...item })) ?? [],
    }));
    agreementId.value = props.quote.commission_agreement_id;
  }
  identityBaselines.clear();
  for (const driver of form.drivers) {
    identityBaselines.set(driver.member_id, driverIdentity(driver));
  }
  savedPrintFingerprint.value = printFingerprint();
  prefillAccountExecutive(props.quote?.broker_information?.broker_name);
}

function prefillAccountExecutive(name?: string | null) {
  if (name && !("account_executive" in form.applicationRemarks))
    form.applicationRemarks = { ...form.applicationRemarks, account_executive: name };
}

let optionsRequest = 0;
async function loadOptions() {
  const currentRequest = ++optionsRequest;
  catalogue.value = null;
  if (!dateToIso(form.startDate)) {
    agreements.value = [];
    loadingOptions.value = false;
    optionError.value = "Enter a valid start date to load insurer agreements.";
    return;
  }
  loadingOptions.value = true;
  optionError.value = "";
  try {
    const savedQuote = props.quote;
    const [result, definitions] = await Promise.all([
      (props.changeDraft || savedQuote?.renewal_of_id) && savedQuote
        ? Promise.resolve({
            agreements: [
              {
                id: savedQuote.commission_agreement_id,
                insurance_company_id: savedQuote.insurance_company_id,
                insurance_company_name: savedQuote.insurance_company_name,
                line_of_business_id: savedQuote.line_of_business_id,
                line_of_business_name: savedQuote.line_of_business_name,
                label: savedQuote.commission_basis.company.label,
                commission_rate: Number(savedQuote.commission_basis.company.rate),
                eligible: true,
                eligibility_error: null,
              },
            ],
            broker_information: savedQuote.broker_information,
          })
        : policyRewriteApi.quoteOptions(props.customerCode, dateToIso(form.startDate), "auto"),
      isCommercialAuto.value
        ? autoCoverageCatalogueApi.get(
            props.changeDraft?.effectiveDate ?? dateToIso(form.startDate),
            "owned",
            true,
          )
        : autoCoverageCatalogueApi.get(
            props.changeDraft?.effectiveDate ?? dateToIso(form.startDate),
          ),
    ]);
    if (currentRequest !== optionsRequest) return;
    catalogue.value = definitions;
    if (!savedQuote) prefillAccountExecutive(result.broker_information?.broker_name);
    if (!props.quote) {
      for (const vehicle of form.vehicles) {
        if (!vehicle.coverages.length) {
          vehicle.coverages = rewriteCoveragesFromEditor(
            newCatalogueCoverages(definitions, vehicle.ownership),
          ).map((coverage) => ({
            ...coverage,
            limit_amount: coverage.limit_amount == null ? null : Number(coverage.limit_amount),
            deductible: coverage.deductible == null ? null : Number(coverage.deductible),
            quoted_premium: coverage.quoted_premium == null ? null : Number(coverage.quoted_premium),
          }));
        }
      }
    }
    agreements.value = result.agreements;
    if (!agreementId.value && eligibleAgreements.value.length === 1) {
      agreementId.value = eligibleAgreements.value[0].id;
      companyId.value = eligibleAgreements.value[0].insurance_company_id;
    }
  } catch (error: unknown) {
    if (currentRequest !== optionsRequest) return;
    const response = error as { response?: { data?: { message?: string } } };
    optionError.value =
      response.response?.data?.message ??
      "Could not load insurer agreements or the coverage catalogue. Retry before saving.";
    agreements.value = [];
    catalogue.value = null;
  } finally {
    if (currentRequest === optionsRequest) loadingOptions.value = false;
  }
}

function vehicleEditor(vehicle: QuoteVehicleForm): AutoVehicle {
  return {
    ...vehicle,
    vehicle_uuid: vehicle.vehicle_key,
    coverages: recordedRewriteCoveragesForEditor(vehicle.coverages),
  };
}

function updateCoverages(index: number, coverages: AutoVehicleCoverage[]) {
  const vehicle = form.vehicles[index];
  if (!vehicle) {
    formError.value = "This vehicle is no longer in the draft.";
    return;
  }
  form.vehicles[index] = {
    ...vehicle,
    coverages: rewriteCoveragesFromEditor(coverages, vehicle.coverages).map((coverage) => ({
      ...coverage,
      limit_amount: coverage.limit_amount == null ? null : Number(coverage.limit_amount),
      deductible: coverage.deductible == null ? null : Number(coverage.deductible),
      quoted_premium: coverage.quoted_premium == null ? null : Number(coverage.quoted_premium),
    })),
  };
}

function updateVehicle(index: number, edited: AutoVehicle) {
  const original = form.vehicles[index];
  if (!original) {
    formError.value = "This vehicle is no longer in the draft. Review the vehicle list.";
    return;
  }
  const ownership = edited.ownership;
  const condition = edited.purchase_condition;
  const useClass = edited.use_class;
  if (
    (ownership != null && !["owned", "leased", "financed"].includes(ownership)) ||
    (condition != null && !["new", "used", "demo"].includes(condition)) ||
    (useClass != null && ![35, 36, 44].includes(useClass))
  ) {
    formError.value =
      "The vehicle editor returned an unsupported ownership, condition, or use class.";
    return;
  }
  const {
    id: _id,
    vehicle_uuid: _vehicleUuid,
    added_date: _addedDate,
    coverages: _coverages,
    ...fields
  } = edited;
  form.vehicles[index] = {
    ...original,
    ...fields,
    year: edited.year,
    ownership:
      ownership === "owned" || ownership === "leased" || ownership === "financed"
        ? ownership
        : null,
    purchase_condition:
      condition === "new" || condition === "used" || condition === "demo" ? condition : null,
    use_class: useClass === 35 || useClass === 36 || useClass === 44 ? useClass : null,
    purchase_price: edited.purchase_price ?? null,
    pleasure_pct: edited.pleasure_pct ?? null,
    business_pct: edited.business_pct ?? null,
    quoted_premium: edited.quoted_premium ?? null,
    endorsement_packages: normalizePackages(
      edited.endorsement_packages ?? original.endorsement_packages,
    ),
    coverages: rewriteCoveragesFromEditor(
      catalogue.value && ownership !== original.ownership
        ? applyOwnershipCoverageRequirements(edited.coverages, catalogue.value, ownership)
        : edited.coverages,
      original.coverages,
    ).map((coverage) => ({
      ...coverage,
      limit_amount: coverage.limit_amount == null ? null : Number(coverage.limit_amount),
      deductible: coverage.deductible == null ? null : Number(coverage.deductible),
      quoted_premium: coverage.quoted_premium == null ? null : Number(coverage.quoted_premium),
    })),
  };
}

function driverEditor(driver: RewriteAutoDriver): AutoDriver {
  const member = localMembers.value.find((item) => item.id === driver.member_id);
  return {
    ...driver,
    vehicle_assignments:
      driver.vehicle_assignments ??
      (driver.principal_vehicle_key && driver.role
        ? [{ vehicle_key: driver.principal_vehicle_key, role: driver.role }]
        : null),
    first_name: driver.first_name ?? member?.first_name ?? driver.member_snapshot?.first_name ?? "",
    last_name: driver.last_name ?? member?.last_name ?? driver.member_snapshot?.last_name ?? "",
  };
}
function driverIdentity(driver: RewriteAutoDriver): DriverIdentity {
  const editor = driverEditor(driver);
  return {
    first_name: editor.first_name.trim(),
    last_name: editor.last_name.trim(),
    dob: editor.date_of_birth || null,
  };
}
function changedMemberIdentities(): MemberIdentityChange[] {
  return form.drivers.flatMap((driver) => {
    const member = localMembers.value.find((item) => item.id === driver.member_id);
    if (!member) return [];
    const before: DriverIdentity = {
      first_name: member.first_name ?? "",
      last_name: member.last_name ?? "",
      dob: member.dob,
    };
    const after = driverIdentity(driver);
    const baseline = identityBaselines.get(member.id) ?? before;
    const patch: Partial<DriverIdentity> = {};
    if (after.first_name !== baseline.first_name && after.first_name !== before.first_name)
      patch.first_name = after.first_name;
    if (after.last_name !== baseline.last_name && after.last_name !== before.last_name)
      patch.last_name = after.last_name;
    if (after.dob !== baseline.dob && after.dob !== before.dob) patch.dob = after.dob;
    return Object.keys(patch).length
      ? [{ memberId: member.id, memberVersion: member.version, before, after, patch }]
      : [];
  });
}

function updateDriver(index: number, edited: AutoDriver) {
  const original = form.drivers[index];
  const memberId = edited.member_id;
  const role = edited.role;
  const licence = edited.licence_class;
  if (
    !original ||
    !memberId ||
    !localMembers.value.some(
      (member) => member.id === memberId && member.member_type !== "entity",
    ) ||
    (role != null && !["principal", "secondary", "occasional", "excluded"].includes(role)) ||
    (licence != null && !isRewriteLicenceClass(licence))
  ) {
    formError.value = "Select a linked account member and supported driver role and licence class.";
    return;
  }
  const {
    id: _id,
    auto_policy_id: _policyId,
    principal_vehicle_id: _vehicleId,
    added_date: _addedDate,
    removed_date: _removedDate,
    full_name: _fullName,
    ...fields
  } = edited;
  form.drivers[index] = {
    ...original,
    ...fields,
    member_id: memberId,
    role:
      role === "principal" || role === "secondary" || role === "occasional" || role === "excluded"
        ? role
        : null,
    suspensions: edited.suspensions?.map((entry) => ({ ...entry })) ?? [],
    principal_vehicle_key:
      edited.vehicle_assignments == null
        ? (original.principal_vehicle_key ?? null)
        : edited.vehicle_assignments.filter((entry) => entry.role === "principal").length === 1
          ? edited.vehicle_assignments.find((entry) => entry.role === "principal")!.vehicle_key
          : null,
    licence_class: licence && isRewriteLicenceClass(licence) ? licence : null,
    convictions:
      edited.convictions?.map(({ id: _id, ...item }) => ({
        ...item,
        conviction_type: item.conviction_type ?? "",
      })) ?? [],
    claims:
      edited.claims?.map(({ id: _id, ...item }) => ({
        ...item,
        description: item.description ?? "",
        at_fault: item.at_fault ?? null,
      })) ?? [],
    lapses: edited.lapses?.map(({ id: _id, ...item }) => item) ?? [],
  };
}

function addVehicle() {
  if (!catalogue.value || loadingOptions.value) {
    formError.value = "Load the coverage catalogue before adding a vehicle.";
    return;
  }
  form.vehicles.push(emptyVehicle(isCommercialAuto.value));
}

watch(
  () => selectedAgreement.value?.line_of_business_segment,
  (segment) => {
    if (segment === "commercial" && !props.quote) {
      for (const vehicle of form.vehicles) {
        if (!vehicle.is_commercial && !vehicle.make.trim() && !vehicle.model.trim()) {
          vehicle.is_commercial = true;
        }
      }
    }
  },
);

let commercialCatalogueSeq = 0;
watch(isCommercialAuto, async (commercial) => {
  const effectiveDate = props.changeDraft?.effectiveDate ?? dateToIso(form.startDate);
  if (!effectiveDate || !catalogue.value) return;
  const expectedProduct = commercial ? "commercial_auto_irca" : "private_passenger_auto";
  if (catalogue.value.product === expectedProduct) return;
  const seq = ++commercialCatalogueSeq;
  try {
    const updated = await autoCoverageCatalogueApi.get(effectiveDate, "owned", commercial);
    if (seq !== commercialCatalogueSeq) return;
    catalogue.value = updated;
    if (!props.quote && commercial) {
      for (const vehicle of form.vehicles) {
        if (!vehicle.make.trim() && !vehicle.model.trim()) {
          vehicle.coverages = rewriteCoveragesFromEditor(
            newCatalogueCoverages(updated, vehicle.ownership),
          ).map((coverage) => ({
            ...coverage,
            limit_amount: coverage.limit_amount == null ? null : Number(coverage.limit_amount),
            deductible: coverage.deductible == null ? null : Number(coverage.deductible),
            quoted_premium: coverage.quoted_premium == null ? null : Number(coverage.quoted_premium),
          }));
        }
      }
    }
  } catch {
    // Keep existing catalogue if refresh fails
  }
});

function removeVehicle(index: number) {
  const [removed] = form.vehicles.splice(index, 1);
  pruneVehicleRemarks();
  if (removed) {
    pruneRemovedVehicleFromDrivers(removed.vehicle_key);
  }
}

function addDriver() {
  showDriverFinder.value = true;
}

function openCreateDriverMember(
  seed: { first_name: string; last_name: string; dob: string | null },
  index?: number,
) {
  showDriverFinder.value = false;
  createDriverMemberIndex.value = index ?? null;
  createDriverMemberForm.firstName = seed.first_name ?? "";
  createDriverMemberForm.lastName = seed.last_name ?? "";
  createDriverMemberForm.dob = seed.dob ? isoToDate(seed.dob) : null;
  createDriverMemberForm.memberType = "contact";
  createDriverMemberError.value = "";
  showCreateDriverMember.value = true;
}

async function confirmCreateDriverMember() {
  if (linkingDriver.value) return;
  const firstName = createDriverMemberForm.firstName.trim();
  const lastName = createDriverMemberForm.lastName.trim();
  if (!firstName || !lastName) {
    createDriverMemberError.value = "Enter both first and last name to create the driver member.";
    return;
  }

  linkingDriver.value = "create-driver-member";
  createDriverMemberError.value = "";
  memberConflict.value = false;

  try {
    let version = accountVersion.value;
    if (!version) {
      version = (await accountsApi.get(props.customerCode)).version;
      accountVersion.value = version;
    }
    if (!version) {
      createDriverMemberError.value = "Reload account members before creating a driver.";
      return;
    }

    const dobIso = createDriverMemberForm.dob ? dateToIso(createDriverMemberForm.dob) || null : null;
    const created = await membersApi.linkToAccount(props.customerCode, {
      first_name: firstName,
      last_name: lastName,
      dob: dobIso,
      member_type: createDriverMemberForm.memberType,
      is_primary: false,
      account_version: version,
    });
    localMembers.value.push(created);
    accountVersion.value = created.account_version ?? null;
    if (!accountVersion.value) {
      accountVersion.value = (await accountsApi.get(props.customerCode)).version;
    }

    const targetIndex = createDriverMemberIndex.value ?? undefined;
    const original = targetIndex == null ? undefined : form.drivers[targetIndex];
    const base: AutoDriver = {
      ...newDriver(),
      ...(original ? driverEditor(original) : {}),
      member_id: created.id,
      first_name: created.first_name ?? firstName,
      last_name: created.last_name ?? lastName,
      date_of_birth: created.dob ?? dobIso,
    };
    applySelectedDriver(base, targetIndex);
    showCreateDriverMember.value = false;
    createDriverMemberIndex.value = null;
    toast.add({
      severity: "success",
      summary: "Member created and added as driver",
      detail: "The member is saved to this account. Complete their driver details and save when ready.",
      life: 5000,
    });
  } catch (error: unknown) {
    const response = error as { response?: { status?: number; data?: { message?: string } } };
    const isConflict = response.response?.status === 409;
    memberConflict.value = isConflict;
    const message =
      response.response?.data?.message ??
      "Could not create and link the driver member. Review the account before retrying.";
    createDriverMemberError.value = message;
    if (isConflict) {
      formError.value = message;
      showCreateDriverMember.value = false;
    }
  } finally {
    linkingDriver.value = null;
  }
}

async function ensureLinkedMember(member: MemberSearchResult) {
  if (member.member_type === "entity") {
    formError.value = "Select a person, not a company, as the driver.";
    return false;
  }
  if (localMembers.value.some((item) => item.id === member.id)) return true;
  selectedGlobalMember.value = member;
  showLinkMember.value = true;
  return new Promise<boolean>((resolve) => {
    resolveMemberLink = resolve;
  });
}
function finishMemberLink(value: boolean) {
  showLinkMember.value = false;
  resolveMemberLink?.(value);
  resolveMemberLink = null;
}
async function confirmMemberLink() {
  const member = selectedGlobalMember.value;
  if (!member || !accountVersion.value) {
    formError.value = "Reload account members before linking a driver.";
    finishMemberLink(false);
    return;
  }
  linkingDriver.value = `member-${member.id}`;

  try {
    const linked = await membersApi.linkToAccount(props.customerCode, {
      member_id: member.id,
      member_type: "contact",
      is_primary: false,
      account_version: accountVersion.value,
    });
    localMembers.value.push(linked);
    accountVersion.value = linked.account_version ?? null;
    if (!accountVersion.value)
      accountVersion.value = (await accountsApi.get(props.customerCode)).version;
    finishMemberLink(true);
    toast.add({
      severity: "success",
      summary: "Member linked to account",
      detail: "This account link is saved immediately. The quote remains unsaved.",
      life: 5000,
    });
  } catch (error: unknown) {
    const response = error as { response?: { status?: number; data?: { message?: string } } };
    memberConflict.value = response.response?.status === 409;
    formError.value =
      response.response?.data?.message ?? "Could not link the driver to this account.";
    finishMemberLink(false);
  } finally {
    linkingDriver.value = null;
  }
}
function historyDriver(driver: AutoDriver, original?: RewriteAutoDriver): RewriteAutoDriver {
  const licence = driver.licence_class;
  if (licence && !isRewriteLicenceClass(licence))
    throw new Error(
      `Unsupported licence class "${licence}". Select a supported Ontario licence class.`,
    );
  const {
    id: _id,
    auto_policy_id: _policyId,
    added_date: _addedDate,
    removed_date: _removedDate,
    full_name: _fullName,
    principal_vehicle_id: _principalId,
    vehicle_assignments: _otherAssignments,
    member_id,
    role: _role,
    ...fields
  } = driver;
  if (!member_id) throw new Error("The driver must be linked to an account member.");
  return {
    ...fields,
    member_id,
    licence_class: licence && isRewriteLicenceClass(licence) ? licence : null,
    role: original?.role ?? null,
    vehicle_assignments: original?.vehicle_assignments ?? [],
    principal_vehicle_key: original?.principal_vehicle_key ?? null,
    convictions:
      driver.convictions?.map(({ id: _id, ...item }) => ({
        ...item,
        conviction_type: item.conviction_type ?? "",
      })) ?? [],
    claims:
      driver.claims?.map(({ id: _id, ...item }) => ({
        ...item,
        description: item.description ?? "",
        at_fault: item.at_fault ?? null,
      })) ?? [],
    lapses: driver.lapses?.map(({ id: _id, ...item }) => item) ?? [],
  };
}
async function selectDriverMember(member: MemberSearchResult, index?: number) {
  showDriverFinder.value = false;
  if (form.drivers.some((driver, i) => driver.member_id === member.id && i !== index)) {
    formError.value = "That person is already a driver on this quote.";
    return;
  }
  if (!(await ensureLinkedMember(member))) return;
  loadingDriverHistory.value = true;

  const original = index == null ? undefined : form.drivers[index];
  const base: AutoDriver = {
    ...newDriver(),
    ...(original ? driverEditor(original) : {}),
    member_id: member.id,
    first_name: member.first_name ?? "",
    last_name: member.last_name ?? "",
    date_of_birth: member.dob ?? null,
  };
  try {
    const result = await autoReferenceApi.getLatestDriverForMember(member.id);
    const prepared = historyDriver(base, original);
    if (result.candidates?.length) {
      candidateDrivers.value = result.candidates;
      candidateTarget.value = prepared;
      candidateIndex.value = index ?? null;
      showCandidateChooser.value = true;
    } else {
      const source = result.data;
      applySelectedDriver(source ? mergeHistory(base, source) : base, index);
    }
  } catch (error: unknown) {
    formError.value =
      error instanceof Error
        ? error.message
        : "Could not load the driver's history. No driver changes were applied. Try selecting the member again.";
  } finally {
    loadingDriverHistory.value = false;
  }
}
function mergeHistory(base: AutoDriver, source: AutoDriver): AutoDriver {
  const {
    id: _id,
    auto_policy_id: _policyId,
    added_date: _date,
    removed_date: _removedDate,
    full_name: _fullName,
    first_name: _firstName,
    last_name: _lastName,
    member_id: _memberId,
    date_of_birth: _dob,
    principal_vehicle_id: _principalId,
    ...history
  } = source;
  return { ...base, ...history };
}
function applySelectedDriver(driver: AutoDriver, index?: number) {
  const prepared = historyDriver(driver, index == null ? undefined : form.drivers[index]);
  if (index == null) form.drivers.push(prepared);
  else form.drivers[index] = prepared;
  formError.value = "";
}
const candidateIndex = ref<number | null>(null);
const showCandidateChooser = ref(false);
function chooseCandidate(source?: AutoDriver) {
  const target = candidateTarget.value;
  if (!target) return;
  try {
    const base = driverEditor(target);
    applySelectedDriver(
      source ? mergeHistory(base, source) : base,
      candidateIndex.value ?? undefined,
    );
    showCandidateChooser.value = false;
    candidateTarget.value = null;
    candidateDrivers.value = [];
    candidateIndex.value = null;
  } catch (error: unknown) {
    formError.value =
      error instanceof Error ? error.message : "Could not copy the selected driving history.";
    showCandidateChooser.value = false;
    candidateTarget.value = null;
    candidateDrivers.value = [];
    candidateIndex.value = null;
  }
}
function dismissCandidateChooser() {
  candidateTarget.value = null;
  candidateDrivers.value = [];
  candidateIndex.value = null;
}
onBeforeUnmount(() => finishMemberLink(false));

function removeDriver(index: number) {
  form.drivers.splice(index, 1);
}

function validateForm() {
  if (pendingDrivers.value.length) {
    activeTab.value = "drivers";
    return "Link or create an account member for every imported driver before saving.";
  }
  if (!props.assetCorrection) {
    if (!agreementId.value || !selectedAgreement.value?.eligible) {
      return "Select an eligible insurer agreement.";
    }
    if (!form.namedInsuredIds.length) return "Select at least one named insured.";
    if (!form.vehicles.length && !props.changeDraft) return "Add at least one vehicle.";
    if (Number.isNaN(form.startDate.getTime()) || Number.isNaN(form.expiryDate.getTime()))
      return "Enter valid effective and expiry dates.";
    if (form.expiryDate <= form.startDate) return "Expiry must be after the effective date.";
    if (
      form.statementMonth.trim() &&
      !/^[0-9]{4}-(0[1-9]|1[0-2])$/.test(form.statementMonth.trim())
    ) {
      activeTab.value = "policy-information";
      return "Enter a statement month in YYYY-MM format.";
    }
    if (
      props.quote?.renewal_of_id &&
      !props.changeDraft &&
      (form.premium === null || !Number.isFinite(form.premium) || form.premium < 0)
    ) {
      activeTab.value = "policy-information";
      return "A renewal requires a known nonnegative premium, including $0.";
    }
  }
  const existingRecordedDriverIds = new Set(
    (props.quote?.contract_data.drivers ?? []).map((driver) => driver.member_id),
  );
  for (const driver of form.drivers) {
    const isLinked = localMembers.value.some((member) => member.id === driver.member_id);
    const wasAlreadyRecorded =
      Boolean(props.assetCorrection) && existingRecordedDriverIds.has(driver.member_id);
    if (!isLinked && !wasAlreadyRecorded) {
      activeTab.value = "drivers";
      return "Every driver must be linked to an active account member. Reload members and review the driver selection.";
    }
    const identity = driverIdentity(driver);
    if (!props.assetCorrection && (!identity.first_name || !identity.last_name)) {
      activeTab.value = "drivers";
      return "Enter the first and last names for every driver.";
    }
  }
  for (const vehicle of form.vehicles) {
    if (props.assetCorrection) {
      if (
        vehicle.year != null &&
        (!Number.isInteger(vehicle.year) || vehicle.year < 1900 || vehicle.year > 2100)
      ) {
        activeTab.value = "vehicles";
        return "Enter a valid year (1900–2100) or leave it blank.";
      }
    } else {
      if (
        vehicle.year == null ||
        !Number.isInteger(vehicle.year) ||
        vehicle.year < 1900 ||
        vehicle.year > 2100
      ) {
        activeTab.value = "vehicles";
        return "Enter a valid year for every vehicle.";
      }
      if (!vehicle.make.trim() || !vehicle.model.trim()) {
        activeTab.value = "vehicles";
        return "Enter the make and model for every vehicle.";
      }
    }
    const benefits = vehicle.coverages.find(
      (coverage) => coverage.coverage_code === "accident_benefits",
    )?.notes;
    if (benefits) {
      try {
        const parsed: unknown = JSON.parse(benefits);
        if (!parsed || typeof parsed !== "object" || Array.isArray(parsed))
          throw new Error("Invalid benefits object");
      } catch {
        activeTab.value = "vehicles";
        return "Correct the vehicle's Accident Benefits settings before saving. Expand its coverage panel to use standard benefits.";
      }
    }
  }
  return "";
}

function quotePayload(): PolicyRewriteQuoteInput {
  if (!selectedAgreement.value && !props.assetCorrection) {
    throw new Error("Select an eligible insurer agreement.");
  }
  return {
    insurance_company_id:
      selectedAgreement.value?.insurance_company_id ?? props.quote?.insurance_company_id ?? 0,
    line_of_business_id:
      selectedAgreement.value?.line_of_business_id ?? props.quote?.line_of_business_id ?? 0,
    commission_agreement_id:
      selectedAgreement.value?.id ?? props.quote?.commission_agreement_id ?? 0,
    start_date: dateToIso(form.startDate),
    expiry_date: dateToIso(form.expiryDate),
    named_insured_ids: [...form.namedInsuredIds],
    contract_data: {
      ...(Object.keys(form.applicationRemarks).length
        ? { application_remarks: form.applicationRemarks }
        : {}),
      ...(Object.keys(form.commercialVehicleSupplement).length
        ? { commercial_vehicle_supplement: form.commercialVehicleSupplement }
        : {}),
      ...(Object.keys(form.fleetSchedule).length ? { fleet_schedule: form.fleetSchedule } : {}),
      vehicles: form.vehicles.map((vehicle) => {
        if (vehicle.year == null && !props.assetCorrection) {
          throw new Error("Enter a year for every vehicle.");
        }
        return {
          ...vehicle,
          year: vehicle.year ?? null,
          make: vehicle.make.trim(),
          model: vehicle.model.trim(),
          purchase_date: vehicle.purchase_date || null,
        };
      }),
      drivers: form.drivers.map((driver) => {
        const input = { ...driver };
        delete input.member_snapshot;
        input.principal_vehicle_key ||= null;
        for (const field of [
          "date_of_birth",
          "g1_date",
          "g2_date",
          "g_date",
          "continuously_insured_since",
          "current_company_since",
        ] as const) {
          input[field] ||= null;
        }
        input.convictions = (driver.convictions ?? []).map((item) => ({
          ...item,
          date: item.date || null,
        }));
        input.claims = (driver.claims ?? []).map((item) => ({ ...item, date: item.date || null }));
        input.lapses = (driver.lapses ?? []).map((item) => ({
          ...item,
          date: item.date || null,
          reinstate_date: item.reinstate_date || null,
        }));
        input.suspensions = (driver.suspensions ?? []).map((item) => ({
          ...item,
          date: item.date || null,
          reinstate_date: item.reinstate_date || null,
        }));
        return input;
      }),
    },
    policy_information: { ...information.value },
    ...(refreshAccountAddress.value ? { refresh_account_address: true } : {}),
    policy_number: form.policyNumber.trim() || null,
    premium: form.premium,
    statement_month: form.statementMonth || null,
    notes: form.notes.trim() || null,
  };
}

async function save(action: "draft" | "issue" = "draft") {
  if (busy.value) return;
  if (action === "issue" && !props.changeDraft?.issue) return;
  saveAction.value = action;
  try {
    validateDriverAssignments(form.vehicles.map(vehicleEditor), form.drivers.map(driverEditor));
  } catch (error: unknown) {
    formError.value = error instanceof Error ? error.message : "Invalid driver assignments.";
    activeTab.value = "drivers";
    return;
  }
  if ((!props.assetCorrection || form.vehicles.length > 0) && (!catalogue.value || loadingOptions.value)) {
    formError.value = "Load the coverage catalogue before saving.";
    return;
  }
  formError.value = validateForm();
  if (formError.value) return;
  const errors = props.assetCorrection
    ? []
    : form.vehicles.flatMap((vehicle, index) =>
        catalogueCoverageErrors(
          recordedRewriteCoveragesForEditor(vehicle.coverages),
          catalogue.value!,
          vehicle.ownership,
        ).map((error) => `Vehicle ${index + 1}: ${error}`),
      );
  if (errors.length) {
    formError.value = errors.join(" ");
    activeTab.value = "vehicles";
    return;
  }
  identityChanges.value = changedMemberIdentities();
  if (identityChanges.value.length) {
    showIdentityConfirmation.value = true;
    return;
  }
  await persistQuote();
}

async function confirmIdentityAndSave() {
  if (saving.value) return;
  saving.value = true;
  const updatedNames: string[] = [];
  try {
    for (const change of identityChanges.value) {
      const updated = await membersApi.updateOnAccount(
        props.customerCode,
        change.memberId,
        change.patch,
        { member_version: change.memberVersion },
      );
      localMembers.value = localMembers.value.map((member) =>
        member.id === updated.id ? updated : member,
      );
      if (updated.account_version != null) accountVersion.value = updated.account_version;
      const driver = form.drivers.find((item) => item.member_id === updated.id);
      if (driver) identityBaselines.set(updated.id, driverIdentity(driver));
      updatedNames.push([updated.first_name, updated.last_name].filter(Boolean).join(" "));
      identitySaveNotice.value = `Shared member identity saved for ${updatedNames.join(", ")}. These profile corrections remain saved even if the quote cannot be saved. Existing issued contract snapshots are unchanged.`;
    }
    showIdentityConfirmation.value = false;
    await persistQuote();
  } catch (error: unknown) {
    const response = error as {
      response?: { status?: number; data?: { message?: string; details?: unknown } };
    };
    memberConflict.value = response.response?.status === 409;
    const details =
      response.response?.data?.message ??
      (response.response?.data?.details
        ? JSON.stringify(response.response.data.details)
        : "Could not update the shared member identity.");
    formError.value = `${details} The quote was not saved. Your draft edits have been preserved.`;
    showIdentityConfirmation.value = false;
  } finally {
    saving.value = false;
  }
}

async function persistQuote() {
  saving.value = true;
  quoteConflict.value = false;

  try {
    const payload = quotePayload();
    if (props.changeDraft) {
      if (saveAction.value === "issue") {
        if (!props.changeDraft.issue)
          throw new Error("Issue Change is unavailable. Save the draft instead.");
        await props.changeDraft.issue(payload);
      } else {
        await props.changeDraft.save(payload);
      }
    } else if (props.quote) {
      await policyRewriteApi.updateAutoQuote(props.customerCode, props.quote.id, {
        ...payload,
        version: props.quote.version,
      });
    } else {
      await policyRewriteApi.createAutoQuote(props.customerCode, payload);
    }
    toast.add({
      severity: "success",
      summary: props.changeDraft
        ? saveAction.value === "issue"
          ? "Change ready to issue"
          : "Change draft saved"
        : props.quote
          ? "Quote updated"
          : "Quote created",
      detail: props.changeDraft
        ? saveAction.value === "issue"
          ? "Confirm the reviewed change before issuing coverage."
          : "Coverage remains unchanged until this draft is issued."
        : "The Auto quote is saved in the policy-rewrite workflow.",
      life: 3500,
    });
    if (saveAction.value === "issue") emit("saved", "issue");
    else emit("saved");
  } catch (error: unknown) {
    const response = error as { response?: { status?: number; data?: { message?: string } } };
    quoteConflict.value = response.response?.status === 409;
    formError.value =
      response.response?.data?.message ??
      (error instanceof Error ? error.message : "Could not save this Auto quote.");
  } finally {
    saving.value = false;
  }
}

watch(busy, (value) => emit("busy", value));
let initialized = false;
onMounted(() => {
  resetForm();
  initialized = true;
  void loadOptions();
});
watch(
  () => dateToIso(form.startDate),
  () => {
    if (initialized && !importing.value) void loadOptions();
  },
  { flush: "sync" },
);
watch(agreementId, () => {
  if (selectedAgreement.value) companyId.value = selectedAgreement.value.insurance_company_id;
});
watch(
  () => props.changeDraft?.effectiveDate,
  () => {
    if (initialized && props.changeDraft) void loadOptions();
  },
);
</script>

<template>
  <div>
    <Message v-if="coverageNotice" severity="warn" class="mb-4" @close="coverageNotice = ''">{{
      coverageNotice
    }}</Message>
    <Message v-if="identitySaveNotice" severity="info" :closable="false" class="mb-4">{{
      identitySaveNotice
    }}</Message>

    <div class="flex flex-wrap items-start justify-between gap-3 mb-6">
      <slot name="heading" />
      <div class="flex flex-wrap justify-end items-center gap-2">
        <input
          ref="pdfInput"
          type="file"
          accept=".pdf,application/pdf"
          class="hidden"
          aria-label="Applied quote PDF"
          :disabled="busy"
          @change="importPdf"
        />
        <Button
          v-if="!changeDraft || assetCorrection"
          label="Import from PDF"
          icon="pi pi-upload"
          size="small"
          severity="secondary"
          outlined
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
          :severity="changeDraft?.issue ? 'secondary' : undefined"
          :outlined="!!changeDraft?.issue"
          :loading="saving && saveAction === 'draft'"
          :disabled="busy || loadingOptions || (!assetCorrection && !selectedAgreement?.eligible)"
          @click="save()"
        />
        <Button
          v-if="changeDraft?.issue"
          label="Issue Change"
          icon="pi pi-send"
          :loading="saving && saveAction === 'issue'"
          :disabled="busy || loadingOptions || !selectedAgreement?.eligible"
          @click="save('issue')"
        />
      </div>
    </div>
    <Message v-if="importError" severity="error" :closable="false" class="mb-4">{{
      importError
    }}</Message>
    <AutoQuoteImportPreview
      v-if="importPreview && sourcePreview?.schema_version === 2"
      :preview="sourcePreview"
      :busy="busy"
      :assets-only="assetCorrection"
      @apply="applyPdfImport"
      :vehicle-only="perVehicleImport != null"
      @discard="
        importPreview = null;
        sourcePreview = null;
      "
    >
      <template #vehicle-selection>
        <label
          v-if="perVehicleImport != null"
          class="flex flex-col gap-1 text-sm text-surface-700 max-w-md"
        >
          Source PDF vehicle
          <Select
            v-model="sourceVehicleIndex"
            :options="
              sourcePreview.vehicles.map((vehicle, index) => ({
                label: `${index + 1}. ${vehicle.year} ${vehicle.make} ${vehicle.model}`,
                value: index,
              }))
            "
            option-label="label"
            option-value="value"
            placeholder="Choose source PDF vehicle"
          />
        </label>
      </template>
    </AutoQuoteImportPreview>
    <div v-else-if="importPreview" class="im-panel p-4 mb-4 space-y-3">
      <p class="text-sm font-semibold text-surface-900 m-0">PDF import preview</p>
      <p class="text-sm text-surface-700 m-0">
        {{ importPreview.insuredName || "Applicant not identified" }} ·
        {{ importPreview.carrier || "Carrier not identified" }} ·
        {{ importPreview.vehicles.length }} vehicle(s) ·
        {{ importPreview.drivers.length + importPreview.unmatchedDrivers.length }} driver(s)
      </p>
      <p class="text-sm text-surface-700 m-0">
        <template v-if="perVehicleImport != null"
          >Applying replaces only the selected vehicle's coverages, rating information and quoted
          premium. It does not save the quote or change drivers.</template
        >
        <template v-else-if="assetCorrection">
          Applying replaces the draft's drivers and any extracted vehicles. Policy information,
          named insureds, premium and commission are unchanged. Review the assets before saving.
        </template>
        <template v-else>
          Applying replaces the draft's drivers, named-insured selection, and quoted premium.
          Vehicles are replaced when extracted, and the PDF effective date is used when available.
          It does not save the quote or create members automatically.
        </template>
      </p>
      <Select
        v-if="perVehicleImport != null && sourcePreview"
        v-model="sourceVehicleIndex"
        :options="
          sourcePreview.vehicles.map((vehicle, index) => ({
            label: `${index + 1}. ${vehicle.year} ${vehicle.make} ${vehicle.model}`,
            value: index,
          }))
        "
        option-label="label"
        option-value="value"
        placeholder="Choose source PDF vehicle"
      />
      <div class="flex flex-wrap gap-2">
        <Button
          label="Apply PDF import"
          icon="pi pi-check"
          size="small"
          :disabled="busy"
          @click="applyPdfImport()"
        />
        <Button
          label="Discard import"
          severity="secondary"
          size="small"
          :disabled="busy"
          @click="importPreview = null"
        />
      </div>
    </div>
    <Message v-if="importWarnings.length" severity="warn" :closable="false" class="mb-4">
      <ul class="m-0 pl-4">
        <li v-for="warning in importWarnings" :key="warning">{{ warning }}</li>
      </ul>
    </Message>
    <Message v-if="pendingDrivers.length" severity="warn" :closable="false" class="mb-4">
      {{ pendingDrivers.length }} imported driver(s) need an account member before this quote can be
      saved.
      <Button
        label="Review imported drivers"
        text
        size="small"
        :disabled="busy"
        @click="activeTab = 'drivers'"
      />
    </Message>
    <fieldset :disabled="busy" class="border-0 p-0 m-0 min-w-0">
      <Tabs v-model:value="activeTab" class="w-full">
        <TabList class="overflow-x-auto">
          <Tab value="policy-information">Policy Information</Tab>
          <Tab value="drivers"
            >Drivers
            <span class="ml-1 text-xs tabular-nums text-surface-400"
              >({{ form.drivers.length + pendingDrivers.length }})</span
            ></Tab
          >
          <Tab value="vehicles"
            >Vehicles &amp; Coverages
            <span class="ml-1 text-xs tabular-nums text-surface-400"
              >({{ form.vehicles.length }})</span
            ></Tab
          >
          <slot name="extra-tabs" />
          <Tab v-if="isCommercialAuto" value="commercial-supplement"
            >Commercial Supplement (CVS)</Tab
          >
          <Tab v-if="isFleetAuto" value="fleet-schedule">Fleet Schedule</Tab>
          <Tab value="application-remarks">Application Remarks</Tab>
        </TabList>
        <TabPanels>
          <TabPanel v-if="isCommercialAuto" value="commercial-supplement" class="pt-4">
            <CommercialSupplement
              v-if="activeTab === 'commercial-supplement'"
              v-model="form.commercialVehicleSupplement"
              :vehicles="form.vehicles"
              :readonly="busy"
            />
          </TabPanel>
          <TabPanel v-if="isFleetAuto" value="fleet-schedule" class="pt-4">
            <FleetSchedule
              v-if="activeTab === 'fleet-schedule'"
              v-model="form.fleetSchedule"
              :vehicles="form.vehicles"
              :readonly="busy"
              @apply-blanket="applyBlanketFleetCoverages"
            />
          </TabPanel>
          <TabPanel value="application-remarks" class="pt-4">
            <ApplicationRemarks
              v-if="activeTab === 'application-remarks'"
              v-model="form.applicationRemarks"
              :vehicles="form.vehicles"
              :drivers="form.drivers"
              :customer-code="customerCode"
              :quote-id="quote?.id"
              :print-source="quote ? { saved_quote: true, version: quote.version } : undefined"
              :print-disabled="remarksChanged || busy"
              :readonly="busy"
            />
          </TabPanel>
          <TabPanel value="policy-information" class="pt-4">
            <PolicyInformationPanel
              v-model="policyInformationDraft"
              v-model:refresh-account-address="refreshAccountAddress"
              :account="account ?? null"
              :members="localMembers"
              :company-choices="companyChoices"
              :saved-addresses="quote?.resolved_addresses ?? null"
              :locked-identity="!!changeDraft"
              :locked-insureds="assetCorrection"
              :renewal-identity="!!quote?.renewal_of_id"
              @save-draft="save"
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
                    label="Retry agreements and coverages"
                    text
                    size="small"
                    :loading="loadingOptions"
                    @click="loadOptions"
                  />
                  <p
                    v-else-if="!loadingOptions && !eligibleAgreements.length"
                    class="text-sm text-amber-700 m-0"
                  >
                    No eligible Auto {{ quote?.renewal_of_id ? "RWL" : "NBS" }} agreement chain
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

          <TabPanel value="vehicles" class="p-0 pt-4">
            <div class="space-y-4">
              <div
                v-if="isCommercialAuto || isFleetAuto"
                class="im-panel flex flex-wrap items-center justify-between gap-2 px-4 py-2.5"
              >
                <div class="text-xs text-surface-600">
                  <span class="font-semibold text-surface-900">Fleet / Commercial Vehicle Schedule</span>
                  &middot; {{ form.vehicles.length }} unit(s)
                </div>
                <div class="flex flex-wrap items-center gap-2">
                  <input
                    ref="fleetCsvInput"
                    type="file"
                    accept=".csv,text/csv"
                    class="hidden"
                    aria-label="Import Fleet CSV"
                    :disabled="busy"
                    @change="importFleetCsv"
                  />
                  <Button
                    label="CSV Template"
                    icon="pi pi-file"
                    size="small"
                    severity="secondary"
                    text
                    :disabled="busy"
                    @click="downloadFleetCsvTemplate"
                  />
                  <Button
                    label="Import CSV"
                    icon="pi pi-upload"
                    size="small"
                    severity="secondary"
                    outlined
                    :disabled="busy"
                    @click="fleetCsvInput?.click()"
                  />
                  <Button
                    label="Export CSV"
                    icon="pi pi-download"
                    size="small"
                    severity="secondary"
                    outlined
                    :disabled="busy || !form.vehicles.length"
                    @click="exportFleetScheduleCsv"
                  />
                </div>
              </div>
              <Message
                v-if="fleetCsvNotice"
                severity="info"
                class="m-0"
                @close="fleetCsvNotice = ''"
                >{{ fleetCsvNotice }}</Message
              >
              <VehicleCard
                v-for="(vehicle, index) in form.vehicles"
                :key="vehicle.vehicle_key"
                :model-value="vehicleEditor(vehicle)"
                :index="index"
                :show-remove="!!changeDraft || form.vehicles.length > 1"
                :show-substitute="false"
                :manage-coverage-requirements="true"
                :catalogue="catalogue"
                compact
                @update:model-value="updateVehicle(index, $event)"
                @remove="removeVehicle(index)"
              >
                <template #coverages>
                  <Message v-if="loadingOptions" severity="info" :closable="false" class="mb-4">
                    Loading coverage definitions…
                  </Message>
                  <VehicleCoverageGrid
                    v-if="catalogue && !loadingOptions"
                    :vehicle="vehicleEditor(vehicle)"
                    :vehicle-idx="index"
                    :drivers="form.drivers.map(driverEditor)"
                    :model-value="vehicleEditor(vehicle).coverages"
                    :catalogue="catalogue"
                    :import-file="(file) => importVehiclePdf(index, file)"
                    embedded
                    @update:model-value="updateCoverages(index, $event)"
                    @update:vehicle="updateVehicle(index, $event)"
                  />
                </template>
              </VehicleCard>
            </div>
            <Button
              label="Add Vehicle"
              icon="pi pi-plus"
              severity="secondary"
              outlined
              size="small"
              class="mt-4"
              @click="addVehicle"
            />
          </TabPanel>

          <TabPanel value="drivers" class="p-0 pt-4">
            <section class="space-y-4">
              <div
                v-for="pending in pendingDrivers"
                :key="pending.key"
                class="im-panel p-4 space-y-3"
              >
                <p class="text-sm font-semibold text-surface-900 m-0">
                  Imported driver: {{ pending.firstName }} {{ pending.lastName }}
                </p>
                <p class="text-sm text-surface-700 m-0 max-w-prose">
                  Link an account member, or confirm these details to create a new member. Creating
                  a member saves it to the account immediately, even if you later cancel the quote.
                </p>
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <InputText
                    v-model="pending.firstName"
                    aria-label="Imported driver first name"
                    placeholder="First name"
                  />
                  <InputText
                    v-model="pending.lastName"
                    aria-label="Imported driver last name"
                    placeholder="Last name"
                  />
                  <InputText
                    v-model="pending.details.date_of_birth"
                    aria-label="Imported driver date of birth"
                    type="date"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label :for="`import-driver-role-${pending.key}`" class="text-sm text-surface-700">
                    Account role for a new member
                  </label>
                  <Select
                    :input-id="`import-driver-role-${pending.key}`"
                    v-model="pending.accountRole"
                    :options="driverMemberTypeOptions"
                    option-label="label"
                    option-value="value"
                    class="w-full sm:w-64"
                  />
                </div>
                <div class="flex flex-wrap gap-2 items-center">
                  <Select
                    v-model="pending.memberId"
                    :options="
                      memberOptions.filter(
                        (member) =>
                          member.memberType !== 'entity' &&
                          !form.drivers.some((driver) => driver.member_id === member.value),
                      )
                    "
                    option-label="label"
                    option-value="value"
                    placeholder="Select an account member"
                    aria-label="Link imported driver to member"
                    class="w-full sm:w-64"
                  />
                  <Button
                    label="Link driver"
                    icon="pi pi-link"
                    size="small"
                    severity="secondary"
                    :disabled="!pending.memberId"
                    @click="linkImportedDriver(pending.key)"
                  />
                  <Button
                    label="Create and link member"
                    icon="pi pi-user-plus"
                    size="small"
                    :loading="linkingDriver === pending.key"
                    :disabled="
                      !pending.firstName.trim() || !pending.lastName.trim() || !accountVersion
                    "
                    @click="createImportedMember(pending.key)"
                  />
                </div>
              </div>
              <div class="flex items-center justify-between gap-3 mb-3">
                <h3 class="text-sm font-semibold text-surface-900 m-0">Drivers</h3>
                <Button
                  label="Add Driver"
                  icon="pi pi-plus"
                  size="small"
                  severity="secondary"
                  outlined
                  @click="addDriver"
                />
              </div>
              <div v-if="!form.drivers.length" class="text-sm text-surface-500 py-2">
                No linked drivers have been added to this draft.
              </div>
              <DriverCard
                v-for="(driver, index) in form.drivers"
                :key="driver.member_id"
                :model-value="driverEditor(driver)"
                :vehicles="form.vehicles.map(vehicleEditor)"
                :effective-date="dateToIso(form.startDate)"
                :index="index"
                :readonly-identity="false"
                :allow-member-lookup="true"
                :licence-classes="[...REWRITE_LICENCE_CLASSES]"
                :select-member="(member) => selectDriverMember(member, index)"
                :create-member="(seed) => openCreateDriverMember(seed, index)"
                compact
                @update:model-value="updateDriver(index, $event)"
                @remove="removeDriver(index)"
              />
            </section>
          </TabPanel>
          <slot name="extra-panels" />
        </TabPanels>
      </Tabs>
    </fieldset>
    <Message
      v-if="formError || memberConflict || quoteConflict"
      severity="error"
      :closable="false"
      class="mt-4"
    >
      {{ formError }}
      <Button
        v-if="memberConflict"
        label="Reload account members"
        icon="pi pi-refresh"
        text
        size="small"
        :loading="refreshingMembers"
        @click="reloadMemberContext"
      />
      <Button
        v-if="quoteConflict && quote"
        label="Reload quote"
        icon="pi pi-refresh"
        text
        size="small"
        @click="emit('reload')"
      />
    </Message>

    <MemberFinderDialog
      v-model="showDriverFinder"
      title="Add driver"
      :allow-create="true"
      @select="selectDriverMember($event)"
      @create-new="openCreateDriverMember($event)"
    />
    <Dialog
      v-model:visible="showCreateDriverMember"
      :header="createDriverMemberIndex == null ? 'Create & add driver member' : 'Create & link driver member'"
      modal
      :closable="linkingDriver !== 'create-driver-member'"
      :style="{ width: 'min(96vw, 480px)' }"
    >
      <div class="space-y-4">
        <p class="m-0 text-xs text-surface-500">
          Creating this member saves them to this account immediately, even if you later cancel the
          quote or change draft.
        </p>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div class="flex flex-col gap-1">
            <label
              for="create-driver-first-name"
              class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              First Name <span class="text-red-500">*</span>
            </label>
            <InputText
              id="create-driver-first-name"
              v-model="createDriverMemberForm.firstName"
              class="w-full"
              size="small"
              autofocus
              :disabled="linkingDriver === 'create-driver-member'"
              @keyup.enter="confirmCreateDriverMember"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label
              for="create-driver-last-name"
              class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Last Name <span class="text-red-500">*</span>
            </label>
            <InputText
              id="create-driver-last-name"
              v-model="createDriverMemberForm.lastName"
              class="w-full"
              size="small"
              :disabled="linkingDriver === 'create-driver-member'"
              @keyup.enter="confirmCreateDriverMember"
            />
          </div>
        </div>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div class="flex flex-col gap-1">
            <label
              for="create-driver-dob"
              class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Date of Birth
            </label>
            <DatePicker
              input-id="create-driver-dob"
              v-model="createDriverMemberForm.dob"
              date-format="yy-mm-dd"
              show-button-bar
              size="small"
              class="w-full"
              :disabled="linkingDriver === 'create-driver-member'"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label
              for="create-driver-member-type"
              class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Account Role
            </label>
            <Select
              input-id="create-driver-member-type"
              v-model="createDriverMemberForm.memberType"
              :options="driverMemberTypeOptions"
              option-label="label"
              option-value="value"
              size="small"
              class="w-full"
              :disabled="linkingDriver === 'create-driver-member'"
            />
          </div>
        </div>
        <Message v-if="createDriverMemberError" severity="error" :closable="false">
          {{ createDriverMemberError }}
        </Message>
      </div>
      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          size="small"
          :disabled="linkingDriver === 'create-driver-member'"
          @click="showCreateDriverMember = false"
        />
        <Button
          :label="createDriverMemberIndex == null ? 'Create & add driver' : 'Create & link driver'"
          icon="pi pi-user-plus"
          size="small"
          :loading="linkingDriver === 'create-driver-member'"
          :disabled="
            !createDriverMemberForm.firstName.trim() || !createDriverMemberForm.lastName.trim()
          "
          @click="confirmCreateDriverMember"
        />
      </template>
    </Dialog>
    <Dialog
      v-model:visible="showIdentityConfirmation"
      header="Confirm shared member corrections"
      modal
      :closable="!saving"
      :style="{ width: '640px', maxWidth: '95vw' }"
    >
      <p class="text-sm text-surface-700">
        These name or birth-date corrections will update the shared member profile used across
        accounts and policies. Existing issued contract snapshots will not be rewritten.
      </p>
      <p class="text-sm text-surface-700">
        Member corrections are saved first and remain saved if the quote fails to save or you later
        cancel it.
      </p>
      <div v-for="change in identityChanges" :key="change.memberId" class="mb-4">
        <p class="text-sm font-semibold text-surface-900">
          {{ change.before.first_name }} {{ change.before.last_name }}
        </p>
        <ul class="text-sm text-surface-700 pl-5">
          <template v-for="field in identityFields" :key="field.key">
            <li v-if="field.key in change.patch">
              {{ field.label }}: {{ change.before[field.key] || "Not recorded" }} →
              {{ change.patch[field.key] || "Not recorded" }}
            </li>
          </template>
        </ul>
      </div>
      <template #footer>
        <Button
          label="Keep editing"
          severity="secondary"
          :disabled="saving"
          @click="showIdentityConfirmation = false"
        />
        <Button
          label="Update members and save quote"
          icon="pi pi-check"
          :loading="saving"
          @click="confirmIdentityAndSave"
        />
      </template>
    </Dialog>
    <Dialog
      v-model:visible="showLinkMember"
      header="Link driver to account"
      modal
      :closable="!linkingDriver"
      :style="{ width: '480px', maxWidth: '95vw' }"
      @hide="finishMemberLink(false)"
    >
      <p class="text-sm text-surface-700">
        {{ selectedGlobalMember?.first_name }} {{ selectedGlobalMember?.last_name }} is not linked
        to this account. Linking saves the account member immediately, even if you later cancel the
        quote. Their source policies and history are not changed.
      </p>
      <template #footer
        ><Button
          label="Cancel"
          severity="secondary"
          :disabled="!!linkingDriver"
          @click="finishMemberLink(false)" /><Button
          label="Link member and continue"
          icon="pi pi-link"
          :loading="!!linkingDriver"
          @click="confirmMemberLink"
      /></template>
    </Dialog>
    <Dialog
      v-model:visible="showCandidateChooser"
      header="Multiple driving histories found"
      modal
      :style="{ width: '640px', maxWidth: '95vw' }"
      @hide="dismissCandidateChooser"
    >
      <p class="text-sm text-surface-500">
        This person has driver records on file that do not agree. Pick the history to copy, or
        continue without history.
      </p>
      <div class="flex flex-col gap-2">
        <Button
          v-for="candidate in candidateDrivers"
          :key="candidate.id ?? candidate.auto_policy_id ?? candidate.licence_number ?? ''"
          :label="
            'Policy #' +
            (candidate.auto_policy_id ?? '—') +
            ' · Licence ' +
            (candidate.licence_number ?? '—')
          "
          severity="secondary"
          outlined
          @click="chooseCandidate(candidate)"
        />
      </div>
      <template #footer
        ><Button label="Continue without history" severity="secondary" @click="chooseCandidate()"
      /></template>
    </Dialog>
  </div>
</template>

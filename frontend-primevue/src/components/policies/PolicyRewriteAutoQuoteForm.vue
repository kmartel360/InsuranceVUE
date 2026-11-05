<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Card from "primevue/card";
import Checkbox from "primevue/checkbox";
import DatePicker from "primevue/datepicker";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import MultiSelect from "primevue/multiselect";
import Select from "primevue/select";
import Tab from "primevue/tab";
import TabList from "primevue/tablist";
import TabPanel from "primevue/tabpanel";
import TabPanels from "primevue/tabpanels";
import Tabs from "primevue/tabs";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import {
  policyRewriteApi,
  type PolicyRewriteAgreementOption,
  type PolicyRewriteQuote,
  type PolicyRewriteQuoteInput,
  type RewriteAutoCoverage,
  type RewriteAutoDriver,
  type RewriteAutoVehicle,
  mapRewriteAutoPdf,
  type RewriteAutoPdfImport,
  REWRITE_AUTO_COVERAGES,
} from "@/services/policyRewriteApi";

const props = defineProps<{
  customerCode: string;
  members: AccountMember[];
  quote?: PolicyRewriteQuote | null;
  account?: Account;
}>();
const emit = defineEmits<{
  cancel: [];
  saved: [];
  busy: [value: boolean];
}>();

const toast = useToast();
const activeTab = ref("policy-information");
const saving = ref(false);
const importing = ref(false);
const linkingDriver = ref<string | null>(null);
const memberConflict = ref(false);
const refreshingMembers = ref(false);
const busy = computed(
  () => saving.value || importing.value || !!linkingDriver.value || refreshingMembers.value,
);
const localMembers = ref([...props.members]);
const accountVersion = ref(props.account?.version ?? null);
const pdfInput = ref<HTMLInputElement | null>(null);
const importPreview = ref<RewriteAutoPdfImport | null>(null);
const importError = ref("");
const importWarnings = ref<string[]>([]);
const pendingDrivers = ref<RewriteAutoPdfImport["unmatchedDrivers"]>([]);
const loadingOptions = ref(false);
const optionError = ref("");
const agreements = ref<PolicyRewriteAgreementOption[]>([]);
const agreementId = ref<number | null>(null);
const formError = ref("");
const coverageCodes = REWRITE_AUTO_COVERAGES;
const coverageStates = [
  { label: "Not yet determined", value: "unknown" },
  { label: "Included", value: "included" },
  { label: "Not included", value: "excluded" },
];

type QuoteCoverageForm = Omit<RewriteAutoCoverage, "limit_amount" | "deductible"> & {
  limit_amount: number | null;
  deductible: number | null;
};
type QuoteVehicleForm = Omit<
  RewriteAutoVehicle,
  "coverages" | "purchase_price" | "pleasure_pct" | "business_pct" | "quoted_premium"
> & {
  purchase_price: number | null;
  pleasure_pct: number | null;
  business_pct: number | null;
  quoted_premium: number | null;
  coverages: QuoteCoverageForm[];
};
interface AutoQuoteForm {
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

function todayLocal() {
  const today = new Date();
  return new Date(today.getFullYear(), today.getMonth(), today.getDate());
}

function dateToIso(value: Date | null) {
  if (!value) return "";
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function isoToDate(value: string) {
  const [year, month, day] = value.split("-").map(Number);
  return new Date(year, month - 1, day);
}

function emptyVehicle(): QuoteVehicleForm {
  return {
    vehicle_key: `vehicle-${crypto.randomUUID()}`,
    year: new Date().getFullYear(),
    make: "",
    model: "",
    ownership: "owned",
    purchase_price: null,
    purchase_date: null,
    purchase_condition: null,
    km_at_purchase: null,
    annual_km: null,
    km_one_way: null,
    lienholder_name: null,
    lienholder_address: null,
    lienholder_city: null,
    lienholder_province: null,
    lienholder_postal: null,
    is_commercial: false,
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
    coverages: coverageCodes.map(([coverage_code]) => ({
      coverage_code,
      state: "unknown",
      limit_amount: null,
      deductible: null,
      endorsements: [],
      notes: null,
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
  const firstMember = localMembers.value[0];
  return {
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
          {
            member_id: firstMember.id,
            role: "principal" as const,
            principal_vehicle_key: "",
            drivers_training: false,
          },
        ]
      : [],
  };
}

const form = reactive<AutoQuoteForm>(buildInitialForm());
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
const insuredOptions = computed(() =>
  memberOptions.value.filter((member) => ["insured", "entity"].includes(member.memberType)),
);
const eligibleAgreements = computed(() => agreements.value.filter((item) => item.eligible));
const selectedAgreement = computed(
  () => agreements.value.find((item) => item.id === agreementId.value) ?? null,
);
const agreementOptions = computed(() =>
  agreements.value.map((item) => ({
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
const vehicleOptions = computed(() =>
  form.vehicles.map((vehicle, index) => ({
    label: `${vehicle.year || "Vehicle"} ${vehicle.make || ""} ${vehicle.model || ""}`.trim(),
    value: vehicle.vehicle_key,
    index,
  })),
);

function vehicleForm(vehicle: RewriteAutoVehicle): QuoteVehicleForm {
  return {
    ...vehicle,
    purchase_price: vehicle.purchase_price == null ? null : Number(vehicle.purchase_price),
    pleasure_pct: vehicle.pleasure_pct == null ? null : Number(vehicle.pleasure_pct),
    business_pct: vehicle.business_pct == null ? null : Number(vehicle.business_pct),
    quoted_premium: vehicle.quoted_premium == null ? null : Number(vehicle.quoted_premium),
    coverages: vehicle.coverages.map((coverage) => ({
      ...coverage,
      endorsements: coverage.endorsements?.map((item) => ({ ...item })) ?? [],
      limit_amount: coverage.limit_amount == null ? null : Number(coverage.limit_amount),
      deductible: coverage.deductible == null ? null : Number(coverage.deductible),
    })),
  };
}

async function importPdf(event: Event) {
  const input = event.target;
  if (!(input instanceof HTMLInputElement)) return;
  const file = input.files?.[0];
  if (!file || importing.value || saving.value) return;
  importError.value = "";
  importPreview.value = null;
  if (!file.name.toLowerCase().endsWith(".pdf")) {
    importError.value = "Choose an Applied Rating Services PDF file.";
    input.value = "";
    return;
  }
  importing.value = true;
  emit("busy", true);
  try {
    const result = await policyRewriteApi.parseAutoQuotePdf(file);
    importPreview.value = mapRewriteAutoPdf(result, localMembers.value);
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
    emit("busy", false);
    input.value = "";
  }
}

async function applyPdfImport() {
  const imported = importPreview.value;
  if (!imported) return;
  const oldStart = dateToIso(form.startDate);
  const defaultExpiry = isoToDate(oldStart);
  defaultExpiry.setFullYear(defaultExpiry.getFullYear() + 1);
  if (imported.effectiveDate) {
    const adjustExpiry = dateToIso(form.expiryDate) === dateToIso(defaultExpiry);
    form.startDate = isoToDate(imported.effectiveDate);
    if (adjustExpiry) {
      form.expiryDate = isoToDate(imported.effectiveDate);
      form.expiryDate.setFullYear(form.expiryDate.getFullYear() + 1);
    }
  }
  if (imported.vehicles.length) form.vehicles = imported.vehicles.map(vehicleForm);
  form.drivers = imported.drivers;
  pendingDrivers.value = imported.unmatchedDrivers;
  form.namedInsuredIds = imported.namedInsuredIds;
  form.premium = imported.premium;
  importWarnings.value = [
    ...imported.warnings,
    "Review the expiry date: the PDF parser does not extract it.",
    "Coverages absent from the PDF remain not yet determined.",
  ];
  formError.value = "";
  importPreview.value = null;
  importing.value = true;
  emit("busy", true);
  try {
    agreementId.value = null;
    await loadOptions();
    const carrier = imported.carrier?.trim().toLowerCase();
    const matches = eligibleAgreements.value.filter(
      (agreement) => carrier && agreement.insurance_company_name?.trim().toLowerCase() === carrier,
    );
    agreementId.value = matches.length === 1 ? matches[0].id : null;
    if (matches.length !== 1) {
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
    emit("busy", false);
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
  emit("busy", true);
  try {
    const member = await membersApi.linkToAccount(props.customerCode, {
      first_name: pending.firstName.trim(),
      last_name: pending.lastName.trim(),
      dob: pending.details.date_of_birth || null,
      member_type: props.account?.customer_type === "commercial" ? "contact" : "insured",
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
    emit("busy", false);
  }
}

async function reloadMemberContext() {
  if (busy.value) return;
  refreshingMembers.value = true;
  emit("busy", true);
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
    emit("busy", false);
  }
}

function resetForm() {
  Object.assign(form, buildInitialForm());
  agreementId.value = null;
  formError.value = "";
  optionError.value = "";
  agreements.value = [];
  if (props.quote) {
    form.startDate = isoToDate(props.quote.start_date);
    form.expiryDate = isoToDate(props.quote.expiry_date);
    form.namedInsuredIds = props.quote.named_insureds.map((member) => member.member_id);
    form.policyNumber = props.quote.policy_number ?? "";
    form.premium = props.quote.premium;
    form.statementMonth = props.quote.statement_month ?? "";
    form.notes = props.quote.notes ?? "";
    form.vehicles = props.quote.auto_contract.vehicles.map(vehicleForm);
    form.drivers = props.quote.auto_contract.drivers.map((driver) => ({
      ...driver,
      convictions: driver.convictions?.map((item) => ({ ...item })) ?? [],
      claims: driver.claims?.map((item) => ({ ...item })) ?? [],
      lapses: driver.lapses?.map((item) => ({ ...item })) ?? [],
    }));
    agreementId.value = props.quote.commission_agreement_id;
  }
}

let optionsRequest = 0;
async function loadOptions() {
  if (!form.startDate) return;
  const currentRequest = ++optionsRequest;
  loadingOptions.value = true;
  optionError.value = "";
  try {
    const result = await policyRewriteApi.autoOptions(
      props.customerCode,
      dateToIso(form.startDate),
    );
    if (currentRequest !== optionsRequest) return;
    agreements.value = result.agreements;
    if (!agreementId.value && eligibleAgreements.value.length === 1) {
      agreementId.value = eligibleAgreements.value[0].id;
    }
  } catch (error: unknown) {
    if (currentRequest !== optionsRequest) return;
    const response = error as { response?: { data?: { message?: string } } };
    optionError.value =
      response.response?.data?.message ?? "Could not load eligible insurer agreements.";
    agreements.value = [];
  } finally {
    if (currentRequest === optionsRequest) loadingOptions.value = false;
  }
}

function setCoverageState(vehicle: QuoteVehicleForm, code: string, state: string) {
  const coverage = vehicle.coverages.find((item) => item.coverage_code === code);
  if (!coverage) return;
  coverage.state = state as "unknown" | "included" | "excluded";
  if (state !== "included") return;
  if (code === "all_perils") {
    for (const other of ["collision", "comprehensive", "specified_perils"]) {
      setCoverageState(vehicle, other, "excluded");
    }
  } else if (["collision", "comprehensive", "specified_perils"].includes(code)) {
    setCoverageState(vehicle, "all_perils", "excluded");
    if (code === "comprehensive") setCoverageState(vehicle, "specified_perils", "excluded");
    if (code === "specified_perils") setCoverageState(vehicle, "comprehensive", "excluded");
  }
}

function addEndorsement(coverage: QuoteCoverageForm) {
  coverage.endorsements ??= [];
  coverage.endorsements.push({ code: "", label: "" });
}

function addVehicle() {
  form.vehicles.push(emptyVehicle());
}

function removeVehicle(index: number) {
  const [removed] = form.vehicles.splice(index, 1);
  if (removed) {
    for (const driver of form.drivers) {
      if (driver.principal_vehicle_key === removed.vehicle_key) {
        driver.principal_vehicle_key = "";
      }
    }
  }
}

function addDriver() {
  const availableMember = localMembers.value.find(
    (member) => !form.drivers.some((driver) => driver.member_id === member.id),
  );
  if (!availableMember) {
    formError.value = "All linked members are already listed as drivers.";
    return;
  }
  form.drivers.push({
    member_id: availableMember.id,
    role: "occasional",
    principal_vehicle_key: "",
    drivers_training: false,
  });
  formError.value = "";
}

function removeDriver(index: number) {
  form.drivers.splice(index, 1);
}

function addConviction(driver: RewriteAutoDriver) {
  driver.convictions ??= [];
  driver.convictions.push({ conviction_type: "", date: null, severity: null });
}

function addClaim(driver: RewriteAutoDriver) {
  driver.claims ??= [];
  driver.claims.push({ description: "", date: null, at_fault: false });
}

function addLapse(driver: RewriteAutoDriver) {
  driver.lapses ??= [];
  driver.lapses.push({
    date: null,
    duration_months: null,
    description: null,
    reinstate_date: null,
  });
}

function validateForm() {
  if (pendingDrivers.value.length) {
    activeTab.value = "drivers";
    return "Link or create an account member for every imported driver before saving.";
  }
  if (!agreementId.value || !selectedAgreement.value?.eligible) {
    return "Select an eligible insurer agreement.";
  }
  if (!form.namedInsuredIds.length) return "Select at least one named insured.";
  if (!form.vehicles.length) return "Add at least one vehicle.";
  if (form.expiryDate <= form.startDate) return "Expiry must be after the effective date.";
  for (const vehicle of form.vehicles) {
    if (!Number.isInteger(vehicle.year) || vehicle.year < 1900 || vehicle.year > 2100) {
      activeTab.value = "vehicles";
      return "Enter a valid year for every vehicle.";
    }
    if (!vehicle.make.trim() || !vehicle.model.trim()) {
      activeTab.value = "vehicles";
      return "Enter the make and model for every vehicle.";
    }
  }
  return "";
}

function quotePayload(): PolicyRewriteQuoteInput {
  if (!selectedAgreement.value) throw new Error("Select an eligible insurer agreement.");
  return {
    insurance_company_id: selectedAgreement.value.insurance_company_id,
    line_of_business_id: selectedAgreement.value.line_of_business_id,
    commission_agreement_id: selectedAgreement.value.id,
    start_date: dateToIso(form.startDate),
    expiry_date: dateToIso(form.expiryDate),
    named_insured_ids: [...form.namedInsuredIds],
    auto_contract: {
      vehicles: form.vehicles.map((vehicle) => ({
        ...vehicle,
        make: vehicle.make.trim(),
        model: vehicle.model.trim(),
        purchase_date: vehicle.purchase_date || null,
      })),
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
        return input;
      }),
    },
    policy_number: form.policyNumber.trim() || null,
    premium: form.premium,
    statement_month: form.statementMonth || null,
    ...(props.quote ? { billing_type: props.quote.billing_type } : {}),
    notes: form.notes.trim() || null,
  };
}

async function save() {
  if (busy.value) return;
  formError.value = validateForm();
  if (formError.value) return;
  saving.value = true;
  emit("busy", true);
  try {
    const payload = quotePayload();
    if (props.quote) {
      await policyRewriteApi.updateAutoQuote(props.customerCode, props.quote.id, {
        ...payload,
        version: props.quote.version,
      });
    } else {
      await policyRewriteApi.createAutoQuote(props.customerCode, payload);
    }
    toast.add({
      severity: "success",
      summary: props.quote ? "Quote updated" : "Quote created",
      detail: "The Auto quote is saved in the policy-rewrite workflow.",
      life: 3500,
    });
    emit("saved");
  } catch (error: unknown) {
    const response = error as { response?: { data?: { message?: string } } };
    formError.value = response.response?.data?.message ?? "Could not save this Auto quote.";
  } finally {
    saving.value = false;
    emit("busy", false);
  }
}

onMounted(() => {
  resetForm();
  void loadOptions();
});
watch(
  () => dateToIso(form.startDate),
  () => {
    if (!importing.value) void loadOptions();
  },
);
</script>

<template>
  <div>
    <Message severity="info" :closable="false" class="mb-4">
      This quote is stored only in the new policy workflow. It does not create or update a legacy
      policy.
    </Message>

    <div
      class="flex flex-wrap items-center gap-3 mb-4 p-3 rounded-lg bg-surface-50 border border-surface-200"
    >
      <i class="pi pi-file-pdf text-primary text-lg" aria-hidden="true" />
      <div class="flex-1 min-w-48">
        <p class="text-sm font-semibold text-surface-900 m-0">Import from Applied PDF</p>
        <p class="text-sm text-surface-500 m-0">
          Preview vehicles, drivers, and coverages before applying them to this draft.
        </p>
      </div>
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
        label="Choose PDF"
        icon="pi pi-upload"
        size="small"
        severity="secondary"
        outlined
        :loading="importing"
        :disabled="busy"
        @click="pdfInput?.click()"
      />
    </div>
    <Message v-if="importError" severity="error" :closable="false" class="mb-4">{{
      importError
    }}</Message>
    <div v-if="importPreview" class="border border-surface-200 rounded-lg p-4 mb-4 space-y-3">
      <p class="text-sm font-semibold text-surface-900 m-0">PDF import preview</p>
      <p class="text-sm text-surface-700 m-0">
        {{ importPreview.insuredName || "Applicant not identified" }} ·
        {{ importPreview.carrier || "Carrier not identified" }} ·
        {{ importPreview.vehicles.length }} vehicle(s) ·
        {{ importPreview.drivers.length + importPreview.unmatchedDrivers.length }} driver(s)
      </p>
      <p class="text-sm text-surface-700 m-0">
        Applying replaces the draft's drivers, named-insured selection, and quoted premium. Vehicles
        are replaced when extracted, and the PDF effective date is used when available. It does not
        save the quote or create members automatically.
      </p>
      <div class="flex flex-wrap gap-2">
        <Button
          label="Apply PDF import"
          icon="pi pi-check"
          size="small"
          :disabled="busy"
          @click="applyPdfImport"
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
            <span class="ml-1 text-xs text-surface-400"
              >({{ form.drivers.length + pendingDrivers.length }})</span
            ></Tab
          >
          <Tab value="vehicles"
            >Vehicles
            <span class="ml-1 text-xs text-surface-400">({{ form.vehicles.length }})</span></Tab
          >
          <Tab value="coverages">Coverages</Tab>
          <Tab value="review">Review</Tab>
        </TabList>
        <TabPanels>
          <TabPanel value="policy-information" class="p-0 pt-4">
            <Card>
              <template #content>
                <section class="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div>
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >
                      Effective date
                    </label>
                    <DatePicker v-model="form.startDate" date-format="yy-mm-dd" class="w-full" />
                  </div>
                  <div>
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >
                      Expiry date
                    </label>
                    <DatePicker v-model="form.expiryDate" date-format="yy-mm-dd" class="w-full" />
                  </div>
                  <div class="md:col-span-2">
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >
                      Insurer agreement
                    </label>
                    <Select
                      v-model="agreementId"
                      :options="agreementOptions"
                      option-label="label"
                      option-value="value"
                      option-disabled="disabled"
                      placeholder="Select an eligible insurer agreement"
                      :loading="loadingOptions"
                      class="w-full"
                    />
                    <p v-if="optionError" class="text-sm text-red-700 m-0 mt-1">
                      {{ optionError }}
                    </p>
                    <p
                      v-else-if="!loadingOptions && !eligibleAgreements.length"
                      class="text-sm text-amber-700 m-0 mt-1"
                    >
                      No insurer agreement is eligible for this date and account. Check the Auto NBS
                      insurer, brokerage/branch, and writing-agent agreements.
                    </p>
                    <p v-else-if="selectedAgreement" class="text-xs text-surface-500 m-0 mt-1">
                      Term-opening rate:
                      {{ (selectedAgreement.commission_rate * 100).toFixed(2) }}%. The writing agent
                      is taken from the account owner.
                    </p>
                  </div>
                  <div>
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >
                      Policy number
                    </label>
                    <InputText v-model="form.policyNumber" class="w-full" maxlength="64" />
                  </div>
                  <div>
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >
                      Quoted premium
                    </label>
                    <InputNumber
                      v-model="form.premium"
                      mode="currency"
                      currency="CAD"
                      locale="en-CA"
                      :min="0"
                      :min-fraction-digits="2"
                      :max-fraction-digits="2"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >
                      Statement month
                    </label>
                    <InputText v-model="form.statementMonth" type="month" class="w-full" />
                    <p class="text-xs text-surface-500 m-0 mt-1">
                      Optional before issue. Without it, the financial transaction remains pending.
                    </p>
                  </div>
                  <div class="md:col-span-2">
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >
                      Named insureds
                    </label>
                    <MultiSelect
                      v-model="form.namedInsuredIds"
                      :options="insuredOptions"
                      option-label="label"
                      option-value="value"
                      placeholder="Select named insureds"
                      class="w-full"
                    />
                  </div>
                  <div class="md:col-span-2">
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >
                      Notes
                    </label>
                    <Textarea v-model="form.notes" rows="3" class="w-full" />
                  </div>
                </section>
              </template>
            </Card>
          </TabPanel>

          <TabPanel value="vehicles" class="p-0 pt-4">
            <section class="space-y-4">
              <div class="flex items-center justify-between gap-3 mb-3">
                <h3 class="text-sm font-semibold text-surface-900 m-0">Vehicles</h3>
                <Button
                  label="Add Vehicle"
                  icon="pi pi-plus"
                  size="small"
                  severity="secondary"
                  outlined
                  @click="addVehicle"
                />
              </div>
              <Card v-for="(vehicle, vehicleIndex) in form.vehicles" :key="vehicle.vehicle_key">
                <template #title>
                  <div class="flex items-center justify-between gap-3 mb-3">
                    <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                      >Vehicle {{ vehicleIndex + 1 }}</span
                    >
                    <Button
                      v-if="form.vehicles.length > 1"
                      icon="pi pi-trash"
                      aria-label="Remove vehicle"
                      text
                      rounded
                      size="small"
                      severity="danger"
                      @click="removeVehicle(vehicleIndex)"
                    />
                  </div>
                </template>
                <template #content>
                  <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-4">
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block">Year</label>
                      <InputNumber
                        v-model="vehicle.year"
                        :use-grouping="false"
                        :min="1900"
                        :max="2100"
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block">Make</label>
                      <InputText v-model="vehicle.make" aria-label="Vehicle make" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block">Model</label>
                      <InputText
                        v-model="vehicle.model"
                        aria-label="Vehicle model"
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block">Trim</label>
                      <InputText v-model="vehicle.trim" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block">VIN</label>
                      <InputText v-model="vehicle.vin" class="w-full" maxlength="17" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block">Plate</label>
                      <InputText v-model="vehicle.plate" class="w-full" maxlength="15" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block">Use</label>
                      <Select
                        v-model="vehicle.use_code"
                        :options="[
                          { label: 'Pleasure', value: 'pleasure' },
                          { label: 'Commute', value: 'commute' },
                          { label: 'Business', value: 'business' },
                          { label: 'Farm', value: 'farm' },
                        ]"
                        option-label="label"
                        option-value="value"
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Ownership</label
                      >
                      <Select
                        v-model="vehicle.ownership"
                        :options="[
                          { label: 'Owned', value: 'owned' },
                          { label: 'Leased', value: 'leased' },
                          { label: 'Financed', value: 'financed' },
                        ]"
                        option-label="label"
                        option-value="value"
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Annual KM</label
                      >
                      <InputNumber v-model="vehicle.annual_km" :min="0" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >One-way commute KM</label
                      >
                      <InputNumber v-model="vehicle.km_one_way" :min="0" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Purchase price</label
                      >
                      <InputNumber
                        v-model="vehicle.purchase_price"
                        mode="currency"
                        currency="CAD"
                        locale="en-CA"
                        :min="0"
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Purchase date</label
                      >
                      <InputText v-model="vehicle.purchase_date" type="date" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Condition at purchase</label
                      >
                      <Select
                        v-model="vehicle.purchase_condition"
                        :options="[
                          { label: 'New', value: 'new' },
                          { label: 'Used', value: 'used' },
                        ]"
                        option-label="label"
                        option-value="value"
                        show-clear
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >KM at purchase</label
                      >
                      <InputNumber v-model="vehicle.km_at_purchase" :min="0" class="w-full" />
                    </div>
                    <div class="sm:col-span-2 md:col-span-4">
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Lienholder</label
                      >
                      <InputText v-model="vehicle.lienholder_name" class="w-full" />
                    </div>
                    <div class="sm:col-span-2 md:col-span-4">
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Lienholder address</label
                      >
                      <InputText v-model="vehicle.lienholder_address" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Lienholder city</label
                      >
                      <InputText v-model="vehicle.lienholder_city" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Province</label
                      >
                      <InputText
                        v-model="vehicle.lienholder_province"
                        maxlength="50"
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Postal code</label
                      >
                      <InputText
                        v-model="vehicle.lienholder_postal"
                        maxlength="10"
                        class="w-full"
                      />
                    </div>
                  </div>
                  <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-4 mt-4">
                    <div class="flex items-center gap-2">
                      <Checkbox
                        v-model="vehicle.is_commercial"
                        binary
                        :input-id="`commercial-${vehicle.vehicle_key}`"
                      />
                      <label
                        :for="`commercial-${vehicle.vehicle_key}`"
                        class="text-sm text-surface-700 cursor-pointer"
                      >
                        Commercial vehicle
                      </label>
                    </div>
                    <template v-if="vehicle.is_commercial">
                      <div>
                        <label class="text-xs font-semibold text-surface-500 mb-1 block"
                          >Use class</label
                        >
                        <Select
                          v-model="vehicle.use_class"
                          :options="[
                            { label: '35', value: 35 },
                            { label: '36', value: 36 },
                            { label: '44', value: 44 },
                          ]"
                          option-label="label"
                          option-value="value"
                          show-clear
                          class="w-full"
                        />
                      </div>
                      <div>
                        <label class="text-xs font-semibold text-surface-500 mb-1 block"
                          >Business use %</label
                        >
                        <InputNumber
                          v-model="vehicle.business_pct"
                          :min="0"
                          :max="100"
                          suffix="%"
                          class="w-full"
                        />
                      </div>
                      <div>
                        <label class="text-xs font-semibold text-surface-500 mb-1 block"
                          >Pleasure use %</label
                        >
                        <InputNumber
                          v-model="vehicle.pleasure_pct"
                          :min="0"
                          :max="100"
                          suffix="%"
                          class="w-full"
                        />
                      </div>
                      <div>
                        <label class="text-xs font-semibold text-surface-500 mb-1 block"
                          >Normal radius KM</label
                        >
                        <InputNumber v-model="vehicle.normal_radius" :min="0" class="w-full" />
                      </div>
                      <div>
                        <label class="text-xs font-semibold text-surface-500 mb-1 block"
                          >Maximum radius KM</label
                        >
                        <InputNumber v-model="vehicle.max_radius" :min="0" class="w-full" />
                      </div>
                      <div>
                        <label class="text-xs font-semibold text-surface-500 mb-1 block"
                          >GVW KG</label
                        >
                        <InputNumber v-model="vehicle.gvw" :min="0" class="w-full" />
                      </div>
                    </template>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Class rating</label
                      >
                      <InputText v-model="vehicle.class_rating" maxlength="10" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Liability star</label
                      >
                      <InputText v-model="vehicle.liability_star" maxlength="5" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Collision star</label
                      >
                      <InputText v-model="vehicle.collision_star" maxlength="5" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Vehicle quoted premium</label
                      >
                      <InputNumber
                        v-model="vehicle.quoted_premium"
                        mode="currency"
                        currency="CAD"
                        locale="en-CA"
                        :min="0"
                        class="w-full"
                      />
                    </div>
                  </div>
                </template>
              </Card>
            </section>
          </TabPanel>

          <TabPanel value="coverages" class="p-0 pt-4">
            <div class="space-y-8">
              <Card v-for="(vehicle, vehicleIndex) in form.vehicles" :key="vehicle.vehicle_key">
                <template #title>
                  <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
                    Vehicle {{ vehicleIndex + 1 }}
                    <span class="text-xs text-surface-400 font-normal ml-2">
                      {{ vehicle.year }} {{ vehicle.make }} {{ vehicle.model }}
                    </span>
                  </span>
                </template>
                <template #content>
                  <div>
                    <div
                      class="hidden sm:grid sm:grid-cols-[minmax(8rem,1fr)_minmax(10rem,1.2fr)_minmax(7rem,0.8fr)_minmax(7rem,0.8fr)] gap-2 pb-2 border-b border-surface-200"
                    >
                      <span class="text-xs font-semibold text-surface-500">Coverage</span>
                      <span class="text-xs font-semibold text-surface-500">Status</span>
                      <span class="text-xs font-semibold text-surface-500">Limit</span>
                      <span class="text-xs font-semibold text-surface-500">Deductible</span>
                    </div>
                    <div
                      v-for="coverage in vehicle.coverages"
                      :key="coverage.coverage_code"
                      class="grid grid-cols-2 sm:grid-cols-[minmax(8rem,1fr)_minmax(10rem,1.2fr)_minmax(7rem,0.8fr)_minmax(7rem,0.8fr)] items-center gap-2 py-2 border-b border-surface-100 last:border-0"
                    >
                      <span class="text-xs text-surface-700 col-span-2 sm:col-span-1">
                        {{ coverageCodes.find(([code]) => code === coverage.coverage_code)?.[1] }}
                      </span>
                      <div class="col-span-2 sm:col-span-1">
                        <span class="text-xs font-semibold text-surface-500 mb-1 block sm:hidden"
                          >Status</span
                        >
                        <Select
                          :model-value="coverage.state"
                          :options="coverageStates"
                          option-label="label"
                          option-value="value"
                          size="small"
                          class="w-full"
                          @update:model-value="
                            setCoverageState(vehicle, coverage.coverage_code, $event)
                          "
                        />
                      </div>
                      <div>
                        <span class="text-xs font-semibold text-surface-500 mb-1 block sm:hidden"
                          >Limit</span
                        >
                        <InputNumber
                          v-if="coverage.state === 'included'"
                          v-model="coverage.limit_amount"
                          :min="0"
                          size="small"
                          fluid
                          placeholder="—"
                          :aria-label="`${coverage.coverage_code} limit`"
                        />
                        <span v-else class="text-center text-surface-300">—</span>
                      </div>
                      <div>
                        <span class="text-xs font-semibold text-surface-500 mb-1 block sm:hidden"
                          >Deductible</span
                        >
                        <InputNumber
                          v-if="coverage.state === 'included'"
                          v-model="coverage.deductible"
                          :min="0"
                          size="small"
                          fluid
                          placeholder="—"
                          :aria-label="`${coverage.coverage_code} deductible`"
                        />
                        <span v-else class="text-center text-surface-300">—</span>
                      </div>
                      <div
                        v-if="coverage.state === 'included'"
                        class="col-span-2 sm:col-span-4 grid grid-cols-1 sm:grid-cols-[1fr_2fr_auto] gap-2"
                      >
                        <InputText
                          v-model="coverage.notes"
                          placeholder="Coverage notes"
                          aria-label="Coverage notes"
                        />
                        <div class="space-y-2">
                          <div
                            v-for="(endorsement, index) in coverage.endorsements ?? []"
                            :key="`endorsement-${index}`"
                            class="grid grid-cols-1 sm:grid-cols-[1fr_2fr_auto] gap-2"
                          >
                            <InputText v-model="endorsement.code" placeholder="Endorsement code" />
                            <InputText
                              v-model="endorsement.label"
                              placeholder="Endorsement description"
                            />
                            <Button
                              icon="pi pi-trash"
                              aria-label="Remove endorsement"
                              text
                              rounded
                              severity="danger"
                              @click="coverage.endorsements?.splice(index, 1)"
                            />
                          </div>
                        </div>
                        <Button
                          label="Add endorsement"
                          icon="pi pi-plus"
                          text
                          size="small"
                          @click="addEndorsement(coverage)"
                        />
                      </div>
                    </div>
                  </div>
                </template>
              </Card>
            </div>
          </TabPanel>

          <TabPanel value="drivers" class="p-0 pt-4">
            <section class="space-y-4">
              <div
                v-for="pending in pendingDrivers"
                :key="pending.key"
                class="border border-surface-200 rounded-lg p-4 space-y-3"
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
              <Card
                v-for="(driver, driverIndex) in form.drivers"
                :key="`${driver.member_id}-${driverIndex}`"
              >
                <template #title>
                  <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
                    Driver {{ driverIndex + 1 }}
                    <span class="text-xs text-surface-400 font-normal ml-2">
                      {{ memberOptions.find((member) => member.value === driver.member_id)?.label }}
                    </span>
                  </span>
                </template>
                <template #content>
                  <div
                    class="grid grid-cols-1 gap-3 sm:grid-cols-[1.4fr_1fr_1.2fr_auto] items-end mb-4"
                  >
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Account member</label
                      >
                      <Select
                        v-model="driver.member_id"
                        :options="memberOptions"
                        option-label="label"
                        option-value="value"
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Driver role</label
                      >
                      <Select
                        v-model="driver.role"
                        :options="[
                          { label: 'Principal', value: 'principal' },
                          { label: 'Occasional', value: 'occasional' },
                          { label: 'Excluded', value: 'excluded' },
                        ]"
                        option-label="label"
                        option-value="value"
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Principal vehicle</label
                      >
                      <Select
                        v-model="driver.principal_vehicle_key"
                        :options="vehicleOptions"
                        option-label="label"
                        option-value="value"
                        show-clear
                        class="w-full"
                      />
                    </div>
                    <Button
                      icon="pi pi-trash"
                      aria-label="Remove driver"
                      text
                      rounded
                      severity="danger"
                      @click="removeDriver(driverIndex)"
                    />
                  </div>
                  <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-4">
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Date of birth</label
                      >
                      <InputText v-model="driver.date_of_birth" type="date" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Gender</label
                      >
                      <InputText v-model="driver.gender" maxlength="16" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Marital status</label
                      >
                      <InputText v-model="driver.marital_status" maxlength="20" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Licence number</label
                      >
                      <InputText v-model="driver.licence_number" maxlength="20" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Licence province</label
                      >
                      <InputText v-model="driver.licence_province" maxlength="5" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Licence class</label
                      >
                      <Select
                        v-model="driver.licence_class"
                        :options="['G', 'G2', 'G1', 'M']"
                        show-clear
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Years licensed</label
                      >
                      <InputNumber
                        v-model="driver.years_licensed"
                        :min="0"
                        :max="100"
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >G1 date</label
                      >
                      <InputText v-model="driver.g1_date" type="date" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >G2 date</label
                      >
                      <InputText v-model="driver.g2_date" type="date" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >G date</label
                      >
                      <InputText v-model="driver.g_date" type="date" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Relationship</label
                      >
                      <InputText v-model="driver.relationship" maxlength="50" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Occupation</label
                      >
                      <InputText v-model="driver.occupation" maxlength="100" class="w-full" />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block">
                        Continuously insured since
                      </label>
                      <InputText
                        v-model="driver.continuously_insured_since"
                        type="date"
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block">
                        Current company since
                      </label>
                      <InputText
                        v-model="driver.current_company_since"
                        type="date"
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label class="text-xs font-semibold text-surface-500 mb-1 block"
                        >Current carrier</label
                      >
                      <InputText v-model="driver.current_carrier" maxlength="255" class="w-full" />
                    </div>
                    <div class="flex items-center gap-2">
                      <Checkbox
                        v-model="driver.drivers_training"
                        binary
                        :input-id="`training-${driver.member_id}-${driverIndex}`"
                      />
                      <label
                        :for="`training-${driver.member_id}-${driverIndex}`"
                        class="text-sm text-surface-700 cursor-pointer"
                      >
                        Driver training
                      </label>
                    </div>
                    <div class="flex items-center gap-2">
                      <Checkbox
                        v-model="driver.retired"
                        binary
                        :input-id="`retired-${driver.member_id}-${driverIndex}`"
                      />
                      <label
                        :for="`retired-${driver.member_id}-${driverIndex}`"
                        class="text-sm text-surface-700 cursor-pointer"
                      >
                        Retired
                      </label>
                    </div>
                  </div>
                  <div class="mt-5 space-y-4">
                    <div>
                      <div class="flex items-center justify-between gap-2 mb-2">
                        <span class="text-sm font-semibold text-surface-700">Convictions</span>
                        <Button
                          label="Add"
                          icon="pi pi-plus"
                          text
                          size="small"
                          @click="addConviction(driver)"
                        />
                      </div>
                      <div
                        v-for="(conviction, index) in driver.convictions ?? []"
                        :key="`conviction-${index}`"
                        class="grid grid-cols-1 sm:grid-cols-[1fr_1.4fr_1fr_auto] gap-2 mb-2"
                      >
                        <InputText
                          v-model="conviction.date"
                          type="date"
                          aria-label="Conviction date"
                        />
                        <InputText
                          v-model="conviction.conviction_type"
                          placeholder="Conviction type"
                        />
                        <InputText v-model="conviction.severity" placeholder="Severity" />
                        <Button
                          icon="pi pi-trash"
                          aria-label="Remove conviction"
                          text
                          rounded
                          severity="danger"
                          @click="driver.convictions?.splice(index, 1)"
                        />
                      </div>
                    </div>
                    <div>
                      <div class="flex items-center justify-between gap-2 mb-2">
                        <span class="text-sm font-semibold text-surface-700">Claims</span>
                        <Button
                          label="Add"
                          icon="pi pi-plus"
                          text
                          size="small"
                          @click="addClaim(driver)"
                        />
                      </div>
                      <div
                        v-for="(claim, index) in driver.claims ?? []"
                        :key="`claim-${index}`"
                        class="grid grid-cols-1 sm:grid-cols-[1fr_1.5fr_auto_auto] gap-2 mb-2 items-center"
                      >
                        <InputText v-model="claim.date" type="date" aria-label="Claim date" />
                        <InputText v-model="claim.description" placeholder="Claim description" />
                        <div class="flex items-center gap-2">
                          <Checkbox
                            v-model="claim.at_fault"
                            binary
                            :input-id="`claim-at-fault-${driverIndex}-${index}`"
                          />
                          <label
                            :for="`claim-at-fault-${driverIndex}-${index}`"
                            class="text-xs text-surface-700"
                          >
                            At fault
                          </label>
                        </div>
                        <Button
                          icon="pi pi-trash"
                          aria-label="Remove claim"
                          text
                          rounded
                          severity="danger"
                          @click="driver.claims?.splice(index, 1)"
                        />
                      </div>
                    </div>
                    <div>
                      <div class="flex items-center justify-between gap-2 mb-2">
                        <span class="text-sm font-semibold text-surface-700">Insurance lapses</span>
                        <Button
                          label="Add"
                          icon="pi pi-plus"
                          text
                          size="small"
                          @click="addLapse(driver)"
                        />
                      </div>
                      <div
                        v-for="(lapse, index) in driver.lapses ?? []"
                        :key="`lapse-${index}`"
                        class="grid grid-cols-1 sm:grid-cols-[1fr_1fr_1.3fr_1fr_auto] gap-2 mb-2"
                      >
                        <InputText v-model="lapse.date" type="date" aria-label="Lapse date" />
                        <InputNumber
                          v-model="lapse.duration_months"
                          :min="0"
                          placeholder="Months"
                        />
                        <InputText v-model="lapse.description" placeholder="Description" />
                        <InputText
                          v-model="lapse.reinstate_date"
                          type="date"
                          aria-label="Reinstatement date"
                        />
                        <Button
                          icon="pi pi-trash"
                          aria-label="Remove lapse"
                          text
                          rounded
                          severity="danger"
                          @click="driver.lapses?.splice(index, 1)"
                        />
                      </div>
                    </div>
                  </div>
                </template>
              </Card>
            </section>
          </TabPanel>

          <TabPanel value="review" class="p-0 pt-4">
            <div class="space-y-4">
              <Card>
                <template #title>
                  <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                    >Policy Details</span
                  >
                </template>
                <template #content>
                  <dl class="grid grid-cols-2 md:grid-cols-3 gap-4 text-sm m-0">
                    <div>
                      <dt class="text-surface-500">Policy number</dt>
                      <dd class="font-semibold text-surface-900 m-0">
                        {{ form.policyNumber || "—" }}
                      </dd>
                    </div>
                    <div>
                      <dt class="text-surface-500">Insurer</dt>
                      <dd class="text-surface-700 m-0">
                        {{ selectedAgreement?.insurance_company_name || "—" }}
                      </dd>
                    </div>
                    <div>
                      <dt class="text-surface-500">Premium</dt>
                      <dd class="font-semibold text-primary m-0">
                        {{
                          form.premium == null
                            ? "Not yet known"
                            : form.premium.toLocaleString("en-CA", {
                                style: "currency",
                                currency: "CAD",
                              })
                        }}
                      </dd>
                    </div>
                    <div>
                      <dt class="text-surface-500">Effective date</dt>
                      <dd class="text-surface-700 m-0">{{ dateToIso(form.startDate) }}</dd>
                    </div>
                    <div>
                      <dt class="text-surface-500">Expiry date</dt>
                      <dd class="text-surface-700 m-0">{{ dateToIso(form.expiryDate) }}</dd>
                    </div>
                    <div>
                      <dt class="text-surface-500">Named insureds</dt>
                      <dd class="font-semibold text-surface-900 m-0">
                        {{
                          insuredOptions
                            .filter((member) => form.namedInsuredIds.includes(member.value))
                            .map((member) => member.label)
                            .join(", ") || "None selected"
                        }}
                      </dd>
                    </div>
                  </dl>
                </template>
              </Card>
              <Card>
                <template #title>
                  <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                    >Vehicles</span
                  >
                </template>
                <template #content>
                  <div class="space-y-3">
                    <div
                      v-for="vehicle in form.vehicles"
                      :key="vehicle.vehicle_key"
                      class="border border-surface-200 rounded-lg p-3"
                    >
                      <p class="text-sm font-semibold text-surface-900 m-0">
                        {{ vehicle.year }} {{ vehicle.make }} {{ vehicle.model }}
                      </p>
                      <div class="flex flex-wrap gap-1 mt-2">
                        <Tag
                          v-for="coverage in vehicle.coverages"
                          :key="coverage.coverage_code"
                          :value="`${coverageCodes.find(([code]) => code === coverage.coverage_code)?.[1]}: ${coverageStates.find((state) => state.value === coverage.state)?.label}`"
                          :severity="coverage.state === 'unknown' ? 'warn' : 'secondary'"
                        />
                      </div>
                    </div>
                  </div>
                </template>
              </Card>
              <Card>
                <template #title>
                  <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                    >Drivers</span
                  >
                </template>
                <template #content>
                  <p v-if="!form.drivers.length" class="text-sm text-surface-500 m-0">
                    None added.
                  </p>
                  <div v-else class="grid gap-2 md:grid-cols-2">
                    <div
                      v-for="driver in form.drivers"
                      :key="driver.member_id"
                      class="border border-surface-200 rounded-lg p-3"
                    >
                      <p class="text-sm font-semibold text-surface-900 m-0">
                        {{
                          memberOptions.find((member) => member.value === driver.member_id)?.label
                        }}
                      </p>
                      <p class="text-sm text-surface-500 m-0">
                        {{ driver.role || "Driver" }} · Licence {{ driver.licence_class || "—" }}
                      </p>
                    </div>
                  </div>
                </template>
              </Card>
              <Message severity="info" :closable="false"
                >Save this quote, then review and issue it from the account Quotes tab.</Message
              >
            </div>
          </TabPanel>
        </TabPanels>
      </Tabs>
    </fieldset>
    <Message v-if="formError || memberConflict" severity="error" :closable="false" class="mt-4">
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
    </Message>
    <div class="flex items-center justify-end gap-3 pt-4 mt-4 border-t border-surface-200">
      <div class="flex items-center gap-2">
        <Button
          label="Cancel"
          severity="secondary"
          size="small"
          :disabled="busy"
          @click="emit('cancel')"
        />
        <Button
          :label="quote ? 'Save changes' : 'Save as Quote'"
          icon="pi pi-bookmark"
          size="small"
          :loading="saving"
          :disabled="loadingOptions || !selectedAgreement?.eligible || busy"
          @click="save"
        />
      </div>
    </div>
  </div>
</template>

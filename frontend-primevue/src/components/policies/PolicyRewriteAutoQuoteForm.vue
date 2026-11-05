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
import Step from "primevue/step";
import StepList from "primevue/steplist";
import StepPanel from "primevue/steppanel";
import StepPanels from "primevue/steppanels";
import Stepper from "primevue/stepper";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";
import type { AccountMember } from "@/services/accountsApi";
import {
  policyRewriteApi,
  type PolicyRewriteAgreementOption,
  type PolicyRewriteQuote,
  type PolicyRewriteQuoteInput,
  type RewriteAutoCoverage,
  type RewriteAutoDriver,
  type RewriteAutoVehicle,
} from "@/services/policyRewriteApi";

const props = defineProps<{
  customerCode: string;
  members: AccountMember[];
  quote?: PolicyRewriteQuote | null;
}>();
const emit = defineEmits<{
  cancel: [];
  saved: [];
  busy: [value: boolean];
}>();

const toast = useToast();
const currentStep = ref("0");
const saving = ref(false);
const loadingOptions = ref(false);
const optionError = ref("");
const agreements = ref<PolicyRewriteAgreementOption[]>([]);
const agreementId = ref<number | null>(null);
const formError = ref("");
const coverageCodes = [
  ["tpl", "Third-party liability"],
  ["accident_benefits", "Accident benefits"],
  ["dcpd", "Direct compensation property damage"],
  ["uninsured", "Uninsured automobile"],
  ["collision", "Collision"],
  ["comprehensive", "Comprehensive"],
  ["all_perils", "All Perils"],
  ["specified_perils", "Specified Perils"],
  ["loss_of_use", "Loss of use"],
  ["opcf27", "OPCF 27"],
] as const;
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
  billingType: "company_bill" | "agency_bill";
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
  const firstInsured = props.members.find((member) =>
    ["insured", "entity"].includes(member.member_type),
  );
  const firstMember = props.members[0];
  return {
    startDate: start,
    expiryDate: expiry,
    namedInsuredIds: firstInsured ? [firstInsured.id] : [],
    policyNumber: "",
    premium: null as number | null,
    statementMonth: "",
    billingType: "company_bill" as "company_bill" | "agency_bill",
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
  props.members.map((member) => ({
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
    form.billingType = props.quote.billing_type;
    form.notes = props.quote.notes ?? "";
    form.vehicles = props.quote.auto_contract.vehicles.map((vehicle) => ({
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
    }));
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
  const availableMember = props.members.find(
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
  if (!agreementId.value || !selectedAgreement.value?.eligible) {
    return "Select an eligible insurer agreement.";
  }
  if (!form.namedInsuredIds.length) return "Select at least one named insured.";
  if (!form.vehicles.length) return "Add at least one vehicle.";
  if (form.expiryDate <= form.startDate) return "Expiry must be after the effective date.";
  for (const vehicle of form.vehicles) {
    if (!vehicle.make.trim() || !vehicle.model.trim()) {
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
    billing_type: form.billingType,
    notes: form.notes.trim() || null,
  };
}

async function save() {
  formError.value = validateForm();
  if (formError.value || saving.value) return;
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
    void loadOptions();
  },
);
</script>

<template>
  <div>
    <Message severity="info" :closable="false" class="mb-4">
      This quote is stored only in the new policy workflow. It does not create or update a legacy
      policy.
    </Message>

    <Stepper v-model:value="currentStep" class="w-full">
      <StepList class="overflow-x-auto">
        <Step value="0">Policy Details</Step>
        <Step value="1">Vehicles</Step>
        <Step value="2">Drivers</Step>
        <Step value="3">Coverages</Step>
        <Step value="4">Review &amp; Submit</Step>
      </StepList>
      <StepPanels>
        <StepPanel value="0" class="p-0 pt-6">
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
                  <p v-if="optionError" class="text-sm text-red-700 m-0 mt-1">{{ optionError }}</p>
                  <p
                    v-else-if="!loadingOptions && !eligibleAgreements.length"
                    class="text-sm text-amber-700 m-0 mt-1"
                  >
                    No insurer agreement is eligible for this date and account. Check the Auto NBS
                    insurer, brokerage/branch, and writing-agent agreements.
                  </p>
                  <p v-else-if="selectedAgreement" class="text-xs text-surface-500 m-0 mt-1">
                    Term-opening rate: {{ (selectedAgreement.commission_rate * 100).toFixed(2) }}%.
                    The writing agent is taken from the account owner.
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
                <div>
                  <label
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >
                    Billing
                  </label>
                  <Select
                    v-model="form.billingType"
                    :options="[
                      { label: 'Company bill', value: 'company_bill' },
                      { label: 'Agency bill', value: 'agency_bill' },
                    ]"
                    option-label="label"
                    option-value="value"
                    class="w-full"
                  />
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
        </StepPanel>

        <StepPanel value="1" class="p-0 pt-6">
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
                    <InputText v-model="vehicle.model" aria-label="Vehicle model" class="w-full" />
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
                    <InputText v-model="vehicle.lienholder_postal" maxlength="10" class="w-full" />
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
        </StepPanel>

        <StepPanel value="3" class="p-0 pt-6">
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
        </StepPanel>

        <StepPanel value="2" class="p-0 pt-6">
          <section class="space-y-4">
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
              No drivers have been added to this draft.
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
                    <label class="text-xs font-semibold text-surface-500 mb-1 block">Gender</label>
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
                    <label class="text-xs font-semibold text-surface-500 mb-1 block">G1 date</label>
                    <InputText v-model="driver.g1_date" type="date" class="w-full" />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 mb-1 block">G2 date</label>
                    <InputText v-model="driver.g2_date" type="date" class="w-full" />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 mb-1 block">G date</label>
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
                    <InputText v-model="driver.current_company_since" type="date" class="w-full" />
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
                      <InputNumber v-model="lapse.duration_months" :min="0" placeholder="Months" />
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
        </StepPanel>

        <StepPanel value="4" class="p-0 pt-6">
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
                <p v-if="!form.drivers.length" class="text-sm text-surface-500 m-0">None added.</p>
                <div v-else class="grid gap-2 md:grid-cols-2">
                  <div
                    v-for="driver in form.drivers"
                    :key="driver.member_id"
                    class="border border-surface-200 rounded-lg p-3"
                  >
                    <p class="text-sm font-semibold text-surface-900 m-0">
                      {{ memberOptions.find((member) => member.value === driver.member_id)?.label }}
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
        </StepPanel>
      </StepPanels>
    </Stepper>
    <Message v-if="formError" severity="error" :closable="false" class="mt-4">{{
      formError
    }}</Message>
    <div class="flex items-center justify-between gap-3 pt-4 mt-4 border-t border-surface-200">
      <Button
        v-if="currentStep !== '0'"
        label="Previous"
        icon="pi pi-arrow-left"
        severity="secondary"
        outlined
        size="small"
        :disabled="saving"
        @click="currentStep = String(Number(currentStep) - 1)"
      />
      <span v-else />
      <div class="flex items-center gap-2">
        <Button
          label="Cancel"
          severity="secondary"
          size="small"
          :disabled="saving"
          @click="emit('cancel')"
        />
        <Button
          v-if="currentStep !== '4'"
          label="Next"
          icon="pi pi-arrow-right"
          icon-pos="right"
          size="small"
          @click="currentStep = String(Number(currentStep) + 1)"
        />
        <Button
          v-else
          :label="quote ? 'Save changes' : 'Save as Quote'"
          icon="pi pi-bookmark"
          size="small"
          :loading="saving"
          :disabled="loadingOptions || !selectedAgreement?.eligible"
          @click="save"
        />
      </div>
    </div>
  </div>
</template>

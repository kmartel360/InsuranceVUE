<template>
  <div>
    <!-- Page header -->
    <div class="flex items-center gap-3 mb-6">
      <Button
        icon="pi pi-arrow-left"
        text
        rounded
        severity="secondary"
        size="small"
        @click="router.push('/home-policies')"
      />
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">New Home Policy</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Homeowner, condo &amp; tenant</p>
      </div>
    </div>

    <!-- Stepper -->
    <Stepper v-model:value="currentStep" class="w-full">
      <StepList>
        <Step value="0">Policy Details</Step>
        <Step value="1">Property</Step>
        <Step value="2">Coverage</Step>
        <Step value="3">Review &amp; Submit</Step>
      </StepList>

      <StepPanels>
        <!-- ── Step 1: Policy Details ───────────────────────────────────── -->
        <StepPanel value="0" class="p-0 pt-6">
          <Card>
            <template #content>
              <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Policy Number *</label
                  >
                  <InputText v-model="policy.policy_number" placeholder="HOP-2024-001234" fluid />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Insured Name *</label
                  >
                  <InputText v-model="policy.insured_name" placeholder="Jane Smith" fluid />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Insurer *</label
                  >
                  <AutoComplete
                    v-model="selectedInsurer"
                    :suggestions="filteredInsurers"
                    option-label="name"
                    placeholder="Search insurer…"
                    fluid
                    force-selection
                    @complete="searchInsurers"
                    @item-select="onInsurerSelect"
                    @clear="onInsurerClear"
                  />
                  <p
                    v-if="insurerCommissionRate != null"
                    class="text-xs text-emerald-600 m-0 mt-0.5"
                  >
                    Commission rate: {{ (insurerCommissionRate * 100).toFixed(1) }}%
                  </p>
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Annual Premium</label
                  >
                  <InputNumber
                    v-model="policy.premium"
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    placeholder="$0.00"
                    fluid
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Effective Date *</label
                  >
                  <DatePicker
                    :model-value="policy.start_date ? new Date(policy.start_date) : null"
                    date-format="yy-mm-dd"
                    placeholder="YYYY-MM-DD"
                    fluid
                    @update:model-value="policy.start_date = $event ? toIso($event as Date) : ''"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Expiry Date</label
                  >
                  <DatePicker
                    :model-value="policy.expiry_date ? new Date(policy.expiry_date) : null"
                    date-format="yy-mm-dd"
                    placeholder="YYYY-MM-DD"
                    fluid
                    @update:model-value="policy.expiry_date = $event ? toIso($event as Date) : null"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Broker</label
                  >
                  <InputText :model-value="policy.broker_name ?? ''" disabled fluid />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Branch</label
                  >
                  <InputText :model-value="policy.broker_branch ?? ''" disabled fluid />
                </div>
                <div class="flex flex-col gap-1 md:col-span-2">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Notes</label
                  >
                  <Textarea v-model="policy.notes" rows="3" fluid />
                </div>
              </div>
            </template>
          </Card>
        </StepPanel>

        <!-- ── Step 2: Property ──────────────────────────────────────────── -->
        <StepPanel value="1" class="p-0 pt-6">
          <Card>
            <template #content>
              <div class="grid grid-cols-2 gap-4 md:grid-cols-3">
                <div class="flex flex-col gap-1 md:col-span-3">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Policy Type *</label
                  >
                  <Select
                    v-model="detail.policy_type"
                    :options="POLICY_TYPES"
                    option-label="label"
                    option-value="value"
                    placeholder="Select…"
                    class="w-full md:w-48"
                  />
                </div>
                <div class="flex flex-col gap-1 md:col-span-2">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Risk Address</label
                  >
                  <InputText v-model="detail.risk_address" placeholder="Street address" fluid />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >City</label
                  >
                  <InputText v-model="detail.risk_city" fluid />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Province</label
                  >
                  <InputText v-model="detail.risk_province" fluid />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Postal Code</label
                  >
                  <InputText v-model="detail.risk_postal_code" fluid />
                </div>
                <div v-if="detail.policy_type !== 'tenant'" class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Year Built</label
                  >
                  <InputNumber v-model="detail.year_built" :use-grouping="false" fluid />
                </div>
                <div v-if="detail.policy_type !== 'tenant'" class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Construction</label
                  >
                  <Select
                    v-model="detail.construction_type"
                    :options="CONSTRUCTION_TYPES"
                    option-label="label"
                    option-value="value"
                    placeholder="Select…"
                    class="w-full"
                    show-clear
                  />
                </div>
                <div v-if="detail.policy_type !== 'tenant'" class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Roof Type</label
                  >
                  <Select
                    v-model="detail.roof_type"
                    :options="ROOF_TYPES"
                    option-label="label"
                    option-value="value"
                    placeholder="Select…"
                    class="w-full"
                    show-clear
                  />
                </div>
                <div v-if="detail.policy_type !== 'tenant'" class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Roof Year</label
                  >
                  <InputNumber v-model="detail.roof_year" :use-grouping="false" fluid />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Square Footage</label
                  >
                  <InputNumber v-model="detail.square_footage" fluid />
                </div>
                <div v-if="detail.policy_type !== 'tenant'" class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Stories</label
                  >
                  <InputNumber v-model="detail.num_stories" :use-grouping="false" fluid />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Occupancy</label
                  >
                  <Select
                    v-model="detail.occupancy_type"
                    :options="OCCUPANCY_TYPES"
                    option-label="label"
                    option-value="value"
                    placeholder="Select…"
                    class="w-full"
                    show-clear
                  />
                </div>
              </div>
            </template>
          </Card>
        </StepPanel>

        <!-- ── Step 3: Coverage ────────────────────────────────────────── -->
        <StepPanel value="2" class="p-0 pt-6">
          <Card>
            <template #content>
              <div
                class="grid items-center gap-x-4 gap-y-3"
                style="grid-template-columns: 170px 190px 1fr"
              >
                <template v-if="detail.policy_type === 'homeowner'">
                  <span class="text-sm font-semibold text-surface-900">Building Limit</span>
                  <Select
                    v-model="detail.all_peril_deductible"
                    :options="DEDUCTIBLE_OPTIONS"
                    option-label="label"
                    option-value="value"
                    placeholder="Deductible…"
                    class="w-full"
                    show-clear
                  />
                  <InputNumber
                    v-model="detail.dwelling_limit"
                    mode="currency"
                    currency="CAD"
                    locale="en-CA"
                    :min-fraction-digits="0"
                    class="w-full"
                    @update:model-value="onBuildingLimitChange"
                  />
                </template>

                <span class="text-sm font-semibold text-surface-900">Contents</span>
                <Select
                  v-if="detail.policy_type !== 'homeowner'"
                  v-model="detail.all_peril_deductible"
                  :options="DEDUCTIBLE_OPTIONS"
                  option-label="label"
                  option-value="value"
                  placeholder="Deductible…"
                  class="w-full"
                  show-clear
                />
                <span v-else class="text-sm text-surface-300">—</span>
                <InputNumber
                  v-model="detail.contents_limit"
                  mode="currency"
                  currency="CAD"
                  locale="en-CA"
                  :min-fraction-digits="0"
                  class="w-full"
                  @update:model-value="handleContentsChange"
                />

                <span class="text-sm font-semibold text-surface-900"
                  >Additional Living Expenses</span
                >
                <span class="text-sm text-surface-300">—</span>
                <InputNumber
                  v-model="detail.additional_living"
                  mode="currency"
                  currency="CAD"
                  locale="en-CA"
                  :min-fraction-digits="0"
                  class="w-full"
                />

                <span class="text-sm font-semibold text-surface-900">Liability</span>
                <span class="text-sm text-surface-300">—</span>
                <Select
                  v-model="detail.liability_limit"
                  :options="LIABILITY_OPTIONS"
                  option-label="label"
                  option-value="value"
                  placeholder="Select…"
                  class="w-full"
                />
              </div>

              <div class="flex items-center gap-6 mt-4 pt-3 border-t border-surface-100">
                <div class="flex items-center gap-2">
                  <Checkbox v-model="detail.all_risk_contents" :binary="true" input-id="arc" />
                  <label for="arc" class="text-sm text-surface-700 cursor-pointer"
                    >All Risk Contents</label
                  >
                </div>
                <div v-if="detail.policy_type === 'condo'" class="flex items-center gap-2">
                  <Checkbox v-model="detail.unit_owners_protection" :binary="true" input-id="uop" />
                  <label for="uop" class="text-sm text-surface-700 cursor-pointer"
                    >Unit Owner's Protection</label
                  >
                </div>
              </div>

              <div class="border-t border-surface-100 pt-4 mt-4">
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider block mb-3"
                  >Endorsements</label
                >
                <div class="flex flex-wrap gap-3">
                  <div
                    v-for="preset in endorsementsForType"
                    :key="preset.code"
                    class="flex items-center gap-2"
                  >
                    <Checkbox
                      :binary="true"
                      :model-value="isEndorsementActive(preset.code)"
                      :input-id="`end_${preset.code}`"
                      @update:model-value="toggleEndorsement(preset.code, preset.label, $event as boolean)"
                    />
                    <label :for="`end_${preset.code}`" class="text-sm text-surface-700 cursor-pointer">{{
                      preset.label
                    }}</label>
                  </div>
                </div>
              </div>
            </template>
          </Card>
        </StepPanel>

        <!-- ── Step 4: Review & Submit ─────────────────────────────────── -->
        <StepPanel value="3" class="p-0 pt-6">
          <div class="space-y-4">
            <Card>
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                  >Policy Details</span
                >
              </template>
              <template #content>
                <div class="grid grid-cols-2 gap-x-6 gap-y-2 text-sm md:grid-cols-3">
                  <div>
                    <span class="text-surface-500">Number:</span>
                    <span class="font-semibold text-surface-900 ml-1">{{
                      policy.policy_number || "—"
                    }}</span>
                  </div>
                  <div>
                    <span class="text-surface-500">Insured:</span>
                    <span class="font-semibold text-surface-900 ml-1">{{
                      policy.insured_name || "—"
                    }}</span>
                  </div>
                  <div>
                    <span class="text-surface-500">Insurer:</span>
                    <span class="text-surface-700 ml-1">{{ policy.insurer_name || "—" }}</span>
                  </div>
                  <div>
                    <span class="text-surface-500">Effective:</span>
                    <span class="text-surface-700 ml-1">{{ policy.start_date || "—" }}</span>
                  </div>
                  <div>
                    <span class="text-surface-500">Expiry:</span>
                    <span class="text-surface-700 ml-1">{{ policy.expiry_date || "—" }}</span>
                  </div>
                  <div>
                    <span class="text-surface-500">Premium:</span>
                    <span class="font-semibold text-primary ml-1">{{
                      policy.premium != null ? fmtCurrency(policy.premium) : "—"
                    }}</span>
                  </div>
                </div>
              </template>
            </Card>

            <Card>
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                  >Property &amp; Coverage</span
                >
              </template>
              <template #content>
                <div class="grid grid-cols-2 gap-x-6 gap-y-2 text-sm md:grid-cols-3">
                  <div>
                    <span class="text-surface-500">Type:</span>
                    <span class="font-semibold text-surface-900 ml-1 capitalize">{{
                      detail.policy_type || "—"
                    }}</span>
                  </div>
                  <div>
                    <span class="text-surface-500">Address:</span>
                    <span class="text-surface-700 ml-1">{{ detail.risk_address || "—" }}</span>
                  </div>
                  <div v-if="detail.dwelling_limit != null">
                    <span class="text-surface-500">Dwelling:</span>
                    <span class="font-semibold text-surface-900 ml-1">{{
                      fmtCurrency(detail.dwelling_limit)
                    }}</span>
                  </div>
                  <div v-if="detail.contents_limit != null">
                    <span class="text-surface-500">Contents:</span>
                    <span class="font-semibold text-surface-900 ml-1">{{
                      fmtCurrency(detail.contents_limit)
                    }}</span>
                  </div>
                  <div v-if="detail.liability_limit != null">
                    <span class="text-surface-500">Liability:</span>
                    <span class="font-semibold text-surface-900 ml-1">{{
                      fmtCurrency(detail.liability_limit)
                    }}</span>
                  </div>
                </div>
              </template>
            </Card>

            <Message v-if="validationErrors.length" severity="error" :closable="false">
              <ul class="m-0 pl-4 text-sm space-y-0.5">
                <li v-for="e in validationErrors" :key="e">{{ e }}</li>
              </ul>
            </Message>
          </div>
        </StepPanel>
      </StepPanels>
    </Stepper>

    <!-- Navigation footer -->
    <div class="flex items-center justify-between gap-3 pt-4 mt-4 border-t border-surface-200">
      <Button
        v-if="stepIndex > 0"
        label="Previous"
        icon="pi pi-arrow-left"
        severity="secondary"
        outlined
        size="small"
        :disabled="saving"
        @click="goPrev"
      />
      <span v-else />

      <div class="flex items-center gap-2">
        <Button
          v-if="!isLastStep"
          label="Next"
          icon="pi pi-arrow-right"
          icon-pos="right"
          size="small"
          @click="goNext"
        />
        <template v-else>
          <Button
            label="Save as Quote"
            icon="pi pi-bookmark"
            size="small"
            severity="secondary"
            :loading="saving"
            @click="saveAsQuote"
          />
          <Button
            label="Bind Policy"
            icon="pi pi-check"
            icon-pos="right"
            size="small"
            :loading="saving"
            @click="submit"
          />
        </template>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Card from "primevue/card";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import AutoComplete from "primevue/autocomplete";
import Textarea from "primevue/textarea";
import DatePicker from "primevue/datepicker";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import Message from "primevue/message";
import Stepper from "primevue/stepper";
import StepList from "primevue/steplist";
import Step from "primevue/step";
import StepPanels from "primevue/steppanels";
import StepPanel from "primevue/steppanel";
import {
  homeApi,
  POLICY_TYPES,
  CONSTRUCTION_TYPES,
  ROOF_TYPES,
  OCCUPANCY_TYPES,
  COMMON_ENDORSEMENTS,
  DEDUCTIBLE_OPTIONS,
  newHomePolicyDetail,
  type HomePolicyPayload,
  type HomePolicyDetail,
} from "@/services/homePolicyApi";
import { insuranceCompaniesApi, type InsuranceCompany } from "@/services/insuranceCompaniesApi";
import { commissionsApi } from "@/services/commissionsApi";
import { api } from "@/services/api";

const router = useRouter();
const route = useRoute();
const toast = useToast();

const linkedCustomerCode = route.query.customer_code as string | undefined;

const currentStep = ref("0");
const saving = ref(false);

const allInsurers = ref<InsuranceCompany[]>([]);
const filteredInsurers = ref<InsuranceCompany[]>([]);
const selectedInsurer = ref<InsuranceCompany | string | null>(null);
const insurerCommissionRate = ref<number | null>(null);

function searchInsurers(event: { query: string }) {
  const q = event.query.toLowerCase();
  filteredInsurers.value = allInsurers.value.filter((c) => c.name.toLowerCase().includes(q));
}

async function onInsurerSelect(event: { value: InsuranceCompany }) {
  const company = event.value;
  policy.value.insurer_name = company.name;
  policy.value.insurance_company_id = company.id;
  insurerCommissionRate.value = null;
  try {
    const agreements = await commissionsApi.getAgreements({
      insurance_company_id: company.id,
      is_active: true,
    });
    if (agreements?.length) {
      insurerCommissionRate.value = agreements[0].commission_rate ?? null;
    }
  } catch {
    /* non-fatal */
  }
}

function onInsurerClear() {
  policy.value.insurer_name = null;
  policy.value.insurance_company_id = null;
  insurerCommissionRate.value = null;
}

const policy = ref<
  HomePolicyPayload & {
    broker_name?: string | null;
    broker_branch?: string | null;
    insurance_company_id?: number | null;
  }
>({
  policy_number: "",
  insured_name: (route.query.insured_name as string) ?? "",
  insurer_name: null,
  broker_name: null,
  broker_branch: null,
  start_date: "",
  expiry_date: null,
  premium: null,
  notes: null,
});

const detail = ref<Partial<HomePolicyDetail>>(newHomePolicyDetail());

const LIABILITY_OPTIONS = [
  { label: "$1,000,000", value: 1_000_000 },
  { label: "$2,000,000", value: 2_000_000 },
  { label: "$5,000,000", value: 5_000_000 },
];

const HOMEOWNER_CONDO_ENDORSEMENTS = COMMON_ENDORSEMENTS;
const TENANT_ENDORSEMENTS = COMMON_ENDORSEMENTS.filter((e) => e.code !== "SERVICE_LINE");

const endorsementsForType = computed(() => {
  if (detail.value.policy_type === "tenant") return TENANT_ENDORSEMENTS;
  return HOMEOWNER_CONDO_ENDORSEMENTS;
});

function isEndorsementActive(code: string): boolean {
  return (detail.value.endorsements ?? []).some((e) => e.code === code);
}

function toggleEndorsement(code: string, label: string, active: boolean) {
  const list = [...(detail.value.endorsements ?? [])];
  if (active) {
    list.push({ code, label });
  } else {
    const idx = list.findIndex((e) => e.code === code);
    if (idx !== -1) list.splice(idx, 1);
  }
  detail.value = { ...detail.value, endorsements: list };
}

function onBuildingLimitChange(val: number | null) {
  if (val != null && val > 0) {
    detail.value.contents_limit = Math.round(val * 0.6);
    detail.value.additional_living = Math.round(val * 0.6);
  }
}

function onContentsLimitChange(val: number | null) {
  if (val != null && val > 0) {
    detail.value.additional_living = Math.round(val * 0.6);
  }
}

function handleContentsChange(val: number | null) {
  if (detail.value.policy_type !== "homeowner") {
    onContentsLimitChange(val);
  }
}

const STEPS = ["0", "1", "2", "3"];
const stepIndex = computed(() => STEPS.indexOf(currentStep.value));
const isLastStep = computed(() => currentStep.value === "3");

const validationErrors = computed<string[]>(() => {
  const errors: string[] = [];
  if (!policy.value.policy_number.trim()) errors.push("Policy number is required.");
  if (!policy.value.insured_name.trim()) errors.push("Insured name is required.");
  if (!policy.value.start_date) errors.push("Effective date is required.");
  if (!detail.value.policy_type) errors.push("Policy type is required.");
  return errors;
});

function toIso(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function fmtCurrency(n: number) {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    maximumFractionDigits: 0,
  }).format(n);
}

function goNext() {
  const next = STEPS[stepIndex.value + 1];
  if (next) currentStep.value = next;
}

function goPrev() {
  const prev = STEPS[stepIndex.value - 1];
  if (prev) currentStep.value = prev;
}

async function saveAsQuote() {
  if (validationErrors.value.length) {
    toast.add({ severity: "warn", summary: "Please fix the errors before saving.", life: 4000 });
    return;
  }
  saving.value = true;
  try {
    const created = await homeApi.createFull(
      {
        ...policy.value,
        client_customer_code: linkedCustomerCode ?? null,
        policy_status: "quote",
      } as HomePolicyPayload,
      detail.value,
    );
    toast.add({ severity: "success", summary: "Quote saved", life: 3000 });
    router.push(`/home-policies/${created.id}`);
  } catch (err: unknown) {
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Failed to save quote.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    saving.value = false;
  }
}

async function submit() {
  if (validationErrors.value.length) {
    toast.add({
      severity: "warn",
      summary: "Please fix the errors before submitting.",
      life: 4000,
    });
    return;
  }
  saving.value = true;
  try {
    const created = await homeApi.createFull(
      { ...policy.value, client_customer_code: linkedCustomerCode ?? null } as HomePolicyPayload,
      detail.value,
    );
    toast.add({ severity: "success", summary: "Policy bound successfully", life: 3000 });
    if (linkedCustomerCode) {
      router.push(`/accounts/${linkedCustomerCode}?tab=home-policies`);
    } else {
      router.push(`/home-policies/${created.id}`);
    }
  } catch (err: unknown) {
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Failed to create policy.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    saving.value = false;
  }
}

onMounted(async () => {
  try {
    allInsurers.value = await insuranceCompaniesApi.list();
  } catch {
    /* non-fatal */
  }

  try {
    const { data } = await api.get("/users/me");
    const user = data;
    const pi = user.personal_info;
    if (pi?.full_name) policy.value.broker_name = pi.full_name;
    else if (pi?.first_name || pi?.last_name)
      policy.value.broker_name = [pi.first_name, pi.last_name].filter(Boolean).join(" ");
    if (user.branch_name) policy.value.broker_branch = user.branch_name;
  } catch {
    /* non-fatal */
  }
});
</script>

<template>
  <div>
    <Message v-if="catalogueError" severity="error" :closable="false" class="mb-4">
      {{ catalogueError }}
      <Button
        v-if="policy.start_date"
        label="Retry catalogue"
        text
        size="small"
        @click="retryCatalogue"
      />
    </Message>
    <!-- Page header -->
    <div class="flex items-center gap-3 mb-6">
      <Button
        icon="pi pi-arrow-left"
        text
        rounded
        severity="secondary"
        size="small"
        @click="router.push('/auto-policies')"
      />
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">New Auto Policy</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Ontario OAP-1</p>
      </div>
    </div>

    <!-- Stepper -->
    <AutoQuoteImportPreview
      v-if="importPreview"
      :preview="importPreview"
      :busy="saving || importing"
      @apply="applyPdfImport"
      @discard="importPreview = null"
    />
    <Message
      v-for="notice in importNotices"
      :key="notice"
      severity="warn"
      :closable="false"
      class="mb-3"
      >{{ notice }}</Message
    >
    <Stepper v-model:value="currentStep" class="w-full">
      <StepList>
        <Step value="0">Policy Details</Step>
        <Step value="1">Vehicles</Step>
        <Step value="2">Drivers</Step>
        <Step value="3">Coverages</Step>
        <Step value="4">Review &amp; Submit</Step>
      </StepList>

      <StepPanels>
        <!-- ── Step 1: Policy Details ───────────────────────────────────── -->
        <StepPanel value="0" class="p-0 pt-6">
          <!-- PDF import banner -->
          <div
            class="flex items-center gap-3 mb-4 p-3 rounded-lg bg-surface-50 border border-surface-200"
          >
            <i class="pi pi-file-pdf text-primary text-lg" />
            <div class="flex-1">
              <p class="text-sm font-semibold text-surface-900 m-0">Import from Applied PDF</p>
              <p class="text-xs text-surface-500 m-0">
                Pre-fills vehicles, drivers, coverages, insured name, and effective date
              </p>
            </div>
            <label class="cursor-pointer">
              <Button
                label="Choose PDF"
                icon="pi pi-upload"
                size="small"
                severity="secondary"
                outlined
                as="span"
              />
              <input
                type="file"
                accept=".pdf"
                class="hidden"
                :disabled="importing"
                @change="onImportPolicy"
              />
            </label>
            <ProgressSpinner v-if="importing" style="width: 24px; height: 24px" stroke-width="4" />
          </div>

          <Card>
            <template #content>
              <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Policy Number *</label
                  >
                  <InputText v-model="policy.policy_number" placeholder="OAP-2024-001234" fluid />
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

        <!-- ── Step 2: Vehicles ────────────────────────────────────────── -->
        <StepPanel value="1" class="p-0 pt-6">
          <div class="space-y-4">
            <VehicleCard
              v-for="(v, i) in vehicles"
              :key="i"
              :model-value="v"
              :catalogue="catalogue"
              :index="i"
              @update:model-value="vehicles[i] = $event"
              @remove="removeVehicle(i)"
            />
            <Button
              icon="pi pi-plus"
              label="Add Vehicle"
              severity="secondary"
              outlined
              size="small"
              @click="addVehicle"
            />
          </div>
        </StepPanel>

        <!-- ── Step 3: Drivers ─────────────────────────────────────────── -->
        <StepPanel value="2" class="p-0 pt-6">
          <div class="space-y-4">
            <DriverCard
              v-for="(d, i) in drivers"
              :key="i"
              :model-value="d"
              :index="i"
              :vehicles="vehicles"
              :effective-date="policy.start_date"
              @update:model-value="drivers[i] = $event"
              @remove="removeDriver(i)"
            />
            <Button
              icon="pi pi-plus"
              label="Add Driver"
              severity="secondary"
              outlined
              size="small"
              @click="openAddDriverFinder"
            />
          </div>
        </StepPanel>

        <!-- ── Step 4: Coverages ───────────────────────────────────────── -->
        <StepPanel value="3" class="p-0 pt-6">
          <Message v-if="loadingCatalogue" severity="info" :closable="false" class="mb-4">
            Loading coverage definitions…
          </Message>
          <div v-if="vehicles.length === 0" class="text-center py-10 text-surface-400 text-sm">
            No vehicles added yet. Go back to Step 2.
          </div>
          <div v-else class="space-y-8">
            <VehicleCoverageGrid
              v-if="catalogue"
              v-for="(v, i) in vehicles"
              :key="i"
              :model-value="v.coverages"
              :vehicle="v"
              :vehicle-idx="i"
              :drivers="drivers"
              :catalogue="catalogue"
              @update:model-value="vehicles[i] = { ...vehicles[i], coverages: $event }"
              @update:vehicle="vehicles[i] = $event"
            />
          </div>
        </StepPanel>

        <!-- ── Step 5: Review & Submit ─────────────────────────────────── -->
        <StepPanel value="4" class="p-0 pt-6">
          <div class="space-y-4">
            <!-- Policy summary -->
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

            <!-- Vehicles summary -->
            <Card>
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
                  Vehicles
                  <span class="text-xs text-surface-400 font-normal ml-2">{{
                    vehicles.length
                  }}</span>
                </span>
              </template>
              <template #content>
                <div v-if="vehicles.length === 0" class="text-surface-400 text-sm">None added.</div>
                <div v-else class="space-y-3">
                  <div
                    v-for="(v, i) in vehicles"
                    :key="i"
                    class="border border-surface-200 rounded-lg p-3"
                  >
                    <p class="text-sm font-semibold text-surface-900 m-0">
                      {{ v.year }} {{ v.make }} {{ v.model }}
                      <span v-if="v.trim" class="font-normal text-surface-500">{{ v.trim }}</span>
                    </p>
                    <p class="text-xs text-surface-500 m-0 mt-0.5">
                      {{ [v.plate, v.vin].filter(Boolean).join(" · ") || "No plate/VIN" }}
                    </p>
                    <div class="flex flex-wrap gap-1 mt-2">
                      <Tag
                        v-for="c in v.coverages.filter((c) => !c.is_waived)"
                        :key="c.coverage_code"
                        :value="SHORT_LABELS[c.coverage_code] ?? c.coverage_code"
                        severity="secondary"
                        class="text-xs"
                      />
                    </div>
                  </div>
                </div>
              </template>
            </Card>

            <!-- Drivers summary -->
            <Card>
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
                  Drivers
                  <span class="text-xs text-surface-400 font-normal ml-2">{{
                    drivers.length
                  }}</span>
                </span>
              </template>
              <template #content>
                <div v-if="drivers.length === 0" class="text-surface-400 text-sm">None added.</div>
                <div v-else class="grid gap-2 md:grid-cols-2">
                  <div
                    v-for="(d, i) in drivers"
                    :key="i"
                    class="flex items-start gap-2 border border-surface-200 rounded-lg p-3"
                  >
                    <i class="pi pi-user text-surface-400 mt-0.5" />
                    <div>
                      <p class="text-sm font-semibold text-surface-900 m-0">
                        {{ d.first_name }} {{ d.last_name }}
                      </p>
                      <p class="text-xs text-surface-500 m-0">
                        {{ d.role ?? "driver" }} · Licence {{ d.licence_class ?? "?" }}
                      </p>
                    </div>
                  </div>
                </div>
              </template>
            </Card>

            <!-- Validation errors -->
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

  <MemberFinderDialog
    v-model="showAddDriverFinder"
    title="Add driver"
    :allow-create="false"
    @select="onAddDriverMemberSelected"
  />
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Card from "primevue/card";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import AutoComplete from "primevue/autocomplete";
import Textarea from "primevue/textarea";
import DatePicker from "primevue/datepicker";
import ProgressSpinner from "primevue/progressspinner";
import Tag from "primevue/tag";
import Message from "primevue/message";
import Stepper from "primevue/stepper";
import StepList from "primevue/steplist";
import Step from "primevue/step";
import StepPanels from "primevue/steppanels";
import StepPanel from "primevue/steppanel";
import VehicleCard from "../components/VehicleCard.vue";
import DriverCard from "../components/DriverCard.vue";
import { removeVehicleAssignments } from "@/services/autoDriverAssignments";
import VehicleCoverageGrid from "../components/VehicleCoverageGrid.vue";
import AutoQuoteImportPreview from "../components/AutoQuoteImportPreview.vue";
import {
  importedAutoVehicles,
  importedAutoDrivers,
  type AutoQuoteImportMode,
} from "@/services/autoQuoteImport";
import MemberFinderDialog from "@/components/members/MemberFinderDialog.vue";
import { useAddDriverViaMemberFinder } from "../composables/useAddDriverViaMemberFinder";
import { useAutoCoverageCatalogue } from "../composables/useAutoCoverageCatalogue";
import {
  newCatalogueCoverages,
  catalogueCoverageErrors,
} from "@/services/autoCoverageCompatibility";
import {
  autoApi,
  newVehicle,
  newDriver,
  type AutoPolicyPayload,
  type AutoVehicle,
  type AutoDriver,
  type AppliedQuoteResult,
} from "@/services/autoPolicyApi";
import { insuranceCompaniesApi, type InsuranceCompany } from "@/services/insuranceCompaniesApi";
import { commissionsApi } from "@/services/commissionsApi";
import { api } from "@/services/api";

const router = useRouter();
const toast = useToast();

// Pre-populate from account detail page query params
const route = useRoute();

const linkedCustomerCode = route.query.customer_code as string | undefined;

// ─── State ────────────────────────────────────────────────────────────────────

const currentStep = ref("0");
const saving = ref(false);
const importing = ref(false);
const importPreview = ref<AppliedQuoteResult | null>(null);
const importNotices = ref<string[]>([]);

// Insurer autocomplete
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
  AutoPolicyPayload & {
    notes?: string | null;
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

const {
  catalogue,
  loading: loadingCatalogue,
  error: catalogueError,
  retry: retryCatalogue,
} = useAutoCoverageCatalogue(() => policy.value.start_date);
const initialVehicle = { ...newVehicle(), coverages: [] };
const vehicles = ref<AutoVehicle[]>([initialVehicle]);
watch(catalogue, (value) => {
  if (!value) return;
  for (const vehicle of vehicles.value)
    if (vehicle.vehicle_uuid === initialVehicle.vehicle_uuid && !vehicle.coverages.length)
      vehicle.coverages = newCatalogueCoverages(value, vehicle.ownership);
});
const drivers = ref<AutoDriver[]>([newDriver()]);

const STEPS = ["0", "1", "2", "3", "4"];
const stepIndex = computed(() => STEPS.indexOf(currentStep.value));
const isLastStep = computed(() => currentStep.value === "4");

const SHORT_LABELS: Record<string, string> = {
  tpl: "TPL",
  accident_benefits: "AB",
  dcpd: "DCPD",
  uninsured: "Unins.",
  collision: "Coll.",
  comprehensive: "Comp.",
  all_perils: "All Perils",
  specified_perils: "Spec. Perils",
  loss_of_use: "LOU",
  opcf27: "OPCF27",
};

// ─── Validation ───────────────────────────────────────────────────────────────

const validationErrors = computed<string[]>(() => {
  const errors: string[] = [];
  if (!catalogue.value)
    errors.push(catalogueError.value || "Load the coverage catalogue before saving.");
  if (!policy.value.policy_number.trim()) errors.push("Policy number is required.");
  if (!policy.value.insured_name.trim()) errors.push("Insured name is required.");
  if (!policy.value.start_date) errors.push("Effective date is required.");
  if (vehicles.value.length === 0) errors.push("At least one vehicle is required.");
  vehicles.value.forEach((v, i) => {
    if (catalogue.value)
      errors.push(
        ...catalogueCoverageErrors(v.coverages, catalogue.value, v.ownership).map(
          (error) => `Vehicle ${i + 1}: ${error}`,
        ),
      );
    if (!v.year) errors.push(`Vehicle ${i + 1}: year is required.`);
    if (!v.make.trim()) errors.push(`Vehicle ${i + 1}: make is required.`);
    if (!v.model.trim()) errors.push(`Vehicle ${i + 1}: model is required.`);
  });
  drivers.value.forEach((d, i) => {
    if (!d.first_name.trim()) errors.push(`Driver ${i + 1}: first name is required.`);
    if (!d.last_name.trim()) errors.push(`Driver ${i + 1}: last name is required.`);
  });
  return errors;
});

// ─── Helpers ──────────────────────────────────────────────────────────────────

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

function addVehicle() {
  if (!catalogue.value) {
    toast.add({
      severity: "error",
      summary: "Load the coverage catalogue before adding vehicles",
      life: 4000,
    });
    return;
  }
  const vehicle = newVehicle();
  vehicle.coverages = newCatalogueCoverages(catalogue.value, vehicle.ownership);
  vehicles.value.push(vehicle);
}

function removeVehicle(i: number) {
  const key = vehicles.value[i]?.vehicle_uuid;
  if (key) drivers.value = removeVehicleAssignments(drivers.value, vehicles.value, key);
  if (vehicles.value.length <= 1) return;
  vehicles.value.splice(i, 1);
}

const {
  showFinder: showAddDriverFinder,
  openFinder: openAddDriverFinder,
  onMemberSelected: onAddDriverMemberSelected,
} = useAddDriverViaMemberFinder((d) => drivers.value.push(d));

function removeDriver(i: number) {
  drivers.value.splice(i, 1);
}

function goNext() {
  const next = STEPS[stepIndex.value + 1];
  if (next) currentStep.value = next;
}

function goPrev() {
  const prev = STEPS[stepIndex.value - 1];
  if (prev) currentStep.value = prev;
}

// ─── Submit ───────────────────────────────────────────────────────────────────

async function onImportPolicy(evt: Event) {
  const input = evt.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  importing.value = true;
  try {
    importPreview.value = await autoApi.parseQuote(file);
  } catch (error: unknown) {
    const response = error as { response?: { data?: { message?: string; error?: string } } };
    toast.add({
      severity: "error",
      summary: "Failed to parse PDF",
      detail:
        response.response?.data?.message ??
        response.response?.data?.error ??
        "No draft changes were applied.",
      life: 5000,
    });
  } finally {
    importing.value = false;
    input.value = "";
  }
}

function applyPdfImport(mode: AutoQuoteImportMode) {
  const result = importPreview.value;
  if (!result) return;
  try {
    importNotices.value = [...new Set([...importNotices.value, ...(result.warnings ?? [])])];
    const importedVehicles = importedAutoVehicles(result);
    const importedDrivers = importedAutoDrivers(result, importedVehicles);
    if (mode === "replace") {
      if (result.insured_name) policy.value.insured_name = result.insured_name;
      if (result.effective_date) policy.value.start_date = result.effective_date;
      policy.value.premium = result.premium ?? null;
      if (result.carrier) {
        const match = allInsurers.value.find(
          (c) =>
            c.name.toLowerCase().includes(result.carrier!.toLowerCase()) ||
            result.carrier!.toLowerCase().includes(c.name.toLowerCase()),
        );
        if (match) {
          selectedInsurer.value = match;
          policy.value.insurer_name = match.name;
          policy.value.insurance_company_id = match.id;
        } else {
          policy.value.insurer_name = result.carrier;
          selectedInsurer.value = result.carrier;
          policy.value.insurance_company_id = null;
        }
      }
    }
    vehicles.value =
      mode === "append" ? [...vehicles.value, ...importedVehicles] : importedVehicles;
    drivers.value = mode === "append" ? [...drivers.value, ...importedDrivers] : importedDrivers;
    importPreview.value = null;
    toast.add({
      severity: "info",
      summary: "Draft updated from PDF",
      detail: "Review selections, expiry date and driver member links before saving.",
      life: 5000,
    });
  } catch (error: unknown) {
    toast.add({
      severity: "error",
      summary: "Import was not applied",
      detail: error instanceof Error ? error.message : "The imported assets are invalid.",
      life: 5000,
    });
  }
}

async function saveAsQuote() {
  if (validationErrors.value.length) {
    toast.add({ severity: "warn", summary: "Please fix the errors before saving.", life: 4000 });
    return;
  }
  saving.value = true;
  try {
    const created = await autoApi.createFull(
      {
        ...policy.value,
        client_customer_code: linkedCustomerCode ?? null,
        policy_status: "quote",
      } as AutoPolicyPayload,
      vehicles.value,
      drivers.value,
    );
    toast.add({ severity: "success", summary: "Quote saved", life: 3000 });
    router.push(`/auto-policies/${created.id}`);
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
    const created = await autoApi.createFull(
      { ...policy.value, client_customer_code: linkedCustomerCode ?? null } as AutoPolicyPayload,
      vehicles.value,
      drivers.value,
    );
    toast.add({ severity: "success", summary: "Policy bound successfully", life: 3000 });
    if (linkedCustomerCode) {
      router.push(`/accounts/${linkedCustomerCode}?tab=auto-policies`);
    } else {
      router.push(`/auto-policies/${created.id}`);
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
  // Load insurer list
  try {
    allInsurers.value = await insuranceCompaniesApi.list();
  } catch {
    /* non-fatal */
  }

  // Pre-fill broker name and branch from current user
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

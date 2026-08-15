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
        @click="router.push('/auto-policies')"
      />
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">New Auto Policy</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Ontario OAP-1</p>
      </div>
    </div>

    <!-- Stepper -->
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
          <Card>
            <template #content>
              <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Policy Number *</label>
                  <InputText v-model="policy.policy_number" placeholder="OAP-2024-001234" fluid />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Insured Name *</label>
                  <InputText v-model="policy.insured_name" placeholder="Jane Smith" fluid />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Insurer *</label>
                  <InputText v-model="policy.insurer_name" placeholder="Intact Insurance" fluid />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Annual Premium</label>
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
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Effective Date *</label>
                  <DatePicker
                    :model-value="policy.start_date ? new Date(policy.start_date) : null"
                    date-format="yy-mm-dd"
                    placeholder="YYYY-MM-DD"
                    fluid
                    @update:model-value="policy.start_date = $event ? toIso($event as Date) : ''"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Expiry Date</label>
                  <DatePicker
                    :model-value="policy.expiry_date ? new Date(policy.expiry_date) : null"
                    date-format="yy-mm-dd"
                    placeholder="YYYY-MM-DD"
                    fluid
                    @update:model-value="policy.expiry_date = $event ? toIso($event as Date) : null"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Broker Name</label>
                  <InputText v-model="policy.broker_name" placeholder="Kevin Broker" fluid />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Broker Branch</label>
                  <InputText v-model="policy.broker_branch" placeholder="Toronto Main" fluid />
                </div>
                <div class="flex flex-col gap-1 md:col-span-2">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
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
              @update:model-value="drivers[i] = $event"
              @remove="removeDriver(i)"
            />
            <Button
              icon="pi pi-plus"
              label="Add Driver"
              severity="secondary"
              outlined
              size="small"
              @click="addDriver"
            />
          </div>
        </StepPanel>

        <!-- ── Step 4: Coverages ───────────────────────────────────────── -->
        <StepPanel value="3" class="p-0 pt-6">
          <div v-if="vehicles.length === 0" class="text-center py-10 text-surface-400 text-sm">
            No vehicles added yet. Go back to Step 2.
          </div>
          <div v-else class="space-y-8">
            <VehicleCoverageGrid
              v-for="(v, i) in vehicles"
              :key="i"
              :model-value="v.coverages"
              :vehicle="v"
              :vehicle-idx="i"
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
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Policy Details</span>
              </template>
              <template #content>
                <div class="grid grid-cols-2 gap-x-6 gap-y-2 text-sm md:grid-cols-3">
                  <div><span class="text-surface-500">Number:</span> <span class="font-semibold text-surface-900 ml-1">{{ policy.policy_number || '—' }}</span></div>
                  <div><span class="text-surface-500">Insured:</span> <span class="font-semibold text-surface-900 ml-1">{{ policy.insured_name || '—' }}</span></div>
                  <div><span class="text-surface-500">Insurer:</span> <span class="text-surface-700 ml-1">{{ policy.insurer_name || '—' }}</span></div>
                  <div><span class="text-surface-500">Effective:</span> <span class="text-surface-700 ml-1">{{ policy.start_date || '—' }}</span></div>
                  <div><span class="text-surface-500">Expiry:</span> <span class="text-surface-700 ml-1">{{ policy.expiry_date || '—' }}</span></div>
                  <div><span class="text-surface-500">Premium:</span> <span class="font-semibold text-primary ml-1">{{ policy.premium != null ? fmtCurrency(policy.premium) : '—' }}</span></div>
                </div>
              </template>
            </Card>

            <!-- Vehicles summary -->
            <Card>
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
                  Vehicles
                  <span class="text-xs text-surface-400 font-normal ml-2">{{ vehicles.length }}</span>
                </span>
              </template>
              <template #content>
                <div v-if="vehicles.length === 0" class="text-surface-400 text-sm">None added.</div>
                <div v-else class="space-y-3">
                  <div v-for="(v, i) in vehicles" :key="i" class="border border-surface-200 rounded-lg p-3">
                    <p class="text-sm font-semibold text-surface-900 m-0">{{ v.year }} {{ v.make }} {{ v.model }} <span v-if="v.trim" class="font-normal text-surface-500">{{ v.trim }}</span></p>
                    <p class="text-xs text-surface-500 m-0 mt-0.5">{{ [v.plate, v.vin].filter(Boolean).join(' · ') || 'No plate/VIN' }}</p>
                    <div class="flex flex-wrap gap-1 mt-2">
                      <Tag
                        v-for="c in v.coverages.filter(c => !c.is_waived)"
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
                  <span class="text-xs text-surface-400 font-normal ml-2">{{ drivers.length }}</span>
                </span>
              </template>
              <template #content>
                <div v-if="drivers.length === 0" class="text-surface-400 text-sm">None added.</div>
                <div v-else class="grid gap-2 md:grid-cols-2">
                  <div v-for="(d, i) in drivers" :key="i" class="flex items-start gap-2 border border-surface-200 rounded-lg p-3">
                    <i class="pi pi-user text-surface-400 mt-0.5" />
                    <div>
                      <p class="text-sm font-semibold text-surface-900 m-0">{{ d.first_name }} {{ d.last_name }}</p>
                      <p class="text-xs text-surface-500 m-0">{{ d.role ?? 'driver' }} · Licence {{ d.licence_class ?? '?' }}</p>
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
        <Button
          v-else
          label="Bind Policy"
          icon="pi pi-check"
          icon-pos="right"
          size="small"
          :loading="saving"
          @click="submit"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Card from "primevue/card";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Textarea from "primevue/textarea";
import DatePicker from "primevue/datepicker";
import Tag from "primevue/tag";
import Message from "primevue/message";
import Stepper from "primevue/stepper";
import StepList from "primevue/steplist";
import Step from "primevue/step";
import StepPanels from "primevue/steppanels";
import StepPanel from "primevue/steppanel";
import VehicleCard from "../components/VehicleCard.vue";
import DriverCard from "../components/DriverCard.vue";
import VehicleCoverageGrid from "../components/VehicleCoverageGrid.vue";
import {
  autoApi,
  newVehicle,
  newDriver,
  type AutoPolicyPayload,
  type AutoVehicle,
  type AutoDriver,
} from "@/services/autoApi";

const router = useRouter();
const toast = useToast();

// Pre-populate from account detail page query params
const route = useRoute();

const linkedCustomerCode = route.query.customer_code as string | undefined;

// ─── State ────────────────────────────────────────────────────────────────────

const currentStep = ref("0");
const saving = ref(false);

const policy = ref<AutoPolicyPayload & { notes?: string | null; broker_name?: string | null; broker_branch?: string | null }>({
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

const vehicles = ref<AutoVehicle[]>([newVehicle()]);
const drivers = ref<AutoDriver[]>([newDriver()]);

const STEPS = ["0", "1", "2", "3", "4"];
const stepIndex = computed(() => STEPS.indexOf(currentStep.value));
const isLastStep = computed(() => currentStep.value === "4");

const SHORT_LABELS: Record<string, string> = {
  tpl: "TPL", accident_benefits: "AB", dcpd: "DCPD", uninsured: "Unins.",
  collision: "Coll.", comprehensive: "Comp.", all_perils: "All Perils",
  specified_perils: "Spec. Perils", loss_of_use: "LOU", opcf27: "OPCF27",
};

// ─── Validation ───────────────────────────────────────────────────────────────

const validationErrors = computed<string[]>(() => {
  const errors: string[] = [];
  if (!policy.value.policy_number.trim()) errors.push("Policy number is required.");
  if (!policy.value.insured_name.trim()) errors.push("Insured name is required.");
  if (!policy.value.start_date) errors.push("Effective date is required.");
  if (vehicles.value.length === 0) errors.push("At least one vehicle is required.");
  vehicles.value.forEach((v, i) => {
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
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD", maximumFractionDigits: 0 }).format(n);
}

function addVehicle() {
  vehicles.value.push(newVehicle());
}

function removeVehicle(i: number) {
  if (vehicles.value.length <= 1) return;
  vehicles.value.splice(i, 1);
}

function addDriver() {
  drivers.value.push(newDriver());
}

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

async function submit() {
  if (validationErrors.value.length) {
    toast.add({ severity: "warn", summary: "Please fix the errors before submitting.", life: 4000 });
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
    const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error ?? "Failed to create policy.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    saving.value = false;
  }
}
</script>

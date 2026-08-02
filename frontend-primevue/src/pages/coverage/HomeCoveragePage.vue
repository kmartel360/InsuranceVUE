<template>
  <div class="p-6 max-w-5xl">
    <!-- Header -->
    <div class="flex items-center justify-between mb-6">
      <div class="flex items-center gap-3">
        <Button icon="pi pi-arrow-left" text severity="secondary" @click="goBack" />
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">
            <i class="pi pi-home text-xl mr-2 text-primary" />Home Coverage
          </h2>
          <p v-if="policy" class="text-sm text-surface-500 m-0 mt-0.5">
            Policy {{ policy.policy_number }}
            <template v-if="policy.insurance_company_name">
              <span class="mx-1">·</span>{{ policy.insurance_company_name }}
            </template>
            <template v-if="policy.line_of_business">
              <span class="mx-1">·</span>{{ policy.line_of_business }}
            </template>
          </p>
        </div>
      </div>
      <div class="flex items-center gap-2">
        <!-- PDF Import -->
        <input ref="pdfInput" type="file" accept=".pdf" class="hidden" @change="onPdfSelected" />
        <Button
          label="Import from PDF"
          icon="pi pi-upload"
          severity="secondary"
          size="small"
          :loading="importing"
          @click="pdfInput?.click()"
        />
        <Button
          label="Save"
          icon="pi pi-check"
          size="small"
          :loading="saving"
          :disabled="!hasChanges"
          @click="save"
        />
      </div>
    </div>

    <div v-if="loading" class="flex justify-center py-12">
      <ProgressSpinner style="width: 40px; height: 40px" />
    </div>

    <div v-else class="flex flex-col gap-4">
      <!-- Empty state -->
      <div
        v-if="!coverage.policy_type && !coverage.insured_name"
        class="border border-dashed border-surface-200 rounded-xl p-10 text-center"
      >
        <i class="pi pi-home text-4xl text-surface-300 mb-3 block" />
        <p class="text-sm font-semibold text-surface-500 m-0">No coverage data yet.</p>
        <p class="text-xs text-surface-400 mt-1 mb-4">
          Upload an Applied Systems PDF to populate this page, or fill in manually.
        </p>
        <Button label="Import from PDF" icon="pi pi-upload" @click="pdfInput?.click()" />
      </div>

      <template v-else>
        <!-- ── Policy Type + Location ─────────────────────────── -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Policy Overview</span
            >
          </template>
          <template #content>
            <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Policy Type</label
                >
                <Select
                  v-model="coverage.policy_type"
                  :options="['Homeowners', 'Tenants', 'Condo']"
                  placeholder="Select…"
                  show-clear
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1 md:col-span-3">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Location / Risk Address</label
                >
                <InputText
                  v-model="coverage.location"
                  placeholder="123 Main St, City, ON"
                  class="w-full"
                />
              </div>
            </div>
          </template>
        </Card>

        <!-- ── Insured ─────────────────────────────────────────── -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Insured</span
            >
          </template>
          <template #content>
            <div class="grid grid-cols-2 md:grid-cols-3 gap-4">
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Named Insured</label
                >
                <InputText v-model="coverage.insured_name" placeholder="Full name" class="w-full" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Date of Birth</label
                >
                <InputText v-model="coverage.insured_dob" placeholder="YYYY-MM-DD" class="w-full" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Gender</label
                >
                <Select
                  v-model="coverage.insured_gender"
                  :options="['Male', 'Female', 'Non-binary']"
                  placeholder="Select…"
                  show-clear
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Occupation</label
                >
                <InputText
                  v-model="coverage.insured_occupation"
                  placeholder="e.g. Retired"
                  class="w-full"
                />
              </div>
              <div class="flex items-center gap-2 pt-5">
                <Checkbox
                  v-model="coverage.insured_retired"
                  :binary="true"
                  input-id="insured_retired"
                />
                <label for="insured_retired" class="text-sm text-surface-700 cursor-pointer"
                  >Retired</label
                >
              </div>
              <div />
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Co-Insured Name</label
                >
                <InputText
                  v-model="coverage.co_insured_name"
                  placeholder="Full name"
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Co-Insured DOB</label
                >
                <InputText
                  v-model="coverage.co_insured_dob"
                  placeholder="YYYY-MM-DD"
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Co-Insured Gender</label
                >
                <Select
                  v-model="coverage.co_insured_gender"
                  :options="['Male', 'Female', 'Non-binary']"
                  placeholder="Select…"
                  show-clear
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Current Property Insurer</label
                >
                <InputText
                  v-model="coverage.current_property_insurer"
                  placeholder="e.g. Intact"
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Insured Since</label
                >
                <InputText
                  v-model="coverage.property_insured_since"
                  placeholder="YYYY-MM-DD"
                  class="w-full"
                />
              </div>
            </div>
          </template>
        </Card>

        <!-- ── Core Coverages ──────────────────────────────────── -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Core Coverages</span
            >
          </template>
          <template #content>
            <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Coverage Type</label
                >
                <InputText
                  v-model="coverage.coverage_type"
                  placeholder="e.g. Comprehensive"
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Dwelling Amount</label
                >
                <InputNumber
                  v-model="coverage.dwelling_amount"
                  mode="currency"
                  currency="CAD"
                  locale="en-CA"
                  :min="0"
                  placeholder="Homeowners/Condo"
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Contents Amount</label
                >
                <InputNumber
                  v-model="coverage.contents_amount"
                  mode="currency"
                  currency="CAD"
                  locale="en-CA"
                  :min="0"
                  placeholder="Tenants/Condo"
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Deductible</label
                >
                <InputNumber
                  v-model="coverage.deductible"
                  mode="currency"
                  currency="CAD"
                  locale="en-CA"
                  :min="0"
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Liability</label
                >
                <InputNumber
                  v-model="coverage.liability_amount"
                  mode="currency"
                  currency="CAD"
                  locale="en-CA"
                  :min="0"
                  class="w-full"
                />
              </div>
              <div class="flex items-center gap-2 pt-5">
                <Checkbox v-model="coverage.single_limit" :binary="true" input-id="single_limit" />
                <label for="single_limit" class="text-sm text-surface-700 cursor-pointer"
                  >Single Limit</label
                >
              </div>
              <div class="flex items-center gap-2 pt-5">
                <Checkbox v-model="coverage.rccc_included" :binary="true" input-id="rccc" />
                <label for="rccc" class="text-sm text-surface-700 cursor-pointer"
                  >RCCC Included</label
                >
              </div>
              <div class="flex items-center gap-2 pt-5">
                <Checkbox v-model="coverage.claim_free_protection" :binary="true" input-id="cfp" />
                <label for="cfp" class="text-sm text-surface-700 cursor-pointer"
                  >Claim-Free Protection</label
                >
              </div>
            </div>
          </template>
        </Card>

        <!-- ── Dwelling Details ────────────────────────────────── -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Dwelling Details</span
            >
          </template>
          <template #content>
            <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Year Built</label
                >
                <InputNumber
                  v-model="coverage.year_built"
                  :use-grouping="false"
                  placeholder="e.g. 1985"
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Structure Type</label
                >
                <InputText
                  v-model="coverage.structure_type"
                  placeholder="e.g. Detached"
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Construction</label
                >
                <InputText
                  v-model="coverage.construction"
                  placeholder="e.g. Brick"
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Total Living Area (sq ft)</label
                >
                <InputNumber v-model="coverage.total_living_area_sqft" :min="0" class="w-full" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Storeys</label
                >
                <InputNumber v-model="coverage.num_storeys" :min="0" class="w-full" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Full Baths</label
                >
                <InputNumber v-model="coverage.num_full_baths" :min="0" class="w-full" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Half Baths</label
                >
                <InputNumber v-model="coverage.num_half_baths" :min="0" class="w-full" />
              </div>
            </div>
          </template>
        </Card>

        <!-- ── Security ────────────────────────────────────────── -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Security</span
            >
          </template>
          <template #content>
            <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Burglar Alarm</label
                >
                <InputText
                  v-model="coverage.burglar_alarm"
                  placeholder="e.g. Local"
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Fire Alarm</label
                >
                <InputText
                  v-model="coverage.fire_alarm"
                  placeholder="e.g. Smoke Detector"
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Backflow Valve</label
                >
                <InputText
                  v-model="coverage.backflow_valve"
                  placeholder="e.g. None / Yes"
                  class="w-full"
                />
              </div>
              <div class="flex flex-col gap-2 pt-1">
                <div class="flex items-center gap-2">
                  <Checkbox v-model="coverage.dead_bolt_locks" :binary="true" input-id="deadbolt" />
                  <label for="deadbolt" class="text-sm text-surface-700 cursor-pointer"
                    >Dead Bolt Locks</label
                  >
                </div>
                <div class="flex items-center gap-2">
                  <Checkbox v-model="coverage.sump_pump" :binary="true" input-id="sump" />
                  <label for="sump" class="text-sm text-surface-700 cursor-pointer"
                    >Sump Pump</label
                  >
                </div>
              </div>
            </div>
          </template>
        </Card>

        <!-- ── Extended Water Coverages ───────────────────────── -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Extended Water Coverages</span
            >
          </template>
          <template #content>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              <WaterCoverageRow
                label="Sewer Backup"
                v-model:amount="coverage.sewer_backup_amount"
                v-model:deductible="coverage.sewer_backup_deductible"
              />
              <WaterCoverageRow
                label="Overland Water"
                v-model:amount="coverage.overland_water_amount"
                v-model:deductible="coverage.overland_water_deductible"
              />
              <WaterCoverageRow
                label="Ground Water"
                v-model:amount="coverage.ground_water_amount"
                v-model:deductible="coverage.ground_water_deductible"
              />
              <WaterCoverageRow
                label="Above-Ground Water"
                v-model:amount="coverage.above_ground_water_amount"
                v-model:deductible="coverage.above_ground_water_deductible"
              />
            </div>
          </template>
        </Card>

        <!-- ── Carrier Quote ──────────────────────────────────── -->
        <Card v-if="coverage.quoted_carrier || coverage.quoted_coverages?.length">
          <template #title>
            <div class="flex items-center justify-between">
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                >Carrier Quote</span
              >
              <span v-if="coverage.quoted_carrier" class="text-sm font-semibold text-surface-700">{{
                coverage.quoted_carrier
              }}</span>
            </div>
          </template>
          <template #content>
            <!-- KPI row -->
            <div class="grid grid-cols-3 gap-4 mb-4">
              <div>
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Annual Premium</p>
                <p class="text-2xl font-bold text-primary m-0">
                  {{ fmt(coverage.quoted_annual_premium) }}
                </p>
              </div>
              <div>
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Tax</p>
                <p class="text-2xl font-bold text-surface-700 m-0">
                  {{ fmt(coverage.quoted_tax_amount) }}
                </p>
              </div>
              <div>
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Total</p>
                <p class="text-2xl font-bold text-emerald-600 m-0">
                  {{ fmt(coverage.quoted_total_premium) }}
                </p>
              </div>
            </div>
            <!-- Coverage breakdown -->
            <DataTable
              v-if="coverage.quoted_coverages?.length"
              :value="coverage.quoted_coverages"
              size="small"
              class="rounded-lg border border-surface-200 overflow-hidden"
            >
              <Column field="name" header="Coverage">
                <template #body="{ data }">
                  <span class="text-sm font-semibold text-surface-900">{{ data.name }}</span>
                </template>
              </Column>
              <Column field="deductible" header="Deductible" style="width: 130px">
                <template #body="{ data }">
                  <span class="text-sm text-surface-700">{{
                    data.deductible != null ? fmt(data.deductible) : "—"
                  }}</span>
                </template>
              </Column>
              <Column field="amount" header="Amount" style="width: 130px">
                <template #body="{ data }">
                  <span class="text-sm text-surface-700">{{
                    data.amount != null ? fmt(data.amount) : "—"
                  }}</span>
                </template>
              </Column>
              <Column field="premium" header="Premium" style="width: 120px">
                <template #body="{ data }">
                  <span class="text-sm font-semibold text-primary">{{
                    data.premium != null ? fmt(data.premium) : "—"
                  }}</span>
                </template>
              </Column>
            </DataTable>
          </template>
        </Card> </template
      ><!-- /template v-else -->
    </div>
    <!-- /flex flex-col -->
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, watch, defineComponent, h } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { homeCoverageApi, type HomePolicy } from "@/services/coverageApi";
import { api } from "@/services/api";
import InputNumber from "primevue/inputnumber";

// ── tiny water-coverage row sub-component ────────────────────────────────────
const WaterCoverageRow = defineComponent({
  name: "WaterCoverageRow",
  props: {
    label: { type: String, required: true },
    amount: { type: Number as () => number | null, default: null },
    deductible: { type: Number as () => number | null, default: null },
  },
  emits: ["update:amount", "update:deductible"],
  setup(props, { emit }) {
    return () =>
      h("div", { class: "border border-surface-200 rounded-lg p-3 flex flex-col gap-2" }, [
        h(
          "p",
          { class: "text-xs font-semibold text-surface-500 uppercase tracking-wider m-0" },
          props.label,
        ),
        h("div", { class: "grid grid-cols-2 gap-2" }, [
          h("div", { class: "flex flex-col gap-1" }, [
            h("label", { class: "text-xs text-surface-400" }, "Amount"),
            h(InputNumber, {
              modelValue: props.amount,
              "onUpdate:modelValue": (v: number) => emit("update:amount", v),
              mode: "currency",
              currency: "CAD",
              locale: "en-CA",
              min: 0,
              class: "w-full",
            }),
          ]),
          h("div", { class: "flex flex-col gap-1" }, [
            h("label", { class: "text-xs text-surface-400" }, "Deductible"),
            h(InputNumber, {
              modelValue: props.deductible,
              "onUpdate:modelValue": (v: number) => emit("update:deductible", v),
              mode: "currency",
              currency: "CAD",
              locale: "en-CA",
              min: 0,
              class: "w-full",
            }),
          ]),
        ]),
      ]);
  },
});

interface PolicyMeta {
  policy_number: string;
  insurance_company_name?: string | null;
  line_of_business?: string | null;
}

const route = useRoute();
const router = useRouter();
const toast = useToast();

const policyId = computed(() => Number(route.params.policyId));

function goBack() {
  const returnTo = route.query.returnTo as string | undefined;
  if (returnTo) router.push(returnTo);
  else router.back();
}

const policy = ref<PolicyMeta | null>(null);
const loading = ref(true);
const saving = ref(false);
const importing = ref(false);
const pdfInput = ref<HTMLInputElement | null>(null);

function emptyPolicy(): HomePolicy {
  return {
    id: "",
    policy_type: null,
    location: null,
    insured_name: null,
    insured_dob: null,
    insured_gender: null,
    insured_retired: false,
    insured_occupation: null,
    co_insured_name: null,
    co_insured_dob: null,
    co_insured_gender: null,
    current_property_insurer: null,
    property_insured_since: null,
    coverage_type: null,
    single_limit: false,
    rccc_included: false,
    dwelling_amount: null,
    contents_amount: null,
    deductible: null,
    liability_amount: null,
    year_built: null,
    structure_type: null,
    construction: null,
    total_living_area_sqft: null,
    num_storeys: null,
    num_full_baths: null,
    num_half_baths: null,
    burglar_alarm: null,
    fire_alarm: null,
    dead_bolt_locks: false,
    sump_pump: false,
    backflow_valve: null,
    sewer_backup_amount: null,
    sewer_backup_deductible: null,
    overland_water_amount: null,
    overland_water_deductible: null,
    ground_water_amount: null,
    ground_water_deductible: null,
    above_ground_water_amount: null,
    above_ground_water_deductible: null,
    claim_free_protection: false,
    quoted_carrier: null,
    quoted_annual_premium: null,
    quoted_tax_amount: null,
    quoted_total_premium: null,
    quoted_coverages: [],
  };
}

const coverage = reactive<HomePolicy>(emptyPolicy());
let savedSnapshot = "";

const hasChanges = computed(() => JSON.stringify(coverage) !== savedSnapshot);

function fmt(val: number | null | undefined) {
  if (val == null) return "—";
  return val.toLocaleString("en-CA", { style: "currency", currency: "CAD" });
}

async function loadData() {
  loading.value = true;
  try {
    const [policyRes, covRes] = await Promise.all([
      api.get(`/policies/${policyId.value}`),
      homeCoverageApi.getByPolicy(policyId.value),
    ]);
    policy.value = policyRes.data;
    const saved = covRes.data?.coverage_data;
    if (saved) Object.assign(coverage, { ...emptyPolicy(), ...saved });
    savedSnapshot = JSON.stringify(coverage);
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Load failed",
      detail: "Could not load coverage data.",
      life: 5000,
    });
  } finally {
    loading.value = false;
  }
}

async function save() {
  saving.value = true;
  try {
    await homeCoverageApi.save(policyId.value, { ...coverage });
    savedSnapshot = JSON.stringify(coverage);
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: "Home coverage saved.",
      life: 3000,
    });
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: "Could not save coverage.",
      life: 5000,
    });
  } finally {
    saving.value = false;
  }
}

async function onPdfSelected(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (!file) return;
  (event.target as HTMLInputElement).value = "";
  importing.value = true;
  try {
    const res = await homeCoverageApi.extractFromPdf(file);
    const extracted = res.data?.data;
    if (extracted) {
      Object.assign(coverage, { ...emptyPolicy(), ...extracted });
      toast.add({
        severity: "success",
        summary: "PDF Imported",
        detail: res.data.message,
        life: 5000,
      });
    }
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Import failed",
      detail: err?.response?.data?.error ?? "Could not parse the PDF.",
      life: 5000,
    });
  } finally {
    importing.value = false;
  }
}

onMounted(loadData);
watch(policyId, loadData);
</script>

<template>
  <div v-if="loading" class="flex justify-center py-20">
    <ProgressSpinner />
  </div>

  <div v-else-if="!record" class="text-center py-20 text-surface-400">
    <i class="pi pi-exclamation-circle text-4xl mb-3 block" />
    <p class="text-sm m-0">Policy not found.</p>
    <Button label="Back" size="small" severity="secondary" class="mt-4" @click="router.back()" />
  </div>

  <div v-else>
    <!-- Header -->
    <div class="flex items-start justify-between mb-6">
      <div class="flex items-center gap-3">
        <Button
          icon="pi pi-arrow-left"
          text
          rounded
          severity="secondary"
          size="small"
          @click="router.push(`/home-policy/${policyId}`)"
        />
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">Make a Change</h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            {{ record.policy.policy_number }} · {{ record.policy.insurance_company ?? '—' }}
          </p>
        </div>
      </div>
    </div>

    <!-- Tabs -->
    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="property"><i class="pi pi-home mr-2" />Property</Tab>
        <Tab value="coverage"><i class="pi pi-shield mr-2" />Coverage</Tab>
      </TabList>

      <TabPanels>
        <!-- Property tab -->
        <TabPanel value="property" class="pt-4">
          <div class="grid grid-cols-2 gap-4 md:grid-cols-3">
            <div class="flex flex-col gap-1 md:col-span-3">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Policy Type</label>
              <Select v-model="form.policy_type" :options="POLICY_TYPES" option-label="label" option-value="value" placeholder="Select…" class="w-full md:w-48" />
            </div>
            <div class="flex flex-col gap-1 md:col-span-2">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Risk Address</label>
              <InputText v-model="form.risk_address" placeholder="123 Main St" class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">City</label>
              <InputText v-model="form.risk_city" placeholder="City" class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Province</label>
              <InputText v-model="form.risk_province" placeholder="ON" class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Postal Code</label>
              <InputText v-model="form.risk_postal_code" placeholder="A1A 1A1" class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Year Built</label>
              <InputNumber v-model="form.year_built" :use-grouping="false" placeholder="e.g. 1985" class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Construction</label>
              <Select v-model="form.construction_type" :options="CONSTRUCTION_TYPES" option-label="label" option-value="value" placeholder="Select…" show-clear class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Roof Type</label>
              <Select v-model="form.roof_type" :options="ROOF_TYPES" option-label="label" option-value="value" placeholder="Select…" show-clear class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Roof Updated</label>
              <InputNumber v-model="form.roof_year" :use-grouping="false" placeholder="e.g. 2018" class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Square Footage</label>
              <InputNumber v-model="form.square_footage" :use-grouping="false" placeholder="sq ft" class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Occupancy</label>
              <Select v-model="form.occupancy_type" :options="OCCUPANCY_TYPES" option-label="label" option-value="value" placeholder="Select…" show-clear class="w-full" />
            </div>
          </div>
        </TabPanel>

        <!-- Coverage tab -->
        <TabPanel value="coverage" class="pt-4">
          <!-- No type selected -->
          <div v-if="!form.policy_type" class="flex flex-col items-center justify-center py-16 text-surface-400 gap-2">
            <i class="pi pi-info-circle text-2xl" />
            <span class="text-sm">Select a policy type on the Property tab first.</span>
          </div>

          <template v-else>
            <!-- ===== HOMEOWNER ===== -->
            <template v-if="form.policy_type === 'homeowner'">
              <div class="grid grid-cols-2 gap-4 md:grid-cols-3">
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Building Limit</label>
                  <InputNumber v-model="form.dwelling_limit" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="0" class="w-full" @update:model-value="onBuildingLimitChange" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Contents Limit
                    <span class="text-xs text-primary font-normal normal-case tracking-normal ml-1">auto: 60% of building</span>
                  </label>
                  <InputNumber v-model="form.contents_limit" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="0" class="w-full" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Additional Living Expenses
                    <span class="text-xs text-primary font-normal normal-case tracking-normal ml-1">auto: 60% of building</span>
                  </label>
                  <InputNumber v-model="form.additional_living" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="0" class="w-full" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Liability Limit</label>
                  <Select v-model="form.liability_limit" :options="LIABILITY_OPTIONS" option-label="label" option-value="value" placeholder="Select…" class="w-full" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">All-Peril Deductible</label>
                  <InputNumber v-model="form.all_peril_deductible" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="0" class="w-full" />
                </div>
                <div class="flex items-center gap-2 pt-5">
                  <Checkbox v-model="form.all_risk_contents" :binary="true" input-id="arc" />
                  <label for="arc" class="text-sm text-surface-700 cursor-pointer">All Risk Contents</label>
                </div>
              </div>
            </template>

            <!-- ===== CONDO ===== -->
            <template v-else-if="form.policy_type === 'condo'">
              <div class="grid grid-cols-2 gap-4 md:grid-cols-3">
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Improvements &amp; Betterments</label>
                  <InputNumber v-model="form.improvements_limit" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="0" class="w-full" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Loss Assessment</label>
                  <InputNumber v-model="form.loss_assessment" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="0" class="w-full" />
                </div>
                <div class="flex items-center gap-2 pt-5">
                  <Checkbox v-model="form.unit_owners_protection" :binary="true" input-id="uop" />
                  <label for="uop" class="text-sm text-surface-700 cursor-pointer">Unit Owner's Protection</label>
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Contents Limit</label>
                  <InputNumber v-model="form.contents_limit" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="0" class="w-full" @update:model-value="onContentsLimitChange" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Additional Living Expenses
                    <span class="text-xs text-primary font-normal normal-case tracking-normal ml-1">auto: 60% of contents</span>
                  </label>
                  <InputNumber v-model="form.additional_living" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="0" class="w-full" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Liability Limit</label>
                  <Select v-model="form.liability_limit" :options="LIABILITY_OPTIONS" option-label="label" option-value="value" placeholder="Select…" class="w-full" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">All-Peril Deductible</label>
                  <InputNumber v-model="form.all_peril_deductible" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="0" class="w-full" />
                </div>
                <div class="flex items-center gap-2 pt-5">
                  <Checkbox v-model="form.all_risk_contents" :binary="true" input-id="arc" />
                  <label for="arc" class="text-sm text-surface-700 cursor-pointer">All Risk Contents</label>
                </div>
              </div>
            </template>

            <!-- ===== TENANT ===== -->
            <template v-else-if="form.policy_type === 'tenant'">
              <div class="grid grid-cols-2 gap-4 md:grid-cols-3">
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Contents Limit</label>
                  <InputNumber v-model="form.contents_limit" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="0" class="w-full" @update:model-value="onContentsLimitChange" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                    Additional Living Expenses
                    <span class="text-xs text-primary font-normal normal-case tracking-normal ml-1">auto: 60% of contents</span>
                  </label>
                  <InputNumber v-model="form.additional_living" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="0" class="w-full" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Liability Limit</label>
                  <Select v-model="form.liability_limit" :options="LIABILITY_OPTIONS" option-label="label" option-value="value" placeholder="Select…" class="w-full" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">All-Peril Deductible</label>
                  <InputNumber v-model="form.all_peril_deductible" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="0" class="w-full" />
                </div>
                <div class="flex items-center gap-2 pt-5">
                  <Checkbox v-model="form.all_risk_contents" :binary="true" input-id="arc" />
                  <label for="arc" class="text-sm text-surface-700 cursor-pointer">All Risk Contents</label>
                </div>
              </div>
            </template>

            <!-- Mortgagee / Loss Payee (homeowner and condo only) -->
            <template v-if="form.policy_type !== 'tenant'">
              <div class="border-t border-surface-100 pt-4 mt-4">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider block mb-3">Mortgagee / Loss Payee</label>
                <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Name</label>
                    <AutoComplete
                      v-model="mortgageeQuery"
                      :suggestions="mortgageeSuggestions"
                      option-label="name"
                      placeholder="Search or type lender name…"
                      class="w-full"
                      @complete="searchMortgagee"
                      @item-select="onMortgageeSelect"
                      @blur="form.mortgagee_name = mortgageeQuery || null"
                    />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Address</label>
                    <InputText v-model="form.mortgagee_address" placeholder="Mailing address" class="w-full" />
                  </div>
                </div>
              </div>
            </template>

            <!-- Endorsements (inline) -->
            <div class="border-t border-surface-100 pt-4 mt-4">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider block mb-3">Endorsements</label>
              <div class="space-y-2">
                <div
                  v-for="preset in endorsementsForType"
                  :key="preset.code"
                  class="flex items-center gap-3 p-3 rounded-lg border border-surface-100 flex-wrap"
                  :class="isEndorsementActive(preset.code) ? 'border-primary bg-primary/5' : ''"
                >
                  <Checkbox
                    :binary="true"
                    :model-value="isEndorsementActive(preset.code)"
                    :input-id="`end_${preset.code}`"
                    @update:model-value="toggleEndorsement(preset.code, preset.label, $event as boolean)"
                  />
                  <label :for="`end_${preset.code}`" class="text-sm text-surface-700 cursor-pointer" style="min-width: 220px">{{ preset.label }}</label>
                  <template v-if="isEndorsementActive(preset.code) && !preset.noLimitDeductible">
                    <!-- Service Line: fixed limit options -->
                    <template v-if="preset.limitOptions">
                      <div class="flex flex-col gap-1" style="width: 160px">
                        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Limit</label>
                        <Select
                          :model-value="getEndorsement(preset.code)?.limit ?? null"
                          :options="preset.limitOptions.map((v) => ({ label: formatCurrency(v), value: v }))"
                          option-label="label"
                          option-value="value"
                          placeholder="Select…"
                          class="w-full"
                          @update:model-value="updateEndorsement(preset.code, 'limit', $event)"
                        />
                      </div>
                    </template>
                    <!-- Others: free deductible + limit -->
                    <template v-else>
                      <div class="flex flex-col gap-1" style="width: 150px">
                        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Deductible</label>
                        <InputNumber
                          :model-value="getEndorsement(preset.code)?.deductible ?? null"
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min-fraction-digits="0"
                          placeholder="—"
                          class="w-full"
                          @update:model-value="updateEndorsement(preset.code, 'deductible', $event)"
                        />
                      </div>
                      <div class="flex flex-col gap-1" style="width: 150px">
                        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Limit</label>
                        <InputNumber
                          :model-value="getEndorsement(preset.code)?.limit ?? null"
                          mode="currency"
                          currency="CAD"
                          locale="en-CA"
                          :min-fraction-digits="0"
                          placeholder="—"
                          class="w-full"
                          @update:model-value="updateEndorsement(preset.code, 'limit', $event)"
                        />
                      </div>
                    </template>
                  </template>
                </div>
              </div>
            </div>
          </template>
        </TabPanel>
      </TabPanels>
    </Tabs>

    <!-- Footer -->
    <div class="flex items-center justify-between gap-3 pt-4 mt-4 border-t border-surface-200">
      <Button
        label="Cancel"
        severity="secondary"
        outlined
        size="small"
        :disabled="saving"
        @click="router.push(`/home-policy/${policyId}`)"
      />
      <div class="flex items-center gap-2">
        <Button
          label="Save as Draft"
          severity="secondary"
          size="small"
          :loading="saving"
          v-tooltip="'Save coverage changes without creating a financial record'"
          @click="showDraftDialog = true"
        />
        <Button
          label="Bind Changes"
          icon="pi pi-dollar"
          icon-pos="right"
          size="small"
          :loading="saving"
          v-tooltip="'Save changes and record a financial transaction'"
          @click="showBindDialog = true"
        />
      </div>
    </div>
  </div>

  <!-- Save as Draft dialog -->
  <Dialog
    v-model:visible="showDraftDialog"
    header="Save as Draft"
    :style="{ width: '420px' }"
    modal
    @hide="resetDraft"
  >
    <div class="space-y-4 pt-1">
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Effective Date *</label>
        <DatePicker v-model="effectiveDate" date-format="yy-mm-dd" placeholder="YYYY-MM-DD" class="w-full" />
      </div>
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Change Notes</label>
        <InputText v-model="notes" placeholder="Describe the change…" class="w-full" />
      </div>
    </div>
    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="showDraftDialog = false" />
      <Button
        label="Save Draft"
        icon="pi pi-check"
        :loading="saving"
        :disabled="!effectiveDate"
        @click="saveOnly"
      />
    </template>
  </Dialog>

  <!-- Bind Changes dialog -->
  <Dialog
    v-model:visible="showBindDialog"
    header="Bind Changes"
    :style="{ width: '540px' }"
    modal
    @hide="resetBind"
  >
    <div class="space-y-4 pt-1">
      <!-- Effective date -->
      <div class="flex gap-4">
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Effective Date *</label>
          <DatePicker v-model="effectiveDate" date-format="yy-mm-dd" placeholder="YYYY-MM-DD" class="w-full" />
        </div>
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Transaction Type</label>
          <Select v-model="bindTxnType" :options="TXN_TYPES" option-label="label" option-value="value" class="w-full" />
        </div>
      </div>

      <!-- Defer toggle -->
      <div class="flex items-center gap-2 py-3 border-y border-surface-200">
        <Checkbox v-model="deferFinancials" binary input-id="defer-financials" />
        <label for="defer-financials" class="text-sm text-surface-700 cursor-pointer select-none">
          Premium pending — bind now, confirm amount later
        </label>
      </div>

      <p v-if="deferFinancials" class="text-sm text-surface-500 m-0">
        The change will be bound and recorded. Premium amount can be confirmed when the insurer statement arrives.
      </p>

      <template v-if="!deferFinancials">
        <div class="flex gap-4">
          <div class="flex flex-col gap-1 flex-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">New Total Premium *</label>
            <InputNumber v-model="bindPremium" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="2" class="w-full" />
          </div>
          <div class="flex flex-col gap-1 flex-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Statement Month</label>
            <DatePicker v-model="bindStatementMonth" view="month" date-format="yy-mm" placeholder="YYYY-MM" class="w-full" />
          </div>
        </div>

        <div class="flex gap-4">
          <div class="flex flex-col gap-1 flex-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Commission Rate (override)</label>
            <InputNumber
              v-model="bindCommissionRate"
              :min-fraction-digits="4"
              :max-fraction-digits="4"
              :min="0"
              :max="1"
              placeholder="default"
              class="w-full"
            />
          </div>
          <div class="flex flex-col gap-1 flex-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
            <InputText v-model="bindNotes" placeholder="e.g. updated dwelling limit" class="w-full" />
          </div>
        </div>
      </template>
    </div>
    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="showBindDialog = false" />
      <Button
        :label="deferFinancials ? 'Bind — Premium Pending' : 'Bind'"
        icon="pi pi-check"
        :loading="saving"
        :disabled="!effectiveDate || (!deferFinancials && bindPremium == null)"
        @click="commitWithBind"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import AutoComplete from "primevue/autocomplete";
import DatePicker from "primevue/datepicker";
import Checkbox from "primevue/checkbox";
import Dialog from "primevue/dialog";
import ProgressSpinner from "primevue/progressspinner";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import {
  homeApi,
  POLICY_TYPES,
  CONSTRUCTION_TYPES,
  ROOF_TYPES,
  OCCUPANCY_TYPES,
  COMMON_ENDORSEMENTS,
  type HomePolicyRecord,
  type HomePolicyDetail,
  type HomePolicyEndorsement,
} from "@/services/homeApi";
import { policiesApi } from "@/services/policiesApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const policyId = Number(route.params.id);

const record = ref<HomePolicyRecord | null>(null);
const loading = ref(true);
const saving = ref(false);
const activeTab = ref("property");

const effectiveDate = ref<Date | null>(null);
const notes = ref("");

// Coverage form — mirrors HomePolicyDetail fields
const form = ref<Partial<HomePolicyDetail>>({
  policy_type: "",
  all_risk_contents: false,
  endorsements: [],
});

// Bind dialog state
const showDraftDialog = ref(false);
const showBindDialog = ref(false);
const deferFinancials = ref(false);
const bindTxnType = ref("PCH");
const bindPremium = ref<number | null>(null);
const bindStatementMonth = ref<Date | null>(null);
const bindCommissionRate = ref<number | null>(null);
const bindNotes = ref("");

const TXN_TYPES = [
  { label: "Policy Change (PCH)", value: "PCH" },
  { label: "Endorsement (END)", value: "END" },
  { label: "Reinstatement (REI)", value: "REI" },
];

const LIABILITY_OPTIONS = [
  { label: "$1,000,000", value: 1_000_000 },
  { label: "$2,000,000", value: 2_000_000 },
  { label: "$5,000,000", value: 5_000_000 },
];

// Endorsements available per policy type
const HOMEOWNER_CONDO_ENDORSEMENTS = COMMON_ENDORSEMENTS; // all 6
const TENANT_ENDORSEMENTS = COMMON_ENDORSEMENTS.filter((e) => e.code !== "SERVICE_LINE");

const endorsementsForType = computed(() => {
  if (form.value.policy_type === "tenant") return TENANT_ENDORSEMENTS;
  return HOMEOWNER_CONDO_ENDORSEMENTS;
});

function onBuildingLimitChange(val: number | null) {
  if (val != null && val > 0) {
    form.value.contents_limit = Math.round(val * 0.6);
    form.value.additional_living = Math.round(val * 0.6);
  }
}

function onContentsLimitChange(val: number | null) {
  if (val != null && val > 0) {
    form.value.additional_living = Math.round(val * 0.6);
  }
}

function formatCurrency(v: number): string {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(v);
}

// Mortgagee autocomplete
const mortgageeQuery = ref("");
const mortgageeSuggestions = ref<{ id: number; name: string; address: string; postal_code?: string | null }[]>([]);

async function searchMortgagee(event: { query: string }) {
  if (!event.query.trim()) { mortgageeSuggestions.value = []; return; }
  try {
    const { api } = await import("@/services/api");
    const r = await api.get<{ success: boolean; data: { id: number; name: string; address: string; postal_code?: string | null }[] }>(
      "/additional-interests",
      { params: { search: event.query.trim() } }
    );
    mortgageeSuggestions.value = r.data.data ?? [];
  } catch {
    mortgageeSuggestions.value = [];
  }
}

function onMortgageeSelect(event: { value: { name: string; address: string } }) {
  form.value.mortgagee_name = event.value.name;
  form.value.mortgagee_address = event.value.address;
  mortgageeQuery.value = event.value.name;
}

// ── Endorsement helpers ───────────────────────────────────────────────────────

function isEndorsementActive(code: string): boolean {
  return (form.value.endorsements ?? []).some((e) => e.code === code);
}

function getEndorsement(code: string): HomePolicyEndorsement | undefined {
  return (form.value.endorsements ?? []).find((e) => e.code === code);
}

function toggleEndorsement(code: string, label: string, active: boolean) {
  const list = [...(form.value.endorsements ?? [])];
  if (active) {
    list.push({ code, label });
  } else {
    const idx = list.findIndex((e) => e.code === code);
    if (idx !== -1) list.splice(idx, 1);
  }
  form.value = { ...form.value, endorsements: list };
}

function updateEndorsement(code: string, field: "limit" | "deductible", value: number | null) {
  const list = (form.value.endorsements ?? []).map((e) =>
    e.code === code ? { ...e, [field]: value } : e,
  );
  form.value = { ...form.value, endorsements: list };
}

// ── Persistence ───────────────────────────────────────────────────────────────

function toIso(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function resetBind() {
  deferFinancials.value = false;
  bindPremium.value = null;
  bindNotes.value = "";
  bindCommissionRate.value = null;
  bindStatementMonth.value = null;
}

function resetDraft() {
  effectiveDate.value = null;
  notes.value = "";
}

async function _doSave(): Promise<boolean> {
  try {
    await homeApi.save(policyId, form.value);
    return true;
  } catch (err: unknown) {
    const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error ?? "Failed to save coverage.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
    return false;
  }
}

async function saveOnly() {
  saving.value = true;
  try {
    if (!await _doSave()) return;
    showDraftDialog.value = false;
    toast.add({ severity: "success", summary: "Changes saved", life: 3000 });
    router.push(`/home-policy/${policyId}`);
  } finally {
    saving.value = false;
  }
}

async function commitWithBind() {
  if (!effectiveDate.value) {
    toast.add({ severity: "warn", summary: "Effective date is required", life: 3000 });
    return;
  }
  saving.value = true;
  try {
    await _doSave();
    if (!deferFinancials.value) {
      const statementMonth = bindStatementMonth.value
        ? toIso(bindStatementMonth.value).slice(0, 7)
        : toIso(effectiveDate.value).slice(0, 7);
      await policiesApi.action(policyId, {
        action: "policy_change",
        effective_date: toIso(effectiveDate.value),
        premium: bindPremium.value,
        statement_month: statementMonth,
        commission_rate: bindCommissionRate.value ?? undefined,
        notes: bindNotes.value || notes.value || undefined,
      });
      toast.add({ severity: "success", summary: "Changes bound", life: 3000 });
    } else {
      toast.add({ severity: "info", summary: "Change bound — premium pending confirmation", life: 4000 });
    }
    showBindDialog.value = false;
    router.push(`/home-policy/${policyId}`);
  } catch (err: unknown) {
    const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error ?? "Failed to bind changes.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    saving.value = false;
  }
}

// ── Mount ─────────────────────────────────────────────────────────────────────

onMounted(async () => {
  try {
    record.value = await homeApi.get(policyId);
    // Pre-populate form from existing detail
    if (record.value.detail) {
      form.value = { ...record.value.detail };
      mortgageeQuery.value = record.value.detail.mortgagee_name ?? "";
    }
  } catch {
    toast.add({ severity: "error", summary: "Failed to load policy", life: 3000 });
  } finally {
    loading.value = false;
  }
});
</script>

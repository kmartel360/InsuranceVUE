<template>
  <div v-if="loading" class="flex justify-center py-20">
    <ProgressSpinner />
  </div>

  <div v-else-if="!policy" class="text-center py-20 text-surface-400">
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
          @click="router.push(`/home-policies/${policyId}`)"
        />
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">Make a Change</h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            {{ policy.policy_number }} · {{ mainPolicy?.insurance_company ?? policy.insurer_name ?? "—" }}
          </p>
        </div>
      </div>
    </div>

    <!-- Tabs -->
    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="policy-information"><i class="pi pi-file mr-2" />Policy Information</Tab>
        <Tab value="property"><i class="pi pi-home mr-2" />Property</Tab>
        <Tab value="coverage"><i class="pi pi-shield mr-2" />Coverage</Tab>
      </TabList>

      <TabPanels>
        <!-- Policy Information -->
        <TabPanel value="policy-information" class="pt-4">
          <PolicyInformationPanel
            :policy="mainPolicy"
            :account="account"
            :members="members"
            :line-of-business-id="mainPolicy?.line_of_business_id ?? null"
            @saved="mainPolicy = $event"
          />
        </TabPanel>

        <!-- Property tab -->
        <TabPanel value="property" class="pt-4">
          <div class="grid grid-cols-2 gap-4 md:grid-cols-3">
            <div class="flex flex-col gap-1 md:col-span-3">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Policy Type</label
              >
              <Select
                v-model="form.policy_type"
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
              <InputText v-model="form.risk_address" placeholder="123 Main St" class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >City</label
              >
              <InputText v-model="form.risk_city" placeholder="City" class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Province</label
              >
              <InputText v-model="form.risk_province" placeholder="ON" class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Postal Code</label
              >
              <InputText v-model="form.risk_postal_code" placeholder="A1A 1A1" class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Year Built</label
              >
              <InputNumber
                v-model="form.year_built"
                :use-grouping="false"
                placeholder="e.g. 1985"
                class="w-full"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Construction</label
              >
              <Select
                v-model="form.construction_type"
                :options="CONSTRUCTION_TYPES"
                option-label="label"
                option-value="value"
                placeholder="Select…"
                show-clear
                class="w-full"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Roof Type</label
              >
              <Select
                v-model="form.roof_type"
                :options="ROOF_TYPES"
                option-label="label"
                option-value="value"
                placeholder="Select…"
                show-clear
                class="w-full"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Roof Updated</label
              >
              <InputNumber
                v-model="form.roof_year"
                :use-grouping="false"
                placeholder="e.g. 2018"
                class="w-full"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Square Footage</label
              >
              <InputNumber
                v-model="form.square_footage"
                :use-grouping="false"
                placeholder="sq ft"
                class="w-full"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Occupancy</label
              >
              <Select
                v-model="form.occupancy_type"
                :options="OCCUPANCY_TYPES"
                option-label="label"
                option-value="value"
                placeholder="Select…"
                show-clear
                class="w-full"
              />
            </div>
          </div>
        </TabPanel>

        <!-- Coverage tab -->
        <TabPanel value="coverage" class="pt-4">
          <!-- No type selected -->
          <div
            v-if="!form.policy_type"
            class="flex flex-col items-center justify-center py-16 text-surface-400 gap-2"
          >
            <i class="pi pi-info-circle text-2xl" />
            <span class="text-sm">Select a policy type on the Property tab first.</span>
          </div>

          <template v-else>
            <!-- Coverage table header -->
            <div
              class="grid gap-x-4 pb-2 border-b border-surface-100"
              style="grid-template-columns: 1fr 190px 210px"
            >
              <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Coverage</span
              >
              <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Deductible</span
              >
              <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Limit</span
              >
            </div>

            <!-- Coverage rows -->
            <div
              class="grid items-start gap-x-4 gap-y-3 mt-3"
              style="grid-template-columns: 1fr 190px 210px"
            >
              <!-- Condo-specific rows -->
              <template v-if="form.policy_type === 'condo'">
                <div class="flex items-center min-h-[38px]">
                  <span class="text-sm font-semibold text-surface-900"
                    >Improvements &amp; Betterments</span
                  >
                </div>
                <span class="text-sm text-surface-300 self-center">—</span>
                <InputNumber
                  v-model="form.improvements_limit"
                  mode="currency"
                  currency="CAD"
                  locale="en-CA"
                  :min-fraction-digits="0"
                  class="w-full"
                />

                <div class="flex items-center min-h-[38px]">
                  <span class="text-sm font-semibold text-surface-900">Loss Assessment</span>
                </div>
                <span class="text-sm text-surface-300 self-center">—</span>
                <InputNumber
                  v-model="form.loss_assessment"
                  mode="currency"
                  currency="CAD"
                  locale="en-CA"
                  :min-fraction-digits="0"
                  class="w-full"
                />
              </template>

              <!-- Homeowner: Building Limit (holds the all-peril deductible) -->
              <template v-if="form.policy_type === 'homeowner'">
                <div class="flex items-center min-h-[38px]">
                  <span class="text-sm font-semibold text-surface-900">Building Limit</span>
                </div>
                <Select
                  v-model="form.all_peril_deductible"
                  :options="DEDUCTIBLE_OPTIONS"
                  option-label="label"
                  option-value="value"
                  placeholder="Select…"
                  class="w-full"
                  show-clear
                />
                <InputNumber
                  v-model="form.dwelling_limit"
                  mode="currency"
                  currency="CAD"
                  locale="en-CA"
                  :min-fraction-digits="0"
                  class="w-full"
                  @update:model-value="onBuildingLimitChange"
                />
              </template>

              <!-- Contents -->
              <div class="flex flex-col justify-center min-h-[38px]">
                <span class="text-sm font-semibold text-surface-900">Contents</span>
                <span v-if="form.policy_type === 'homeowner'" class="text-xs text-primary"
                  >auto: 60% of building</span
                >
                <span v-else-if="form.policy_type === 'condo'" class="text-xs text-primary"
                  >auto: 60% of contents</span
                >
              </div>
              <!-- condo/tenant: deductible here; homeowner: dash (building row holds it) -->
              <Select
                v-if="form.policy_type !== 'homeowner'"
                v-model="form.all_peril_deductible"
                :options="DEDUCTIBLE_OPTIONS"
                option-label="label"
                option-value="value"
                placeholder="Select…"
                class="w-full"
                show-clear
              />
              <span v-else class="text-sm text-surface-300 self-center">—</span>
              <InputNumber
                v-model="form.contents_limit"
                mode="currency"
                currency="CAD"
                locale="en-CA"
                :min-fraction-digits="0"
                class="w-full"
                @update:model-value="handleContentsChange"
              />

              <!-- Additional Living Expenses -->
              <div class="flex flex-col justify-center min-h-[38px]">
                <span class="text-sm font-semibold text-surface-900"
                  >Additional Living Expenses</span
                >
                <span class="text-xs text-primary"
                  >auto: 60% of
                  {{ form.policy_type === "homeowner" ? "building" : "contents" }}</span
                >
              </div>
              <span class="text-sm text-surface-300 self-center">—</span>
              <InputNumber
                v-model="form.additional_living"
                mode="currency"
                currency="CAD"
                locale="en-CA"
                :min-fraction-digits="0"
                class="w-full"
              />

              <!-- Liability -->
              <div class="flex items-center min-h-[38px]">
                <span class="text-sm font-semibold text-surface-900">Liability</span>
              </div>
              <span class="text-sm text-surface-300 self-center">—</span>
              <Select
                v-model="form.liability_limit"
                :options="LIABILITY_OPTIONS"
                option-label="label"
                option-value="value"
                placeholder="Select…"
                class="w-full"
              />
            </div>

            <!-- Checkboxes -->
            <div class="flex items-center gap-6 mt-4 pt-3 border-t border-surface-100">
              <div class="flex items-center gap-2">
                <Checkbox v-model="form.all_risk_contents" :binary="true" input-id="arc" />
                <label for="arc" class="text-sm text-surface-700 cursor-pointer"
                  >All Risk Contents</label
                >
              </div>
              <div v-if="form.policy_type === 'condo'" class="flex items-center gap-2">
                <Checkbox v-model="form.unit_owners_protection" :binary="true" input-id="uop" />
                <label for="uop" class="text-sm text-surface-700 cursor-pointer"
                  >Unit Owner's Protection</label
                >
              </div>
            </div>

            <!-- Mortgagee / Loss Payee (homeowner and condo only) -->
            <template v-if="form.policy_type !== 'tenant'">
              <div class="border-t border-surface-100 pt-4 mt-4">
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider block mb-3"
                  >Mortgagee / Loss Payee</label
                >
                <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Name</label
                    >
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
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Address</label
                    >
                    <InputText
                      v-model="form.mortgagee_address"
                      placeholder="Mailing address"
                      class="w-full"
                    />
                  </div>
                </div>
              </div>
            </template>

            <!-- Endorsements (3-column table) -->
            <div class="border-t border-surface-100 pt-4 mt-4">
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider block mb-3"
                >Endorsements</label
              >
              <div
                class="grid gap-x-4 pb-2 border-b border-surface-100"
                style="grid-template-columns: 1fr 190px 210px"
              >
                <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Endorsement</span
                >
                <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Deductible</span
                >
                <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Limit</span
                >
              </div>
              <div
                class="grid items-center gap-x-4 gap-y-2 mt-2"
                style="grid-template-columns: 1fr 190px 210px"
              >
                <template v-for="preset in endorsementsForType" :key="preset.code">
                  <div class="flex items-center gap-2 min-h-[38px]">
                    <Checkbox
                      :binary="true"
                      :model-value="isEndorsementActive(preset.code)"
                      :input-id="`end_${preset.code}`"
                      @update:model-value="
                        toggleEndorsement(preset.code, preset.label, $event as boolean)
                      "
                    />
                    <label
                      :for="`end_${preset.code}`"
                      class="text-sm text-surface-700 cursor-pointer"
                      >{{ preset.label }}</label
                    >
                  </div>
                  <div>
                    <Select
                      v-if="
                        isEndorsementActive(preset.code) &&
                        !preset.noLimitDeductible &&
                        !preset.limitOptions
                      "
                      :model-value="getEndorsement(preset.code)?.deductible ?? null"
                      :options="DEDUCTIBLE_OPTIONS"
                      option-label="label"
                      option-value="value"
                      placeholder="Select…"
                      class="w-full"
                      show-clear
                      @update:model-value="updateEndorsement(preset.code, 'deductible', $event)"
                    />
                    <span v-else class="text-sm text-surface-300">—</span>
                  </div>
                  <div>
                    <template v-if="isEndorsementActive(preset.code) && !preset.noLimitDeductible">
                      <Select
                        v-if="preset.limitOptions"
                        :model-value="getEndorsement(preset.code)?.limit ?? null"
                        :options="
                          preset.limitOptions.map((v) => ({ label: formatCurrency(v), value: v }))
                        "
                        option-label="label"
                        option-value="value"
                        placeholder="Select…"
                        class="w-full"
                        @update:model-value="updateEndorsement(preset.code, 'limit', $event)"
                      />
                      <InputNumber
                        v-else
                        :model-value="getEndorsement(preset.code)?.limit ?? null"
                        mode="currency"
                        currency="CAD"
                        locale="en-CA"
                        :min-fraction-digits="0"
                        placeholder="—"
                        class="w-full"
                        @update:model-value="updateEndorsement(preset.code, 'limit', $event)"
                      />
                    </template>
                    <span v-else class="text-sm text-surface-300">—</span>
                  </div>
                </template>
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
        @click="router.push(`/home-policies/${policyId}`)"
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
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Effective Date *</label
        >
        <DatePicker
          v-model="effectiveDate"
          date-format="yy-mm-dd"
          placeholder="YYYY-MM-DD"
          class="w-full"
        />
      </div>
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Change Notes</label
        >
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
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Effective Date *</label
          >
          <DatePicker
            v-model="effectiveDate"
            date-format="yy-mm-dd"
            placeholder="YYYY-MM-DD"
            class="w-full"
          />
        </div>
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Statement Month *</label
          >
          <DatePicker
            v-model="bindStatementMonth"
            view="month"
            date-format="yy-mm"
            placeholder="YYYY-MM"
            class="w-full"
          />
        </div>
      </div>

      <div class="flex gap-4">
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >New Total Premium</label
          >
          <InputNumber
            v-model="bindPremium"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min-fraction-digits="2"
            placeholder="Leave blank if not yet known"
            class="w-full"
          />
        </div>
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Commission Rate (override)</label
          >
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
      </div>

      <p v-if="bindPremium == null" class="text-sm text-surface-500 m-0">
        Premium pending — the change will be bound now; confirm the amount later by editing the
        transaction once the insurer statement arrives.
      </p>

      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
        <InputText v-model="bindNotes" placeholder="e.g. updated dwelling limit" class="w-full" />
      </div>
    </div>
    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="showBindDialog = false" />
      <Button
        label="Bind"
        icon="pi pi-check"
        :loading="saving"
        :disabled="!effectiveDate"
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
  DEDUCTIBLE_OPTIONS,
  type HomePolicy,
  type HomePolicyDetail,
  type HomePolicyEndorsement,
} from "@/services/homePolicyApi";
import { policiesApi, type Policy } from "@/services/policiesApi";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import PolicyInformationPanel from "@/components/policies/PolicyInformationPanel.vue";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const policyId = Number(route.params.id);

const policy = ref<HomePolicy | null>(null);
const mainPolicy = ref<Policy | null>(null);
const account = ref<Account | null>(null);
const members = ref<AccountMember[]>([]);
const loading = ref(true);
const saving = ref(false);
const activeTab = ref("policy-information");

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
const bindPremium = ref<number | null>(null);
const bindStatementMonth = ref<Date | null>(null);
const bindCommissionRate = ref<number | null>(null);
const bindNotes = ref("");
const lastChangeLogId = ref<number | null>(null);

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

function handleContentsChange(val: number | null) {
  if (form.value.policy_type !== "homeowner") {
    onContentsLimitChange(val);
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
const mortgageeSuggestions = ref<
  { id: number; name: string; address: string; postal_code?: string | null }[]
>([]);

async function searchMortgagee(event: { query: string }) {
  if (!event.query.trim()) {
    mortgageeSuggestions.value = [];
    return;
  }
  try {
    const { api } = await import("@/services/api");
    const r = await api.get<{
      success: boolean;
      data: { id: number; name: string; address: string; postal_code?: string | null }[];
    }>("/additional-interests", { params: { search: event.query.trim() } });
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
  if (!effectiveDate.value) return false;
  try {
    const log = await homeApi.commitChange(policyId, {
      after_state: form.value,
      effective_date: toIso(effectiveDate.value),
      generate_document: true,
      notes: notes.value || bindNotes.value || undefined,
    });
    lastChangeLogId.value = log.id;
    if (log.document_generation_error) {
      toast.add({
        severity: "warn",
        summary: "Changes saved, but the change letter failed to generate",
        detail: log.document_generation_error,
        life: 6000,
      });
    }
    return true;
  } catch (err: unknown) {
    console.error("[HomePolicyChangePage] save coverage failed", err);
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Failed to save coverage.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
    return false;
  }
}

async function saveOnly() {
  saving.value = true;
  try {
    if (!(await _doSave())) return;
    showDraftDialog.value = false;
    toast.add({ severity: "success", summary: "Changes saved", life: 3000 });
    router.push(`/home-policies/${policyId}`);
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
    const linkedId = mainPolicy.value?.id ?? policy.value?.linked_policy_id;
    if (!linkedId) {
      if (!(await _doSave())) return;
    } else {
      const policyVersion = mainPolicy.value?.version;
      if (policyVersion == null) {
        toast.add({ severity: "error", summary: "Reload the policy before binding this change.", life: 4000 });
        return;
      }
      const statementMonth = bindStatementMonth.value
        ? toIso(bindStatementMonth.value).slice(0, 7)
        : toIso(effectiveDate.value).slice(0, 7);
      const saved = await homeApi.bindChange(policyId, {
        change: {
          after_state: form.value,
          effective_date: toIso(effectiveDate.value),
          generate_document: true,
          notes: notes.value || bindNotes.value || undefined,
        },
        policy_action: {
          action: "policy_change",
          version: policyVersion,
          start_date: toIso(effectiveDate.value),
          premium: bindPremium.value,
          statement_month: statementMonth,
          ...(bindCommissionRate.value != null
            ? { commission_rate: bindCommissionRate.value }
            : {}),
          ...((bindNotes.value || notes.value)
            ? { notes: bindNotes.value || notes.value }
            : {}),
        },
      });
      lastChangeLogId.value = saved.id;
      if (saved.document_generation_error) {
        toast.add({
          severity: "warn",
          summary: "Changes bound, but the change letter failed to generate",
          detail: saved.document_generation_error,
          life: 6000,
        });
      }
    }
    toast.add({
      severity: "success",
      summary: bindPremium.value == null ? "Change bound — premium pending" : "Changes bound",
      life: 3000,
    });
    showBindDialog.value = false;
    router.push(`/home-policies/${policyId}`);
  } catch (err: unknown) {
    console.error("[HomePolicyChangePage] commitWithBind failed", err);
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Failed to bind changes.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    saving.value = false;
  }
}

// ── Mount ─────────────────────────────────────────────────────────────────────

onMounted(async () => {
  try {
    policy.value = await homeApi.getPolicy(policyId);
    // Pre-populate form from existing detail
    if (policy.value.detail) {
      form.value = { ...policy.value.detail };
      mortgageeQuery.value = policy.value.detail.mortgagee_name ?? "";
    }
    if (policy.value.linked_policy_id) {
      try {
        mainPolicy.value = await policiesApi.get(policy.value.linked_policy_id);
      } catch {
        /* non-fatal */
      }
    }
    if (policy.value.client_customer_code) {
      try {
        account.value = await accountsApi.get(policy.value.client_customer_code);
      } catch {
        /* non-fatal */
      }
      try {
        members.value = await membersApi.listForAccount(policy.value.client_customer_code);
      } catch {
        /* non-fatal */
      }
    }
  } catch (err: unknown) {
    console.error("[HomePolicyChangePage] load failed", err);
    toast.add({ severity: "error", summary: "Failed to load policy", life: 3000 });
  } finally {
    loading.value = false;
  }
});
</script>

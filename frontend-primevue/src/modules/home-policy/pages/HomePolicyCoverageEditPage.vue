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
          @click="router.back()"
        />
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">
            {{ policy.policy_status === "quote" ? "Edit Quote" : "Edit Coverage" }}
          </h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            {{ policy.policy_number }} · Direct save, no change log
          </p>
        </div>
      </div>
      <div class="flex items-center gap-2">
        <input
          ref="importFileInput"
          type="file"
          accept=".pdf"
          class="hidden"
          @change="onImportFileSelected"
        />
        <Button
          label="Import from PDF"
          icon="pi pi-upload"
          severity="secondary"
          outlined
          size="small"
          :loading="importing"
          @click="importFileInput?.click()"
        />
        <Button label="Cancel" severity="secondary" size="small" @click="router.back()" />
        <Button label="Save" icon="pi pi-check" size="small" :loading="saving" @click="save" />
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

            <!-- Endorsements -->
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
  </div>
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
import Checkbox from "primevue/checkbox";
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
} from "@/services/homeApi";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { policiesApi, type Policy } from "@/services/policiesApi";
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

const form = ref<Partial<HomePolicyDetail>>({
  policy_type: "",
  all_risk_contents: false,
  endorsements: [],
});

const LIABILITY_OPTIONS = [
  { label: "$1,000,000", value: 1_000_000 },
  { label: "$2,000,000", value: 2_000_000 },
  { label: "$5,000,000", value: 5_000_000 },
];

const HOMEOWNER_CONDO_ENDORSEMENTS = COMMON_ENDORSEMENTS;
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

const importing = ref(false);
const importFileInput = ref<HTMLInputElement | null>(null);

function onImportFileSelected(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  void importFromPdf(file);
  if (importFileInput.value) importFileInput.value.value = "";
}

async function importFromPdf(file: File) {
  const customerCode = policy.value?.client_customer_code;
  if (!customerCode) {
    toast.add({ severity: "error", summary: "No client linked to this policy", life: 4000 });
    return;
  }
  importing.value = true;
  try {
    const preview = await accountsApi.importQuotePreview(customerCode, file, "home");
    const mapped = (preview.mapped_detail ?? {}) as Partial<HomePolicyDetail>;

    for (const [key, value] of Object.entries(mapped)) {
      if (key === "endorsements" || value === null || value === undefined) continue;
      (form.value as Record<string, unknown>)[key] = value;
    }
    if (Array.isArray(mapped.endorsements) && mapped.endorsements.length) {
      const byCode = new Map<string, HomePolicyEndorsement>(
        (form.value.endorsements ?? []).map((e) => [e.code, e]),
      );
      for (const e of mapped.endorsements) {
        byCode.set(e.code, { ...byCode.get(e.code), ...e });
      }
      form.value = { ...form.value, endorsements: Array.from(byCode.values()) };
    }

    toast.add({
      severity: "success",
      summary: "Imported from PDF",
      detail: "Review the fields and Save.",
      life: 4000,
    });
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response
      ?.data;
    toast.add({
      severity: "error",
      summary: "Import failed",
      detail: resp?.error ?? resp?.message ?? "Unable to import PDF.",
      life: 5000,
    });
  } finally {
    importing.value = false;
  }
}

async function save() {
  saving.value = true;
  try {
    await homeApi.updateDetail(policyId, form.value);
    toast.add({ severity: "success", summary: "Saved", life: 2000 });
    router.back();
  } catch (err: unknown) {
    console.error("[HomePolicyCoverageEditPage] save failed", err);
    toast.add({ severity: "error", summary: "Save failed", life: 4000 });
  } finally {
    saving.value = false;
  }
}

onMounted(async () => {
  try {
    policy.value = await homeApi.getPolicy(policyId);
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
    console.error("[HomePolicyCoverageEditPage] load failed", err);
    toast.add({ severity: "error", summary: "Failed to load policy", life: 3000 });
  } finally {
    loading.value = false;
  }
});
</script>

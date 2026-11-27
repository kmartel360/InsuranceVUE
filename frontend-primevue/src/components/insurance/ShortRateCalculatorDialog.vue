<template>
  <Dialog
    v-model:visible="visible"
    header="Short Rate Calculator"
    :style="{ width: '620px', maxWidth: '95vw' }"
    modal
    @hide="onHide"
  >
    <div class="flex flex-col gap-4">
      <!-- Policy picker (shown when opened from client context) -->
      <div v-if="policies && policies.length > 0" class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Select Policy</label
        >
        <Select
          v-model="selectedPolicy"
          :options="policies"
          optionLabel="policy_number"
          placeholder="Select policy to pre-fill…"
          :showClear="true"
          class="w-full"
          @change="onPolicySelect"
          @clear="onPolicySelect({ value: null })"
        >
          <template #option="{ option }">
            <div class="flex items-center gap-2">
              <span class="text-sm font-semibold text-surface-900">{{ option.policy_number }}</span>
              <span v-if="option.insurance_company" class="text-xs text-surface-500">{{
                option.insurance_company
              }}</span>
              <span v-if="option.line_of_business" class="text-xs text-surface-400"
                >· {{ option.line_of_business }}</span
              >
            </div>
          </template>
          <template #value="{ value }">
            <span v-if="value" class="text-sm">
              {{ value.policy_number
              }}<span v-if="value.insurance_company" class="text-surface-500 ml-1"
                >— {{ value.insurance_company }}</span
              >
            </span>
            <span v-else class="text-surface-400 text-sm">Select policy to pre-fill…</span>
          </template>
        </Select>
      </div>

      <!-- Inputs -->
      <div class="grid grid-cols-2 gap-4">
        <!-- Insurer -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Insurer *</label
          >
          <Select
            v-model="form.insurance_company_id"
            :options="companies"
            optionLabel="name"
            optionValue="id"
            placeholder="Select insurer"
            filter
            :loading="companiesLoading"
            class="w-full"
            @change="onCompanyChange"
          />
        </div>

        <!-- LOB (optional) -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Line of Business</label
          >
          <Select
            v-model="form.line_of_business_id"
            :options="lobOptions"
            optionLabel="label"
            optionValue="value"
            placeholder="Any / All LOBs"
            :showClear="true"
            class="w-full"
            @change="onLobChange"
          />
        </div>

        <!-- Table -->
        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Short Rate Table *</label
          >
          <Select
            v-model="form.table_id"
            :options="availableTables"
            optionLabel="name"
            optionValue="id"
            placeholder="Select table"
            :loading="tablesLoading"
            :disabled="!form.insurance_company_id"
            class="w-full"
          >
            <template #option="{ option }">
              <div>
                <span class="text-sm font-semibold text-surface-900">{{ option.name }}</span>
                <span v-if="option.line_of_business_name" class="text-xs text-surface-400 ml-2">{{
                  option.line_of_business_name
                }}</span>
                <Tag
                  :value="option.table_type === 'lookup' ? 'Lookup' : 'Formula'"
                  :severity="option.table_type === 'lookup' ? 'info' : 'secondary'"
                  class="ml-2 text-xs"
                />
              </div>
            </template>
          </Select>
        </div>

        <!-- Annual Premium -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Annual Premium *</label
          >
          <InputNumber
            v-model="form.annual_premium"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :minFractionDigits="2"
            :maxFractionDigits="2"
            class="w-full"
          />
        </div>

        <!-- Term start -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Policy Start Date *</label
          >
          <DatePicker v-model="form.start_date" dateFormat="yy-mm-dd" class="w-full" showIcon />
        </div>

        <!-- Cancellation date -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Cancellation Date *</label
          >
          <DatePicker
            v-model="form.cancellation_date"
            dateFormat="yy-mm-dd"
            class="w-full"
            showIcon
          />
        </div>

        <!-- Days in force (auto) -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Days in Force</label
          >
          <div
            class="flex items-center h-10 px-3 bg-surface-100 rounded border border-surface-200 text-sm text-surface-700"
          >
            {{ daysInForce !== null ? `${daysInForce} day${daysInForce !== 1 ? "s" : ""}` : "—" }}
          </div>
        </div>
      </div>

      <!-- Results panel -->
      <div
        v-if="result"
        class="bg-surface-50 border border-surface-200 rounded-[2px] p-4 flex flex-col gap-3"
      >
        <div class="flex items-center gap-2 mb-1">
          <i class="pi pi-calculator text-primary" />
          <span class="text-sm font-semibold text-surface-700">Short Rate Calculation Result</span>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div class="flex flex-col gap-0.5">
            <span class="text-xs uppercase tracking-wide text-surface-400">Days in Force</span>
            <span class="text-2xl font-bold text-surface-700">{{ result.days_in_force }}</span>
          </div>
          <div class="flex flex-col gap-0.5">
            <span class="text-xs uppercase tracking-wide text-surface-400">Retained %</span>
            <span class="text-2xl font-bold text-primary">{{ result.retained_pct }}%</span>
          </div>
          <div class="flex flex-col gap-0.5">
            <span class="text-xs uppercase tracking-wide text-surface-400">Annual Premium</span>
            <span class="text-2xl font-bold text-surface-700">{{
              fmtCurrency(result.annual_premium)
            }}</span>
          </div>
        </div>

        <Divider class="my-0" />

        <div class="grid grid-cols-2 gap-3">
          <div class="flex flex-col gap-0.5">
            <span class="text-xs uppercase tracking-wide text-surface-400">Broker Retains</span>
            <span class="text-xl font-bold text-emerald-600">{{
              fmtCurrency(result.retained_amount)
            }}</span>
          </div>
          <div class="flex flex-col gap-0.5">
            <span class="text-xs uppercase tracking-wide text-surface-400">Refund to Insured</span>
            <span class="text-xl font-bold tabular-nums text-surface-900">{{
              fmtCurrency(result.refund_amount)
            }}</span>
          </div>
        </div>

        <!-- Formula breakdown -->
        <template v-if="result.table_type === 'formula' && result.pro_rata_earned">
          <Divider class="my-0" />
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs text-surface-500">
            <div>
              <div class="font-semibold text-surface-400 uppercase tracking-wider mb-0.5">
                Pro Rata Earned
              </div>
              <div class="text-surface-700">{{ fmtCurrency(result.pro_rata_earned) }}</div>
            </div>
            <div v-if="result.penalty_pct && result.penalty_pct !== '0.00'">
              <div class="font-semibold text-surface-400 uppercase tracking-wider mb-0.5">
                Penalty %
              </div>
              <div class="text-surface-700">{{ result.penalty_pct }}%</div>
            </div>
            <div v-if="result.penalty_amount && result.penalty_amount !== '0.00'">
              <div class="font-semibold text-surface-400 uppercase tracking-wider mb-0.5">
                Penalty $
              </div>
              <div class="text-surface-700">{{ fmtCurrency(result.penalty_amount) }}</div>
            </div>
          </div>
        </template>

        <!-- Tier matched -->
        <div class="text-xs text-surface-400">
          <span class="font-semibold">Table:</span> {{ result.table_name }}
          <span class="ml-3 font-semibold">Tier matched:</span>
          days {{ result.tier?.day_from }}–{{ result.tier?.day_to }}
        </div>
      </div>

      <Message v-if="calcError" severity="error" :closable="false">{{ calcError }}</Message>
    </div>

    <template #footer>
      <div class="flex justify-end gap-2">
        <Button label="Close" severity="secondary" @click="visible = false" />
        <Button
          label="Calculate"
          icon="pi pi-calculator"
          :loading="calculating"
          @click="calculate"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from "vue";
import { useToast } from "primevue/usetoast";
import Dialog from "primevue/dialog";
import Select from "primevue/select";
import InputNumber from "primevue/inputnumber";
import DatePicker from "primevue/datepicker";
import Button from "primevue/button";
import Tag from "primevue/tag";
import Divider from "primevue/divider";
import Message from "primevue/message";
import {
  getShortRateTables,
  calculateShortRate,
  type ShortRateTable,
  type ShortRateCalculateResult,
} from "@/services/shortRateApi";
import { insuranceCompaniesApi, type InsuranceCompany } from "@/services/insuranceCompaniesApi";
import { api } from "@/services/api";
import type { Policy } from "@/services/accountsApi";

// ── Props ──────────────────────────────────────────────────────────────────
interface Props {
  /** Pre-populate from policy context */
  initialCompanyId?: number | null;
  initialLobId?: number | null;
  /** Client policies for the policy picker (shown when non-empty) */
  policies?: Policy[] | undefined;
}
const props = withDefaults(defineProps<Props>(), {
  initialCompanyId: null,
  initialLobId: null,
});
const emit = defineEmits<{ hide: [] }>();

// ── State ──────────────────────────────────────────────────────────────────
const toast = useToast();
const visible = defineModel<boolean>({ default: false });
const calculating = ref(false);
const tablesLoading = ref(false);
const result = ref<ShortRateCalculateResult | null>(null);
const calcError = ref("");
const selectedPolicy = ref<Policy | null>(null);

const companies = ref<InsuranceCompany[]>([]);
const companiesLoading = ref(false);
const lobOptions = ref<{ label: string; value: number }[]>([]);
const availableTables = ref<ShortRateTable[]>([]);

// ── Eager load companies + LOBs on mount ──────────────────────────────────
onMounted(async () => {
  companiesLoading.value = true;
  try {
    const [comps, lobsRes] = await Promise.all([
      insuranceCompaniesApi.list().catch(() => [] as InsuranceCompany[]),
      api.get("/line-of-business", { params: { per_page: 200 } }).catch(() => null),
    ]);
    companies.value = comps;
    if (lobsRes?.data) {
      const lobArr = Array.isArray(lobsRes.data) ? lobsRes.data : (lobsRes.data?.data ?? []);
      lobOptions.value = lobArr.map((l: any) => ({ label: l.name, value: l.id }));
    }
  } finally {
    companiesLoading.value = false;
  }
});

const form = ref({
  insurance_company_id: null as number | null,
  line_of_business_id: null as number | null,
  table_id: null as number | null,
  annual_premium: null as number | null,
  start_date: null as Date | null,
  cancellation_date: null as Date | null,
});

// ── Days in force ──────────────────────────────────────────────────────────
const daysInForce = computed<number | null>(() => {
  if (!form.value.start_date || !form.value.cancellation_date) return null;
  const diff = form.value.cancellation_date.getTime() - form.value.start_date.getTime();
  const days = Math.round(diff / 86_400_000);
  return days >= 0 ? days : null;
});

// ── Init ───────────────────────────────────────────────────────────────────
watch(visible, async (v) => {
  if (!v) return;

  // Reset state
  result.value = null;
  calcError.value = "";
  selectedPolicy.value = null;
  form.value = {
    insurance_company_id: null,
    line_of_business_id: null,
    table_id: null,
    annual_premium: null,
    start_date: null,
    cancellation_date: null,
  };
  availableTables.value = [];

  // Load companies and LOBs in parallel if not already loaded (fallback if mount didn't finish)
  if (!companies.value.length && !companiesLoading.value) {
    companiesLoading.value = true;
    try {
      const [comps, lobsRes] = await Promise.all([
        insuranceCompaniesApi.list().catch(() => [] as InsuranceCompany[]),
        api.get("/line-of-business", { params: { per_page: 200 } }).catch(() => null),
      ]);
      companies.value = comps;
      if (lobsRes?.data) {
        const lobArr = Array.isArray(lobsRes.data) ? lobsRes.data : (lobsRes.data?.data ?? []);
        lobOptions.value = lobArr.map((l: any) => ({ label: l.name, value: l.id }));
      }
    } finally {
      companiesLoading.value = false;
    }
  }

  // Pre-populate from props (e.g. policy context)
  if (props.initialCompanyId) {
    form.value.insurance_company_id = props.initialCompanyId;
    await loadTables();
  }
  if (props.initialLobId) {
    form.value.line_of_business_id = props.initialLobId;
  }
});

// ── Policy picker ─────────────────────────────────────────────────────────
async function onPolicySelect(event: { value: Policy | null }) {
  const p = event.value;
  selectedPolicy.value = p;
  result.value = null;
  if (!p) {
    form.value.insurance_company_id = null;
    form.value.line_of_business_id = null;
    form.value.start_date = null;
    form.value.annual_premium = null;
    form.value.table_id = null;
    availableTables.value = [];
    return;
  }
  form.value.insurance_company_id = p.insurance_company_id;
  form.value.line_of_business_id = p.line_of_business_id;
  if (p.start_date) {
    form.value.start_date = new Date(p.start_date + "T00:00:00");
  }
  const prem = parseFloat(p.latest_premium ?? p.premium ?? "");
  if (!isNaN(prem)) form.value.annual_premium = prem;
  await loadTables();
}

// ── Watchers ───────────────────────────────────────────────────────────────
async function onCompanyChange() {
  form.value.table_id = null;
  result.value = null;
  await loadTables();
}

async function onLobChange() {
  form.value.table_id = null;
  result.value = null;
  await loadTables();
}

async function loadTables() {
  if (!form.value.insurance_company_id) {
    availableTables.value = [];
    return;
  }
  tablesLoading.value = true;
  try {
    const params: { insurance_company_id: number; line_of_business_id?: number } = {
      insurance_company_id: form.value.insurance_company_id,
    };
    if (form.value.line_of_business_id != null) {
      params.line_of_business_id = form.value.line_of_business_id;
    }
    availableTables.value = await getShortRateTables(params);
  } catch {
    availableTables.value = [];
  } finally {
    tablesLoading.value = false;
  }
}

function onHide() {
  emit("hide");
}

// ── Calculate ──────────────────────────────────────────────────────────────
async function calculate() {
  calcError.value = "";
  result.value = null;

  if (!form.value.table_id) {
    toast.add({ severity: "warn", summary: "Select a short rate table", life: 3000 });
    return;
  }
  if (!form.value.annual_premium || form.value.annual_premium <= 0) {
    toast.add({ severity: "warn", summary: "Enter an annual premium", life: 3000 });
    return;
  }
  if (!form.value.start_date || !form.value.cancellation_date) {
    toast.add({ severity: "warn", summary: "Enter both start and cancellation dates", life: 3000 });
    return;
  }

  calculating.value = true;
  try {
    result.value = await calculateShortRate({
      table_id: form.value.table_id,
      annual_premium: form.value.annual_premium.toFixed(2),
      start_date: formatDate(form.value.start_date),
      cancellation_date: formatDate(form.value.cancellation_date),
    });
  } catch (err: any) {
    calcError.value = err?.response?.data?.error ?? "Calculation failed";
  } finally {
    calculating.value = false;
  }
}

// ── Helpers ────────────────────────────────────────────────────────────────
function formatDate(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function fmtCurrency(val: string | null | undefined): string {
  if (val == null) return "—";
  const n = parseFloat(val);
  if (isNaN(n)) return val;
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" }).format(n);
}
</script>

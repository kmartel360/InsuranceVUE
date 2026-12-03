<template>
  <Dialog
    v-model:visible="visible"
    header="Short Rate Calculator"
    :style="{ width: '640px', maxWidth: '95vw' }"
    modal
    @hide="onHide"
  >
    <div class="flex flex-col gap-4">
      <!-- Locked policy context banner (when opened from a specific policy's 3-dot menu) -->
      <div
        v-if="initialPolicy"
        class="rounded-[2px] border border-surface-200 bg-surface-50 px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2"
        data-testid="short-rate-policy-banner"
      >
        <div class="flex flex-wrap items-center gap-2 min-w-0">
          <i class="pi pi-shield text-primary text-sm shrink-0" />
          <span class="text-sm font-semibold text-surface-900">
            {{ initialPolicy.policy_number || `Policy #${initialPolicy.id ?? ""}` }}
          </span>
          <span v-if="policyInsurerName(initialPolicy)" class="text-xs text-surface-600">
            {{ policyInsurerName(initialPolicy) }}
          </span>
          <span v-if="policyLobName(initialPolicy)" class="text-xs text-surface-400">
            &middot; {{ policyLobName(initialPolicy) }}
          </span>
        </div>
        <div
          v-if="initialPolicy.start_date || initialPolicy.expiry_date"
          class="text-xs tabular-nums text-surface-500"
        >
          {{ initialPolicy.start_date || "—" }} &ndash; {{ initialPolicy.expiry_date || "—" }}
        </div>
      </div>

      <!-- Policy picker (shown when opened from client context without a locked policy) -->
      <div v-else-if="policies && policies.length > 0" class="flex flex-col gap-1">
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
              <span class="text-sm font-semibold text-surface-900">{{
                option.policy_number || `Policy #${option.id ?? ""}`
              }}</span>
              <span v-if="policyInsurerName(option)" class="text-xs text-surface-500">{{
                policyInsurerName(option)
              }}</span>
              <span v-if="policyLobName(option)" class="text-xs text-surface-400"
                >&middot; {{ policyLobName(option) }}</span
              >
            </div>
          </template>
          <template #value="{ value }">
            <span v-if="value" class="text-sm">
              {{ value.policy_number || `Policy #${value.id ?? ""}`
              }}<span v-if="policyInsurerName(value)" class="text-surface-500 ml-1"
                >&mdash; {{ policyInsurerName(value) }}</span
              >
            </span>
            <span v-else class="text-surface-400 text-sm">Select policy to pre-fill…</span>
          </template>
        </Select>
      </div>

      <!-- Inputs -->
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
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
        <div class="sm:col-span-2 flex flex-col gap-1">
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
          <Message
            v-if="
              form.insurance_company_id &&
              !tablesLoading &&
              tablesLoaded &&
              availableTables.length === 0
            "
            severity="warn"
            :closable="false"
            class="mt-1"
          >
            No active short rate table is configured for this insurer and line of business.
          </Message>
        </div>

        <!-- Effective Date -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Effective Date *</label
          >
          <DatePicker v-model="form.start_date" dateFormat="yy-mm-dd" class="w-full" showIcon />
        </div>

        <!-- Expiry Date -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Expiry Date</label
          >
          <DatePicker v-model="form.expiry_date" dateFormat="yy-mm-dd" class="w-full" showIcon />
        </div>

        <!-- Policy Premium -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Policy Premium *</label
          >
          <InputNumber
            v-model="form.annual_premium"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min="0"
            :minFractionDigits="2"
            :maxFractionDigits="2"
            class="w-full"
          />
        </div>

        <!-- Cancellation Date -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Cancellation Date *</label
          >
          <DatePicker
            v-model="form.cancellation_date"
            dateFormat="yy-mm-dd"
            :minDate="minCancelDate"
            :maxDate="form.expiry_date ?? undefined"
            placeholder="Select cancel date"
            class="w-full"
            showIcon
          />
        </div>

        <!-- Amount Already Paid (Optional) -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Amount Already Paid <span class="font-normal normal-case text-surface-400">(Optional)</span></label
          >
          <InputNumber
            v-model="form.amount_paid"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min="0"
            :minFractionDigits="2"
            :maxFractionDigits="2"
            placeholder="Optional"
            class="w-full"
          />
          <span class="text-[11px] text-surface-400">
            Compares what the insured has paid against the short rate owed.
          </span>
        </div>

        <!-- Days in force (auto) -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Days in Force</label
          >
          <div
            class="flex items-center h-10 px-3 bg-surface-100 rounded border border-surface-200 text-sm tabular-nums"
            :class="dateRangeIssue ? 'text-red-600 font-medium' : 'text-surface-700'"
          >
            <template v-if="dateRangeIssue">{{ dateRangeIssue }}</template>
            <template v-else-if="daysInForce !== null">
              {{ daysInForce }} day{{ daysInForce !== 1 ? "s" : ""
              }}<span v-if="termDays !== null" class="text-surface-400 ml-1"
                >/ {{ termDays }}</span
              >
            </template>
            <template v-else-if="termDays !== null">
              <span class="text-surface-400">— ({{ termDays }}-day term)</span>
            </template>
            <template v-else>—</template>
          </div>
        </div>
      </div>

      <!-- Results panel -->
      <div
        v-if="result"
        class="bg-surface-50 border border-surface-200 rounded-[2px] p-4 flex flex-col gap-3"
        data-testid="short-rate-results"
      >
        <div class="flex items-center gap-2 mb-1">
          <i class="pi pi-calculator text-primary" />
          <span class="text-sm font-semibold text-surface-700">Short Rate Calculation Result</span>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div class="flex flex-col gap-0.5">
            <span class="text-xs uppercase tracking-wide text-surface-400">Days in Force</span>
            <span class="text-2xl font-bold tabular-nums text-surface-700">
              {{ result.days_in_force
              }}<span v-if="result.term_days" class="text-xs font-medium text-surface-400 ml-1"
                >/ {{ result.term_days }}d</span
              >
            </span>
          </div>
          <div class="flex flex-col gap-0.5">
            <span class="text-xs uppercase tracking-wide text-surface-400">Retained %</span>
            <span class="text-2xl font-bold tabular-nums text-primary"
              >{{ result.retained_pct }}%</span
            >
          </div>
          <div class="flex flex-col gap-0.5">
            <span class="text-xs uppercase tracking-wide text-surface-400">Policy Premium</span>
            <span class="text-2xl font-bold tabular-nums text-surface-700">{{
              fmtCurrency(result.annual_premium)
            }}</span>
          </div>
        </div>

        <Divider class="my-0" />

        <div class="grid grid-cols-2 gap-3">
          <div class="flex flex-col gap-0.5">
            <span class="text-xs uppercase tracking-wide text-surface-400"
              >Short Rate Owed (Earned)</span
            >
            <span class="text-xl font-bold tabular-nums text-surface-900">{{
              fmtCurrency(result.retained_amount)
            }}</span>
          </div>
          <div class="flex flex-col gap-0.5">
            <span class="text-xs uppercase tracking-wide text-surface-400"
              >Unearned Premium (Full-Pay Refund)</span
            >
            <span class="text-xl font-bold tabular-nums text-surface-700">{{
              fmtCurrency(result.refund_amount)
            }}</span>
          </div>
        </div>

        <!-- Optional Amount Paid Settlement Breakdown -->
        <template v-if="paidSettlement">
          <Divider class="my-0" />
          <div
            class="rounded-[2px] border px-3.5 py-3 flex flex-col gap-2"
            :class="
              paidSettlement.status === 'owes'
                ? 'border-amber-200 bg-amber-50/70 dark:border-amber-800/70 dark:bg-amber-950/30'
                : 'border-emerald-200 bg-emerald-50/70 dark:border-emerald-800/70 dark:bg-emerald-950/30'
            "
            data-testid="short-rate-paid-settlement"
          >
            <div class="flex items-center justify-between gap-2 text-xs text-surface-600">
              <span>
                Short Rate Owed:
                <strong class="tabular-nums text-surface-900">{{
                  fmtCurrency(result.retained_amount)
                }}</strong>
              </span>
              <span>
                Already Paid:
                <strong class="tabular-nums text-surface-900">{{
                  fmtCurrency(paidSettlement.amountPaid)
                }}</strong>
              </span>
            </div>
            <div class="flex items-baseline justify-between gap-2">
              <span
                class="text-xs font-semibold uppercase tracking-wide"
                :class="
                  paidSettlement.status === 'owes' ? 'text-amber-800' : 'text-emerald-800'
                "
              >
                <template v-if="paidSettlement.status === 'owes'">
                  Balance Still Owed by Insured
                </template>
                <template v-else-if="paidSettlement.status === 'refund'">
                  Net Refund Due to Insured
                </template>
                <template v-else>Settled — Balance Due</template>
              </span>
              <span
                class="text-xl font-bold tabular-nums"
                :class="
                  paidSettlement.status === 'owes' ? 'text-amber-700' : 'text-emerald-700'
                "
              >
                {{
                  paidSettlement.status === "owes"
                    ? fmtCurrency(paidSettlement.balanceDue)
                    : fmtCurrency(paidSettlement.netRefund)
                }}
              </span>
            </div>
          </div>
        </template>

        <!-- Formula breakdown -->
        <template v-if="result.table_type === 'formula' && result.pro_rata_earned">
          <Divider class="my-0" />
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs text-surface-500">
            <div>
              <div class="font-semibold text-surface-400 uppercase tracking-wider mb-0.5">
                Pro Rata Earned
              </div>
              <div class="text-surface-700 tabular-nums">
                {{ fmtCurrency(result.pro_rata_earned) }}
              </div>
            </div>
            <div v-if="result.penalty_pct && result.penalty_pct !== '0.00' && result.penalty_pct !== '0'">
              <div class="font-semibold text-surface-400 uppercase tracking-wider mb-0.5">
                Penalty %
              </div>
              <div class="text-surface-700 tabular-nums">{{ result.penalty_pct }}%</div>
            </div>
            <div v-if="result.penalty_amount && result.penalty_amount !== '0.00' && result.penalty_amount !== '0'">
              <div class="font-semibold text-surface-400 uppercase tracking-wider mb-0.5">
                Penalty $
              </div>
              <div class="text-surface-700 tabular-nums">
                {{ fmtCurrency(result.penalty_amount) }}
              </div>
            </div>
          </div>
        </template>

        <!-- Tier matched -->
        <div class="text-xs text-surface-400">
          <span class="font-semibold">Table:</span> {{ result.table_name }}
          <span class="ml-3 font-semibold">Tier matched:</span>
          days {{ result.tier?.day_from }}&ndash;{{ result.tier?.day_to }}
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
import { lobApi } from "@/services/organizationsApi";

export interface ShortRatePolicyContext {
  id?: number;
  policy_number?: string | null;
  insurance_company_id: number | null;
  insurance_company_name?: string | null;
  line_of_business_id: number | null;
  line_of_business_name?: string | null;
  start_date?: string | null;
  expiry_date?: string | null;
  premium?: number | string | null;
  latest_premium?: string | null;
  opening_premium_unrecorded?: boolean;
  financial_summary?: {
    premium_complete?: boolean;
    net_term_premium?: number | string | null;
  } | null;
}

// ── Props ──────────────────────────────────────────────────────────────────
interface Props {
  /** Pre-populate directly from a specific policy (e.g. policy 3-dot menu) */
  initialPolicy?: ShortRatePolicyContext | null;
  /** Pre-populate insurer/LOB when opened without a policy object */
  initialCompanyId?: number | null;
  initialLobId?: number | null;
  /** Client policies for the policy picker (shown when non-empty and initialPolicy is not set) */
  policies?: ShortRatePolicyContext[] | undefined;
}
const props = withDefaults(defineProps<Props>(), {
  initialPolicy: null,
  initialCompanyId: null,
  initialLobId: null,
});
const emit = defineEmits<{ hide: [] }>();

// ── State ──────────────────────────────────────────────────────────────────
const toast = useToast();
const visible = defineModel<boolean>({ default: false });
const calculating = ref(false);
const tablesLoading = ref(false);
const tablesLoaded = ref(false);
const result = ref<ShortRateCalculateResult | null>(null);
const calcError = ref("");
const selectedPolicy = ref<ShortRatePolicyContext | null>(null);

const companies = ref<InsuranceCompany[]>([]);
const companiesLoading = ref(false);
const lobOptions = ref<{ label: string; value: number }[]>([]);
const availableTables = ref<ShortRateTable[]>([]);
let tableRequestId = 0;

// ── Eager load companies + LOBs on mount ──────────────────────────────────
async function ensureReferenceOptions() {
  const needCompanies = companies.value.length === 0;
  const needLobs = lobOptions.value.length === 0;
  if ((!needCompanies && !needLobs) || companiesLoading.value) return;
  companiesLoading.value = true;
  try {
    const [comps, lobs] = await Promise.all([
      needCompanies
        ? insuranceCompaniesApi.list().catch(() => null)
        : Promise.resolve(null),
      needLobs ? lobApi.list().catch(() => null) : Promise.resolve(null),
    ]);
    if (comps) {
      companies.value = comps;
    }
    if (lobs) {
      lobOptions.value = lobs.map((l) => ({
        label: l.name,
        value: l.id,
      }));
    }
  } finally {
    companiesLoading.value = false;
  }
}

onMounted(() => {
  void ensureReferenceOptions();
});

const form = ref({
  insurance_company_id: null as number | null,
  line_of_business_id: null as number | null,
  table_id: null as number | null,
  annual_premium: null as number | null,
  start_date: null as Date | null,
  expiry_date: null as Date | null,
  cancellation_date: null as Date | null,
  amount_paid: null as number | null,
});

// ── Derived dates & settlement ─────────────────────────────────────────────
function calendarDaysBetween(start: Date, end: Date): number {
  const startUtc = Date.UTC(start.getFullYear(), start.getMonth(), start.getDate());
  const endUtc = Date.UTC(end.getFullYear(), end.getMonth(), end.getDate());
  return Math.round((endUtc - startUtc) / 86_400_000);
}

const minCancelDate = computed<Date | undefined>(() => {
  if (!form.value.start_date) return undefined;
  const next = new Date(form.value.start_date.getTime());
  next.setDate(next.getDate() + 1);
  return next;
});

const termDays = computed<number | null>(() => {
  if (!form.value.start_date || !form.value.expiry_date) return null;
  const diff = calendarDaysBetween(form.value.start_date, form.value.expiry_date);
  return diff > 0 ? diff : null;
});

const daysInForce = computed<number | null>(() => {
  if (!form.value.start_date || !form.value.cancellation_date) return null;
  return calendarDaysBetween(form.value.start_date, form.value.cancellation_date);
});

const dateRangeIssue = computed<string | null>(() => {
  if (
    form.value.start_date &&
    form.value.expiry_date &&
    calendarDaysBetween(form.value.start_date, form.value.expiry_date) <= 0
  ) {
    return "Expiry must be after effective date";
  }
  if (daysInForce.value !== null && daysInForce.value <= 0) {
    return "Must be after effective date";
  }
  if (
    form.value.expiry_date &&
    form.value.cancellation_date &&
    calendarDaysBetween(form.value.expiry_date, form.value.cancellation_date) > 0
  ) {
    return "After expiry date";
  }
  return null;
});

const paidSettlement = computed(() => {
  if (!result.value) return null;
  const rawPaid = form.value.amount_paid;
  if (rawPaid == null || !Number.isFinite(rawPaid) || rawPaid < 0) return null;

  const retainedCents = Math.round(Number(result.value.retained_amount) * 100);
  const paidCents = Math.round(rawPaid * 100);
  if (Number.isNaN(retainedCents) || Number.isNaN(paidCents)) return null;

  const diffCents = paidCents - retainedCents;
  const status: "owes" | "refund" | "settled" =
    diffCents < 0 ? "owes" : diffCents > 0 ? "refund" : "settled";

  return {
    status,
    amountPaid: (paidCents / 100).toFixed(2),
    balanceDue: (diffCents < 0 ? -diffCents / 100 : 0).toFixed(2),
    netRefund: (diffCents > 0 ? diffCents / 100 : 0).toFixed(2),
  };
});

// Clear stale calculation results whenever any calculation input (except amount_paid,
// which updates the settlement breakdown live) changes.
watch(
  () => [
    form.value.table_id,
    form.value.annual_premium,
    form.value.start_date?.getTime() ?? null,
    form.value.expiry_date?.getTime() ?? null,
    form.value.cancellation_date?.getTime() ?? null,
  ],
  () => {
    if (result.value !== null || calcError.value !== "") {
      result.value = null;
      calcError.value = "";
    }
  },
);

// ── Init ───────────────────────────────────────────────────────────────────
watch(visible, async (v) => {
  if (!v) return;

  // Reset state
  result.value = null;
  calcError.value = "";
  selectedPolicy.value = null;
  tablesLoaded.value = false;
  form.value = {
    insurance_company_id: null,
    line_of_business_id: null,
    table_id: null,
    annual_premium: null,
    start_date: null,
    expiry_date: null,
    cancellation_date: null,
    amount_paid: null,
  };
  availableTables.value = [];

  await ensureReferenceOptions();

  if (props.initialPolicy) {
    await applyPolicyContext(props.initialPolicy);
    return;
  }

  // Pre-populate from explicit company/LOB props
  if (props.initialCompanyId) {
    form.value.insurance_company_id = props.initialCompanyId;
  }
  if (props.initialLobId) {
    form.value.line_of_business_id = props.initialLobId;
  }
  if (form.value.insurance_company_id) {
    await loadTables();
  }
});

// ── Policy pre-fill ────────────────────────────────────────────────────────
function policyInsurerName(p: ShortRatePolicyContext): string | null {
  return p.insurance_company_name ?? null;
}

function policyLobName(p: ShortRatePolicyContext): string | null {
  return p.line_of_business_name ?? null;
}

function resolvePolicyPremium(p: ShortRatePolicyContext): number | null {
  if (p.financial_summary?.premium_complete && p.financial_summary.net_term_premium != null) {
    const net = Number(p.financial_summary.net_term_premium);
    if (Number.isFinite(net) && net > 0) return net;
  }
  if (!p.opening_premium_unrecorded && p.premium != null) {
    const base = Number(p.premium);
    if (Number.isFinite(base) && base > 0) return base;
  }
  if (p.latest_premium != null) {
    const latest = Number(p.latest_premium);
    if (Number.isFinite(latest) && latest > 0) return latest;
  }
  return null;
}

function parseIsoDate(raw: string | null | undefined): Date | null {
  if (!raw) return null;
  const parsed = new Date(`${raw.slice(0, 10)}T00:00:00`);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

async function applyPolicyContext(p: ShortRatePolicyContext) {
  selectedPolicy.value = p;
  result.value = null;
  calcError.value = "";
  form.value.insurance_company_id = p.insurance_company_id ?? null;
  form.value.line_of_business_id = p.line_of_business_id ?? null;
  form.value.start_date = parseIsoDate(p.start_date);
  form.value.expiry_date = parseIsoDate(p.expiry_date);
  form.value.annual_premium = resolvePolicyPremium(p);
  form.value.table_id = null;
  await loadTables();
}

async function onPolicySelect(event: { value: ShortRatePolicyContext | null }) {
  const p = event.value;
  if (!p) {
    selectedPolicy.value = null;
    result.value = null;
    calcError.value = "";
    form.value.insurance_company_id = null;
    form.value.line_of_business_id = null;
    form.value.start_date = null;
    form.value.expiry_date = null;
    form.value.annual_premium = null;
    form.value.table_id = null;
    availableTables.value = [];
    tablesLoaded.value = false;
    return;
  }
  await applyPolicyContext(p);
}

// ── Table loading & auto-matching ──────────────────────────────────────────
function pickDefaultTable(tables: ShortRateTable[], lobId: number | null): number | null {
  if (!tables.length) return null;
  if (lobId != null) {
    const exactLob = tables.find((t) => t.line_of_business_id === lobId);
    if (exactLob) return exactLob.id;
  }
  const insurerWide = tables.find((t) => t.line_of_business_id == null);
  return (insurerWide ?? tables[0])?.id ?? null;
}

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
  const reqId = ++tableRequestId;
  if (!form.value.insurance_company_id) {
    availableTables.value = [];
    tablesLoaded.value = false;
    form.value.table_id = null;
    return;
  }
  tablesLoading.value = true;
  tablesLoaded.value = false;
  try {
    const params: { insurance_company_id: number; line_of_business_id?: number } = {
      insurance_company_id: form.value.insurance_company_id,
    };
    if (form.value.line_of_business_id != null) {
      params.line_of_business_id = form.value.line_of_business_id;
    }
    const tables = await getShortRateTables(params);
    if (reqId !== tableRequestId) return;
    availableTables.value = tables;
    tablesLoaded.value = true;
    form.value.table_id = pickDefaultTable(tables, form.value.line_of_business_id);
  } catch {
    if (reqId !== tableRequestId) return;
    availableTables.value = [];
    tablesLoaded.value = true;
    form.value.table_id = null;
  } finally {
    if (reqId === tableRequestId) tablesLoading.value = false;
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
    toast.add({ severity: "warn", summary: "Enter a policy premium", life: 3000 });
    return;
  }
  if (!form.value.start_date || !form.value.cancellation_date) {
    toast.add({
      severity: "warn",
      summary: "Enter both effective and cancellation dates",
      life: 3000,
    });
    return;
  }
  if (dateRangeIssue.value) {
    calcError.value = dateRangeIssue.value;
    return;
  }

  calculating.value = true;
  try {
    result.value = await calculateShortRate({
      table_id: form.value.table_id,
      annual_premium: form.value.annual_premium.toFixed(2),
      start_date: formatDate(form.value.start_date),
      expiry_date: form.value.expiry_date ? formatDate(form.value.expiry_date) : null,
      cancellation_date: formatDate(form.value.cancellation_date),
      amount_paid:
        form.value.amount_paid != null ? form.value.amount_paid.toFixed(2) : null,
    });
  } catch (err: unknown) {
    const data = (
      err as {
        response?: {
          data?: { error?: string; message?: string; detail?: string | Array<{ msg?: string }> };
        };
      }
    )?.response?.data;
    if (data?.error) {
      calcError.value = data.error;
    } else if (data?.message) {
      calcError.value = data.message;
    } else if (Array.isArray(data?.detail)) {
      calcError.value =
        data.detail
          .map((item) => item?.msg)
          .filter(Boolean)
          .join("; ") || "Calculation failed";
    } else if (typeof data?.detail === "string") {
      calcError.value = data.detail;
    } else {
      calcError.value = "Calculation failed";
    }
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

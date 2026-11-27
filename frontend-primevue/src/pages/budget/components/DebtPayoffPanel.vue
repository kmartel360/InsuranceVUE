<template>
  <div class="space-y-4">
    <!-- Top bar -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-3">
        <span class="text-sm text-surface-600">
          <strong class="text-surface-900">{{ debts.length }}</strong> active
          {{ debts.length === 1 ? "debt" : "debts" }}
        </span>
        <div
          v-if="debts.length > 0"
          class="inline-flex rounded border border-surface-200 bg-surface-100 p-0.5 text-xs"
          role="group"
          aria-label="Payoff strategy"
        >
          <button
            type="button"
            class="rounded-[2px] px-2.5 py-1 font-medium transition-colors cursor-pointer border-none"
            :class="
              strategy === 'avalanche'
                ? 'bg-surface-0 font-semibold text-surface-900'
                : 'bg-transparent text-surface-500 hover:text-surface-900'
            "
            title="Highest interest rate first — saves the most interest"
            @click="strategy = 'avalanche'"
          >
            Avalanche (Highest APR)
          </button>
          <button
            type="button"
            class="rounded-[2px] px-2.5 py-1 font-medium transition-colors cursor-pointer border-none"
            :class="
              strategy === 'snowball'
                ? 'bg-surface-0 font-semibold text-surface-900'
                : 'bg-transparent text-surface-500 hover:text-surface-900'
            "
            title="Smallest balance first — quickest momentum"
            @click="strategy = 'snowball'"
          >
            Snowball (Lowest Balance)
          </button>
        </div>
      </div>

      <Button label="Add Debt" icon="pi pi-plus" size="small" @click="openDebtDialog(null)" />
    </div>

    <!-- Extra payment & KPI strip -->
    <template v-if="debts.length > 0">
      <div class="im-kpi-strip grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <div class="im-kpi-cell space-y-1">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Total Balance
          </span>
          <p class="m-0 text-2xl font-bold tracking-tight text-red-600 tabular-nums">
            {{ fmt(totalDebt) }}
          </p>
          <p class="m-0 text-xs text-surface-500 tabular-nums">
            Minimums: {{ fmt(totalMinPayment) }}/mo
          </p>
        </div>

        <div class="im-kpi-cell space-y-2">
          <div class="flex items-center justify-between gap-2">
            <label
              for="debt-extra-payment"
              class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Extra / Month
            </label>
            <button
              v-if="budgetSurplus > 0"
              type="button"
              class="border-none bg-transparent p-0 text-[11px] font-semibold text-surface-700 hover:text-surface-900 hover:underline cursor-pointer"
              @click="extraPayment = Math.floor(budgetSurplus)"
            >
              Use surplus ({{ fmtCompact(budgetSurplus) }})
            </button>
          </div>
          <InputNumber
            input-id="debt-extra-payment"
            v-model="extraPayment"
            prefix="$"
            :min="0"
            :min-fraction-digits="0"
            :max-fraction-digits="0"
            size="small"
            fluid
          />
          <p class="m-0 text-xs text-surface-500 tabular-nums">
            Total payment: {{ fmt(totalMinPayment + (extraPayment ?? 0)) }}/mo
          </p>
        </div>

        <div class="im-kpi-cell space-y-1">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Debt-Free Target
          </span>
          <p class="m-0 text-2xl font-bold tracking-tight text-surface-900 tabular-nums">
            {{ plan.debtFreeDateLabel ?? "—" }}
          </p>
          <p class="m-0 text-xs text-surface-500 tabular-nums">
            <template v-if="plan.totalMonths !== null">
              {{ plan.totalMonths }} months
              <span v-if="plan.monthsSaved > 0" class="text-emerald-700 font-semibold">
                · {{ plan.monthsSaved }} mo faster
              </span>
            </template>
          </p>
        </div>

        <div class="im-kpi-cell space-y-1 border-l-[3px] border-l-emerald-600">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Interest Saved
          </span>
          <p class="m-0 text-2xl font-bold tracking-tight text-emerald-700 tabular-nums">
            {{ fmt(plan.interestSaved) }}
          </p>
          <p class="m-0 text-xs text-surface-500 tabular-nums">
            Total interest: {{ fmt(plan.totalInterest) }}
          </p>
        </div>
      </div>

      <!-- Debts table -->
      <div class="im-panel overflow-hidden">
        <DataTable :value="plan.orderedDebts" size="small" row-hover striped-rows data-key="id">
          <Column header="#" style="width: 2.5rem">
            <template #body="{ index }">
              <span class="text-xs font-semibold text-surface-500 tabular-nums">{{ index + 1 }}</span>
            </template>
          </Column>
          <Column header="Account">
            <template #body="{ data }">
              <div class="flex flex-wrap items-center gap-2">
                <span class="text-sm font-semibold text-surface-900">{{ data.name }}</span>
                <Tag :value="debtTypeLabel(data.debt_type)" severity="secondary" class="text-[11px]!" />
              </div>
            </template>
          </Column>
          <Column header="Balance" header-class="text-right">
            <template #body="{ data }">
              <div class="text-right tabular-nums">
                <span class="text-sm font-semibold text-red-600">{{ fmt(data.balance) }}</span>
                <span v-if="data.credit_limit" class="text-xs text-surface-400 ml-1">
                  / {{ fmt(data.credit_limit) }}
                  ({{ Math.round((data.balance / data.credit_limit) * 100) }}%)
                </span>
              </div>
            </template>
          </Column>
          <Column header="APR" header-class="text-right">
            <template #body="{ data }">
              <div class="text-right tabular-nums">
                <span class="text-sm text-surface-700">
                  {{ (data.interest_rate * 100).toFixed(2) }}%
                </span>
              </div>
            </template>
          </Column>
          <Column header="Min. Payment" header-class="text-right">
            <template #body="{ data }">
              <div class="text-right tabular-nums">
                <span class="text-sm text-surface-700">
                  {{ fmt(data.minimum_payment) }}
                </span>
              </div>
            </template>
          </Column>
          <Column header="Payoff" header-class="text-right">
            <template #body="{ data }">
              <div class="text-right tabular-nums">
                <span class="text-sm font-semibold text-surface-900">
                  {{ payoffMonths(data.id) !== null ? `${payoffMonths(data.id)} mo` : "—" }}
                </span>
              </div>
            </template>
          </Column>
          <Column header="Interest" header-class="text-right">
            <template #body="{ data }">
              <div class="text-right tabular-nums">
                <span class="text-sm text-red-600">
                  {{ payoffInterest(data.id) !== null ? fmt(payoffInterest(data.id)!) : "—" }}
                </span>
              </div>
            </template>
          </Column>
          <Column header="" style="width: 5.5rem">
            <template #body="{ data }">
              <div class="flex justify-end gap-0.5">
                <Button
                  icon="pi pi-pencil"
                  size="small"
                  text
                  severity="secondary"
                  class="h-7! w-7!"
                  aria-label="Edit debt"
                  @click="openDebtDialog(data)"
                />
                <Button
                  icon="pi pi-trash"
                  size="small"
                  text
                  severity="danger"
                  class="h-7! w-7!"
                  aria-label="Delete debt"
                  @click="askDeleteDebt(data)"
                />
              </div>
            </template>
          </Column>
        </DataTable>
      </div>

      <!-- Payoff schedule -->
      <div
        v-if="plan.schedule.length > 0"
        class="im-panel overflow-hidden"
      >
        <div
          class="im-panel-header cursor-pointer select-none"
          @click="showSchedule = !showSchedule"
        >
          <div class="flex items-center gap-2">
            <i
              class="pi text-xs text-surface-400"
              :class="showSchedule ? 'pi-chevron-down' : 'pi-chevron-right'"
            />
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Month-by-Month Payoff Schedule
            </span>
            <span class="text-xs text-surface-400 tabular-nums">
              ({{ plan.schedule.length }} months)
            </span>
          </div>
          <span class="text-xs font-semibold text-surface-700">
            {{ showSchedule ? "Hide" : "Show" }}
          </span>
        </div>

        <DataTable
          v-if="showSchedule"
          :value="plan.schedule"
          size="small"
          paginator
          :rows="12"
          class="text-xs"
        >
          <Column field="month" header="Mo." style="width: 3rem" />
          <Column field="label" header="Date" />
          <Column header="Payment">
            <template #body="{ data }">
              <span class="font-semibold tabular-nums text-surface-900">{{
                fmt(data.payment)
              }}</span>
            </template>
          </Column>
          <Column header="Principal">
            <template #body="{ data }">
              <span class="font-semibold tabular-nums text-emerald-700">{{
                fmt(data.principal)
              }}</span>
            </template>
          </Column>
          <Column header="Interest">
            <template #body="{ data }">
              <span class="tabular-nums text-red-600">{{ fmt(data.interest) }}</span>
            </template>
          </Column>
          <Column header="Remaining">
            <template #body="{ data }">
              <span class="tabular-nums text-surface-700">{{ fmt(data.remaining) }}</span>
            </template>
          </Column>
          <Column field="focusDebt" header="Focus Account" />
        </DataTable>
      </div>
    </template>

    <!-- Empty state -->
    <div
      v-else
      class="im-panel flex flex-col items-center gap-3 py-14 px-4 text-center"
    >
      <i class="pi pi-credit-card text-3xl text-surface-300" />
      <div class="space-y-1">
        <p class="m-0 text-sm font-semibold text-surface-800">No active debts tracked</p>
        <p class="m-0 text-xs text-surface-500">
          Add credit cards or lines of credit to model Avalanche vs. Snowball payoff dates.
        </p>
      </div>
      <Button label="Add Debt" icon="pi pi-plus" size="small" @click="openDebtDialog(null)" />
    </div>

    <!-- Debt Create/Edit Dialog -->
    <Dialog
      v-model:visible="showDebtDialog"
      :header="editingDebt.id ? 'Edit Debt' : 'Add Debt'"
      :style="{ width: '500px', maxWidth: '95vw' }"
      modal
    >
      <div class="space-y-4 pt-1">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
              Name *
            </label>
            <InputText
              v-model="editingDebt.name"
              class="w-full"
              size="small"
              placeholder="e.g. Visa Card"
            />
          </div>
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
              Type
            </label>
            <Select
              v-model="editingDebt.debt_type"
              :options="debtTypeOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              size="small"
            />
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
              Current Balance ($) *
            </label>
            <InputNumber
              v-model="editingDebt.balance"
              class="w-full"
              :min="0"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              prefix="$"
              size="small"
            />
          </div>
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
              Annual APR (%) *
            </label>
            <InputNumber
              v-model="editingDebt.interest_rate_pct"
              class="w-full"
              :min="0"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              suffix="%"
              size="small"
              placeholder="19.99"
            />
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
              Minimum Payment ($) *
            </label>
            <InputNumber
              v-model="editingDebt.minimum_payment"
              class="w-full"
              :min="0"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              prefix="$"
              size="small"
            />
          </div>
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
              Credit Limit ($)
            </label>
            <InputNumber
              v-model="editingDebt.credit_limit"
              class="w-full"
              :min="0"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              prefix="$"
              size="small"
              placeholder="Optional"
            />
          </div>
        </div>

        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Notes
          </label>
          <Textarea v-model="editingDebt.notes" class="w-full" rows="2" size="small" placeholder="Optional" />
        </div>
      </div>

      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showDebtDialog = false" />
        <Button label="Save" icon="pi pi-check" :loading="savingDebt" @click="saveDebt" />
      </template>
    </Dialog>

    <!-- Delete Confirmation -->
    <Dialog
      v-model:visible="showDeleteDebtDialog"
      header="Delete Debt"
      :style="{ width: '360px', maxWidth: '95vw' }"
      modal
    >
      <p class="text-sm text-surface-700 m-0">
        Delete <strong>{{ debtToDelete?.name }}</strong>?
      </p>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showDeleteDebtDialog = false" />
        <Button
          label="Delete"
          severity="danger"
          :loading="deletingDebt"
          @click="executeDeleteDebt"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Dialog from "primevue/dialog";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";
import { debtApi, type Debt } from "@/services/budgetApi";
import { buildDebtPayoffPlan, type PayoffStrategy } from "../budgetMath";

const props = defineProps<{
  debts: Debt[];
  budgetSurplus: number;
}>();

const emit = defineEmits<{ reload: [] }>();

const toast = useToast();
const strategy = ref<PayoffStrategy>("avalanche");
const extraPayment = ref<number | null>(0);
const showSchedule = ref(false);

const debtTypeOptions = [
  { label: "Credit Card", value: "credit_card" },
  { label: "Line of Credit", value: "loc" },
  { label: "Other", value: "other" },
];

const showDebtDialog = ref(false);
const savingDebt = ref(false);
const showDeleteDebtDialog = ref(false);
const deletingDebt = ref(false);
const debtToDelete = ref<Debt | null>(null);
const editingDebt = ref({
  id: null as number | null,
  name: "",
  debt_type: "credit_card" as "credit_card" | "loc" | "other",
  balance: null as number | null,
  interest_rate_pct: null as number | null,
  minimum_payment: null as number | null,
  credit_limit: null as number | null,
  notes: "",
  is_active: true,
});

const totalDebt = computed(() => props.debts.reduce((sum, d) => sum + d.balance, 0));
const totalMinPayment = computed(() => props.debts.reduce((sum, d) => sum + d.minimum_payment, 0));
const plan = computed(() =>
  buildDebtPayoffPlan(props.debts, strategy.value, extraPayment.value ?? 0),
);

function payoffMonths(id: number): number | null {
  return plan.value.entries.find((e) => e.debtId === id)?.months ?? null;
}

function payoffInterest(id: number): number | null {
  return plan.value.entries.find((e) => e.debtId === id)?.interest ?? null;
}

function debtTypeLabel(type: string): string {
  return (
    ({ credit_card: "Credit Card", loc: "Line of Credit", other: "Other" } as Record<string, string>)[
      type
    ] ?? type
  );
}

function openDebtDialog(d: Debt | null) {
  editingDebt.value = d
    ? {
        id: d.id,
        name: d.name,
        debt_type: d.debt_type,
        balance: d.balance,
        interest_rate_pct: +(d.interest_rate * 100).toFixed(4),
        minimum_payment: d.minimum_payment,
        credit_limit: d.credit_limit,
        notes: d.notes ?? "",
        is_active: d.is_active,
      }
    : {
        id: null,
        name: "",
        debt_type: "credit_card",
        balance: null,
        interest_rate_pct: null,
        minimum_payment: null,
        credit_limit: null,
        notes: "",
        is_active: true,
      };
  showDebtDialog.value = true;
}

async function saveDebt() {
  if (!editingDebt.value.name.trim()) {
    toast.add({ severity: "warn", summary: "Name required", detail: "Enter an account name.", life: 3000 });
    return;
  }
  if (
    editingDebt.value.balance == null ||
    editingDebt.value.interest_rate_pct == null ||
    editingDebt.value.minimum_payment == null
  ) {
    toast.add({
      severity: "warn",
      summary: "Missing details",
      detail: "Balance, APR, and minimum payment are required.",
      life: 3000,
    });
    return;
  }

  savingDebt.value = true;
  try {
    const payload = {
      name: editingDebt.value.name.trim(),
      debt_type: editingDebt.value.debt_type,
      balance: editingDebt.value.balance,
      interest_rate: editingDebt.value.interest_rate_pct / 100,
      minimum_payment: editingDebt.value.minimum_payment,
      credit_limit: editingDebt.value.credit_limit,
      notes: editingDebt.value.notes.trim() || null,
      is_active: editingDebt.value.is_active,
    };
    if (editingDebt.value.id) {
      await debtApi.update(editingDebt.value.id, payload);
    } else {
      await debtApi.create(payload);
    }
    toast.add({ severity: "success", summary: "Saved", detail: "Debt saved.", life: 2500 });
    showDebtDialog.value = false;
    emit("reload");
  } catch (err: unknown) {
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Could not save debt.";
    toast.add({ severity: "error", summary: "Save failed", detail: msg, life: 4000 });
  } finally {
    savingDebt.value = false;
  }
}

function askDeleteDebt(d: Debt) {
  debtToDelete.value = d;
  showDeleteDebtDialog.value = true;
}

async function executeDeleteDebt() {
  if (!debtToDelete.value) return;
  deletingDebt.value = true;
  try {
    await debtApi.delete(debtToDelete.value.id);
    toast.add({ severity: "success", summary: "Deleted", detail: "Debt removed.", life: 2500 });
    showDeleteDebtDialog.value = false;
    debtToDelete.value = null;
    emit("reload");
  } catch {
    toast.add({ severity: "error", summary: "Delete failed", detail: "Could not delete debt.", life: 3000 });
  } finally {
    deletingDebt.value = false;
  }
}

function fmt(value: number): string {
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" }).format(value);
}

function fmtCompact(value: number): string {
  if (Math.abs(value) >= 1000) return `$${(value / 1000).toFixed(1)}k`;
  return `$${value.toFixed(0)}`;
}
</script>

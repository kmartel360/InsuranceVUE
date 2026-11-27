<template>
  <Dialog
    :visible="visible"
    :header="budget ? `${budget.category} · ${budget.year} Monthly Plan` : 'Monthly Plan'"
    :style="{ width: '680px', maxWidth: '96vw' }"
    modal
    @update:visible="emit('update:visible', $event)"
  >
    <div v-if="budget" class="space-y-4 pt-1">
      <div class="flex flex-wrap items-center justify-between gap-2 text-xs text-surface-500">
        <span>
          Edit budgeted or actual amounts for any month. Use <strong>Rollover</strong> to copy a
          budget amount through December.
        </span>
        <span class="font-semibold text-surface-800 tabular-nums">
          Annual Plan: {{ fmt(annualPlanned) }}
        </span>
      </div>

      <div class="rounded-[2px] border border-surface-200 overflow-hidden">
        <div
          class="hidden sm:grid grid-cols-12 bg-surface-50 border-b border-surface-200 px-3 py-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
        >
          <div class="col-span-2">Month</div>
          <div class="col-span-4">Budget ($)</div>
          <div class="col-span-4">Actual ($)</div>
          <div class="col-span-2 text-right">Rollover</div>
        </div>
        <div class="divide-y divide-surface-100 max-h-[55vh] overflow-y-auto">
          <div
            v-for="row in rows"
            :key="row.month"
            class="grid grid-cols-12 items-center gap-2 px-3 py-2.5 sm:py-2 text-sm"
            :class="row.month === highlightMonth ? 'bg-primary/5' : 'bg-surface-0'"
          >
            <div class="col-span-8 sm:col-span-2 sm:order-1 font-semibold text-surface-800">
              {{ MONTH_SHORT[row.month - 1] }}
            </div>
            <div class="col-span-4 sm:col-span-2 sm:order-4 flex justify-end">
              <Button
                v-if="row.month < 12"
                icon="pi pi-arrow-down"
                size="small"
                text
                severity="secondary"
                class="h-7! w-7!"
                :aria-label="`Apply ${MONTH_SHORT[row.month - 1]} budget through December`"
                :loading="savingMonth === row.month"
                v-tooltip.left="`Apply ${MONTH_SHORT[row.month - 1]} budget to ${MONTH_SHORT[row.month - 1]}–Dec`"
                @click="saveBudgetRow(row, true)"
              />
            </div>
            <div class="col-span-6 sm:col-span-4 sm:order-2">
              <span
                class="sm:hidden block text-[10px] font-semibold uppercase tracking-wider text-surface-500 mb-0.5"
              >
                Budget ($)
              </span>
              <InputNumber
                v-model="row.amount"
                prefix="$"
                :min="0"
                :min-fraction-digits="2"
                :max-fraction-digits="2"
                size="small"
                fluid
                :disabled="savingMonth === row.month"
                @blur="saveBudgetRow(row, false)"
              />
            </div>
            <div class="col-span-6 sm:col-span-4 sm:order-3">
              <span
                class="sm:hidden block text-[10px] font-semibold uppercase tracking-wider text-surface-500 mb-0.5"
              >
                Actual ($)
              </span>
              <span
                v-if="isLiveCommission"
                class="text-xs font-semibold text-emerald-700 tabular-nums px-2"
              >
                {{
                  liveCommissionFor(row.month) !== null
                    ? `${fmt(liveCommissionFor(row.month)!)} (live)`
                    : "—"
                }}
              </span>
              <InputNumber
                v-else
                v-model="row.actual_amount"
                prefix="$"
                :min="0"
                :min-fraction-digits="2"
                :max-fraction-digits="2"
                placeholder="Not logged"
                size="small"
                fluid
                :disabled="savingActualMonth === row.month"
                @blur="saveActualRow(row)"
              />
            </div>
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <Button label="Done" @click="emit('update:visible', false)" />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useToast } from "primevue/usetoast";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputNumber from "primevue/inputnumber";
import { budgetApi, type Budget } from "@/services/budgetApi";
import type { RewriteEarningsMonthly } from "@/services/policyRewriteAnalyticsApi";
import {
  MONTH_SHORT,
  commissionForMonth,
  isCommissionBudgetRow,
  monthActualAmount,
  monthBudgetAmount,
} from "../budgetMath";

interface EditableMonthRow {
  month: number;
  amount: number;
  originalAmount: number;
  actual_amount: number | null;
  originalActual: number | null;
}

const props = defineProps<{
  visible: boolean;
  budget: Budget | null;
  highlightMonth: number;
  earningsMonthly: RewriteEarningsMonthly[];
}>();

const emit = defineEmits<{
  "update:visible": [value: boolean];
  updated: [budget: Budget];
}>();

const toast = useToast();
const rows = ref<EditableMonthRow[]>([]);
const savingMonth = ref<number | null>(null);
const savingActualMonth = ref<number | null>(null);

const isLiveCommission = computed(() =>
  props.budget ? isCommissionBudgetRow(props.budget) : false,
);

const annualPlanned = computed(() =>
  rows.value.reduce((sum, r) => sum + Number(r.amount ?? 0), 0),
);

function liveCommissionFor(month: number): number | null {
  if (!props.budget) return null;
  return commissionForMonth(props.earningsMonthly, props.budget.year, month);
}

function syncRows(budget: Budget | null) {
  if (!budget) {
    rows.value = [];
    return;
  }
  rows.value = Array.from({ length: 12 }, (_, idx) => {
    const m = idx + 1;
    const amount = monthBudgetAmount(budget, m);
    const actual = monthActualAmount(budget, m);
    return {
      month: m,
      amount,
      originalAmount: amount,
      actual_amount: actual,
      originalActual: actual,
    };
  });
}

watch(
  () => [props.visible, props.budget] as const,
  ([visible, budget]) => {
    if (visible) syncRows(budget);
  },
  { immediate: true },
);

function extractBudget(raw: unknown): Budget {
  const r = raw as { data?: Budget };
  return r?.data ?? (raw as Budget);
}

async function saveBudgetRow(row: EditableMonthRow, rollover: boolean) {
  if (!props.budget) return;
  const nextAmount = Number(row.amount ?? 0);
  if (!rollover && nextAmount === row.originalAmount) return;

  savingMonth.value = row.month;
  try {
    const res = await budgetApi.updateMonth(
      props.budget.id,
      row.month,
      { amount: nextAmount },
      rollover,
    );
    const updated = extractBudget(res.data);
    syncRows(updated);
    emit("updated", updated);
    if (rollover) {
      toast.add({
        severity: "success",
        summary: "Rollover applied",
        detail: `${MONTH_SHORT[row.month - 1]}–Dec set to ${fmt(nextAmount)}.`,
        life: 2500,
      });
    }
  } catch {
    row.amount = row.originalAmount;
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: "Could not update monthly budget.",
      life: 3000,
    });
  } finally {
    savingMonth.value = null;
  }
}

async function saveActualRow(row: EditableMonthRow) {
  if (!props.budget) return;
  const nextActual =
    row.actual_amount === null || row.actual_amount === undefined
      ? null
      : Number(row.actual_amount);
  if (nextActual === row.originalActual) return;

  savingActualMonth.value = row.month;
  try {
    const res = await budgetApi.updateActual(props.budget.id, row.month, nextActual);
    const updated = extractBudget(res.data);
    syncRows(updated);
    emit("updated", updated);
  } catch {
    row.actual_amount = row.originalActual;
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: "Could not update actual amount.",
      life: 3000,
    });
  } finally {
    savingActualMonth.value = null;
  }
}

function fmt(value: number): string {
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" }).format(value);
}
</script>

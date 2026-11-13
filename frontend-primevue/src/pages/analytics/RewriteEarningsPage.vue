<template>
  <div class="space-y-5">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Rewrite Earnings</h2>
        <p v-if="data" class="text-sm text-surface-500 m-0 mt-0.5">
          Expected payments Jan–Dec {{ data.fiscal_year }} &mdash; statements Dec
          {{ data.fiscal_year - 1 }} to Nov {{ data.fiscal_year }}
        </p>
      </div>
      <Select
        v-model="selectedYear"
        :options="fiscalYears"
        option-label="label"
        option-value="value"
        style="width: 180px"
        @change="load"
      />
    </div>

    <!-- Loading / error -->
    <div v-if="loading" class="grid grid-cols-4 gap-4">
      <Skeleton v-for="i in 4" :key="i" height="6rem" class="rounded-xl" />
    </div>
    <div v-else-if="error" class="flex flex-col items-center gap-3 py-16 text-surface-400">
      <i class="pi pi-exclamation-circle text-4xl text-red-400" />
      <p class="m-0 text-sm">{{ error }}</p>
      <Button label="Retry" size="small" severity="secondary" @click="load" />
    </div>

    <template v-else-if="data">
      <p class="text-sm text-surface-500 m-0">
        Confirmed rewrite transactions plus manual payment-month adjustments. Pending transactions
        and legacy earnings are excluded. Insurer and line-of-business breakdowns show transaction
        commission only.
      </p>
      <!-- ── YTD Comparison ──────────────────────────────────────────── -->
      <Card v-if="ytdComparison">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">{{
            selectedYear === currentYear ? "YTD Comparison" : "Full Year Comparison"
          }}</span>
          <span class="text-xs text-surface-400 font-normal ml-2">
            {{ ytdComparison.periodLabel }} — FY {{ selectedYear }} vs FY {{ selectedYear - 1 }} ({{
              ytdComparison.monthCount
            }}
            month{{ ytdComparison.monthCount !== 1 ? "s" : "" }})
          </span>
        </template>
        <template #content>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <!-- New Business -->
            <div class="bg-surface-50 rounded-lg p-3">
              <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">New Business</p>
              <p class="text-xl font-bold text-emerald-600 m-0">
                {{ fmt(ytdComparison.curr.new_business) }}
              </p>
              <p
                class="text-xs m-0 mt-1"
                :class="
                  deltaClass(ytdComparison.curr.new_business, ytdComparison.prev.new_business)
                "
              >
                {{ fmtDelta(ytdComparison.curr.new_business, ytdComparison.prev.new_business) }}
              </p>
              <p class="text-xs text-surface-400 m-0 mt-0.5">
                prior: {{ fmt(ytdComparison.prev.new_business) }}
              </p>
            </div>
            <!-- Renewals -->
            <div class="bg-surface-50 rounded-lg p-3">
              <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Renewals</p>
              <p class="text-xl font-bold text-blue-600 m-0">
                {{ fmt(ytdComparison.curr.renewal) }}
              </p>
              <p
                class="text-xs m-0 mt-1"
                :class="deltaClass(ytdComparison.curr.renewal, ytdComparison.prev.renewal)"
              >
                {{ fmtDelta(ytdComparison.curr.renewal, ytdComparison.prev.renewal) }}
              </p>
              <p class="text-xs text-surface-400 m-0 mt-0.5">
                prior: {{ fmt(ytdComparison.prev.renewal) }}
              </p>
            </div>
            <!-- Total Commission -->
            <div class="bg-surface-50 rounded-lg p-3">
              <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                Total Commission
              </p>
              <p class="text-2xl font-bold text-primary m-0">{{ fmt(ytdComparison.curr.total) }}</p>
              <p
                class="text-xs font-semibold m-0 mt-1"
                :class="deltaClass(ytdComparison.curr.total, ytdComparison.prev.total)"
              >
                {{ fmtDelta(ytdComparison.curr.total, ytdComparison.prev.total) }}
              </p>
              <p class="text-xs text-surface-400 m-0 mt-0.5">
                prior: {{ fmt(ytdComparison.prev.total) }}
              </p>
              <p class="text-sm text-surface-500 m-0 mt-1">
                Includes adjustments:
                {{
                  fmt(
                    ytdComparison.curr.total -
                      ytdComparison.curr.new_business -
                      ytdComparison.curr.renewal,
                  )
                }}
                (prior:
                {{
                  fmt(
                    ytdComparison.prev.total -
                      ytdComparison.prev.new_business -
                      ytdComparison.prev.renewal,
                  )
                }})
              </p>
            </div>
          </div>
        </template>
      </Card>

      <!-- ── Monthly bar + LOB horizontal ───────────────────────── -->
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card class="lg:col-span-2">
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Monthly Earnings</span
            >
          </template>
          <template #content>
            <ApexChart
              type="bar"
              height="260"
              :options="monthlyChartOptions"
              :series="monthlySeries"
            />
            <p class="text-sm text-surface-500 m-0">
              Confirmed transaction commission plus manual adjustments. Adjustments are not assigned
              to a policy, insurer, or line of business.
            </p>
          </template>
        </Card>
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >By Line of Business</span
            >
          </template>
          <template #content>
            <ApexChart type="bar" height="260" :options="lobChartOptions" :series="lobSeries" />
          </template>
        </Card>
      </div>

      <!-- ── Year-over-year line chart ───────────────────────────── -->
      <Card v-if="yoyData">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Year-over-Year Comparison</span
          >
          <span class="text-xs text-surface-400 font-normal ml-2">
            FY {{ selectedYear }} vs FY {{ selectedYear - 1 }} &mdash;
            {{ ytdComparison?.periodLabel }} expected payments
          </span>
        </template>
        <template #content>
          <ApexChart type="line" height="220" :options="yoyChartOptions" :series="yoySeries" />
        </template>
      </Card>

      <!-- ── Monthly breakdown table ────────────────────────────── -->
      <Card>
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Monthly Breakdown</span
          >
          <span class="text-xs text-surface-400 font-normal ml-2"
            >(click a row to view transactions)</span
          >
        </template>
        <template #content>
          <DataTable
            :value="data.monthly"
            size="small"
            striped-rows
            sort-field="month"
            :sort-order="-1"
            row-hover
            class="cursor-pointer"
            @row-click="onMonthRowClick"
          >
            <template #empty>No monthly data for this fiscal year.</template>
            <Column field="month" header="Month" sortable style="width: 130px">
              <template #body="{ data: row }: { data: EarningsMonthly }">
                <span class="text-sm font-semibold text-surface-900">{{
                  fmtMonth(row.month)
                }}</span>
              </template>
            </Column>
            <Column field="new_business" header="New Business" sortable style="width: 150px">
              <template #body="{ data: row }: { data: EarningsMonthly }">
                <span class="text-sm font-semibold text-emerald-700">{{
                  fmt(row.new_business)
                }}</span>
              </template>
            </Column>
            <Column field="renewal" header="Renewals" sortable style="width: 150px">
              <template #body="{ data: row }: { data: EarningsMonthly }">
                <span class="text-sm font-semibold text-sky-700">{{ fmt(row.renewal) }}</span>
              </template>
            </Column>
            <Column field="adjustment" header="Adjustment" sortable style="width: 150px">
              <template #body="{ data: row }: { data: EarningsMonthly }">
                <span
                  v-if="row.adjustment !== 0"
                  :class="[
                    'text-sm font-semibold',
                    row.adjustment > 0 ? 'text-violet-700' : 'text-red-600',
                  ]"
                  >{{ fmt(row.adjustment) }}</span
                >
                <span v-else class="text-surface-300">—</span>
              </template>
            </Column>
            <Column field="total" header="Total" sortable style="width: 140px">
              <template #body="{ data: row }: { data: EarningsMonthly }">
                <span class="text-sm font-semibold text-surface-900">{{ fmt(row.total) }}</span>
              </template>
            </Column>
            <Column field="policy_count" header="Transactions" sortable style="width: 120px">
              <template #body="{ data: row }: { data: EarningsMonthly }">
                <span class="text-sm text-surface-700">{{ row.policy_count }}</span>
              </template>
            </Column>
            <Column header="" style="width: 70px">
              <template #body="{ data: row }: { data: EarningsMonthly }">
                <div class="flex items-center gap-1" @click.stop>
                  <Button
                    icon="pi pi-sliders-h"
                    text
                    rounded
                    size="small"
                    severity="secondary"
                    v-tooltip.top="'Edit adjustment'"
                    :aria-label="`Edit adjustment for ${fmtMonth(row.month)}`"
                    @click="openAdjDialog(row)"
                  />
                  <i class="pi pi-chevron-right text-surface-400 text-xs" />
                </div>
              </template>
            </Column>
          </DataTable>
        </template>
      </Card>

      <!-- ── Adjustment edit dialog ─────────────────────────────── -->
      <Dialog
        v-model:visible="adjDialog.visible"
        :header="`Adjustment — ${adjDialog.month ? fmtMonth(adjDialog.month) : ''}`"
        :style="{ width: '440px' }"
        modal
      >
        <div class="flex flex-col gap-4">
          <p class="text-sm text-surface-700 m-0">
            Enter a one-time dollar adjustment to reconcile this month's earnings with the
            accounting statement. Use a negative value to deduct.
          </p>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Amount ($)</label
            >
            <InputNumber
              v-model="adjDialog.amount"
              mode="decimal"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              class="w-full"
              placeholder="0.00"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Description / note</label
            >
            <Textarea
              v-model="adjDialog.description"
              rows="2"
              class="w-full"
              placeholder="e.g. Orphaned transactions from prior years processed by accounting"
              auto-resize
            />
          </div>
        </div>
        <template #footer>
          <div class="flex justify-between w-full">
            <Button
              v-if="adjDialog.existingId"
              label="Remove adjustment"
              icon="pi pi-trash"
              severity="danger"
              text
              :loading="adjDialog.saving"
              @click="deleteAdj"
            />
            <div v-else />
            <div class="flex gap-2">
              <Button label="Cancel" severity="secondary" @click="adjDialog.visible = false" />
              <Button
                label="Save"
                icon="pi pi-check"
                :loading="adjDialog.saving"
                @click="saveAdj"
              />
            </div>
          </div>
        </template>
      </Dialog>

      <!-- ── Company breakdown table ────────────────────────────── -->
      <Card>
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >By Company</span
          >
        </template>
        <template #content>
          <DataTable
            :value="data.by_company"
            size="small"
            striped-rows
            sort-field="total"
            :sort-order="-1"
          >
            <template #empty>No company data.</template>
            <Column field="name" header="Company" sortable>
              <template #body="{ data: row }: { data: EarningsBreakdown }">
                <span class="text-sm font-semibold text-surface-900">{{ row.name }}</span>
              </template>
            </Column>
            <Column field="new_business" header="New Business" sortable style="width: 150px">
              <template #body="{ data: row }: { data: EarningsBreakdown }">
                <span class="text-sm font-semibold text-emerald-700">{{
                  fmt(row.new_business)
                }}</span>
              </template>
            </Column>
            <Column field="renewal" header="Renewals" sortable style="width: 150px">
              <template #body="{ data: row }: { data: EarningsBreakdown }">
                <span class="text-sm font-semibold text-sky-700">{{ fmt(row.renewal) }}</span>
              </template>
            </Column>
            <Column field="total" header="Total" sortable style="width: 140px">
              <template #body="{ data: row }: { data: EarningsBreakdown }">
                <span class="text-sm font-semibold text-surface-900">{{ fmt(row.total) }}</span>
              </template>
            </Column>
            <Column field="count" header="Transactions" sortable style="width: 120px">
              <template #body="{ data: row }: { data: EarningsBreakdown }">
                <span class="text-sm text-surface-700">{{ row.count }}</span>
              </template>
            </Column>
            <Column header="% of Total" style="width: 110px">
              <template #body="{ data: row }: { data: EarningsBreakdown }">
                <span class="text-sm text-surface-500">{{
                  pct(row.total, data.summary.total)
                }}</span>
              </template>
            </Column>
          </DataTable>
        </template>
      </Card>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, reactive } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Card from "primevue/card";
import Select from "primevue/select";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Skeleton from "primevue/skeleton";
import Dialog from "primevue/dialog";
import InputNumber from "primevue/inputnumber";
import Textarea from "primevue/textarea";
import { useToast } from "primevue/usetoast";
import type { DataTableRowClickEvent } from "primevue/datatable";
import ApexChart from "vue3-apexcharts";
import type { ApexOptions } from "apexcharts";
import {
  policyRewriteAnalyticsApi,
  type RewriteEarningsResponse as EarningsResponse,
  type RewriteEarningsMonthly as EarningsMonthly,
  type RewriteEarningsBreakdown as EarningsBreakdown,
  type RewriteEarningsAdjustment as EarningsAdjustment,
} from "@/services/policyRewriteAnalyticsApi";

// ─── Fiscal year selector ────────────────────────────────────────────────────

const currentYear = new Date().getFullYear();
const latestYear = new Date().getMonth() === 11 ? currentYear + 1 : currentYear;

const fiscalYears = Array.from({ length: 8 }, (_, i) => {
  const y = latestYear - i;
  return { label: `FY ${y} (Dec ${y - 1}–Nov ${y})`, value: y };
});

const selectedYear = ref(currentYear);

// ─── Data ────────────────────────────────────────────────────────────────────

const data = ref<EarningsResponse | null>(null);
const dataPrevYear = ref<EarningsResponse | null>(null);
const loading = ref(false);
const error = ref<string | null>(null);

async function load() {
  loading.value = true;
  error.value = null;
  try {
    const [curr, prev] = await Promise.all([
      policyRewriteAnalyticsApi.getEarnings(selectedYear.value),
      policyRewriteAnalyticsApi.getEarnings(selectedYear.value - 1),
    ]);
    data.value = curr;
    dataPrevYear.value = prev;
    await loadAdjustments();
  } catch {
    error.value = "Failed to load earnings data.";
  } finally {
    loading.value = false;
  }
}

onMounted(load);

const toast = useToast();

// ─── Adjustment dialog ────────────────────────────────────────────────────────

// Build a map from the monthly data: payment_month → existing adjustment id
// (the backend already merges adjustments into monthly rows, so we need a separate
//  fetch to get the adjustment IDs for edit/delete)
const adjMap = ref<Record<string, EarningsAdjustment>>({});

async function loadAdjustments() {
  try {
    const adjs = await policyRewriteAnalyticsApi.getAdjustments(selectedYear.value);
    const m: Record<string, EarningsAdjustment> = {};
    for (const a of adjs) m[a.payment_month] = a;
    adjMap.value = m;
  } catch {
    // non-fatal
  }
}

const adjDialog = reactive({
  visible: false,
  month: "" as string,
  amount: null as number | null,
  description: "" as string,
  existingId: null as number | null,
  saving: false,
});

function openAdjDialog(row: EarningsMonthly) {
  const existing = adjMap.value[row.month];
  adjDialog.month = row.month;
  adjDialog.amount = existing ? existing.amount : row.adjustment !== 0 ? row.adjustment : null;
  adjDialog.description = existing?.description ?? "";
  adjDialog.existingId = existing?.id ?? null;
  adjDialog.saving = false;
  adjDialog.visible = true;
}

async function saveAdj() {
  if (adjDialog.amount === null) {
    toast.add({ severity: "warn", summary: "Amount required", life: 3000 });
    return;
  }
  adjDialog.saving = true;
  try {
    await policyRewriteAnalyticsApi.saveAdjustment(
      adjDialog.month,
      adjDialog.amount,
      adjDialog.description,
      adjDialog.existingId ?? undefined,
    );
    adjDialog.visible = false;
    toast.add({ severity: "success", summary: "Adjustment saved", life: 3000 });
    await load();
  } catch {
    toast.add({ severity: "error", summary: "Failed to save adjustment", life: 4000 });
  } finally {
    adjDialog.saving = false;
  }
}

async function deleteAdj() {
  if (!adjDialog.existingId) return;
  adjDialog.saving = true;
  try {
    await policyRewriteAnalyticsApi.deleteAdjustment(adjDialog.existingId);
    adjDialog.visible = false;
    toast.add({ severity: "success", summary: "Adjustment removed", life: 3000 });
    await load();
  } catch {
    toast.add({ severity: "error", summary: "Failed to remove adjustment", life: 4000 });
  } finally {
    adjDialog.saving = false;
  }
}

// ─── Monthly stacked bar ──────────────────────────────────────────────────────

const monthlySeries = computed(() => {
  if (!data.value?.monthly) return [];
  const sorted = [...data.value.monthly].sort((a, b) => a.month.localeCompare(b.month));
  return [
    { name: "New Business", data: sorted.map((m) => +m.new_business.toFixed(2)) },
    { name: "Renewal", data: sorted.map((m) => +m.renewal.toFixed(2)) },
    { name: "Adjustments", data: sorted.map((m) => +m.adjustment.toFixed(2)) },
  ];
});

const monthlyChartOptions = computed<ApexOptions>(() => {
  const sorted = data.value?.monthly
    ? [...data.value.monthly].sort((a, b) => a.month.localeCompare(b.month))
    : [];
  return {
    chart: {
      type: "bar",
      stacked: true,
      toolbar: { show: false },
      fontFamily: "Inter, sans-serif",
    },
    plotOptions: { bar: { columnWidth: "60%", borderRadius: 3 } },
    colors: ["#10b981", "#0369a1", "#7c3aed"],
    xaxis: {
      categories: sorted.map((m) => fmtMonthShort(m.month)),
      labels: { style: { fontSize: "11px" } },
    },
    yaxis: {
      labels: {
        formatter: (v: number) => `$${(v / 1000).toFixed(0)}k`,
        style: { fontSize: "11px" },
      },
    },
    tooltip: {
      shared: true,
      intersect: false,
      custom: ({
        series,
        dataPointIndex,
        w,
      }: {
        series: number[][];
        dataPointIndex: number;
        w: Record<string, any>;
      }) => {
        const nb = series[0]?.[dataPointIndex] ?? 0;
        const ren = series[1]?.[dataPointIndex] ?? 0;
        const adjustment = series[2]?.[dataPointIndex] ?? 0;
        const total = nb + ren + adjustment;
        const label = w.globals.labels[dataPointIndex] ?? "";
        return `<div style="padding:8px 12px;font-size:12px;font-family:Inter,sans-serif;min-width:180px">
          <div style="font-weight:600;margin-bottom:6px;color:#374151">${label}</div>
          <div style="display:flex;justify-content:space-between;gap:16px;color:#10b981">
            <span>New Business</span><span style="font-weight:600">${fmt(nb)}</span>
          </div>
          <div style="display:flex;justify-content:space-between;gap:16px;color:#0284c7;margin-top:4px">
            <span>Renewal</span><span style="font-weight:600">${fmt(ren)}</span>
          </div>
          <div style="display:flex;justify-content:space-between;gap:16px;color:#7c3aed;margin-top:4px">
            <span>Adjustments</span><span style="font-weight:600">${fmt(adjustment)}</span>
          </div>
          <div style="display:flex;justify-content:space-between;gap:16px;border-top:1px solid #e5e7eb;margin-top:6px;padding-top:5px;font-weight:700;color:#111827">
            <span>Total</span><span>${fmt(total)}</span>
          </div>
        </div>`;
      },
    },
    legend: { position: "top", fontSize: "12px" },
    grid: { borderColor: "#f0f0f0" },
    dataLabels: { enabled: false },
  };
});

// ─── LOB horizontal bar ───────────────────────────────────────────────────────

const lobSeries = computed(() => {
  if (!data.value?.by_line_of_business) return [];
  const sorted = [...data.value.by_line_of_business].sort((a, b) => b.total - a.total).slice(0, 8);
  return [{ name: "Commission", data: sorted.map((l) => +l.total.toFixed(2)) }];
});

const lobChartOptions = computed<ApexOptions>(() => {
  const sorted = data.value?.by_line_of_business
    ? [...data.value.by_line_of_business].sort((a, b) => b.total - a.total).slice(0, 8)
    : [];
  return {
    chart: { type: "bar", toolbar: { show: false }, fontFamily: "Inter, sans-serif" },
    plotOptions: { bar: { horizontal: true, borderRadius: 3, barHeight: "60%" } },
    colors: ["#687A8F"],
    // xaxis.categories drives the left-side labels in a horizontal bar chart;
    // xaxis.labels.formatter formats the bottom numeric axis (receives number values)
    xaxis: {
      categories: sorted.map((l) => l.name),
      labels: {
        formatter: (v: string) => `$${(Number(v) / 1000).toFixed(0)}k`,
        style: { fontSize: "11px" },
      },
    },
    yaxis: {
      labels: {
        style: { fontSize: "11px" },
        maxWidth: 160,
      },
    },
    tooltip: { y: { formatter: (v: number) => fmt(v) } },
    grid: { borderColor: "#f0f0f0" },
    dataLabels: { enabled: false },
    legend: { show: false },
  };
});

// ─── Year-over-year line chart ────────────────────────────────────────────────

const comparisonMonths = computed(() => {
  if (!data.value || !dataPrevYear.value) return [];
  const today = new Date();
  const monthCount =
    selectedYear.value < today.getFullYear()
      ? 12
      : selectedYear.value === today.getFullYear()
        ? today.getMonth() + 1
        : 0;
  const currMap = new Map(data.value.monthly.map((m) => [m.month, m]));
  const prevMap = new Map(dataPrevYear.value.monthly.map((m) => [m.month, m]));
  return Array.from({ length: monthCount }, (_, i) => {
    const month = `${selectedYear.value}-${String(i + 1).padStart(2, "0")}`;
    const prevMonth = `${selectedYear.value - 1}-${String(i + 1).padStart(2, "0")}`;
    return { month, curr: currMap.get(month), prev: prevMap.get(prevMonth) };
  });
});

const yoyData = computed(() => {
  if (!comparisonMonths.value.length) return null;
  return {
    labels: comparisonMonths.value.map((m) => fmtMonthShort(m.month)),
    currData: comparisonMonths.value.map((m) => +(m.curr?.total ?? 0).toFixed(2)),
    prevData: comparisonMonths.value.map((m) => +(m.prev?.total ?? 0).toFixed(2)),
  };
});

// ─── YTD comparison summary ───────────────────────────────────────────────────

const ytdComparison = computed(() => {
  const months = comparisonMonths.value;
  if (!months.length) return null;
  const isCurrentFY = selectedYear.value === currentYear;

  const zero = { new_business: 0, renewal: 0, total: 0, count: 0 };
  const sum = (side: "curr" | "prev") =>
    months.reduce(
      (acc, entry) => ({
        new_business: acc.new_business + (entry[side]?.new_business ?? 0),
        renewal: acc.renewal + (entry[side]?.renewal ?? 0),
        total: acc.total + (entry[side]?.total ?? 0),
        count: acc.count + (entry[side]?.policy_count ?? 0),
      }),
      { ...zero },
    );
  const curr = sum("curr");
  const prev = sum("prev");
  const last = months[months.length - 1]!;
  const periodLabel = isCurrentFY
    ? `${months.length === 1 ? "Jan" : `Jan–${fmtMonthShort(last.month)}`} ${selectedYear.value}`
    : "Full Year";

  return { curr, prev, periodLabel, isCurrentFY, monthCount: months.length };
});

const yoySeries = computed(() => {
  if (!yoyData.value) return [];
  return [
    { name: `FY ${selectedYear.value}`, data: yoyData.value.currData },
    { name: `FY ${selectedYear.value - 1}`, data: yoyData.value.prevData },
  ];
});

const yoyChartOptions = computed<ApexOptions>(() => ({
  chart: { type: "line", toolbar: { show: false }, fontFamily: "Inter, sans-serif" },
  stroke: { width: [3, 2], curve: "smooth", dashArray: [0, 6] },
  colors: ["#687A8F", "#909EAE"],
  markers: { size: [4, 3] },
  xaxis: {
    categories: yoyData.value?.labels ?? [],
    labels: { style: { fontSize: "11px" } },
  },
  yaxis: {
    labels: {
      formatter: (v: number) => `$${(v / 1000).toFixed(0)}k`,
      style: { fontSize: "11px" },
    },
  },
  tooltip: {
    shared: true,
    intersect: false,
    y: { formatter: (v: number) => fmt(v) },
  },
  legend: { position: "top", fontSize: "12px" },
  grid: { borderColor: "#f0f0f0" },
}));

// ─── Month row navigation ─────────────────────────────────────────────────────

const router = useRouter();

function onMonthRowClick(e: DataTableRowClickEvent) {
  const row = e.data as EarningsMonthly;
  router.push({
    name: "rewrite-earnings-month-detail",
    params: { month: row.month },
    query: { fiscal_year: selectedYear.value },
  });
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function fmt(v: number | null | undefined): string {
  if (v == null) return "—";
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    maximumFractionDigits: 0,
  }).format(v);
}

function fmtDelta(curr: number, prev: number): string {
  if (!prev) return curr > 0 ? "New" : "—";
  const diff = curr - prev;
  const pct = ((diff / prev) * 100).toFixed(0);
  const sign = diff >= 0 ? "+" : "";
  return `${sign}${fmt(diff)} (${sign}${pct}%)`;
}

function deltaClass(curr: number, prev: number): string {
  if (!prev) return "text-surface-400";
  return curr >= prev ? "text-emerald-600" : "text-red-500";
}

function pct(part: number, total: number): string {
  if (!total) return "0%";
  return `${((part / total) * 100).toFixed(1)}%`;
}

function fmtMonth(ym: string): string {
  if (!ym) return "—";
  const [year, month] = ym.split("-").map(Number);
  return new Date(year, month - 1, 1).toLocaleDateString("en-CA", {
    year: "numeric",
    month: "long",
  });
}

function fmtMonthShort(ym: string): string {
  if (!ym) return "";
  const [year, month] = ym.split("-").map(Number);
  return new Date(year, month - 1, 1).toLocaleDateString("en-CA", { month: "short" });
}
</script>

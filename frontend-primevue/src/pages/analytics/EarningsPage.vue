<template>
  <div class="space-y-5">

    <!-- Header -->
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Earnings</h2>
        <p v-if="data" class="text-sm text-surface-500 m-0 mt-0.5">
          Fiscal year {{ data.fiscal_year }} &mdash; Dec {{ data.fiscal_year - 1 }} to Nov {{ data.fiscal_year }}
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

      <!-- ── Summary cards ───────────────────────────────────────── -->
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <template #content>
            <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Total Earnings</p>
            <p class="text-2xl font-bold text-primary m-0">{{ fmt(data.summary.total) }}</p>
            <p class="text-xs text-surface-400 m-0 mt-1">{{ data.summary.policy_count }} transactions</p>
          </template>
        </Card>
        <Card>
          <template #content>
            <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">New Business</p>
            <p class="text-2xl font-bold text-emerald-600 m-0">{{ fmt(data.summary.new_business) }}</p>
            <p class="text-xs text-surface-400 m-0 mt-1">
              {{ pct(data.summary.new_business, data.summary.total) }} of total
            </p>
          </template>
        </Card>
        <Card>
          <template #content>
            <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Renewals</p>
            <p class="text-2xl font-bold text-sky-700 m-0">{{ fmt(data.summary.renewal) }}</p>
            <p class="text-xs text-surface-400 m-0 mt-1">
              {{ pct(data.summary.renewal, data.summary.total) }} of total
            </p>
          </template>
        </Card>
        <Card>
          <template #content>
            <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Avg / Transaction</p>
            <p class="text-2xl font-bold text-surface-700 m-0">{{ fmt(data.summary.avg_per_policy) }}</p>
            <p class="text-xs text-surface-400 m-0 mt-1">per policy event</p>
          </template>
        </Card>
      </div>

      <!-- ── YTD Comparison ──────────────────────────────────────────── -->
      <Card v-if="ytdComparison">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">YTD Comparison</span>
          <span class="text-xs text-surface-400 font-normal ml-2">
            {{ ytdComparison.periodLabel }} — FY {{ selectedYear }} vs FY {{ selectedYear - 1 }}
            ({{ ytdComparison.monthCount }} month{{ ytdComparison.monthCount !== 1 ? 's' : '' }})
          </span>
        </template>
        <template #content>
          <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
            <!-- New Business -->
            <div class="bg-surface-50 rounded-lg p-3">
              <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">New Business</p>
              <p class="text-xl font-bold text-emerald-600 m-0">{{ fmt(ytdComparison.curr.new_business) }}</p>
              <p class="text-xs m-0 mt-1" :class="deltaClass(ytdComparison.curr.new_business, ytdComparison.prev.new_business)">
                {{ fmtDelta(ytdComparison.curr.new_business, ytdComparison.prev.new_business) }}
              </p>
              <p class="text-xs text-surface-400 m-0 mt-0.5">prior: {{ fmt(ytdComparison.prev.new_business) }}</p>
            </div>
            <!-- Renewals -->
            <div class="bg-surface-50 rounded-lg p-3">
              <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Renewals</p>
              <p class="text-xl font-bold text-blue-600 m-0">{{ fmt(ytdComparison.curr.renewal) }}</p>
              <p class="text-xs m-0 mt-1" :class="deltaClass(ytdComparison.curr.renewal, ytdComparison.prev.renewal)">
                {{ fmtDelta(ytdComparison.curr.renewal, ytdComparison.prev.renewal) }}
              </p>
              <p class="text-xs text-surface-400 m-0 mt-0.5">prior: {{ fmt(ytdComparison.prev.renewal) }}</p>
            </div>
            <!-- Total Commission -->
            <div class="bg-surface-50 rounded-lg p-3">
              <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Total Commission</p>
              <p class="text-2xl font-bold text-primary m-0">{{ fmt(ytdComparison.curr.total) }}</p>
              <p class="text-xs font-semibold m-0 mt-1" :class="deltaClass(ytdComparison.curr.total, ytdComparison.prev.total)">
                {{ fmtDelta(ytdComparison.curr.total, ytdComparison.prev.total) }}
              </p>
              <p class="text-xs text-surface-400 m-0 mt-0.5">prior: {{ fmt(ytdComparison.prev.total) }}</p>
            </div>
            <!-- Transactions -->
            <div class="bg-surface-50 rounded-lg p-3">
              <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Transactions</p>
              <p class="text-2xl font-bold text-surface-700 m-0">{{ ytdComparison.curr.count }}</p>
              <p class="text-xs m-0 mt-1" :class="deltaClass(ytdComparison.curr.count, ytdComparison.prev.count)">
                <template v-if="ytdComparison.prev.count">
                  {{ ytdComparison.curr.count >= ytdComparison.prev.count ? '+' : '' }}{{ ytdComparison.curr.count - ytdComparison.prev.count }} vs prior
                </template>
                <template v-else>—</template>
              </p>
              <p class="text-xs text-surface-400 m-0 mt-0.5">prior: {{ ytdComparison.prev.count }}</p>
            </div>
          </div>
        </template>
      </Card>

      <!-- ── Monthly bar + LOB horizontal ───────────────────────── -->
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card class="lg:col-span-2">
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Monthly Earnings</span>
          </template>
          <template #content>
            <ApexChart type="bar" height="260" :options="monthlyChartOptions" :series="monthlySeries" />
          </template>
        </Card>
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">By Line of Business</span>
          </template>
          <template #content>
            <ApexChart type="bar" height="260" :options="lobChartOptions" :series="lobSeries" />
          </template>
        </Card>
      </div>

      <!-- ── Year-over-year line chart ───────────────────────────── -->
      <Card v-if="yoyData">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Year-over-Year Comparison</span>
          <span class="text-xs text-surface-400 font-normal ml-2">
            FY {{ selectedYear }} vs FY {{ selectedYear - 1 }} &mdash; months elapsed in current year
          </span>
        </template>
        <template #content>
          <ApexChart type="line" height="220" :options="yoyChartOptions" :series="yoySeries" />
        </template>
      </Card>

      <!-- ── Monthly breakdown table ────────────────────────────── -->
      <Card>
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Monthly Breakdown</span>
          <span class="text-xs text-surface-400 font-normal ml-2">(click a row to view transactions)</span>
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
                <span class="text-sm font-semibold text-surface-900">{{ fmtMonth(row.month) }}</span>
              </template>
            </Column>
            <Column field="new_business" header="New Business" sortable style="width: 150px">
              <template #body="{ data: row }: { data: EarningsMonthly }">
                <span class="text-sm font-semibold text-emerald-700">{{ fmt(row.new_business) }}</span>
              </template>
            </Column>
            <Column field="renewal" header="Renewals" sortable style="width: 150px">
              <template #body="{ data: row }: { data: EarningsMonthly }">
                <span class="text-sm font-semibold text-sky-700">{{ fmt(row.renewal) }}</span>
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
            <Column header="" style="width: 40px">
              <template #body><i class="pi pi-chevron-right text-surface-400 text-xs" /></template>
            </Column>
          </DataTable>
        </template>
      </Card>

      <!-- ── Company breakdown table ────────────────────────────── -->
      <Card>
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">By Company</span>
        </template>
        <template #content>
          <DataTable :value="data.by_company" size="small" striped-rows sort-field="total" :sort-order="-1">
            <template #empty>No company data.</template>
            <Column field="name" header="Company" sortable>
              <template #body="{ data: row }: { data: EarningsBreakdown }">
                <span class="text-sm font-semibold text-surface-900">{{ row.name }}</span>
              </template>
            </Column>
            <Column field="new_business" header="New Business" sortable style="width: 150px">
              <template #body="{ data: row }: { data: EarningsBreakdown }">
                <span class="text-sm font-semibold text-emerald-700">{{ fmt(row.new_business) }}</span>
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
                <span class="text-sm text-surface-500">{{ pct(row.total, data.summary.total) }}</span>
              </template>
            </Column>
          </DataTable>
        </template>
      </Card>

    </template>

    <!-- ── Month detail drawer ────────────────────────────────── -->
    <Drawer v-model:visible="detailVisible" position="right" style="width: 680px" :header="detailHeader">
      <div v-if="detailLoading" class="space-y-2 pt-2">
        <Skeleton v-for="i in 8" :key="i" height="2.2rem" />
      </div>
      <div v-else-if="detail">
        <div class="grid grid-cols-3 gap-3 mb-4">
          <div class="bg-surface-50 rounded-lg p-3 text-center">
            <p class="text-xs text-surface-400 m-0">Commission</p>
            <p class="text-lg font-bold text-primary m-0">{{ fmt(detailTotals.commission) }}</p>
          </div>
          <div class="bg-surface-50 rounded-lg p-3 text-center">
            <p class="text-xs text-surface-400 m-0">Premium</p>
            <p class="text-lg font-bold m-0">{{ fmt(detailTotals.premium) }}</p>
          </div>
          <div class="bg-surface-50 rounded-lg p-3 text-center">
            <p class="text-xs text-surface-400 m-0">Transactions</p>
            <p class="text-lg font-bold m-0">{{ detail.transactions.length }}</p>
          </div>
        </div>
        <DataTable :value="detail.transactions" size="small" striped-rows paginator :rows="20"
          scroll-height="calc(100vh - 320px)" scrollable>
          <template #empty>No transactions.</template>
          <Column field="policy_number" header="Policy #" style="min-width: 120px">
            <template #body="{ data: tx }: { data: EarningsTransaction }">
              <RouterLink :to="`/clients/${tx.client_customer_code}`"
                class="text-primary hover:underline text-sm font-semibold">{{ tx.policy_number }}</RouterLink>
            </template>
          </Column>
          <Column field="client_name" header="Client" style="min-width: 140px">
            <template #body="{ data: tx }: { data: EarningsTransaction }">
              <RouterLink :to="`/clients/${tx.client_customer_code}`"
                class="text-primary hover:underline text-sm">{{ tx.client_name }}</RouterLink>
            </template>
          </Column>
          <Column field="company_name" header="Company" style="min-width: 100px">
            <template #body="{ data: tx }: { data: EarningsTransaction }">
              <span class="text-sm text-surface-700">{{ tx.company_name }}</span>
            </template>
          </Column>
          <Column field="transaction_type" header="Type" style="width: 60px">
            <template #body="{ data: tx }: { data: EarningsTransaction }">
              <Tag :value="tx.transaction_type" :severity="txSeverity(tx.transaction_type)" class="text-xs" />
            </template>
          </Column>
          <Column field="premium" header="Premium" style="width: 100px">
            <template #body="{ data: tx }: { data: EarningsTransaction }">
              <span class="text-sm font-semibold text-surface-900">{{ fmt(tx.premium) }}</span>
            </template>
          </Column>
          <Column field="commission" header="Commission" style="width: 100px">
            <template #body="{ data: tx }: { data: EarningsTransaction }">
              <span class="text-sm font-semibold text-primary">{{ fmt(tx.commission) }}</span>
            </template>
          </Column>
        </DataTable>
      </div>
    </Drawer>

  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Card from 'primevue/card'
import Select from 'primevue/select'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Skeleton from 'primevue/skeleton'
import Tag from 'primevue/tag'
import Drawer from 'primevue/drawer'
import type { DataTableRowClickEvent } from 'primevue/datatable'
import ApexChart from 'vue3-apexcharts'
import type { ApexOptions } from 'apexcharts'
import {
  analyticsApi,
  type EarningsResponse,
  type EarningsMonthly,
  type EarningsBreakdown,
  type EarningsMonthDetail,
  type EarningsTransaction,
} from '@/services/analyticsApi'

// ─── Fiscal year selector ────────────────────────────────────────────────────

const currentYear = new Date().getMonth() >= 11
  ? new Date().getFullYear() + 1
  : new Date().getFullYear()

const fiscalYears = Array.from({ length: 8 }, (_, i) => {
  const y = currentYear - i
  return { label: `FY ${y} (Dec ${y - 1}–Nov ${y})`, value: y }
})

const selectedYear = ref(currentYear)

// ─── Data ────────────────────────────────────────────────────────────────────

const data = ref<EarningsResponse | null>(null)
const dataPrevYear = ref<EarningsResponse | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)

async function load() {
  loading.value = true
  error.value = null
  try {
    const [curr, prev] = await Promise.all([
      analyticsApi.getEarnings(selectedYear.value),
      analyticsApi.getEarnings(selectedYear.value - 1),
    ])
    data.value = curr
    dataPrevYear.value = prev
  } catch {
    error.value = 'Failed to load earnings data.'
  } finally {
    loading.value = false
  }
}

onMounted(load)

// ─── Monthly stacked bar ──────────────────────────────────────────────────────

const monthlySeries = computed(() => {
  if (!data.value?.monthly) return []
  const sorted = [...data.value.monthly].sort((a, b) => a.month.localeCompare(b.month))
  return [
    { name: 'New Business', data: sorted.map(m => +(m.new_business.toFixed(2))) },
    { name: 'Renewal',      data: sorted.map(m => +(m.renewal.toFixed(2))) },
  ]
})

const monthlyChartOptions = computed<ApexOptions>(() => {
  const sorted = data.value?.monthly
    ? [...data.value.monthly].sort((a, b) => a.month.localeCompare(b.month))
    : []
  return {
    chart: { type: 'bar', stacked: true, toolbar: { show: false }, fontFamily: 'Inter, sans-serif' },
    plotOptions: { bar: { columnWidth: '60%', borderRadius: 3 } },
    colors: ['#10b981', '#0369a1'],
    xaxis: {
      categories: sorted.map(m => fmtMonthShort(m.month)),
      labels: { style: { fontSize: '11px' } },
    },
    yaxis: {
      labels: { formatter: (v: number) => `$${(v / 1000).toFixed(0)}k`, style: { fontSize: '11px' } },
    },
    tooltip: {
      shared: true,
      intersect: false,
      custom: ({ series, dataPointIndex, w }: { series: number[][], dataPointIndex: number, w: Record<string, any> }) => {
        const nb = series[0]?.[dataPointIndex] ?? 0
        const ren = series[1]?.[dataPointIndex] ?? 0
        const total = nb + ren
        const label = w.globals.labels[dataPointIndex] ?? ''
        return `<div style="padding:8px 12px;font-size:12px;font-family:Inter,sans-serif;min-width:180px">
          <div style="font-weight:600;margin-bottom:6px;color:#374151">${label}</div>
          <div style="display:flex;justify-content:space-between;gap:16px;color:#10b981">
            <span>New Business</span><span style="font-weight:600">${fmt(nb)}</span>
          </div>
          <div style="display:flex;justify-content:space-between;gap:16px;color:#0284c7;margin-top:4px">
            <span>Renewal</span><span style="font-weight:600">${fmt(ren)}</span>
          </div>
          <div style="display:flex;justify-content:space-between;gap:16px;border-top:1px solid #e5e7eb;margin-top:6px;padding-top:5px;font-weight:700;color:#111827">
            <span>Total</span><span>${fmt(total)}</span>
          </div>
        </div>`
      },
    },
    legend: { position: 'top', fontSize: '12px' },
    grid: { borderColor: '#f0f0f0' },
    dataLabels: { enabled: false },
  }
})

// ─── LOB horizontal bar ───────────────────────────────────────────────────────

const lobSeries = computed(() => {
  if (!data.value?.by_line_of_business) return []
  const sorted = [...data.value.by_line_of_business].sort((a, b) => b.total - a.total).slice(0, 8)
  return [{ name: 'Commission', data: sorted.map(l => +(l.total.toFixed(2))) }]
})

const lobChartOptions = computed<ApexOptions>(() => {
  const sorted = data.value?.by_line_of_business
    ? [...data.value.by_line_of_business].sort((a, b) => b.total - a.total).slice(0, 8)
    : []
  return {
    chart: { type: 'bar', toolbar: { show: false }, fontFamily: 'Inter, sans-serif' },
    plotOptions: { bar: { horizontal: true, borderRadius: 3, barHeight: '60%' } },
    colors: ['#687A8F'],
    // xaxis.categories drives the left-side labels in a horizontal bar chart;
    // xaxis.labels.formatter formats the bottom numeric axis (receives number values)
    xaxis: {
      categories: sorted.map(l => l.name),
      labels: {
        formatter: (v: string) => `$${(Number(v) / 1000).toFixed(0)}k`,
        style: { fontSize: '11px' },
      },
    },
    yaxis: {
      labels: {
        style: { fontSize: '11px' },
        maxWidth: 160,
      },
    },
    tooltip: { y: { formatter: (v: number) => fmt(v) } },
    grid: { borderColor: '#f0f0f0' },
    dataLabels: { enabled: false },
    legend: { show: false },
  }
})

// ─── Year-over-year line chart ────────────────────────────────────────────────

const yoyData = computed(() => {
  if (!data.value?.monthly?.length || !dataPrevYear.value?.monthly?.length) return null
  const today = new Date()
  const cutoffYM = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}`
  const currMonths = [...data.value.monthly]
    .filter(m => m.month <= cutoffYM)
    .sort((a, b) => a.month.localeCompare(b.month))
  if (!currMonths.length) return null
  const prevMap = new Map<string, EarningsMonthly>(dataPrevYear.value.monthly.map((m: EarningsMonthly) => [m.month, m] as [string, EarningsMonthly]))
  const labels = currMonths.map(m => fmtMonthShort(m.month))
  const currData = currMonths.map(m => +(m.total.toFixed(2)))
  const prevData = currMonths.map(m => {
    const [y, mo] = m.month.split('-').map(Number)
    const prevYM = `${y - 1}-${String(mo).padStart(2, '0')}`
    return +((prevMap.get(prevYM)?.total ?? 0).toFixed(2))
  })
  return { labels, currData, prevData }
})

// ─── YTD comparison summary ───────────────────────────────────────────────────

const ytdComparison = computed(() => {
  if (!data.value?.monthly?.length) return null
  const today = new Date()
  const isCurrentFY = selectedYear.value === currentYear
  // Include current statement month (which pays next month), so cutoff = payment month after current
  const cutoffM = today.getMonth() + 2  // +1 for 1-based, +1 to include current stmt month
  const cutoffYear = cutoffM > 12 ? today.getFullYear() + 1 : today.getFullYear()
  const cutoffMonth = cutoffM > 12 ? 1 : cutoffM
  const cutoffYM = `${cutoffYear}-${String(cutoffMonth).padStart(2, '0')}`

  const currMonths = [...data.value.monthly]
    .filter(m => !isCurrentFY || m.month <= cutoffYM)
    .sort((a, b) => a.month.localeCompare(b.month))
  if (!currMonths.length) return null

  const zero = { new_business: 0, renewal: 0, total: 0, count: 0 }
  const curr = currMonths.reduce(
    (acc, m) => ({
      new_business: acc.new_business + m.new_business,
      renewal: acc.renewal + m.renewal,
      total: acc.total + m.total,
      count: acc.count + m.policy_count,
    }),
    { ...zero },
  )

  const prevMap = new Map<string, EarningsMonthly>(
    (dataPrevYear.value?.monthly ?? []).map((m: EarningsMonthly) => [m.month, m] as [string, EarningsMonthly]),
  )
  const prev = currMonths.reduce(
    (acc, m) => {
      const [y, mo] = m.month.split('-').map(Number)
      const prevYM = `${y - 1}-${String(mo).padStart(2, '0')}`
      const pm = prevMap.get(prevYM)
      return {
        new_business: acc.new_business + (pm?.new_business ?? 0),
        renewal: acc.renewal + (pm?.renewal ?? 0),
        total: acc.total + (pm?.total ?? 0),
        count: acc.count + (pm?.policy_count ?? 0),
      }
    },
    { ...zero },
  )

  const first = currMonths[0]
  const last = currMonths[currMonths.length - 1]
  const periodLabel = isCurrentFY
    ? `${fmtMonthShort(first.month)}–${fmtMonthShort(last.month)} ${today.getFullYear()}`
    : 'Full Year'

  return { curr, prev, periodLabel, isCurrentFY, monthCount: currMonths.length }
})

const yoySeries = computed(() => {
  if (!yoyData.value) return []
  return [
    { name: `FY ${selectedYear.value}`,     data: yoyData.value.currData },
    { name: `FY ${selectedYear.value - 1}`, data: yoyData.value.prevData },
  ]
})

const yoyChartOptions = computed<ApexOptions>(() => ({
  chart: { type: 'line', toolbar: { show: false }, fontFamily: 'Inter, sans-serif' },
  stroke: { width: [3, 2], curve: 'smooth', dashArray: [0, 6] },
  colors: ['#687A8F', '#909EAE'],
  markers: { size: [4, 3] },
  xaxis: {
    categories: yoyData.value?.labels ?? [],
    labels: { style: { fontSize: '11px' } },
  },
  yaxis: {
    labels: {
      formatter: (v: number) => `$${(v / 1000).toFixed(0)}k`,
      style: { fontSize: '11px' },
    },
  },
  tooltip: {
    shared: true,
    intersect: false,
    y: { formatter: (v: number) => fmt(v) },
  },
  legend: { position: 'top', fontSize: '12px' },
  grid: { borderColor: '#f0f0f0' },
}))

// ─── Month detail drawer ─────────────────────────────────────────────────────

const detailVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<EarningsMonthDetail | null>(null)
const detailMonth = ref('')

const detailHeader = computed(() =>
  detailMonth.value ? `Transactions — ${fmtMonth(detailMonth.value)}` : 'Transactions'
)

const detailTotals = computed(() => {
  if (!detail.value) return { commission: 0, premium: 0 }
  return detail.value.transactions.reduce(
    (acc: { commission: number; premium: number }, tx: EarningsTransaction) => ({
      commission: acc.commission + tx.commission,
      premium: acc.premium + tx.premium,
    }),
    { commission: 0, premium: 0 },
  )
})

async function onMonthRowClick(e: DataTableRowClickEvent) {
  const row = e.data as EarningsMonthly
  detailMonth.value = row.month
  detailVisible.value = true
  detailLoading.value = true
  detail.value = null
  try {
    detail.value = await analyticsApi.getEarningsMonthDetail(row.month, selectedYear.value)
  } finally {
    detailLoading.value = false
  }
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function fmt(v: number | null | undefined): string {
  if (v == null) return '—'
  return new Intl.NumberFormat('en-CA', {
    style: 'currency', currency: 'CAD', maximumFractionDigits: 0,
  }).format(v)
}

function fmtDelta(curr: number, prev: number): string {
  if (!prev) return curr > 0 ? 'New' : '—'
  const diff = curr - prev
  const pct = ((diff / prev) * 100).toFixed(0)
  const sign = diff >= 0 ? '+' : ''
  return `${sign}${fmt(diff)} (${sign}${pct}%)`
}

function deltaClass(curr: number, prev: number): string {
  if (!prev) return 'text-surface-400'
  return curr >= prev ? 'text-emerald-600' : 'text-red-500'
}

function pct(part: number, total: number): string {
  if (!total) return '0%'
  return `${((part / total) * 100).toFixed(1)}%`
}

function fmtMonth(ym: string): string {
  if (!ym) return '—'
  const [year, month] = ym.split('-').map(Number)
  return new Date(year, month - 1, 1).toLocaleDateString('en-CA', { year: 'numeric', month: 'long' })
}

function fmtMonthShort(ym: string): string {
  if (!ym) return ''
  const [year, month] = ym.split('-').map(Number)
  return new Date(year, month - 1, 1).toLocaleDateString('en-CA', { month: 'short' })
}

function txSeverity(type: string): 'success' | 'info' | 'danger' | 'warn' | undefined {
  if (type === 'NBS') return 'success'
  if (type === 'RWL') return 'info'
  if (type === 'XLC' || type === 'CAN') return 'danger'
  if (type === 'CHG' || type === 'END') return 'warn'
  return undefined
}
</script>

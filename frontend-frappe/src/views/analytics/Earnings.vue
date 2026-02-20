<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import axios from '@/config/api'

interface Summary {
  new_business: number
  renewal: number
  total: number
  policy_count: number
}

interface MonthlyData {
  month: string
  new_business: number
  renewal: number
  total: number
  policy_count: number
}

interface LineOfBusinessData {
  name: string
  new_business: number
  renewal: number
  total: number
}

interface CompanyData {
  name: string
  new_business: number
  renewal: number
  total: number
  count: number
}

interface EarningsData {
  fiscal_year: number
  period: string
  summary: Summary
  monthly: MonthlyData[]
  by_line_of_business: LineOfBusinessData[]
  by_company: CompanyData[]
}

const currentFY = new Date().getMonth() === 11
  ? new Date().getFullYear() + 1
  : new Date().getFullYear()

const loading = ref(false)
const fiscalYear = ref(currentFY)

const data = ref<EarningsData>({
  fiscal_year: currentFY,
  period: '',
  summary: { new_business: 0, renewal: 0, total: 0, policy_count: 0 },
  monthly: [],
  by_line_of_business: [],
  by_company: [],
})

const fiscalYears = computed(() =>
  Array.from({ length: 10 }, (_, i) => ({ label: String(currentFY - i), value: currentFY - i }))
)

async function loadData() {
  loading.value = true
  try {
    const res = await axios.get('/api/analytics/earnings', {
      params: { fiscal_year: fiscalYear.value },
    })
    data.value = res.data
  } catch (e) {
    console.error('Error loading earnings:', e)
  } finally {
    loading.value = false
  }
}

const fmt = (n: number) =>
  new Intl.NumberFormat('en-CA', { style: 'currency', currency: 'CAD', maximumFractionDigits: 0 }).format(n)

const pct = (part: number, total: number) =>
  total ? ((part / total) * 100).toFixed(1) + '%' : '0%'

function monthLabel(m: string) {
  const [y = '', mo = '1'] = m.split('-')
  return new Date(+y, +mo - 1).toLocaleDateString('en-CA', { month: 'short', year: 'numeric' })
}

// ── ApexCharts ──────────────────────────────────────────────────
const monthlyChartOptions = computed(() => ({
  chart: { type: 'bar', stacked: true, toolbar: { show: false }, fontFamily: 'inherit' },
  plotOptions: { bar: { columnWidth: '52%' } },
  colors: ['#4ade80', '#60a5fa'],
  dataLabels: { enabled: false },
  stroke: { show: true, width: 2, colors: ['transparent'] },
  xaxis: {
    categories: data.value.monthly.map(m => monthLabel(m.month)),
    labels: { style: { fontSize: '11px' } },
  },
  yaxis: {
    labels: {
      formatter: (v: number) => '$' + (v / 1000).toFixed(0) + 'k',
      style: { fontSize: '11px' },
    },
  },
  fill: { opacity: 1 },
  legend: { position: 'bottom', fontSize: '12px' },
  tooltip: { shared: true, intersect: false, y: { formatter: (v: number) => fmt(v) } },
}))

const monthlySeries = computed(() => [
  { name: 'New Business', data: data.value.monthly.map(m => m.new_business) },
  { name: 'Renewal', data: data.value.monthly.map(m => m.renewal) },
])

const lobChartOptions = computed(() => ({
  chart: { type: 'bar', stacked: true, toolbar: { show: false }, fontFamily: 'inherit' },
  plotOptions: { bar: { horizontal: true, barHeight: '65%' } },
  colors: ['#4ade80', '#60a5fa'],
  dataLabels: { enabled: false },
  stroke: { width: 1, colors: ['#fff'] },
  xaxis: {
    categories: data.value.by_line_of_business.map(l => l.name),
    labels: {
      formatter: (v: number) => '$' + (v / 1000).toFixed(0) + 'k',
      style: { fontSize: '11px' },
    },
  },
  fill: { opacity: 1 },
  legend: { position: 'bottom', fontSize: '12px' },
  tooltip: { y: { formatter: (v: number) => fmt(v) } },
}))

const lobSeries = computed(() => [
  { name: 'New Business', data: data.value.by_line_of_business.map(l => l.new_business) },
  { name: 'Renewal', data: data.value.by_line_of_business.map(l => l.renewal) },
])

onMounted(loadData)
</script>

<template>
  <div class="space-y-5">
    <!-- Page header -->
    <div class="flex items-start justify-between">
      <div>
        <h1 class="text-xl font-semibold text-gray-900">Earnings</h1>
        <p class="text-sm text-gray-500 mt-0.5">{{ data.period || 'Fiscal year commission earnings analysis' }}</p>
      </div>
      <Button variant="outline" theme="gray" :loading="loading" @click="loadData">
        <template #prefix>
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0 3.181 3.183a8.25 8.25 0 0 0 13.803-3.7M4.031 9.865a8.25 8.25 0 0 1 13.803-3.7l3.181 3.182m0-4.991v4.99" />
          </svg>
        </template>
        Refresh
      </Button>
    </div>

    <!-- Fiscal year selector + note -->
    <div class="bg-white rounded-xl border border-gray-200 p-4 flex flex-wrap items-center gap-4">
      <div class="flex items-center gap-3">
        <label class="text-sm font-medium text-gray-700 whitespace-nowrap">Fiscal Year</label>
        <select
          v-model="fiscalYear"
          class="text-sm border border-gray-300 rounded-lg px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-blue-500"
          @change="loadData"
        >
          <option v-for="fy in fiscalYears" :key="fy.value" :value="fy.value">{{ fy.label }}</option>
        </select>
      </div>
      <p class="text-xs text-gray-500 bg-blue-50 border border-blue-100 rounded-lg px-3 py-1.5">
        <strong>Fiscal year logic:</strong> Nov statement → paid Dec (current FY). Dec statement → paid Jan (next FY).
      </p>
    </div>

    <!-- Summary cards -->
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
      <div class="bg-white rounded-xl border border-gray-200 p-4">
        <p class="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">Total Earnings</p>
        <p class="text-2xl font-semibold text-gray-900">{{ fmt(data.summary.total) }}</p>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 p-4">
        <p class="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">New Business</p>
        <p class="text-2xl font-semibold text-gray-900">{{ fmt(data.summary.new_business) }}</p>
        <p class="text-xs text-gray-400 mt-1">{{ pct(data.summary.new_business, data.summary.total) }} of total</p>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 p-4">
        <p class="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">Renewals</p>
        <p class="text-2xl font-semibold text-gray-900">{{ fmt(data.summary.renewal) }}</p>
        <p class="text-xs text-gray-400 mt-1">{{ pct(data.summary.renewal, data.summary.total) }} of total</p>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 p-4">
        <p class="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">Policies</p>
        <p class="text-2xl font-semibold text-gray-900">{{ data.summary.policy_count }}</p>
        <p class="text-xs text-gray-400 mt-1">
          Avg {{ data.summary.policy_count ? fmt(data.summary.total / data.summary.policy_count) : '$0' }}/policy
        </p>
      </div>
    </div>

    <!-- Charts row -->
    <div class="grid grid-cols-1 lg:grid-cols-5 gap-4">
      <!-- Monthly stacked bar -->
      <div class="lg:col-span-3 bg-white rounded-xl border border-gray-200 p-5">
        <h2 class="text-sm font-semibold text-gray-900 mb-4">Monthly Earnings</h2>
        <div v-if="loading" class="flex items-center justify-center h-64">
          <Spinner class="w-6 h-6 text-blue-600" />
        </div>
        <VueApexCharts
          v-else
          type="bar"
          height="280"
          :options="monthlyChartOptions"
          :series="monthlySeries"
        />
      </div>

      <!-- LOB horizontal stacked bar -->
      <div class="lg:col-span-2 bg-white rounded-xl border border-gray-200 p-5">
        <h2 class="text-sm font-semibold text-gray-900 mb-4">By Line of Business</h2>
        <div v-if="loading" class="flex items-center justify-center h-64">
          <Spinner class="w-6 h-6 text-blue-600" />
        </div>
        <VueApexCharts
          v-else
          type="bar"
          height="280"
          :options="lobChartOptions"
          :series="lobSeries"
        />
      </div>
    </div>

    <!-- Monthly breakdown table -->
    <div class="bg-white rounded-xl border border-gray-200 overflow-hidden">
      <div class="px-5 py-3.5 border-b border-gray-100">
        <h2 class="text-sm font-semibold text-gray-900">Monthly Breakdown</h2>
      </div>
      <div v-if="loading" class="flex items-center justify-center py-10">
        <Spinner class="w-6 h-6 text-blue-600" />
      </div>
      <div v-else-if="data.monthly.length === 0" class="text-sm text-gray-500 text-center py-10">
        No earnings data for fiscal year {{ fiscalYear }}
      </div>
      <table v-else class="w-full text-sm">
        <thead class="bg-gray-50 border-b border-gray-100">
          <tr class="text-xs text-gray-500 uppercase tracking-wide">
            <th class="text-left px-5 py-2.5 font-medium">Month</th>
            <th class="text-right px-5 py-2.5 font-medium">New Business</th>
            <th class="text-right px-5 py-2.5 font-medium">Renewals</th>
            <th class="text-right px-5 py-2.5 font-medium">Total</th>
            <th class="text-right px-5 py-2.5 font-medium">Policies</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-50">
          <tr
            v-for="month in data.monthly"
            :key="month.month"
            class="hover:bg-gray-50 transition-colors cursor-pointer"
          >
            <td class="px-5 py-3 font-medium text-blue-600">{{ monthLabel(month.month) }}</td>
            <td class="px-5 py-3 text-right">
              <Badge theme="green">{{ fmt(month.new_business) }}</Badge>
            </td>
            <td class="px-5 py-3 text-right">
              <Badge theme="blue">{{ fmt(month.renewal) }}</Badge>
            </td>
            <td class="px-5 py-3 text-right font-semibold text-gray-900">{{ fmt(month.total) }}</td>
            <td class="px-5 py-3 text-right text-gray-500">{{ month.policy_count }}</td>
          </tr>
          <!-- Totals row -->
          <tr class="bg-gray-50 font-semibold text-gray-900">
            <td class="px-5 py-3">Total</td>
            <td class="px-5 py-3 text-right">{{ fmt(data.summary.new_business) }}</td>
            <td class="px-5 py-3 text-right">{{ fmt(data.summary.renewal) }}</td>
            <td class="px-5 py-3 text-right">{{ fmt(data.summary.total) }}</td>
            <td class="px-5 py-3 text-right">{{ data.summary.policy_count }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Company breakdown table -->
    <div class="bg-white rounded-xl border border-gray-200 overflow-hidden">
      <div class="px-5 py-3.5 border-b border-gray-100">
        <h2 class="text-sm font-semibold text-gray-900">By Insurance Company</h2>
      </div>
      <table class="w-full text-sm">
        <thead class="bg-gray-50 border-b border-gray-100">
          <tr class="text-xs text-gray-500 uppercase tracking-wide">
            <th class="text-left px-5 py-2.5 font-medium">Company</th>
            <th class="text-right px-5 py-2.5 font-medium">New Business</th>
            <th class="text-right px-5 py-2.5 font-medium">Renewals</th>
            <th class="text-right px-5 py-2.5 font-medium">Total</th>
            <th class="text-right px-5 py-2.5 font-medium">% of Total</th>
            <th class="text-right px-5 py-2.5 font-medium">Policies</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-50">
          <tr v-for="company in data.by_company" :key="company.name" class="hover:bg-gray-50">
            <td class="px-5 py-3 font-medium text-gray-900">{{ company.name }}</td>
            <td class="px-5 py-3 text-right text-gray-700">{{ fmt(company.new_business) }}</td>
            <td class="px-5 py-3 text-right text-gray-700">{{ fmt(company.renewal) }}</td>
            <td class="px-5 py-3 text-right font-semibold text-gray-900">{{ fmt(company.total) }}</td>
            <td class="px-5 py-3 text-right">
              <Badge theme="blue">{{ pct(company.total, data.summary.total) }}</Badge>
            </td>
            <td class="px-5 py-3 text-right text-gray-500">{{ company.count }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

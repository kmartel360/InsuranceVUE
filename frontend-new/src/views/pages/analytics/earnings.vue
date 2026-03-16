<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import type { ComputedRef } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'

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

const router = useRouter()

const loading = ref<boolean>(false)
const fiscalYear = ref<number>(new Date().getMonth() === 12 ? new Date().getFullYear() + 1 : new Date().getFullYear())

const data = ref<EarningsData>({
  fiscal_year: fiscalYear.value,
  period: '',
  summary: {
    new_business: 0,
    renewal: 0,
    total: 0,
    policy_count: 0,
  },
  monthly: [],
  by_line_of_business: [],
  by_company: [],
})

const fiscalYears: ComputedRef<number[]> = computed(() => {
  const currentYear = new Date().getFullYear()
  const currentFY = new Date().getMonth() === 12 ? currentYear + 1 : currentYear
  return Array.from({ length: 10 }, (_, i) => currentFY - i)
})

const monthlyChartOptions: ComputedRef<any> = computed(() => ({
  chart: {
    type: 'bar',
    stacked: true,
    toolbar: { show: false },
  },
  plotOptions: {
    bar: {
      horizontal: false,
      columnWidth: '55%',
    },
  },
  colors: ['#4CAF50', '#2196F3'],
  dataLabels: { enabled: false },
  stroke: {
    show: true,
    width: 2,
    colors: ['transparent'],
  },
  xaxis: {
    categories: data.value.monthly.map(m => {
      const [year = '', month = '1'] = m.month.split('-')
      const date = new Date(parseInt(year), parseInt(month) - 1)
      return date.toLocaleDateString('en-US', { month: 'short', year: 'numeric' })
    }),
  },
  yaxis: {
    title: { text: 'Earnings ($)' },
    labels: {
      formatter: (value: number) => '$' + (value / 1000).toFixed(0) + 'k',
    },
  },
  fill: { opacity: 1 },
  tooltip: {
    shared: true,
    intersect: false,
    y: {
      formatter: (val: number) => formatCurrency(val),
    },
    custom: function({ series, dataPointIndex, w }: any) {
      const newBusiness = series[0][dataPointIndex]
      const renewal = series[1][dataPointIndex]
      const total = newBusiness + renewal
      
      return `<div class="apexcharts-tooltip-custom" style="padding: 8px 12px; background: white; border: 1px solid #e0e0e0; border-radius: 4px;">
        <div style="font-weight: 600; margin-bottom: 4px;">${w.globals.labels[dataPointIndex]}</div>
        <div style="color: #4CAF50; margin-bottom: 2px;">New Business: ${formatCurrency(newBusiness)}</div>
        <div style="color: #2196F3; margin-bottom: 4px;">Renewal: ${formatCurrency(renewal)}</div>
        <div style="font-weight: 600; border-top: 1px solid #e0e0e0; padding-top: 4px; margin-top: 4px;">Total: ${formatCurrency(total)}</div>
      </div>`
    },
  },
  legend: {
    position: 'bottom',
  },
}))

const monthlySeries: ComputedRef<any[]> = computed(() => [
  {
    name: 'New Business',
    data: data.value.monthly.map(m => m.new_business),
  },
  {
    name: 'Renewal',
    data: data.value.monthly.map(m => m.renewal),
  },
])

const lobChartOptions: ComputedRef<any> = computed(() => ({
  chart: {
    type: 'bar',
    stacked: true,
    toolbar: { show: false },
  },
  plotOptions: {
    bar: {
      horizontal: true,
      barHeight: '70%',
    },
  },
  colors: ['#4CAF50', '#2196F3'],
  dataLabels: { enabled: false },
  stroke: {
    width: 1,
    colors: ['#fff'],
  },
  xaxis: {
    title: { text: 'Earnings ($)' },
    labels: {
      formatter: (value: number) => '$' + (value / 1000).toFixed(0) + 'k',
    },
  },
  yaxis: {
    title: { text: undefined },
  },
  tooltip: {
    y: {
      formatter: (val: number) => formatCurrency(val),
    },
  },
  fill: { opacity: 1 },
  legend: {
    position: 'bottom',
  },
}))

const lobSeries: ComputedRef<any[]> = computed(() => [
  {
    name: 'New Business',
    data: data.value.by_line_of_business.map(lob => lob.new_business),
  },
  {
    name: 'Renewal',
    data: data.value.by_line_of_business.map(lob => lob.renewal),
  },
])

const lobCategories: ComputedRef<string[]> = computed(() => data.value.by_line_of_business.map(lob => lob.name))

const loadData = async (): Promise<void> => {
  loading.value = true
  try {
    const response = await axios.get('/api/analytics/earnings', {
      params: {
        fiscal_year: fiscalYear.value,
      },
    })
    data.value = response.data
  } catch (error: any) {
    console.error('Error loading earnings:', error)
  } finally {
    loading.value = false
  }
}

const formatCurrency = (value: number): string => {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
  }).format(value)
}

const formatPercent = (part: number, total: number): string => {
  if (!total) return '0%'
  return ((part / total) * 100).toFixed(1) + '%'
}

const viewMonthDetails = (month: MonthlyData): void => {
  router.push({
    name: 'earnings-month-detail',
    params: { month: month.month },
    query: { fiscal_year: fiscalYear.value.toString() }
  })
}

onMounted(() => {
  loadData()
})
</script>

<template>
  <div>
    <!-- Header -->
    <div class="d-flex justify-space-between align-center mb-6">
      <div>
        <h1 class="text-headline-large font-weight-bold mb-2">
          Earnings
        </h1>
        <p class="text-body-large text-medium-emphasis">
          {{ data.period || 'Fiscal year earnings analysis' }}
        </p>
      </div>

      <VBtn
        :loading="loading"
        prepend-icon="lucide:refresh-cw"
        @click="loadData"
      >
        Refresh
      </VBtn>
    </div>

    <!-- Fiscal Year Selector -->
    <VCard class="mb-6">
      <VCardText>
        <VRow>
          <VCol cols="12" md="4">
            <VSelect
              v-model="fiscalYear"
              :items="fiscalYears"
              label="Fiscal Year"
              density="compact"
              hint="Fiscal year runs December - November"
              persistent-hint
              @update:model-value="loadData"
            />
          </VCol>
          <VCol cols="12" md="8" class="d-flex align-center">
            <VAlert type="info" variant="tonal" density="compact" class="mb-0">
              <template #prepend>
                <VIcon icon="lucide:info" />
              </template>
              <span class="text-body-small">
                <strong>Fiscal Year Logic:</strong> Statement month determines payment.
                November statement → paid December (current FY). December statement → paid January (next FY).
              </span>
            </VAlert>
          </VCol>
        </VRow>
      </VCardText>
    </VCard>

    <!-- Summary Cards -->
    <VRow class="mb-6">
      <VCol cols="12" md="3">
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon icon="lucide:circle-dollar-sign" size="24" color="success" />
              <span class="text-body-small text-medium-emphasis">Total Earnings</span>
            </div>
            <div class="text-headline-medium font-weight-bold">
              {{ formatCurrency(data.summary.total) }}
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <VCol cols="12" md="3">
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon icon="lucide:star" size="24" color="primary" />
              <span class="text-body-small text-medium-emphasis">New Business</span>
            </div>
            <div class="text-headline-medium font-weight-bold">
              {{ formatCurrency(data.summary.new_business) }}
            </div>
            <div class="text-body-small text-medium-emphasis mt-1">
              {{ formatPercent(data.summary.new_business, data.summary.total) }} of total
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <VCol cols="12" md="3">
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon icon="lucide:repeat" size="24" color="info" />
              <span class="text-body-small text-medium-emphasis">Renewals</span>
            </div>
            <div class="text-headline-medium font-weight-bold">
              {{ formatCurrency(data.summary.renewal) }}
            </div>
            <div class="text-body-small text-medium-emphasis mt-1">
              {{ formatPercent(data.summary.renewal, data.summary.total) }} of total
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <VCol cols="12" md="3">
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon icon="lucide:files" size="24" color="warning" />
              <span class="text-body-small text-medium-emphasis">Policies</span>
            </div>
            <div class="text-headline-medium font-weight-bold">
              {{ data.summary.policy_count }}
            </div>
            <div class="text-body-small text-medium-emphasis mt-1">
              Avg: {{ data.summary.policy_count ? formatCurrency(data.summary.total / data.summary.policy_count) : '$0' }}
            </div>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Charts -->
    <VRow class="mb-6">
      <VCol cols="12" lg="7">
        <VCard>
          <VCardTitle>Monthly Earnings</VCardTitle>
          <VCardText>
            <VProgressLinear v-if="loading" indeterminate color="primary" class="mb-4" />
            <div v-else style="height: 400px;">
              <VueApexCharts
                type="bar"
                height="400"
                :options="monthlyChartOptions"
                :series="monthlySeries"
              />
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <VCol cols="12" lg="5">
        <VCard>
          <VCardTitle>By Line of Business</VCardTitle>
          <VCardText>
            <VProgressLinear v-if="loading" indeterminate color="primary" class="mb-4" />
            <div v-else style="height: 400px;">
              <VueApexCharts
                type="bar"
                height="400"
                :options="{ ...lobChartOptions, xaxis: { categories: lobCategories } }"
                :series="lobSeries"
              />
            </div>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Monthly Breakdown Table -->
    <VCard class="mb-6">
      <VCardTitle class="d-flex align-center">
        <VIcon icon="lucide:calendar" class="me-2" />
        Monthly Breakdown
      </VCardTitle>

      <VCardText>
        <VProgressLinear v-if="loading" indeterminate color="primary" class="mb-4" />

        <div v-else-if="data.monthly.length === 0" class="text-center py-8">
          <VIcon icon="lucide:inbox" size="64" color="grey" class="mb-4" />
          <p class="text-body-large text-medium-emphasis">
            No earnings data for fiscal year {{ fiscalYear }}
          </p>
        </div>

        <VTable v-else density="comfortable">
          <thead>
            <tr>
              <th>Month</th>
              <th class="text-end">New Business</th>
              <th class="text-end">Renewals</th>
              <th class="text-end">Total</th>
              <th class="text-end">Policies</th>
            </tr>
          </thead>
          <tbody>
            <tr 
              v-for="month in data.monthly" 
              :key="month.month"
              class="month-row"
              @click="viewMonthDetails(month)"
            >
              <td style="cursor: pointer;">
                <div class="d-flex align-center">
                  <VIcon icon="lucide:calendar" size="small" class="me-2" color="primary" />
                  <span class="font-weight-medium text-primary">
                    {{ new Date(month.month + '-01').toLocaleDateString('en-US', { month: 'long', year: 'numeric' }) }}
                  </span>
                </div>
              </td>
              <td class="text-end">
                <VChip size="small" color="success" variant="tonal">
                  {{ formatCurrency(month.new_business) }}
                </VChip>
              </td>
              <td class="text-end">
                <VChip size="small" color="info" variant="tonal">
                  {{ formatCurrency(month.renewal) }}
                </VChip>
              </td>
              <td class="text-end font-weight-bold">
                {{ formatCurrency(month.total) }}
              </td>
              <td class="text-end text-medium-emphasis">
                {{ month.policy_count }}
              </td>
            </tr>
            <tr class="font-weight-bold bg-surface-variant">
              <td>Total</td>
              <td class="text-end">{{ formatCurrency(data.summary.new_business) }}</td>
              <td class="text-end">{{ formatCurrency(data.summary.renewal) }}</td>
              <td class="text-end">{{ formatCurrency(data.summary.total) }}</td>
              <td class="text-end">{{ data.summary.policy_count }}</td>
            </tr>
          </tbody>
        </VTable>
      </VCardText>
    </VCard>

    <!-- Company Breakdown -->
    <VCard>
      <VCardTitle class="d-flex align-center">
        <VIcon icon="lucide:building" class="me-2" />
        By Insurance Company
      </VCardTitle>

      <VCardText>
        <VProgressLinear v-if="loading" indeterminate color="primary" class="mb-4" />

        <VTable v-else density="comfortable">
          <thead>
            <tr>
              <th>Company</th>
              <th class="text-end">New Business</th>
              <th class="text-end">Renewals</th>
              <th class="text-end">Total</th>
              <th class="text-end">% of Total</th>
              <th class="text-end">Policies</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="company in data.by_company" :key="company.name">
              <td>
                <div class="d-flex align-center">
                  <VIcon
                    :icon="company.name === 'Unassigned' ? 'lucide:circle-help' : 'lucide:building'"
                    :color="company.name === 'Unassigned' ? 'grey' : 'primary'"
                    class="me-2"
                    size="20"
                  />
                  <span class="font-weight-medium">{{ company.name }}</span>
                </div>
              </td>
              <td class="text-end">{{ formatCurrency(company.new_business) }}</td>
              <td class="text-end">{{ formatCurrency(company.renewal) }}</td>
              <td class="text-end font-weight-bold">{{ formatCurrency(company.total) }}</td>
              <td class="text-end">
                <VChip size="small" color="primary" variant="tonal">
                  {{ formatPercent(company.total, data.summary.total) }}
                </VChip>
              </td>
              <td class="text-end text-medium-emphasis">{{ company.count }}</td>
            </tr>
          </tbody>
        </VTable>
      </VCardText>
    </VCard>
  </div>
</template>

<style scoped>
.month-row {
  cursor: pointer;
  transition: background-color 0.2s;
}

.month-row:hover {
  background-color: rgba(var(--v-theme-primary), 0.05);
}
</style>

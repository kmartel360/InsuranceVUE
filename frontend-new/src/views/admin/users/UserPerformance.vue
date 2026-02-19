<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import usersExtendedApi, { type PerformanceVsTargets, type MonthlyPerformance } from '@/services/usersExtendedApi'
import type { User } from '@/types'

const route = useRoute()

// State
const loading = ref(false)
const user = ref<User | null>(null)
const performance = ref<PerformanceVsTargets | null>(null)
const selectedYear = ref(new Date().getFullYear())

// Computed
const userId = computed(() => Number(route.params.id))

const monthlyData = computed(() => {
  return performance.value?.monthly_performance || []
})

const ytdSummary = computed(() => {
  return performance.value?.ytd_summary
})

const achievementColor = (percentage: number | null) => {
  if (percentage === null) return 'grey'
  if (percentage >= 100) return 'success'
  if (percentage >= 80) return 'warning'
  return 'error'
}

// Methods
const fetchPerformance = async () => {
  loading.value = true
  try {
    const response = await usersExtendedApi.getPerformanceVsTargets(userId.value, selectedYear.value)
    performance.value = response || null
    // TODO: Also fetch user details
  } catch (error: any) {
    console.error('Error fetching performance:', error)
    performance.value = null
  } finally {
    loading.value = false
  }
}

const formatCurrency = (value: number | null | undefined) => {
  if (value === null || value === undefined) return '$0'
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0,
  }).format(value)
}

const formatPercentage = (value: number | null | undefined) => {
  if (value === null || value === undefined) return 'N/A'
  return `${value.toFixed(1)}%`
}

const getMonthName = (monthStr: string) => {
  const date = new Date(monthStr + '-01')
  return date.toLocaleString('default', { month: 'short' })
}

// Lifecycle
onMounted(() => {
  fetchPerformance()
})
</script>

<template>
  <div>
    <!-- Header -->
    <VRow>
      <VCol cols="12">
        <div class="d-flex justify-space-between align-center mb-6">
          <div>
            <h2 class="text-h4 font-weight-bold mb-1">
              User Performance
            </h2>
            <p class="text-body-1 text-medium-emphasis">
              {{ performance?.username || 'Loading...' }} - Performance vs Targets
            </p>
          </div>
          <VSelect
            v-model="selectedYear"
            :items="[2024, 2025, 2026]"
            label="Year"
            density="compact"
            style="max-width: 150px"
            @update:model-value="fetchPerformance"
          />
        </div>
      </VCol>
    </VRow>

    <!-- Loading State -->
    <VRow v-if="loading">
      <VCol cols="12">
        <div class="text-center py-12">
          <VProgressCircular
            indeterminate
            color="primary"
            size="64"
          />
        </div>
      </VCol>
    </VRow>

    <template v-else-if="performance">
      <!-- YTD Summary Cards -->
      <VRow>
        <VCol
          cols="12"
          md="3"
        >
          <VCard>
            <VCardText>
              <div class="text-caption text-medium-emphasis mb-1">
                YTD Policies
              </div>
              <div class="d-flex align-center justify-space-between">
                <h3 class="text-h4 font-weight-bold">
                  {{ ytdSummary?.total_policies || 0 }}
                </h3>
                <VIcon
                  icon="ri-file-list-line"
                  color="primary"
                  size="32"
                />
              </div>
              <div class="text-caption mt-2">
                Target: {{ ytdSummary?.target_policies || 0 }}
              </div>
            </VCardText>
          </VCard>
        </VCol>

        <VCol
          cols="12"
          md="3"
        >
          <VCard>
            <VCardText>
              <div class="text-caption text-medium-emphasis mb-1">
                YTD Revenue
              </div>
              <div class="d-flex align-center justify-space-between">
                <h3 class="text-h5 font-weight-bold">
                  {{ formatCurrency(ytdSummary?.total_revenue) }}
                </h3>
                <VIcon
                  icon="ri-hand-coin-line"
                  color="success"
                  size="32"
                />
              </div>
              <div class="text-caption mt-2">
                Target: {{ formatCurrency(ytdSummary?.target_revenue) }}
              </div>
            </VCardText>
          </VCard>
        </VCol>

        <VCol
          cols="12"
          md="3"
        >
          <VCard>
            <VCardText>
              <div class="text-caption text-medium-emphasis mb-1">
                Policy Achievement
              </div>
              <div class="d-flex align-center justify-space-between">
                <h3
                  class="text-h4 font-weight-bold"
                  :class="`text-${achievementColor(ytdSummary?.achievement_policies || 0)}`"
                >
                  {{ formatPercentage(ytdSummary?.achievement_policies) }}
                </h3>
                <VIcon
                  icon="ri-focus-3-line"
                  :color="achievementColor(ytdSummary?.achievement_policies || 0)"
                  size="32"
                />
              </div>
              <VProgressLinear
                :model-value="ytdSummary?.achievement_policies || 0"
                :color="achievementColor(ytdSummary?.achievement_policies || 0)"
                height="6"
                rounded
                class="mt-2"
              />
            </VCardText>
          </VCard>
        </VCol>

        <VCol
          cols="12"
          md="3"
        >
          <VCard>
            <VCardText>
              <div class="text-caption text-medium-emphasis mb-1">
                Revenue Achievement
              </div>
              <div class="d-flex align-center justify-space-between">
                <h3
                  class="text-h4 font-weight-bold"
                  :class="`text-${achievementColor(ytdSummary?.achievement_revenue || 0)}`"
                >
                  {{ formatPercentage(ytdSummary?.achievement_revenue) }}
                </h3>
                <VIcon
                  icon="ri-line-chart-line"
                  :color="achievementColor(ytdSummary?.achievement_revenue || 0)"
                  size="32"
                />
              </div>
              <VProgressLinear
                :model-value="ytdSummary?.achievement_revenue || 0"
                :color="achievementColor(ytdSummary?.achievement_revenue || 0)"
                height="6"
                rounded
                class="mt-2"
              />
            </VCardText>
          </VCard>
        </VCol>
      </VRow>

      <!-- Monthly Performance Table -->
      <VRow>
        <VCol cols="12">
          <VCard>
            <VCardTitle>Monthly Performance Breakdown</VCardTitle>
            <VCardText>
              <VTable density="compact">
                <thead>
                  <tr>
                    <th>Month</th>
                    <th class="text-center">
                      Policies
                    </th>
                    <th class="text-center">
                      Target
                    </th>
                    <th class="text-center">
                      Achievement
                    </th>
                    <th class="text-end">
                      Revenue
                    </th>
                    <th class="text-end">
                      Target
                    </th>
                    <th class="text-center">
                      Achievement
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="month in monthlyData"
                    :key="month.month"
                  >
                    <td class="font-weight-medium">
                      {{ getMonthName(month.month) }}
                    </td>
                    <td class="text-center">
                      {{ month.policies }}
                    </td>
                    <td class="text-center text-medium-emphasis">
                      {{ month.target_policies || '-' }}
                    </td>
                    <td class="text-center">
                      <VChip
                        v-if="month.achievement_policies !== null"
                        :color="achievementColor(month.achievement_policies)"
                        size="small"
                      >
                        {{ formatPercentage(month.achievement_policies) }}
                      </VChip>
                      <span v-else>-</span>
                    </td>
                    <td class="text-end">
                      {{ formatCurrency(month.revenue) }}
                    </td>
                    <td class="text-end text-medium-emphasis">
                      {{ month.target_revenue ? formatCurrency(month.target_revenue) : '-' }}
                    </td>
                    <td class="text-center">
                      <VChip
                        v-if="month.achievement_revenue !== null"
                        :color="achievementColor(month.achievement_revenue)"
                        size="small"
                      >
                        {{ formatPercentage(month.achievement_revenue) }}
                      </VChip>
                      <span v-else>-</span>
                    </td>
                  </tr>
                </tbody>
                <tfoot>
                  <tr class="font-weight-bold bg-grey-lighten-4">
                    <td>YTD Total</td>
                    <td class="text-center">
                      {{ ytdSummary?.total_policies }}
                    </td>
                    <td class="text-center">
                      {{ ytdSummary?.target_policies }}
                    </td>
                    <td class="text-center">
                      <VChip
                        :color="achievementColor(ytdSummary?.achievement_policies || 0)"
                        size="small"
                      >
                        {{ formatPercentage(ytdSummary?.achievement_policies) }}
                      </VChip>
                    </td>
                    <td class="text-end">
                      {{ formatCurrency(ytdSummary?.total_revenue) }}
                    </td>
                    <td class="text-end">
                      {{ formatCurrency(ytdSummary?.target_revenue) }}
                    </td>
                    <td class="text-center">
                      <VChip
                        :color="achievementColor(ytdSummary?.achievement_revenue || 0)"
                        size="small"
                      >
                        {{ formatPercentage(ytdSummary?.achievement_revenue) }}
                      </VChip>
                    </td>
                  </tr>
                </tfoot>
              </VTable>
            </VCardText>
          </VCard>
        </VCol>
      </VRow>

      <!-- Performance Chart Placeholder -->
      <VRow>
        <VCol cols="12">
          <VCard>
            <VCardTitle>Performance Trend</VCardTitle>
            <VCardText>
              <div class="text-center py-12">
                <VIcon
                  icon="ri-line-chart-line"
                  size="64"
                  color="grey-lighten-2"
                />
                <p class="text-body-1 text-medium-emphasis mt-4">
                  Performance chart will be displayed here
                </p>
                <p class="text-caption text-medium-emphasis">
                  (Chart library integration pending)
                </p>
              </div>
            </VCardText>
          </VCard>
        </VCol>
      </VRow>
    </template>
  </div>
</template>

<style scoped>
.bg-grey-lighten-4 {
  background-color: rgba(0, 0, 0, 0.04);
}
</style>

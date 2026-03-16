<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount } from 'vue'
import usersExtendedApi, { type CommissionSummary } from '@/services/usersExtendedApi'

// Props
interface Props {
  userId?: number
  period?: string
  autoRefresh?: boolean
  refreshInterval?: number
}

const props = withDefaults(defineProps<Props>(), {
  period: undefined,
  autoRefresh: false,
  refreshInterval: 60000, // 60 seconds
})

// State
const loading = ref(false)
const summary = ref<CommissionSummary | null>(null)
let refreshTimer: number | null = null

// Methods
const fetchSummary = async () => {
  if (!props.userId) return

  loading.value = true
  try {
    const params = props.period ? { period: props.period } : {}
    const response = await usersExtendedApi.getCommissionSummary(props.userId, params)
    summary.value = response || null
  } catch (error: any) {
    console.error('Error fetching commission summary:', error)
    summary.value = null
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

const startAutoRefresh = () => {
  if (props.autoRefresh && refreshTimer === null) {
    refreshTimer = window.setInterval(() => {
      fetchSummary()
    }, props.refreshInterval)
  }
}

const stopAutoRefresh = () => {
  if (refreshTimer !== null) {
    window.clearInterval(refreshTimer)
    refreshTimer = null
  }
}

// Lifecycle
onMounted(() => {
  fetchSummary()
  startAutoRefresh()
})

// Cleanup
onBeforeUnmount(() => {
  stopAutoRefresh()
})
</script>

<template>
  <VCard>
    <VCardTitle class="d-flex justify-space-between align-center">
      <span>Monthly Commission</span>
      <VBtn
        icon
        size="small"
        variant="text"
        @click="fetchSummary"
      >
        <VIcon icon="mdi-refresh" />
      </VBtn>
    </VCardTitle>

    <VDivider />

    <VCardText v-if="loading">
      <div class="text-center py-6">
        <VProgressCircular
          indeterminate
          color="primary"
          size="32"
        />
      </div>
    </VCardText>

    <VCardText v-else-if="summary">
      <!-- Total Commission -->
      <div class="mb-4">
        <div class="text-body-small text-medium-emphasis mb-1">
          Total Commission
        </div>
        <h3 class="text-headline-large font-weight-bold text-primary">
          {{ formatCurrency(summary.summary.total_commission) }}
        </h3>
      </div>

      <VDivider class="my-3" />

      <!-- Agent Share -->
      <div class="mb-4">
        <div class="d-flex justify-space-between mb-1">
          <span class="text-body-medium">Agent Share</span>
          <span class="font-weight-bold">{{ formatCurrency(summary.summary.agent_share) }}</span>
        </div>
        <div class="d-flex justify-space-between">
          <span class="text-body-medium">Total Premium</span>
          <span class="text-medium-emphasis">{{ formatCurrency(summary.summary.total_premium) }}</span>
        </div>
      </div>

      <VDivider class="my-3" />

      <!-- Policies Breakdown -->
      <div>
        <div class="text-body-small text-medium-emphasis mb-2">
          Policies by Type
        </div>
        <div class="d-flex justify-space-between mb-1">
          <span class="text-body-medium">Total</span>
          <VChip
            size="small"
            color="primary"
          >
            {{ summary.summary.total_policies }}
          </VChip>
        </div>
        <div class="d-flex justify-space-between text-body-small">
          <span>New Business:</span>
          <span>{{ summary.summary.new_business }}</span>
        </div>
        <div class="d-flex justify-space-between text-body-small">
          <span>Renewals:</span>
          <span>{{ summary.summary.renewals }}</span>
        </div>
      </div>

      <!-- YTD Summary -->
      <VDivider class="my-3" />
      <div class="bg-grey-lighten-5 pa-3 rounded">
        <div class="text-body-small text-medium-emphasis mb-2">
          Year-to-Date
        </div>
        <div class="d-flex justify-space-between">
          <span class="text-body-medium">Policies</span>
          <span class="font-weight-medium">{{ summary.ytd_summary.total_policies }}</span>
        </div>
        <div class="d-flex justify-space-between">
          <span class="text-body-medium">Commission</span>
          <span class="font-weight-medium">{{ formatCurrency(summary.ytd_summary.total_commission) }}</span>
        </div>
      </div>
    </VCardText>

    <VCardText v-else>
      <div class="text-center py-6 text-medium-emphasis">
        No data available
      </div>
    </VCardText>
  </VCard>
</template>

<script lang="ts">
export default {
  name: 'MonthlyCommissionSummary',
}
</script>

<style scoped>
.bg-grey-lighten-5 {
  background-color: rgba(0, 0, 0, 0.02);
}
</style>

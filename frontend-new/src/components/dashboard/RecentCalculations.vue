<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount } from 'vue'
import commissionsApi from '@/services/commissionsApi'
import type { CommissionCalculation } from '@/types'

// Props
interface Props {
  limit?: number
  autoRefresh?: boolean
  refreshInterval?: number
}

const props = withDefaults(defineProps<Props>(), {
  limit: 10,
  autoRefresh: false,
  refreshInterval: 30000, // 30 seconds
})

// State
const loading = ref(false)
const calculations = ref<CommissionCalculation[]>([])
let refreshTimer: number | null = null

// Methods
const fetchRecentCalculations = async () => {
  loading.value = true
  try {
    // TODO: Add endpoint to fetch recent calculations
    // For now, this is a placeholder
    calculations.value = []
  } catch (error: any) {
    console.error('Error fetching recent calculations:', error)
    calculations.value = []
  } finally {
    loading.value = false
  }
}

const formatCurrency = (value: number) => {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
  }).format(value)
}

const formatDate = (date: string) => {
  const d = new Date(date)
  const now = new Date()
  const diff = now.getTime() - d.getTime()
  const minutes = Math.floor(diff / 60000)
  const hours = Math.floor(diff / 3600000)
  const days = Math.floor(diff / 86400000)

  if (minutes < 60) return `${minutes}m ago`
  if (hours < 24) return `${hours}h ago`
  return `${days}d ago`
}

const startAutoRefresh = () => {
  if (props.autoRefresh && refreshTimer === null) {
    refreshTimer = window.setInterval(() => {
      fetchRecentCalculations()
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
  fetchRecentCalculations()
  startAutoRefresh()
})

onBeforeUnmount(() => {
  stopAutoRefresh()
})
</script>

<template>
  <VCard>
    <VCardTitle class="d-flex justify-space-between align-center">
      <span>Recent Calculations</span>
      <VBtn
        icon
        size="small"
        variant="text"
        @click="fetchRecentCalculations"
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

    <VList v-else-if="calculations.length > 0">
      <VListItem
        v-for="calc in calculations"
        :key="calc.id"
        density="compact"
      >
        <template #prepend>
          <VAvatar
            color="primary"
            variant="tonal"
            size="36"
          >
            <VIcon icon="mdi-calculator" />
          </VAvatar>
        </template>

        <VListItemTitle>
          {{ calc.user?.username || 'Unknown User' }}
        </VListItemTitle>
        <VListItemSubtitle>
          {{ formatCurrency(calc.total_commission) }} commission
        </VListItemSubtitle>

        <template #append>
          <div class="text-caption text-medium-emphasis">
            {{ formatDate(calc.created_at) }}
          </div>
        </template>
      </VListItem>
    </VList>

    <VCardText v-else>
      <div class="text-center py-6">
        <VIcon
          icon="mdi-calculator-variant-outline"
          size="48"
          color="grey-lighten-2"
          class="mb-2"
        />
        <p class="text-body-2 text-medium-emphasis">
          No recent calculations
        </p>
      </div>
    </VCardText>
  </VCard>
</template>

<script lang="ts">
import { onBeforeUnmount } from 'vue'

export default {
  name: 'RecentCalculations',
}
</script>

<script setup lang="ts">
import { ref, onMounted } from 'vue'

// Props
interface Props {
  period?: string
  limit?: number
}

const props = withDefaults(defineProps<Props>(), {
  period: 'month',
  limit: 5,
})

// State
const loading = ref(false)
const topEarners = ref<Array<{
  id: number
  username: string
  email: string
  total_commission: number
  policies: number
  rank: number
}>>([])

// Methods
const fetchTopEarners = async () => {
  loading.value = true
  try {
    // TODO: Add endpoint to fetch top earners
    // For now, this is a placeholder
    topEarners.value = []
  } catch (error: any) {
    console.error('Error fetching top earners:', error)
    topEarners.value = []
  } finally {
    loading.value = false
  }
}

const formatCurrency = (value: number) => {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0,
  }).format(value)
}

const getRankColor = (rank: number) => {
  if (rank === 1) return 'warning' // Gold
  if (rank === 2) return 'grey' // Silver
  if (rank === 3) return 'orange' // Bronze
  return 'primary'
}

const getRankIcon = (rank: number) => {
  if (rank === 1) return 'mdi-trophy'
  if (rank === 2) return 'mdi-medal'
  if (rank === 3) return 'mdi-medal-outline'
  return 'mdi-numeric-' + rank + '-circle'
}

// Lifecycle
onMounted(() => {
  fetchTopEarners()
})
</script>

<template>
  <VCard>
    <VCardTitle class="d-flex justify-space-between align-center">
      <span>Top Performers</span>
      <VChip
        size="small"
        color="primary"
      >
        {{ period === 'month' ? 'This Month' : 'This Year' }}
      </VChip>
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

    <VList v-else-if="topEarners.length > 0">
      <VListItem
        v-for="earner in topEarners"
        :key="earner.id"
        density="comfortable"
      >
        <template #prepend>
          <VAvatar
            :color="getRankColor(earner.rank)"
            variant="tonal"
            size="40"
          >
            <VIcon :icon="getRankIcon(earner.rank)" />
          </VAvatar>
        </template>

        <VListItemTitle class="font-weight-medium">
          {{ earner.username }}
        </VListItemTitle>
        <VListItemSubtitle>
          {{ earner.policies }} policies
        </VListItemSubtitle>

        <template #append>
          <div class="text-end">
            <div class="font-weight-bold text-primary">
              {{ formatCurrency(earner.total_commission) }}
            </div>
            <div class="text-caption text-medium-emphasis">
              commission
            </div>
          </div>
        </template>
      </VListItem>
    </VList>

    <VCardText v-else>
      <div class="text-center py-6">
        <VIcon
          icon="mdi-podium"
          size="48"
          color="grey-lighten-2"
          class="mb-2"
        />
        <p class="text-body-2 text-medium-emphasis">
          No performance data yet
        </p>
      </div>
    </VCardText>
  </VCard>
</template>

<script lang="ts">
export default {
  name: 'TopEarners',
}
</script>

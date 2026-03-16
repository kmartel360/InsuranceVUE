<script setup lang="ts">
import { computed } from 'vue'

defineOptions({ inheritAttrs: false })

interface Props {
  cardId?: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  monthlyEarnings?: any
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  ytdEarnings?: any
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  bookValue?: any
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  premiumVolume?: any[]
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  revenueByLOB?: any[]
  formatCurrency?: (amount: number) => string
}

const props = defineProps<Props>()
const fmt = (n?: number | null): string => props.formatCurrency?.(n ?? 0) ?? ''

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const premiumVolumePoints = computed<string>(() => {
  const pv = props.premiumVolume
  if (!pv?.length) return ''
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return pv.map((m: any, i: number) =>
    `${(i / (pv.length - 1)) * 380 + 10},${150 - ((m.premium / Math.max(...pv.map((p: any) => p.premium))) * 130 + 10)}`
  ).join(' ')
})
</script>

<template>
  <div v-bind="$attrs">
  <!-- Monthly Earnings -->
  <template v-if="cardId === 'monthly-earnings'">
    <VCardTitle>This Month Earnings</VCardTitle>
    <VDivider />
    <VCardText v-if="monthlyEarnings">
      <VRow>
        <VCol cols="6">
          <div class="text-body-small text-medium-emphasis">New Business</div>
          <div class="text-headline-small text-success">${{ fmt(monthlyEarnings.newbusinesscommission) }}</div>
        </VCol>
        <VCol cols="6">
          <div class="text-body-small text-medium-emphasis">Renewals</div>
          <div class="text-headline-small text-primary">${{ fmt(monthlyEarnings.renewalcommission) }}</div>
        </VCol>
        <VCol cols="12">
          <VDivider class="my-2" />
          <div class="d-flex justify-space-between align-center">
            <span class="text-body-large font-weight-medium">Total</span>
            <span class="text-headline-medium">${{ fmt(monthlyEarnings.totalcommission) }}</span>
          </div>
        </VCol>
      </VRow>
    </VCardText>
    <VCardText v-else class="text-center text-medium-emphasis">
      No data for this month
    </VCardText>
  </template>

  <!-- YTD Earnings -->
  <template v-else-if="cardId === 'ytd-earnings'">
    <VCardTitle>Year-to-Date Earnings</VCardTitle>
    <VDivider />
    <VCardText v-if="ytdEarnings">
      <div class="text-headline-large text-primary mb-2">
        ${{ fmt(ytdEarnings.totalcommission) }}
      </div>
      <div class="text-body-small text-medium-emphasis">Total Commission</div>
      <VDivider class="my-3" />
      <div class="d-flex justify-space-between mb-2">
        <span class="text-body-medium">New Business:</span>
        <span class="font-weight-medium">${{ fmt(ytdEarnings.newbusinesscommission) }}</span>
      </div>
      <div class="d-flex justify-space-between">
        <span class="text-body-medium">Renewals:</span>
        <span class="font-weight-medium">${{ fmt(ytdEarnings.renewalcommission) }}</span>
      </div>
    </VCardText>
    <VCardText v-else class="text-center text-medium-emphasis">
      No data available
    </VCardText>
  </template>

  <!-- Book Value -->
  <template v-else-if="cardId === 'book-value'">
    <VCardTitle>Book Value</VCardTitle>
    <VDivider />
    <VCardText v-if="bookValue">
      <div class="mb-3">
        <div class="text-body-small text-medium-emphasis">Total Premium</div>
        <div class="text-headline-medium">${{ fmt(bookValue.totalPremium) }}</div>
      </div>
      <div class="mb-3">
        <div class="text-body-small text-medium-emphasis">Annual Commission</div>
        <div class="text-headline-medium text-primary">${{ fmt(bookValue.totalCommission) }}</div>
      </div>
      <div class="text-body-small text-medium-emphasis">
        {{ bookValue.count }} active policies
      </div>
    </VCardText>
    <VCardText v-else class="text-center text-medium-emphasis">
      Loading...
    </VCardText>
  </template>

  <!-- Premium Volume Trend (Line Chart) -->
  <template v-else-if="cardId === 'premium-volume-trend'">
    <VCardTitle>Premium Volume Trend (12 Months)</VCardTitle>
    <VDivider />
    <VCardText>
      <div v-if="premiumVolume && premiumVolume.length" style="height: 200px; position: relative;">
        <svg viewBox="0 0 400 150" style="width: 100%; height: 100%;">
          <!-- Grid lines -->
          <line v-for="i in 5" :key="'grid-' + i" 
            :x1="0" :y1="i * 30" :x2="400" :y2="i * 30" 
            stroke="#e0e0e0" stroke-width="1" />
          
          <!-- Line path -->
          <polyline
            :points="premiumVolumePoints"
            fill="none"
            stroke="rgb(var(--v-theme-primary))"
            stroke-width="2"
          />
          
          <!-- Data points -->
          <circle
            v-for="(month, idx) in premiumVolume"
            :key="idx"
            :cx="(idx / (premiumVolume.length - 1)) * 380 + 10"
            :cy="150 - ((month.premium / Math.max(...premiumVolume.map(m => m.premium))) * 130 + 10)"
            r="3"
            fill="rgb(var(--v-theme-primary))"
          />
        </svg>
        
        <!-- Labels -->
        <div class="d-flex justify-space-between mt-2">
          <span class="text-body-small">{{ premiumVolume[0]?.label }}</span>
          <span class="text-body-small">{{ premiumVolume[premiumVolume.length - 1]?.label }}</span>
        </div>
      </div>
      <p v-else class="text-body-medium text-medium-emphasis">No data available</p>
    </VCardText>
  </template>

  <!-- Revenue by LOB Chart -->
  <template v-else-if="cardId === 'revenue-by-lob-chart'">
    <VCardTitle>Revenue by Line of Business</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="revenueByLOB?.length">
        <VListItem v-for="(lob, idx) in revenueByLOB" :key="idx">
          <VListItemTitle>{{ lob.name }}</VListItemTitle>
          <template #append>
            <span class="text-primary font-weight-medium">${{ fmt(lob.revenue) }}</span>
          </template>
        </VListItem>
      </VList>
      <p v-else class="text-body-medium text-medium-emphasis">No data available</p>
    </VCardText>
  </template>
  </div>
</template>

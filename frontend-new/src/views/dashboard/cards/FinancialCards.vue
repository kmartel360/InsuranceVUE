<script setup>
defineOptions({
  inheritAttrs: false
})

const props = defineProps({
  cardId: String,
  monthlyEarnings: Object,
  ytdEarnings: Object,
  budgetData: Object,
  commissionPipeline: Object,
  bookValue: Object,
  premiumVolume: Array,
  revenueByLOB: Array,
  formatCurrency: Function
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
          <div class="text-caption text-medium-emphasis">New Business</div>
          <div class="text-h6 text-success">${{ formatCurrency(monthlyEarnings.newbusinesscommission) }}</div>
        </VCol>
        <VCol cols="6">
          <div class="text-caption text-medium-emphasis">Renewals</div>
          <div class="text-h6 text-primary">${{ formatCurrency(monthlyEarnings.renewalcommission) }}</div>
        </VCol>
        <VCol cols="12">
          <VDivider class="my-2" />
          <div class="d-flex justify-space-between align-center">
            <span class="text-body-1 font-weight-medium">Total</span>
            <span class="text-h5">${{ formatCurrency(monthlyEarnings.totalcommission) }}</span>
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
      <div class="text-h4 text-primary mb-2">
        ${{ formatCurrency(ytdEarnings.totalcommission) }}
      </div>
      <div class="text-caption text-medium-emphasis">Total Commission</div>
      <VDivider class="my-3" />
      <div class="d-flex justify-space-between mb-2">
        <span class="text-body-2">New Business:</span>
        <span class="font-weight-medium">${{ formatCurrency(ytdEarnings.newbusinesscommission) }}</span>
      </div>
      <div class="d-flex justify-space-between">
        <span class="text-body-2">Renewals:</span>
        <span class="font-weight-medium">${{ formatCurrency(ytdEarnings.renewalcommission) }}</span>
      </div>
    </VCardText>
    <VCardText v-else class="text-center text-medium-emphasis">
      No data available
    </VCardText>
  </template>

  <!-- Budget Tracker -->
  <template v-else-if="cardId === 'budget-tracker'">
    <VCardTitle>Budget Tracker</VCardTitle>
    <VDivider />
    <VCardText v-if="budgetData">
      <div class="mb-2">
        <div class="d-flex justify-space-between mb-1">
          <span class="text-body-2">Current:</span>
          <span class="font-weight-medium">${{ formatCurrency(budgetData.actual_monthly_revenue) }}</span>
        </div>
        <div class="d-flex justify-space-between mb-2">
          <span class="text-body-2">Target:</span>
          <span class="font-weight-medium">${{ formatCurrency(budgetData.target_monthly_revenue) }}</span>
        </div>
        <VProgressLinear
          :model-value="(budgetData.actual_monthly_revenue / budgetData.target_monthly_revenue) * 100"
          :color="(budgetData.actual_monthly_revenue / budgetData.target_monthly_revenue) >= 1 ? 'success' : 'primary'"
          height="8"
          rounded
        />
      </div>
    </VCardText>
    <VCardText v-else class="text-center text-medium-emphasis">
      No budget set
    </VCardText>
  </template>

  <!-- Commission Pipeline -->
  <template v-else-if="cardId === 'commission-pipeline'">
    <VCardTitle>Commission Pipeline</VCardTitle>
    <VDivider />
    <VCardText v-if="commissionPipeline">
      <div class="text-h4 text-success mb-2">
        ${{ formatCurrency(commissionPipeline.totalExpected) }}
      </div>
      <div class="text-caption text-medium-emphasis">
        From {{ commissionPipeline.count }} quoted policies
      </div>
    </VCardText>
    <VCardText v-else class="text-center text-medium-emphasis">
      No quotes pending
    </VCardText>
  </template>

  <!-- Book Value -->
  <template v-else-if="cardId === 'book-value'">
    <VCardTitle>Book Value</VCardTitle>
    <VDivider />
    <VCardText v-if="bookValue">
      <div class="mb-3">
        <div class="text-caption text-medium-emphasis">Total Premium</div>
        <div class="text-h5">${{ formatCurrency(bookValue.totalPremium) }}</div>
      </div>
      <div class="mb-3">
        <div class="text-caption text-medium-emphasis">Annual Commission</div>
        <div class="text-h5 text-primary">${{ formatCurrency(bookValue.totalCommission) }}</div>
      </div>
      <div class="text-caption text-medium-emphasis">
        {{ bookValue.count }} active policies
      </div>
    </VCardText>
    <VCardText v-else class="text-center text-medium-emphasis">
      Loading...
    </VCardText>
  </template>

  <!-- Premium Volume Trend -->
  <template v-else-if="cardId === 'premium-volume-trend'">
    <VCardTitle>Premium Volume Trend</VCardTitle>
    <VDivider />
    <VCardText>
      <div v-if="premiumVolume.length">
        <div v-for="(month, idx) in premiumVolume" :key="idx" class="mb-2">
          <div class="d-flex justify-space-between mb-1">
            <span class="text-caption">{{ month.label }}</span>
            <span class="text-caption font-weight-medium">${{ formatCurrency(month.premium) }}</span>
          </div>
          <VProgressLinear
            :model-value="(month.premium / Math.max(...premiumVolume.map(m => m.premium))) * 100"
            color="primary"
            height="4"
          />
        </div>
      </div>
      <p v-else class="text-body-2 text-medium-emphasis">No data available</p>
    </VCardText>
  </template>

  <!-- Revenue by LOB Chart -->
  <template v-else-if="cardId === 'revenue-by-lob-chart'">
    <VCardTitle>Revenue by Line of Business</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="revenueByLOB.length">
        <VListItem v-for="(lob, idx) in revenueByLOB" :key="idx">
          <VListItemTitle>{{ lob.name }}</VListItemTitle>
          <template #append>
            <span class="text-primary font-weight-medium">${{ formatCurrency(lob.revenue) }}</span>
          </template>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">No data available</p>
    </VCardText>
  </template>
  </div>
</template>

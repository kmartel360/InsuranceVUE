<script setup lang="ts">
// @ts-nocheck
import { useRouter } from 'vue-router'

defineOptions({
  inheritAttrs: false
})

const router = useRouter()

const props = defineProps({
  cardId: String,
  upcomingRenewals: Array,
  customerTypeBreakdown: Object,
  topCompanies: Array,
  monthOverMonth: Object,
  yearOverYear: Object,
  formatDate: Function,
  formatCurrency: Function
})

const navigateToClient = (customerCode) => {
  router.push(`/clients/${customerCode}`)
}
</script>

<template>
  <div v-bind="$attrs">
  <!-- Upcoming Renewals -->
  <template v-if="cardId === 'upcoming-renewals'">
    <VCardTitle class="d-flex align-center justify-space-between">
      <span>Upcoming Renewals</span>
      <VBtn size="small" variant="text" to="/renewals">View All</VBtn>
    </VCardTitle>
    <VCardSubtitle class="text-body-2">Expiring in next 5 days</VCardSubtitle>
    <VDivider />
    <VCardText>
      <VList v-if="upcomingRenewals.length" lines="two">
        <VListItem
          v-for="policy in upcomingRenewals"
          :key="policy.id"
          class="cursor-pointer"
          @click="navigateToClient(policy.client_customer_code)"
        >
          <VListItemTitle>{{ policy.policy_number }}</VListItemTitle>
          <VListItemSubtitle>
            {{ policy.insurance_company }} • Expires: {{ formatDate(policy.expiry_date) }}
          </VListItemSubtitle>
          <template #append>
            <VChip size="small" color="warning">{{ policy.line_of_business }}</VChip>
          </template>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">No upcoming renewals</p>
    </VCardText>
  </template>

  <!-- Line of Business Breakdown -->
  <template v-else-if="cardId === 'lob-breakdown'">
    <VCardTitle>Customer Type</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="customerTypeBreakdown">
        <VListItem>
          <template #prepend>
            <VIcon icon="lucide:user" color="primary" />
          </template>
          <VListItemTitle>Personal</VListItemTitle>
          <VListItemSubtitle>
            {{ formatCurrency(customerTypeBreakdown.personal?.commission || 0) }} commission
          </VListItemSubtitle>
          <template #append>
            <VChip size="small">{{ customerTypeBreakdown.personal?.count || 0 }}</VChip>
          </template>
        </VListItem>
        <VListItem>
          <template #prepend>
            <VIcon icon="lucide:building" color="success" />
          </template>
          <VListItemTitle>Commercial</VListItemTitle>
          <VListItemSubtitle>
            {{ formatCurrency(customerTypeBreakdown.commercial?.commission || 0) }} commission
          </VListItemSubtitle>
          <template #append>
            <VChip size="small">{{ customerTypeBreakdown.commercial?.count || 0 }}</VChip>
          </template>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">Loading...</p>
    </VCardText>
  </template>

  <!-- Top Insurance Companies -->
  <template v-else-if="cardId === 'top-companies'">
    <VCardTitle>Top Insurance Companies</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="topCompanies && topCompanies.length">
        <VListItem
          v-for="(company, idx) in topCompanies"
          :key="idx"
        >
          <template #prepend>
            <VAvatar :color="['primary', 'success', 'info', 'warning', 'secondary'][idx % 5]" variant="tonal">
              {{ idx + 1 }}
            </VAvatar>
          </template>
          <VListItemTitle>{{ company.name }}</VListItemTitle>
          <VListItemSubtitle>
            {{ formatCurrency(company.premium) }} premium
          </VListItemSubtitle>
          <template #append>
            <VChip size="small">{{ company.count }}</VChip>
          </template>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">Loading...</p>
    </VCardText>
  </template>

  <!-- Month over Month -->
  <template v-else-if="cardId === 'month-over-month'">
    <VCardTitle>Month over Month</VCardTitle>
    <VDivider />
    <VCardText v-if="monthOverMonth">
      <div class="mb-3">
        <div class="text-caption text-medium-emphasis">This Month</div>
        <div class="text-h5">${{ formatCurrency(monthOverMonth.current?.totalcommission) }}</div>
      </div>
      <div class="mb-3">
        <div class="text-caption text-medium-emphasis">Last Month</div>
        <div class="text-body-1">${{ formatCurrency(monthOverMonth.previous?.totalcommission) }}</div>
      </div>
      <VChip
        :color="parseFloat(monthOverMonth.change) >= 0 ? 'success' : 'error'"
        size="small"
      >
        {{ parseFloat(monthOverMonth.change) >= 0 ? '+' : '' }}{{ monthOverMonth.change }}%
      </VChip>
    </VCardText>
    <VCardText v-else class="text-center text-medium-emphasis">
      Loading...
    </VCardText>
  </template>

  <!-- Year over Year -->
  <template v-else-if="cardId === 'year-over-year'">
    <VCardTitle>Year over Year</VCardTitle>
    <VDivider />
    <VCardText v-if="yearOverYear">
      <div class="mb-3">
        <div class="text-caption text-medium-emphasis">This Year</div>
        <div class="text-h5">${{ formatCurrency(yearOverYear.current?.totalcommission) }}</div>
      </div>
      <div class="mb-3">
        <div class="text-caption text-medium-emphasis">Last Year</div>
        <div class="text-body-1">${{ formatCurrency(yearOverYear.previous?.totalcommission) }}</div>
      </div>
      <VChip
        :color="parseFloat(yearOverYear.change) >= 0 ? 'success' : 'error'"
        size="small"
      >
        {{ parseFloat(yearOverYear.change) >= 0 ? '+' : '' }}{{ yearOverYear.change }}%
      </VChip>
    </VCardText>
    <VCardText v-else class="text-center text-medium-emphasis">
      Loading...
    </VCardText>
  </template>
  </div>
</template>

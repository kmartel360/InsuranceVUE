<script setup lang="ts">
import { useRouter } from 'vue-router'

defineOptions({ inheritAttrs: false })

interface Props {
  cardId?: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  upcomingRenewals?: any[]
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  customerTypeBreakdown?: any
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  topCompanies?: any[]
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  monthOverMonth?: any
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  yearOverYear?: any
  formatDate?: (date: string) => string
  formatCurrency?: (amount: number) => string
}

const props = defineProps<Props>()

const router = useRouter()

const navigateToClient = (customerCode: string) => {
  router.push(`/clients/${customerCode}`)
}

const fmt = (n?: number | null): string => props.formatCurrency?.(n ?? 0) ?? ''
const fmtDate = (s?: string | null): string => props.formatDate?.(s ?? '') ?? ''
</script>

<template>
  <div v-bind="$attrs">
  <!-- Upcoming Renewals -->
  <template v-if="cardId === 'upcoming-renewals'">
    <VCardTitle class="d-flex align-center justify-space-between">
      <span>Upcoming Renewals</span>
      <VBtn size="small" variant="text" to="/renewals">View All</VBtn>
    </VCardTitle>
    <VCardSubtitle class="text-body-medium">Expiring in next 5 days</VCardSubtitle>
    <VDivider />
    <VCardText>
      <VList v-if="upcomingRenewals?.length" lines="two">
        <VListItem
          v-for="policy in upcomingRenewals"
          :key="policy.id"
          class="cursor-pointer"
          @click="navigateToClient(policy.client_customer_code)"
        >
          <VListItemTitle>{{ policy.policy_number }}</VListItemTitle>
          <VListItemSubtitle>
            {{ policy.insurance_company }} • Expires: {{ fmtDate(policy.expiry_date) }}
          </VListItemSubtitle>
          <template #append>
            <VChip size="small" color="warning">{{ policy.line_of_business }}</VChip>
          </template>
        </VListItem>
      </VList>
      <p v-else class="text-body-medium text-medium-emphasis">No upcoming renewals</p>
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
            {{ fmt(customerTypeBreakdown?.personal?.commission || 0) }} commission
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
            {{ fmt(customerTypeBreakdown?.commercial?.commission || 0) }} commission
          </VListItemSubtitle>
          <template #append>
            <VChip size="small">{{ customerTypeBreakdown.commercial?.count || 0 }}</VChip>
          </template>
        </VListItem>
      </VList>
      <p v-else class="text-body-medium text-medium-emphasis">Loading...</p>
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
            {{ fmt(company.premium) }} premium
          </VListItemSubtitle>
          <template #append>
            <VChip size="small">{{ company.count }}</VChip>
          </template>
        </VListItem>
      </VList>
      <p v-else class="text-body-medium text-medium-emphasis">Loading...</p>
    </VCardText>
  </template>

  <!-- Month over Month -->
  <template v-else-if="cardId === 'month-over-month'">
    <VCardTitle>Month over Month</VCardTitle>
    <VDivider />
    <VCardText v-if="monthOverMonth">
      <div class="mb-3">
        <div class="text-body-small text-medium-emphasis">This Month</div>
        <div class="text-headline-medium">${{ fmt(monthOverMonth.current?.totalcommission) }}</div>
      </div>
      <div class="mb-3">
        <div class="text-body-small text-medium-emphasis">Last Month</div>
        <div class="text-body-large">${{ fmt(monthOverMonth.previous?.totalcommission) }}</div>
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
        <div class="text-body-small text-medium-emphasis">This Year</div>
        <div class="text-headline-medium">${{ fmt(yearOverYear.current?.totalcommission) }}</div>
      </div>
      <div class="mb-3">
        <div class="text-body-small text-medium-emphasis">Last Year</div>
        <div class="text-body-large">${{ fmt(yearOverYear.previous?.totalcommission) }}</div>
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

<script setup>
defineOptions({
  inheritAttrs: false
})

const props = defineProps({
  cardId: String,
  retentionRate: Object,
  policyGrowth: Object,
  avgPolicyValue: Object,
  clientAcquisition: Object,
  quotesInProgress: Array,
  formatCurrency: Function
})
</script>

<template>
  <div v-bind="$attrs">
  <!-- Retention Rate -->
  <template v-if="cardId === 'retention-rate'">
    <VCardText>
      <div class="d-flex align-center justify-space-between mb-2">
        <VIcon icon="ri-heart-pulse-line" size="40" color="success" />
      </div>
      <h3 class="text-h3">{{ retentionRate?.rate || 0 }}%</h3>
      <p class="text-body-2 mb-0">Retention Rate</p>
      <div class="text-caption text-medium-emphasis mt-1">
        {{ retentionRate?.renewed || 0 }} renewed / {{ (retentionRate?.renewed + retentionRate?.expired) || 0 }} total
      </div>
    </VCardText>
  </template>

  <!-- Policy Growth -->
  <template v-else-if="cardId === 'policy-growth'">
    <VCardText>
      <div class="d-flex align-center justify-space-between mb-2">
        <VIcon icon="ri-stock-line" size="40" color="primary" />
      </div>
      <h3 class="text-h3" :class="policyGrowth?.net >= 0 ? 'text-success' : 'text-error'">
        {{ policyGrowth?.net >= 0 ? '+' : '' }}{{ policyGrowth?.net || 0 }}
      </h3>
      <p class="text-body-2 mb-0">Net Growth</p>
      <div class="text-caption text-medium-emphasis mt-1">
        {{ policyGrowth?.active || 0 }} active, {{ policyGrowth?.cancelled || 0 }} cancelled
      </div>
    </VCardText>
  </template>

  <!-- Average Policy Value -->
  <template v-else-if="cardId === 'avg-policy-value'">
    <VCardText>
      <div class="d-flex align-center justify-space-between mb-2">
        <VIcon icon="ri-calculator-line" size="40" color="warning" />
      </div>
      <h3 class="text-h3">${{ formatCurrency(avgPolicyValue?.average || 0) }}</h3>
      <p class="text-body-2 mb-0">Avg Policy Value</p>
      <div class="text-caption text-medium-emphasis mt-1">
        Based on {{ avgPolicyValue?.count || 0 }} policies
      </div>
    </VCardText>
  </template>

  <!-- Client Acquisition -->
  <template v-else-if="cardId === 'client-acquisition'">
    <VCardText>
      <div class="d-flex align-center justify-space-between mb-2">
        <VIcon icon="ri-user-follow-line" size="40" color="info" />
      </div>
      <h3 class="text-h3">{{ clientAcquisition?.thisMonth || 0 }}</h3>
      <p class="text-body-2 mb-0">New This Month</p>
      <div class="text-caption text-medium-emphasis mt-1">
        {{ clientAcquisition?.total || 0 }} total clients
      </div>
    </VCardText>
  </template>

  <!-- Quotes in Progress -->
  <template v-else-if="cardId === 'quotes-progress'">
    <VCardTitle>Active Quotes</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="quotesInProgress.length" density="compact">
        <VListItem v-for="quote in quotesInProgress" :key="quote.id">
          <VListItemTitle class="text-body-2">{{ quote.policy_number }}</VListItemTitle>
          <VListItemSubtitle class="text-caption">
            {{ quote.customer_code }} • ${{ formatCurrency(quote.commission) }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">No active quotes</p>
    </VCardText>
  </template>
  </div>
</template>

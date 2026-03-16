<script setup lang="ts">
defineOptions({ inheritAttrs: false })

interface Props {
  cardId?: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  retentionRate?: any
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  policyGrowth?: any
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  avgPolicyValue?: any
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  clientAcquisition?: any
  formatCurrency?: (amount: number) => string
}

const props = defineProps<Props>()
const fmt = (n?: number | null): string => props.formatCurrency?.(n ?? 0) ?? ''
</script>

<template>
  <div v-bind="$attrs">
  <!-- Retention Rate -->
  <template v-if="cardId === 'retention-rate'">
    <VCardText>
      <div class="d-flex align-center justify-space-between mb-2">
        <VIcon icon="lucide:activity" size="40" color="success" />
      </div>
      <h3 class="text-display-small">{{ retentionRate?.rate || 0 }}%</h3>
      <p class="text-body-medium mb-0">Retention Rate</p>
      <div class="text-body-small text-medium-emphasis mt-1">
        {{ retentionRate?.renewed || 0 }} renewed / {{ retentionRate?.total || 0 }} up for renewal (12 mo)
      </div>
    </VCardText>
  </template>

  <!-- Policy Growth -->
  <template v-else-if="cardId === 'policy-growth'">
    <VCardText>
      <div class="d-flex align-center justify-space-between mb-2">
        <VIcon icon="lucide:trending-up" size="40" color="primary" />
      </div>
      <h3 class="text-display-small" :class="policyGrowth?.net >= 0 ? 'text-success' : 'text-error'">
        {{ policyGrowth?.net >= 0 ? '+' : '' }}{{ policyGrowth?.net || 0 }}
      </h3>
      <p class="text-body-medium mb-0">Net Growth</p>
      <div class="text-body-small text-medium-emphasis mt-1">
        {{ policyGrowth?.active || 0 }} active, {{ policyGrowth?.cancelled || 0 }} cancelled
      </div>
    </VCardText>
  </template>

  <!-- Average Policy Value -->
  <template v-else-if="cardId === 'avg-policy-value'">
    <VCardText>
      <div class="d-flex align-center justify-space-between mb-2">
        <VIcon icon="lucide:calculator" size="40" color="warning" />
      </div>
      <div class="d-flex align-center justify-space-between">
        <div>
          <h3 class="text-headline-large">${{ fmt(avgPolicyValue?.avg_premium || 0) }}</h3>
          <p class="text-body-small mb-0">Avg Premium</p>
        </div>
        <VDivider vertical class="mx-3" />
        <div>
          <h3 class="text-headline-large">${{ fmt(avgPolicyValue?.avg_commission || 0) }}</h3>
          <p class="text-body-small mb-0">Avg Commission</p>
        </div>
      </div>
      <div class="text-body-small text-medium-emphasis mt-3">
        Based on {{ avgPolicyValue?.count || 0 }} active policies
      </div>
    </VCardText>
  </template>

  <!-- Client Acquisition -->
  <template v-else-if="cardId === 'client-acquisition'">
    <VCardText>
      <div class="d-flex align-center justify-space-between mb-2">
        <VIcon icon="lucide:user-check" size="40" color="info" />
      </div>
      <h3 class="text-display-small">{{ clientAcquisition?.thisMonth || 0 }}</h3>
      <p class="text-body-medium mb-0">New This Month</p>
      <div class="text-body-small text-medium-emphasis mt-1">
        {{ clientAcquisition?.total || 0 }} total clients
      </div>
    </VCardText>
  </template>
  </div>
</template>

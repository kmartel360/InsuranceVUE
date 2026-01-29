<script setup>
defineOptions({
  inheritAttrs: false
})

const props = defineProps({
  cardId: String,
  recentClients: Array,
  birthdaysThisMonth: Array,
  policyAnniversaries: Array,
  crossSellOpportunities: Array,
  inactiveClients: Array,
  vipClients: Array,
  formatDate: Function,
  formatCurrency: Function
})
</script>

<template>
  <div v-bind="$attrs">
  <!-- Recent Clients -->
  <template v-if="cardId === 'recent-clients'">
    <VCardTitle class="d-flex align-center justify-space-between">
      <span>Recent Clients</span>
      <VBtn size="small" variant="text" to="/clients">View All</VBtn>
    </VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="recentClients.length" lines="two">
        <VListItem
          v-for="client in recentClients"
          :key="client.id"
          :to="`/clients/${client.customer_code}`"
        >
          <VListItemTitle>{{ client.name }}</VListItemTitle>
          <VListItemSubtitle>
            {{ client.customer_code }} • {{ client.city }}, {{ client.province }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">No clients yet</p>
    </VCardText>
  </template>

  <!-- Birthdays This Month -->
  <template v-else-if="cardId === 'birthdays-month'">
    <VCardTitle class="d-flex align-center justify-space-between">
      <span>Birthdays This Month</span>
      <VChip size="small">{{ birthdaysThisMonth.length }}</VChip>
    </VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="birthdaysThisMonth.length" density="compact">
        <VListItem v-for="client in birthdaysThisMonth" :key="client.id">
          <VListItemTitle class="text-body-2">{{ client.name }}</VListItemTitle>
          <VListItemSubtitle class="text-caption">
            {{ formatDate(client.date_of_birth) }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">No birthdays this month</p>
    </VCardText>
  </template>

  <!-- Policy Anniversaries -->
  <template v-else-if="cardId === 'policy-anniversaries'">
    <VCardTitle>Policy Anniversaries</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="policyAnniversaries.length" density="compact">
        <VListItem v-for="policy in policyAnniversaries" :key="policy.id">
          <VListItemTitle class="text-body-2">{{ policy.policy_number }}</VListItemTitle>
          <VListItemSubtitle class="text-caption">
            {{ policy.customer_code }} • {{ formatDate(policy.effective_date) }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">No anniversaries this month</p>
    </VCardText>
  </template>

  <!-- Cross-Sell Opportunities -->
  <template v-else-if="cardId === 'cross-sell-opportunities'">
    <VCardTitle>Cross-Sell Opportunities</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="crossSellOpportunities.length" density="compact">
        <VListItem v-for="client in crossSellOpportunities" :key="client.id">
          <VListItemTitle class="text-body-2">{{ client.name }}</VListItemTitle>
          <VListItemSubtitle class="text-caption">
            {{ client.customer_code }} • Only 1 policy
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">No opportunities found</p>
    </VCardText>
  </template>

  <!-- Inactive Clients -->
  <template v-else-if="cardId === 'inactive-clients'">
    <VCardTitle>Inactive Clients</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="inactiveClients.length" density="compact">
        <VListItem v-for="client in inactiveClients" :key="client.id">
          <VListItemTitle class="text-body-2">{{ client.name }}</VListItemTitle>
          <VListItemSubtitle class="text-caption">
            {{ client.customer_code }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">All clients active</p>
    </VCardText>
  </template>

  <!-- VIP Clients -->
  <template v-else-if="cardId === 'vip-clients'">
    <VCardTitle>VIP Clients</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="vipClients.length">
        <VListItem v-for="client in vipClients" :key="client.customer_code">
          <template #prepend>
            <VIcon icon="ri-vip-crown-line" color="warning" />
          </template>
          <VListItemTitle>{{ client.name || client.customer_code }}</VListItemTitle>
          <template #append>
            <span class="text-warning font-weight-medium">${{ formatCurrency(client.revenue) }}</span>
          </template>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">Loading...</p>
    </VCardText>
  </template>
  </div>
</template>

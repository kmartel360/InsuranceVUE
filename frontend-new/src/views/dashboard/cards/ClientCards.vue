<script setup lang="ts">
import { useRouter } from 'vue-router'

defineOptions({ inheritAttrs: false })

interface Props {
  cardId?: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  recentClients?: any[]
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  inactiveClients?: any[]
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  vipClients?: any[]
  formatDate?: (date: string) => string
  formatCurrency?: (amount: number) => string
}

const props = defineProps<Props>()

const router = useRouter()

const navigateToClient = (customerCode: string) => {
  router.push(`/clients/${customerCode}`)
}

const fmt = (n?: number | null): string => props.formatCurrency?.(n ?? 0) ?? ''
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
      <VList v-if="recentClients?.length" lines="two">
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
      <p v-else class="text-body-medium text-medium-emphasis">No clients yet</p>
    </VCardText>
  </template>

  <!-- Inactive Clients -->
  <template v-else-if="cardId === 'inactive-clients'">
    <VCardTitle>Inactive Clients</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="inactiveClients?.length" density="compact">
        <VListItem 
          v-for="client in inactiveClients" 
          :key="client.id"
          class="cursor-pointer"
          @click="navigateToClient(client.customer_code)"
        >
          <VListItemTitle class="text-body-medium">{{ client.name }}</VListItemTitle>
          <VListItemSubtitle class="text-body-small">
            {{ client.customer_code }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-medium text-medium-emphasis">All clients active</p>
    </VCardText>
  </template>

  <!-- VIP Clients -->
  <template v-else-if="cardId === 'vip-clients'">
    <VCardTitle>VIP Clients</VCardTitle>
    <VCardSubtitle class="text-body-medium">Clients with over $15,000 in premium</VCardSubtitle>
    <VDivider />
    <VCardText>
      <VList v-if="vipClients?.length">
        <VListItem 
          v-for="client in vipClients" 
          :key="client.customer_code"
          class="cursor-pointer"
          @click="navigateToClient(client.customer_code)"
        >
          <template #prepend>
            <VIcon icon="lucide:crown" color="warning" />
          </template>
          <VListItemTitle>{{ client.name || client.customer_code }}</VListItemTitle>
          <template #append>
            <span class="text-warning font-weight-medium">${{ fmt(client.totalPremium) }}</span>
          </template>
        </VListItem>
      </VList>
      <p v-else class="text-body-medium text-medium-emphasis">No VIP clients found</p>
    </VCardText>
  </template>
  </div>
</template>

<script setup lang="ts">
defineOptions({ inheritAttrs: false })

interface Stats {
  totalClients?: number
  totalPolicies?: number
  openActivities?: number
  overdueActivities?: number
  [key: string]: unknown
}

interface Props {
  cardId?: string
  stats?: Stats
}

defineProps<Props>()
</script>

<template>
  <div v-bind="$attrs">
  <VCardText>
    <div class="d-flex align-center justify-space-between mb-2">
      <VIcon
        v-if="cardId === 'stats-clients'"
        icon="lucide:users"
        size="40"
        color="primary"
      />
      <VIcon
        v-else-if="cardId === 'stats-policies'"
        icon="lucide:files"
        size="40"
        color="success"
      />
      <VIcon
        v-else-if="cardId === 'stats-activities'"
        icon="lucide:activity"
        size="40"
        color="warning"
      />
      <VIcon
        v-else-if="cardId === 'stats-activity'"
        icon="lucide:alarm-clock"
        size="40"
        color="error"
      />
    </div>
    <h3 class="text-display-small">
      <template v-if="cardId === 'stats-clients'">
        {{ stats?.totalClients }}
      </template>
      <template v-else-if="cardId === 'stats-policies'">
        {{ stats?.totalPolicies }}
      </template>
      <template v-else-if="cardId === 'stats-activities'">
        {{ stats?.openActivities }}
      </template>
      <template v-else-if="cardId === 'stats-activity'">
        {{ stats?.overdueFollowups }}
      </template>
    </h3>
    <p class="text-body-medium mb-0">
      <template v-if="cardId === 'stats-clients'">
        Total Clients
      </template>
      <template v-else-if="cardId === 'stats-policies'">
        Active Policies
      </template>
      <template v-else-if="cardId === 'stats-activities'">
        Open Activities
      </template>
      <template v-else-if="cardId === 'stats-activity'">
        Overdue Follow-ups
      </template>
    </p>
    <div class="text-body-small text-medium-emphasis mt-1">
      <template v-if="cardId === 'stats-clients'">
        {{ stats?.activeClients }} active
      </template>
      <template v-else-if="cardId === 'stats-policies'">
        {{ stats?.activePolicies }} active
      </template>
    </div>
  </VCardText>
  </div>
</template>

<script setup>
defineOptions({
  inheritAttrs: false
})

const props = defineProps({
  cardId: String,
  stats: Object
})
</script>

<template>
  <div v-bind="$attrs">
  <VCardText>
    <div class="d-flex align-center justify-space-between mb-2">
      <VIcon
        v-if="cardId === 'stats-clients'"
        icon="ri-group-line"
        size="40"
        color="primary"
      />
      <VIcon
        v-else-if="cardId === 'stats-policies'"
        icon="ri-file-list-3-line"
        size="40"
        color="success"
      />
      <VIcon
        v-else-if="cardId === 'stats-todos'"
        icon="ri-checkbox-circle-line"
        size="40"
        color="warning"
      />
      <VIcon
        v-else-if="cardId === 'stats-activity'"
        icon="ri-line-chart-line"
        size="40"
        color="info"
      />
    </div>
    <h3 class="text-h3">
      <template v-if="cardId === 'stats-clients'">
        {{ stats.totalClients }}
      </template>
      <template v-else-if="cardId === 'stats-policies'">
        {{ stats.totalPolicies }}
      </template>
      <template v-else-if="cardId === 'stats-todos'">
        {{ stats.pendingTodos }}
      </template>
      <template v-else-if="cardId === 'stats-activity'">
        {{ stats.urgentTodos }}
      </template>
    </h3>
    <p class="text-body-2 mb-0">
      <template v-if="cardId === 'stats-clients'">
        Total Clients
      </template>
      <template v-else-if="cardId === 'stats-policies'">
        Active Policies
      </template>
      <template v-else-if="cardId === 'stats-todos'">
        Pending Tasks
      </template>
      <template v-else-if="cardId === 'stats-activity'">
        Urgent Priority
      </template>
    </p>
    <div class="text-caption text-medium-emphasis mt-1">
      <template v-if="cardId === 'stats-clients'">
        {{ stats.activeClients }} active
      </template>
      <template v-else-if="cardId === 'stats-policies'">
        {{ stats.activePolicies }} active
      </template>
    </div>
  </VCardText>
  </div>
</template>

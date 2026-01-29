<script setup>
import { useRouter } from 'vue-router'

defineOptions({
  inheritAttrs: false
})

const router = useRouter()

const props = defineProps({
  cardId: String,
  recentTodos: Array,
  urgentTodos: Array,
  recentDocuments: Array,
  policyTransactions: Array,
  priorityColor: Function,
  formatDate: Function
})

const navigateToClient = (customerCode) => {
  router.push(`/clients/${customerCode}`)
}
</script>

<template>
  <div v-bind="$attrs">
  <!-- Pending Todos -->
  <template v-if="cardId === 'pending-todos'">
    <VCardTitle class="d-flex align-center justify-space-between">
      <span>Pending Todos</span>
      <VBtn size="small" variant="text" to="/todos">View All</VBtn>
    </VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="recentTodos.length" lines="two">
        <VListItem
          v-for="todo in recentTodos"
          :key="todo.id"
          class="cursor-pointer"
          @click="navigateToClient(todo.client_customer_code)"
        >
          <VListItemTitle>{{ todo.note }}</VListItemTitle>
          <VListItemSubtitle>
            {{ todo.client_customer_code }}
          </VListItemSubtitle>
          <template #append>
            <VChip
              size="small"
              :color="priorityColor(todo.priority)"
            >
              {{ todo.priority }}
            </VChip>
          </template>
        </VListItem>
      </VList>
      <p
        v-else
        class="text-body-2 text-medium-emphasis"
      >
        No pending todos
      </p>
    </VCardText>
  </template>

  <!-- Urgent Todos -->
  <template v-else-if="cardId === 'urgent-todos'">
    <VCardTitle class="d-flex align-center">
      <VIcon icon="ri-alarm-warning-line" color="error" class="me-2" />
      Urgent Tasks
    </VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="urgentTodos.length" density="compact">
        <VListItem
          v-for="todo in urgentTodos"
          :key="todo.id"
          class="cursor-pointer"
          @click="navigateToClient(todo.client_customer_code)"
        >
          <VListItemTitle class="text-body-2">{{ todo.note }}</VListItemTitle>
          <VListItemSubtitle class="text-caption">
            {{ todo.client_customer_code }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <div v-else class="text-center py-4">
        <VIcon icon="ri-checkbox-circle-line" size="32" color="success" />
        <div class="text-caption mt-2">No urgent tasks</div>
      </div>
    </VCardText>
  </template>

  <!-- Recent Documents -->
  <template v-else-if="cardId === 'recent-documents'">
    <VCardTitle class="d-flex align-center justify-space-between">
      <span>Recent Documents</span>
      <VBtn size="small" variant="text" to="/documents">View All</VBtn>
    </VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="recentDocuments.length" lines="two">
        <VListItem v-for="doc in recentDocuments" :key="doc.id">
          <template #prepend>
            <VIcon icon="ri-file-text-line" />
          </template>
          <VListItemTitle class="text-body-2">{{ doc.file_name }}</VListItemTitle>
          <VListItemSubtitle class="text-caption">
            {{ doc.customer_code }} • {{ formatDate(doc.upload_date) }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">No documents yet</p>
    </VCardText>
  </template>

  <!-- Recent Policy Transactions -->
  <template v-else-if="cardId === 'policy-transactions'">
    <VCardTitle>Recent Policy Transactions</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="policyTransactions.length" lines="two">
        <VListItem 
          v-for="event in policyTransactions" 
          :key="event.id"
          class="cursor-pointer"
          @click="navigateToClient(event.customer_code)"
        >
          <template #prepend>
            <VIcon
              icon="ri-history-line"
              size="20"
            />
          </template>
          <VListItemTitle class="text-body-2">
            {{ event.policy_number }}
          </VListItemTitle>
          <VListItemSubtitle class="text-caption">
            {{ event.event_type }} • {{ formatDate(event.event_date) }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">No recent transactions</p>
    </VCardText>
  </template>
  </div>
</template>

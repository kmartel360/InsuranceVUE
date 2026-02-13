<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { clientApi, policyApi, todoApi } from '@/services/api'
import { formatDate } from '@/utils/dateFormat'
import type { Client, TodoItem } from '@/types'

interface DashboardStats {
  totalClients: number
  activeClients: number
  totalPolicies: number
  activePolicies: number
  pendingTodos: number
  urgentTodos: number
}

type PriorityColor = 'error' | 'warning' | 'info' | 'default'

const loading = ref<boolean>(true)

const stats = ref<DashboardStats>({
  totalClients: 0,
  activeClients: 0,
  totalPolicies: 0,
  activePolicies: 0,
  pendingTodos: 0,
  urgentTodos: 0,
})

const recentClients = ref<Client[]>([])
const recentTodos = ref<TodoItem[]>([])

onMounted(async () => {
  loading.value = true
  try {
    // Load stats
    const [clientsRes, policiesRes, todosRes] = await Promise.all([
      clientApi.getAll({ page: 1, limit: 5 }),
      policyApi.getAll({ page: 1, limit: 5 }),
      todoApi.getAll({ page: 1, limit: 5, 'filter[completed_eq]': false }),
    ])

    // Calculate stats
    stats.value.totalClients = clientsRes.data.total || 0
    stats.value.totalPolicies = policiesRes.data.total || 0
    stats.value.pendingTodos = todosRes.data.total || 0

    // Get recent data
    recentClients.value = clientsRes.data.data || []
    recentTodos.value = todosRes.data.data || []

    // Count active clients
    const activeClientsRes = await clientApi.getAll({ 
      page: 1, 
      limit: 1,
      'filter[active_eq]': true 
    })

    stats.value.activeClients = activeClientsRes.data.total || 0

    // Count active policies
    const activePoliciesRes = await policyApi.getAll({ 
      page: 1, 
      limit: 1,
      'filter[is_active_eq]': true 
    })

    stats.value.activePolicies = activePoliciesRes.data.total || 0

    // Count urgent todos
    const urgentTodosRes = await todoApi.getAll({ 
      page: 1, 
      limit: 1,
      'filter[completed_eq]': false,
      'filter[priority_eq]': 'urgent'
    })

    stats.value.urgentTodos = urgentTodosRes.data.total || 0

  } catch (error) {
    console.error('Error loading dashboard:', error)
  } finally {
    loading.value = false
  }
})

const priorityColor = (priority: string): PriorityColor => {
  const colors: Record<string, PriorityColor> = {
    urgent: 'error',
    high: 'warning',
    normal: 'info',
    low: 'default',
  }

  return colors[priority] || 'default'
}
</script>

<template>
  <div>
    <VRow>
      <!-- Page Header -->
      <VCol cols="12">
        <h2 class="text-h4 mb-2">
          Dashboard
        </h2>
        <p class="text-body-1 text-medium-emphasis">
          Welcome to your Insurance Client Management System
        </p>
      </VCol>

      <!-- Stats Cards -->
      <VCol
        cols="12"
        sm="6"
        md="3"
      >
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon
                icon="ri-group-line"
                size="40"
                color="primary"
              />
            </div>
            <h3 class="text-h3">
              {{ stats.totalClients }}
            </h3>
            <p class="text-body-2 mb-0">
              Total Clients
            </p>
            <p class="text-caption text-success">
              {{ stats.activeClients }} active
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <VCol
        cols="12"
        sm="6"
        md="3"
      >
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon
                icon="ri-file-text-line"
                size="40"
                color="success"
              />
            </div>
            <h3 class="text-h3">
              {{ stats.totalPolicies }}
            </h3>
            <p class="text-body-2 mb-0">
              Total Policies
            </p>
            <p class="text-caption text-success">
              {{ stats.activePolicies }} active
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <VCol
        cols="12"
        sm="6"
        md="3"
      >
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon
                icon="ri-checkbox-circle-line"
                size="40"
                color="warning"
              />
            </div>
            <h3 class="text-h3">
              {{ stats.pendingTodos }}
            </h3>
            <p class="text-body-2 mb-0">
              Pending Todos
            </p>
            <p class="text-caption text-error">
              {{ stats.urgentTodos }} urgent
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <VCol
        cols="12"
        sm="6"
        md="3"
      >
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon
                icon="ri-line-chart-line"
                size="40"
                color="info"
              />
            </div>
            <h3 class="text-h3">
              {{ Math.round((stats.activeClients / stats.totalClients) * 100) || 0 }}%
            </h3>
            <p class="text-body-2 mb-0">
              Client Activity
            </p>
            <p class="text-caption text-medium-emphasis">
              Active vs Total
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <!-- Recent Clients -->
      <VCol
        cols="12"
        md="6"
      >
        <VCard>
          <VCardTitle class="d-flex align-center justify-space-between">
            <span>Recent Clients</span>
            <VBtn
              size="small"
              variant="text"
              to="/clients"
            >
              View All
            </VBtn>
          </VCardTitle>
          <VDivider />
          <VCardText>
            <VList
              v-if="recentClients.length"
              lines="two"
            >
              <VListItem
                v-for="client in recentClients"
                :key="client.id"
                :to="`/clients/${client.customer_code}`"
              >
                <VListItemTitle>{{ `${client.first_name} ${client.last_name}` }}</VListItemTitle>
                <VListItemSubtitle>
                  {{ client.customer_code }} • {{ client.email || 'No email' }}
                </VListItemSubtitle>
                <template #append>
                  <VChip
                    color="success"
                    size="small"
                  >
                    Active
                  </VChip>
                </template>
              </VListItem>
            </VList>
            <VProgressCircular
              v-else-if="loading"
              indeterminate
              color="primary"
            />
            <p
              v-else
              class="text-body-2 text-medium-emphasis"
            >
              No clients found
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <!-- Recent Todos -->
      <VCol
        cols="12"
        md="6"
      >
        <VCard>
          <VCardTitle class="d-flex align-center justify-space-between">
            <span>Pending Todos</span>
            <VBtn
              size="small"
              variant="text"
              to="/todos"
            >
              View All
            </VBtn>
          </VCardTitle>
          <VDivider />
          <VCardText>
            <VList
              v-if="recentTodos.length"
              lines="two"
            >
              <VListItem
                v-for="todo in recentTodos"
                :key="todo.id"
              >
                <VListItemTitle>{{ todo.note }}</VListItemTitle>
                <VListItemSubtitle>
                  Client: {{ todo.client_customer_code }}
                  <span v-if="todo.follow_up_date">
                    • Due: {{ formatDate(todo.follow_up_date) }}
                  </span>
                </VListItemSubtitle>
                <template #append>
                  <VChip
                    :color="priorityColor(todo.priority)"
                    size="small"
                  >
                    {{ todo.priority }}
                  </VChip>
                </template>
              </VListItem>
            </VList>
            <VProgressCircular
              v-else-if="loading"
              indeterminate
              color="primary"
            />
            <p
              v-else
              class="text-body-2 text-medium-emphasis"
            >
              No pending todos
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <!-- Quick Actions -->
      <VCol cols="12">
        <VCard>
          <VCardTitle>Quick Actions</VCardTitle>
          <VDivider />
          <VCardText>
            <VRow>
              <VCol
                cols="12"
                sm="6"
                md="3"
              >
                <VBtn
                  block
                  color="primary"
                  to="/clients"
                >
                  <VIcon
                    start
                    icon="ri-user-add-line"
                  />
                  Add Client
                </VBtn>
              </VCol>
              <VCol
                cols="12"
                sm="6"
                md="3"
              >
                <VBtn
                  block
                  color="success"
                  to="/policies"
                >
                  <VIcon
                    start
                    icon="ri-file-add-line"
                  />
                  Add Policy
                </VBtn>
              </VCol>
              <VCol
                cols="12"
                sm="6"
                md="3"
              >
                <VBtn
                  block
                  color="warning"
                  to="/todos"
                >
                  <VIcon
                    start
                    icon="ri-add-circle-line"
                  />
                  Add Todo
                </VBtn>
              </VCol>
              <VCol
                cols="12"
                sm="6"
                md="3"
              >
                <VBtn
                  block
                  color="info"
                  to="/clients"
                >
                  <VIcon
                    start
                    icon="ri-search-line"
                  />
                  Search Clients
                </VBtn>
              </VCol>
            </VRow>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>
  </div>
</template>
 
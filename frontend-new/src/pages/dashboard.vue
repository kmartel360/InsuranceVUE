<script setup lang="ts">
import { ref, onMounted } from 'vue'
import activitiesApi from '@/services/activitiesApi'
import { clientApi, policyApi } from '@/services/api'
import { formatDate } from '@/utils/dateFormat'
import type { Client } from '@/types'

interface DashboardStats {
  totalClients: number
  activeClients: number
  totalPolicies: number
  activePolicies: number
  openActivities: number
  overdueFollowups: number
}

type PriorityColor = 'error' | 'warning' | 'info' | 'default'

const loading = ref<boolean>(true)

const stats = ref<DashboardStats>({
  totalClients: 0,
  activeClients: 0,
  totalPolicies: 0,
  activePolicies: 0,
  openActivities: 0,
  overdueFollowups: 0,
})

const recentClients = ref<Client[]>([])
const recentActivities = ref<any[]>([])

onMounted(async () => {
  loading.value = true
  try {
    // Load stats
    const [clientsRes, policiesRes, recentActivitiesRes] = await Promise.all([
      clientApi.getAll({ page: 1, limit: 5 }),
      policyApi.getAll({ page: 1, limit: 5 }),
      activitiesApi.getAll({ page: 1, per_page: 5, 'filter[status_eq]': 'open', sort: 'follow_up_date', order: 'asc' }),
    ])

    // Calculate stats
    stats.value.totalClients = clientsRes.data.total || 0
    stats.value.totalPolicies = policiesRes.data.total || 0
    stats.value.openActivities = recentActivitiesRes.data.total || 0

    // Get recent data
    recentClients.value = clientsRes.data.data || []
    recentActivities.value = recentActivitiesRes.data.data || []

    const [activeClientsRes, activePoliciesRes, overdueActivitiesRes] = await Promise.all([
      clientApi.getAll({ page: 1, limit: 1, 'filter[active_eq]': true }),
      policyApi.getAll({ page: 1, limit: 1, 'filter[is_active_eq]': true }),
      activitiesApi.getAll({ page: 1, per_page: 1, 'filter[status_eq]': 'open', 'filter[overdue]': 'true' }),
    ])

    stats.value.activeClients = activeClientsRes.data.total || 0
    stats.value.activePolicies = activePoliciesRes.data.total || 0
    stats.value.overdueFollowups = overdueActivitiesRes.data.total || 0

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
        <h2 class="text-headline-large mb-2">
          Dashboard
        </h2>
        <p class="text-body-large text-medium-emphasis">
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
                icon="lucide:users"
                size="40"
                color="primary"
              />
            </div>
            <h3 class="text-display-small">
              {{ stats.totalClients }}
            </h3>
            <p class="text-body-medium mb-0">
              Total Clients
            </p>
            <p class="text-body-small text-success">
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
                icon="lucide:file-text"
                size="40"
                color="success"
              />
            </div>
            <h3 class="text-display-small">
              {{ stats.totalPolicies }}
            </h3>
            <p class="text-body-medium mb-0">
              Total Policies
            </p>
            <p class="text-body-small text-success">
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
                icon="lucide:check-circle"
                size="40"
                color="warning"
              />
            </div>
            <h3 class="text-display-small">
              {{ stats.openActivities }}
            </h3>
            <p class="text-body-medium mb-0">
              Open Activities
            </p>
            <p class="text-body-small text-error">
              {{ stats.overdueFollowups }} overdue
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
                icon="lucide:trending-up"
                size="40"
                color="info"
              />
            </div>
            <h3 class="text-display-small">
              {{ Math.round((stats.activeClients / stats.totalClients) * 100) || 0 }}%
            </h3>
            <p class="text-body-medium mb-0">
              Client Activity
            </p>
            <p class="text-body-small text-medium-emphasis">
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
              class="text-body-medium text-medium-emphasis"
            >
              No clients found
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <!-- Recent Activities -->
      <VCol
        cols="12"
        md="6"
      >
        <VCard>
          <VCardTitle class="d-flex align-center justify-space-between">
            <span>Recent Activities</span>
            <VBtn
              size="small"
              variant="text"
              to="/activities"
            >
              View All
            </VBtn>
          </VCardTitle>
          <VDivider />
          <VCardText>
            <VList
              v-if="recentActivities.length"
              lines="two"
            >
              <VListItem
                v-for="activity in recentActivities"
                :key="activity.id"
                :to="`/clients/${activity.client_customer_code}`"
              >
                <VListItemTitle>{{ activity.title }}</VListItemTitle>
                <VListItemSubtitle>
                  {{ activity.client_customer_code }}
                  <span v-if="activity.follow_up_date">
                    • Due: {{ formatDate(activity.follow_up_date) }}
                  </span>
                </VListItemSubtitle>
                <template #append>
                  <VChip
                    :color="priorityColor(activity.priority)"
                    size="small"
                  >
                    {{ activity.priority }}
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
              class="text-body-medium text-medium-emphasis"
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
                    icon="lucide:user-plus"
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
                    icon="lucide:file-plus"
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
                    icon="lucide:circle-plus"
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
                    icon="lucide:search"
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
 
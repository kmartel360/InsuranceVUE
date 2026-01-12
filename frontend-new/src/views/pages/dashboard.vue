<script setup>
import { ref, onMounted, watch } from 'vue'
import { clientApi, policyApi, todoApi } from '@/services/api'
import axios from 'axios'

const loading = ref(true)
const financialLoading = ref(false)

const stats = ref({
  totalClients: 0,
  activeClients: 0,
  totalPolicies: 0,
  activePolicies: 0,
  pendingTodos: 0,
  urgentTodos: 0,
})

const financialStats = ref({
  newbusinesspremium: 0,
  newbusinesscommission: 0,
  renewalpremium: 0,
  renewalcommission: 0,
  totalpremium: 0,
  totalcommission: 0,
})

const selectedMonth = ref('')

const recentClients = ref([])
const recentTodos = ref([])

// Initialize to current month
onMounted(async () => {
  const today = new Date()
  selectedMonth.value = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}`
  
  await loadDashboard()
})

// Watch for month changes
watch(selectedMonth, () => {
  loadFinancialStats()
})

const loadFinancialStats = async () => {
  if (!selectedMonth.value) return
  
  financialLoading.value = true
  try {
    const response = await axios.get(`/api/dashboard/stats?month=${selectedMonth.value}`)
    financialStats.value = response.data
  } catch (error) {
    console.error('Error loading financial stats:', error)
  } finally {
    financialLoading.value = false
  }
}

const loadDashboard = async () => {
  loading.value = true
  try {
    // Load stats
    const [clientsRes, policiesRes, todosRes] = await Promise.all([
      clientApi.getAll({ page: 1, limit: 5, sort: 'created_at', order: 'desc' }),
      policyApi.getAll({ page: 1, limit: 5 }),
      todoApi.getAll({ page: 1, limit: 5, 'filter[completed_eq]': false }),
    ])

    // Calculate stats
    if (clientsRes.data.meta) {
      stats.value.totalClients = clientsRes.data.meta.total || 0
    }
    
    if (policiesRes.data.meta) {
      stats.value.totalPolicies = policiesRes.data.meta.total || 0
    }
    
    if (todosRes.data.meta) {
      stats.value.pendingTodos = todosRes.data.meta.total || 0
    }

    // Get recent data
    recentClients.value = clientsRes.data.data || []
    recentTodos.value = todosRes.data.data || []

    // Count active clients
    const activeClientsRes = await clientApi.getAll({ 
      page: 1, 
      per_page: 1,
      'filter[active_eq]': true 
    })

    if (activeClientsRes.data.meta) {
      stats.value.activeClients = activeClientsRes.data.meta.total || 0
    }

    // Count active policies
    const activePoliciesRes = await policyApi.getAll({ 
      page: 1, 
      per_page: 1,
      'filter[is_active_eq]': true 
    })

    if (activePoliciesRes.data.meta) {
      stats.value.activePolicies = activePoliciesRes.data.meta.total || 0
    }

    // Count urgent todos
    const urgentTodosRes = await todoApi.getAll({ 
      page: 1, 
      per_page: 1,
      'filter[completed_eq]': false,
      'filter[priority_eq]': 'urgent'
    })

    if (urgentTodosRes.data.meta) {
      stats.value.urgentTodos = urgentTodosRes.data.meta.total || 0
    }

  } catch (error) {
    console.error('Error loading dashboard:', error)
  } finally {
    loading.value = false
  }
  
  // Load financial stats
  await loadFinancialStats()
}

const priorityColor = priority => {
  const colors = {
    urgent: 'error',
    high: 'warning',
    normal: 'info',
    low: 'default',
  }

  return colors[priority] || 'default'
}

const formatCurrency = value => {
  return new Intl.NumberFormat('en-CA', {
    style: 'currency',
    currency: 'CAD',
  }).format(value)
}

</script>

<template>
  <div>
    <VRow>
      <!-- Page Header -->
      <VCol cols="12">
        <div class="d-flex align-center justify-space-between mb-2">
          <div>
            <h2 class="text-h4 mb-2">
              Dashboard
            </h2>
            <p class="text-body-1 text-medium-emphasis">
              Welcome to your Insurance Client Management System
            </p>
          </div>
          <VTextField
            v-model="selectedMonth"
            type="month"
            label="Select Month"
            density="compact"
            style="max-width: 200px"
            hide-details
          />
        </div>
      </VCol>

      <!-- Financial Stats Cards -->
      <VCol cols="12">
        <h3 class="text-h6 mb-4">
          Financial Overview - {{ selectedMonth }}
        </h3>
      </VCol>

      <VCol
        cols="12"
        sm="6"
        md="4"
      >
        <VCard color="success">
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon
                icon="ri-money-dollar-circle-line"
                size="40"
                color="white"
              />
            </div>
            <h3 class="text-h4 text-white">
              {{ formatCurrency(financialStats.newbusinesspremium) }}
            </h3>
            <p class="text-body-2 mb-2 text-white">
              New Business Premium
            </p>
            <p class="text-caption text-white opacity-75">
              Commission: {{ formatCurrency(financialStats.newbusinesscommission) }}
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <VCol
        cols="12"
        sm="6"
        md="4"
      >
        <VCard color="info">
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon
                icon="mdi-refresh-circle"
                size="40"
                color="white"
              />
            </div>
            <h3 class="text-h4 text-white">
              {{ formatCurrency(financialStats.renewalpremium) }}
            </h3>
            <p class="text-body-2 mb-2 text-white">
              Renewal Premium
            </p>
            <p class="text-caption text-white opacity-75">
              Commission: {{ formatCurrency(financialStats.renewalcommission) }}
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <VCol
        cols="12"
        sm="6"
        md="4"
      >
        <VCard color="primary">
          <VCardText>
            <div class="d-flex align-center justify-space-between mb-2">
              <VIcon
                icon="mdi-chart-bar"
                size="40"
                color="white"
              />
            </div>
            <h3 class="text-h4 text-white">
              {{ formatCurrency(financialStats.totalpremium) }}
            </h3>
            <p class="text-body-2 mb-2 text-white">
              Total Premium
            </p>
            <p class="text-caption text-white opacity-75">
              Commission: {{ formatCurrency(financialStats.totalcommission) }}
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <!-- General Stats Section -->
      <VCol cols="12">
        <h3 class="text-h6 mb-4 mt-4">
          General Statistics
        </h3>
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
                icon="mdi-account-group"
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
                icon="mdi-file-document"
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
                icon="mdi-checkbox-marked-circle"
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
                <VListItemTitle>{{ client.name }}</VListItemTitle>
                <VListItemSubtitle>
                  {{ client.customer_code }} • {{ client.email || 'No email' }}
                </VListItemSubtitle>
                <template #append>
                  <VChip
                    :color="client.active ? 'success' : 'error'"
                    size="small"
                  >
                    {{ client.active ? 'Active' : 'Inactive' }}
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
                <template #prepend>
                  <VCheckbox
                    :model-value="todo.completed"
                    color="success"
                    disabled
                    hide-details
                  />
                </template>
                <VListItemTitle>{{ todo.note }}</VListItemTitle>
                <VListItemSubtitle>
                  <VIcon icon="ri-user-line" size="14" class="me-1" />
                  {{ todo.client_customer_code }}
                  <span v-if="todo.follow_up_date">
                    • <VIcon icon="ri-calendar-line" size="14" class="me-1" />
                    {{ new Date(todo.follow_up_date).toLocaleDateString() }}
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
 
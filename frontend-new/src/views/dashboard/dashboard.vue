<script setup>
import { ref, onMounted, computed } from 'vue'
import { clientApi, policyApi, todoApi } from '@/services/api'
import { formatDate } from '@/utils/dateFormat'
import { VueDraggable } from 'vue-draggable-plus'
import axios from 'axios'

const loading = ref(true)
const showCardSelector = ref(false)
const editMode = ref(false)

const stats = ref({
  totalClients: 0,
  activeClients: 0,
  totalPolicies: 0,
  activePolicies: 0,
  pendingTodos: 0,
  urgentTodos: 0,
})

const recentClients = ref([])
const recentTodos = ref([])
const upcomingRenewals = ref([])
const monthlyEarnings = ref(null)
const lobData = ref([])
const topCompanies = ref([])
const urgentTodos = ref([])
const commercialApps = ref([])
const dataIssues = ref([])

// Available card types
const availableCards = [
  // Stats Cards (3 cols each on desktop)
  { id: 'stats-clients', title: 'Client Stats', icon: 'mdi-account-group', cols: 12, sm: 6, md: 3 },
  { id: 'stats-policies', title: 'Policy Stats', icon: 'mdi-file-document', cols: 12, sm: 6, md: 3 },
  { id: 'stats-todos', title: 'Todo Stats', icon: 'mdi-checkbox-marked-circle', cols: 12, sm: 6, md: 3 },
  { id: 'stats-activity', title: 'Activity Rate', icon: 'mdi-chart-line', cols: 12, sm: 6, md: 3 },
  
  // Monthly Earnings (6 cols)
  { id: 'monthly-earnings', title: 'This Month Earnings', icon: 'mdi-currency-usd', cols: 12, md: 6 },
  
  // Upcoming Renewals (6 cols)
  { id: 'upcoming-renewals', title: 'Upcoming Renewals', icon: 'mdi-calendar-refresh', cols: 12, md: 6 },
  
  // Line of Business Breakdown (6 cols)
  { id: 'lob-breakdown', title: 'Line of Business Breakdown', icon: 'mdi-chart-pie', cols: 12, md: 6 },
  
  // Top Insurance Companies (6 cols)
  { id: 'top-companies', title: 'Top Insurance Companies', icon: 'mdi-domain', cols: 12, md: 6 },
  
  // Recent Clients (6 cols)
  { id: 'recent-clients', title: 'Recent Clients', icon: 'mdi-account', cols: 12, md: 6 },
  
  // Pending Todos (6 cols)
  { id: 'pending-todos', title: 'Pending Todos', icon: 'mdi-format-list-checks', cols: 12, md: 6 },
  
  // Urgent Todos Only (4 cols)
  { id: 'urgent-todos', title: 'Urgent Tasks', icon: 'mdi-alert-circle', cols: 12, sm: 6, md: 4 },
  
  // Commercial Applications (4 cols)
  { id: 'commercial-apps', title: 'Commercial Applications', icon: 'mdi-briefcase', cols: 12, sm: 6, md: 4 },
  
  // Data Integrity Issues (4 cols)
  { id: 'data-integrity', title: 'Data Quality', icon: 'mdi-database-alert', cols: 12, sm: 6, md: 4 },
  
  // Quick Actions (full width)
  { id: 'quick-actions', title: 'Quick Actions', icon: 'mdi-lightning-bolt', cols: 12 },
]

// Active cards configuration
const activeCards = ref([])

// Load dashboard configuration from localStorage
const loadDashboardConfig = () => {
  const saved = localStorage.getItem('dashboardConfig')
  if (saved) {
    try {
      activeCards.value = JSON.parse(saved)
    } catch (e) {
      // If parse fails, use default
      activeCards.value = availableCards.map(card => card.id)
    }
  } else {
    // Default: all cards
    activeCards.value = availableCards.map(card => card.id)
  }
}

// Save dashboard configuration to localStorage
const saveDashboardConfig = () => {
  localStorage.setItem('dashboardConfig', JSON.stringify(activeCards.value))
}

// Toggle card visibility
const toggleCard = (cardId) => {
  const index = activeCards.value.indexOf(cardId)
  if (index >= 0) {
    activeCards.value.splice(index, 1)
  } else {
    activeCards.value.push(cardId)
  }
  saveDashboardConfig()
}

// Check if card is active
const isCardActive = (cardId) => {
  return activeCards.value.includes(cardId)
}

// Get card config
const getCardConfig = (cardId) => {
  return availableCards.find(card => card.id === cardId)
}

// Computed list of active card configs in order
const orderedCards = computed(() => {
  return activeCards.value.map(id => getCardConfig(id)).filter(Boolean)
})

onMounted(async () => {
  loadDashboardConfig()
  loading.value = true
  try {
    // Load stats
    const [clientsRes, policiesRes, todosRes] = await Promise.all([
      clientApi.getAll({ page: 1, per_page: 5 }),
      policyApi.getAll({ page: 1, per_page: 5 }),
      todoApi.getAll({ page: 1, per_page: 5, 'filter[completed_eq]': false }),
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
      per_page: 10,
      'filter[completed_eq]': false,
      'filter[priority_eq]': 'urgent'
    })

    if (urgentTodosRes.data.meta) {
      stats.value.urgentTodos = urgentTodosRes.data.meta.total || 0
    }
    urgentTodos.value = urgentTodosRes.data.data || []

    // Load monthly earnings
    await loadMonthlyEarnings()
    
    // Load upcoming renewals
    await loadUpcomingRenewals()
    
    // Load LOB data
    await loadLOBData()
    
    // Load top companies
    await loadTopCompanies()
    
    // Load commercial applications
    await loadCommercialApps()
    
    // Load data integrity issues
    await loadDataIssues()

  } catch (error) {
    console.error('Error loading dashboard:', error)
  } finally {
    loading.value = false
  }
})

const loadMonthlyEarnings = async () => {
  try {
    const today = new Date()
    const month = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}`
    const response = await axios.get('/api/dashboard/stats', { params: { month } })
    monthlyEarnings.value = response.data
  } catch (error) {
    console.error('Error loading monthly earnings:', error)
  }
}

const loadUpcomingRenewals = async () => {
  try {
    const today = new Date()
    const nextMonth = new Date(today.getFullYear(), today.getMonth() + 1, 1)
    const monthStr = `${nextMonth.getFullYear()}-${String(nextMonth.getMonth() + 1).padStart(2, '0')}`
    
    const response = await policyApi.getAll({
      page: 1,
      per_page: 5,
      'filter[is_active_eq]': true,
      sort: 'expiry_date',
      order: 'asc'
    })
    
    upcomingRenewals.value = (response.data.data || []).filter(p => {
      if (!p.expiry_date) return false
      const expiry = new Date(p.expiry_date)
      return expiry >= today && expiry <= new Date(today.getFullYear(), today.getMonth() + 2, 0)
    }).slice(0, 5)
  } catch (error) {
    console.error('Error loading renewals:', error)
  }
}

const loadLOBData = async () => {
  try {
    const response = await policyApi.getAll({
      page: 1,
      per_page: 100,
      'filter[is_active_eq]': true
    })
    
    const lobCounts = {}
    ;(response.data.data || []).forEach(policy => {
      const lob = policy.line_of_business || 'Other'
      lobCounts[lob] = (lobCounts[lob] || 0) + 1
    })
    
    lobData.value = Object.entries(lobCounts)
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 5)
  } catch (error) {
    console.error('Error loading LOB data:', error)
  }
}

const loadTopCompanies = async () => {
  try {
    const response = await policyApi.getAll({
      page: 1,
      per_page: 100,
      'filter[is_active_eq]': true
    })
    
    const companyCounts = {}
    ;(response.data.data || []).forEach(policy => {
      const company = policy.insurance_company || 'Unknown'
      companyCounts[company] = (companyCounts[company] || 0) + 1
    })
    
    topCompanies.value = Object.entries(companyCounts)
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 5)
  } catch (error) {
    console.error('Error loading top companies:', error)
  }
}

const loadCommercialApps = async () => {
  try {
    const response = await axios.get('/api/commercial-applications', {
      params: { page: 1, per_page: 5 }
    })
    commercialApps.value = response.data.data || []
  } catch (error) {
    console.error('Error loading commercial applications:', error)
  }
}

const loadDataIssues = async () => {
  try {
    const response = await axios.get('/api/data-integrity/policies')
    const issues = response.data || []
    dataIssues.value = issues.slice(0, 5)
  } catch (error) {
    console.error('Error loading data issues:', error)
  }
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

const formatCurrency = (value) => {
  if (!value) return '0.00'
  return Number(value).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

const formatDate = (dateString) => {
  if (!dateString) return ''
  const date = new Date(dateString)
  return date.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' })
}
</script>

<template>
  <div>
    <VRow>
      <!-- Page Header with Controls -->
      <VCol cols="12">
        <div class="d-flex align-center justify-space-between flex-wrap gap-4">
          <div>
            <h2 class="text-h4 mb-2">
              Dashboard
            </h2>
            <p class="text-body-1 text-medium-emphasis mb-0">
              Welcome to your Insurance Client Management System
            </p>
          </div>
          <div class="d-flex gap-2">
            <VBtn
              :variant="editMode ? 'flat' : 'tonal'"
              :color="editMode ? 'primary' : 'default'"
              @click="editMode = !editMode"
            >
              <VIcon
                start
                :icon="editMode ? 'mdi-check' : 'mdi-cog'"
              />
              {{ editMode ? 'Done' : 'Customize' }}
            </VBtn>
            <VBtn
              v-if="editMode"
              variant="tonal"
              color="primary"
              @click="showCardSelector = true"
            >
              <VIcon
                start
                icon="mdi-plus"
              />
              Add Card
            </VBtn>
          </div>
        </div>
      </VCol>
    </VRow>

    <!-- Draggable Cards Grid -->
    <VueDraggable
      v-model="activeCards"
      :disabled="!editMode"
      @end="saveDashboardConfig"
      class="row"
      handle=".drag-handle"
    >
      <VCol
        v-for="cardId in activeCards"
        :key="cardId"
        :cols="getCardConfig(cardId)?.cols"
        :sm="getCardConfig(cardId)?.sm"
        :md="getCardConfig(cardId)?.md"
      >
        <VCard :class="{ 'dashboard-card-edit': editMode }">
          <!-- Edit Mode Header -->
          <div v-if="editMode" class="edit-mode-controls">
            <VIcon class="drag-handle" icon="mdi-drag" size="20" />
            <VSpacer />
            <VBtn
              icon
              size="small"
              variant="text"
              color="error"
              @click="toggleCard(cardId)"
            >
              <VIcon icon="mdi-close" size="20" />
            </VBtn>
          </div>

          <!-- Card Content -->
          <template v-if="cardId === 'stats-clients'">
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
          </template>

          <template v-else-if="cardId === 'stats-policies'">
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
          </template>

          <template v-else-if="cardId === 'stats-todos'">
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
          </template>

          <template v-else-if="cardId === 'stats-activity'">
            <VCardText>
              <div class="d-flex align-center justify-space-between mb-2">
                <VIcon
                  icon="mdi-chart-line"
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
          </template>

          <template v-else-if="cardId === 'recent-clients'">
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
          </template>

          <template v-else-if="cardId === 'pending-todos'">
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
                  <VListItemTitle>{{ todo.task }}</VListItemTitle>
                  <VListItemSubtitle>
                    Client: {{ todo.customer_code }}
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
          </template>

          <!-- Monthly Earnings Card -->
          <template v-else-if="cardId === 'monthly-earnings'">
            <VCardTitle>This Month Earnings</VCardTitle>
            <VDivider />
            <VCardText v-if="monthlyEarnings">
              <VRow>
                <VCol cols="6">
                  <div class="text-caption text-medium-emphasis">New Business</div>
                  <div class="text-h6 text-success">${{ formatCurrency(monthlyEarnings.newbusinesscommission) }}</div>
                </VCol>
                <VCol cols="6">
                  <div class="text-caption text-medium-emphasis">Renewals</div>
                  <div class="text-h6 text-primary">${{ formatCurrency(monthlyEarnings.renewalcommission) }}</div>
                </VCol>
                <VCol cols="12">
                  <VDivider class="my-2" />
                  <div class="d-flex justify-space-between align-center">
                    <span class="text-body-1 font-weight-medium">Total</span>
                    <span class="text-h5">${{ formatCurrency(monthlyEarnings.totalcommission) }}</span>
                  </div>
                </VCol>
              </VRow>
            </VCardText>
            <VCardText v-else class="text-center text-medium-emphasis">
              No data for this month
            </VCardText>
          </template>

          <!-- Upcoming Renewals Card -->
          <template v-else-if="cardId === 'upcoming-renewals'">
            <VCardTitle class="d-flex align-center justify-space-between">
              <span>Upcoming Renewals</span>
              <VBtn size="small" variant="text" to="/renewals">View All</VBtn>
            </VCardTitle>
            <VDivider />
            <VCardText>
              <VList v-if="upcomingRenewals.length" lines="two">
                <VListItem
                  v-for="policy in upcomingRenewals"
                  :key="policy.id"
                >
                  <VListItemTitle>{{ policy.policy_number }}</VListItemTitle>
                  <VListItemSubtitle>
                    {{ policy.insurance_company }} • Expires: {{ formatDate(policy.expiry_date) }}
                  </VListItemSubtitle>
                  <template #append>
                    <VChip size="small" color="warning">{{ policy.line_of_business }}</VChip>
                  </template>
                </VListItem>
              </VList>
              <p v-else class="text-body-2 text-medium-emphasis">No upcoming renewals</p>
            </VCardText>
          </template>

          <!-- Line of Business Breakdown -->
          <template v-else-if="cardId === 'lob-breakdown'">
            <VCardTitle>Line of Business</VCardTitle>
            <VDivider />
            <VCardText>
              <VList v-if="lobData.length">
                <VListItem
                  v-for="(lob, idx) in lobData"
                  :key="idx"
                >
                  <VListItemTitle>{{ lob.name }}</VListItemTitle>
                  <template #append>
                    <VChip size="small">{{ lob.count }}</VChip>
                  </template>
                </VListItem>
              </VList>
              <p v-else class="text-body-2 text-medium-emphasis">No data available</p>
            </VCardText>
          </template>

          <!-- Top Insurance Companies -->
          <template v-else-if="cardId === 'top-companies'">
            <VCardTitle>Top Insurance Companies</VCardTitle>
            <VDivider />
            <VCardText>
              <VList v-if="topCompanies.length">
                <VListItem
                  v-for="(company, idx) in topCompanies"
                  :key="idx"
                >
                  <template #prepend>
                    <VAvatar :color="['primary', 'success', 'info', 'warning', 'secondary'][idx % 5]" variant="tonal">
                      {{ idx + 1 }}
                    </VAvatar>
                  </template>
                  <VListItemTitle>{{ company.name }}</VListItemTitle>
                  <template #append>
                    <VChip size="small">{{ company.count }} policies</VChip>
                  </template>
                </VListItem>
              </VList>
              <p v-else class="text-body-2 text-medium-emphasis">No data available</p>
            </VCardText>
          </template>

          <!-- Urgent Todos Only -->
          <template v-else-if="cardId === 'urgent-todos'">
            <VCardTitle class="d-flex align-center">
              <VIcon icon="mdi-alert-circle" color="error" class="me-2" />
              Urgent Tasks
            </VCardTitle>
            <VDivider />
            <VCardText>
              <VList v-if="urgentTodos.length" density="compact">
                <VListItem
                  v-for="todo in urgentTodos"
                  :key="todo.id"
                >
                  <VListItemTitle class="text-body-2">{{ todo.task }}</VListItemTitle>
                  <VListItemSubtitle class="text-caption">
                    {{ todo.customer_code }}
                  </VListItemSubtitle>
                </VListItem>
              </VList>
              <div v-else class="text-center py-4">
                <VIcon icon="mdi-check-circle" size="32" color="success" />
                <div class="text-caption mt-2">No urgent tasks</div>
              </div>
            </VCardText>
          </template>

          <!-- Commercial Applications -->
          <template v-else-if="cardId === 'commercial-apps'">
            <VCardTitle class="d-flex align-center justify-space-between">
              <span>Commercial Apps</span>
              <VChip size="small">{{ commercialApps.length }}</VChip>
            </VCardTitle>
            <VDivider />
            <VCardText>
              <VList v-if="commercialApps.length" density="compact">
                <VListItem
                  v-for="app in commercialApps"
                  :key="app.id"
                >
                  <VListItemTitle class="text-body-2">{{ app.business_name || 'Unnamed' }}</VListItemTitle>
                  <VListItemSubtitle class="text-caption">
                    {{ app.customer_code }}
                  </VListItemSubtitle>
                </VListItem>
              </VList>
              <p v-else class="text-body-2 text-medium-emphasis">No applications</p>
            </VCardText>
          </template>

          <!-- Data Integrity Issues -->
          <template v-else-if="cardId === 'data-integrity'">
            <VCardTitle class="d-flex align-center justify-space-between">
              <span>Data Quality</span>
              <VBtn size="small" variant="text" to="/data-integrity">View All</VBtn>
            </VCardTitle>
            <VDivider />
            <VCardText>
              <div v-if="dataIssues.length">
                <VAlert
                  v-for="(issue, idx) in dataIssues"
                  :key="idx"
                  :type="issue.severity || 'warning'"
                  variant="tonal"
                  density="compact"
                  class="mb-2"
                >
                  {{ issue.policy_number }}: {{ issue.issue }}
                </VAlert>
              </div>
              <div v-else class="text-center py-4">
                <VIcon icon="mdi-check-decagram" size="32" color="success" />
                <div class="text-caption mt-2">All good!</div>
              </div>
            </VCardText>
          </template>

          <template v-else-if="cardId === 'quick-actions'">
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
                      icon="mdi-account-plus"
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
                      icon="mdi-file-document-plus"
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
                      icon="mdi-plus-circle"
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
                      icon="mdi-magnify"
                    />
                    Search Clients
                  </VBtn>
                </VCol>
              </VRow>
            </VCardText>
          </template>
        </VCard>
      </VCol>
    </VueDraggable>

    <!-- Card Selector Dialog -->
    <VDialog
      v-model="showCardSelector"
      max-width="600"
    >
      <VCard>
        <VCardTitle>Add Dashboard Cards</VCardTitle>
        <VDivider />
        <VCardText>
          <VList>
            <VListItem
              v-for="card in availableCards"
              :key="card.id"
              @click="toggleCard(card.id)"
            >
              <template #prepend>
                <VIcon :icon="card.icon" />
              </template>
              <VListItemTitle>{{ card.title }}</VListItemTitle>
              <template #append>
                <VCheckbox
                  :model-value="isCardActive(card.id)"
                  hide-details
                  @click.stop="toggleCard(card.id)"
                />
              </template>
            </VListItem>
          </VList>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="showCardSelector = false"
          >
            Close
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>

<style scoped>
.dashboard-card-edit {
  border: 2px dashed rgba(var(--v-theme-primary), 0.3);
  transition: all 0.2s;
}

.dashboard-card-edit:hover {
  border-color: rgba(var(--v-theme-primary), 0.6);
}

.edit-mode-controls {
  display: flex;
  align-items: center;
  padding: 8px 12px;
  background: rgba(var(--v-theme-primary), 0.05);
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}

.drag-handle {
  cursor: move;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.drag-handle:hover {
  color: rgba(var(--v-theme-on-surface), 1);
}
</style>
 
<script setup>
import { ref, onMounted, computed } from 'vue'
import { clientApi, policyApi, todoApi } from '@/services/api'
import { formatDate } from '@/utils/dateFormat'
import { VueDraggable } from 'vue-draggable-plus'
import axios from 'axios'

// Import card components
import StatsCards from '@/views/dashboard/cards/StatsCards.vue'
import FinancialCards from '@/views/dashboard/cards/FinancialCards.vue'
import PerformanceCards from '@/views/dashboard/cards/PerformanceCards.vue'
import ClientCards from '@/views/dashboard/cards/ClientCards.vue'
import OperationalCards from '@/views/dashboard/cards/OperationalCards.vue'
import AnalyticsCards from '@/views/dashboard/cards/AnalyticsCards.vue'
import QuickActionsCard from '@/views/dashboard/cards/QuickActionsCard.vue'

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

// Financial/Revenue card data
const ytdEarnings = ref(null)
const budgetData = ref(null)
const commissionPipeline = ref(null)
const bookValue = ref(null)
const premiumVolume = ref([])
const revenueByLOB = ref([])

// Performance/Activity card data
const retentionRate = ref(null)
const policyGrowth = ref(null)
const avgPolicyValue = ref(null)
const clientAcquisition = ref(null)
const quotesInProgress = ref([])

// Client-Focused card data
const birthdaysThisMonth = ref([])
const policyAnniversaries = ref([])
const crossSellOpportunities = ref([])
const inactiveClients = ref([])
const vipClients = ref([])

// Operational card data
const expiringCertificates = ref([])
const missingDocuments = ref([])
const complianceChecklist = ref([])
const activityLog = ref([])
const unreadMessages = ref(0)

// Comparative/Analytics card data
const monthOverMonth = ref(null)
const yearOverYear = ref(null)
const lossRatio = ref(null)
const referralSources = ref([])
const marketingPerformance = ref([])

// Available card types
const availableCards = [
  // Stats Cards (3 cols each on desktop)
  { id: 'stats-clients', title: 'Client Stats', icon: 'ri-group-line', cols: 12, sm: 6, md: 3 },
  { id: 'stats-policies', title: 'Policy Stats', icon: 'ri-file-list-3-line', cols: 12, sm: 6, md: 3 },
  { id: 'stats-todos', title: 'Todo Stats', icon: 'ri-checkbox-circle-line', cols: 12, sm: 6, md: 3 },
  { id: 'stats-activity', title: 'Activity Rate', icon: 'ri-line-chart-line', cols: 12, sm: 6, md: 3 },
  
  // Monthly Earnings (6 cols)
  { id: 'monthly-earnings', title: 'This Month Earnings', icon: 'ri-money-dollar-circle-line', cols: 12, md: 6 },
  
  // Upcoming Renewals (6 cols)
  { id: 'upcoming-renewals', title: 'Upcoming Renewals', icon: 'ri-calendar-check-line', cols: 12, md: 6 },
  
  // Line of Business Breakdown (6 cols)
  { id: 'lob-breakdown', title: 'Line of Business Breakdown', icon: 'ri-pie-chart-line', cols: 12, md: 6 },
  
  // Top Insurance Companies (6 cols)
  { id: 'top-companies', title: 'Top Insurance Companies', icon: 'ri-building-line', cols: 12, md: 6 },
  
  // Recent Clients (6 cols)
  { id: 'recent-clients', title: 'Recent Clients', icon: 'ri-user-line', cols: 12, md: 6 },
  
  // Pending Todos (6 cols)
  { id: 'pending-todos', title: 'Pending Todos', icon: 'ri-todo-line', cols: 12, md: 6 },
  
  // Urgent Todos Only (4 cols)
  { id: 'urgent-todos', title: 'Urgent Tasks', icon: 'ri-alarm-warning-line', cols: 12, sm: 6, md: 4 },
  
  // Commercial Applications (4 cols)
  { id: 'commercial-apps', title: 'Commercial Applications', icon: 'ri-briefcase-line', cols: 12, sm: 6, md: 4 },
  
  // Data Integrity Issues (4 cols)
  { id: 'data-integrity', title: 'Data Quality', icon: 'ri-database-2-line', cols: 12, sm: 6, md: 4 },
  
  // Quick Actions (full width)
  { id: 'quick-actions', title: 'Quick Actions', icon: 'ri-flashlight-line', cols: 12 },
  
  // Financial/Revenue Cards
  { id: 'ytd-earnings', title: 'YTD Earnings', icon: 'ri-funds-line', cols: 12, md: 6 },
  { id: 'budget-tracker', title: 'Budget Tracker', icon: 'ri-pie-chart-2-line', cols: 12, md: 6 },
  { id: 'commission-pipeline', title: 'Commission Pipeline', icon: 'ri-money-dollar-box-line', cols: 12, md: 4 },
  { id: 'book-value', title: 'Book Value', icon: 'ri-book-2-line', cols: 12, sm: 6, md: 4 },
  { id: 'premium-volume-trend', title: 'Premium Trend', icon: 'ri-bar-chart-line', cols: 12, md: 6 },
  { id: 'revenue-by-lob-chart', title: 'Revenue by LOB', icon: 'ri-donut-chart-line', cols: 12, md: 6 },
  
  // Performance/Activity Cards
  { id: 'retention-rate', title: 'Retention Rate', icon: 'ri-heart-pulse-line', cols: 12, sm: 6, md: 3 },
  { id: 'policy-growth', title: 'Policy Growth', icon: 'ri-stock-line', cols: 12, sm: 6, md: 3 },
  { id: 'avg-policy-value', title: 'Avg Policy Value', icon: 'ri-calculator-line', cols: 12, sm: 6, md: 3 },
  { id: 'client-acquisition', title: 'New Clients', icon: 'ri-user-follow-line', cols: 12, sm: 6, md: 3 },
  { id: 'quotes-progress', title: 'Active Quotes', icon: 'ri-file-list-2-line', cols: 12, md: 6 },
  
  // Client-Focused Cards
  { id: 'birthdays-month', title: 'Birthdays This Month', icon: 'ri-cake-3-line', cols: 12, md: 6 },
  { id: 'policy-anniversaries', title: 'Policy Anniversaries', icon: 'ri-calendar-event-line', cols: 12, md: 6 },
  { id: 'cross-sell-opportunities', title: 'Cross-Sell Opportunities', icon: 'ri-arrow-left-right-line', cols: 12, md: 6 },
  { id: 'inactive-clients', title: 'Inactive Clients', icon: 'ri-user-unfollow-line', cols: 12, md: 6 },
  { id: 'vip-clients', title: 'VIP Clients', icon: 'ri-vip-crown-line', cols: 12, md: 6 },
  
  // Operational Cards
  { id: 'expiring-certificates', title: 'Expiring Certificates', icon: 'ri-file-warning-line', cols: 12, md: 6 },
  { id: 'missing-documents', title: 'Missing Documents', icon: 'ri-file-damage-line', cols: 12, md: 4 },
  { id: 'compliance-checklist', title: 'Compliance', icon: 'ri-shield-check-line', cols: 12, md: 4 },
  { id: 'activity-log', title: 'Recent Activity', icon: 'ri-history-line', cols: 12, md: 6 },
  { id: 'unread-messages', title: 'Messages', icon: 'ri-message-3-line', cols: 12, sm: 6, md: 4 },
  
  // Comparative/Analytics Cards
  { id: 'month-over-month', title: 'Month over Month', icon: 'ri-contrast-2-line', cols: 12, md: 6 },
  { id: 'year-over-year', title: 'Year over Year', icon: 'ri-calendar-2-line', cols: 12, md: 6 },
  { id: 'loss-ratio', title: 'Loss Ratio', icon: 'ri-percent-line', cols: 12, sm: 6, md: 4 },
  { id: 'referral-sources', title: 'Referral Sources', icon: 'ri-links-line', cols: 12, md: 6 },
  { id: 'marketing-performance', title: 'Marketing ROI', icon: 'ri-advertisement-line', cols: 12, md: 6 },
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

// Get component for card type
const getCardComponent = (cardId) => {
  const statsCards = ['stats-clients', 'stats-policies', 'stats-todos', 'stats-activity']
  const financialCards = ['monthly-earnings', 'ytd-earnings', 'budget-tracker', 'commission-pipeline', 'book-value', 'premium-volume-trend', 'revenue-by-lob-chart']
  const performanceCards = ['retention-rate', 'policy-growth', 'avg-policy-value', 'client-acquisition', 'quotes-progress']
  const clientCards = ['recent-clients', 'birthdays-month', 'policy-anniversaries', 'cross-sell-opportunities', 'inactive-clients', 'vip-clients']
  const operationalCards = ['pending-todos', 'urgent-todos', 'commercial-apps', 'data-integrity', 'expiring-certificates', 'missing-documents', 'compliance-checklist', 'activity-log', 'unread-messages']
  const analyticsCards = ['upcoming-renewals', 'lob-breakdown', 'top-companies', 'month-over-month', 'year-over-year', 'loss-ratio', 'referral-sources', 'marketing-performance']
  
  if (statsCards.includes(cardId)) return StatsCards
  if (financialCards.includes(cardId)) return FinancialCards
  if (performanceCards.includes(cardId)) return PerformanceCards
  if (clientCards.includes(cardId)) return ClientCards
  if (operationalCards.includes(cardId)) return OperationalCards
  if (analyticsCards.includes(cardId)) return AnalyticsCards
  if (cardId === 'quick-actions') return QuickActionsCard
  
  return null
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
    
    // Load all additional cards (async to not block initial render)
    Promise.all([
      loadYTDEarnings(),
      loadBudgetData(),
      loadCommissionPipeline(),
      loadBookValue(),
      loadPremiumVolume(),
      loadRevenueByLOB(),
      loadRetentionRate(),
      loadPolicyGrowth(),
      loadAvgPolicyValue(),
      loadClientAcquisition(),
      loadQuotesInProgress(),
      loadBirthdaysThisMonth(),
      loadPolicyAnniversaries(),
      loadCrossSellOpportunities(),
      loadInactiveClients(),
      loadVIPClients(),
      loadExpiringCertificates(),
      loadMissingDocuments(),
      loadComplianceChecklist(),
      loadActivityLog(),
      loadUnreadMessages(),
      loadMonthOverMonth(),
      loadYearOverYear(),
      loadLossRatio(),
      loadReferralSources(),
      loadMarketingPerformance()
    ]).catch(err => console.error('Error loading additional cards:', err))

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
    const issues = Array.isArray(response.data) ? response.data : (response.data?.data || [])
    dataIssues.value = issues.slice(0, 5)
  } catch (error) {
    console.error('Error loading data issues:', error)
    dataIssues.value = []
  }
}

// Financial/Revenue loading functions
const loadYTDEarnings = async () => {
  try {
    const currentYear = new Date().getFullYear()
    const response = await axios.get('/api/dashboard/stats', {
      params: { year: currentYear }
    })
    ytdEarnings.value = response.data
  } catch (error) {
    console.error('Error loading YTD earnings:', error)
  }
}

const loadBudgetData = async () => {
  try {
    const response = await axios.get('/api/budgets')
    budgetData.value = response.data.data?.[0] || null
  } catch (error) {
    console.error('Error loading budget:', error)
  }
}

const loadCommissionPipeline = async () => {
  try {
    const response = await policyApi.getAll({
      page: 1,
      per_page: 100,
      'filter[status_eq]': 'quoted'
    })
    const totalExpected = (response.data.data || []).reduce((sum, p) => sum + (parseFloat(p.commission) || 0), 0)
    commissionPipeline.value = {
      count: response.data.meta?.total || 0,
      totalExpected
    }
  } catch (error) {
    console.error('Error loading commission pipeline:', error)
  }
}

const loadBookValue = async () => {
  try {
    const response = await policyApi.getAll({
      page: 1,
      per_page: 1000,
      'filter[is_active_eq]': true
    })
    const totalPremium = (response.data.data || []).reduce((sum, p) => sum + (parseFloat(p.premium) || 0), 0)
    const totalCommission = (response.data.data || []).reduce((sum, p) => sum + (parseFloat(p.commission) || 0), 0)
    bookValue.value = { totalPremium, totalCommission, count: response.data.meta?.total || 0 }
  } catch (error) {
    console.error('Error loading book value:', error)
  }
}

const loadPremiumVolume = async () => {
  try {
    // Get last 6 months of data
    const months = []
    const now = new Date()
    for (let i = 5; i >= 0; i--) {
      const date = new Date(now.getFullYear(), now.getMonth() - i, 1)
      months.push({
        month: `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`,
        label: date.toLocaleDateString('en-US', { month: 'short', year: 'numeric' })
      })
    }
    
    const volumeData = await Promise.all(months.map(async ({ month, label }) => {
      try {
        const response = await axios.get('/api/dashboard/stats', { params: { month } })
        return { label, premium: response.data?.totalpremium || 0 }
      } catch {
        return { label, premium: 0 }
      }
    }))
    
    premiumVolume.value = volumeData
  } catch (error) {
    console.error('Error loading premium volume:', error)
  }
}

const loadRevenueByLOB = async () => {
  try {
    const response = await policyApi.getAll({
      page: 1,
      per_page: 1000,
      'filter[is_active_eq]': true
    })
    
    const lobRevenue = {}
    ;(response.data.data || []).forEach(policy => {
      const lob = policy.line_of_business || 'Other'
      lobRevenue[lob] = (lobRevenue[lob] || 0) + (parseFloat(policy.commission) || 0)
    })
    
    revenueByLOB.value = Object.entries(lobRevenue)
      .map(([name, revenue]) => ({ name, revenue }))
      .sort((a, b) => b.revenue - a.revenue)
      .slice(0, 5)
  } catch (error) {
    console.error('Error loading revenue by LOB:', error)
  }
}

// Performance/Activity loading functions
const loadRetentionRate = async () => {
  try {
    const today = new Date()
    const monthAgo = new Date(today.getFullYear(), today.getMonth() - 1, 1)
    const monthStr = `${monthAgo.getFullYear()}-${String(monthAgo.getMonth() + 1).padStart(2, '0')}`
    
    const [renewed, expired] = await Promise.all([
      policyApi.getAll({ page: 1, per_page: 1, 'filter[status_eq]': 'renewed' }),
      policyApi.getAll({ page: 1, per_page: 1, 'filter[status_eq]': 'expired' })
    ])
    
    const renewedCount = renewed.data.meta?.total || 0
    const expiredCount = expired.data.meta?.total || 0
    const total = renewedCount + expiredCount
    
    retentionRate.value = {
      rate: total > 0 ? ((renewedCount / total) * 100).toFixed(1) : 0,
      renewed: renewedCount,
      expired: expiredCount
    }
  } catch (error) {
    console.error('Error loading retention rate:', error)
  }
}

const loadPolicyGrowth = async () => {
  try {
    const [active, cancelled] = await Promise.all([
      policyApi.getAll({ page: 1, per_page: 1, 'filter[is_active_eq]': true }),
      policyApi.getAll({ page: 1, per_page: 1, 'filter[status_eq]': 'cancelled' })
    ])
    
    policyGrowth.value = {
      active: active.data.meta?.total || 0,
      cancelled: cancelled.data.meta?.total || 0,
      net: (active.data.meta?.total || 0) - (cancelled.data.meta?.total || 0)
    }
  } catch (error) {
    console.error('Error loading policy growth:', error)
  }
}

const loadAvgPolicyValue = async () => {
  try {
    const response = await policyApi.getAll({
      page: 1,
      per_page: 1000,
      'filter[is_active_eq]': true
    })
    
    const policies = response.data.data || []
    const totalPremium = policies.reduce((sum, p) => sum + (parseFloat(p.premium) || 0), 0)
    const avgPremium = policies.length > 0 ? totalPremium / policies.length : 0
    
    avgPolicyValue.value = { average: avgPremium, count: policies.length }
  } catch (error) {
    console.error('Error loading avg policy value:', error)
  }
}

const loadClientAcquisition = async () => {
  try {
    const today = new Date()
    const monthStart = new Date(today.getFullYear(), today.getMonth(), 1)
    
    const response = await clientApi.getAll({ page: 1, per_page: 1000 })
    const newThisMonth = (response.data.data || []).filter(c => {
      if (!c.created_at) return false
      return new Date(c.created_at) >= monthStart
    }).length
    
    clientAcquisition.value = { thisMonth: newThisMonth, total: response.data.meta?.total || 0 }
  } catch (error) {
    console.error('Error loading client acquisition:', error)
  }
}

const loadQuotesInProgress = async () => {
  try {
    const response = await policyApi.getAll({
      page: 1,
      per_page: 5,
      'filter[status_eq]': 'quoted'
    })
    quotesInProgress.value = response.data.data || []
  } catch (error) {
    console.error('Error loading quotes:', error)
  }
}

// Client-Focused loading functions
const loadBirthdaysThisMonth = async () => {
  try {
    const response = await clientApi.getAll({ page: 1, per_page: 1000 })
    const currentMonth = new Date().getMonth()
    
    birthdaysThisMonth.value = (response.data.data || []).filter(c => {
      if (!c.date_of_birth) return false
      const birthMonth = new Date(c.date_of_birth).getMonth()
      return birthMonth === currentMonth
    }).slice(0, 10)
  } catch (error) {
    console.error('Error loading birthdays:', error)
  }
}

const loadPolicyAnniversaries = async () => {
  try {
    const response = await policyApi.getAll({ page: 1, per_page: 1000 })
    const currentMonth = new Date().getMonth()
    
    policyAnniversaries.value = (response.data.data || []).filter(p => {
      if (!p.effective_date) return false
      const effectiveMonth = new Date(p.effective_date).getMonth()
      return effectiveMonth === currentMonth
    }).slice(0, 10)
  } catch (error) {
    console.error('Error loading anniversaries:', error)
  }
}

const loadCrossSellOpportunities = async () => {
  try {
    const response = await clientApi.getAll({ page: 1, per_page: 1000 })
    const clientsWithPolicies = response.data.data || []
    
    const opportunities = []
    for (const client of clientsWithPolicies.slice(0, 100)) {
      try {
        const policiesRes = await policyApi.getAll({
          page: 1,
          per_page: 100,
          'filter[customer_code_eq]': client.customer_code
        })
        const policyCount = policiesRes.data.meta?.total || 0
        if (policyCount === 1) {
          opportunities.push({ ...client, policyCount })
        }
      } catch (err) {
        // Skip on error
      }
    }
    
    crossSellOpportunities.value = opportunities.slice(0, 10)
  } catch (error) {
    console.error('Error loading cross-sell opportunities:', error)
  }
}

const loadInactiveClients = async () => {
  try {
    const response = await clientApi.getAll({
      page: 1,
      per_page: 10,
      'filter[active_eq]': false
    })
    inactiveClients.value = response.data.data || []
  } catch (error) {
    console.error('Error loading inactive clients:', error)
  }
}

const loadVIPClients = async () => {
  try {
    const response = await policyApi.getAll({
      page: 1,
      per_page: 1000,
      'filter[is_active_eq]': true
    })
    
    const clientRevenue = {}
    ;(response.data.data || []).forEach(policy => {
      const code = policy.customer_code
      if (!code) return
      clientRevenue[code] = (clientRevenue[code] || 0) + (parseFloat(policy.commission) || 0)
    })
    
    const topClients = Object.entries(clientRevenue)
      .map(([code, revenue]) => ({ customer_code: code, revenue }))
      .sort((a, b) => b.revenue - a.revenue)
      .slice(0, 10)
    
    // Get client details
    const clientDetails = await Promise.all(
      topClients.map(async ({ customer_code, revenue }) => {
        try {
          const clientRes = await clientApi.getAll({
            page: 1,
            per_page: 1,
            'filter[customer_code_eq]': customer_code
          })
          return { ...(clientRes.data.data?.[0] || {}), revenue }
        } catch {
          return { customer_code, revenue }
        }
      })
    )
    
    vipClients.value = clientDetails
  } catch (error) {
    console.error('Error loading VIP clients:', error)
  }
}

// Operational loading functions
const loadExpiringCertificates = async () => {
  try {
    // Mock data - replace with actual certificate tracking when available
    expiringCertificates.value = []
  } catch (error) {
    console.error('Error loading expiring certificates:', error)
  }
}

const loadMissingDocuments = async () => {
  try {
    // This would query policies without required documents
    const response = await policyApi.getAll({
      page: 1,
      per_page: 10,
      'filter[is_active_eq]': true
    })
    missingDocuments.value = (response.data.data || []).filter(p => !p.document_path).slice(0, 5)
  } catch (error) {
    console.error('Error loading missing documents:', error)
  }
}

const loadComplianceChecklist = async () => {
  try {
    // Mock compliance items - replace with actual compliance tracking
    complianceChecklist.value = [
      { task: 'Review E&O coverage', status: 'completed' },
      { task: 'Update producer licenses', status: 'pending' },
      { task: 'Annual privacy notice', status: 'pending' }
    ]
  } catch (error) {
    console.error('Error loading compliance:', error)
  }
}

const loadActivityLog = async () => {
  try {
    const [clients, policies, todos] = await Promise.all([
      clientApi.getAll({ page: 1, per_page: 3, sort: 'created_at', order: 'desc' }),
      policyApi.getAll({ page: 1, per_page: 3, sort: 'created_at', order: 'desc' }),
      todoApi.getAll({ page: 1, per_page: 3, sort: 'created_at', order: 'desc' })
    ])
    
    const activities = [
      ...(clients.data.data || []).map(c => ({ type: 'client', action: 'created', data: c, time: c.created_at })),
      ...(policies.data.data || []).map(p => ({ type: 'policy', action: 'created', data: p, time: p.created_at })),
      ...(todos.data.data || []).map(t => ({ type: 'todo', action: 'created', data: t, time: t.created_at }))
    ].sort((a, b) => new Date(b.time) - new Date(a.time)).slice(0, 10)
    
    activityLog.value = activities
  } catch (error) {
    console.error('Error loading activity log:', error)
  }
}

const loadUnreadMessages = async () => {
  try {
    // Mock data - replace with actual message system
    unreadMessages.value = 0
  } catch (error) {
    console.error('Error loading messages:', error)
  }
}

// Comparative/Analytics loading functions
const loadMonthOverMonth = async () => {
  try {
    const now = new Date()
    const thisMonth = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`
    const lastMonth = `${now.getFullYear()}-${String(now.getMonth()).padStart(2, '0')}`
    
    const [thisMo, lastMo] = await Promise.all([
      axios.get('/api/dashboard/stats', { params: { month: thisMonth } }),
      axios.get('/api/dashboard/stats', { params: { month: lastMonth } })
    ])
    
    monthOverMonth.value = {
      current: thisMo.data,
      previous: lastMo.data,
      change: thisMo.data?.totalcommission && lastMo.data?.totalcommission
        ? ((thisMo.data.totalcommission - lastMo.data.totalcommission) / lastMo.data.totalcommission * 100).toFixed(1)
        : 0
    }
  } catch (error) {
    console.error('Error loading month over month:', error)
  }
}

const loadYearOverYear = async () => {
  try {
    const now = new Date()
    const thisYear = now.getFullYear()
    const lastYear = thisYear - 1
    
    const [thisYr, lastYr] = await Promise.all([
      axios.get('/api/dashboard/stats', { params: { year: thisYear } }),
      axios.get('/api/dashboard/stats', { params: { year: lastYear } })
    ])
    
    yearOverYear.value = {
      current: thisYr.data,
      previous: lastYr.data,
      change: thisYr.data?.totalcommission && lastYr.data?.totalcommission
        ? ((thisYr.data.totalcommission - lastYr.data.totalcommission) / lastYr.data.totalcommission * 100).toFixed(1)
        : 0
    }
  } catch (error) {
    console.error('Error loading year over year:', error)
  }
}

const loadLossRatio = async () => {
  try {
    // Mock data - replace when claims tracking is available
    lossRatio.value = { ratio: 65, claims: 0, premiums: 0 }
  } catch (error) {
    console.error('Error loading loss ratio:', error)
  }
}

const loadReferralSources = async () => {
  try {
    const response = await clientApi.getAll({ page: 1, per_page: 1000 })
    const sources = {}
    
    ;(response.data.data || []).forEach(client => {
      const source = client.referral_source || 'Unknown'
      sources[source] = (sources[source] || 0) + 1
    })
    
    referralSources.value = Object.entries(sources)
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 5)
  } catch (error) {
    console.error('Error loading referral sources:', error)
  }
}

const loadMarketingPerformance = async () => {
  try {
    // Mock data - replace with actual marketing tracking
    marketingPerformance.value = []
  } catch (error) {
    console.error('Error loading marketing performance:', error)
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
                :icon="editMode ? 'ri-check-line' : 'ri-settings-3-line'"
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
                icon="ri-add-line"
              />
              Add Card
            </VBtn>
          </div>
        </div>
      </VCol>
    </VRow>

    <!-- Draggable Cards Grid -->
    <VRow>
      <VueDraggable
        v-model="activeCards"
        :disabled="!editMode"
        @end="saveDashboardConfig"
        class="d-flex flex-wrap w-100"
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
              <VIcon class="drag-handle" icon="ri-draggable" size="20" />
              <VSpacer />
              <VBtn
                icon
                size="small"
                variant="text"
                color="error"
                @click="toggleCard(cardId)"
              >
                <VIcon icon="ri-close-line" size="20" />
              </VBtn>
            </div>

          <!-- Card Content -->
          <component
            :is="getCardComponent(cardId)"
            :card-id="cardId"
            :stats="stats"
            :monthly-earnings="monthlyEarnings"
            :ytd-earnings="ytdEarnings"
            :budget-data="budgetData"
            :commission-pipeline="commissionPipeline"
            :book-value="bookValue"
            :premium-volume="premiumVolume"
            :revenue-by-l-o-b="revenueByLOB"
            :retention-rate="retentionRate"
            :policy-growth="policyGrowth"
            :avg-policy-value="avgPolicyValue"
            :client-acquisition="clientAcquisition"
            :quotes-in-progress="quotesInProgress"
            :recent-clients="recentClients"
            :birthdays-this-month="birthdaysThisMonth"
            :policy-anniversaries="policyAnniversaries"
            :cross-sell-opportunities="crossSellOpportunities"
            :inactive-clients="inactiveClients"
            :vip-clients="vipClients"
            :recent-todos="recentTodos"
            :urgent-todos="urgentTodos"
            :commercial-apps="commercialApps"
            :data-issues="dataIssues"
            :expiring-certificates="expiringCertificates"
            :missing-documents="missingDocuments"
            :compliance-checklist="complianceChecklist"
            :activity-log="activityLog"
            :unread-messages="unreadMessages"
            :upcoming-renewals="upcomingRenewals"
            :lob-data="lobData"
            :top-companies="topCompanies"
            :month-over-month="monthOverMonth"
            :year-over-year="yearOverYear"
            :loss-ratio="lossRatio"
            :referral-sources="referralSources"
            :marketing-performance="marketingPerformance"
            :format-currency="formatCurrency"
            :format-date="formatDate"
            :priority-color="priorityColor"
          />

        </VCard>
      </VCol>
      </VueDraggable>
    </VRow>

    <!-- Card Selector Dialog -->
    <VDialog
      v-model="showCardSelector"
      max-width="600"
    >
      <VCard>
        <VCardTitle>Add Dashboard Cards</VCardTitle>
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
 

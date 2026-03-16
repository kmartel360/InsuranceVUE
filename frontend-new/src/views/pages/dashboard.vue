<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import type { ComputedRef } from 'vue'
import api, { clientApi, policyApi } from '@/services/api'
import activitiesApi from '@/services/activitiesApi'
import { formatDate } from '@/utils/dateFormat'
import { VueDraggable } from 'vue-draggable-plus'
import type { Client, Policy, Document } from '@/types'

// this is the correct dashboard file
// Import card components
import StatsCards from '@/views/dashboard/cards/StatsCards.vue'
import FinancialCards from '@/views/dashboard/cards/FinancialCards.vue'
import PerformanceCards from '@/views/dashboard/cards/PerformanceCards.vue'
import ClientCards from '@/views/dashboard/cards/ClientCards.vue'
import OperationalCards from '@/views/dashboard/cards/OperationalCards.vue'
import AnalyticsCards from '@/views/dashboard/cards/AnalyticsCards.vue'
import QuickActionsCard from '@/views/dashboard/cards/QuickActionsCard.vue'

// Interfaces
interface DashboardStats {
  totalClients: number
  activeClients: number
  totalPolicies: number
  activePolicies: number
  openActivities: number
  overdueFollowups: number
}

interface MonthlyEarnings {
  totalcommission: number
  totalcommissionformatted: string
  totalpremium: number
  totalpremiumformatted: string
}

interface CustomerTypeBreakdown {
  personal: number
  commercial: number
}

interface TopCompany {
  name: string
  count: number
  premium: number
  commission: number
}

interface YTDEarnings {
  totalcommission: number
  newbusinesscommission: number
  renewalcommission: number
}

interface BookValue {
  totalPremium: number
  totalCommission: number
  count: number
}

interface PremiumVolumeItem {
  label: string
  premium: number
}

interface RevenueByLOB {
  name: string
  revenue: number
}

interface MetricData {
  value: number
  change: number
  trend: 'up' | 'down'
}

interface ComparisonData {
  current: any
  previous: any
  change: string
}

interface EarningsData {
  summary: {
    total: number
    new_business: number
    renewal: number
  }
  by_line_of_business?: Array<{
    name: string
    total: number
  }>
}

interface PolicyTransaction {
  id: number
  policy_id: number
  event_date: string
  transaction_type: string
  description?: string
}

interface DashboardCard {
  id: string
  title: string
  icon: string
  cols: number
  sm?: number
  md?: number
}

interface DashboardSection {
  id: string
  title: string
  collapsed: boolean
  cardIds: string[]
}

interface SizeOption {
  value: number
  label: string
  icon: string
}

const loading = ref<boolean>(true)
const showCardSelector = ref<boolean>(false)
const editMode = ref<boolean>(false)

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
const overdueActivities = ref<any[]>([])
const upcomingRenewals = ref<Policy[]>([])
const monthlyEarnings = ref<MonthlyEarnings | null>(null)
const customerTypeBreakdown = ref<CustomerTypeBreakdown | null>(null)
const topCompanies = ref<TopCompany[]>([])

// Financial/Revenue card data
const ytdEarnings = ref<YTDEarnings | null>(null)
const bookValue = ref<BookValue | null>(null)
const premiumVolume = ref<PremiumVolumeItem[]>([])
const revenueByLOB = ref<RevenueByLOB[]>([])

// Cache earnings data to avoid duplicate API calls
const cachedEarningsData = ref<EarningsData | null>(null)
const currentFiscalYear: ComputedRef<number> = computed(() => {
  const today = new Date()
  return today.getMonth() === 11 ? today.getFullYear() + 1 : today.getFullYear()
})

// Performance/Activity card data
const retentionRate = ref<MetricData | null>(null)
const policyGrowth = ref<MetricData | null>(null)
const avgPolicyValue = ref<MetricData | null>(null)
const clientAcquisition = ref<MetricData | null>(null)

// Client-Focused card data
const inactiveClients = ref<Client[]>([])
const vipClients = ref<Client[]>([])

// Operational card data
const recentDocuments = ref<Document[]>([])
const policyTransactions = ref<PolicyTransaction[]>([])

// Comparative/Analytics card data
const monthOverMonth = ref<ComparisonData | null>(null)
const yearOverYear = ref<ComparisonData | null>(null)

// Available card types
const availableCards: DashboardCard[] = [
  // Stats Cards (3 cols each on desktop)
  { id: 'stats-clients', title: 'Client Stats', icon: 'lucide:users', cols: 12, sm: 6, md: 3 },
  { id: 'stats-policies', title: 'Policy Stats', icon: 'lucide:files', cols: 12, sm: 6, md: 3 },
  { id: 'stats-activities', title: 'Activity Stats', icon: 'lucide:activity', cols: 12, sm: 6, md: 3 },
  { id: 'stats-activity', title: 'Overdue Follow-ups', icon: 'lucide:alarm-clock', cols: 12, sm: 6, md: 3 },
  
  // Monthly Earnings (6 cols)
  { id: 'monthly-earnings', title: 'This Month Earnings', icon: 'lucide:circle-dollar-sign', cols: 12, md: 6 },
  
  // Upcoming Renewals (6 cols)
  { id: 'upcoming-renewals', title: 'Upcoming Renewals', icon: 'lucide:calendar-check', cols: 12, md: 6 },
  
  // Line of Business Breakdown (6 cols)
  { id: 'lob-breakdown', title: 'Line of Business Breakdown', icon: 'lucide:pie-chart', cols: 12, md: 6 },
  
  // Top Insurance Companies (6 cols)
  { id: 'top-companies', title: 'Top Insurance Companies', icon: 'lucide:building', cols: 12, md: 6 },
  
  // Recent Clients (6 cols)
  { id: 'recent-clients', title: 'Recent Clients', icon: 'lucide:user', cols: 12, md: 6 },
  
  // Recent Activities (6 cols)
  { id: 'recent-activities', title: 'Recent Activities', icon: 'lucide:clipboard-list', cols: 12, md: 6 },

  // Overdue Activities (4 cols)
  { id: 'overdue-activities', title: 'Overdue Follow-ups', icon: 'lucide:bell-ring', cols: 12, sm: 6, md: 4 },
  
  // Commercial Applications (4 cols)
  { id: 'commercial-apps', title: 'Commercial Applications', icon: 'lucide:briefcase', cols: 12, sm: 6, md: 4 },
  
  // Data Integrity Issues (4 cols)
  { id: 'data-integrity', title: 'Data Quality', icon: 'lucide:database', cols: 12, sm: 6, md: 4 },
  
  // Quick Actions (full width)
  { id: 'quick-actions', title: 'Quick Actions', icon: 'lucide:zap', cols: 12 },
  
  // Financial/Revenue Cards
  { id: 'ytd-earnings', title: 'YTD Earnings', icon: 'lucide:trending-up', cols: 12, md: 6 },
  { id: 'book-value', title: 'Book Value', icon: 'lucide:book', cols: 12, sm: 6, md: 4 },
  { id: 'premium-volume-trend', title: 'Premium Trend', icon: 'lucide:bar-chart-2', cols: 12, md: 6 },
  { id: 'revenue-by-lob-chart', title: 'Revenue by LOB', icon: 'lucide:pie-chart', cols: 12, md: 6 },
  
  // Performance/Activity Cards
  { id: 'retention-rate', title: 'Retention Rate', icon: 'lucide:activity', cols: 12, sm: 6, md: 3 },
  { id: 'policy-growth', title: 'Policy Growth', icon: 'lucide:trending-up', cols: 12, sm: 6, md: 3 },
  { id: 'avg-policy-value', title: 'Avg Policy Value', icon: 'lucide:calculator', cols: 12, sm: 6, md: 3 },
  { id: 'client-acquisition', title: 'New Clients', icon: 'lucide:user-check', cols: 12, sm: 6, md: 3 },
  
  // Client-Focused Cards
  { id: 'inactive-clients', title: 'Inactive Clients', icon: 'lucide:user-x', cols: 12, md: 6 },
  { id: 'vip-clients', title: 'VIP Clients', icon: 'lucide:crown', cols: 12, md: 6 },
  
  // Operational Cards
  { id: 'recent-documents', title: 'Recent Documents', icon: 'lucide:file-text', cols: 12, md: 6 },
  { id: 'policy-transactions', title: 'Recent Policy Transactions', icon: 'lucide:history', cols: 12, md: 6 },
  
  // Comparative/Analytics Cards
  { id: 'month-over-month', title: 'Month over Month', icon: 'lucide:contrast', cols: 12, md: 6 },
  { id: 'year-over-year', title: 'Year over Year', icon: 'lucide:calendar', cols: 12, md: 6 },
]

// Active cards configuration
const activeCards = ref<string[]>([])

// Dashboard sections
const sections = ref<DashboardSection[]>([
  { id: 'stats', title: 'Quick Stats', collapsed: false, cardIds: [] },
  { id: 'financial', title: 'Financial Overview', collapsed: false, cardIds: [] },
  { id: 'performance', title: 'Performance Metrics', collapsed: false, cardIds: [] },
  { id: 'operations', title: 'Operations', collapsed: false, cardIds: [] }
])

// Card size configurations (cols out of 12)
const cardSizes = ref<Record<string, number>>({})
const sizeOptions: SizeOption[] = [
  { value: 3, label: 'Small', icon: 'lucide:columns-2' },
  { value: 4, label: 'Medium', icon: 'lucide:panel-left' },
  { value: 6, label: 'Large', icon: 'lucide:layout-dashboard' },
  { value: 12, label: 'Full', icon: 'lucide:layout-dashboard' }
]

// Load dashboard configuration from localStorage
const loadDashboardConfig = (): void => {
  // Load active cards
  const saved = localStorage.getItem('dashboardConfig')
  if (saved) {
    try {
      activeCards.value = JSON.parse(saved) as string[]
    } catch (e) {
      activeCards.value = availableCards.map(card => card.id)
    }
  } else {
    activeCards.value = availableCards.map(card => card.id)
  }
  
  // Load sections
  const savedSections = localStorage.getItem('dashboardSections')
  if (savedSections) {
    try {
      sections.value = JSON.parse(savedSections) as DashboardSection[]
    } catch (e) {
      initializeDefaultSections()
    }
  } else {
    initializeDefaultSections()
  }
  
  // Load card sizes
  const savedSizes = localStorage.getItem('dashboardCardSizes')
  if (savedSizes) {
    try {
      cardSizes.value = JSON.parse(savedSizes) as Record<string, number>
    } catch (e) {
      cardSizes.value = {}
    }
  }
}

// Initialize default sections with card assignments
const initializeDefaultSections = (): void => {
  const statsCards = ['stats-clients', 'stats-policies', 'stats-activities', 'stats-activity']
  const financialCards = ['monthly-earnings', 'ytd-earnings', 'book-value', 'premium-volume-trend', 'revenue-by-lob-chart']
  const performanceCards = ['retention-rate', 'policy-growth', 'avg-policy-value', 'client-acquisition']
  const operationsCards = ['recent-clients', 'recent-activities', 'overdue-activities', 'recent-documents', 'policy-transactions', 'upcoming-renewals', 'lob-breakdown', 'top-companies', 'inactive-clients', 'vip-clients', 'month-over-month', 'year-over-year', 'quick-actions']
  
  sections.value = [
    { id: 'stats', title: 'Quick Stats', collapsed: false, cardIds: statsCards.filter(id => activeCards.value.includes(id)) },
    { id: 'financial', title: 'Financial Overview', collapsed: false, cardIds: financialCards.filter(id => activeCards.value.includes(id)) },
    { id: 'performance', title: 'Performance Metrics', collapsed: false, cardIds: performanceCards.filter(id => activeCards.value.includes(id)) },
    { id: 'operations', title: 'Operations', collapsed: false, cardIds: operationsCards.filter(id => activeCards.value.includes(id)) }
  ]
}

// Save dashboard configuration to localStorage
const saveDashboardConfig = (): void => {
  localStorage.setItem('dashboardConfig', JSON.stringify(activeCards.value))
  localStorage.setItem('dashboardSections', JSON.stringify(sections.value))
  localStorage.setItem('dashboardCardSizes', JSON.stringify(cardSizes.value))
}

// Section management
const addSection = (): void => {
  const newSection: DashboardSection = {
    id: `section-${Date.now()}`,
    title: 'New Section',
    collapsed: false,
    cardIds: []
  }
  sections.value.push(newSection)
  saveDashboardConfig()
}

const deleteSection = (sectionId: string): void => {
  const sectionIndex = sections.value.findIndex(s => s.id === sectionId)
  if (sectionIndex >= 0) {
    const section = sections.value[sectionIndex]
    if (!section) return
    
    // Move cards to first section
    const cardsToMove = section.cardIds
    if (sections.value.length > 1 && cardsToMove.length > 0) {
      const targetSection = sections.value.find((_, idx) => idx !== sectionIndex)
      if (targetSection) {
        targetSection.cardIds.push(...cardsToMove)
      }
    }
    sections.value.splice(sectionIndex, 1)
    saveDashboardConfig()
  }
}

const toggleSectionCollapse = (sectionId: string): void => {
  const section = sections.value.find(s => s.id === sectionId)
  if (section) {
    section.collapsed = !section.collapsed
    saveDashboardConfig()
  }
}

// Card resizing
const getCardSize = (cardId: string): number => {
  const config = getCardConfig(cardId)
  return cardSizes.value[cardId] || config?.md || 6
}

const setCardSize = (cardId: string, size: number): void => {
  cardSizes.value[cardId] = size
  saveDashboardConfig()
}

const cycleCardSize = (cardId: string): void => {
  const currentSize = getCardSize(cardId)
  const currentIndex = sizeOptions.findIndex(opt => opt.value === currentSize)
  const nextIndex = (currentIndex + 1) % sizeOptions.length
  const nextOption = sizeOptions[nextIndex]
  if (nextOption) {
    setCardSize(cardId, nextOption.value)
  }
}

// Determine the default section for a card based on its category
const getDefaultSectionForCard = (cardId: string): string => {
  const statsCards = ['stats-clients', 'stats-policies', 'stats-activities', 'stats-activity']
  const financialCards = ['monthly-earnings', 'ytd-earnings', 'book-value', 'premium-volume-trend', 'revenue-by-lob-chart']
  const performanceCards = ['retention-rate', 'policy-growth', 'avg-policy-value', 'client-acquisition']
  if (statsCards.includes(cardId)) return 'stats'
  if (financialCards.includes(cardId)) return 'financial'
  if (performanceCards.includes(cardId)) return 'performance'
  return 'operations'
}

// Toggle card visibility — syncs both activeCards and sections
const toggleCard = (cardId: string): void => {
  const index = activeCards.value.indexOf(cardId)
  if (index >= 0) {
    // Remove from activeCards
    activeCards.value.splice(index, 1)
    // Remove from whichever section it currently lives in
    for (const section of sections.value) {
      const sectionIndex = section.cardIds.indexOf(cardId)
      if (sectionIndex >= 0) {
        section.cardIds.splice(sectionIndex, 1)
        break
      }
    }
  } else {
    // Add to activeCards
    activeCards.value.push(cardId)
    // Add to the appropriate section (or first available)
    const targetSectionId = getDefaultSectionForCard(cardId)
    const section = sections.value.find(s => s.id === targetSectionId) ?? sections.value[0]
    if (section && !section.cardIds.includes(cardId)) {
      section.cardIds.push(cardId)
    }
  }
  saveDashboardConfig()
}

// Check if card is active
const isCardActive = (cardId: string): boolean => {
  return activeCards.value.includes(cardId)
}

// Get component for card type
const getCardComponent = (cardId: string): any => {
  const statsCards = ['stats-clients', 'stats-policies', 'stats-activities', 'stats-activity']
  const financialCards = ['monthly-earnings', 'ytd-earnings', 'book-value', 'premium-volume-trend', 'revenue-by-lob-chart']
  const performanceCards = ['retention-rate', 'policy-growth', 'avg-policy-value', 'client-acquisition']
  const clientCards = ['recent-clients', 'inactive-clients', 'vip-clients']
  const operationalCards = ['recent-activities', 'overdue-activities', 'recent-documents', 'policy-transactions']
  const analyticsCards = ['upcoming-renewals', 'lob-breakdown', 'top-companies', 'month-over-month', 'year-over-year']
  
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
const getCardConfig = (cardId: string): DashboardCard | undefined => {
  return availableCards.find(card => card.id === cardId)
}

onMounted(async (): Promise<void> => {
  loadDashboardConfig()
  loading.value = true
  try {
    
    // Load card stats from new endpoint
    const statsRes = await api.get('/dashboard/card-stats')
    stats.value = statsRes.data

    // Load recent data
    const [clientsRes, activitiesRes, overdueRes] = await Promise.all([
      clientApi.getAll({ page: 1, per_page: 5, sort: 'created_at', order: 'desc' }),
      activitiesApi.getAll({ page: 1, per_page: 5, 'filter[status_eq]': 'open', sort: 'follow_up_date', order: 'asc' }),
      activitiesApi.getAll({ page: 1, per_page: 5, 'filter[status_eq]': 'open', 'filter[overdue]': 'true', sort: 'follow_up_date', order: 'asc' }),
    ])

    recentClients.value = clientsRes.data.data || []
    recentActivities.value = activitiesRes.data.data || []
    overdueActivities.value = overdueRes.data.data || []

    // Load monthly earnings
    await loadMonthlyEarnings()
    
    // Load upcoming renewals
    await loadUpcomingRenewals()
    
    // Load customer type breakdown
    await loadCustomerTypeBreakdown()
    
    // Load top companies
    await loadTopCompanies()
    
    // Load all additional cards (async to not block initial render)
    Promise.all([
      loadYTDEarnings(),
      loadBookValue(),
      loadPremiumVolume(),
      loadRevenueByLOB(),
      loadRetentionRate(),
      loadPolicyGrowth(),
      loadAvgPolicyValue(),
      loadClientAcquisition(),
      loadInactiveClients(),
      loadVIPClients(),
      loadRecentDocuments(),
      loadPolicyTransactions(),
      loadMonthOverMonth(),
      loadYearOverYear()
    ]).catch(err => console.error('Error loading additional cards:', err))

  } catch (error) {
    console.error('Error loading dashboard:', error)
  } finally {
    loading.value = false
  }
})

const loadMonthlyEarnings = async (): Promise<void> => {
  try {
    const today = new Date()
    const month = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}`
    const response = await api.get('/dashboard/stats', { params: { month } })
    monthlyEarnings.value = response.data
  } catch (error) {
    console.error('Error loading monthly earnings:', error)
  }
}

const loadUpcomingRenewals = async (): Promise<void> => {
  try {
    const today = new Date()
    const fiveDaysFromNow = new Date(today)
    fiveDaysFromNow.setDate(today.getDate() + 5)
    
    const response = await policyApi.getAll({
      page: 1,
      per_page: 100,
      'filter[is_active_eq]': true,
      sort: 'expiry_date',
      order: 'asc'
    })
    
    // Filter for policies expiring in the next 5 days
    upcomingRenewals.value = (response.data.data || []).filter(p => {
      if (!p.expiry_date) return false
      const expiry = new Date(p.expiry_date)
      return expiry >= today && expiry <= fiveDaysFromNow
    }).slice(0, 5)
  } catch (error) {
    console.error('Error loading renewals:', error)
  }
}

const loadCustomerTypeBreakdown = async (): Promise<void> => {
  try {
    const response = await api.get('analytics/customer-type-breakdown')
    customerTypeBreakdown.value = response.data
  } catch (error) {
    console.error('Error loading customer type breakdown:', error)
  }
}

const loadTopCompanies = async (): Promise<void> => {
  try {
    const response = await api.get('analytics/top-insurance-companies', {
      params: { limit: 5 }
    })
    topCompanies.value = response.data.companies || []
  } catch (error) {
    console.error('Error loading top companies:', error)
  }
}

// Financial/Revenue loading functions
const loadEarningsData = async (): Promise<EarningsData | null> => {
  // Only fetch if not already cached
  if (cachedEarningsData.value) return cachedEarningsData.value
  
  try {
    const response = await api.get('analytics/earnings', {
      params: { fiscal_year: currentFiscalYear.value }
    })
    cachedEarningsData.value = response.data
    return response.data
  } catch (error) {
    console.error('Error loading earnings data:', error)
    return null
  }
}

const loadYTDEarnings = async (): Promise<void> => {
  try {
    const data = await loadEarningsData()
    if (data) {
      ytdEarnings.value = {
        totalcommission: data.summary.total,
        newbusinesscommission: data.summary.new_business,
        renewalcommission: data.summary.renewal
      }
    }
  } catch (error) {
    console.error('Error loading YTD earnings:', error)
  }
}

const loadBookValue = async (): Promise<void> => {
  try {
    const response = await api.get('analytics/book-of-business', {
      params: {
        active_only: true,
        include_unassigned: true
      }
    })
    bookValue.value = {
      totalPremium: response.data.summary.total_premium,
      totalCommission: response.data.summary.total_commission,
      count: response.data.summary.total_policies
    }
  } catch (error) {
    console.error('Error loading book value:', error)
  }
}

const loadPremiumVolume = async (): Promise<void> => {
  try {
    // Get last 12 months
    const months = []
    const now = new Date()
    for (let i = 11; i >= 0; i--) {
      const date = new Date(now.getFullYear(), now.getMonth() - i, 1)
      months.push({
        month: `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`,
        label: date.toLocaleDateString('en-US', { month: 'short', year: 'numeric' })
      })
    }
    
    // Use batch endpoint - single API call for all 12 months!
    const monthsParam = months.map(m => m.month).join(',')
    const response = await api.get('dashboard/stats', { params: { months: monthsParam } })
    
    // Map response to chart data
    premiumVolume.value = months.map(({ month, label }) => ({
      label,
      premium: response.data[month]?.totalpremium || 0
    }))
  } catch (error) {
    console.error('Error loading premium volume:', error)
  }
}

const loadRevenueByLOB = async (): Promise<void> => {
  try {
    // Use cached earnings data instead of making another API call
    const data = await loadEarningsData()
    if (!data) return
    
    revenueByLOB.value = (data.by_line_of_business || [])
      .map(lob => ({ name: lob.name, revenue: lob.total }))
      .slice(0, 5)
  } catch (error) {
    console.error('Error loading revenue by LOB:', error)
  }
}

// Performance/Activity loading functions
const loadRetentionRate = async (): Promise<void> => {
  try {
    const response = await api.get('analytics/retention-rate')
    retentionRate.value = response.data
  } catch (error) {
    console.error('Error loading retention rate:', error)
  }
}

const loadPolicyGrowth = async (): Promise<void> => {
  try {
    const response = await api.get('analytics/policy-growth')
    policyGrowth.value = response.data
  } catch (error) {
    console.error('Error loading policy growth:', error)
  }
}

const loadAvgPolicyValue = async (): Promise<void> => {
  try {
    const response = await api.get('analytics/avg-policy-value')
    avgPolicyValue.value = response.data
  } catch (error) {
    console.error('Error loading avg policy value:', error)
  }
}

const loadClientAcquisition = async (): Promise<void> => {
  try {
    const response = await api.get('analytics/client-acquisition')
    clientAcquisition.value = response.data
  } catch (error) {
    console.error('Error loading client acquisition:', error)
  }
}

// Client-Focused loading functions
const loadInactiveClients = async (): Promise<void> => {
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

const loadVIPClients = async (): Promise<void> => {
  try {
    const response = await api.get('/dashboard/vip-clients')
    vipClients.value = response.data || []
  } catch (error) {
    console.error('Error loading VIP clients:', error)
  }
}

// Operational loading functions
const loadRecentDocuments = async (): Promise<void> => {
  try {
    const response = await api.get('documents', {
      params: { page: 1, per_page: 5, sort: 'upload_date', order: 'desc' }
    })
    recentDocuments.value = response.data.data || []
  } catch (error) {
    console.error('Error loading recent documents:', error)
    recentDocuments.value = []
  }
}

const loadPolicyTransactions = async (): Promise<void> => {
  try {
    const response = await api.get('policy-events', {
      params: { page: 1, per_page: 5, sort: 'event_date', order: 'desc' }
    })
    policyTransactions.value = response.data.data || []
  } catch (error) {
    console.error('Error loading policy transactions:', error)
    policyTransactions.value = []
  }
}

// Comparative/Analytics loading functions
const loadMonthOverMonth = async (): Promise<void> => {
  try {
    const now = new Date()
    const thisMonth = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`
    const lastMonth = `${now.getFullYear()}-${String(now.getMonth()).padStart(2, '0')}`
    
    const [thisMo, lastMo] = await Promise.all([
      api.get('dashboard/stats', { params: { month: thisMonth } }),
      api.get('dashboard/stats', { params: { month: lastMonth } })
    ])
    
    monthOverMonth.value = {
      current: thisMo.data,
      previous: lastMo.data,
      change: thisMo.data?.totalcommission && lastMo.data?.totalcommission
        ? ((thisMo.data.totalcommission - lastMo.data.totalcommission) / lastMo.data.totalcommission * 100).toFixed(1)
        : '0'
    }
  } catch (error) {
    console.error('Error loading month over month:', error)
  }
}

const loadYearOverYear = async (): Promise<void> => {
  try {
    const now = new Date()
    const thisYear = now.getFullYear()
    const lastYear = thisYear - 1
    
    const [thisYr, lastYr] = await Promise.all([
      api.get('dashboard/stats', { params: { year: thisYear } }),
      api.get('dashboard/stats', { params: { year: lastYear } })
    ])
    
    yearOverYear.value = {
      current: thisYr.data,
      previous: lastYr.data,
      change: thisYr.data?.totalcommission && lastYr.data?.totalcommission
        ? ((thisYr.data.totalcommission - lastYr.data.totalcommission) / lastYr.data.totalcommission * 100).toFixed(1)
        : '0'
    }
  } catch (error) {
    console.error('Error loading year over year:', error)
  }
}



const priorityColor = (priority?: string): string => {
  const colors: Record<string, string> = {
    urgent: 'error',
    high: 'warning',
    normal: 'info',
    low: 'default',
  }

  return colors[priority || ''] || 'default'
}

const formatCurrency = (value?: number | string): string => {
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
            <h2 class="text-headline-large mb-2">
              Dashboard
            </h2>
            <p class="text-body-large text-medium-emphasis mb-0">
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
                :icon="editMode ? 'lucide:check' : 'lucide:settings-2'"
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
                icon="lucide:plus"
              />
              Add Card
            </VBtn>
            <VBtn
              v-if="editMode"
              variant="tonal"
              @click="addSection"
            >
              <VIcon
                start
                icon="lucide:grid-3x3"
              />
              Add Section
            </VBtn>
          </div>
        </div>
      </VCol>
    </VRow>

    <!-- Dashboard Sections -->
    <div v-for="section in sections" :key="section.id" class="mb-6">
      <!-- Section Header -->
      <VRow class="mb-2">
        <VCol cols="12">
          <div class="d-flex align-center gap-2">
            <VBtn
              v-if="!editMode"
              icon
              size="small"
              variant="text"
              @click="toggleSectionCollapse(section.id)"
            >
              <VIcon :icon="section.collapsed ? 'lucide:chevron-right' : 'lucide:chevron-down'" />
            </VBtn>
            
            <VTextField
              v-if="editMode"
              v-model="section.title"
              density="compact"
              variant="outlined"
              hide-details
              class="section-title-edit"
              @blur="saveDashboardConfig"
            />
            <h3 v-else class="text-headline-medium mb-0">{{ section.title }}</h3>
            
            <VSpacer />
            
            <VBtn
              v-if="editMode && sections.length > 1"
              icon
              size="small"
              variant="text"
              color="error"
              @click="deleteSection(section.id)"
            >
              <VIcon icon="lucide:trash-2" />
            </VBtn>
          </div>
        </VCol>
      </VRow>

      <!-- Section Cards -->
      <VRow v-show="!section.collapsed">
        <VueDraggable
          v-model="section.cardIds"
          :disabled="!editMode"
          @end="saveDashboardConfig"
          class="d-flex flex-wrap w-100"
          handle=".drag-handle"
          group="dashboard-cards"
        >
          <VCol
            v-for="cardId in section.cardIds"
            :key="cardId"
            :cols="12"
            :md="getCardSize(cardId)"
          >
            <VCard :class="{ 'dashboard-card-edit': editMode }" class="h-100">
              <!-- Edit Mode Controls -->
              <div v-if="editMode" class="edit-mode-controls pa-2">
                <VIcon class="drag-handle cursor-move" icon="lucide:grip-vertical" size="20" />
                <VSpacer />
                <VBtn
                  icon
                  size="x-small"
                  variant="text"
                  @click="cycleCardSize(cardId)"
                  class="me-1"
                >
                  <VIcon icon="lucide:maximize-2" size="18" />
                </VBtn>
                <VBtn
                  icon
                  size="x-small"
                  variant="text"
                  color="error"
                  @click="toggleCard(cardId)"
                >
                  <VIcon icon="lucide:x" size="18" />
                </VBtn>
              </div>

          <!-- Card Content -->
          <component
            :is="getCardComponent(cardId)"
            :card-id="cardId"
            :stats="stats"
            :monthly-earnings="monthlyEarnings"
            :ytd-earnings="ytdEarnings"
            :book-value="bookValue"
            :premium-volume="premiumVolume"
            :revenue-by-l-o-b="revenueByLOB"
            :retention-rate="retentionRate"
            :policy-growth="policyGrowth"
            :avg-policy-value="avgPolicyValue"
            :client-acquisition="clientAcquisition"
            :recent-clients="recentClients"
            :inactive-clients="inactiveClients"
            :vip-clients="vipClients"
            :recent-activities="recentActivities"
            :overdue-activities="overdueActivities"
            :recent-documents="recentDocuments"
            :policy-transactions="policyTransactions"
            :upcoming-renewals="upcomingRenewals"
            :customer-type-breakdown="customerTypeBreakdown"
            :top-companies="topCompanies"
            :month-over-month="monthOverMonth"
            :year-over-year="yearOverYear"
            :format-currency="formatCurrency"
            :format-date="formatDate"
            :priority-color="priorityColor"
          />

        </VCard>
      </VCol>
      </VueDraggable>
    </VRow>
    </div>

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

.section-title-edit {
  max-width: 300px;
}
</style>
 

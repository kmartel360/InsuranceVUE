<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import type { ComputedRef } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useDisplay } from 'vuetify'
import { clientApi, policyApi, emailTemplateApi } from '@/services/api'
import activitiesApi from '@/services/activitiesApi'
import documentApi from '@/services/documentApi'
import api from '@/services/api'
import PolicyActionDialog from '@/components/PolicyActionDialog.vue'
import NewPolicyDialog from '@/components/NewPolicyDialog.vue'
import EditPolicyDialog from '@/components/EditPolicyDialog.vue'
import EditEventDialog from '@/components/EditEventDialog.vue'
import DocumentsTab from '@/components/DocumentsTab.vue'
import ActivityDialog from '@/components/ActivityDialog.vue'
import GenerateDocumentDialog from '@/components/GenerateDocumentDialog.vue'
import DocumentUploadDialog from '@/components/DocumentUploadDialog.vue'
import { formatDate } from '@/utils/dateFormat'
import type { Client, Policy, EmailContact, PhoneContact, ClientActivity } from '@/types'

type PolicyAction = 'renewal' | 'policy_change' | 'cancel' | 'reinstate' | 'non_renew' | 'lapse'

interface MergePreview {
  source_client: any
  target_client: any
  policies_to_transfer: any[]
  activities_to_transfer: any[]
  message?: string
  affected_records?: {
    policies_count?: number
    policies?: number
    activities_count?: number
    documents_count?: number
    policy_events?: number
    todos?: number
  }
}

interface EmailTemplate {
  key: string
  name?: string
  subject: string
  body: string
}

interface DocumentCategory {
  id: number
  name: string
}

interface ClientForm {
  customer_code: string
  customer_type: 'personal' | 'commercial'
  name: string
  first_name: string
  last_name: string
  first_name_2: string
  last_name_2: string
  company_name: string
  contact: string
  phones: PhoneContact[]
  emails: EmailContact[]
  address: string
  address1: string
  address2: string
  city: string
  province: string
  postal_code: string
  active: boolean
}

const route = useRoute()
const router = useRouter()
const { smAndDown, mdAndUp } = useDisplay()

const loading = ref<boolean>(false)
const showMobileMenu = ref<boolean>(false)
const client = ref<Client | null>(null)
const tab = ref<string>('policies')

const policies = ref<Policy[]>([])
const loadingPolicies = ref<boolean>(false)

const activities = ref<ClientActivity[]>([])
const loadingActivities = ref<boolean>(false)
const activityStatusFilter = ref<string>('all')
const activityTypeFilter = ref<string>('all')
const showActivityDialog = ref<boolean>(false)
const editingActivity = ref<ClientActivity | null>(null)

const commercialApplications = ref<any[]>([])
const loadingApplications = ref<boolean>(false)

const inactivePoliciesExpanded = ref<boolean>(false)
const quotedPoliciesExpanded = ref<boolean>(true) // open by default so quotes are visible

// Edit-quote dialog state
const showEditPolicyDialog = ref<boolean>(false)
const editingPolicy = ref<Policy | null>(null)

const openEditPolicyDialog = (policy: Policy): void => {
  editingPolicy.value = policy
  showEditPolicyDialog.value = true
}

const handleEditPolicySuccess = async (): Promise<void> => {
  actionSuccess.value = true
  actionMessage.value = 'Quote updated successfully'
  await loadClient()
  setTimeout(() => { actionSuccess.value = false; actionMessage.value = '' }, 3000)
}

const handleEditPolicyError = (msg: string): void => {
  actionError.value = true
  actionMessage.value = msg || 'Failed to update quote'
  setTimeout(() => { actionError.value = false; actionMessage.value = '' }, 5000)
}

// Merge dialog
const showMergeDialog = ref<boolean>(false)
const mergeSourceCode = ref<string>('')
const mergeDryRun = ref<boolean>(true)
const mergePreview = ref<MergePreview | null>(null)

// Policy action dialog
const showActionDialog = ref<boolean>(false)
const selectedPolicy = ref<Policy | null>(null)
const selectedAction = ref<PolicyAction>('renewal')
const actionSuccess = ref<boolean>(false)
const actionError = ref<boolean>(false)
const actionMessage = ref<string>('')

// New policy dialog
const showNewPolicyDialog = ref<boolean>(false)

// Edit event dialog
const showEditEventDialog = ref<boolean>(false)
const selectedEvent = ref<any>(null)

// Document dialogs
const showGenerateDialog = ref<boolean>(false)
const showUploadDialog = ref<boolean>(false)
const documentCategories = ref<DocumentCategory[]>([])

// Email dialog
const showEmailDialog = ref<boolean>(false)
const emailTemplates = ref<Record<string, EmailTemplate>>({})
const selectedEmailTemplate = ref<string | null>('renewal')
const loadingEmailTemplates = ref<boolean>(false)

// Edit client dialog
const showEditClientDialog = ref<boolean>(false)
const formValid = ref<boolean>(false)
const clientForm = ref<ClientForm>({
  customer_code: '',
  customer_type: 'personal',
  name: '',
  first_name: '',
  last_name: '',
  first_name_2: '',
  last_name_2: '',
  company_name: '',
  contact: '',
  phones: [],
  emails: [],
  address: '',
  address1: '',
  address2: '',
  city: '',
  province: 'ON',
  postal_code: '',
  active: true,
})

const rules = {
  required: (v: any) => !!v || 'Required',
  customerCode: (v: string) => /^\d{6}$/.test(v) || 'Must be exactly 6 digits',
  email: (v: string) => !v || /.+@.+\..+/.test(v) || 'Invalid email',
}

const provinces: string[] = [
  'AB', 'BC', 'MB', 'NB', 'NL', 'NS', 'NT', 'NU', 'ON', 'PE', 'QC', 'SK', 'YT'
]

const addPhone = (): void => {
  clientForm.value.phones.push({ type: 'mobile', number: '' })
}

const removePhone = (index: number): void => {
  clientForm.value.phones.splice(index, 1)
}

const addEmail = (): void => {
  clientForm.value.emails.push({ type: 'personal', email: '' })
}

const removeEmail = (index: number): void => {
  clientForm.value.emails.splice(index, 1)
}

// Computed property for auto-generated display name
const displayName: ComputedRef<string> = computed(() => {
  if (clientForm.value.customer_type === 'commercial') {
    return clientForm.value.company_name || ''
  } else {
    // Personal client - format as "Lastname, Firstname & ..."
    const firstName1 = clientForm.value.first_name?.trim() || ''
    const lastName1 = clientForm.value.last_name?.trim() || ''
    const firstName2 = clientForm.value.first_name_2?.trim() || ''
    const lastName2 = clientForm.value.last_name_2?.trim() || ''
    
    if (!firstName1 && !lastName1 && !firstName2 && !lastName2) {
      return ''
    }
    
    // Build first person's name
    let name = ''
    if (lastName1 && firstName1) {
      name = `${lastName1}, ${firstName1}`
    } else if (lastName1) {
      name = lastName1
    } else if (firstName1) {
      name = firstName1
    }
    
    // Add second person if exists
    if (firstName2 || lastName2) {
      // Check if they have the same last name
      if (lastName2 && lastName2 === lastName1) {
        // Same last name: "Lastname, Firstname1 & Firstname2"
        if (firstName2) {
          name += ` & ${firstName2}`
        }
      } else {
        // Different last names: "Lastname1, Firstname1 & Lastname2, Firstname2"
        if (lastName2 && firstName2) {
          name += ` & ${lastName2}, ${firstName2}`
        } else if (lastName2) {
          name += ` & ${lastName2}`
        } else if (firstName2) {
          name += ` & ${firstName2}`
        }
      }
    }
    
    return name
  }
})

const policyHeaders: any[] = [
  { title: 'Policy Number', key: 'policy_number', sortable: true },
  { title: 'Carrier', key: 'insurance_company', sortable: true },
  { title: 'Line of Business', key: 'line_of_business', sortable: true },
  { title: 'Start Date', key: 'start_date', sortable: true },
  { title: 'Expiry Date', key: 'expiry_date', sortable: true },
  { title: 'Premium', key: 'latest_premium', sortable: true },
  { title: 'Commission', key: 'actual_commission', sortable: true },
  { title: 'Status', key: 'is_active', sortable: true },
  { title: 'Actions', key: 'actions', sortable: false },
]

const activityHeaders: any[] = [
  { title: 'Created', key: 'created_at', sortable: true },
  { title: 'Type', key: 'activity_type', sortable: true },
  { title: 'Policy', key: 'policy', sortable: false },
  { title: 'Description', key: 'description', sortable: false },
  { title: 'Priority', key: 'priority', sortable: true },
  { title: 'Status', key: 'status', sortable: true },
  { title: 'Follow Up', key: 'follow_up_date', sortable: true },
  { title: 'Actions', key: 'actions', sortable: false },
]

const eventHeaders: any[] = [
  { title: 'Type', key: 'transaction_type' },
  { title: 'Date', key: 'start_date' },
  { title: 'Premium', key: 'premium' },
  { title: 'Commission', key: 'actual_commission' },
  { title: 'Actions', key: 'actions', sortable: false },
]

const priorityColor = (priority?: string): string => {
  if (!priority) return 'default'
  const colors: Record<string, string> = {
    urgent: 'error',
    high: 'warning',
    normal: 'info',
    low: 'default',
  }

  return colors[priority] || 'default'
}

const activityTypeDisplay = (type: string): string => {
  const types: Record<string, string> = {
    manual: 'Manual',
    policy_change: 'Policy Change',
    policy_renewal: 'Policy Renewal',
    policy_cancellation: 'Policy Cancellation',
    document_generated: 'Document Generated',
    document_uploaded: 'Document Uploaded',
    email_sent: 'Email Sent',
    certificate_issued: 'Certificate Issued',
    follow_up: 'Follow Up',
    call: 'Call',
    meeting: 'Meeting',
    note: 'Note'
  }
  return types[type] || type
}

const statusColor = (status: string): string => {
  return status === 'open' ? 'success' : 'default'
}

// Check if policy is commercial
const isCommercialPolicy = (policy: Policy): boolean => {
  // Prefer the LOB's coverage_type field; fall back to hardcoded IDs for legacy data
  if (policy.lob_coverage_type !== undefined && policy.lob_coverage_type !== null)
    return policy.lob_coverage_type === 'commercial'
  const lobId = Number(policy.line_of_business_id)
  return !!(policy.line_of_business_id && [1, 2, 3].includes(lobId))
}

// Check if policy is auto
const isAutoPolicy = (policy: Policy): boolean => {
  // Prefer the LOB's coverage_type field; fall back to hardcoded IDs for legacy data
  if (policy.lob_coverage_type !== undefined && policy.lob_coverage_type !== null)
    return policy.lob_coverage_type === 'auto'
  const lobId = Number(policy.line_of_business_id)
  const lobName = policy.line_of_business?.toUpperCase()
  return !!(policy.line_of_business_id && lobId === 4) || lobName === 'AUTO'
}

const navigateToCommercialCoverage = (policy: Policy): void => {
  router.push(`/policies/${policy.id}/commercial-coverage`)
}

const navigateToAutoCoverage = (policy: Policy): void => {
  router.push(`/policies/${policy.id}/auto-coverage`)
}

const transactionTypeColor = (type: string): string => {
  const colors: Record<string, string> = {
    NBS: 'primary',
    RWL: 'success',
    REW: 'success',
    PCH: 'warning',
    XLC: 'error',
    CANCEL: 'error',
    REI: 'info',
    REINSTATE: 'info',
    NRW: 'warning',
    LAP: 'secondary',
  }
  return colors[type] || 'default'
}

const transactionTypeLabel = (type: string): string => {
  const labels: Record<string, string> = {
    NBS: 'New Business',
    RWL: 'Renewal',
    REW: 'Rewrite',
    PCH: 'Policy Change',
    XLC: 'Cancellation',
    CANCEL: 'Cancel',
    REI: 'Reinstatement',
    REINSTATE: 'Reinstate',
    NRW: 'Non-Renewal',
    LAP: 'Lapsed',
  }
  return labels[type] || type
}

const openActionDialog = (policy: Policy, action: string): void => {
  selectedPolicy.value = policy
  selectedAction.value = action as PolicyAction
  showActionDialog.value = true
  actionSuccess.value = false
  actionError.value = false
  actionMessage.value = ''
}

const issuePolicy = async (policy: Policy): Promise<void> => {
  try {
    await policyApi.issuePolicy(policy.id)
    actionSuccess.value = true
    actionError.value = false
    actionMessage.value = `Policy ${policy.policy_number} has been issued.`
    await loadClient()
    setTimeout(() => {
      actionSuccess.value = false
      actionMessage.value = ''
    }, 3000)
  } catch (error: any) {
    actionSuccess.value = false
    actionError.value = true
    const errMsg = error?.response?.data?.error || 'Failed to issue policy'
    const detail = error?.response?.data?.message || ''
    actionMessage.value = detail ? `${errMsg}: ${detail}` : errMsg
    setTimeout(() => {
      actionError.value = false
      actionMessage.value = ''
    }, 5000)
  }
}

const handleActionSuccess = async (): Promise<void> => {
  actionSuccess.value = true
  actionError.value = false
  actionMessage.value = `Policy action completed successfully`
  // Reload client, policies, and activities to get updated data
  await loadClient()
  await loadActivities()
  setTimeout(() => {
    actionSuccess.value = false
    actionMessage.value = ''
  }, 3000)
}

const handleActionError = (error: string): void => {
  actionSuccess.value = false
  actionError.value = true
  actionMessage.value = error || 'Failed to perform action'
  setTimeout(() => {
    actionError.value = false
    actionMessage.value = ''
  }, 5000)
}

const handleNewPolicySuccess = async (): Promise<void> => {
  actionSuccess.value = true
  actionError.value = false
  actionMessage.value = 'Policy created successfully'
  // Reload client, policies, and activities to get updated data
  await loadClient()
  await loadActivities()
  setTimeout(() => {
    actionSuccess.value = false
    actionMessage.value = ''
  }, 3000)
}

const handleNewPolicyError = (error: string): void => {
  actionSuccess.value = false
  actionError.value = true
  actionMessage.value = error || 'Failed to create policy'
  setTimeout(() => {
    actionError.value = false
    actionMessage.value = ''
  }, 5000)
}

const editEvent = (event: any): void => {
  selectedEvent.value = event
  showEditEventDialog.value = true
}

const handleEditEventSuccess = async (): Promise<void> => {
  actionSuccess.value = true
  actionError.value = false
  actionMessage.value = 'Event updated successfully'
  
  // Reload client to refresh policy data
  await loadClient()
  
  setTimeout(() => {
    actionSuccess.value = false
    actionMessage.value = ''
  }, 3000)
}

const handleEditEventError = (error: string): void => {
  actionSuccess.value = false
  actionError.value = true
  actionMessage.value = error || 'Failed to update event'
  setTimeout(() => {
    actionError.value = false
    actionMessage.value = ''
  }, 5000)
}

const deleteEvent = async (event: any, _policy: Policy): Promise<void> => {
  if (!confirm(`Are you sure you want to delete this ${transactionTypeLabel(event.transaction_type)} event?${event.transaction_type === 'NBS' ? '\n\nWarning: This will also delete the entire policy record.' : ''}`)) {
    return
  }

  try {
    const response = await policyApi.deleteEvent(event.id)
    actionSuccess.value = true
    actionError.value = false
    
    if ((response as any).data?.policy_deleted) {
      actionMessage.value = `${event.transaction_type} event and policy deleted successfully`
    } else {
      actionMessage.value = 'Event deleted successfully'
    }
    
    // Reload client to refresh policy data
    await loadClient()
    setTimeout(() => {
      actionSuccess.value = false
      actionMessage.value = ''
    }, 3000)
  } catch (error: any) {
    actionSuccess.value = false
    actionError.value = true
    // Show both error and message if available
    const errorMsg = error?.response?.data?.error || 'Failed to delete event'
    const detailMsg = error?.response?.data?.message || ''
    actionMessage.value = detailMsg ? `${errorMsg}: ${detailMsg}` : errorMsg
    setTimeout(() => {
      actionError.value = false
      actionMessage.value = ''
    }, 5000)
  }
}

// Computed properties for active/inactive/quoted policies
const activePolicies: ComputedRef<Policy[]> = computed(() => {
  return policies.value.filter(p => p.is_active && !!p.issued_at)
})

const quotedPolicies: ComputedRef<Policy[]> = computed(() => {
  return policies.value.filter(p => p.is_active && !p.issued_at)
})

const inactivePolicies: ComputedRef<Policy[]> = computed(() => {
  return policies.value.filter(p => !p.is_active)
})

const loadEmailTemplates = async (): Promise<void> => {
  loadingEmailTemplates.value = true
  try {
    const response = await emailTemplateApi.getAll()
    emailTemplates.value = {}
    response.data.data.forEach(template => {
      emailTemplates.value[template.key] = template
    })
    // Set default to renewal if available, otherwise first template
    const keys = Object.keys(emailTemplates.value)
    if (keys.length > 0) {
      selectedEmailTemplate.value = emailTemplates.value['renewal'] ? 'renewal' : (keys[0] || null)
    } else {
      selectedEmailTemplate.value = null
    }
  } catch (error: any) {
    console.error('Error loading email templates:', error)
  } finally {
    loadingEmailTemplates.value = false
  }
}

const openEmailDialog = (): void => {
  if (!client.value || !client.value.emails || client.value.emails.length === 0) {
    actionError.value = true
    actionMessage.value = 'This client does not have an email address on file.'
    return
  }
  showEmailDialog.value = true
}

const sendEmail = async (templateKey: string | null = null): Promise<void> => {
  if (!client.value) return
  
  // Get primary email or first email
  const primaryEmail = client.value.emails?.find(e => e.type === 'primary')?.email || client.value.emails?.[0]?.email
  
  if (!primaryEmail) {
    actionError.value = true
    actionMessage.value = 'This client does not have an email address on file.'
    return
  }
  
  let subject = ''
  let body = ''
  
  if (templateKey && emailTemplates.value[templateKey]) {
    // Use template with variable substitution
    const template = emailTemplates.value[templateKey]
    subject = template.subject
    body = template.body
    
    // Simple variable replacement (can be enhanced to use backend rendering)
    const replacements: Record<string, string> = {
      client_name: client.value.name || '',
      name: client.value.name || '',
      first_name: client.value.first_name || '',
      last_name: client.value.last_name || '',
      company_name: client.value.company_name || '',
      contact: client.value.contact || '',
      phone: client.value.phones?.[0]?.number || '',
      email: primaryEmail,
      customer_code: client.value.customer_code || '',
      address: client.value.address || '',
      address1: client.value.address1 || '',
      address2: client.value.address2 || '',
      city: client.value.city || '',
      province: client.value.province || '',
      postal_code: client.value.postal_code || ''
    }
    
    Object.keys(replacements).forEach(key => {
      const regex = new RegExp(`\\{${key}\\}`, 'g')
      subject = subject.replace(regex, replacements[key] || '')
      body = body.replace(regex, replacements[key] || '')
    })
  }
  
  // Encode for mailto URL
  const encodedSubject = encodeURIComponent(subject)
  const encodedBody = encodeURIComponent(body)
  
  // Open default email client
  window.location.href = `mailto:${client.value.email}?subject=${encodedSubject}&body=${encodedBody}`
  
  // Close dialog
  showEmailDialog.value = false
}

const loadClient = async (): Promise<void> => {
  loading.value = true
  try {
    const response = await clientApi.getOne(route.params.customerCode as string, {
      include: 'policies'
    })
    client.value = response.data
    
    // If client has policies included, use them
    if (response.data.policies) {
      policies.value = Array.isArray(response.data.policies) ? response.data.policies : []
    }
  } catch (error: any) {
    console.error('Error loading client:', error)
  } finally {
    loading.value = false
  }
}

const loadPolicies = async (): Promise<void> => {
  // If policies were already loaded with client, skip
  if (policies.value.length > 0) {
    return
  }
  
  loadingPolicies.value = true
  try {
    const response = await policyApi.getAll({
      'filter[client_customer_code_eq]': route.params.customerCode,
    })
    const data = response.data.data || response.data
    policies.value = Array.isArray(data) ? data : []
  } catch (error: any) {
    console.error('Error loading policies:', error)
  } finally {
    loadingPolicies.value = false
  }
}

const loadActivities = async (): Promise<void> => {
  loadingActivities.value = true
  try {
    const params: Record<string, any> = {
      'filter[client_customer_code_eq]': route.params.customerCode as string,
      sort: 'created_at',
      order: 'desc',
      include: 'policy,document'
    }
    
    // Apply status filter
    if (activityStatusFilter.value !== 'all') {
      params['filter[status_eq]'] = activityStatusFilter.value
    }
    
    // Apply type filter
    if (activityTypeFilter.value === 'documents') {
      // Filter for document-related activity types
      params['filter[activity_type_in]'] = 'document_generated,document_uploaded,certificate_issued'
    } else if (activityTypeFilter.value !== 'all') {
      params['filter[activity_type_eq]'] = activityTypeFilter.value
    }
    
    const response = await activitiesApi.getAll(params)
    activities.value = (response.data.data || response.data) as ClientActivity[]
    console.log('Loaded activities:', activities.value)
  } catch (error: any) {
    console.error('Error loading activities:', error)
  } finally {
    loadingActivities.value = false
  }
}

const toggleActivityStatus = async (activity: ClientActivity): Promise<void> => {
  try {
    const newStatus = activity.status === 'open' ? 'closed' : 'open'
    await activitiesApi.update(activity.id, { status: newStatus })
    await loadActivities()
  } catch (error: any) {
    console.error('Error toggling activity status:', error)
    alert('Failed to update activity status')
  }
}

const downloadActivityDocument = async (activity: ClientActivity): Promise<void> => {
  if (!activity.related_document_id) return
  
  try {
    const blob = await documentApi.downloadDocument(activity.related_document_id)
    // Create download link
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `document-${activity.related_document_id}.pdf`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
  } catch (error: any) {
    console.error('Error downloading document:', error)
    alert('Failed to download document')
  }
}

const openActivityDialog = (activity: ClientActivity | null = null): void => {
  editingActivity.value = activity
  showActivityDialog.value = true
}

const handleActivitySaved = async (): Promise<void> => {
  showActivityDialog.value = false
  await loadActivities()
}

const handleDocumentGenerated = async (): Promise<void> => {
  showGenerateDialog.value = false
  await loadActivities()
}

const handleDocumentUploaded = async (formData: FormData): Promise<void> => {
  if (!client.value) return
  
  try {
    await documentApi.uploadDocument(client.value.customer_code, formData)
    showUploadDialog.value = false
    await loadActivities()
  } catch (error: any) {
    console.error('Upload failed:', error)
    alert(error.response?.data?.error || 'Upload failed')
  }
}

const loadDocumentCategories = async (): Promise<void> => {
  try {
    const response = await documentApi.getCategories('client_document')
    // Handle both direct array and data-wrapped response
    if (Array.isArray(response)) {
      documentCategories.value = response as DocumentCategory[]
    } else if (response && typeof response === 'object' && 'data' in response) {
      documentCategories.value = ((response as any).data || []) as DocumentCategory[]
    } else {
      documentCategories.value = []
    }
  } catch (error: any) {
    console.error('Failed to load document categories:', error)
  }
}

const performMerge = async (): Promise<void> => {
  if (!mergeSourceCode.value) {
    return
  }

  try {
    const response = await clientApi.merge(
      route.params.customerCode as string,
      mergeSourceCode.value,
      mergeDryRun.value,
    )

    if (mergeDryRun.value) {
      mergePreview.value = response.data
    }
    else {
      showMergeDialog.value = false
      loadClient()
      loadPolicies()
      // loadTodos() // TODO: Implement if needed
    }
  } catch (error: any) {
    console.error('Error merging clients:', error)
  }
}

const editClient = (): void => {
  if (!client.value) return
  
  // Initialize phones array - use JSON array if exists, otherwise migrate from legacy
  let phonesArray = []
  if (client.value.phones && client.value.phones.length > 0) {
    phonesArray = JSON.parse(JSON.stringify(client.value.phones))
  } else if (client.value.phone && client.value.phone.trim()) {
    phonesArray = [{ type: 'primary', number: client.value.phone.trim() }]
  }

  // Initialize emails array - use JSON array if exists, otherwise migrate from legacy
  let emailsArray = []
  if (client.value.emails && client.value.emails.length > 0) {
    emailsArray = JSON.parse(JSON.stringify(client.value.emails))
  } else if (client.value.email && client.value.email.trim()) {
    emailsArray = [{ type: 'primary', email: client.value.email.trim() }]
  }

  // Copy all editable fields from the client
  clientForm.value = {
    customer_code: client.value.customer_code,
    customer_type: (client.value.customer_type as 'personal' | 'commercial') || 'personal',
    name: client.value.name || '',
    first_name: client.value.first_name || '',
    last_name: client.value.last_name || '',
    first_name_2: client.value.first_name_2 || '',
    last_name_2: client.value.last_name_2 || '',
    company_name: client.value.company_name || '',
    contact: client.value.contact || '',
    phones: phonesArray,
    emails: emailsArray,
    address: client.value.address || '',
    address1: client.value.address1 || '',
    address2: client.value.address2 || '',
    city: client.value.city || '',
    province: client.value.province || 'ON',
    postal_code: client.value.postal_code || '',
    active: client.value.active ?? true,
  }
  showEditClientDialog.value = true
}

const closeEditClientDialog = (): void => {
  showEditClientDialog.value = false
  clientForm.value = {
    customer_code: '',
    customer_type: 'personal',
    name: '',
    first_name: '',
    last_name: '',
    first_name_2: '',
    last_name_2: '',
    company_name: '',
    contact: '',
    phones: [],
    emails: [],
    address: '',
    address1: '',
    address2: '',
    city: '',
    province: 'ON',
    postal_code: '',
    active: true,
  }
}

const saveClient = async (): Promise<void> => {
  if (!formValid.value || !client.value)
    return

  try {
    const oldCustomerCode = client.value.customer_code
    const newCustomerCode = clientForm.value.customer_code
    
    // Check if customer code has changed
    if (oldCustomerCode !== newCustomerCode) {
      // Call the special change-code endpoint
      await clientApi.changeCustomerCode(oldCustomerCode, newCustomerCode)
      
      closeEditClientDialog()
      
      // Navigate to the new customer code URL
      await router.push(`/clients/${newCustomerCode}`)
      
      // Show success message
      actionSuccess.value = true
      actionError.value = false
      actionMessage.value = `Customer code changed from ${oldCustomerCode} to ${newCustomerCode}`
      
      setTimeout(() => {
        actionSuccess.value = false
        actionMessage.value = ''
      }, 3000)
    } else {
      // Normal update (no customer code change)
      // Build update data with all fields
      const updateData: any = {
        customer_code: clientForm.value.customer_code,
        customer_type: clientForm.value.customer_type,
        name: displayName.value || clientForm.value.name,
        first_name: clientForm.value.first_name || null,
        last_name: clientForm.value.last_name || null,
        first_name_2: clientForm.value.first_name_2 || null,
        last_name_2: clientForm.value.last_name_2 || null,
        company_name: clientForm.value.company_name || null,
        contact: clientForm.value.contact || null,
        phones: clientForm.value.phones || [],
        emails: clientForm.value.emails || [],
        address: clientForm.value.address1 || clientForm.value.address || null,
        address1: clientForm.value.address1 || null,
        address2: clientForm.value.address2 || null,
        city: clientForm.value.city || null,
        province: clientForm.value.province || null,
        postal_code: clientForm.value.postal_code || null,
        active: clientForm.value.active,
      }
      
      await clientApi.update(clientForm.value.customer_code, updateData)
      closeEditClientDialog()
      await loadClient()
      actionSuccess.value = true
      actionError.value = false
      actionMessage.value = 'Client updated successfully'
      setTimeout(() => {
        actionSuccess.value = false
        actionMessage.value = ''
      }, 3000)
    }
  } catch (error: any) {
    console.error('Error saving client:', error)
    actionSuccess.value = false
    actionError.value = true
    actionMessage.value = error?.response?.data?.error || 'Failed to update client'
    setTimeout(() => {
      actionError.value = false
      actionMessage.value = ''
    }, 5000)
  }
}

// Create commercial application using dynamic wizard
const createNewCommercialApplication = (): void => {
  router.push({
    name: 'commercial-application-wizard',
    params: { 
      clientCode: route.params.customerCode as string,
      id: 'new' 
    }
  })
}

const loadCommercialApplications = async (): Promise<void> => {
  loadingApplications.value = true
  try {
    const response = await api.get(`/commercial-applications?client_code=${route.params.customerCode as string}`)
    commercialApplications.value = response.data.data || []
  } catch (error: any) {
    console.error('Failed to load commercial applications:', error)
    console.error('Error details:', error.response?.data)
  } finally {
    loadingApplications.value = false
  }
}

const openCommercialApplication = (app: any): void => {
  router.push(`/clients/${route.params.customerCode as string}/commercial-applications/${app.id}`)
}

const applicationStatusColor = (status: string): string => {
  const colors: Record<string, string> = {
    draft: 'grey',
    completed: 'blue',
    submitted: 'orange',
    bound: 'success'
  }
  return colors[status] || 'grey'
}

const applicationTypeLabel = (type: string): string => {
  const labels: Record<string, string> = {
    contractor_no_location: 'Contractors (No Business Location)',
    contractor_with_location: 'Contractors (With Business Location)',
    business_services: 'Business Services'
  }
  return labels[type] || type
}

onMounted(async () => {
  // Load client first (includes policies with include parameter)
  await loadClient()
  
  // Load all other data in parallel for faster page load
  await Promise.all([
    loadActivities(),
    loadCommercialApplications(),
    loadEmailTemplates(),
    loadDocumentCategories()
  ])
})
</script>

<template>
  <div>
    <VCard :loading="loading">
      <VCardTitle class="d-flex align-center pe-2">
        <VBtn
          icon
          variant="text"
          @click="router.push('/clients')"
        >
          <VIcon icon="lucide:arrow-left" />
        </VBtn>
        <span :class="smAndDown ? 'text-body-large' : ''">Client Details</span>
        <VSpacer />
        
        <!-- Actions Menu -->
        <VMenu v-model="showMobileMenu">
          <template #activator="{ props }">
            <VBtn v-bind="props" color="primary" :prepend-icon="mdAndUp ? 'lucide:menu' : ''">
              <VIcon v-if="smAndDown" icon="lucide:menu" />
              <span v-if="mdAndUp">Actions</span>
            </VBtn>
          </template>
          <VList>
            <VListItem @click="openEmailDialog" :disabled="!client?.email">
              <template #prepend>
                <VIcon icon="lucide:send" color="info" />
              </template>
              <VListItemTitle>Send Email</VListItemTitle>
            </VListItem>
            <VListItem @click="editClient">
              <template #prepend>
                <VIcon icon="lucide:pencil" color="warning" />
              </template>
              <VListItemTitle>Edit Client</VListItemTitle>
            </VListItem>
            <VListItem @click="showNewPolicyDialog = true">
              <template #prepend>
                <VIcon icon="lucide:file-plus" color="success" />
              </template>
              <VListItemTitle>New Policy</VListItemTitle>
            </VListItem>
            <VListItem @click="createNewCommercialApplication">
              <template #prepend>
                <VIcon icon="lucide:files" color="secondary" />
              </template>
              <VListItemTitle>Commercial Application</VListItemTitle>
            </VListItem>
            <VListItem @click="showGenerateDialog = true">
              <template #prepend>
                <VIcon icon="lucide:file-text" color="success" />
              </template>
              <VListItemTitle>Generate Document</VListItemTitle>
            </VListItem>
            <VListItem @click="showUploadDialog = true">
              <template #prepend>
                <VIcon icon="lucide:upload-cloud" color="primary" />
              </template>
              <VListItemTitle>Upload Document</VListItemTitle>
            </VListItem>
            <VListItem @click="showMergeDialog = true">
              <template #prepend>
                <VIcon icon="lucide:git-merge" color="primary" />
              </template>
              <VListItemTitle>Merge Client</VListItemTitle>
            </VListItem>
          </VList>
        </VMenu>
      </VCardTitle>

      <VCardText v-if="client">
        <VRow>
          <VCol
            cols="12"
            md="6"
          >
            <VList lines="two">
              <VListItem>
                <VListItemTitle class="font-weight-medium">
                  Customer Code
                </VListItemTitle>
                <VListItemSubtitle>{{ client.customer_code }}</VListItemSubtitle>
              </VListItem>
              <VListItem>
                <VListItemTitle class="font-weight-medium">
                  Name
                </VListItemTitle>
                <VListItemSubtitle>{{ client.name }}</VListItemSubtitle>
              </VListItem>
              <VListItem v-if="client.customer_type">
                <VListItemTitle class="font-weight-medium">
                  Customer Type
                </VListItemTitle>
                <VListItemSubtitle>
                  <VChip size="small" :color="client.customer_type === 'commercial' ? 'primary' : 'info'">
                    {{ client.customer_type }}
                  </VChip>
                </VListItemSubtitle>
              </VListItem>
              <VListItem>
                <VListItemTitle class="font-weight-medium">
                  Email
                </VListItemTitle>
                <VListItemSubtitle>
                  <div v-if="client.emails && client.emails.length > 0">
                    <div v-for="(email, idx) in client.emails" :key="idx" class="mb-1">
                      <a :href="`mailto:${email.email}`" class="text-decoration-none">
                        {{ email.email }}
                      </a>
                      <VChip v-if="email.type" size="x-small" class="ml-1" variant="tonal">{{ email.type }}</VChip>
                    </div>
                  </div>
                  <div v-else class="text-disabled">No email addresses</div>
                </VListItemSubtitle>
              </VListItem>
              <VListItem>
                <VListItemTitle class="font-weight-medium">
                  Phone
                </VListItemTitle>
                <VListItemSubtitle>
                  <div v-if="client.phones && client.phones.length > 0">
                    <div v-for="(phone, idx) in client.phones" :key="idx" class="mb-1">
                      {{ phone.number }}
                      <VChip v-if="phone.type" size="x-small" class="ml-1" variant="tonal">{{ phone.type }}</VChip>
                    </div>
                  </div>
                  <div v-else class="text-disabled">No phone numbers</div>
                </VListItemSubtitle>
              </VListItem>
            </VList>
          </VCol>
          <VCol
            cols="12"
            md="6"
          >
            <VList lines="two">
              <VListItem>
                <VListItemTitle class="font-weight-medium">
                  Address
                </VListItemTitle>
                <VListItemSubtitle>
                  <template v-if="client.address || client.address1">
                    {{ client.address || client.address1 }}<br>
                    <span v-if="client.address2">{{ client.address2 }}<br></span>
                    {{ client.city }}{{ client.province ? ', ' + client.province : '' }} {{ client.postal_code }}
                  </template>
                  <template v-else>
                    —
                  </template>
                </VListItemSubtitle>
              </VListItem>
              <VListItem>
                <VListItemTitle class="font-weight-medium">
                  Status
                </VListItemTitle>
                <VListItemSubtitle>
                  <VChip
                    :color="client.active ? 'success' : 'error'"
                    size="small"
                  >
                    {{ client.active ? 'Active' : 'Inactive' }}
                  </VChip>
                </VListItemSubtitle>
              </VListItem>
              <VListItem v-if="client.total_premium">
                <VListItemTitle class="font-weight-medium">
                  Total Premium
                </VListItemTitle>
                <VListItemSubtitle class="text-headline-small text-primary">
                  {{ client.total_premium_formatted || '$0.00' }}
                </VListItemSubtitle>
              </VListItem>
              <VListItem v-if="client.total_commission">
                <VListItemTitle class="font-weight-medium">
                  Total Commission
                </VListItemTitle>
                <VListItemSubtitle class="text-headline-small text-success">
                  {{ client.total_commission_formatted || '$0.00' }}
                </VListItemSubtitle>
              </VListItem>
            </VList>
          </VCol>
        </VRow>

        <VDivider class="my-4" />

        <!-- Tabs -->
        <VTabs
          v-model="tab"
          class="mb-4"
          :show-arrows="smAndDown"
          :center-active="smAndDown"
        >
          <VTab value="policies">
            <VIcon :start="mdAndUp" icon="lucide:file-lock" :size="smAndDown ? 20 : undefined" />
            <span v-if="mdAndUp">Policies</span>
          </VTab>
          <VTab value="commercial-apps">
            <VIcon :start="mdAndUp" icon="lucide:files" :size="smAndDown ? 20 : undefined" />
            <span v-if="mdAndUp">Commercial Applications</span>
          </VTab>
          <VTab value="activities">
            <VIcon :start="mdAndUp" icon="lucide:list-checks-2" :size="smAndDown ? 20 : undefined" />
            <span v-if="mdAndUp">Activities</span>
          </VTab>
          <VTab value="documents">
            <VIcon :start="mdAndUp" icon="lucide:folder" :size="smAndDown ? 20 : undefined" />
            <span v-if="mdAndUp">Documents</span>
          </VTab>
        </VTabs>

        <VWindow v-model="tab" :touch="false">
          <VWindowItem value="policies">
            <!-- Quoted Policies (Collapsible) -->
            <VCard v-if="quotedPolicies.length > 0" flat class="mb-4">
              <VCardTitle
                class="text-headline-small d-flex align-center cursor-pointer"
                @click="quotedPoliciesExpanded = !quotedPoliciesExpanded"
              >
                <VIcon
                  :icon="quotedPoliciesExpanded ? 'lucide:chevron-down' : 'lucide:chevron-right'"
                  size="small"
                  class="me-2"
                />
                <VIcon icon="lucide:file-edit" color="warning" class="me-2" />
                Quoted Policies
                <VChip size="small" color="warning" class="ms-2">{{ quotedPolicies.length }}</VChip>
              </VCardTitle>
              <VCardText v-show="quotedPoliciesExpanded">
                <div :style="smAndDown ? 'overflow-x: auto;' : ''">
                  <VDataTable
                    :headers="policyHeaders"
                    :items="quotedPolicies"
                    :loading="loadingPolicies"
                    density="comfortable"
                    show-expand
                    :items-per-page="-1"
                    hide-default-footer
                  >
                    <template #item.is_active>
                      <VChip color="warning" size="small">Quoted</VChip>
                    </template>
                    <template #item.latest_premium="{ item }">
                      <span v-if="item.latest_premium">
                        ${{ Number(item.latest_premium).toLocaleString('en-US', { minimumFractionDigits: 2 }) }}
                      </span>
                      <span v-else class="text-disabled">—</span>
                    </template>
                    <template #item.actual_commission>
                      <span class="text-disabled">—</span>
                    </template>
                    <template #item.line_of_business="{ item }">
                      <span>{{ item.line_of_business || '—' }}</span>
                    </template>
                    <template #item.insurance_company="{ item }">
                      <span>{{ item.insurance_company || '—' }}</span>
                    </template>
                    <template #item.start_date="{ item }">
                      <span v-if="item.start_date">{{ formatDate(item.start_date) }}</span>
                    </template>
                    <template #item.expiry_date="{ item }">
                      <span v-if="item.expiry_date">{{ formatDate(item.expiry_date) }}</span>
                    </template>

                    <!-- Actions column -->
                    <template #item.actions="{ item }">
                      <div class="d-flex gap-1">
                        <!-- Edit quote -->
                        <VTooltip location="top">
                          <template #activator="{ props }">
                            <VBtn
                              v-bind="props"
                              icon
                              size="small"
                              variant="text"
                              color="warning"
                              @click="openEditPolicyDialog(item)"
                            >
                              <VIcon icon="lucide:pencil" size="20" />
                            </VBtn>
                          </template>
                          <span>Edit Quote</span>
                        </VTooltip>

                        <!-- Issue button — primary CTA for quotes -->
                        <VTooltip location="top">
                          <template #activator="{ props }">
                            <VBtn
                              v-bind="props"
                              icon
                              size="small"
                              variant="text"
                              color="success"
                              @click="issuePolicy(item)"
                            >
                              <VIcon icon="lucide:check-circle-2" size="20" />
                            </VBtn>
                          </template>
                          <span>Issue Policy</span>
                        </VTooltip>
                      </div>
                    </template>

                    <!-- Expanded row for events -->
                    <template #expanded-row="{ columns, item }">
                      <tr>
                        <td :colspan="columns.length">
                          <div class="pa-4">
                            <div class="text-label-large mb-2 d-flex align-center">
                              <VIcon icon="lucide:history" size="small" class="me-2" />
                              Policy Events
                            </div>
                            <VDataTable
                              v-if="item.events && item.events.length > 0"
                              :headers="eventHeaders"
                              :items="item.events"
                              density="compact"
                              hide-default-footer
                              class="elevation-0"
                            >
                              <template #item.transaction_type="{ item: event }">
                                <VChip
                                  :color="transactionTypeColor(event.transaction_type)"
                                  size="small"
                                  variant="tonal"
                                >
                                  {{ event.transaction_type }}
                                  <VTooltip activator="parent" location="top">
                                    {{ transactionTypeLabel(event.transaction_type) }}
                                  </VTooltip>
                                </VChip>
                              </template>
                              <template #item.start_date="{ item: event }">
                                <span v-if="event.start_date">{{ formatDate(event.start_date) }}</span>
                                <span v-else class="text-disabled">—</span>
                              </template>
                              <template #item.premium="{ item: event }">
                                <span v-if="event.premium">
                                  ${{ Number(event.premium).toLocaleString('en-US', { minimumFractionDigits: 2 }) }}
                                </span>
                                <span v-else class="text-disabled">—</span>
                              </template>
                              <template #item.actual_commission>
                                <span class="text-disabled">—</span>
                              </template>
                              <template #item.actions="{ item: event }">
                                <div class="d-flex gap-1">
                                  <VBtn icon size="x-small" variant="text" color="error" @click="deleteEvent(event, item)">
                                    <VIcon icon="lucide:trash-2" size="16" />
                                    <VTooltip activator="parent" location="top">Delete Event</VTooltip>
                                  </VBtn>
                                </div>
                              </template>
                            </VDataTable>
                            <VAlert v-else type="info" variant="tonal" density="compact">
                              No events recorded for this policy
                            </VAlert>
                          </div>
                        </td>
                      </tr>
                    </template>
                  </VDataTable>
                </div>
              </VCardText>
            </VCard>

            <!-- Active Policies -->
            <div class="mb-6">
              <VCard flat>
                <VCardTitle class="text-headline-small d-flex align-center">
                  <VIcon icon="lucide:check-circle" color="success" class="me-2" />
                  Active Policies
                  <VChip size="small" class="ms-2">{{ activePolicies.length }}</VChip>
                </VCardTitle>
                <VCardText>
                  <div :style="smAndDown ? 'overflow-x: auto;' : ''">
                    <VDataTable
                      v-if="activePolicies.length > 0"
                      :headers="policyHeaders"
                      :items="activePolicies"
                      :loading="loadingPolicies"
                      density="comfortable"
                      show-expand
                      :items-per-page="-1"
                      hide-default-footer
                    >
                    <template #item.is_active>
                      <VChip
                        color="success"
                        size="small"
                      >
                        Active
                      </VChip>
                    </template>
                    <template #item.latest_premium="{ item }">
                      <span v-if="item.latest_premium">
                        ${{ Number(item.latest_premium).toLocaleString('en-US', { minimumFractionDigits: 2 }) }}
                      </span>
                      <span
                        v-else
                        class="text-disabled"
                      >
                        —
                      </span>
                    </template>
                    <template #item.actual_commission="{ item }">
                      <span v-if="item.actual_commission">
                        ${{ Number(item.actual_commission).toLocaleString('en-US', { minimumFractionDigits: 2 }) }}
                      </span>
                      <span
                        v-else
                        class="text-disabled"
                      >
                        —
                      </span>
                    </template>
                    <template #item.line_of_business="{ item }">
                      <span>{{ item.line_of_business || '—' }}</span>
                    </template>
                    <template #item.insurance_company="{ item }">
                      <span>{{ item.insurance_company || '—' }}</span>
                    </template>
                    <template #item.start_date="{ item }">
                      <span v-if="item.start_date">
                        {{ formatDate(item.start_date) }}
                      </span>
                    </template>
                    <template #item.expiry_date="{ item }">
                      <span v-if="item.expiry_date">
                        {{ formatDate(item.expiry_date) }}
                      </span>
                    </template>
                    
                    <!-- Actions column -->
                    <template #item.actions="{ item }">
                      <div class="d-flex gap-1">
                        <VTooltip v-if="isCommercialPolicy(item)" location="top">
                          <template #activator="{ props }">
                            <VBtn
                              v-bind="props"
                              icon
                              size="small"
                              variant="text"
                              color="info"
                              @click="navigateToCommercialCoverage(item)"
                            >
                              <VIcon icon="lucide:shield-check" size="20" />
                            </VBtn>
                          </template>
                          <span>Manage Commercial Coverage</span>
                        </VTooltip>
                        <VTooltip v-if="isAutoPolicy(item)" location="top">
                          <template #activator="{ props }">
                            <VBtn
                              v-bind="props"
                              icon
                              size="small"
                              variant="text"
                              color="info"
                              @click="navigateToAutoCoverage(item)"
                            >
                              <VIcon icon="lucide:car" size="20" />
                            </VBtn>
                          </template>
                          <span>Manage Auto Coverage</span>
                        </VTooltip>
                        
                        <VTooltip location="top">
                          <template #activator="{ props }">
                            <VBtn
                              v-bind="props"
                              icon
                              size="small"
                              variant="text"
                              color="success"
                              @click="openActionDialog(item, 'renewal')"
                            >
                              <VIcon icon="lucide:refresh-cw" size="20" />
                            </VBtn>
                          </template>
                          <span>Renew Policy</span>
                        </VTooltip>
                        
                        <VTooltip location="top">
                          <template #activator="{ props }">
                            <VBtn
                              v-bind="props"
                              icon
                              size="small"
                              variant="text"
                              color="warning"
                              @click="openActionDialog(item, 'policy_change')"
                            >
                              <VIcon icon="lucide:pencil" size="20" />
                            </VBtn>
                          </template>
                          <span>Policy Change</span>
                        </VTooltip>
                        
                        <VTooltip location="top">
                          <template #activator="{ props }">
                            <VBtn
                              v-bind="props"
                              icon
                              size="small"
                              variant="text"
                              color="error"
                              @click="openActionDialog(item, 'cancel')"
                            >
                              <VIcon icon="lucide:x-circle" size="20" />
                            </VBtn>
                          </template>
                          <span>Cancel Policy</span>
                        </VTooltip>

                        <VTooltip v-if="item.is_active" location="top">
                          <template #activator="{ props }">
                            <VBtn
                              v-bind="props"
                              icon
                              size="small"
                              variant="text"
                              color="warning"
                              @click="openActionDialog(item, 'non_renew')"
                            >
                              <VIcon icon="lucide:ban" size="20" />
                            </VBtn>
                          </template>
                          <span>Non-Renewal</span>
                        </VTooltip>

                        <VTooltip v-if="item.is_active" location="top">
                          <template #activator="{ props }">
                            <VBtn
                              v-bind="props"
                              icon
                              size="small"
                              variant="text"
                              color="secondary"
                              @click="openActionDialog(item, 'lapse')"
                            >
                              <VIcon icon="lucide:clock-x" size="20" />
                            </VBtn>
                          </template>
                          <span>Mark as Lapsed</span>
                        </VTooltip>
                      </div>
                    </template>
                    
                    <!-- Expanded row for events -->
                    <template #expanded-row="{ columns, item }">
                      <tr>
                        <td :colspan="columns.length">
                          <div class="pa-4">
                            <div class="text-label-large mb-2 d-flex align-center">
                              <VIcon icon="lucide:history" size="small" class="me-2" />
                              Policy Events
                            </div>
                            <VDataTable
                              v-if="item.events && item.events.length > 0"
                              :headers="eventHeaders"
                              :items="item.events"
                              density="compact"
                              hide-default-footer
                              class="elevation-0"
                            >
                              <template #item.transaction_type="{ item: event }">
                                <VChip
                                  :color="transactionTypeColor(event.transaction_type)"
                                  size="small"
                                  variant="tonal"
                                >
                                  {{ event.transaction_type }}
                                  <VTooltip activator="parent" location="top">
                                    {{ transactionTypeLabel(event.transaction_type) }}
                                  </VTooltip>
                                </VChip>
                              </template>
                              <template #item.start_date="{ item: event }">
                                <span v-if="event.start_date">
                                  {{ formatDate(event.start_date) }}
                                </span>
                                <span v-else class="text-disabled">—</span>
                              </template>
                              <template #item.premium="{ item: event }">
                                <span v-if="event.premium">
                                  ${{ Number(event.premium).toLocaleString('en-US', { minimumFractionDigits: 2 }) }}
                                </span>
                                <span v-else class="text-disabled">—</span>
                              </template>
                              <template #item.actual_commission="{ item: event }">
                                <span v-if="event.actual_commission">
                                  ${{ Number(event.actual_commission).toLocaleString('en-US', { minimumFractionDigits: 2 }) }}
                                </span>
                                <span v-else class="text-disabled">—</span>
                              </template>
                              <template #item.actions="{ item: event }">
                                <div class="d-flex gap-1">
                                  <VBtn
                                    icon
                                    size="x-small"
                                    variant="text"
                                    color="primary"
                                    @click="editEvent(event)"
                                  >
                                    <VIcon icon="lucide:pencil" size="16" />
                                    <VTooltip activator="parent" location="top">
                                      Edit Event
                                    </VTooltip>
                                  </VBtn>
                                  <VBtn
                                    icon
                                    size="x-small"
                                    variant="text"
                                    color="error"
                                    @click="deleteEvent(event, item)"
                                  >
                                    <VIcon icon="lucide:trash-2" size="16" />
                                    <VTooltip activator="parent" location="top">
                                      Delete Event
                                    </VTooltip>
                                  </VBtn>
                                </div>
                              </template>
                            </VDataTable>
                            <VAlert v-else type="info" variant="tonal" density="compact">
                              No events recorded for this policy
                            </VAlert>
                          </div>
                        </td>
                      </tr>
                    </template>
                  </VDataTable>
                  <VAlert v-else type="info" variant="tonal">
                    No active policies
                  </VAlert>
                  </div>
                </VCardText>
              </VCard>
            </div>

            <!-- Inactive Policies (Collapsible) -->
            <VCard v-if="inactivePolicies.length > 0" flat>
              <VCardTitle 
                class="text-headline-small d-flex align-center cursor-pointer"
                @click="inactivePoliciesExpanded = !inactivePoliciesExpanded"
              >
                <VIcon 
                  :icon="inactivePoliciesExpanded ? 'lucide:chevron-down' : 'lucide:chevron-right'" 
                  class="me-2" 
                />
                <VIcon icon="lucide:x-circle" color="error" class="me-2" />
                Inactive Policies
                <VChip size="small" class="ms-2">{{ inactivePolicies.length }}</VChip>
              </VCardTitle>
              <VExpandTransition>
                <VCardText v-show="inactivePoliciesExpanded">
                  <div :style="smAndDown ? 'overflow-x: auto;' : ''">
                    <VDataTable
                      :headers="policyHeaders"
                      :items="inactivePolicies"
                    density="comfortable"
                    show-expand
                  >
                    <template #item.is_active>
                      <VChip
                        color="error"
                        size="small"
                      >
                        Inactive
                      </VChip>
                    </template>
                    <template #item.latest_premium="{ item }">
                      <span v-if="item.latest_premium">
                        ${{ Number(item.latest_premium).toLocaleString('en-US', { minimumFractionDigits: 2 }) }}
                      </span>
                      <span
                        v-else
                        class="text-disabled"
                      >
                        —
                      </span>
                    </template>
                    <template #item.actual_commission="{ item }">
                      <span v-if="item.actual_commission">
                        ${{ Number(item.actual_commission).toLocaleString('en-US', { minimumFractionDigits: 2 }) }}
                      </span>
                      <span
                        v-else
                        class="text-disabled"
                      >
                        —
                      </span>
                    </template>
                    <template #item.line_of_business="{ item }">
                      <span>{{ item.line_of_business || '—' }}</span>
                    </template>
                    <template #item.insurance_company="{ item }">
                      <span>{{ item.insurance_company || '—' }}</span>
                    </template>
                    <template #item.start_date="{ item }">
                      <span v-if="item.start_date">
                        {{ formatDate(item.start_date) }}
                      </span>
                    </template>
                    <template #item.expiry_date="{ item }">
                      <span v-if="item.expiry_date">
                        {{ formatDate(item.expiry_date) }}
                      </span>
                    </template>
                    
                    <!-- Actions column for inactive policies -->
                    <template #item.actions="{ item }">
                      <div class="d-flex gap-1">
                        <VTooltip v-if="isCommercialPolicy(item)" location="top">
                          <template #activator="{ props }">
                            <VBtn
                              v-bind="props"
                              icon
                              size="small"
                              variant="text"
                              color="info"
                              @click="navigateToCommercialCoverage(item)"
                            >
                              <VIcon icon="lucide:shield-check" size="20" />
                            </VBtn>
                          </template>
                          <span>Manage Commercial Coverage</span>
                        </VTooltip>
                        <VTooltip v-if="isAutoPolicy(item)" location="top">
                          <template #activator="{ props }">
                            <VBtn
                              v-bind="props"
                              icon
                              size="small"
                              variant="text"
                              color="info"
                              @click="navigateToAutoCoverage(item)"
                            >
                              <VIcon icon="lucide:car" size="20" />
                            </VBtn>
                          </template>
                          <span>Manage Auto Coverage</span>
                        </VTooltip>
                        <VTooltip location="top">
                          <template #activator="{ props }">
                            <VBtn
                              v-bind="props"
                              icon
                              size="small"
                              variant="text"
                              color="success"
                              @click="openActionDialog(item, 'renewal')"
                            >
                              <VIcon icon="lucide:refresh-cw" size="20" />
                            </VBtn>
                          </template>
                          <span>Renew for New Term</span>
                        </VTooltip>
                        
                        <VTooltip location="top">
                          <template #activator="{ props }">
                            <VBtn
                              v-bind="props"
                              icon
                              size="small"
                              variant="text"
                              color="warning"
                              @click="openActionDialog(item, 'policy_change')"
                            >
                              <VIcon icon="lucide:pencil" size="20" />
                            </VBtn>
                          </template>
                          <span>Policy Change</span>
                        </VTooltip>
                        
                        <VTooltip location="top">
                          <template #activator="{ props }">
                            <VBtn
                              v-bind="props"
                              icon
                              size="small"
                              variant="text"
                              color="info"
                              @click="openActionDialog(item, 'reinstate')"
                            >
                              <VIcon icon="lucide:undo-2" size="20" />
                            </VBtn>
                          </template>
                          <span>Reinstate Policy</span>
                        </VTooltip>
                      </div>
                    </template>
                    
                    <!-- Expanded row for events -->
                    <template #expanded-row="{ columns, item }">
                      <tr>
                        <td :colspan="columns.length">
                          <div class="pa-4">
                            <div class="text-label-large mb-2 d-flex align-center">
                              <VIcon icon="lucide:history" size="small" class="me-2" />
                              Policy Events
                            </div>
                            <VDataTable
                              v-if="item.events && item.events.length > 0"
                              :headers="eventHeaders"
                              :items="item.events"
                              density="compact"
                              hide-default-footer
                              class="elevation-0"
                            >
                              <template #item.transaction_type="{ item: event }">
                                <VChip
                                  :color="transactionTypeColor(event.transaction_type)"
                                  size="small"
                                  variant="tonal"
                                >
                                  {{ event.transaction_type }}
                                  <VTooltip activator="parent" location="top">
                                    {{ transactionTypeLabel(event.transaction_type) }}
                                  </VTooltip>
                                </VChip>
                              </template>
                              <template #item.start_date="{ item: event }">
                                <span v-if="event.start_date">
                                  {{ formatDate(event.start_date) }}
                                </span>
                                <span v-else class="text-disabled">—</span>
                              </template>
                              <template #item.premium="{ item: event }">
                                <span v-if="event.premium">
                                  ${{ Number(event.premium).toLocaleString('en-US', { minimumFractionDigits: 2 }) }}
                                </span>
                                <span v-else class="text-disabled">—</span>
                              </template>
                              <template #item.actual_commission="{ item: event }">
                                <span v-if="event.actual_commission">
                                  ${{ Number(event.actual_commission).toLocaleString('en-US', { minimumFractionDigits: 2 }) }}
                                </span>
                                <span v-else class="text-disabled">—</span>
                              </template>
                              <template #item.actions="{ item: event }">
                                <div class="d-flex gap-1">
                                  <VBtn
                                    icon
                                    size="x-small"
                                    variant="text"
                                    color="primary"
                                    @click="editEvent(event)"
                                  >
                                    <VIcon icon="lucide:pencil" size="16" />
                                    <VTooltip activator="parent" location="top">
                                      Edit Event
                                    </VTooltip>
                                  </VBtn>
                                  <VBtn
                                    icon
                                    size="x-small"
                                    variant="text"
                                    color="error"
                                    @click="deleteEvent(event, item)"
                                  >
                                    <VIcon icon="lucide:trash-2" size="16" />
                                    <VTooltip activator="parent" location="top">
                                      Delete Event
                                    </VTooltip>
                                  </VBtn>
                                </div>
                              </template>
                            </VDataTable>
                            <VAlert v-else type="info" variant="tonal" density="compact">
                              No events recorded for this policy
                            </VAlert>
                          </div>
                        </td>
                      </tr>
                    </template>
                  </VDataTable>
                  </div>
                </VCardText>
              </VExpandTransition>
            </VCard>
          </VWindowItem>

          <VWindowItem value="commercial-apps">
            <VCard flat>
              <VCardTitle class="text-headline-small d-flex align-center flex-wrap">
                <VIcon icon="lucide:files" class="me-2" />
                <span class="me-2">Commercial Applications</span>
                <VChip size="small" class="me-2">{{ commercialApplications.length }}</VChip>
                <VSpacer v-if="mdAndUp" />
                <VBtn
                  color="primary"
                  :size="smAndDown ? 'small' : 'default'"
                  :prepend-icon="mdAndUp ? 'lucide:plus' : ''"
                  class="mt-2 mt-md-0"
                  @click="router.push(`/clients/${route.params.customerCode}/commercial-applications/new`)"
                >
                  <VIcon v-if="smAndDown" icon="lucide:plus" />
                  <span v-if="mdAndUp">New Commercial Application</span>
                  <span v-else>New</span>
                </VBtn>
              </VCardTitle>
              <VCardText>
                <div :style="smAndDown ? 'overflow-x: auto;' : ''">
                  <VDataTable
                    v-if="commercialApplications.length > 0"
                    :headers="[
                    { title: 'Application Type', key: 'application_type' },
                    { title: 'Status', key: 'status' },
                    { title: 'Created', key: 'created_at' },
                    { title: 'Updated', key: 'updated_at' },
                    { title: 'Actions', key: 'actions', sortable: false }
                  ]"
                  :items="commercialApplications"
                  :loading="loadingApplications"
                  density="comfortable"
                  :items-per-page="-1"
                  hide-default-footer
                >
                  <template #item.application_type="{ item }">
                    {{ applicationTypeLabel(item.application_type) }}
                  </template>
                  <template #item.status="{ item }">
                    <VChip
                      :color="applicationStatusColor(item.status)"
                      size="small"
                    >
                      {{ item.status?.toUpperCase() || 'DRAFT' }}
                    </VChip>
                  </template>
                  <template #item.created_at="{ item }">
                    {{ formatDate(item.created_at) }}
                  </template>
                  <template #item.updated_at="{ item }">
                    {{ formatDate(item.updated_at) }}
                  </template>
                  <template #item.actions="{ item }">
                    <VBtn
                      size="small"
                      color="primary"
                      variant="text"
                      @click="openCommercialApplication(item)"
                    >
                      <VIcon icon="lucide:eye" />
                      Open
                    </VBtn>
                  </template>
                </VDataTable>
                <div v-else class="text-center py-8 text-disabled">
                  <VIcon icon="lucide:files" size="48" class="mb-4" />
                  <p>No commercial applications yet.</p>
                  <p class="text-body-medium">Create one using the button above.</p>
                </div>
                </div>
              </VCardText>
            </VCard>
          </VWindowItem>

          <VWindowItem value="activities">
            <VCard flat>
              <VCardText>
                <!-- Header and Filters -->
                <div class="d-flex flex-column flex-md-row justify-space-between align-start align-md-center gap-3 pb-2">
                  <div class="text-headline-small">
                    <VIcon icon="lucide:list-checks-2" class="me-2" />
                    Activities
                  </div>
                  <div class="d-flex flex-column flex-md-row gap-2 align-stretch align-md-center" style="width: 100%; max-width: 100%;">
                    <VBtn
                      color="primary"
                      size="small"
                      prepend-icon="lucide:plus"
                      @click="openActivityDialog()"
                      class="flex-shrink-0"
                    >
                      <span v-if="mdAndUp">New Activity</span>
                      <span v-else>New</span>
                    </VBtn>
                    <VSelect
                      v-model="activityTypeFilter"
                      :items="[
                        { value: 'all', title: 'All Types' },
                        { value: 'documents', title: 'Documents Only' },
                        { value: 'policy_change', title: 'Policy Changes' },
                        { value: 'policy_renewal', title: 'Renewals' },
                        { value: 'manual', title: 'Manual' },
                      ]"
                      density="compact"
                      :style="smAndDown ? '' : 'max-width: 180px'"
                      label="Type"
                      hide-details
                      @update:model-value="loadActivities"
                    />
                    <VSelect
                      v-model="activityStatusFilter"
                      :items="[
                        { value: 'all', title: 'All' },
                        { value: 'open', title: 'Open' },
                        { value: 'closed', title: 'Closed' },
                      ]"
                      density="compact"
                      :style="smAndDown ? '' : 'max-width: 150px'"
                      label="Status"
                      hide-details
                      @update:model-value="loadActivities"
                    />
                  </div>
                </div>
              </VCardText>
              <VDivider />
              <VCardText>
                <div :style="smAndDown ? 'overflow-x: auto;' : ''">
                  <VDataTable
                    :headers="activityHeaders"
                  :items="activities"
                  :loading="loadingActivities"
                  density="comfortable"
                >
                  <template #item.created_at="{ item }">
                    <span class="text-body-small">{{ formatDate(item.created_at) }}</span>
                  </template>

                  <template #item.activity_type="{ item }">
                    <VChip size="small" variant="tonal" :color="item.related_document_category ? 'primary' : 'default'">
                      {{ item.related_document_category || activityTypeDisplay(item.activity_type) }}
                    </VChip>
                  </template>

                  <template #item.policy="{ item }">
                    <span v-if="item.related_policy_number" class="text-body-medium">
                      {{ item.related_policy_number }}
                    </span>
                    <span v-else class="text-disabled">—</span>
                  </template>

                  <template #item.description="{ item }">
                    <div class="text-truncate" style="max-width: 300px;" :title="item.description">
                      {{ item.description || '—' }}
                    </div>
                  </template>

                  <template #item.priority="{ item }">
                    <VChip
                      :color="priorityColor(item.priority)"
                      size="small"
                    >
                      {{ item.priority?.toUpperCase() }}
                    </VChip>
                  </template>

                  <template #item.status="{ item }">
                    <VChip
                      :color="statusColor(item.status || 'open')"
                      size="small"
                      @click="toggleActivityStatus(item)"
                      style="cursor: pointer;"
                    >
                      <VIcon :icon="item.status === 'open' ? 'lucide:circle' : 'lucide:check-circle-2'" size="14" class="me-1" />
                      {{ item.status?.toUpperCase() }}
                    </VChip>
                  </template>

                  <template #item.follow_up_date="{ item }">
                    <span :class="item.follow_up_date ? 'text-warning' : 'text-disabled'">
                      {{ formatDate(item.follow_up_date) }}
                    </span>
                  </template>

                  <template #item.actions="{ item }">
                    <!-- Download button for document activities -->
                    <VBtn
                      v-if="item.related_document_id && ['document_generated', 'document_uploaded', 'certificate_issued'].includes(item.activity_type)"
                      icon
                      size="small"
                      variant="text"
                      color="primary"
                      @click="downloadActivityDocument(item)"
                    >
                      <VIcon icon="lucide:download" />
                      <VTooltip activator="parent" location="top">
                        Download Document
                      </VTooltip>
                    </VBtn>
                    <VBtn
                      icon
                      size="small"
                      variant="text"
                      @click="openActivityDialog(item)"
                    >
                      <VIcon icon="lucide:pencil" />
                      <VTooltip activator="parent" location="top">
                        Edit Activity
                      </VTooltip>
                    </VBtn>
                    <VBtn
                      icon
                      size="small"
                      variant="text"
                      @click="openActivityDialog(item)"
                    >
                      <VIcon icon="lucide:eye" />
                      <VTooltip activator="parent" location="top">
                        View Details
                      </VTooltip>
                    </VBtn>
                  </template>
                </VDataTable>
                </div>
              </VCardText>
            </VCard>
          </VWindowItem>

          <VWindowItem value="documents">
            <DocumentsTab
              :customer-code="(route.params.customerCode as string)"
              :policies="policies"
              :categories="documentCategories"
            />
          </VWindowItem>
        </VWindow>
      </VCardText>
    </VCard>

    <!-- Merge Dialog -->
    <VDialog
      v-model="showMergeDialog"
      max-width="600"
    >
      <VCard>
        <VCardTitle>Merge Client</VCardTitle>
        <VCardText>
          <p class="mb-4">
            Merge another client into <strong>{{ client?.name }}</strong> ({{ client?.customer_code }}).
            All policies, events, and todos will be transferred.
          </p>
          <VTextField
            v-model="mergeSourceCode"
            label="Source Client Code (to merge from)"
            hint="6-digit customer code"
            persistent-hint
          />
          <VCheckbox
            v-model="mergeDryRun"
            label="Dry run (preview only)"
          />

          <VAlert
            v-if="mergePreview"
            type="info"
            class="mt-4"
          >
            <strong>Preview:</strong><br>
            {{ mergePreview.message }}<br>
            Policies: {{ mergePreview.affected_records?.policies || 0 }}<br>
            Events: {{ mergePreview.affected_records?.policy_events || 0 }}<br>
            Todos: {{ mergePreview.affected_records?.todos || 0 }}
          </VAlert>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="showMergeDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            @click="performMerge"
          >
            {{ mergeDryRun ? 'Preview' : 'Merge' }}
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Policy Action Dialog -->
    <PolicyActionDialog
      v-model="showActionDialog"
      :policy="selectedPolicy"
      :action="selectedAction"
      @success="handleActionSuccess"
      @error="handleActionError"
    />

    <!-- New Policy Dialog -->
    <NewPolicyDialog
      v-if="client"
      v-model="showNewPolicyDialog"
      :client="client"
      @success="handleNewPolicySuccess"
      @error="handleNewPolicyError"
    />

    <!-- Edit Quote Dialog -->
    <EditPolicyDialog
      v-if="editingPolicy"
      v-model="showEditPolicyDialog"
      :policy="editingPolicy"
      @success="handleEditPolicySuccess"
      @error="handleEditPolicyError"
    />

    <!-- Edit Event Dialog -->
    <EditEventDialog
      v-model="showEditEventDialog"
      :event="selectedEvent"
      @success="handleEditEventSuccess"
      @error="handleEditEventError"
    />

    <!-- Edit Client Dialog -->
    <VDialog
      v-model="showEditClientDialog"
      max-width="900"
      scrollable
      persistent
    >
      <VCard>
        <VCardTitle class="d-flex align-center">
          <VIcon icon="lucide:pencil" color="warning" class="me-2" />
          Edit Client
        </VCardTitle>
        <VCardText>
          <VForm v-model="formValid">
            <VRow>
              <!-- Basic Info -->
              <VCol cols="12">
                <div class="text-body-large font-weight-medium mb-2">Basic Information</div>
              </VCol>
              <VCol cols="12" md="6">
                <VTextField
                  v-model="clientForm.customer_code"
                  label="Customer Code *"
                  :rules="[rules.required, rules.customerCode]"
                  hint="Exactly 6 digits"
                  persistent-hint
                />
                <VAlert
                  v-if="client && clientForm.customer_code !== client.customer_code"
                  type="warning"
                  variant="tonal"
                  class="mt-2"
                  density="compact"
                >
                  <template #text>
                    <div class="text-body-small">
                      <strong>Warning:</strong> Changing the customer code will update all related records (policies, documents, todos).
                      The page will refresh with the new code.
                    </div>
                  </template>
                </VAlert>
              </VCol>
              <VCol cols="12" md="6">
                <VSelect
                  v-model="clientForm.customer_type"
                  label="Customer Type"
                  :items="[{title: 'Personal', value: 'personal'}, {title: 'Commercial', value: 'commercial'}]"
                />
              </VCol>
              <VCol cols="12">
                <VTextField
                  :model-value="displayName"
                  label="Display Name (Auto-generated)"
                  readonly
                  variant="filled"
                  hint="Automatically generated from company name or personal names"
                  persistent-hint
                  bg-color="grey-lighten-4"
                />
              </VCol>

              <!-- Personal Info -->
              <VCol cols="12" v-if="clientForm.customer_type === 'personal'">
                <div class="text-body-large font-weight-medium mb-2 mt-2">Personal Details</div>
              </VCol>
              <VCol cols="12" md="6" v-if="clientForm.customer_type === 'personal'">
                <VTextField
                  v-model="clientForm.first_name"
                  label="First Name"
                />
              </VCol>
              <VCol cols="12" md="6" v-if="clientForm.customer_type === 'personal'">
                <VTextField
                  v-model="clientForm.last_name"
                  label="Last Name"
                />
              </VCol>
              <VCol cols="12" md="6" v-if="clientForm.customer_type === 'personal'">
                <VTextField
                  v-model="clientForm.first_name_2"
                  label="Second Person First Name"
                  hint="For joint policies (e.g., spouse)"
                  persistent-hint
                />
              </VCol>
              <VCol cols="12" md="6" v-if="clientForm.customer_type === 'personal'">
                <VTextField
                  v-model="clientForm.last_name_2"
                  label="Second Person Last Name"
                />
              </VCol>

              <!-- Commercial Info -->
              <VCol cols="12" v-if="clientForm.customer_type === 'commercial'">
                <div class="text-body-large font-weight-medium mb-2 mt-2">Commercial Details</div>
              </VCol>
              <VCol cols="12" md="6" v-if="clientForm.customer_type === 'commercial'">
                <VTextField
                  v-model="clientForm.company_name"
                  label="Company Name"
                />
              </VCol>
              <VCol cols="12" md="6" v-if="clientForm.customer_type === 'commercial'">
                <VTextField
                  v-model="clientForm.contact"
                  label="Contact Person"
                />
              </VCol>

              <!-- Contact Info -->
              <VCol cols="12">
                <div class="text-body-large font-weight-medium mb-2 mt-2">Contact Information</div>
              </VCol>
              <!-- Phone Numbers Management -->
              <VCol cols="12">
                <div class="text-body-large font-weight-medium mb-2 mt-4">Phone Numbers</div>
                <div class="d-flex align-center mb-2">
                  <VSpacer />
                  <VBtn
                    size="small"
                    variant="tonal"
                    color="primary"
                    @click="addPhone"
                  >
                    <VIcon start icon="lucide:plus" />
                    Add Phone
                  </VBtn>
                </div>
                
                <VCard
                  v-for="(phoneObj, idx) in clientForm.phones"
                  :key="idx"
                  variant="outlined"
                  class="mb-2 pa-3"
                >
                  <VRow>
                    <VCol cols="12" sm="6">
                      <VTextField
                        v-model="phoneObj.number"
                        label="Phone Number"
                        density="compact"
                        hide-details
                      />
                    </VCol>
                    <VCol cols="12" sm="5">
                      <VTextField
                        v-model="phoneObj.type"
                        label="Type"
                        placeholder="e.g. mobile, home, work"
                        density="compact"
                        hide-details
                      />
                    </VCol>
                    <VCol cols="12" sm="1" class="d-flex align-center">
                      <VBtn
                        icon
                        size="small"
                        variant="text"
                        color="error"
                        @click="removePhone(idx)"
                      >
                        <VIcon icon="lucide:trash-2" />
                      </VBtn>
                    </VCol>
                  </VRow>
                </VCard>
              </VCol>

              <!-- Email Addresses Management -->
              <VCol cols="12">
                <div class="text-body-large font-weight-medium mb-2 mt-2">Email Addresses</div>
                <div class="d-flex align-center mb-2">
                  <VSpacer />
                  <VBtn
                    size="small"
                    variant="tonal"
                    color="primary"
                    @click="addEmail"
                  >
                    <VIcon start icon="lucide:plus" />
                    Add Email
                  </VBtn>
                </div>
                
                <VCard
                  v-for="(emailObj, idx) in clientForm.emails"
                  :key="idx"
                  variant="outlined"
                  class="mb-2 pa-3"
                >
                  <VRow>
                    <VCol cols="12" sm="6">
                      <VTextField
                        v-model="emailObj.email"
                        label="Email"
                        type="email"
                        density="compact"
                        hide-details
                      />
                    </VCol>
                    <VCol cols="12" sm="5">
                      <VTextField
                        v-model="emailObj.type"
                        label="Type"
                        placeholder="e.g. personal, work"
                        density="compact"
                        hide-details
                      />
                    </VCol>
                    <VCol cols="12" sm="1" class="d-flex align-center">
                      <VBtn
                        icon
                        size="small"
                        variant="text"
                        color="error"
                        @click="removeEmail(idx)"
                      >
                        <VIcon icon="lucide:trash-2" />
                      </VBtn>
                    </VCol>
                  </VRow>
                </VCard>
              </VCol>

              <!-- Address -->
              <VCol cols="12">
                <div class="text-body-large font-weight-medium mb-2 mt-2">Address</div>
              </VCol>
              <VCol cols="12">
                <VTextField
                  v-model="clientForm.address1"
                  label="Address Line 1"
                />
              </VCol>
              <VCol cols="12">
                <VTextField
                  v-model="clientForm.address2"
                  label="Address Line 2"
                />
              </VCol>
              <VCol cols="12" md="4">
                <VTextField
                  v-model="clientForm.city"
                  label="City"
                />
              </VCol>
              <VCol cols="12" md="4">
                <VSelect
                  v-model="clientForm.province"
                  label="Province"
                  :items="provinces"
                />
              </VCol>
              <VCol cols="12" md="4">
                <VTextField
                  v-model="clientForm.postal_code"
                  label="Postal Code"
                />
              </VCol>

              <!-- Status -->
              <VCol cols="12">
                <VCheckbox
                  v-model="clientForm.active"
                  label="Active"
                />
              </VCol>
            </VRow>
          </VForm>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="closeEditClientDialog"
          >
            Cancel
          </VBtn>
          <VBtn
            color="warning"
            @click="saveClient"
            :disabled="!formValid"
          >
            Save Changes
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Success/Error Snackbar -->
    <VSnackbar
      v-model="actionSuccess"
      color="success"
      :timeout="3000"
    >
      {{ actionMessage }}
    </VSnackbar>
    
    <VSnackbar
      v-model="actionError"
      color="error"
      :timeout="5000"
    >
      {{ actionMessage }}
    </VSnackbar>

    <!-- Email Dialog -->
    <VDialog
      v-model="showEmailDialog"
      max-width="600"
    >
      <VCard>
        <VCardTitle>
          <VIcon icon="lucide:send" class="me-2" />
          Send Email to {{ client?.name }}
        </VCardTitle>
        <VCardText>
          <VRow>
            <VCol cols="12">
              <VAlert
                type="info"
                variant="tonal"
                class="mb-4"
              >
                <div class="d-flex align-center">
                  <VIcon icon="lucide:info" class="me-2" />
                  <div>
                    <div class="font-weight-medium">Email Address: {{ client?.email }}</div>
                    <div class="text-body-small">This will open your default email client</div>
                  </div>
                </div>
              </VAlert>
            </VCol>
            
            <VCol cols="12">
              <div class="text-label-large mb-2">Choose Email Type:</div>
            </VCol>
            
            <VCol cols="12">
              <VRadioGroup v-model="selectedEmailTemplate">
                <VRadio
                  v-for="(template, key) in emailTemplates"
                  :key="key"
                  :value="key"
                >
                  <template #label>
                    <div>
                      <div class="font-weight-medium">{{ template.name }}</div>
                      <div class="text-body-small text-medium-emphasis">{{ template.subject }}</div>
                    </div>
                  </template>
                </VRadio>
                <VRadio value="blank">
                  <template #label>
                    <div>
                      <div class="font-weight-medium">Blank Email</div>
                      <div class="text-body-small text-medium-emphasis">Start with an empty email</div>
                    </div>
                  </template>
                </VRadio>
              </VRadioGroup>
            </VCol>
          </VRow>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="showEmailDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            @click="sendEmail(selectedEmailTemplate === 'blank' ? null : selectedEmailTemplate)"
          >
            <VIcon start icon="lucide:send" />
            Open Email Client
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Activity Dialog -->
    <ActivityDialog
      v-model="showActivityDialog"
      :activity="editingActivity"
      :prefilled-client-code="client?.customer_code"
      @saved="handleActivitySaved"
    />

    <!-- Generate Document Dialog -->
    <GenerateDocumentDialog
      v-model="showGenerateDialog"
      :preSelectedClient="(route.params.customerCode as string)"
      @generated="handleDocumentGenerated"
    />

    <!-- Upload Document Dialog -->
    <DocumentUploadDialog
      v-model="showUploadDialog"
      :categories="documentCategories"
      :policies="policies"
      @upload="handleDocumentUploaded"
    />
  </div>
</template>

<style scoped>
.cursor-pointer {
  cursor: pointer;
}
</style>
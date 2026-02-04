<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { clientApi, policyApi, todoApi, emailTemplateApi } from '@/services/api'
import activitiesApi from '@/services/activitiesApi'
import documentApi from '@/services/documentApi'
import api from '@/services/api'
import PolicyActionDialog from '@/components/PolicyActionDialog.vue'
import NewPolicyDialog from '@/components/NewPolicyDialog.vue'
import EditEventDialog from '@/components/EditEventDialog.vue'
import DocumentsTab from '@/components/DocumentsTab.vue'
import ActivityDialog from '@/components/ActivityDialog.vue'
import GenerateDocumentDialog from '@/components/GenerateDocumentDialog.vue'
import DocumentUploadDialog from '@/components/DocumentUploadDialog.vue'
import { formatDate, formatDateTime } from '@/utils/dateFormat'

const route = useRoute()
const router = useRouter()

const loading = ref(false)
const client = ref(null)
const tab = ref('policies')

const policies = ref([])
const loadingPolicies = ref(false)

const todos = ref([])
const loadingTodos = ref(false)

const activities = ref([])
const loadingActivities = ref(false)
const activityStatusFilter = ref('all')
const activityTypeFilter = ref('all')
const showActivityDialog = ref(false)
const editingActivity = ref(null)

const commercialApplications = ref([])
const loadingApplications = ref(false)

const inactivePoliciesExpanded = ref(false)

// Merge dialog
const showMergeDialog = ref(false)
const mergeSourceCode = ref('')
const mergeDryRun = ref(true)
const mergePreview = ref(null)

// Policy action dialog
const showActionDialog = ref(false)
const selectedPolicy = ref(null)
const selectedAction = ref('renewal')
const actionSuccess = ref(false)
const actionError = ref(false)
const actionMessage = ref('')

// New policy dialog
const showNewPolicyDialog = ref(false)

// Edit event dialog
const showEditEventDialog = ref(false)
const selectedEvent = ref(null)

// Document dialogs
const showGenerateDialog = ref(false)
const showUploadDialog = ref(false)
const documentCategories = ref([])

// Email dialog
const showEmailDialog = ref(false)
const emailTemplates = ref({})
const selectedEmailTemplate = ref('renewal')
const loadingEmailTemplates = ref(false)

// Edit client dialog
const showEditClientDialog = ref(false)
const formValid = ref(false)
const clientForm = ref({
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
  required: v => !!v || 'Required',
  customerCode: v => /^\d{6}$/.test(v) || 'Must be exactly 6 digits',
  email: v => !v || /.+@.+\..+/.test(v) || 'Invalid email',
}

const provinces = [
  'AB', 'BC', 'MB', 'NB', 'NL', 'NS', 'NT', 'NU', 'ON', 'PE', 'QC', 'SK', 'YT'
]

const addPhone = () => {
  clientForm.value.phones.push({ type: 'mobile', number: '' })
}

const removePhone = (index) => {
  clientForm.value.phones.splice(index, 1)
}

const addEmail = () => {
  clientForm.value.emails.push({ type: 'personal', email: '' })
}

const removeEmail = (index) => {
  clientForm.value.emails.splice(index, 1)
}

// Computed property for auto-generated display name
const displayName = computed(() => {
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

const policyHeaders = [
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

const todoHeaders = [
  { title: 'Status', key: 'completed', width: '80px' },
  { title: 'Priority', key: 'priority', width: '120px' },
  { title: 'Category', key: 'category', width: '120px' },
  { title: 'Task', key: 'note' },
  { title: 'Follow Up', key: 'follow_up_date', width: '150px' },
  { title: 'Actions', key: 'actions', sortable: false, width: '100px' },
]

const activityHeaders = [
  { title: 'Created', key: 'created_at', sortable: true },
  { title: 'Type', key: 'activity_type', sortable: true },
  { title: 'Policy', key: 'policy', sortable: false },
  { title: 'Description', key: 'description', sortable: false },
  { title: 'Priority', key: 'priority', sortable: true },
  { title: 'Status', key: 'status', sortable: true },
  { title: 'Follow Up', key: 'follow_up_date', sortable: true },
  { title: 'Actions', key: 'actions', sortable: false },
]

// Todo dialog state
const showTodoDialog = ref(false)
const editingTodo = ref(null)
const todoForm = ref({
  note: '',
  priority: 'normal',
  category: 'follow_up',
  follow_up_date: null,
  completed: false,
})

const priorityOptions = [
  { title: 'Urgent', value: 'urgent' },
  { title: 'High', value: 'high' },
  { title: 'Normal', value: 'normal' },
  { title: 'Low', value: 'low' },
]

const categoryOptions = [
  { title: 'Follow Up', value: 'follow_up' },
  { title: 'Renewal', value: 'renewal' },
  { title: 'Quote', value: 'quote' },
  { title: 'Policy Review', value: 'policy_review' },
  { title: 'Claim', value: 'claim' },
  { title: 'Other', value: 'other' },
]

const eventHeaders = [
  { title: 'Type', key: 'transaction_type' },
  { title: 'Date', key: 'start_date' },
  { title: 'Premium', key: 'premium' },
  { title: 'Commission', key: 'actual_commission' },
  { title: 'Actions', key: 'actions', sortable: false },
]

const priorityColor = priority => {
  const colors = {
    urgent: 'error',
    high: 'warning',
    normal: 'info',
    low: 'default',
  }

  return colors[priority] || 'default'
}

const activityTypeDisplay = (type) => {
  const types = {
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

const statusColor = (status) => {
  return status === 'open' ? 'success' : 'default'
}

// Check if policy is commercial (LOB 1, 2, or 3)
const isCommercialPolicy = (policy) => {
  // Convert to number since API may return as string
  const lobId = Number(policy.line_of_business_id)
  return policy.line_of_business_id && [1, 2, 3].includes(lobId)
}

const navigateToCommercialCoverage = (policy) => {
  router.push(`/policies/${policy.id}/commercial-coverage`)
}

const transactionTypeColor = type => {
  const colors = {
    NBS: 'primary',
    RWL: 'success',
    REW: 'success',
    PCH: 'warning',
    XLC: 'error',
    CANCEL: 'error',
    REI: 'info',
    REINSTATE: 'info',
  }
  return colors[type] || 'default'
}

const transactionTypeLabel = type => {
  const labels = {
    NBS: 'New Business',
    RWL: 'Renewal',
    REW: 'Rewrite',
    PCH: 'Policy Change',
    XLC: 'Cancellation',
    CANCEL: 'Cancel',
    REI: 'Reinstatement',
    REINSTATE: 'Reinstate',
  }
  return labels[type] || type
}

const openActionDialog = (policy, action) => {
  selectedPolicy.value = policy
  selectedAction.value = action
  showActionDialog.value = true
  actionSuccess.value = false
  actionError.value = false
  actionMessage.value = ''
}

const handleActionSuccess = async () => {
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

const handleActionError = (error) => {
  actionSuccess.value = false
  actionError.value = true
  actionMessage.value = error || 'Failed to perform action'
  setTimeout(() => {
    actionError.value = false
    actionMessage.value = ''
  }, 5000)
}

const handleNewPolicySuccess = async () => {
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

const handleNewPolicyError = (error) => {
  actionSuccess.value = false
  actionError.value = true
  actionMessage.value = error || 'Failed to create policy'
  setTimeout(() => {
    actionError.value = false
    actionMessage.value = ''
  }, 5000)
}

const editEvent = (event) => {
  selectedEvent.value = event
  showEditEventDialog.value = true
}

const handleEditEventSuccess = async () => {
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

const handleEditEventError = (error) => {
  actionSuccess.value = false
  actionError.value = true
  actionMessage.value = error || 'Failed to update event'
  setTimeout(() => {
    actionError.value = false
    actionMessage.value = ''
  }, 5000)
}

const deleteEvent = async (event, policy) => {
  if (!confirm(`Are you sure you want to delete this ${transactionTypeLabel(event.transaction_type)} event?${event.transaction_type === 'NBS' ? '\n\nWarning: This will also delete the entire policy record.' : ''}`)) {
    return
  }

  try {
    const response = await policyApi.deleteEvent(event.id)
    actionSuccess.value = true
    actionError.value = false
    
    if (response.data.policy_deleted) {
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
  } catch (error) {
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

// Computed properties for active/inactive policies
const activePolicies = computed(() => {
  return policies.value.filter(p => p.is_active)
})

const inactivePolicies = computed(() => {
  return policies.value.filter(p => !p.is_active)
})

const loadEmailTemplates = async () => {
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
      selectedEmailTemplate.value = emailTemplates.value['renewal'] ? 'renewal' : keys[0]
    }
  } catch (error) {
    console.error('Error loading email templates:', error)
  } finally {
    loadingEmailTemplates.value = false
  }
}

const openEmailDialog = () => {
  if (!client.value.emails || client.value.emails.length === 0) {
    actionError.value = true
    actionMessage.value = 'This client does not have an email address on file.'
    return
  }
  showEmailDialog.value = true
}

const sendEmail = async (templateKey = null) => {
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
    const replacements = {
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
      subject = subject.replace(regex, replacements[key])
      body = body.replace(regex, replacements[key])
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

const loadClient = async () => {
  loading.value = true
  try {
    const response = await clientApi.getOne(route.params.customerCode, {
      include: 'policies'
    })
    client.value = response.data
    
    // If client has policies included, use them
    if (response.data.policies) {
      policies.value = response.data.policies
    }
  } catch (error) {
    console.error('Error loading client:', error)
  } finally {
    loading.value = false
  }
}

const loadPolicies = async () => {
  // If policies were already loaded with client, skip
  if (policies.value.length > 0) {
    return
  }
  
  loadingPolicies.value = true
  try {
    const response = await policyApi.getAll({
      'filter[client_customer_code_eq]': route.params.customerCode,
    })
    policies.value = response.data.data || response.data
  } catch (error) {
    console.error('Error loading policies:', error)
  } finally {
    loadingPolicies.value = false
  }
}

const loadTodos = async () => {
  loadingTodos.value = true
  try {
    const response = await clientApi.getTodos(route.params.customerCode)
    // Filter out completed todos by default
    todos.value = response.data.filter(todo => !todo.completed)
  } catch (error) {
    console.error('Error loading todos:', error)
  } finally {
    loadingTodos.value = false
  }
}

const loadActivities = async () => {
  loadingActivities.value = true
  try {
    const params = {
      'filter[client_customer_code_eq]': route.params.customerCode,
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
    activities.value = response.data.data || response.data
    console.log('Loaded activities:', activities.value)
  } catch (error) {
    console.error('Error loading activities:', error)
  } finally {
    loadingActivities.value = false
  }
}

const toggleActivityStatus = async (activity) => {
  try {
    const newStatus = activity.status === 'open' ? 'closed' : 'open'
    await activitiesApi.update(activity.id, { status: newStatus })
    await loadActivities()
  } catch (error) {
    console.error('Error toggling activity status:', error)
    alert('Failed to update activity status')
  }
}

const downloadActivityDocument = async (activity) => {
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
  } catch (error) {
    console.error('Error downloading document:', error)
    alert('Failed to download document')
  }
}

const openActivityDialog = (activity = null) => {
  editingActivity.value = activity
  showActivityDialog.value = true
}

const handleActivitySaved = async () => {
  showActivityDialog.value = false
  await loadActivities()
}

const handleDocumentGenerated = async () => {
  showGenerateDialog.value = false
  await loadActivities()
}

const handleDocumentUploaded = async (formData) => {
  try {
    await documentApi.uploadDocument(client.value.customer_code, formData)
    showUploadDialog.value = false
    await loadActivities()
  } catch (error) {
    console.error('Upload failed:', error)
    alert(error.response?.data?.error || 'Upload failed')
  }
}

const loadDocumentCategories = async () => {
  try {
    const data = await documentApi.getCategories('client_document')
    documentCategories.value = data.data || []
  } catch (error) {
    console.error('Failed to load document categories:', error)
  }
}

const openTodoDialog = (todo = null) => {
  if (todo) {
    editingTodo.value = todo
    todoForm.value = {
      note: todo.note || '',
      priority: todo.priority || 'normal',
      category: todo.category || 'follow_up',
      follow_up_date: todo.follow_up_date || null,
      completed: todo.completed || false,
    }
  } else {
    editingTodo.value = null
    todoForm.value = {
      note: '',
      priority: 'normal',
      category: 'follow_up',
      follow_up_date: null,
      completed: false,
    }
  }
  showTodoDialog.value = true
}

const saveTodo = async () => {
  try {
    const todoData = {
      ...todoForm.value,
      client_customer_code: route.params.customerCode,
    }
    
    if (editingTodo.value) {
      await todoApi.update(editingTodo.value.id, todoData)
    } else {
      await todoApi.create(todoData)
    }
    
    showTodoDialog.value = false
    await loadTodos()
  } catch (error) {
    console.error('Error saving todo:', error)
    alert('Error saving todo. Please try again.')
  }
}

const toggleTodoComplete = async (todo) => {
  try {
    const newCompleted = !todo.completed
    await todoApi.update(todo.id, {
      ...todo,
      completed: newCompleted,
      completed_at: newCompleted ? new Date().toISOString().split('T')[0] : null,
    })
    await loadTodos()
  } catch (error) {
    console.error('Error updating todo:', error)
    alert('Error updating todo. Please try again.')
  }
}

const deleteTodo = async (todo) => {
  if (!confirm(`Are you sure you want to delete this todo: "${todo.note}"?`)) {
    return
  }
  
  try {
    await todoApi.delete(todo.id)
    await loadTodos()
  } catch (error) {
    console.error('Error deleting todo:', error)
    alert('Error deleting todo. Please try again.')
  }
}

const performMerge = async () => {
  if (!mergeSourceCode.value) {
    return
  }

  try {
    const response = await clientApi.merge(
      route.params.customerCode,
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
      loadTodos()
    }
  } catch (error) {
    console.error('Error merging clients:', error)
  }
}

const editClient = () => {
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
    customer_type: client.value.customer_type || 'personal',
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
    active: client.value.active !== undefined ? client.value.active : true,
  }
  showEditClientDialog.value = true
}

const closeEditClientDialog = () => {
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

const saveClient = async () => {
  if (!formValid.value)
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
      const updateData = {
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
  } catch (error) {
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

const createCommercialApplication = (applicationType) => {
  router.push({
    path: `/clients/${route.params.customerCode}/commercial-applications/new`,
    query: { type: applicationType }
  })
}

// NEW: Create commercial application using dynamic wizard
const createNewCommercialApplication = () => {
  router.push({
    name: 'commercial-application-wizard',
    params: { 
      clientCode: route.params.customerCode,
      id: 'new' 
    }
  })
}

const loadCommercialApplications = async () => {
  loadingApplications.value = true
  try {
    const response = await api.get(`/commercial-applications?client_code=${route.params.customerCode}`)
    commercialApplications.value = response.data.data || []
  } catch (error) {
    console.error('Failed to load commercial applications:', error)
    console.error('Error details:', error.response?.data)
  } finally {
    loadingApplications.value = false
  }
}

const openCommercialApplication = (app) => {
  router.push(`/clients/${route.params.customerCode}/commercial-applications/${app.id}`)
}

const applicationStatusColor = (status) => {
  const colors = {
    draft: 'grey',
    completed: 'blue',
    submitted: 'orange',
    bound: 'success'
  }
  return colors[status] || 'grey'
}

const applicationTypeLabel = (type) => {
  const labels = {
    contractor_no_location: 'Contractors (No Business Location)',
    contractor_with_location: 'Contractors (With Business Location)',
    business_services: 'Business Services'
  }
  return labels[type] || type
}

onMounted(() => {
  loadClient()
  loadPolicies()
  loadTodos()
  loadActivities()
  loadCommercialApplications()
  loadEmailTemplates()
  loadDocumentCategories()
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
          <VIcon icon="ri-arrow-left-line" />
        </VBtn>
        Client Details
        <VSpacer />
        <VBtn
          color="info"
          class="me-2"
          @click="openEmailDialog"
          :disabled="!client?.email"
        >
          <VIcon
            start
            icon="ri-mail-send-line"
          />
          Send Email
        </VBtn>
        <VBtn
          color="warning"
          class="me-2"
          @click="editClient"
        >
          <VIcon
            start
            icon="ri-edit-line"
          />
          Edit Client
        </VBtn>
        <VBtn
          color="success"
          class="me-2"
          @click="showNewPolicyDialog = true"
        >
          <VIcon
            start
            icon="ri-file-add-line"
          />
          New Policy
        </VBtn>
        <VMenu>
          <template #activator="{ props }">
            <VBtn
              color="info"
              class="me-2"
              v-bind="props"
            >
              <VIcon
                start
                icon="ri-file-list-3-line"
              />
              Commercial Application
              <VIcon
                end
                icon="ri-arrow-down-s-line"
              />
            </VBtn>
          </template>
          <VList>
            <VListItem @click="createCommercialApplication('contractor_no_location')">
              <VListItemTitle>Contractors (No Business Location)</VListItemTitle>
            </VListItem>
            <VListItem @click="createCommercialApplication('contractor_with_location')">
              <VListItemTitle>Contractors (With Business Location)</VListItemTitle>
            </VListItem>
            <VListItem @click="createCommercialApplication('business_services')">
              <VListItemTitle>Business Services</VListItemTitle>
            </VListItem>
          </VList>
        </VMenu>
        
        <!-- NEW: Dynamic Commercial Application Wizard -->
        <VBtn
          color="secondary"
          variant="tonal"
          class="me-2"
          @click="createNewCommercialApplication"
        >
          <VIcon
            start
            icon="ri-file-list-3-line"
          />
          Commercial Application (NEW)
        </VBtn>
        
        <VBtn
          color="success"
          class="me-2"
          @click="showGenerateDialog = true"
        >
          <VIcon
            start
            icon="ri-file-text-line"
          />
          Generate Document
        </VBtn>
        <VBtn
          color="primary"
          class="me-2"
          @click="showUploadDialog = true"
        >
          <VIcon
            start
            icon="ri-upload-cloud-line"
          />
          Upload Document
        </VBtn>
        <VBtn
          color="primary"
          @click="showMergeDialog = true"
        >
          <VIcon
            start
            icon="ri-git-merge-line"
          />
          Merge Client
        </VBtn>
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
                <VListItemSubtitle class="text-h6 text-primary">
                  {{ client.total_premium_formatted || '$0.00' }}
                </VListItemSubtitle>
              </VListItem>
              <VListItem v-if="client.total_commission">
                <VListItemTitle class="font-weight-medium">
                  Total Commission
                </VListItemTitle>
                <VListItemSubtitle class="text-h6 text-success">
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
        >
          <VTab value="policies">
            Policies
          </VTab>
          <VTab value="commercial-apps">
            Commercial Applications
          </VTab>
          <VTab value="todos">
            Todos
          </VTab>
          <VTab value="activities">
            Activities
          </VTab>
          <VTab value="documents">
            Documents
          </VTab>
        </VTabs>

        <VWindow v-model="tab">
          <VWindowItem value="policies">
            <!-- Active Policies -->
            <div class="mb-6">
              <VCard flat>
                <VCardTitle class="text-h6 d-flex align-center">
                  <VIcon icon="ri-checkbox-circle-line" color="success" class="me-2" />
                  Active Policies
                  <VChip size="small" class="ms-2">{{ activePolicies.length }}</VChip>
                </VCardTitle>
                <VCardText>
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
                    <template #item.is_active="{ item }">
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
                              <VIcon icon="ri-shield-check-line" size="20" />
                            </VBtn>
                          </template>
                          <span>Manage Coverage</span>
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
                              <VIcon icon="ri-refresh-line" size="20" />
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
                              <VIcon icon="ri-edit-line" size="20" />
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
                              <VIcon icon="ri-close-circle-line" size="20" />
                            </VBtn>
                          </template>
                          <span>Cancel Policy</span>
                        </VTooltip>
                      </div>
                    </template>
                    
                    <!-- Expanded row for events -->
                    <template #expanded-row="{ columns, item }">
                      <tr>
                        <td :colspan="columns.length">
                          <div class="pa-4">
                            <div class="text-subtitle-2 mb-2 d-flex align-center">
                              <VIcon icon="ri-history-line" size="small" class="me-2" />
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
                                    <VIcon icon="ri-edit-line" size="16" />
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
                                    <VIcon icon="ri-delete-bin-line" size="16" />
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
                </VCardText>
              </VCard>
            </div>

            <!-- Inactive Policies (Collapsible) -->
            <VCard v-if="inactivePolicies.length > 0" flat>
              <VCardTitle 
                class="text-h6 d-flex align-center cursor-pointer"
                @click="inactivePoliciesExpanded = !inactivePoliciesExpanded"
              >
                <VIcon 
                  :icon="inactivePoliciesExpanded ? 'ri-arrow-down-s-line' : 'ri-arrow-right-s-line'" 
                  class="me-2" 
                />
                <VIcon icon="ri-close-circle-line" color="error" class="me-2" />
                Inactive Policies
                <VChip size="small" class="ms-2">{{ inactivePolicies.length }}</VChip>
              </VCardTitle>
              <VExpandTransition>
                <VCardText v-show="inactivePoliciesExpanded">
                  <VDataTable
                    :headers="policyHeaders"
                    :items="inactivePolicies"
                    density="comfortable"
                    show-expand
                  >
                    <template #item.is_active="{ item }">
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
                              <VIcon icon="ri-shield-check-line" size="20" />
                            </VBtn>
                          </template>
                          <span>Manage Coverage</span>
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
                              <VIcon icon="ri-refresh-line" size="20" />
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
                              <VIcon icon="ri-edit-line" size="20" />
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
                              <VIcon icon="ri-arrow-go-back-line" size="20" />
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
                            <div class="text-subtitle-2 mb-2 d-flex align-center">
                              <VIcon icon="ri-history-line" size="small" class="me-2" />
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
                                    <VIcon icon="ri-edit-line" size="16" />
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
                                    <VIcon icon="ri-delete-bin-line" size="16" />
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
                </VCardText>
              </VExpandTransition>
            </VCard>
          </VWindowItem>

          <VWindowItem value="todos">
            <VCard flat>
              <VCardText class="d-flex justify-space-between align-center pb-2">
                <div class="text-h6">To-Do Items</div>
                <VBtn
                  color="primary"
                  size="small"
                  @click="openTodoDialog()"
                >
                  <VIcon start icon="ri-add-line" />
                  New To-Do
                </VBtn>
              </VCardText>
              <VDivider />
              <VCardText>
                <VDataTable
                  :headers="todoHeaders"
                  :items="todos"
                  :loading="loadingTodos"
                  density="comfortable"
                >
                  <template #item.completed="{ item }">
                    <VCheckbox
                      :model-value="item.completed"
                      color="success"
                      hide-details
                      @click="toggleTodoComplete(item)"
                    />
                  </template>
                  <template #item.note="{ item }">
                    <div>
                      <div class="font-weight-medium">{{ item.note }}</div>
                      <div v-if="item.description" class="text-caption text-medium-emphasis">
                        {{ item.description }}
                      </div>
                      <VChip
                        v-if="item.category"
                        size="x-small"
                        variant="tonal"
                        class="mt-1"
                      >
                        {{ item.category }}
                      </VChip>
                    </div>
                  </template>
                  <template #item.priority="{ item }">
                    <VChip
                      :color="priorityColor(item.priority)"
                      size="small"
                    >
                      {{ item.priority }}
                    </VChip>
                  </template>
                  <template #item.follow_up_date="{ item }">
                    <span v-if="item.follow_up_date">
                      {{ formatDate(item.follow_up_date) }}
                    </span>
                    <span v-else class="text-disabled">—</span>
                  </template>
                  <template #item.actions="{ item }">
                    <div class="d-flex gap-1">
                      <VBtn
                        icon
                        size="small"
                        variant="text"
                        color="primary"
                        @click="openTodoDialog(item)"
                      >
                        <VIcon icon="ri-edit-line" />
                        <VTooltip activator="parent" location="top">
                          Edit To-Do
                        </VTooltip>
                      </VBtn>
                      <VBtn
                        icon
                        size="small"
                        variant="text"
                        color="error"
                        @click="deleteTodo(item)"
                      >
                        <VIcon icon="ri-delete-bin-line" />
                        <VTooltip activator="parent" location="top">
                          Delete To-Do
                        </VTooltip>
                      </VBtn>
                    </div>
                  </template>
                </VDataTable>
              </VCardText>
            </VCard>
          </VWindowItem>

          <VWindowItem value="commercial-apps">
            <VCard flat>
              <VCardTitle class="text-h6 d-flex align-center">
                <VIcon icon="ri-file-list-3-line" class="me-2" />
                Commercial Applications
                <VChip size="small" class="ms-2">{{ commercialApplications.length }}</VChip>
                <VSpacer />
                <VBtn
                  color="primary"
                  prepend-icon="ri-add-line"
                  @click="router.push(`/clients/${route.params.customerCode}/commercial-applications/new`)"
                >
                  New Commercial Application
                </VBtn>
              </VCardTitle>
              <VCardText>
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
                      <VIcon icon="ri-eye-line" />
                      Open
                    </VBtn>
                  </template>
                </VDataTable>
                <div v-else class="text-center py-8 text-disabled">
                  <VIcon icon="ri-file-list-3-line" size="48" class="mb-4" />
                  <p>No commercial applications yet.</p>
                  <p class="text-body-2">Create one using the button above.</p>
                </div>
              </VCardText>
            </VCard>
          </VWindowItem>

          <VWindowItem value="activities">
            <VCard flat>
              <VCardText class="d-flex justify-space-between align-center pb-2">
                <div class="text-h6">
                  <VIcon icon="ri-list-check-2" class="me-2" />
                  Activities
                </div>
                <div class="d-flex gap-2 align-center">
                  <VBtn
                    color="primary"
                    size="small"
                    prepend-icon="ri-add-line"
                    @click="openActivityDialog()"
                  >
                    New Activity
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
                    style="max-width: 180px"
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
                    style="max-width: 150px"
                    @update:model-value="loadActivities"
                  />
                </div>
              </VCardText>
              <VDivider />
              <VCardText>
                <VDataTable
                  :headers="activityHeaders"
                  :items="activities"
                  :loading="loadingActivities"
                  density="comfortable"
                >
                  <template #item.created_at="{ item }">
                    <span class="text-caption">{{ formatDate(item.created_at) }}</span>
                  </template>

                  <template #item.activity_type="{ item }">
                    <VChip size="small" variant="tonal" :color="item.related_document_category ? 'primary' : 'default'">
                      {{ item.related_document_category || activityTypeDisplay(item.activity_type) }}
                    </VChip>
                  </template>

                  <template #item.policy="{ item }">
                    <span v-if="item.related_policy_number" class="text-body-2">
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
                      :color="statusColor(item.status)"
                      size="small"
                      @click="toggleActivityStatus(item)"
                      style="cursor: pointer;"
                    >
                      <VIcon :icon="item.status === 'open' ? 'ri-checkbox-blank-circle-line' : 'ri-checkbox-circle-fill'" size="14" class="me-1" />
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
                      <VIcon icon="ri-download-line" />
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
                      <VIcon icon="ri-edit-line" />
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
                      <VIcon icon="ri-eye-line" />
                      <VTooltip activator="parent" location="top">
                        View Details
                      </VTooltip>
                    </VBtn>
                  </template>
                </VDataTable>
              </VCardText>
            </VCard>
          </VWindowItem>

          <VWindowItem value="documents">
            <DocumentsTab
              :customer-code="route.params.customerCode"
              :policies="policies"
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
          <VIcon icon="ri-edit-line" color="warning" class="me-2" />
          Edit Client
        </VCardTitle>
        <VCardText>
          <VForm v-model="formValid">
            <VRow>
              <!-- Basic Info -->
              <VCol cols="12">
                <div class="text-subtitle-1 font-weight-medium mb-2">Basic Information</div>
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
                  v-if="clientForm.customer_code !== client.customer_code"
                  type="warning"
                  variant="tonal"
                  class="mt-2"
                  density="compact"
                >
                  <template #text>
                    <div class="text-caption">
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
                <div class="text-subtitle-1 font-weight-medium mb-2 mt-2">Personal Details</div>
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
                <div class="text-subtitle-1 font-weight-medium mb-2 mt-2">Commercial Details</div>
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
                <div class="text-subtitle-1 font-weight-medium mb-2 mt-2">Contact Information</div>
              </VCol>
              <!-- Phone Numbers Management -->
              <VCol cols="12">
                <div class="text-subtitle-1 font-weight-medium mb-2 mt-4">Phone Numbers</div>
                <div class="d-flex align-center mb-2">
                  <VSpacer />
                  <VBtn
                    size="small"
                    variant="tonal"
                    color="primary"
                    @click="addPhone"
                  >
                    <VIcon start icon="ri-add-line" />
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
                        <VIcon icon="ri-delete-bin-line" />
                      </VBtn>
                    </VCol>
                  </VRow>
                </VCard>
              </VCol>

              <!-- Email Addresses Management -->
              <VCol cols="12">
                <div class="text-subtitle-1 font-weight-medium mb-2 mt-2">Email Addresses</div>
                <div class="d-flex align-center mb-2">
                  <VSpacer />
                  <VBtn
                    size="small"
                    variant="tonal"
                    color="primary"
                    @click="addEmail"
                  >
                    <VIcon start icon="ri-add-line" />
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
                        <VIcon icon="ri-delete-bin-line" />
                      </VBtn>
                    </VCol>
                  </VRow>
                </VCard>
              </VCol>

              <!-- Address -->
              <VCol cols="12">
                <div class="text-subtitle-1 font-weight-medium mb-2 mt-2">Address</div>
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
          <VIcon icon="ri-mail-send-line" class="me-2" />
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
                  <VIcon icon="ri-information-line" class="me-2" />
                  <div>
                    <div class="font-weight-medium">Email Address: {{ client?.email }}</div>
                    <div class="text-caption">This will open your default email client</div>
                  </div>
                </div>
              </VAlert>
            </VCol>
            
            <VCol cols="12">
              <div class="text-subtitle-2 mb-2">Choose Email Type:</div>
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
                      <div class="text-caption text-medium-emphasis">{{ template.subject }}</div>
                    </div>
                  </template>
                </VRadio>
                <VRadio value="blank">
                  <template #label>
                    <div>
                      <div class="font-weight-medium">Blank Email</div>
                      <div class="text-caption text-medium-emphasis">Start with an empty email</div>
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
            <VIcon start icon="ri-mail-send-line" />
            Open Email Client
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Todo Dialog -->
    <VDialog
      v-model="showTodoDialog"
      max-width="600"
    >
      <VCard>
        <VCardTitle>
          <VIcon icon="ri-todo-line" class="me-2" />
          {{ editingTodo ? 'Edit To-Do' : 'New To-Do' }}
        </VCardTitle>
        <VCardText>
          <VRow>
            <VCol cols="12">
              <VTextField
                v-model="todoForm.note"
                label="Task Summary"
                placeholder="e.g., Follow up with client about renewal"
                required
                autofocus
              />
            </VCol>
            <VCol cols="12" md="6">
              <VSelect
                v-model="todoForm.priority"
                label="Priority"
                :items="priorityOptions"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VSelect
                v-model="todoForm.category"
                label="Category"
                :items="categoryOptions"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VTextField
                v-model="todoForm.follow_up_date"
                label="Follow Up Date"
                type="date"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VCheckbox
                v-model="todoForm.completed"
                label="Mark as Completed"
                color="success"
              />
            </VCol>
          </VRow>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="showTodoDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            @click="saveTodo"
            :disabled="!todoForm.note"
          >
            {{ editingTodo ? 'Update' : 'Create' }}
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
      :preSelectedClient="route.params.customerCode"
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

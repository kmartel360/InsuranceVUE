<script setup lang="ts">

import { ref, computed, onMounted } from 'vue'
import { clientApi, referralApi, emailTemplateApi } from '@/services/api'

const tab = ref('segments')
const loading = ref(false)

// Segment filters
const activeSegment = ref('all')
const clients = ref<any[]>([])
const totalClients = ref(0)
const page = ref(1)
const itemsPerPage = ref(25)

// Referrals
const referrals = ref<any[]>([])
const totalReferrals = ref(0)
const referralPage = ref(1)
const loadingReferrals = ref(false)
const showReferralDialog = ref(false)
const editingReferral = ref<any>(null)

const segments = [
  {
    id: 'all',
    name: 'All Active Clients',
    description: 'All clients with active policies',
    icon: 'lucide:users',
    color: 'primary',
    filters: { 'filter[active_eq]': 'true' }
  },
  {
    id: 'renewals-30',
    name: 'Renewals (30 days)',
    description: 'Policies expiring in next 30 days',
    icon: 'lucide:calendar-check',
    color: 'warning',
    filters: { 'filter[renewal_window]': '30' }
  },
  {
    id: 'renewals-60',
    name: 'Renewals (60 days)',
    description: 'Policies expiring in next 60 days',
    icon: 'lucide:calendar',
    color: 'info',
    filters: { 'filter[renewal_window]': '60' }
  },
  {
    id: 'high-premium',
    name: 'High Premium Clients',
    description: 'Premium over $5,000',
    icon: 'lucide:crown',
    color: 'success',
    filters: { 'filter[total_premium_gte]': '5000' }
  },
  {
    id: 'commercial',
    name: 'Commercial Only',
    description: 'Clients with commercial policies',
    icon: 'lucide:building',
    color: 'purple',
    filters: { 'filter[customer_type_eq]': 'commercial' }
  },
  {
    id: 'missing-email',
    name: 'Missing Email',
    description: 'Clients without email addresses',
    icon: 'lucide:mail-x',
    color: 'error',
    filters: { 'filter[email_isnull]': 'true', 'filter[active_eq]': 'true' }
  },
  {
    id: 'inactive-recent',
    name: 'Recently Inactive',
    description: 'Inactive clients from last 6 months',
    icon: 'lucide:user-x',
    color: 'grey',
    filters: { 'filter[active_eq]': 'false', 'filter[updated_at_gte]': new Date(Date.now() - 180 * 24 * 60 * 60 * 1000).toISOString().split('T')[0] }
  },
  {
    id: 'auto-home',
    name: 'Auto + Home Cross-Sell',
    description: 'Has auto but no home, or home but no auto',
    icon: 'lucide:home',
    color: 'teal',
    filters: { 'filter[missing_auto_or_home]': 'true', 'filter[active_eq]': 'true', 'filter[customer_type_eq]': 'personal' }
  }
]

const clientHeaders: any[] = [
  { title: 'Customer Code', key: 'customer_code', sortable: true },
  { title: 'Name', key: 'name', sortable: true },
  { title: 'Type', key: 'customer_type', sortable: true },
  { title: 'Email', key: 'email', sortable: true },
  { title: 'Phone', key: 'phone', sortable: true },
  { title: 'Premium', key: 'total_premium_formatted', sortable: true },
  { title: 'Commission', key: 'total_commission_formatted', sortable: true },
  { title: 'Actions', key: 'actions', sortable: false },
]

const referralHeaders: any[] = [
  { title: 'Date', key: 'created_at', sortable: true },
  { title: 'Referrer', key: 'referrer_name', sortable: true },
  { title: 'Prospect', key: 'prospect_name', sortable: true },
  { title: 'Contact', key: 'prospect_phone', sortable: true },
  { title: 'Status', key: 'status', sortable: true },
  { title: 'Notes', key: 'notes', sortable: false },
  { title: 'Actions', key: 'actions', sortable: false },
]

const referralForm = ref<{
  referrer_customer_code: string | null
  prospect_name: string
  prospect_phone: string
  prospect_email: string
  notes: string
  status: string
}>({
  referrer_customer_code: null,
  prospect_name: '',
  prospect_phone: '',
  prospect_email: '',
  notes: '',
  status: 'new'
})

const referralStatuses = [
  { title: 'New', value: 'new' },
  { title: 'Contacted', value: 'contacted' },
  { title: 'Meeting Scheduled', value: 'scheduled' },
  { title: 'Quote Sent', value: 'quoted' },
  { title: 'Converted', value: 'converted' },
  { title: 'Lost', value: 'lost' },
]

// Load email templates from API
const loadEmailTemplates = async () => {
  try {
    const response = await emailTemplateApi.getAll()
    const templateObj: Record<string, any> = {}
    ;(response.data as any).data.forEach((template: any) => {
      templateObj[template.key] = template
    })
    return templateObj
  } catch (error) {
    console.error('Error loading email templates:', error)
    return {}
  }
}

const emailTemplates = ref<Record<string, any>>({})

// Load templates on mount
onMounted(async () => {
  emailTemplates.value = await loadEmailTemplates()
  loadReferrals()
})

const statusColor = (status: string) => {
  const colors: Record<string, string> = {
    new: 'info',
    contacted: 'primary',
    scheduled: 'warning',
    quoted: 'purple',
    converted: 'success',
    lost: 'error'
  }
  return colors[status] || 'default'
}

const selectedSegment = computed(() => {
  return segments.find(s => s.id === activeSegment.value) ?? segments[0]!
})

const loadSegmentClients = async () => {
  loading.value = true
  try {
    const params: Record<string, any> = {
      page: page.value,
      per_page: itemsPerPage.value,
      ...selectedSegment.value.filters
    }
    
    const response = await clientApi.getAll(params as any)
    
    if ((response.data as any).data) {
      clients.value = (response.data as any).data
      totalClients.value = (response.data as any).total || (response.data as any).data.length
    } else if (Array.isArray(response.data)) {
      clients.value = response.data as any[]
      totalClients.value = (response.data as any[]).length
    }
  } catch (error) {
    console.error('Error loading segment clients:', error)
  } finally {
    loading.value = false
  }
}

const loadReferrals = async () => {
  loadingReferrals.value = true
  try {
    const response = await referralApi.getAll({
      page: referralPage.value,
      per_page: itemsPerPage.value
    } as any)
    
    if ((response.data as any).data) {
      referrals.value = (response.data as any).data
      totalReferrals.value = (response.data as any).total || 0
    } else if (Array.isArray(response.data)) {
      referrals.value = response.data as any[]
      totalReferrals.value = (response.data as any[]).length
    }
  } catch (error) {
    console.error('Error loading referrals:', error)
    referrals.value = []
  } finally {
    loadingReferrals.value = false
  }
}

const selectSegment = (segmentId: string) => {
  activeSegment.value = segmentId
  page.value = 1
  loadSegmentClients()
}

const copyEmails = () => {
  const emails = clients.value
    .map(c => c.email)
    .filter(e => e && e.trim())
    .join(', ')
  
  if (emails) {
    navigator.clipboard.writeText(emails)
    alert(`Copied ${emails.split(',').length} email addresses to clipboard`)
  } else {
    alert('No email addresses found in this segment')
  }
}

const exportCSV = () => {
  const headers = ['Customer Code', 'Name', 'Type', 'Email', 'Phone', 'City', 'Province', 'Premium', 'Commission']
  const rows = clients.value.map(c => [
    c.customer_code,
    c.name,
    c.customer_type || '',
    c.email || '',
    c.phone || '',
    c.city || '',
    c.province || '',
    c.total_premium || '0',
    c.total_commission || '0'
  ])
  
  const csv = [headers, ...rows].map(row => row.map(cell => `"${cell}"`).join(',')).join('\n')
  const blob = new Blob([csv], { type: 'text/csv' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${selectedSegment.value.name.replace(/\s+/g, '_')}_${new Date().toISOString().split('T')[0]}.csv`
  a.click()
  URL.revokeObjectURL(url)
}

const viewClient = (client: any) => {
  window.open(`/clients/${client.customer_code}`, '_blank')
}

const createReferralRequest = (client: any) => {
  referralForm.value = {
    referrer_customer_code: client.customer_code,
    prospect_name: '',
    prospect_phone: '',
    prospect_email: '',
    notes: `Referral requested from ${client.name}`,
    status: 'new'
  }
  editingReferral.value = null
  showReferralDialog.value = true
}

const sendEmail = (client: any, templateType: string) => {
  if (!client.email) {
    alert('This client does not have an email address on file.')
    return
  }
  
  const template = emailTemplates.value[templateType]
  if (!template) {
    alert('Email template not found.')
    return
  }
  
  // Replace variables in subject and body
  let subject = template.subject
  let body = template.body
  
  subject = subject.replace(/{client_name}/g, client.name || '')
  subject = subject.replace(/{first_name}/g, client.first_name || '')
  subject = subject.replace(/{company_name}/g, client.company_name || '')
  
  body = body.replace(/{client_name}/g, client.name || '')
  body = body.replace(/{first_name}/g, client.first_name || '')
  body = body.replace(/{company_name}/g, client.company_name || '')
  body = body.replace(/{email}/g, client.email || '')
  body = body.replace(/{phone}/g, client.phone || '')
  
  const encodedSubject = encodeURIComponent(subject)
  const encodedBody = encodeURIComponent(body)
  
  // Open default email client with pre-filled content
  window.location.href = `mailto:${client.email}?subject=${encodedSubject}&body=${encodedBody}`
}

const getEmailTemplateType = (segmentId: string) => {
  const templateMap: Record<string, string | null> = {
    'renewals-30': 'renewal',
    'renewals-60': 'renewal',
    'auto-home': null, // Will be determined by what they have
    'commercial': 'commercial',
    'all-active': 'referralRequest',
    'high-premium': 'referralRequest',
    'missing-email': null,
    'inactive-recent': null
  }
  return templateMap[segmentId]
}

const sendSegmentEmail = (client: any) => {
  const segment = selectedSegment.value
  
  // Determine template based on segment
  if (segment.id === 'auto-home') {
    // Need to check which they have to determine template
    // For now, provide choice
    const choice = confirm('Does this client need Auto insurance? Click OK for Auto, Cancel for Home')
    sendEmail(client, choice ? 'crossSellAuto' : 'crossSellHome')
  } else {
    const templateType = getEmailTemplateType(segment.id)
    if (templateType) {
      sendEmail(client, templateType)
    } else {
      alert('No email template available for this segment.')
    }
  }
}

const openNewReferral = () => {
  referralForm.value = {
    referrer_customer_code: null,
    prospect_name: '',
    prospect_phone: '',
    prospect_email: '',
    notes: '',
    status: 'new'
  }
  editingReferral.value = null
  showReferralDialog.value = true
}

const editReferral = (referral: any) => {
  referralForm.value = { ...referral }
  editingReferral.value = referral
  showReferralDialog.value = true
}

const saveReferral = async () => {
  try {
    if (editingReferral.value) {
      await referralApi.update(editingReferral.value.id, referralForm.value)
    } else {
      await referralApi.create(referralForm.value)
    }
    showReferralDialog.value = false
    loadReferrals()
  } catch (error) {
    console.error('Error saving referral:', error)
    alert('Error saving referral. Please try again.')
  }
}

const formatDate = (dateStr: any) => {
  if (!dateStr) return ''
  return new Date(dateStr).toLocaleDateString('en-CA')
}

const deleteReferral = async (referral: any) => {
  if (!confirm(`Delete referral for ${referral.prospect_name}?`)) return
  
  try {
    await referralApi.delete(referral.id)
    loadReferrals()
  } catch (error) {
    console.error('Error deleting referral:', error)
    alert('Error deleting referral')
  }
}

onMounted(async () => {
  emailTemplates.value = await loadEmailTemplates()
  loadSegmentClients()
  loadReferrals()
})
</script>

<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center">
        <VIcon icon="lucide:megaphone" class="me-2" />
        Marketing & Outreach
      </VCardTitle>
      
      <VTabs v-model="tab" class="px-4">
        <VTab value="segments">Client Segments</VTab>
        <VTab value="referrals">Referrals</VTab>
      </VTabs>
      
      <VCardText>
        <VWindow v-model="tab">
          <!-- Segments Tab -->
          <VWindowItem value="segments">
            <VRow>
              <!-- Segment Cards -->
              <VCol cols="12">
                <div class="text-headline-small mb-4">Target Segments</div>
                <VRow>
                  <VCol
                    v-for="segment in segments"
                    :key="segment.id"
                    cols="12"
                    sm="6"
                    md="4"
                    lg="3"
                  >
                    <VCard
                      :class="activeSegment === segment.id ? 'border-2' : ''"
                      :color="activeSegment === segment.id ? segment.color : undefined"
                      :variant="activeSegment === segment.id ? 'tonal' : 'outlined'"
                      class="cursor-pointer"
                      hover
                      @click="selectSegment(segment.id)"
                    >
                      <VCardText>
                        <div class="d-flex align-center mb-2">
                          <VIcon :icon="segment.icon" :color="segment.color" size="24" class="me-2" />
                          <div class="text-body-large font-weight-medium">{{ segment.name }}</div>
                        </div>
                        <div class="text-body-small text-medium-emphasis">
                          {{ segment.description }}
                        </div>
                      </VCardText>
                    </VCard>
                  </VCol>
                </VRow>
              </VCol>
              
              <!-- Results -->
              <VCol cols="12" class="mt-4">
                <VCard flat>
                  <VCardTitle class="d-flex align-center justify-space-between">
                    <div>
                      <VIcon :icon="selectedSegment.icon" :color="selectedSegment.color" class="me-2" />
                      {{ selectedSegment.name }}
                      <VChip size="small" class="ms-2">{{ totalClients }}</VChip>
                    </div>
                    <div class="d-flex gap-2">
                      <VBtn
                        color="primary"
                        variant="tonal"
                        size="small"
                        prepend-icon="lucide:copy"
                        @click="copyEmails"
                      >
                        Copy Emails
                      </VBtn>
                      <VBtn
                        color="success"
                        variant="tonal"
                        size="small"
                        prepend-icon="lucide:download"
                        @click="exportCSV"
                      >
                        Export CSV
                      </VBtn>
                    </div>
                  </VCardTitle>
                  
                  <VDataTableServer
                    :headers="clientHeaders"
                    :items="clients"
                    :loading="loading"
                    v-model:items-per-page="itemsPerPage"
                    v-model:page="page"
                    :items-length="totalClients"
                    density="comfortable"
                    @update:options="loadSegmentClients"
                  >
                    <template #item.customer_type="{ item }">
                      <VChip
                        size="small"
                        :color="item.customer_type === 'commercial' ? 'primary' : 'info'"
                      >
                        {{ item.customer_type || 'personal' }}
                      </VChip>
                    </template>
                    
                    <template #item.actions="{ item }">
                      <div class="d-flex gap-1">
                        <VBtn
                          icon
                          size="small"
                          variant="text"
                          @click="viewClient(item)"
                        >
                          <VIcon icon="lucide:eye" />
                          <VTooltip activator="parent" location="top">View Client</VTooltip>
                        </VBtn>
                        <VBtn
                          icon
                          size="small"
                          variant="text"
                          color="primary"
                          :disabled="!item.email"
                          @click="sendSegmentEmail(item)"
                        >
                          <VIcon icon="lucide:send" />
                          <VTooltip activator="parent" location="top">Send Email</VTooltip>
                        </VBtn>
                        <VBtn
                          icon
                          size="small"
                          variant="text"
                          color="success"
                          @click="createReferralRequest(item)"
                        >
                          <VIcon icon="lucide:user-plus" />
                          <VTooltip activator="parent" location="top">Request Referral</VTooltip>
                        </VBtn>
                      </div>
                    </template>
                  </VDataTableServer>
                </VCard>
              </VCol>
            </VRow>
          </VWindowItem>
          
          <!-- Referrals Tab -->
          <VWindowItem value="referrals">
            <VCard flat>
              <VCardTitle class="d-flex align-center justify-space-between">
                <div>
                  <VIcon icon="lucide:user-check" class="me-2" />
                  Referral Pipeline
                  <VChip size="small" class="ms-2">{{ totalReferrals }}</VChip>
                </div>
                <VBtn
                  color="primary"
                  prepend-icon="lucide:plus"
                  @click="openNewReferral"
                >
                  New Referral
                </VBtn>
              </VCardTitle>
              
              <VDataTable
                :headers="referralHeaders"
                :items="referrals"
                :loading="loadingReferrals"
                :items-per-page="itemsPerPage"
                density="comfortable"
              >
                <template #item.created_at="{ item }">
                  {{ item.created_at ? formatDate(item.created_at) : '—' }}
                </template>
                
                <template #item.status="{ item }">
                  <VChip
                    size="small"
                    :color="statusColor(item.status)"
                  >
                    {{ item.status }}
                  </VChip>
                </template>
                
                <template #item.notes="{ item }">
                  <div class="text-truncate" style="max-width: 200px;">
                    {{ item.notes || '—' }}
                  </div>
                </template>
                
                <template #item.actions="{ item }">
                  <div class="d-flex gap-1">
                    <VBtn
                      icon
                      size="small"
                      variant="text"
                      @click="editReferral(item)"
                    >
                      <VIcon icon="lucide:pencil" />
                      <VTooltip activator="parent" location="top">Edit</VTooltip>
                    </VBtn>
                    <VBtn
                      icon
                      size="small"
                      variant="text"
                      color="error"
                      @click="deleteReferral(item)"
                    >
                      <VIcon icon="lucide:trash-2" />
                      <VTooltip activator="parent" location="top">Delete</VTooltip>
                    </VBtn>
                  </div>
                </template>
              </VDataTable>
            </VCard>
          </VWindowItem>
        </VWindow>
      </VCardText>
    </VCard>
    
    <!-- Referral Dialog -->
    <VDialog v-model="showReferralDialog" max-width="600">
      <VCard>
        <VCardTitle>
          <VIcon icon="lucide:user-check" class="me-2" />
          {{ editingReferral ? 'Edit Referral' : 'New Referral' }}
        </VCardTitle>
        
        <VCardText>
          <VRow>
            <VCol cols="12">
              <VTextField
                v-model="referralForm.referrer_customer_code"
                label="Referrer Customer Code"
                hint="Optional: customer code of referring client"
                persistent-hint
              />
            </VCol>
            
            <VCol cols="12">
              <VTextField
                v-model="referralForm.prospect_name"
                label="Prospect Name *"
                required
              />
            </VCol>
            
            <VCol cols="12" md="6">
              <VTextField
                v-model="referralForm.prospect_phone"
                label="Phone"
                type="tel"
              />
            </VCol>
            
            <VCol cols="12" md="6">
              <VTextField
                v-model="referralForm.prospect_email"
                label="Email"
                type="email"
              />
            </VCol>
            
            <VCol cols="12">
              <VSelect
                v-model="referralForm.status"
                label="Status"
                :items="referralStatuses"
              />
            </VCol>
            
            <VCol cols="12">
              <VTextarea
                v-model="referralForm.notes"
                label="Notes"
                rows="3"
              />
            </VCol>
          </VRow>
        </VCardText>
        
        <VCardActions>
          <VSpacer />
          <VBtn variant="text" @click="showReferralDialog = false">Cancel</VBtn>
          <VBtn
            color="primary"
            :disabled="!referralForm.prospect_name"
            @click="saveReferral"
          >
            Save
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import type { Ref, ComputedRef } from 'vue'
import { generateDocument, getTemplate, getTemplates } from '@/services/templateApi'
import type { DocumentTemplate, GenerateDocumentResponse } from '@/services/templateApi'
import { clientApi, policyApi, contactApi } from '@/services/api'
import documentApi from '@/services/documentApi'
import type { Client, Policy } from '@/types'
import type { AxiosError } from 'axios'
import ActivityFieldsSection from '@/components/ActivityFieldsSection.vue'

interface DocumentCategory {
  id: number
  name: string
  description?: string
  is_active: boolean
}

interface FieldMappings {
  database_fields?: DatabaseField[]
  custom_fields?: CustomField[] | { fields: CustomField[] }
  extracted_variables?: any[]
}

interface DatabaseField {
  source_table: string
  source_field: string
  placeholder: string
}

interface CustomField {
  name: string
  label: string
  type: string
  field_type?: string  // Alternative property name for type
  required?: boolean
  default_value?: any
  options?: any[]
}

interface Contact {
  id: number
  name?: string
  first_name?: string
  last_name?: string
  full_name?: string
  address?: string
  address1?: string  // Alternative address field
  address2?: string  // Additional address line
  city?: string
  province?: string
  postal_code?: string
  email?: string
  phone?: string
}

interface ActivityParams {
  status: 'open' | 'closed'
  priority: 'low' | 'medium' | 'high' | 'urgent'
  description: string
  follow_up_date: string | null
}

interface WizardStep {
  number: number
  key: string
  title: string
  icon: string
}

interface ClientWithDisplay extends Client {
  display_name: string
}

interface PolicyWithDisplay extends Omit<Policy, 'is_active'> {
  policy_display: string
  is_active?: boolean | number
  insurance_company_name?: string
  policy_type_name?: string
  start_date?: string
}

interface Props {
  modelValue: boolean
  template?: DocumentTemplate | null
  preSelectedClient?: string | null
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'generated', document: any): void
}

const props = withDefaults(defineProps<Props>(), {
  template: null,
  preSelectedClient: null,
})

const emit = defineEmits<Emits>()

// Template and category selection
const categories: Ref<DocumentCategory[]> = ref([])
const templates: Ref<DocumentTemplate[]> = ref([])
const selectedCategory: Ref<string | null> = ref(null)
const selectedTemplateId: Ref<number | null> = ref(null)
const loadingCategories: Ref<boolean> = ref(false)
const loadingTemplates: Ref<boolean> = ref(false)

// Full template data with field mappings
const fullTemplate: Ref<DocumentTemplate | null> = ref(null)
const loadingTemplate: Ref<boolean> = ref(false)

// Load categories
const loadCategories = async (): Promise<void> => {
  loadingCategories.value = true
  try {
    const response = await documentApi.getCategories()
    // Handle different possible response structures
    const responseData: any = response
    if (Array.isArray(responseData)) {
      categories.value = responseData
    } else if (responseData?.data) {
      const data = responseData.data
      categories.value = (Array.isArray(data) ? data : (data?.data || [])) as DocumentCategory[]
    } else {
      categories.value = []
    }
  } catch (err) {
    console.error('Failed to load categories:', err)
    error.value = 'Failed to load categories'
  } finally {
    loadingCategories.value = false
  }
}

// Load templates (optionally filtered by category)
const loadTemplates = async (): Promise<void> => {
  loadingTemplates.value = true
  try {
    const params: any = { is_active: true }
    if (selectedCategory.value) {
      params.category = selectedCategory.value
    }
    const response = await getTemplates(params)
    templates.value = response.data || []
  } catch (err) {
    console.error('Failed to load templates:', err)
    error.value = 'Failed to load templates'
  } finally {
    loadingTemplates.value = false
  }
}

// Load full template data
const loadFullTemplate = async (templateId: number): Promise<void> => {
  if (!templateId) return
  
  loadingTemplate.value = true
  try {
    const data = await getTemplate(templateId)
    fullTemplate.value = data
    console.log('Loaded full template:', data)
  } catch (err) {
    console.error('Failed to load template:', err)
    error.value = 'Failed to load template details'
  } finally {
    loadingTemplate.value = false
  }
}

// Watch category selection to reload templates
watch(selectedCategory, () => {
  loadTemplates()
})

// Watch template selection to load full template data
watch(selectedTemplateId, (newId: number | null) => {
  if (newId) {
    loadFullTemplate(newId)
  }
})

// Debug template prop (for backward compatibility)
watch(() => props.template, (newVal: DocumentTemplate | null | undefined) => {
  console.log('=== TEMPLATE PROP CHANGED ===')
  console.log('Template:', newVal)
  if (newVal?.id) {
    selectedTemplateId.value = newVal.id
    selectedCategory.value = newVal.category || null
    loadFullTemplate(newVal.id)
  }
}, { immediate: true, deep: true })

// Load pre-selected client
const loadPreSelectedClient = async (customerCode: string): Promise<void> => {
  if (!customerCode) return
  
  try {
    const response = await clientApi.getOne(customerCode)
    const clientData: Client = response.data || response
    const personalName = `${clientData.first_name || ''} ${clientData.last_name || ''}`.trim()
    const displayName = personalName || clientData.company_name || 'Unknown'
    
    selectedClient.value = customerCode
    selectedClientDetails.value = {
      ...clientData,
      display_name: `${clientData.customer_code} - ${displayName}`,
    }
    console.log('Pre-selected client loaded:', selectedClientDetails.value)
    
    // Always load policies when client is pre-selected (we'll need them if template requires policy)
    await loadPolicies(customerCode)
  } catch (err) {
    console.error('Failed to load pre-selected client:', err)
  }
}

// Watch for pre-selected client
watch(() => props.preSelectedClient, (newVal: string | null | undefined) => {
  console.log('preSelectedClient changed:', newVal)
  if (newVal) {
    loadPreSelectedClient(newVal)
  }
}, { immediate: true })

// Watch dialog opening to ensure client is loaded
watch(() => props.modelValue, (isOpen: boolean) => {
  console.log('Dialog opened:', isOpen, 'preSelectedClient:', props.preSelectedClient)
  if (isOpen && props.preSelectedClient) {
    // Dialog opened - always reload the client to ensure fresh data
    console.log('Loading client on dialog open:', props.preSelectedClient)
    loadPreSelectedClient(props.preSelectedClient)
  }
})

const show: ComputedRef<boolean> = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit('update:modelValue', value),
})

// Wizard state
const currentStep: Ref<number> = ref(1)
const loading: Ref<boolean> = ref(false)
const error: Ref<string> = ref('')

// Step 1: Client selection
const clientSearch: Ref<string> = ref('')
const clientSearchResults: Ref<ClientWithDisplay[]> = ref([])
const searchingClients: Ref<boolean> = ref(false)
const selectedClient: Ref<string | null> = ref(null)
const selectedClientDetails: Ref<ClientWithDisplay | null> = ref(null)

// Step 2: Policy selection (if template requires policy)
const policies: Ref<PolicyWithDisplay[]> = ref([])
const loadingPolicies: Ref<boolean> = ref(false)
const policiesLoaded: Ref<boolean> = ref(false)
const selectedPolicy: Ref<number | null> = ref(null)
const selectedPolicyDetails: Ref<PolicyWithDisplay | null> = ref(null)

// Step 3: Custom fields
const customValues: Ref<Record<string, any>> = ref({})

// Step 4: Activity tracking
const activityParams: Ref<ActivityParams> = ref({
  status: 'closed',
  priority: 'low',
  description: '',
  follow_up_date: null
})

// Certificate-specific fields
const contacts: Ref<Contact[]> = ref([])
const loadingContacts: Ref<boolean> = ref(false)
const selectedCertificateHolder: Ref<number | null> = ref(null)
const selectedNamedInsured: Ref<number | null> = ref(null)
const sameAsHolder: Ref<boolean> = ref(false)
const commercialCoverage: Ref<any> = ref(null)
const loadingCoverage: Ref<boolean> = ref(false)

// Parse field mappings
const fieldMappings: ComputedRef<FieldMappings> = computed(() => {
  const template = fullTemplate.value || props.template
  if (!template || !template.field_mappings) return { database_fields: [], custom_fields: [], extracted_variables: [] }
  
  try {
    if (Array.isArray(template.field_mappings)) {
      // If field_mappings is array of FieldMapping, convert to FieldMappings structure
      return {
        database_fields: template.field_mappings.filter((f: any) => f.database_field).map((f: any) => ({
          source_table: f.table || '',
          source_field: f.database_field || '',
          placeholder: f.placeholder
        })),
        custom_fields: [],
        extracted_variables: []
      }
    }
    // If it's already FieldMappings structure, return it
    return template.field_mappings as unknown as FieldMappings
  } catch (e) {
    console.error('Failed to parse field mappings:', e)
    return { database_fields: [], custom_fields: [], extracted_variables: [] }
  }
})

const customFields: ComputedRef<CustomField[]> = computed(() => {
  const template = fullTemplate.value || props.template
  
  // First try from field_mappings
  let fields = fieldMappings.value.custom_fields
  
  // Handle both array and {fields: []} format
  if (Array.isArray(fields) && fields.length > 0) {
    console.log('Found custom fields from field_mappings (array):', fields)
    return fields
  }
  if (fields && !Array.isArray(fields) && Array.isArray(fields.fields) && fields.fields.length > 0) {
    console.log('Found custom fields from field_mappings (object):', fields.fields)
    return fields.fields
  }
  
  // If template has detected_variables, convert to custom fields
  if (template?.detected_variables && Array.isArray(template.detected_variables)) {
    console.log('Found detected_variables, converting to custom fields:', template.detected_variables)
    return template.detected_variables.map((varName: string) => ({
      name: varName,
      label: varName.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase()),
      type: 'text',
      required: false
    }))
  }
  
  console.log('No custom fields found. Template:', template)
  console.log('Field mappings:', fieldMappings.value)
  return []
})

// Check if template needs policy data
const needsPolicy: ComputedRef<boolean> = computed(() => {
  const template = fullTemplate.value || props.template
  return template?.requires_policy || false
})

// Check if template needs client data
const needsClient: ComputedRef<boolean> = computed(() => {
  // If template requires policy, we need client to load policies
  if (needsPolicy.value) return true
  
  // If template needs certificate holder or named insured, we need client
  const template = fullTemplate.value || props.template
  if (template?.show_certificate_holder || template?.show_named_insured) return true
  
  // Otherwise check if there are client/policy database fields
  const dbFields = fieldMappings.value.database_fields || []
  return dbFields.some((f: DatabaseField) => f.source_table === 'client' || f.source_table === 'policy')
})

// Check if template needs certificate holder
const needsCertificateHolder: ComputedRef<boolean> = computed(() => {
  const template = fullTemplate.value || props.template
  return template?.show_certificate_holder || false
})

// Check if template needs named insured
const needsNamedInsured: ComputedRef<boolean> = computed(() => {
  const template = fullTemplate.value || props.template
  return template?.show_named_insured || false
})

// Check if template needs commercial coverages
const needsCoverages: ComputedRef<boolean> = computed(() => {
  const template = fullTemplate.value || props.template
  return template?.show_coverages || false
})

// Get certificate holder details
const certificateHolderDetails: ComputedRef<Contact | null> = computed(() => {
  if (!selectedCertificateHolder.value) return null
  return contacts.value.find((c: Contact) => c.id === selectedCertificateHolder.value) || null
})

// Get named insured details
const namedInsuredDetails: ComputedRef<Contact | null> = computed(() => {
  if (sameAsHolder.value) return certificateHolderDetails.value
  if (!selectedNamedInsured.value) return null
  return contacts.value.find((c: Contact) => c.id === selectedNamedInsured.value) || null
})

// Wizard steps configuration
const wizardSteps: ComputedRef<WizardStep[]> = computed(() => {
  const steps: WizardStep[] = []
  let stepNumber = 1
  
  // Always start with template selection (unless template is pre-selected via prop)
  if (!props.template) {
    steps.push({ number: stepNumber++, key: 'template', title: 'Select Template', icon: 'lucide:file-text' })
  }
  
  // Only show client selection if needed and not pre-selected
  if (needsClient.value && !props.preSelectedClient) {
    steps.push({ number: stepNumber++, key: 'client', title: 'Select Client', icon: 'lucide:user' })
  }
  
  if (needsPolicy.value) {
    steps.push({ number: stepNumber++, key: 'policy', title: 'Select Policy', icon: 'lucide:file-text' })
  }
  
  // Add certificate step if any certificate fields are needed
  if (needsCertificateHolder.value || needsNamedInsured.value || needsCoverages.value) {
    steps.push({ number: stepNumber++, key: 'certificate', title: 'Certificate Details', icon: 'lucide:file-lock' })
  }
  
  if (customFields.value.length > 0) {
    steps.push({ number: stepNumber++, key: 'custom', title: 'Custom Fields', icon: 'lucide:pencil' })
  }
  
  steps.push({ number: stepNumber++, key: 'review', title: 'Review & Generate', icon: 'lucide:list-checks' })
  
  return steps
})

const totalSteps: ComputedRef<number> = computed(() => wizardSteps.value.length)
const currentStepInfo: ComputedRef<WizardStep | undefined> = computed(() => wizardSteps.value.find((s: WizardStep) => s.number === currentStep.value))

// Search clients
const handleClientSearch = async (): Promise<void> => {
  if (!clientSearch.value || clientSearch.value.length < 2) {
    clientSearchResults.value = []
    return
  }
  
  searchingClients.value = true
  try {
    const response = await clientApi.getAll({ q: clientSearch.value, limit: 10 })
    const clientData: Client[] = response.data.data || response.data || []
    clientSearchResults.value = clientData.map((client: Client) => {
      const personalName = `${client.first_name || ''} ${client.last_name || ''}`.trim()
      const displayName = personalName || client.company_name || 'Unknown'
      return {
        ...client,
        display_name: `${client.customer_code} - ${displayName}`,
      }
    })
  }
  catch (err) {
    console.error('Failed to search clients:', err)
    error.value = 'Failed to search clients'
  }
  finally {
    searchingClients.value = false
  }
}

// Select client
const selectClient = async (client: ClientWithDisplay): Promise<void> => {
  selectedClient.value = client.customer_code
  selectedClientDetails.value = client
  clientSearchResults.value = []
  clientSearch.value = ''
  
  // Load policies if needed
  if (needsPolicy.value) {
    await loadPolicies(client.customer_code)
  }
  
  // Auto-advance to next step
  nextStep()
}

// Load policies
const loadPolicies = async (clientCode: string): Promise<void> => {
  loadingPolicies.value = true
  policiesLoaded.value = false
  try {
    const response = await clientApi.getOne(clientCode, { include: 'policies' })
    const clientPolicies: Policy[] = response.data.policies || []
    // Filter to show only active policies
    policies.value = clientPolicies
      .filter((policy: any) => policy.is_active === 1 || policy.is_active === true)
      .map((policy: Policy) => ({
        ...policy,
        policy_display: `${policy.policy_number || 'N/A'} - ${policy.policy_type || 'Unknown'}`
      }))
    policiesLoaded.value = true
  }
  catch (err) {
    console.error('Failed to load policies:', err)
    error.value = 'Failed to load policies'
    policiesLoaded.value = true
  }
  finally {
    loadingPolicies.value = false
  }
}

// Select policy
const selectPolicy = async (policy: PolicyWithDisplay): Promise<void> => {
  selectedPolicy.value = policy.id
  selectedPolicyDetails.value = policy
  
  // Load contacts if certificate holder is needed
  if (needsCertificateHolder.value || needsNamedInsured.value) {
    if (selectedClient.value) {
      await loadContacts(selectedClient.value)
    }
  }
  
  // Load commercial coverage if needed
  if (needsCoverages.value && policy.id) {
    await loadCommercialCoverage(policy.id)
  }
  
  // Auto-advance to next step
  nextStep()
}

// Load contacts for certificate holder/named insured
const loadContacts = async (clientCode: string): Promise<void> => {
  loadingContacts.value = true
  try {
    const response = await contactApi.getByClientCode(clientCode)
    // API returns { data: [...], pagination: {...} }
    const responseData: any = response.data
    const contactData: any[] = responseData?.data || responseData || []
    contacts.value = contactData.map((contact: any) => ({
      ...contact,
      full_name: contact.name || `${contact.first_name || ''} ${contact.last_name || ''}`.trim()
    }))
  } catch (err) {
    console.error('Failed to load contacts:', err)
  } finally {
    loadingContacts.value = false
  }
}

// Load commercial coverage
const loadCommercialCoverage = async (policyId: number): Promise<void> => {
  loadingCoverage.value = true
  try {
    const response = await policyApi.getCoverage(policyId)
    commercialCoverage.value = response.data
  } catch (err) {
    console.error('Failed to load commercial coverage:', err)
    commercialCoverage.value = null
  } finally {
    loadingCoverage.value = false
  }
}

// Navigation
const canProceed: ComputedRef<boolean> = computed(() => {
  const stepInfo = currentStepInfo.value
  if (!stepInfo) return false
  
  if (stepInfo.key === 'template') return !!selectedTemplateId.value
  if (stepInfo.key === 'client') return !!selectedClient.value
  if (stepInfo.key === 'policy') return !!selectedPolicy.value
  if (stepInfo.key === 'certificate') return true // Certificate fields are optional
  if (stepInfo.key === 'custom') return true
  if (stepInfo.key === 'review') return true
  
  return false
})

const nextStep = (): void => {
  if (currentStep.value < totalSteps.value) {
    currentStep.value++
  }
}

const previousStep = (): void => {
  if (currentStep.value > 1) {
    currentStep.value--
  }
}

const resetWizard = (): void => {
  currentStep.value = 1
  selectedClient.value = null
  selectedClientDetails.value = null
  selectedPolicy.value = null
  selectedPolicyDetails.value = null
  clientSearch.value = ''
  clientSearchResults.value = []
  policies.value = []
  policiesLoaded.value = false
  customValues.value = {}
  error.value = ''
  contacts.value = []
  selectedCertificateHolder.value = null
  selectedNamedInsured.value = null
  sameAsHolder.value = false
  commercialCoverage.value = null
}

// Generate document
const handleGenerate = async (): Promise<void> => {
  const templateId = selectedTemplateId.value || props.template?.id
  if (!templateId) return
  
  loading.value = true
  error.value = ''
  
  try {
    const params: any = {
      custom_values: customValues.value,
    }
    
    // Always include client_code if available (needed for proper storage path)
    if (selectedClient.value) {
      params.client_code = selectedClient.value
    }
    
    // Only include policy_id if template needs policy data
    if (needsPolicy.value && selectedPolicy.value) {
      params.policy_id = selectedPolicy.value
    }
    
    // Include certificate holder if selected
    if (needsCertificateHolder.value && certificateHolderDetails.value) {
      params.certificate_holder = certificateHolderDetails.value
    }
    
    // Include named insured if needed
    if (needsNamedInsured.value && namedInsuredDetails.value) {
      params.named_insured = namedInsuredDetails.value
    }
    
    // Include activity tracking parameters
    if (activityParams.value) {
      params.activity_params = activityParams.value
    }
    
    console.log('Generating document:', params)
    
    const response: GenerateDocumentResponse & { document?: any } = await generateDocument(templateId, params)
    
    console.log('Document generated:', response)
    
    // Trigger download using authenticated method
    if (response.document_id) {
      try {
        const blob = await documentApi.downloadDocument(response.document_id)
        
        // Create download link
        const url = window.URL.createObjectURL(blob)
        const link = document.createElement('a')
        link.href = url
        link.download = response.filename || 'document.docx'
        document.body.appendChild(link)
        link.click()
        document.body.removeChild(link)
        window.URL.revokeObjectURL(url)
      } catch (downloadErr) {
        console.error('Download failed:', downloadErr)
        error.value = 'Document generated but download failed'
      }
    }
    
    emit('generated', response.document || response)
    closeDialog()
  }
  catch (err) {
    console.error('Failed to generate document:', err)
    const axiosError = err as AxiosError<{ error?: string }>
    error.value = axiosError.response?.data?.error || 'Failed to generate document'
  }
  finally {
    loading.value = false
  }
}

const closeDialog = (): void => {
  resetWizard()
  emit('update:modelValue', false)
}

// Watch for template changes and reset wizard
watch(() => props.template, (newTemplate) => {
  if (newTemplate) {
    resetWizard()
    
    // Initialize custom values with defaults
    const defaults: Record<string, any> = {}
    customFields.value.forEach((field: CustomField) => {
      if (field.default_value) {
        defaults[field.name] = field.default_value
      }
    })
    customValues.value = defaults
  }
}, { immediate: true })


// Initialize custom values when dialog opens
watch(() => props.modelValue, (isOpen: boolean) => {
  if (isOpen) {
    resetWizard()
    // Initialize custom values with defaults
    const defaults: Record<string, any> = {}
    customFields.value.forEach((field: CustomField) => {
      defaults[field.name] = field.default_value || ''
    })
    customValues.value = defaults
  }
})

// Initialize on mount
onMounted(async () => {
  console.log('GenerateDocumentDialog mounted')
  console.log('Initial template:', props.template)
  console.log('Pre-selected client:', props.preSelectedClient)
  
  // Load categories and templates
  await loadCategories()
  await loadTemplates()
  
  // If pre-selected client, load it
  if (props.preSelectedClient) {
    await loadPreSelectedClient(props.preSelectedClient)
  }
})
</script>

<template>
  <VDialog
    v-model="show"
    max-width="900"
    persistent
    scrollable
  >
    <VCard>
      <VCardTitle class="d-flex align-center justify-space-between">
        <div class="d-flex align-center">
          <VIcon
            icon="lucide:file-plus"
            class="me-2"
          />
          Generate Document
        </div>
        <div class="d-flex gap-2">
          <VBtn
            v-if="currentStep > 1"
            variant="tonal"
            size="small"
            @click="resetWizard"
          >
            <VIcon
              icon="lucide:rotate-ccw"
              class="me-1"
            />
            Start Over
          </VBtn>
          <VBtn
            icon
            variant="text"
            @click="closeDialog"
          >
            <VIcon>lucide:x</VIcon>
          </VBtn>
        </div>
      </VCardTitle>

      <VCardText>
        <!-- Template Info -->
        <VAlert
          v-if="template"
          type="info"
          variant="tonal"
          class="mb-4"
        >
          <div class="d-flex align-center">
            <VIcon
              size="32"
              color="primary"
              class="me-3"
            >
              lucide:file-text
            </VIcon>
            <div>
              <div class="font-weight-medium">
                {{ template.name }}
              </div>
              <div class="text-body-small text-medium-emphasis">
                {{ template.category }} • {{ template.file_path?.split('/').pop() || 'Template' }}
              </div>
            </div>
          </div>
        </VAlert>

        <!-- Error Message -->
        <VAlert
          v-if="error"
          type="error"
          variant="tonal"
          class="mb-4"
          closable
          @click:close="error = ''"
        >
          {{ error }}
        </VAlert>

        <!-- Stepper -->
        <VStepperIcon
          v-model="currentStep"
          alt-labels
          hide-actions
          custom-class="mb-4"
        >
          <template v-for="(step, index) in wizardSteps" :key="step.key">
            <VStepperStepIcon
              :complete="currentStep > step.number"
              :icon="currentStep > step.number ? 'lucide:check-circle' : step.icon"
              :step="step.number"
            >
              {{ step.title }}
            </VStepperStepIcon>
            
            <VDivider v-if="index < wizardSteps.length - 1" />
          </template>
        </VStepperIcon>

        <!-- Context Cards -->
        <VRow
          v-if="selectedClient || selectedPolicy"
          class="mb-4"
        >
          <VCol
            v-if="selectedClient"
            cols="12"
            :md="selectedPolicy ? 6 : 12"
          >
            <VCard
              variant="tonal"
              color="primary"
              class="pa-3"
            >
              <div class="d-flex align-center gap-2">
                <VIcon
                  icon="lucide:user"
                  size="24"
                />
                <div>
                  <div class="text-body-small text-medium-emphasis">
                    Client
                  </div>
                  <div class="text-body-medium font-weight-medium">
                    {{ selectedClientDetails?.display_name }}
                  </div>
                </div>
              </div>
            </VCard>
          </VCol>

          <VCol
            v-if="selectedPolicy"
            cols="12"
            :md="selectedClient ? 6 : 12"
          >
            <VCard
              variant="tonal"
              color="success"
              class="pa-3"
            >
              <div class="d-flex align-center gap-2">
                <VIcon
                  icon="lucide:file-text"
                  size="24"
                />
                <div>
                  <div class="text-body-small text-medium-emphasis">
                    Policy
                  </div>
                  <div class="text-body-medium font-weight-medium">
                    {{ selectedPolicyDetails?.policy_number }}
                  </div>
                </div>
              </div>
            </VCard>
          </VCol>
        </VRow>

        <!-- Step Content -->
        <VWindow v-model="currentStep">
          <!-- Step: Select Client -->
          <VWindowItem
            v-for="step in wizardSteps"
            :key="step.key"
            :value="step.number"
          >
            <!-- Template Selection -->
            <VCard v-if="step.key === 'template'" variant="outlined">
              <VCardText>
                <div class="text-headline-small mb-4">
                  Select Document Template
                </div>
                
                <VRow>
                  <VCol cols="12" md="6">
                    <VSelect
                      v-model="selectedCategory"
                      label="Document Category"
                      :items="categories"
                      item-title="name"
                      item-value="name"
                      density="compact"
                      clearable
                      :loading="loadingCategories"
                      prepend-inner-icon="lucide:folder"
                    >
                      <template #item="{ props: itemProps, item }">
                        <VListItem v-bind="itemProps">
                          <VListItemSubtitle class="text-body-small">
                            {{ item.description }}
                          </VListItemSubtitle>
                        </VListItem>
                      </template>
                    </VSelect>
                  </VCol>
                  
                  <VCol cols="12" md="6">
                    <VSelect
                      v-model="selectedTemplateId"
                      label="Template"
                      :items="templates"
                      item-title="name"
                      item-value="id"
                      density="compact"
                      :loading="loadingTemplates"
                      :disabled="!selectedCategory"
                      prepend-inner-icon="lucide:file-text"
                    >
                      <template #item="{ props: itemProps, item }">
                        <VListItem v-bind="itemProps">
                          <template #append>
                            <VChip
                              v-if="item.requires_policy"
                              size="x-small"
                              color="info"
                            >
                              Requires Policy
                            </VChip>
                          </template>
                        </VListItem>
                      </template>
                    </VSelect>
                  </VCol>
                </VRow>
                
                <VAlert
                  v-if="selectedCategory && templates.length === 0 && !loadingTemplates"
                  type="info"
                  variant="tonal"
                  class="mt-4"
                >
                  No templates available for this category.
                </VAlert>
                
                <VAlert
                  v-if="!selectedCategory"
                  type="info"
                  variant="tonal"
                  class="mt-4"
                >
                  Please select a document category to see available templates.
                </VAlert>
              </VCardText>
            </VCard>
            
            <!-- Client Selection -->
            <VCard v-if="step.key === 'client'" variant="outlined">
              <VCardText>
                <div class="text-headline-small mb-4">
                  Select Client
                </div>
                
                <VTextField
                  v-model="clientSearch"
                  label="Search Clients"
                  placeholder="Search by name, code, or company..."
                  density="compact"
                  prepend-inner-icon="lucide:search"
                  clearable
                  @update:model-value="handleClientSearch"
                  @keyup.enter="handleClientSearch"
                />

                <VList
                  v-if="clientSearchResults.length > 0"
                  class="mt-3"
                  density="compact"
                >
                  <VListItem
                    v-for="client in clientSearchResults"
                    :key="client.customer_code"
                    :active="selectedClient === client.customer_code"
                    @click="selectClient(client)"
                  >
                    <template #prepend>
                      <VIcon icon="lucide:user" />
                    </template>
                    <VListItemTitle>{{ client.display_name }}</VListItemTitle>
                    <VListItemSubtitle>{{ client.customer_code }}</VListItemSubtitle>
                  </VListItem>
                </VList>

                <VAlert
                  v-else-if="clientSearch && !searchingClients"
                  type="info"
                  variant="tonal"
                  class="mt-3"
                >
                  No clients found. Try a different search term.
                </VAlert>

                <VProgressCircular
                  v-if="searchingClients"
                  indeterminate
                  class="mt-3"
                />
              </VCardText>
            </VCard>

            <!-- Policy Selection -->
            <VCard v-else-if="step.key === 'policy'" variant="outlined">
              <VCardText>
                <div class="text-headline-small mb-4">
                  Select Policy
                </div>

                <VProgressCircular
                  v-if="loadingPolicies"
                  indeterminate
                />

                <VList
                  v-else-if="policiesLoaded && policies.length > 0"
                  density="compact"
                >
                  <VListItem
                    v-for="policy in policies"
                    :key="policy.id"
                    :active="selectedPolicy === policy.id"
                    @click="selectPolicy(policy)"
                  >
                    <template #prepend>
                      <VIcon icon="lucide:file-text" />
                    </template>
                    <VListItemTitle>{{ policy.policy_number }}</VListItemTitle>
                    <VListItemSubtitle>
                      {{ policy.insurance_company_name }} • {{ policy.policy_type_name }}
                    </VListItemSubtitle>
                    <VListItemSubtitle class="text-body-small mt-1">
                      <VIcon icon="lucide:calendar" size="x-small" class="me-1" />
                      {{ policy.start_date }} to {{ policy.expiry_date }}
                    </VListItemSubtitle>
                  </VListItem>
                </VList>

                <VAlert
                  v-else-if="policiesLoaded && policies.length === 0"
                  type="warning"
                  variant="tonal"
                >
                  No policies found for this client.
                </VAlert>

                <VAlert
                  v-else
                  type="info"
                  variant="tonal"
                >
                  Please select a client first to load their policies.
                </VAlert>
              </VCardText>
            </VCard>

            <!-- Certificate Details -->
            <VCard v-else-if="step.key === 'certificate'" variant="outlined">
              <VCardText>
                <div class="text-headline-small mb-4">
                  Certificate Details
                </div>

                <!-- Certificate Holder -->
                <VCard v-if="needsCertificateHolder" variant="outlined" class="mb-4">
                  <VCardTitle class="text-body-large bg-grey-lighten-4">
                    <VIcon icon="lucide:briefcase" class="me-2" />
                    Certificate Holder
                    <VChip size="small" class="ms-2" color="info" variant="outlined">Optional</VChip>
                  </VCardTitle>
                  <VCardText>
                    <VAutocomplete
                      v-model="selectedCertificateHolder"
                      :items="contacts"
                      item-title="full_name"
                      item-value="id"
                      label="Select Certificate Holder"
                      prepend-inner-icon="lucide:briefcase"
                      :loading="loadingContacts"
                      clearable
                      variant="outlined"
                      density="compact"
                    />
                    
                    <VCard v-if="certificateHolderDetails" variant="tonal" class="mt-3">
                      <VCardText>
                        <strong>{{ certificateHolderDetails.name }}</strong>
                        <div v-if="certificateHolderDetails.address1" class="text-sm">
                          {{ certificateHolderDetails.address1 }}
                          <span v-if="certificateHolderDetails.address2"><br>{{ certificateHolderDetails.address2 }}</span>
                          <br v-if="certificateHolderDetails.city || certificateHolderDetails.province">
                          {{ certificateHolderDetails.city }}{{ certificateHolderDetails.city && certificateHolderDetails.province ? ', ' : '' }}{{ certificateHolderDetails.province }} {{ certificateHolderDetails.postal_code }}
                        </div>
                      </VCardText>
                    </VCard>
                  </VCardText>
                </VCard>

                <!-- Named Insured -->
                <VCard v-if="needsNamedInsured" variant="outlined" class="mb-4">
                  <VCardTitle class="text-body-large bg-grey-lighten-4">
                    <VIcon icon="lucide:user-check" class="me-2" />
                    Named Insured
                    <VChip size="small" class="ms-2" color="info" variant="outlined">Optional</VChip>
                  </VCardTitle>
                  <VCardText>
                    <VCheckbox
                      v-if="needsCertificateHolder && selectedCertificateHolder"
                      v-model="sameAsHolder"
                      label="Named Insured same as Certificate Holder"
                      density="compact"
                      class="mb-3"
                    />
                    
                    <VAutocomplete
                      v-if="!sameAsHolder"
                      v-model="selectedNamedInsured"
                      :items="contacts"
                      item-title="full_name"
                      item-value="id"
                      label="Select Named Insured"
                      prepend-inner-icon="lucide:user-check"
                      :loading="loadingContacts"
                      clearable
                      variant="outlined"
                      density="compact"
                    />
                    
                    <VCard v-if="namedInsuredDetails && !sameAsHolder" variant="tonal" class="mt-3">
                      <VCardText>
                        <strong>{{ namedInsuredDetails.name }}</strong>
                        <div v-if="namedInsuredDetails.address1" class="text-sm">
                          {{ namedInsuredDetails.address1 }}
                          <span v-if="namedInsuredDetails.address2"><br>{{ namedInsuredDetails.address2 }}</span>
                          <br v-if="namedInsuredDetails.city || namedInsuredDetails.province">
                          {{ namedInsuredDetails.city }}{{ namedInsuredDetails.city && namedInsuredDetails.province ? ', ' : '' }}{{ namedInsuredDetails.province }} {{ namedInsuredDetails.postal_code }}
                        </div>
                      </VCardText>
                    </VCard>
                    
                    <VAlert v-if="sameAsHolder && certificateHolderDetails" type="info" variant="tonal" class="mt-3">
                      <div class="d-flex align-center">
                        <VIcon icon="lucide:info" class="me-2" />
                        <div>
                          <strong>{{ certificateHolderDetails.name }}</strong> will be used as the Named Insured.
                        </div>
                      </div>
                    </VAlert>
                  </VCardText>
                </VCard>

                <!-- Commercial Coverage Display -->
                <VCard v-if="needsCoverages" variant="outlined" class="mb-4">
                  <VCardTitle class="text-body-large bg-grey-lighten-4">
                    <VIcon icon="lucide:shield-check" class="me-2" />
                    Commercial Coverages
                  </VCardTitle>
                  <VCardText>
                    <VAlert v-if="loadingCoverage" type="info" variant="tonal" class="mb-4">
                      <VProgressCircular indeterminate size="20" class="me-2" />
                      Loading coverage details...
                    </VAlert>
                    
                    <VAlert v-else-if="!commercialCoverage" type="warning" variant="tonal">
                      No commercial coverage data found for this policy.
                    </VAlert>
                    
                    <div v-else>
                      <!-- Liability Coverage -->
                      <div v-if="commercialCoverage.liability_data" class="mb-4">
                        <div class="text-label-large font-weight-bold mb-2">
                          <VIcon icon="lucide:shield" class="me-1" size="18" />
                          Liability Coverage
                        </div>
                        <VList density="compact" class="bg-grey-lighten-5 rounded">
                          <VListItem v-if="commercialCoverage.liability_data.general_aggregate">
                            <VListItemTitle>General Aggregate</VListItemTitle>
                            <template #append>
                              <span class="font-weight-medium">${{ Number(commercialCoverage.liability_data.general_aggregate).toLocaleString() }}</span>
                            </template>
                          </VListItem>
                          <VListItem v-if="commercialCoverage.liability_data.each_occurrence">
                            <VListItemTitle>Each Occurrence</VListItemTitle>
                            <template #append>
                              <span class="font-weight-medium">${{ Number(commercialCoverage.liability_data.each_occurrence).toLocaleString() }}</span>
                            </template>
                          </VListItem>
                          <VListItem v-if="commercialCoverage.liability_data.products_and_completed_operations_aggregate">
                            <VListItemTitle>Products & Completed Operations</VListItemTitle>
                            <template #append>
                              <span class="font-weight-medium">${{ Number(commercialCoverage.liability_data.products_and_completed_operations_aggregate).toLocaleString() }}</span>
                            </template>
                          </VListItem>
                          <VListItem v-if="commercialCoverage.liability_data.personal_and_advertising_injury_liability">
                            <VListItemTitle>Personal & Advertising Injury</VListItemTitle>
                            <template #append>
                              <span class="font-weight-medium">${{ Number(commercialCoverage.liability_data.personal_and_advertising_injury_liability).toLocaleString() }}</span>
                            </template>
                          </VListItem>
                        </VList>
                      </div>
                      
                      <!-- Property Coverage -->
                      <div v-if="commercialCoverage.property_data" class="mb-4">
                        <div class="text-label-large font-weight-bold mb-2">
                          <VIcon icon="lucide:building" class="me-1" size="18" />
                          Property Coverage
                        </div>
                        <VList density="compact" class="bg-grey-lighten-5 rounded">
                          <VListItem v-if="commercialCoverage.property_data.building_limit">
                            <VListItemTitle>Building Limit</VListItemTitle>
                            <template #append>
                              <span class="font-weight-medium">${{ Number(commercialCoverage.property_data.building_limit).toLocaleString() }}</span>
                            </template>
                          </VListItem>
                          <VListItem v-if="commercialCoverage.property_data.contents_limit">
                            <VListItemTitle>Contents Limit</VListItemTitle>
                            <template #append>
                              <span class="font-weight-medium">${{ Number(commercialCoverage.property_data.contents_limit).toLocaleString() }}</span>
                            </template>
                          </VListItem>
                        </VList>
                      </div>
                    </div>
                  </VCardText>
                </VCard>

                <VAlert v-if="!needsCertificateHolder && !needsNamedInsured && !needsCoverages" type="info" variant="tonal">
                  No certificate details required for this template.
                </VAlert>
              </VCardText>
            </VCard>

            <!-- Custom Fields -->
            <VCard v-else-if="step.key === 'custom'" variant="outlined">
              <VCardText>
                <div class="text-headline-small mb-4">
                  Custom Field Values
                </div>

                <div v-if="customFields.length > 0">
                  <template v-for="field in customFields" :key="field.name">
                    <!-- Text Field -->
                    <VTextField
                      v-if="!field.field_type || field.field_type === 'text'"
                      v-model="customValues[field.name]"
                      :label="field.name"
                      :placeholder="field.default_value ? `Default: ${field.default_value}` : `Enter ${field.name}`"
                      density="compact"
                      clearable
                      class="mb-3"
                    />
                    
                    <!-- Date Field -->
                    <VTextField
                      v-else-if="field.field_type === 'date'"
                      v-model="customValues[field.name]"
                      :label="field.name"
                      type="date"
                      density="compact"
                      clearable
                      class="mb-3"
                    />
                    
                    <!-- Checkbox -->
                    <VCheckbox
                      v-else-if="field.field_type === 'checkbox'"
                      v-model="customValues[field.name]"
                      :label="field.name"
                      density="compact"
                      class="mb-3"
                      :true-value="true"
                      :false-value="false"
                    />
                  </template>
                </div>

                <VAlert
                  v-else
                  type="info"
                  variant="tonal"
                >
                  No custom fields configured.
                </VAlert>
              </VCardText>
            </VCard>

            <!-- Review -->
            <VCard v-else-if="step.key === 'review'" variant="outlined">
              <VCardText>
                <div class="text-headline-small mb-4">
                  Review & Generate
                </div>

                <VList>
                  <VListItem>
                    <template #prepend>
                      <VIcon icon="lucide:file-text" />
                    </template>
                    <VListItemTitle>Template</VListItemTitle>
                    <VListItemSubtitle>{{ template?.name }}</VListItemSubtitle>
                  </VListItem>

                  <VListItem v-if="needsClient && selectedClient">
                    <template #prepend>
                      <VIcon icon="lucide:user" />
                    </template>
                    <VListItemTitle>Client</VListItemTitle>
                    <VListItemSubtitle>{{ selectedClientDetails?.display_name }}</VListItemSubtitle>
                  </VListItem>

                  <VListItem v-if="needsPolicy && selectedPolicy">
                    <template #prepend>
                      <VIcon icon="lucide:file-text" />
                    </template>
                    <VListItemTitle>Policy</VListItemTitle>
                    <VListItemSubtitle>{{ selectedPolicyDetails?.policy_number }}</VListItemSubtitle>
                  </VListItem>

                  <VListItem v-if="customFields.length > 0">
                    <template #prepend>
                      <VIcon icon="lucide:pencil" />
                    </template>
                    <VListItemTitle>Custom Fields</VListItemTitle>
                    <VListItemSubtitle>
                      <div v-for="field in customFields" :key="field.name" class="text-body-small">
                        {{ field.name }}: {{ customValues[field.name] || '(empty)' }}
                      </div>
                    </VListItemSubtitle>
                  </VListItem>
                </VList>

                <VDivider class="my-4" />

                <div class="text-body-large mb-3">Activity Tracking</div>
                <ActivityFieldsSection
                  v-model="activityParams"
                  :default-open="false"
                />
              </VCardText>
            </VCard>
          </VWindowItem>
        </VWindow>
      </VCardText>

      <VDivider />

      <VCardActions>
        <VBtn
          v-if="currentStep > 1"
          variant="text"
          @click="previousStep"
        >
          <VIcon
            start
            icon="lucide:arrow-left"
          />
          Back
        </VBtn>
        <VSpacer />
        <VBtn
          variant="text"
          @click="closeDialog"
        >
          Cancel
        </VBtn>
        <VBtn
          v-if="currentStep < totalSteps"
          color="primary"
          :disabled="!canProceed"
          @click="nextStep"
        >
          Next
          <VIcon
            end
            icon="lucide:arrow-right"
          />
        </VBtn>
        <VBtn
          v-else
          color="primary"
          :loading="loading"
          @click="handleGenerate"
        >
          <VIcon
            start
            icon="lucide:file-plus"
          />
          Generate Document
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>

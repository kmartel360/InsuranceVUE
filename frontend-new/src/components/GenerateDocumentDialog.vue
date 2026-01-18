<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { generateDocument, getTemplate, getTemplates } from '@/services/templateApi'
import { clientApi, policyApi } from '@/services/api'
import documentApi from '@/services/documentApi'

const props = defineProps({
  modelValue: {
    type: Boolean,
    required: true,
  },
  template: {
    type: Object,
    required: false,
    default: null,
  },
  preSelectedClient: {
    type: String,
    required: false,
    default: null,
  },
})

const emit = defineEmits(['update:modelValue', 'generated'])

// Template and category selection
const categories = ref([])
const templates = ref([])
const selectedCategory = ref(null)
const selectedTemplateId = ref(null)
const loadingCategories = ref(false)
const loadingTemplates = ref(false)

// Full template data with field mappings
const fullTemplate = ref(null)
const loadingTemplate = ref(false)

// Load categories
const loadCategories = async () => {
  loadingCategories.value = true
  try {
    const response = await documentApi.getCategories()
    categories.value = response.data || []
  } catch (err) {
    console.error('Failed to load categories:', err)
    error.value = 'Failed to load categories'
  } finally {
    loadingCategories.value = false
  }
}

// Load templates (optionally filtered by category)
const loadTemplates = async () => {
  loadingTemplates.value = true
  try {
    const params = { is_active: true }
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
const loadFullTemplate = async (templateId) => {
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
watch(selectedTemplateId, (newId) => {
  if (newId) {
    loadFullTemplate(newId)
  }
})

// Debug template prop (for backward compatibility)
watch(() => props.template, (newVal) => {
  console.log('=== TEMPLATE PROP CHANGED ===')
  console.log('Template:', newVal)
  if (newVal?.id) {
    selectedTemplateId.value = newVal.id
    selectedCategory.value = newVal.category
    loadFullTemplate(newVal.id)
  }
}, { immediate: true, deep: true })

// Load pre-selected client
const loadPreSelectedClient = async (customerCode) => {
  if (!customerCode) return
  
  try {
    const response = await clientApi.getOne(customerCode)
    const clientData = response.data || response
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
watch(() => props.preSelectedClient, (newVal) => {
  if (newVal) {
    loadPreSelectedClient(newVal)
  }
}, { immediate: true })

const show = computed({
  get: () => props.modelValue,
  set: value => emit('update:modelValue', value),
})

// Wizard state
const currentStep = ref(1)
const loading = ref(false)
const error = ref('')

// Step 1: Client selection
const clientSearch = ref('')
const clientSearchResults = ref([])
const searchingClients = ref(false)
const selectedClient = ref(null)
const selectedClientDetails = ref(null)

// Step 2: Policy selection (if template requires policy)
const policies = ref([])
const loadingPolicies = ref(false)
const policiesLoaded = ref(false)
const selectedPolicy = ref(null)
const selectedPolicyDetails = ref(null)

// Step 3: Custom fields
const customValues = ref({})

// Parse field mappings
const fieldMappings = computed(() => {
  const template = fullTemplate.value || props.template
  if (!template || !template.field_mappings) return { database_fields: [], custom_fields: [], extracted_variables: [] }
  
  try {
    return typeof template.field_mappings === 'string'
      ? JSON.parse(template.field_mappings)
      : template.field_mappings
  } catch (e) {
    console.error('Failed to parse field mappings:', e)
    return { database_fields: [], custom_fields: [], extracted_variables: [] }
  }
})

const customFields = computed(() => {
  const template = fullTemplate.value || props.template
  
  // First try from field_mappings
  let fields = fieldMappings.value.custom_fields
  
  // Handle both array and {fields: []} format
  if (Array.isArray(fields) && fields.length > 0) {
    console.log('Found custom fields from field_mappings (array):', fields)
    return fields
  }
  if (fields && Array.isArray(fields.fields) && fields.fields.length > 0) {
    console.log('Found custom fields from field_mappings (object):', fields.fields)
    return fields.fields
  }
  
  // Fallback to template.custom_fields property
  if (template?.custom_fields) {
    try {
      const customFieldsData = typeof template.custom_fields === 'string'
        ? JSON.parse(template.custom_fields)
        : template.custom_fields
      
      if (Array.isArray(customFieldsData)) {
        console.log('Found custom fields from template.custom_fields (array):', customFieldsData)
        return customFieldsData
      }
      if (customFieldsData && Array.isArray(customFieldsData.fields)) {
        console.log('Found custom fields from template.custom_fields (object):', customFieldsData.fields)
        return customFieldsData.fields
      }
    } catch (e) {
      console.error('Failed to parse custom_fields:', e)
    }
  }
  
  console.log('No custom fields found. Template:', template)
  console.log('Field mappings:', fieldMappings.value)
  return []
})

// Check if template needs policy data
const needsPolicy = computed(() => {
  const template = fullTemplate.value || props.template
  return template?.requires_policy || false
})

// Check if template needs client data
const needsClient = computed(() => {
  // If template requires policy, we need client to load policies
  if (needsPolicy.value) return true
  
  // Otherwise check if there are client/policy database fields
  const dbFields = fieldMappings.value.database_fields || []
  return dbFields.some(f => f.source_table === 'client' || f.source_table === 'policy')
})

// Wizard steps configuration
const wizardSteps = computed(() => {
  const steps = []
  let stepNumber = 1
  
  // Always start with template selection (unless template is pre-selected via prop)
  if (!props.template) {
    steps.push({ number: stepNumber++, key: 'template', title: 'Select Template', icon: 'ri-file-list-line' })
  }
  
  // Only show client selection if needed and not pre-selected
  if (needsClient.value && !props.preSelectedClient) {
    steps.push({ number: stepNumber++, key: 'client', title: 'Select Client', icon: 'ri-user-line' })
  }
  
  if (needsPolicy.value) {
    steps.push({ number: stepNumber++, key: 'policy', title: 'Select Policy', icon: 'ri-file-text-line' })
  }
  
  if (customFields.value.length > 0) {
    steps.push({ number: stepNumber++, key: 'custom', title: 'Custom Fields', icon: 'ri-edit-line' })
  }
  
  steps.push({ number: stepNumber++, key: 'review', title: 'Review & Generate', icon: 'ri-checkbox-multiple-line' })
  
  return steps
})

const totalSteps = computed(() => wizardSteps.value.length)
const currentStepInfo = computed(() => wizardSteps.value.find(s => s.number === currentStep.value))

// Search clients
const handleClientSearch = async () => {
  if (!clientSearch.value || clientSearch.value.length < 2) {
    clientSearchResults.value = []
    return
  }
  
  searchingClients.value = true
  try {
    const response = await clientApi.getAll({ q: clientSearch.value, limit: 10 })
    const clientData = response.data.data || response.data || []
    clientSearchResults.value = clientData.map(client => {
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
const selectClient = async client => {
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
const loadPolicies = async clientCode => {
  loadingPolicies.value = true
  policiesLoaded.value = false
  try {
    const response = await clientApi.getOne(clientCode, { include: 'policies' })
    const clientPolicies = response.data.policies || []
    policies.value = clientPolicies.map(policy => ({
      ...policy,
      policy_display: `${policy.policy_number || 'N/A'} - ${policy.line_of_business || 'Unknown'}`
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
const selectPolicy = policy => {
  selectedPolicy.value = policy.id
  selectedPolicyDetails.value = policy
  
  // Auto-advance to next step
  nextStep()
}

// Navigation
const canProceed = computed(() => {
  const stepInfo = currentStepInfo.value
  if (!stepInfo) return false
  
  if (stepInfo.key === 'template') return !!selectedTemplateId.value
  if (stepInfo.key === 'client') return !!selectedClient.value
  if (stepInfo.key === 'policy') return !!selectedPolicy.value
  if (stepInfo.key === 'custom') return true
  if (stepInfo.key === 'review') return true
  
  return false
})

const nextStep = () => {
  if (currentStep.value < totalSteps.value) {
    currentStep.value++
  }
}

const previousStep = () => {
  if (currentStep.value > 1) {
    currentStep.value--
  }
}

const resetWizard = () => {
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
}

// Generate document
const handleGenerate = async () => {
  const templateId = selectedTemplateId.value || props.template?.id
  if (!templateId) return
  
  loading.value = true
  error.value = ''
  
  try {
    const params = {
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
    
    console.log('Generating document:', params)
    
    const response = await generateDocument(templateId, params)
    
    console.log('Document generated:', response)
    
    // Trigger download using authenticated method
    if (response.document && response.document.id) {
      try {
        const blob = await documentApi.downloadDocument(response.document.id)
        
        // Create download link
        const url = window.URL.createObjectURL(blob)
        const link = document.createElement('a')
        link.href = url
        link.download = response.document.filename || 'document.docx'
        document.body.appendChild(link)
        link.click()
        document.body.removeChild(link)
        window.URL.revokeObjectURL(url)
      } catch (downloadErr) {
        console.error('Download failed:', downloadErr)
        error.value = 'Document generated but download failed'
      }
    }
    
    emit('generated', response.document)
    closeDialog()
  }
  catch (err) {
    console.error('Failed to generate document:', err)
    error.value = err.response?.data?.error || 'Failed to generate document'
  }
  finally {
    loading.value = false
  }
}

const closeDialog = () => {
  resetWizard()
  show.value = false
}

// Watch for template changes and reset wizard
watch(() => props.template, (newTemplate) => {
  if (newTemplate) {
    resetWizard()
    
    // Initialize custom values with defaults
    const defaults = {}
    customFields.value.forEach(field => {
      if (field.default_value) {
        defaults[field.name] = field.default_value
      }
    })
    customValues.value = defaults
  }
}, { immediate: true })


// Initialize custom values when dialog opens
watch(() => props.modelValue, (isOpen) => {
  if (isOpen) {
    resetWizard()
    // Initialize custom values with defaults
    customFields.value.forEach(field => {
      customValues.value[field.name] = field.default_value || ''
    })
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
            icon="ri-file-add-line"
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
              icon="ri-restart-line"
              class="me-1"
            />
            Start Over
          </VBtn>
          <VBtn
            icon
            variant="text"
            @click="closeDialog"
          >
            <VIcon>ri-close-line</VIcon>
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
              ri-file-text-line
            </VIcon>
            <div>
              <div class="font-weight-medium">
                {{ template.name }}
              </div>
              <div class="text-caption text-medium-emphasis">
                {{ template.category }} • {{ template.template_filename }}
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
          class="mb-4"
        >
          <template v-for="(step, index) in wizardSteps" :key="step.key">
            <VStepperStepIcon
              :complete="currentStep > step.number"
              :icon="currentStep > step.number ? 'ri-checkbox-circle-line' : step.icon"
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
                  icon="ri-user-line"
                  size="24"
                />
                <div>
                  <div class="text-caption text-medium-emphasis">
                    Client
                  </div>
                  <div class="text-body-2 font-weight-medium">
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
                  icon="ri-file-text-line"
                  size="24"
                />
                <div>
                  <div class="text-caption text-medium-emphasis">
                    Policy
                  </div>
                  <div class="text-body-2 font-weight-medium">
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
                <div class="text-h6 mb-4">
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
                      prepend-inner-icon="ri-folder-line"
                    >
                      <template #item="{ props: itemProps, item }">
                        <VListItem v-bind="itemProps">
                          <VListItemSubtitle class="text-caption">
                            {{ item.raw.description }}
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
                      prepend-inner-icon="ri-file-text-line"
                    >
                      <template #item="{ props: itemProps, item }">
                        <VListItem v-bind="itemProps">
                          <template #append>
                            <VChip
                              v-if="item.raw.requires_policy"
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
                <div class="text-h6 mb-4">
                  Select Client
                </div>
                
                <VTextField
                  v-model="clientSearch"
                  label="Search Clients"
                  placeholder="Search by name, code, or company..."
                  density="compact"
                  prepend-inner-icon="ri-search-line"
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
                      <VIcon icon="ri-user-line" />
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
                <div class="text-h6 mb-4">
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
                      <VIcon icon="ri-file-text-line" />
                    </template>
                    <VListItemTitle>{{ policy.policy_number }}</VListItemTitle>
                    <VListItemSubtitle>
                      {{ policy.insurance_company_name }} • {{ policy.policy_type_name }}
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

            <!-- Custom Fields -->
            <VCard v-else-if="step.key === 'custom'" variant="outlined">
              <VCardText>
                <div class="text-h6 mb-4">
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
                <div class="text-h6 mb-4">
                  Review & Generate
                </div>

                <VList>
                  <VListItem>
                    <template #prepend>
                      <VIcon icon="ri-file-text-line" />
                    </template>
                    <VListItemTitle>Template</VListItemTitle>
                    <VListItemSubtitle>{{ template?.name }}</VListItemSubtitle>
                  </VListItem>

                  <VListItem v-if="needsClient && selectedClient">
                    <template #prepend>
                      <VIcon icon="ri-user-line" />
                    </template>
                    <VListItemTitle>Client</VListItemTitle>
                    <VListItemSubtitle>{{ selectedClientDetails?.display_name }}</VListItemSubtitle>
                  </VListItem>

                  <VListItem v-if="needsPolicy && selectedPolicy">
                    <template #prepend>
                      <VIcon icon="ri-file-text-line" />
                    </template>
                    <VListItemTitle>Policy</VListItemTitle>
                    <VListItemSubtitle>{{ selectedPolicyDetails?.policy_number }}</VListItemSubtitle>
                  </VListItem>

                  <VListItem v-if="customFields.length > 0">
                    <template #prepend>
                      <VIcon icon="ri-edit-line" />
                    </template>
                    <VListItemTitle>Custom Fields</VListItemTitle>
                    <VListItemSubtitle>
                      <div v-for="field in customFields" :key="field.name" class="text-caption">
                        {{ field.name }}: {{ customValues[field.name] || '(empty)' }}
                      </div>
                    </VListItemSubtitle>
                  </VListItem>
                </VList>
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
            icon="ri-arrow-left-line"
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
            icon="ri-arrow-right-line"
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
            icon="ri-file-add-line"
          />
          Generate Document
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>

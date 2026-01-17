<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { generateDocument } from '@/services/templateApi'
import { clientApi, policyApi } from '@/services/api'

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
})

const emit = defineEmits(['update:modelValue', 'generated'])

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
const selectedPolicy = ref(null)
const selectedPolicyDetails = ref(null)

// Step 3: Custom fields
const customValues = ref({})

// Parse field mappings
const fieldMappings = computed(() => {
  if (!props.template || !props.template.field_mappings) return { database_fields: [], custom_fields: [], extracted_variables: [] }
  
  try {
    return typeof props.template.field_mappings === 'string'
      ? JSON.parse(props.template.field_mappings)
      : props.template.field_mappings
  } catch (e) {
    console.error('Failed to parse field mappings:', e)
    return { database_fields: [], custom_fields: [], extracted_variables: [] }
  }
})

const customFields = computed(() => fieldMappings.value.custom_fields || [])
const hasPolicyFields = computed(() => {
  const dbFields = fieldMappings.value.database_fields || []
  return dbFields.some(f => f.source_table === 'policy')
})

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
  
  // Load policies if needed
  if (hasPolicyFields.value) {
    await loadPolicies(client.customer_code)
  }
}

// Load policies
const loadPolicies = async clientCode => {
  loadingPolicies.value = true
  try {
    const response = await clientApi.getOne(clientCode, { include: 'policies' })
    const clientPolicies = response.data.policies || []
    policies.value = clientPolicies.map(policy => ({
      ...policy,
      policy_display: `${policy.policy_number || 'N/A'} - ${policy.line_of_business || 'Unknown'}`
    }))
  }
  catch (err) {
    console.error('Failed to load policies:', err)
    error.value = 'Failed to load policies'
  }
  finally {
    loadingPolicies.value = false
  }
}

// Select policy
const selectPolicy = policy => {
  selectedPolicy.value = policy.id
  selectedPolicyDetails.value = policy
}

// Navigation
const canProceed = computed(() => {
  if (currentStep.value === 1) return selectedClient.value !== null
  if (currentStep.value === 2) return !hasPolicyFields.value || selectedPolicy.value !== null
  if (currentStep.value === 3) return true
  return false
})

const nextStep = () => {
  if (currentStep.value === 1) {
    // Skip step 2 if no policy fields needed
    if (!hasPolicyFields.value) {
      currentStep.value = 3
    } else {
      currentStep.value = 2
    }
  } else {
    currentStep.value++
  }
}

const previousStep = () => {
  if (currentStep.value === 3 && !hasPolicyFields.value) {
    currentStep.value = 1
  } else {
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
  customValues.value = {}
  error.value = ''
}

// Generate document
const handleGenerate = async () => {
  if (!props.template) return
  
  loading.value = true
  error.value = ''
  
  try {
    const params = {
      client_code: selectedClient.value,
      policy_id: selectedPolicy.value,
      custom_values: customValues.value,
    }
    
    console.log('Generating document:', params)
    
    const response = await generateDocument(props.template.id, params)
    
    console.log('Document generated:', response)
    
    // Trigger download
    if (response.document && response.document.download_url) {
      const downloadUrl = `http://localhost:5000${response.document.download_url}`
      window.open(downloadUrl, '_blank')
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
          <VStepperStepIcon
            :complete="currentStep > 1"
            :icon="currentStep > 1 ? 'ri-checkbox-circle-line' : 'ri-user-line'"
            :step="1"
          >
            Select Client
          </VStepperStepIcon>
          
          <VDivider />
          
          <VStepperStepIcon
            v-if="hasPolicyFields"
            :complete="currentStep > 2"
            :icon="currentStep > 2 ? 'ri-checkbox-circle-line' : 'ri-file-text-line'"
            :step="2"
          >
            Select Policy
          </VStepperStepIcon>
          
          <VDivider v-if="hasPolicyFields" />
          
          <VStepperStepIcon
            :complete="currentStep > 3"
            :icon="currentStep > 3 ? 'ri-checkbox-circle-line' : 'ri-edit-line'"
            :step="hasPolicyFields ? 3 : 2"
          >
            Custom Fields
          </VStepperStepIcon>
          
          <VDivider />
          
          <VStepperStepIcon
            :complete="false"
            icon="ri-checkbox-multiple-line"
            :step="hasPolicyFields ? 4 : 3"
          >
            Review & Generate
          </VStepperStepIcon>
        </VStepperIcon>

        <!-- Context Cards -->
        <VRow
          v-if="selectedClient"
          class="mb-4"
        >
          <VCol
            cols="12"
            md="6"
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
            md="6"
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
          <!-- Step 1: Select Client -->
          <VWindowItem :value="1">
            <VCard variant="outlined">
              <VCardText>
                <div class="text-h6 mb-4">
                  Select Client
                </div>
                
                <VTextField
                  v-model="clientSearch"
                  label="Search Clients"
                  placeholder="Search by name or code..."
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
          </VWindowItem>

          <!-- Step 2: Select Policy (if needed) -->
          <VWindowItem
            v-if="hasPolicyFields"
            :value="2"
          >
            <VCard variant="outlined">
              <VCardText>
                <div class="text-h6 mb-4">
                  Select Policy
                </div>

                <VProgressCircular
                  v-if="loadingPolicies"
                  indeterminate
                />

                <VList
                  v-else-if="policies.length > 0"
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
                  v-else
                  type="warning"
                  variant="tonal"
                >
                  No policies found for this client.
                </VAlert>
              </VCardText>
            </VCard>
          </VWindowItem>

          <!-- Step 3: Custom Fields -->
          <VWindowItem :value="hasPolicyFields ? 3 : 2">
            <VCard variant="outlined">
              <VCardText>
                <div class="text-h6 mb-4">
                  Custom Field Values
                </div>

                <div v-if="customFields.length > 0">
                  <VTextField
                    v-for="field in customFields"
                    :key="field.name"
                    v-model="customValues[field.name]"
                    :label="field.name"
                    :placeholder="field.default_value || `Enter ${field.name}`"
                    density="compact"
                    class="mb-3"
                  />
                </div>

                <VAlert
                  v-else
                  type="info"
                  variant="tonal"
                >
                  No custom fields configured. All fields will be auto-populated from the database.
                </VAlert>
              </VCardText>
            </VCard>
          </VWindowItem>

          <!-- Step 4: Review -->
          <VWindowItem :value="hasPolicyFields ? 4 : 3">
            <VCard variant="outlined">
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

                  <VListItem>
                    <template #prepend>
                      <VIcon icon="ri-user-line" />
                    </template>
                    <VListItemTitle>Client</VListItemTitle>
                    <VListItemSubtitle>{{ selectedClientDetails?.display_name }}</VListItemSubtitle>
                  </VListItem>

                  <VListItem v-if="selectedPolicy">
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
                    <VListItemSubtitle>{{ customFields.length }} field(s) configured</VListItemSubtitle>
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
          v-if="currentStep < (hasPolicyFields ? 4 : 3)"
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

<template>
  <v-container fluid class="pa-6">
    <!-- Application Type Selection (for new applications) -->
    <v-card v-if="!selectedApplicationType && isNew">
      <v-card-title class="pa-4">
        <v-icon class="mr-2" color="primary">ri-file-add-line</v-icon>
        <span class="text-h5">New Commercial Application</span>
      </v-card-title>
      <v-divider />
      <v-card-text class="pa-6">
        <h3 class="text-h6 mb-4">Select Application Type</h3>
        <v-row>
          <v-col
            v-for="appType in applicationTypes"
            :key="appType.id"
            cols="12"
            md="6"
          >
            <v-card
              :variant="selectedTypeId === appType.id ? 'tonal' : 'outlined'"
              :color="selectedTypeId === appType.id ? 'primary' : undefined"
              class="cursor-pointer"
              hover
              @click="selectedTypeId = appType.id"
            >
              <v-card-text class="pa-4">
                <div class="d-flex align-center mb-2">
                  <v-icon size="32" class="mr-3" color="primary">ri-file-text-line</v-icon>
                  <h4 class="text-h6">{{ appType.name }}</h4>
                </div>
                <p class="text-body-2 text-grey mb-0">{{ appType.description }}</p>
              </v-card-text>
            </v-card>
          </v-col>
        </v-row>
      </v-card-text>
      <v-card-actions class="pa-4">
        <v-btn variant="text" @click="router.back()">Cancel</v-btn>
        <v-spacer />
        <v-btn
          color="primary"
          :disabled="!selectedTypeId"
          @click="selectApplicationType"
        >
          Continue
        </v-btn>
      </v-card-actions>
    </v-card>

    <!-- Dynamic Wizard (after type selection or for existing applications) -->
    <v-card v-else-if="selectedApplicationType" :loading="loading">
      <v-card-title class="d-flex align-center pa-4">
        <v-btn icon variant="text" @click="router.back()" class="mr-2">
          <v-icon>ri-arrow-left-line</v-icon>
        </v-btn>
        <v-icon class="mr-2" color="primary">ri-file-document-line</v-icon>
        <span class="text-h5">{{ selectedApplicationType.name }}</span>
        <v-spacer />
        <v-chip
          :color="statusColor"
          label
          class="text-uppercase font-weight-bold"
        >
          {{ formData.status || 'DRAFT' }}
        </v-chip>
      </v-card-title>

      <v-divider />

      <!-- Dynamic Stepper -->
      <v-stepper v-model="currentStepIndex" alt-labels>
        <v-stepper-header>
          <template v-for="(step, index) in wizardSteps" :key="step.step_id">
            <v-stepper-item
              :complete="currentStepIndex > index + 1"
              :value="index + 1"
              :title="step.name"
              editable
            />
            <v-divider v-if="index < wizardSteps.length - 1" />
          </template>
        </v-stepper-header>
      </v-stepper>

      <v-divider />

      <!-- Dynamic Step Content -->
      <v-card-text class="pa-6" style="min-height: 400px">
        <v-window v-model="currentStepIndex">
          <v-window-item
            v-for="(step, index) in wizardSteps"
            :key="step.step_id"
            :value="index + 1"
          >
            <h2 class="text-h5 mb-2">{{ step.name }}</h2>
            <p v-if="step.description" class="text-body-2 text-grey mb-6">{{ step.description }}</p>
            
            <DynamicStep
              v-if="loadedStepConfigs[step.step_id]"
              :stepConfig="loadedStepConfigs[step.step_id]"
              v-model="formData"
              :is-builder-mode="false"
              :initial-sections="getStepComponents(step)"
            />
          </v-window-item>
        </v-window>
      </v-card-text>

      <v-divider />

      <!-- Navigation Footer -->
      <v-card-actions class="pa-4">
        <v-btn
          variant="text"
          @click="saveAsDraft"
          :loading="saving"
        >
          Save Draft
        </v-btn>
        <v-spacer />
        <v-btn
          v-if="currentStepIndex > 1"
          variant="text"
          prepend-icon="ri-arrow-left-line"
          @click="currentStepIndex--"
        >
          Previous
        </v-btn>
        <v-btn
          v-if="currentStepIndex < wizardSteps.length"
          color="primary"
          append-icon="ri-arrow-right-line"
          @click="currentStepIndex++"
        >
          Next
        </v-btn>
        <v-btn
          v-else
          color="success"
          prepend-icon="ri-check-line"
          @click="submitApplication"
          :loading="saving"
        >
          Submit Application
        </v-btn>
      </v-card-actions>
    </v-card>

    <!-- Loading State -->
    <v-card v-else>
      <v-card-text class="text-center pa-12">
        <v-progress-circular indeterminate color="primary" size="64" />
        <p class="text-h6 mt-4">Loading application...</p>
      </v-card-text>
    </v-card>
  </v-container>

  <!-- Snackbar for notifications -->
  <v-snackbar
    v-model="snackbar"
    :color="snackbarColor"
    :timeout="3000"
    location="top"
  >
    {{ snackbarMessage }}
  </v-snackbar>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import DynamicStep from './steps/DynamicStep.vue'
import axios from 'axios'

const route = useRoute()
const router = useRouter()

// Snackbar state
const snackbar = ref(false)
const snackbarMessage = ref('')
const snackbarColor = ref('success')

const showSuccess = (message) => {
  snackbarMessage.value = message
  snackbarColor.value = 'success'
  snackbar.value = true
}

const showError = (message) => {
  snackbarMessage.value = message
  snackbarColor.value = 'error'
  snackbar.value = true
}

// Route params
const applicationId = computed(() => route.params.id)
const isNew = computed(() => route.params.id === 'new')

// State
const loading = ref(false)
const saving = ref(false)
const applicationTypes = ref([])
const selectedTypeId = ref(null)
const selectedApplicationType = ref(null)
const wizardSteps = ref([])
const loadedStepConfigs = ref({})
const currentStepIndex = ref(1)
const formData = ref({
  status: 'DRAFT',
  basic_info: {},
  business_info: {},
  premises: {},
  protection: {},
  claims: {},
  additional_interests: {},
  coverage: {}
})

// Computed
const statusColor = computed(() => {
  const status = formData.value.status || 'DRAFT'
  const colors = {
    'DRAFT': 'grey',
    'SUBMITTED': 'info',
    'APPROVED': 'success',
    'REJECTED': 'error'
  }
  return colors[status] || 'grey'
})

// Methods
async function loadApplicationTypes() {
  try {
    const response = await axios.get('/api/template-management/application-types')
    applicationTypes.value = response.data.application_types || response.data
  } catch (error) {
    console.error('Failed to load application types:', error)
    showError('Failed to load application types')
  }
}

async function selectApplicationType() {
  if (!selectedTypeId.value) return
  
  selectedApplicationType.value = applicationTypes.value.find(
    t => t.id === selectedTypeId.value
  )
  
  await loadWizardConfiguration()
}

async function loadWizardConfiguration() {
  if (!selectedApplicationType.value) return
  
  loading.value = true
  try {
    // Load wizard steps for this application type
    const response = await axios.get(
      `/api/template-management/application-types/${selectedApplicationType.value.id}`
    )
    
    // Use section_details or step_order to determine wizard steps
    const appType = response.data
    const componentIds = appType.step_order || appType.enabled_components || []
    
    // Get component details from section_details
    const sectionDetails = appType.section_details || []
    
    // Build wizard steps from section details, ordered by step_order
    wizardSteps.value = componentIds
      .map(id => sectionDetails.find(s => s.id === id))
      .filter(s => s) // Remove any null/undefined
      .map(s => ({
        step_id: s.id,
        name: s.name,
        code: s.code,
        is_required: s.is_required,
        order_priority: s.order_priority
      }))
    
    console.log('Loaded wizard steps:', wizardSteps.value)
    
    // Load step configurations
    for (const step of wizardSteps.value) {
      await loadStepConfig(step.step_id)
    }
  } catch (error) {
    console.error('Failed to load wizard configuration:', error)
    showError('Failed to load wizard configuration')
  } finally {
    loading.value = false
  }
}

async function loadStepConfig(stepId) {
  try {
    const response = await axios.get(`/api/template-management/components/${stepId}`)
    loadedStepConfigs.value[stepId] = response.data
  } catch (error) {
    console.error(`Failed to load step config for ${stepId}:`, error)
  }
}

function getStepComponents(step) {
  const config = loadedStepConfigs.value[step.step_id]
  return config?.sections || []
}

async function loadExistingApplication() {
  if (isNew.value) return
  
  loading.value = true
  try {
    const response = await axios.get(`/api/commercial-applications/${applicationId.value}`)
    const app = response.data
    
    formData.value = app.form_data || formData.value
    
    // Load application type and wizard config
    if (app.application_type_id) {
      await loadApplicationTypes()
      selectedApplicationType.value = applicationTypes.value.find(
        t => t.id === app.application_type_id
      )
      selectedTypeId.value = app.application_type_id
      await loadWizardConfiguration()
    }
  } catch (error) {
    console.error('Failed to load application:', error)
    showError('Failed to load application')
  } finally {
    loading.value = false
  }
}

async function saveAsDraft() {
  saving.value = true
  try {
    const payload = {
      client_id: route.query.clientId,
      application_type_id: selectedApplicationType.value.id,
      form_data: formData.value,
      status: 'DRAFT'
    }
    
    if (isNew.value) {
      const response = await axios.post('/api/commercial-applications', payload)
      showSuccess('Application saved as draft')
      // Update route to edit mode
      router.replace({
        name: 'commercial-application-wizard',
        params: { id: response.data.id },
        query: route.query
      })
    } else {
      await axios.put(`/api/commercial-applications/${applicationId.value}`, payload)
      showSuccess('Application updated')
    }
  } catch (error) {
    console.error('Failed to save application:', error)
    showError('Failed to save application')
  } finally {
    saving.value = false
  }
}

async function submitApplication() {
  saving.value = true
  try {
    const payload = {
      client_id: route.query.clientId,
      application_type_id: selectedApplicationType.value.id,
      form_data: formData.value,
      status: 'SUBMITTED'
    }
    
    if (isNew.value) {
      await axios.post('/api/commercial-applications', payload)
    } else {
      await axios.put(`/api/commercial-applications/${applicationId.value}`, payload)
    }
    
    showSuccess('Application submitted successfully')
    router.push({ name: 'clients-profile', params: { code: route.query.clientId } })
  } catch (error) {
    console.error('Failed to submit application:', error)
    showError('Failed to submit application')
  } finally {
    saving.value = false
  }
}

// Lifecycle
onMounted(async () => {
  if (isNew.value) {
    await loadApplicationTypes()
  } else {
    await loadExistingApplication()
  }
})
</script>

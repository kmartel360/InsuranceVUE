<template>
  <v-container fluid class="pa-6">
    <!-- Application Type Selection (for new applications) -->
    <v-card v-if="!selectedApplicationType && isNew">
      <v-card-title class="pa-4">
        <v-icon class="mr-2" color="primary">lucide:file-plus</v-icon>
        <span class="text-headline-medium">New Commercial Application</span>
      </v-card-title>
      <v-divider />
      <v-card-text class="pa-6">
        <h3 class="text-headline-small mb-4">Select Application Type</h3>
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
                  <v-icon size="32" class="mr-3" color="primary">lucide:file-text</v-icon>
                  <h4 class="text-headline-small">{{ appType.name }}</h4>
                </div>
                <p class="text-body-medium text-grey mb-0">{{ appType.description }}</p>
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
          <v-icon>lucide:arrow-left</v-icon>
        </v-btn>
        <v-icon class="mr-2" color="primary">lucide:file-text</v-icon>
        <span class="text-headline-medium">{{ selectedApplicationType.name }}</span>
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
            <h2 class="text-headline-medium mb-2">{{ step.name }}</h2>
            <p v-if="step.description" class="text-body-medium text-grey mb-6">{{ step.description }}</p>
            
            <DynamicStep
              v-if="loadedStepConfigs[step.step_id]"
              :stepConfig="loadedStepConfigs[step.step_id]"
              v-model="formData"
              :is-builder-mode="false"
              :initial-sections="getStepComponents(step)"
              :enabled-coverages="selectedApplicationType?.available_coverages || null"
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
          prepend-icon="lucide:arrow-left"
          @click="currentStepIndex--"
        >
          Previous
        </v-btn>
        <v-btn
          v-if="currentStepIndex < wizardSteps.length"
          color="primary"
          append-icon="lucide:arrow-right"
          @click="currentStepIndex++"
        >
          Next
        </v-btn>
        <v-btn
          v-else
          color="success"
          prepend-icon="lucide:check"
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
        <p class="text-headline-small mt-4">Loading application...</p>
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

<script setup lang="ts">

import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import DynamicStep from './steps/DynamicStep.vue'
import axios from 'axios'

const route = useRoute()
const router = useRouter()

// Snackbar state
const snackbar = ref(false)
const snackbarMessage = ref('')
const snackbarColor = ref('success')

const showSuccess = (message: string) => {
  snackbarMessage.value = message
  snackbarColor.value = 'success'
  snackbar.value = true
}

const showError = (message: string) => {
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
const applicationTypes = ref<any[]>([])
const selectedTypeId = ref<any>(null)
const selectedApplicationType = ref<any>(null)
const wizardSteps = ref<any[]>([])
const loadedStepConfigs = ref<Record<string, any>>({})
const currentStepIndex = ref(1)
const formData = ref({
  status: 'draft',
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
  const colors: Record<string, string> = {
    'DRAFT': 'grey',
    'SUBMITTED': 'info',
    'APPROVED': 'success',
    'REJECTED': 'error'
  }
  return (colors as any)[status] || 'grey'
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
    
    console.log('Application Type Response:', response.data)
    
    const appType = response.data
    
    // Use wizard_config.steps if available (new structure)
    if (appType.wizard_config && appType.wizard_config.steps) {
      wizardSteps.value = appType.wizard_config.steps.map((step: any) => ({
        step_id: step.step_id,
        name: step.name,
        description: step.description,
        components: step.components || []
      }))
      console.log('Loaded wizard steps from wizard_config:', wizardSteps.value)
    } else {
      // Fallback to old structure
      const componentIds = appType.step_order || appType.enabled_components || []
      const sectionDetails = appType.section_details || []
      
      wizardSteps.value = componentIds
        .map((id: any) => sectionDetails.find((s: any) => s.id === id))
        .filter((s: any) => s)
        .map((s: any) => ({
          step_id: s.id,
          name: s.name,
          code: s.code,
          is_required: s.is_required,
          order_priority: s.order_priority
        }))
      console.log('Loaded wizard steps from section_details:', wizardSteps.value)
    }
    
    // Load step configurations
    for (const step of wizardSteps.value) {
      // Load all sections for this step
      if ((step as any).components && (step as any).components.length > 0) {
        loadedStepConfigs.value[(step as any).step_id] = {
          sections: []
        }
        
        // Load each section from the SectionLibrary
        for (const sectionId of (step as any).components) {
          await loadSectionFromLibrary((step as any).step_id, sectionId)
        }
      }
    }
  } catch (error) {
    console.error('Failed to load wizard configuration:', error)
    const err = error as any
    showError('Failed to load wizard configuration: ' + (err.response?.data?.error || err.message))
  } finally {
    loading.value = false
  }
}

async function loadSectionFromLibrary(stepId: any, sectionId: any) {
  try {
    const response = await axios.get(`/api/template-management/section-library/${sectionId}`)
    const section = response.data
    
    // Add section to the step config
    if (!loadedStepConfigs.value[stepId]) {
      loadedStepConfigs.value[stepId] = { sections: [] }
    }
    loadedStepConfigs.value[stepId].sections.push(section)
    
    console.log(`Loaded section ${section.name} (${sectionId}) for step ${stepId}`)
  } catch (error) {
    console.error(`Failed to load section ${sectionId}:`, error)
  }
}

function getStepComponents(step: any) {
  const config = loadedStepConfigs.value[step.step_id]
  return config?.sections || []
}

async function loadExistingApplication() {
  if (isNew.value) return
  
  loading.value = true
  try {
    console.log('Loading existing application:', applicationId.value)
    const response = await axios.get(`/api/commercial-applications/${applicationId.value}`)
    const app = response.data
    
    console.log('Loaded application:', app)
    
    formData.value = app.form_data || formData.value
    
    // Load application types first
    await loadApplicationTypes()
    
    // Get application type by ID
    const appTypeId = app.application_type_id
    
    if (!appTypeId) {
      console.error('Missing application_type_id')
      showError('Invalid application data - missing application type.')
      loading.value = false
      return
    }
    
    console.log('Loading application type by ID:', appTypeId)
    selectedApplicationType.value = applicationTypes.value.find(
      t => t.id === appTypeId
    )
    
    if (!selectedApplicationType.value) {
      console.error('Application type not found:', appTypeId)
      showError('Application type not found. It may have been deleted.')
      loading.value = false
      return
    }
    
    console.log('Found application type:', selectedApplicationType.value)
    
    selectedTypeId.value = appTypeId
    await loadWizardConfiguration()
  } catch (error) {
    console.error('Failed to load application:', error)
    const err = error as any
    showError('Failed to load application: ' + (err.response?.data?.error || err.message))
  } finally {
    loading.value = false
  }
}

async function saveAsDraft() {
  saving.value = true
  try {
    const payload = {
      client_customer_code: route.params.clientCode,
      application_type_id: selectedApplicationType.value.id,
      form_data: formData.value,
      status: 'draft'
    }
    
    if (isNew.value) {
      const response = await axios.post('/api/commercial-applications', payload)
      showSuccess('Application saved as draft')
      // Update route to edit mode
      router.replace({
        name: 'commercial-application-wizard',
        params: { 
          clientCode: route.params.clientCode,
          id: response.data.id 
        }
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
      client_customer_code: route.params.clientCode,
      application_type_id: selectedApplicationType.value.id,
      form_data: formData.value,
      status: 'submitted'
    }
    
    let submittedAppId
    if (isNew.value) {
      const response = await axios.post('/api/commercial-applications', payload)
      submittedAppId = response.data.id
    } else {
      await axios.put(`/api/commercial-applications/${applicationId.value}`, payload)
      submittedAppId = applicationId.value
    }
    
    // Generate the document from the application
    try {
      console.log('Generating document for application:', submittedAppId)
      const genResponse = await axios.post(
        `/api/commercial-applications/${submittedAppId}/generate`,
        {
          uploaded_by: 'current_user'
        }
      )
      console.log('Document generated:', genResponse.data)
      showSuccess('Application submitted and document generated successfully')
    } catch (genError) {
      console.error('Failed to generate document:', genError)
      const errorMsg = (genError as any).response?.data?.error || (genError as any).message
      if (errorMsg.includes('No template configured')) {
        showError('Application submitted, but document generation failed: No Word template configured for this application type. Please upload a template in Application Type Builder.')
      } else {
        showError(`Application submitted, but document generation failed: ${errorMsg}`)
      }
    }
    
    router.push(`/clients/${route.params.clientCode}`)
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

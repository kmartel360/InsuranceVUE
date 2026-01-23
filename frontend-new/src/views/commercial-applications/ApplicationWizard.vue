<template>
  <v-container fluid class="pa-6">
    <v-card>
      <v-card-title class="d-flex align-center pa-4">
        <v-icon class="mr-2" color="primary">mdi-file-document-multiple</v-icon>
        <span class="text-h5">Commercial Application - {{ applicationTypeName }}</span>
        <v-spacer />
        <v-chip
          :color="statusColor"
          label
          class="text-uppercase font-weight-bold"
        >
          {{ formData.status || 'Draft' }}
        </v-chip>
      </v-card-title>

      <v-divider />

      <!-- Stepper -->
      <v-stepper
        v-model="currentStep"
        alt-labels
      >
        <v-stepper-header>
          <v-stepper-item
            :complete="currentStep > 1"
            :value="1"
            title="Business Information"
            editable
          />
          <v-divider />
          <v-stepper-item
            :complete="currentStep > 2"
            :value="2"
            title="Operations & Revenue"
            editable
          />
          <v-divider />
          <v-stepper-item
            :complete="currentStep > 3"
            :value="3"
            title="Insurance History"
            editable
          />
          <v-divider />
          <v-stepper-item
            :complete="currentStep > 4"
            :value="4"
            title="Other Exposures"
            editable
          />
          <v-divider />
          <v-stepper-item
            :complete="currentStep > 5"
            :value="5"
            title="Location & Premises"
            editable
          />
          <v-divider />
          <v-stepper-item
            :complete="currentStep > 6"
            :value="6"
            title="Additional Parties"
            editable
          />
          <v-divider />
          <v-stepper-item
            :complete="currentStep > 7"
            :value="7"
            title="Coverage Schedule"
            editable
          />
          <v-divider />
          <v-stepper-item
            :complete="currentStep > 8"
            :value="8"
            title="Review & Declarations"
            editable
          />
        </v-stepper-header>
      </v-stepper>

      <v-divider />

      <!-- Step Content -->
      <v-card-text class="pa-6">
        <v-window v-model="currentStep">
          <!-- Step 1: Business Information -->
          <v-window-item :value="1" :key="1">
            <Step1Business v-model="formData" :client="client" />
          </v-window-item>

          <!-- Step 2: Operations, Revenue & Employees -->
          <v-window-item :value="2" :key="2">
            <Step2Operations v-model="formData" />
          </v-window-item>

          <!-- Step 3: Insurance History -->
          <v-window-item :value="3" :key="3">
            <Step3InsuranceHistory v-model="formData" />
          </v-window-item>

          <!-- Step 4: Other Exposures -->
          <v-window-item :value="4" :key="4">
            <Step4OtherExposures v-model="formData" />
          </v-window-item>

          <!-- Step 5: Location & Premises -->
          <v-window-item :value="5" :key="5">
            <Step5Premises v-model="formData" />
          </v-window-item>

          <!-- Step 6: Additional Parties -->
          <v-window-item :value="6" :key="6">
            <Step6AdditionalParties v-model="formData" />
          </v-window-item>

          <!-- Step 7: Coverage Schedule -->
          <v-window-item :value="7" :key="7">
            <Step7Coverage v-model="formData" />
          </v-window-item>

          <!-- Step 8: Review & Declarations -->
          <v-window-item :value="8" :key="8">
            <Step8Review v-model="formData" />
          </v-window-item>
        </v-window>
      </v-card-text>

      <v-divider />

      <!-- Navigation Actions -->
      <v-card-actions class="pa-4">
        <v-btn
          v-if="currentStep > 1"
          variant="outlined"
          @click="previousStep"
        >
          <v-icon start>mdi-chevron-left</v-icon>
          Previous
        </v-btn>

        <v-btn
          variant="text"
          color="secondary"
          @click="returnToClient"
        >
          <v-icon start>mdi-arrow-left</v-icon>
          Return to Client
        </v-btn>

        <v-spacer />

        <v-btn
          color="grey-lighten-1"
          variant="outlined"
          @click="saveAsDraft"
          :loading="saving"
        >
          <v-icon start>mdi-content-save</v-icon>
          Save Draft
        </v-btn>

        <v-btn
          v-if="applicationId"
          color="info"
          variant="outlined"
          @click="generateDocument"
          :loading="generating"
          class="ml-2"
        >
          <v-icon start>mdi-file-download</v-icon>
          Generate Document
        </v-btn>

        <v-btn
          v-if="currentStep < 8"
          color="primary"
          @click="nextStep"
        >
          Next
          <v-icon end>mdi-chevron-right</v-icon>
        </v-btn>

        <v-btn
          v-if="currentStep === 8"
          color="success"
          @click="submitApplication"
          :loading="submitting"
        >
          <v-icon start>mdi-check-circle</v-icon>
          Submit Application
        </v-btn>
      </v-card-actions>
    </v-card>

    <!-- Auto-save snackbar -->
    <v-snackbar
      v-model="showSaveNotification"
      timeout="2000"
      color="success"
      location="bottom right"
    >
      <v-icon start>mdi-check</v-icon>
      Auto-saved at {{ lastSaveTime }}
    </v-snackbar>

    <!-- General notification snackbar -->
    <v-snackbar
      v-model="snackbar"
      :color="snackbarColor"
      timeout="3000"
      location="top"
    >
      {{ snackbarText }}
    </v-snackbar>
  </v-container>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import api from '@/services/api'

// Step components
import Step1Business from './steps/Step1Business.vue'
import Step2Operations from './steps/Step2Operations.vue'
import Step3InsuranceHistory from './steps/Step3InsuranceHistory.vue'
import Step4OtherExposures from './steps/Step4OtherExposures.vue'
import Step5Premises from './steps/Step5Premises.vue'
import Step6AdditionalParties from './steps/Step6AdditionalParties.vue'
import Step7Coverage from './steps/Step7Coverage.vue'
import Step8Review from './steps/Step8Review.vue'

const route = useRoute()
const router = useRouter()

// Snackbar for notifications
const snackbar = ref(false)
const snackbarText = ref('')
const snackbarColor = ref('success')

// State
const currentStep = ref(1)
const applicationType = ref(null) // Store the application type

const formData = ref({
  status: 'draft',
  broker_info: {
    name: 'Kevin Martel',
    date: new Date().toISOString().split('T')[0],
    all_risks_branch: '',
    phone: '',
    email: '',
    known_since_month: '',
    known_since_year: '',
    new_to_office: 'No',
    reviewed_website: 'No',
    contact_person: ''
  },
  insured_info: {
    arib_number: '',
    name: '',
    operating_name: '',
    mailing_address: '',
    city: '',
    province: 'ON',
    postal_code: '',
    phone: '',
    fax: '',
    email: '',
    country: 'Canada',
    years_in_business: null,
    website: '',
    credit_score_consent: false
  },
  policy_info: {
    effective_date: '',
    expiry_date: ''
  },
  operations: {
    revenue_breakdown: [],
    has_other_business_operations: 'No',
    other_business_details: '',
    subcontractors_hired: 'No',
    percentage_subcontracted: '',
    subcontractor_insurance_required: 'No',
    subcontractor_minimum_limit: '',
    subcontractor_work_type: '',
    years_in_business_under_current_name: '',
    years_experience_in_operations: '',
    operated_under_different_name: 'No',
    previous_business_names: ''
  },
  employees: {
    full_time: 0,
    part_time: 0
  },
  insurance_history: {
    is_new_venture: false,
    currently_without_insurance: false,
    has_other_explanation: false,
    other_explanation: '',
    insurance_cancelled: 'No',
    insurance_cancelled_explanation: '',
    policy: {
      policy_type: '',
      broker: '',
      insurer: '',
      expiry_date: '',
      expiring_premium: null,
      target_premium: null,
      renewal_offered: 'N/A'
    },
    other_policies: [
      { coverage_type: '', insurer: '', policy_number: '', expiry_date: '' },
      { coverage_type: '', insurer: '', policy_number: '', expiry_date: '' },
      { coverage_type: '', insurer: '', policy_number: '', expiry_date: '' }
    ],
    claims: [
      { date: '', type: '', description: '', amount_paid: null, status: '' },
      { date: '', type: '', description: '', amount_paid: null, status: '' },
      { date: '', type: '', description: '', amount_paid: null, status: '' },
      { date: '', type: '', description: '', amount_paid: null, status: '' },
      { date: '', type: '', description: '', amount_paid: null, status: '' },
      { date: '', type: '', description: '', amount_paid: null, status: '' }
    ]
  },
  premises: {
    has_business_location: 'no',
    address: '',
    city: '',
    province: 'ON',
    postal_code: '',
    ownership: '',
    building_type: '',
    square_footage: null,
    year_built: null,
    building_value: null,
    contents_value: null,
    has_fire_alarm: false,
    has_sprinkler: false,
    has_security_alarm: false,
    has_security_cameras: false,
    equipment_description: '',
    equipment_value: null,
    equipment_location: ''
  },
  vehicles: [],
  coverage: {
    general_aggregate: '',
    per_occurrence: '',
    products_completed_ops: '',
    personal_advertising_injury: '',
    medical_payments: '',
    deductible: '',
    tenants_legal_liability_required: false,
    tenants_legal_liability_limit: '',
    non_owned_auto_required: false,
    employers_liability_required: false,
    employers_liability_limit: '',
    cross_liability_required: false,
    waiver_of_subrogation_required: false,
    additional_insureds: [],
    special_requirements: ''
  },
  employees: {
    full_time: null,
    part_time: null,
    seasonal: null,
    payroll_breakdown: [],
    independent_contractors_count: null,
    independent_contractors_cost: null,
    wsib_account_number: '',
    wsib_clearance_status: '',
    wsib_clearance_date: '',
    wsib_rate_class: '',
    workers_comp_claims: [],
    has_safety_program: false,
    safety_program_description: '',
    provides_safety_training: false,
    safety_officer_name: '',
    last_safety_audit_date: ''
  },
  certificate_holders: [],
  mortgagees: [],
  prior_insurance: {
    had_prior_coverage: 'no',
    prior_insurer: '',
    prior_policy_number: '',
    prior_expiry_date: '',
    prior_premium: null,
    reason_for_change: ''
  },
  declarations: {
    accuracy_confirmed: false,
    understands_no_coverage: false,
    applicant_name: '',
    applicant_title: '',
    signature_date: ''
  },
  high_hazard: {
    operations: {},
    details: '',
    performed_by_others: 'No',
    performed_by_others_details: '',
    maximum_height_feet: null,
    maximum_excavation_depth_feet: null
  },
  design_exposure: {
    provides_design_services: 'No',
    design_type: '',
    who_prepares: '',
    design_description: '',
    has_professional_liability: 'No',
    professional_liability_limit: '',
    professional_liability_carrier: ''
  },
  xcu_exposure: {
    explosion: { has_exposure: 'No', details: '' },
    collapse: { has_exposure: 'No', details: '' },
    underground: {
      has_exposure: 'No',
      details: '',
      maximum_depth_feet: null,
      shoring_methods: '',
      utilities_located: 'No',
      one_call_system: false,
      competent_person_on_site: false
    }
  },
  // USA and Foreign operations removed - not needed
  loss_payees: [],
  additional_insureds: [],
  waivers: {},
  remarks: ''
})
const client = ref(null)
const applicationId = ref(null)
const saving = ref(false)
const submitting = ref(false)
const generating = ref(false)
const showSaveNotification = ref(false)
const lastSaveTime = ref('')
let autoSaveInterval = null

// Computed
const applicationTypeName = computed(() => {
  const type = applicationType.value || route.query.type || 'contractor_with_location'
  const names = {
    contractor_no_location: 'Contractors (No Business Location)',
    contractor_with_location: 'Contractors (With Business Location)',
    business_services: 'Business Services'
  }
  return names[type] || 'Commercial Application'
})

const statusColor = computed(() => {
  const status = formData.value.status
  return {
    draft: 'grey',
    completed: 'blue',
    submitted: 'orange',
    bound: 'success'
  }[status] || 'grey'
})

const steps = computed(() => [
  { value: 1, title: 'Business Information' },
  { value: 2, title: 'Operations & Employees' },
  { value: 3, title: 'Insurance History' },
  { value: 4, title: 'Other Exposures' },
  { value: 5, title: 'Location & Premises' },
  { value: 6, title: 'Additional Parties' },
  { value: 7, title: 'Coverage Schedule' },
  { value: 8, title: 'Review & Declarations' }
])

// Methods
const loadClient = async () => {
  const clientCode = route.params.clientCode
  if (!clientCode) return

  try {
    const response = await api.get(`/clients/${clientCode}`)
    client.value = response.data
  } catch (error) {
    showSnackbar('Failed to load client data', 'error')
    console.error('Error loading client:', error)
  }
}

const loadApplication = async () => {
  const appId = route.params.id
  if (!appId || appId === 'new') return

  try {
    const response = await api.get(`/commercial-applications/${appId}`)
    applicationId.value = response.data.id
    
    // Store the application type from the loaded application
    applicationType.value = response.data.application_type
    
    // Merge loaded data with default structure to ensure all required fields exist
    const loadedData = response.data.form_data || {}
    formData.value = {
      ...formData.value,
      ...loadedData,
      broker_info: {
        ...formData.value.broker_info,
        ...(loadedData.broker_info || {})
      }
    }
  } catch (error) {
    showSnackbar('Failed to load application', 'error')
    console.error('Error loading application:', error)
  }
}

const saveApplication = async (silent = false) => {
  saving.value = true

  try {
    // Use stored applicationType if available (for existing apps), otherwise use route.query.type (for new apps)
    const appType = applicationType.value || route.query.type || 'contractor_with_location'
    
    console.log('Saving application with type:', appType, {
      stored: applicationType.value,
      query: route.query.type,
      final: appType
    })
    
    console.log('DEBUG - formData before save:', JSON.stringify(formData.value, null, 2))
    
    const payload = {
      client_customer_code: route.params.clientCode,
      application_type: appType,
      status: formData.value.status,
      form_data: formData.value
    }
    
    // Store the application type for future saves
    applicationType.value = appType

    let response
    if (applicationId.value) {
      // Update existing
      response = await api.put(`/commercial-applications/${applicationId.value}`, payload)
    } else {
      // Create new
      response = await api.post('/commercial-applications', payload)
      applicationId.value = response.data.id
      
      // Update URL to include the ID
      router.replace({
        params: { ...route.params, id: response.data.id }
      })
    }

    if (!silent) {
      showSnackbar('Application saved successfully', 'success')
    } else {
      showSaveNotification.value = true
      lastSaveTime.value = new Date().toLocaleTimeString()
    }
  } catch (error) {
    if (!silent) {
      showSnackbar('Failed to save application', 'error')
    }
    console.error('Error saving application:', error)
  } finally {
    saving.value = false
  }
}

const saveAsDraft = () => {
  formData.value.status = 'draft'
  saveApplication(false)
}

const submitApplication = async () => {
  submitting.value = true

  try {
    formData.value.status = 'submitted'
    await saveApplication(false)
    
    showSnackbar('Application submitted successfully!', 'success')
    
    // Navigate back to client detail
    setTimeout(() => {
      router.push(`/clients/${route.params.clientCode}`)
    }, 1500)
  } catch (error) {
    showSnackbar('Failed to submit application', 'error')
  } finally {
    submitting.value = false
  }
}

const generateDocument = async () => {
  generating.value = true

  try {
    // First save the current state
    await saveApplication(true)
    
    // Then generate the document - send empty JSON object to ensure proper Content-Type
    const response = await api.post(`/commercial-applications/${applicationId.value}/generate`, {})
    
    if (response.data.success) {
      showSnackbar('Document generated successfully!', 'success')
      
      // Open the document in a new window or trigger download
      // For now, just show success message with path
      console.log('Generated document path:', response.data.document_path)
      
      // TODO: Add download endpoint to serve the file
      showSnackbar(`Document saved to: ${response.data.document_path}`, 'info')
    } else {
      showSnackbar('Document generation failed', 'error')
    }
  } catch (error) {
    console.error('Error generating document:', error)
    showSnackbar(error.response?.data?.error || 'Failed to generate document', 'error')
  } finally {
    generating.value = false
  }
}

const nextStep = () => {
  if (currentStep.value < 8) {
    currentStep.value++
  }
}

const previousStep = () => {
  if (currentStep.value > 1) {
    currentStep.value--
  }
}

const returnToClient = () => {
  const clientCode = route.params.clientCode
  if (clientCode) {
    router.push(`/clients/${clientCode}`)
  } else {
    router.push('/clients')
  }
}

const startAutoSave = () => {
  // Auto-save every 30 seconds
  autoSaveInterval = setInterval(() => {
    if (formData.value.status === 'draft') {
      saveApplication(true)
    }
  }, 30000)
}

const stopAutoSave = () => {
  if (autoSaveInterval) {
    clearInterval(autoSaveInterval)
  }
}

const showSnackbar = (text, color = 'success') => {
  snackbarText.value = text
  snackbarColor.value = color
  snackbar.value = true
}

// Watch for form changes to enable auto-save
watch(() => formData.value, () => {
  // Form has changes
}, { deep: true })

// Lifecycle
onMounted(async () => {
  await loadClient()
  await loadApplication()
  startAutoSave()
})

onBeforeUnmount(() => {
  stopAutoSave()
})
</script>

<style scoped>
.v-stepper {
  box-shadow: none !important;
}
</style>

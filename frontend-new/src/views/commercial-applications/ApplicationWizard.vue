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
        :items="steps"
        alt-labels
        hide-actions
      >
        <template v-slot:item.1>
          <v-stepper-item
            :complete="currentStep > 1"
            :value="1"
            title="Business Information"
          />
        </template>

        <template v-slot:item.2>
          <v-stepper-item
            :complete="currentStep > 2"
            :value="2"
            title="Operations & Revenue"
          />
        </template>

        <template v-slot:item.3>
          <v-stepper-item
            :complete="currentStep > 3"
            :value="3"
            title="Employees & Payroll"
          />
        </template>

        <template v-slot:item.4>
          <v-stepper-item
            :complete="currentStep > 4"
            :value="4"
            title="Insurance History"
          />
        </template>

        <template v-slot:item.5>
          <v-stepper-item
            :complete="currentStep > 5"
            :value="5"
            title="High Hazard Operations"
          />
        </template>

        <template v-slot:item.6>
          <v-stepper-item
            :complete="currentStep > 6"
            :value="6"
            title="Special Exposures"
          />
        </template>

        <template v-slot:item.7>
          <v-stepper-item
            :complete="currentStep > 7"
            :value="7"
            title="Location & Premises"
          />
        </template>
        <template v-slot:item.8>
          <v-stepper-item
            :complete="currentStep > 8"
            :value="8"
            title="Additional Parties"
          />
        </template>

        <template v-slot:item.9>
          <v-stepper-item
            :complete="currentStep > 9"
            :value="9"
            title="Coverage Schedule"
          />
        </template>

        <template v-slot:item.10>
          <v-stepper-item
            :complete="currentStep > 10"
            :value="10"
            title="Review & Declarations"
          />
        </template>      </v-stepper>

      <v-divider />

      <!-- Step Content -->
      <v-card-text class="pa-6">
        <v-window v-model="currentStep">
          <!-- Step 1: Business Information -->
          <v-window-item :value="1">
            <Step1Business v-model="formData" :client="client" />
          </v-window-item>

          <!-- Step 2: Operations & Revenue -->
          <v-window-item :value="2">
            <Step2Operations v-model="formData" />
          </v-window-item>

          <!-- Step 3: Employees & Payroll -->
          <v-window-item :value="3">
            <Step5Employees v-model="formData" />
          </v-window-item>

          <!-- Step 4: Insurance History -->
          <v-window-item :value="4">
            <Step6Additional v-model="formData" />
          </v-window-item>

          <!-- Step 5: High Hazard Operations -->
          <v-window-item :value="5">
            <Step8HighHazard v-model="formData" />
          </v-window-item>

          <!-- Step 6: Special Exposures (XCU, USA, Foreign) -->
          <v-window-item :value="6">
            <Step9XCU v-model="formData" />
          </v-window-item>

          <!-- Step 7: Location & Premises -->
          <v-window-item :value="7">
            <Step3Premises v-model="formData" />
          </v-window-item>

          <!-- Step 8: Additional Parties (Loss Payees, Additional Insureds) -->
          <v-window-item :value="8">
            <Step8AdditionalParties v-model="formData" />
          </v-window-item>

          <!-- Step 9: Coverage Schedule -->
          <v-window-item :value="9">
            <Step4Coverage v-model="formData" />
          </v-window-item>

          <!-- Step 10: Review & Declarations -->
          <v-window-item :value="10">
            <Step7Review :formData="formData" :client="client" />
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
          v-if="currentStep < 10"
          color="primary"
          @click="nextStep"
        >
          Next
          <v-icon end>mdi-chevron-right</v-icon>
        </v-btn>

        <v-btn
          v-if="currentStep === 10"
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
import Step3Premises from './steps/Step3Premises.vue'
import Step4Coverage from './steps/Step4Coverage.vue'
import Step5Employees from './steps/Step5Employees.vue'
import Step6Additional from './steps/Step6Additional.vue'
import Step7Review from './steps/Step7Review.vue'
import Step8HighHazard from './steps/Step8HighHazard.vue'
import Step8AdditionalParties from './steps/Step8AdditionalParties.vue'
import Step9XCU from './steps/Step9XCU.vue'

const route = useRoute()
const router = useRouter()

// Snackbar for notifications
const snackbar = ref(false)
const snackbarText = ref('')
const snackbarColor = ref('success')

// State
const currentStep = ref(1)
const formData = ref({
  status: 'draft',
  broker_info: {
    name: 'All-Risks Insurance Inc.',
    contact_person: '',
    phone: '',
    email: ''
  },
  insured_info: {
    name: '',
    mailing_address: '',
    city: '',
    province: 'ON',
    postal_code: '',
    phone: '',
    email: '',
    business_type: '',
    years_in_business: null,
    gst_hst_number: '',
    wsib_number: '',
    website: ''
  },
  policy_info: {
    effective_date: '',
    expiry_date: ''
  },
  operations: {
    description: '',
    percentage_new_work: null,
    percentage_repair: null,
    percentage_subcontracted: null,
    subcontractors_certificates: 'No',
    revenue_breakdown: [],
    total_revenue: null,
    loss_history: [],
    work_over_two_stories: 'No',
    use_explosives: 'No',
    hazardous_materials: 'No',
    work_below_ground: 'No'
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
    maximum_excavation_depth_feet: null,
    crane_capacity_tons: null,
    roofing_pitch: '',
    safety: {
      fall_protection: false,
      confined_space_procedures: false,
      trench_shoring: false,
      hot_work_permits: false,
      competent_person_on_site: false,
      daily_toolbox_talks: false
    }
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
  usa_operations: {
    has_usa_work: 'No',
    percentage_of_revenue: null,
    annual_usa_revenue: null,
    states: [],
    coverage_preference: '',
    work_description: ''
  },
  foreign_operations: {
    has_foreign_work: 'No',
    percentage_of_revenue: null,
    annual_foreign_revenue: null,
    countries: [],
    work_description: ''
  },
  loss_payees: [],
  additional_insureds: [],
  waivers: {},
  remarks: ''
})
const client = ref(null)
const applicationId = ref(null)
const saving = ref(false)
const submitting = ref(false)
const showSaveNotification = ref(false)
const lastSaveTime = ref('')
let autoSaveInterval = null

// Computed
const applicationTypeName = computed(() => {
  const type = route.query.type || 'contractor_no_location'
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
  { value: 2, title: 'Operations & Revenue' },
  { value: 3, title: 'Employees & Payroll' },
  { value: 4, title: 'Insurance History' },
  { value: 5, title: 'High Hazard Operations' },
  { value: 6, title: 'Special Exposures' },
  { value: 7, title: 'Location & Premises' },
  { value: 8, title: 'Additional Parties' },
  { value: 9, title: 'Coverage Schedule' },
  { value: 10, title: 'Review & Declarations' }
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
    formData.value = response.data.form_data
  } catch (error) {
    showSnackbar('Failed to load application', 'error')
    console.error('Error loading application:', error)
  }
}

const saveApplication = async (silent = false) => {
  saving.value = true

  try {
    const payload = {
      client_customer_code: route.params.clientCode,
      application_type: route.query.type || 'contractor_no_location',
      status: formData.value.status,
      form_data: formData.value
    }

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

const nextStep = () => {
  if (currentStep.value < 10) {
    currentStep.value++
  }
}

const previousStep = () => {
  if (currentStep.value > 1) {
    currentStep.value--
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

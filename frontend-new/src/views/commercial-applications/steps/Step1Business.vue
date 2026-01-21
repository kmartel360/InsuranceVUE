<template>
  <v-form ref="form">
    <v-row>
      <!-- BROKERAGE INFORMATION -->
      <v-col cols="12">
        <h3 class="text-h5 mb-4">Brokerage Information</h3>
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.broker_info.date"
          label="Date *"
          type="date"
          variant="outlined"
          density="comfortable"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.broker_info.all_risks_branch"
          label="All-Risks Branch *"
          variant="outlined"
          density="comfortable"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.broker_info.name"
          label="Broker Name *"
          variant="outlined"
          density="comfortable"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.broker_info.phone"
          label="Phone Number *"
          variant="outlined"
          density="comfortable"
          :rules="[rules.required, rules.phone]"
          placeholder="(555) 555-5555"
        />
      </v-col>

      <!-- BROKER DECLARATION -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Broker Declaration</h3>
      </v-col>

      <v-col cols="12" md="4">
        <v-text-field
          v-model="localFormData.broker_info.known_since_month"
          label="Known Applicant Since (Month)"
          variant="outlined"
          density="comfortable"
          type="number"
          min="1"
          max="12"
          placeholder="MM"
        />
      </v-col>

      <v-col cols="12" md="4">
        <v-text-field
          v-model="localFormData.broker_info.known_since_year"
          label="Known Applicant Since (Year)"
          variant="outlined"
          density="comfortable"
          type="number"
          placeholder="YYYY"
        />
      </v-col>

      <v-col cols="12" md="4">
        <v-radio-group
          v-model="localFormData.broker_info.new_to_office"
          label="New to Office?"
          inline
        >
          <v-radio label="Yes" value="Yes" />
          <v-radio label="No" value="No" />
        </v-radio-group>
      </v-col>

      <!-- CUSTOMER INFORMATION -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Customer Information</h3>
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.insured_info.arib_number"
          label="ARIB Number"
          variant="outlined"
          density="comfortable"
        />
      </v-col>

      <!-- NAME OF INSURED -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Named Insured</h3>
      </v-col>

      <v-col cols="12">
        <v-text-field
          v-model="localFormData.insured_info.name"
          label="Name of Insured *"
          variant="outlined"
          density="comfortable"
          :rules="[rules.required]"
          hint="From client record"
          persistent-hint
        />
      </v-col>

      <!-- POSTAL ADDRESS -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Postal Address</h3>
      </v-col>

      <v-col cols="12">
        <v-text-field
          v-model="localFormData.insured_info.mailing_address"
          label="Address *"
          variant="outlined"
          density="comfortable"
          :rules="[rules.required]"
          placeholder="Street address"
        />
      </v-col>

      <v-col cols="12" md="5">
        <v-text-field
          v-model="localFormData.insured_info.city"
          label="City *"
          variant="outlined"
          density="comfortable"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12" md="3">
        <v-select
          v-model="localFormData.insured_info.province"
          label="Province *"
          variant="outlined"
          density="comfortable"
          :items="provinces"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12" md="2">
        <v-text-field
          v-model="localFormData.insured_info.country"
          label="Country *"
          variant="outlined"
          density="comfortable"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12" md="2">
        <v-text-field
          v-model="localFormData.insured_info.postal_code"
          label="Postal Code *"
          variant="outlined"
          density="comfortable"
          :rules="[rules.required, rules.postalCode]"
          placeholder="A1A 1A1"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.insured_info.phone"
          label="Phone *"
          variant="outlined"
          density="comfortable"
          :rules="[rules.required, rules.phone]"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.insured_info.fax"
          label="Fax"
          variant="outlined"
          density="comfortable"
        />
      </v-col>

      <!-- VOLUNTARY CONSENT TO CHECK PERSONAL CREDIT SCORE -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Voluntary Consent to Check Personal Credit Score</h3>
      </v-col>

      <v-col cols="12">
        <v-card variant="tonal" color="info">
          <v-card-text class="text-body-2">
            Select insurers offer a premium discount (up to 25%) to financially responsible business owners based on their personal credit score. 
            The Insured authorizes the Insurer to perform a credit check on the Principal(s) of the business.
          </v-card-text>
        </v-card>
      </v-col>

      <v-col cols="12">
        <v-checkbox
          v-model="localFormData.insured_info.credit_score_consent"
          label="I authorize the insurer to check my personal credit score"
          density="comfortable"
        />
      </v-col>

      <!-- REQUIRED POLICY TERM -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Required Policy Term</h3>
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.policy_info.effective_date"
          label="Effective Date *"
          type="date"
          variant="outlined"
          density="comfortable"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.policy_info.expiry_date"
          label="Expiry Date *"
          type="date"
          variant="outlined"
          density="comfortable"
          :rules="[rules.required]"
          :min="localFormData.policy_info.effective_date"
        />
      </v-col>

      <!-- WEBSITE -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Website</h3>
      </v-col>

      <v-col cols="12" md="8">
        <v-text-field
          v-model="localFormData.insured_info.website"
          label="Website Address"
          variant="outlined"
          density="comfortable"
          placeholder="https://www.example.com"
        />
      </v-col>

      <v-col cols="12" md="4">
        <v-radio-group
          v-model="localFormData.broker_info.reviewed_website"
          label="Reviewed Website?"
          inline
        >
          <v-radio label="Yes" value="Yes" />
          <v-radio label="No" value="No" />
        </v-radio-group>
      </v-col>

      <v-col cols="12">
        <v-alert
          type="info"
          variant="tonal"
          density="compact"
          class="mt-4"
        >
          <template #prepend>
            <v-icon>mdi-information</v-icon>
          </template>
          Fields marked with * are required. Your progress is automatically saved every 30 seconds.
        </v-alert>
      </v-col>
    </v-row>
  </v-form>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'

const props = defineProps({
  modelValue: {
    type: Object,
    required: true
  },
  client: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['update:modelValue'])

// Local form data with defensive initialization
const localFormData = ref({
  broker_info: {
    date: new Date().toISOString().split('T')[0],
    all_risks_branch: '',
    name: 'Kevin Martel',
    phone: '',
    email: '',
    known_since_month: '',
    known_since_year: '',
    new_to_office: 'No',
    reviewed_website: 'No'
  },
  insured_info: {
    customer_number_in_sig: '',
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
    website: '',
    credit_score_consent: false
  },
  policy_info: {
    effective_date: '',
    expiry_date: ''
  }
})

// Merge with props.modelValue if it exists, preserving default structure
if (props.modelValue) {
  if (props.modelValue.broker_info) {
    localFormData.value.broker_info = { ...localFormData.value.broker_info, ...props.modelValue.broker_info }
  }
  if (props.modelValue.insured_info) {
    localFormData.value.insured_info = { ...localFormData.value.insured_info, ...props.modelValue.insured_info }
  }
  if (props.modelValue.policy_info) {
    localFormData.value.policy_info = { ...localFormData.value.policy_info, ...props.modelValue.policy_info }
  }
}

// Form reference
const form = ref(null)

// Canadian provinces
const provinces = [
  'AB', 'BC', 'MB', 'NB', 'NL', 'NS', 'NT', 'NU', 'ON', 'PE', 'QC', 'SK', 'YT'
]

// Business types
const businessTypes = [
  'Sole Proprietorship',
  'Partnership',
  'Corporation',
  'Limited Liability Company (LLC)',
  'Non-Profit Organization'
]

// Validation rules
const rules = {
  required: (v) => !!v || 'This field is required',
  email: (v) => !v || /.+@.+\..+/.test(v) || 'Invalid email address',
  phone: (v) => !v || /^[\d\s\-\(\)]+$/.test(v) || 'Invalid phone number',
  postalCode: (v) => !v || /^[A-Z]\d[A-Z]\s?\d[A-Z]\d$/i.test(v) || 'Invalid postal code (e.g., A1A 1A1)',
  url: (v) => !v || /^https?:\/\/.+/.test(v) || 'Invalid URL',
  positiveNumber: (v) => v >= 0 || 'Must be a positive number'
}

// Pre-fill data from client
const prefillFromClient = () => {
  // Pre-fill broker info
  if (!localFormData.value.broker_info) {
    localFormData.value.broker_info = {}
  }
  if (!localFormData.value.broker_info.name) {
    localFormData.value.broker_info.name = 'Kevin Martel'
  }
  if (!localFormData.value.broker_info.date) {
    localFormData.value.broker_info.date = new Date().toISOString().split('T')[0]
  }
  if (!localFormData.value.broker_info.new_to_office) {
    localFormData.value.broker_info.new_to_office = 'No'
  }
  if (!localFormData.value.broker_info.reviewed_website) {
    localFormData.value.broker_info.reviewed_website = 'No'
  }

  // Pre-fill insured info from client
  if (!localFormData.value.insured_info) {
    localFormData.value.insured_info = {}
  }
  if (props.client) {
    localFormData.value.insured_info.name = props.client.company_name || props.client.name || props.client.customer_name || ''
    localFormData.value.insured_info.mailing_address = props.client.address || props.client.address1 || ''
    localFormData.value.insured_info.city = props.client.city || ''
    localFormData.value.insured_info.province = props.client.province || 'ON'
    localFormData.value.insured_info.postal_code = props.client.postal_code || ''
    localFormData.value.insured_info.phone = props.client.phone || ''
    localFormData.value.insured_info.email = props.client.email || ''
  }
  
  // Set default country
  if (!localFormData.value.insured_info.country) {
    localFormData.value.insured_info.country = 'Canada'
  }
  
  // Set default credit score consent
  if (localFormData.value.insured_info.credit_score_consent === undefined) {
    localFormData.value.insured_info.credit_score_consent = false
  }

  // Set default policy dates if not set
  if (!localFormData.value.policy_info) {
    localFormData.value.policy_info = {}
  }
  if (!localFormData.value.policy_info.effective_date) {
    const today = new Date().toISOString().split('T')[0]
    localFormData.value.policy_info.effective_date = today
    
    // Default expiry to 1 year from now
    const nextYear = new Date()
    nextYear.setFullYear(nextYear.getFullYear() + 1)
    localFormData.value.policy_info.expiry_date = nextYear.toISOString().split('T')[0]
  }
}

let isUpdatingFromParent = false

// Watch for changes and emit
watch(
  () => localFormData.value,
  (newValue) => {
    if (!isUpdatingFromParent) {
      emit('update:modelValue', newValue)
    }
  },
  { deep: true }
)

// Watch for external changes - only update when values actually change
watch(
  () => props.modelValue,
  (newValue) => {
    if (newValue && !isUpdatingFromParent) {
      isUpdatingFromParent = true
      
      // Only update if the values are different to prevent infinite loops
      if (JSON.stringify(newValue) !== JSON.stringify(localFormData.value)) {
        // Deep merge to preserve default structure
        if (newValue.broker_info) {
          Object.assign(localFormData.value.broker_info, newValue.broker_info)
        }
        if (newValue.insured_info) {
          Object.assign(localFormData.value.insured_info, newValue.insured_info)
        }
        if (newValue.policy_info) {
          Object.assign(localFormData.value.policy_info, newValue.policy_info)
        }
      }
      
      setTimeout(() => {
        isUpdatingFromParent = false
      }, 0)
    }
  },
  { deep: true }
)

// Watch for client prop changes and re-prefill
watch(
  () => props.client,
  (newClient) => {
    if (newClient) {
      prefillFromClient()
    }
  },
  { immediate: true }
)

// Lifecycle
onMounted(() => {
  prefillFromClient()
})
</script>

<style scoped>
.v-text-field--readonly {
  opacity: 0.8;
}
</style>

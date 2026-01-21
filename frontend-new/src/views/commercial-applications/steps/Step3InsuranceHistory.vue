<template>
  <v-form ref="form">
    <v-row>
      <!-- INSURANCE HISTORY -->
      <v-col cols="12">
        <h3 class="text-h5 mb-4">Insurance History</h3>
      </v-col>

      <!-- POLICY DETAILS (Single Row) -->
      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-title class="bg-primary-lighten-5">
            Current or Most Recent Policy Details
          </v-card-title>
          <v-card-text>
            <v-data-table
              :headers="policyHeaders"
              :items="[localFormData.insurance_history.policy]"
              class="elevation-0"
              density="comfortable"
              hide-default-footer
            >
              <template v-slot:item.policy_type="{ item }">
                <v-text-field
                  v-model="item.policy_type"
                  variant="plain"
                  density="compact"
                  hide-details
                  placeholder="e.g., CGL, Property"
                />
              </template>
              <template v-slot:item.broker="{ item }">
                <v-text-field
                  v-model="item.broker"
                  variant="plain"
                  density="compact"
                  hide-details
                />
              </template>
              <template v-slot:item.insurer="{ item }">
                <v-text-field
                  v-model="item.insurer"
                  variant="plain"
                  density="compact"
                  hide-details
                />
              </template>
              <template v-slot:item.expiry_date="{ item }">
                <v-text-field
                  v-model="item.expiry_date"
                  variant="plain"
                  density="compact"
                  hide-details
                  type="date"
                />
              </template>
              <template v-slot:item.expiring_premium="{ item }">
                <v-text-field
                  v-model.number="item.expiring_premium"
                  variant="plain"
                  density="compact"
                  hide-details
                  prefix="$"
                  type="number"
                  min="0"
                />
              </template>
              <template v-slot:item.target_premium="{ item }">
                <v-text-field
                  v-model.number="item.target_premium"
                  variant="plain"
                  density="compact"
                  hide-details
                  prefix="$"
                  type="number"
                  min="0"
                />
              </template>
              <template v-slot:item.renewal_offered="{ item }">
                <v-select
                  v-model="item.renewal_offered"
                  :items="['Yes', 'No', 'N/A']"
                  variant="plain"
                  density="compact"
                  hide-details
                />
              </template>
            </v-data-table>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- INSURANCE STATUS OPTIONS -->
      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="6">
                <v-checkbox
                  v-model="localFormData.insurance_history.is_new_venture"
                  label="N/A – New Venture"
                  hide-details
                />
              </v-col>
              <v-col cols="12" md="6">
                <v-checkbox
                  v-model="localFormData.insurance_history.currently_without_insurance"
                  label="Insured Is Currently Without Insurance"
                  hide-details
                />
              </v-col>
              <v-col cols="12" md="6">
                <v-checkbox
                  v-model="localFormData.insurance_history.has_other_explanation"
                  label="Other Explanation"
                  hide-details
                />
              </v-col>
              <v-col cols="12" md="6" v-if="localFormData.insurance_history.has_other_explanation">
                <v-textarea
                  v-model="localFormData.insurance_history.other_explanation"
                  label="Please explain"
                  variant="outlined"
                  rows="2"
                  hide-details
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- INSURANCE CANCELLATION -->
      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12">
                <v-radio-group
                  v-model="localFormData.insurance_history.insurance_cancelled"
                  inline
                  hide-details
                >
                  <template v-slot:label>
                    <span class="text-body-1">
                      Has any insurer cancelled, declined or refused to renew commercial insurance to the Insured within the past 5 years?
                    </span>
                  </template>
                  <v-radio label="Yes" value="Yes"></v-radio>
                  <v-radio label="No" value="No"></v-radio>
                </v-radio-group>
              </v-col>
              <v-col cols="12" v-if="localFormData.insurance_history.insurance_cancelled === 'Yes'">
                <v-textarea
                  v-model="localFormData.insurance_history.insurance_cancelled_explanation"
                  label="If yes, please explain"
                  variant="outlined"
                  rows="3"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- LIST OF OTHER POLICIES (3 Rows) -->
      <v-col cols="12">
        <v-card variant="outlined" class="mt-4">
          <v-card-title class="bg-primary-lighten-5">
            List of Other Policies
          </v-card-title>
          <v-card-text>
            <v-data-table
              :headers="otherPoliciesHeaders"
              :items="localFormData.insurance_history.other_policies"
              class="elevation-0"
              density="comfortable"
              hide-default-footer
            >
              <template v-slot:item.coverage_type="{ item }">
                <v-text-field
                  v-model="item.coverage_type"
                  variant="plain"
                  density="compact"
                  hide-details
                  placeholder="e.g., Auto, Cyber"
                />
              </template>
              <template v-slot:item.insurer="{ item }">
                <v-text-field
                  v-model="item.insurer"
                  variant="plain"
                  density="compact"
                  hide-details
                />
              </template>
              <template v-slot:item.policy_number="{ item }">
                <v-text-field
                  v-model="item.policy_number"
                  variant="plain"
                  density="compact"
                  hide-details
                />
              </template>
              <template v-slot:item.expiry_date="{ item }">
                <v-text-field
                  v-model="item.expiry_date"
                  variant="plain"
                  density="compact"
                  hide-details
                  type="date"
                />
              </template>
            </v-data-table>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- CLAIMS HISTORY (6 Rows) -->
      <v-col cols="12">
        <v-card variant="outlined" class="mt-4">
          <v-card-title class="bg-primary-lighten-5">
            Claims History (Last 5 Years)
          </v-card-title>
          <v-card-text>
            <v-data-table
              :headers="claimsHeaders"
              :items="localFormData.insurance_history.claims"
              class="elevation-0"
              density="comfortable"
              hide-default-footer
            >
              <template v-slot:item.date="{ item }">
                <v-text-field
                  v-model="item.date"
                  variant="plain"
                  density="compact"
                  hide-details
                  type="date"
                />
              </template>
              <template v-slot:item.type="{ item }">
                <v-text-field
                  v-model="item.type"
                  variant="plain"
                  density="compact"
                  hide-details
                  placeholder="e.g., Property, Liability"
                />
              </template>
              <template v-slot:item.description="{ item }">
                <v-text-field
                  v-model="item.description"
                  variant="plain"
                  density="compact"
                  hide-details
                />
              </template>
              <template v-slot:item.amount_paid="{ item }">
                <v-text-field
                  v-model.number="item.amount_paid"
                  variant="plain"
                  density="compact"
                  hide-details
                  prefix="$"
                  type="number"
                  min="0"
                />
              </template>
              <template v-slot:item.status="{ item }">
                <v-select
                  v-model="item.status"
                  :items="['Open', 'Closed', 'Pending']"
                  variant="plain"
                  density="compact"
                  hide-details
                />
              </template>
            </v-data-table>
          </v-card-text>
        </v-card>
      </v-col>
    </v-row>
  </v-form>
</template>

<script setup>
import { ref, watch } from 'vue'

const props = defineProps({
  modelValue: {
    type: Object,
    required: true
  }
})

const emit = defineEmits(['update:modelValue'])

const form = ref(null)

const localFormData = ref({
  broker_info: {},
  insured_info: {},
  policy_info: {},
  operations: {},
  employees: {},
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
  }
})

let isUpdatingFromParent = false

// Initialize from parent
watch(() => props.modelValue, (newVal) => {
  isUpdatingFromParent = true
  if (newVal) {
    // Copy the entire formData object
    localFormData.value = {
      ...localFormData.value,
      ...newVal,
      insurance_history: {
        ...localFormData.value.insurance_history,
        ...(newVal.insurance_history || {})
      }
    }
    
    // Ensure arrays have correct number of items
    if (!localFormData.value.insurance_history.other_policies || localFormData.value.insurance_history.other_policies.length === 0) {
      localFormData.value.insurance_history.other_policies = [
        { coverage_type: '', insurer: '', policy_number: '', expiry_date: '' },
        { coverage_type: '', insurer: '', policy_number: '', expiry_date: '' },
        { coverage_type: '', insurer: '', policy_number: '', expiry_date: '' }
      ]
    }
    
    if (!localFormData.value.insurance_history.claims || localFormData.value.insurance_history.claims.length === 0) {
      localFormData.value.insurance_history.claims = [
        { date: '', type: '', description: '', amount_paid: null, status: 'Closed' },
        { date: '', type: '', description: '', amount_paid: null, status: 'Closed' },
        { date: '', type: '', description: '', amount_paid: null, status: 'Closed' },
        { date: '', type: '', description: '', amount_paid: null, status: 'Closed' },
        { date: '', type: '', description: '', amount_paid: null, status: 'Closed' },
        { date: '', type: '', description: '', amount_paid: null, status: 'Closed' }
      ]
    }
  }
  setTimeout(() => {
    isUpdatingFromParent = false
  }, 0)
}, { immediate: true, deep: true })

// Emit changes to parent
watch(localFormData, (newVal) => {
  if (!isUpdatingFromParent) {
    emit('update:modelValue', newVal)
  }
}, { deep: true })

const policyHeaders = [
  { title: 'Policy Type', key: 'policy_type', sortable: false },
  { title: 'Broker', key: 'broker', sortable: false },
  { title: 'Insurer', key: 'insurer', sortable: false },
  { title: 'Expiry Date', key: 'expiry_date', sortable: false },
  { title: 'Expiring Premium', key: 'expiring_premium', sortable: false },
  { title: 'Target Premium', key: 'target_premium', sortable: false },
  { title: 'Renewal Offered?', key: 'renewal_offered', sortable: false }
]

const otherPoliciesHeaders = [
  { title: 'Coverage Type', key: 'coverage_type', sortable: false },
  { title: 'Insurer', key: 'insurer', sortable: false },
  { title: 'Policy Number', key: 'policy_number', sortable: false },
  { title: 'Expiry Date', key: 'expiry_date', sortable: false }
]

const claimsHeaders = [
  { title: 'Date', key: 'date', sortable: false },
  { title: 'Type', key: 'type', sortable: false },
  { title: 'Description', key: 'description', sortable: false },
  { title: 'Amount Paid', key: 'amount_paid', sortable: false },
  { title: 'Status', key: 'status', sortable: false }
]

async function validate() {
  const { valid } = await form.value.validate()
  return valid
}

defineExpose({
  validate
})
</script>

<style scoped>
.bg-primary-lighten-5 {
  background-color: rgba(var(--v-theme-primary), 0.05);
}
</style>

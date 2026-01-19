<template>
  <v-form ref="form">
    <v-row>
      <v-col cols="12">
        <h3 class="text-h6 mb-4">Employee Information</h3>
      </v-col>

      <!-- Employee Counts -->
      <v-col cols="12" md="4">
        <v-text-field
          v-model.number="localFormData.employees.full_time"
          label="Full-Time Employees"
          type="number"
          variant="outlined"
          density="comfortable"
          min="0"
          :rules="[rules.nonNegative]"
        />
      </v-col>

      <v-col cols="12" md="4">
        <v-text-field
          v-model.number="localFormData.employees.part_time"
          label="Part-Time Employees"
          type="number"
          variant="outlined"
          density="comfortable"
          min="0"
          :rules="[rules.nonNegative]"
        />
      </v-col>

      <v-col cols="12" md="4">
        <v-text-field
          v-model.number="localFormData.employees.seasonal"
          label="Seasonal Employees"
          type="number"
          variant="outlined"
          density="comfortable"
          min="0"
          :rules="[rules.nonNegative]"
        />
      </v-col>

      <v-col cols="12">
        <v-alert type="info" variant="tonal" density="compact">
          <strong>Total Employees: {{ totalEmployees }}</strong>
        </v-alert>
      </v-col>

      <!-- Payroll Breakdown -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Annual Payroll Breakdown</h3>
        <p class="text-caption text-grey mb-4">
          Provide estimated annual gross payroll by job classification
        </p>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <div v-if="localFormData.employees.payroll_breakdown.length === 0" class="text-center py-4 text-grey">
              No payroll entries. Click "Add Payroll Entry" to begin.
            </div>
            <v-row v-for="(payroll, index) in localFormData.employees.payroll_breakdown" :key="index" class="mb-3 pa-2 border rounded">
              <v-col cols="12" class="d-flex justify-space-between align-center pb-0">
                <h4 class="text-subtitle-2">Entry #{{ index + 1 }}</h4>
                <v-btn
                  icon
                  size="x-small"
                  variant="text"
                  color="error"
                  @click="removePayrollEntry(index)"
                >
                  <v-icon>mdi-close</v-icon>
                </v-btn>
              </v-col>
              <v-col cols="12" md="5">
                <v-text-field
                  v-model="payroll.classification"
                  label="Job Classification/Trade *"
                  variant="outlined"
                  density="compact"
                  placeholder="e.g., General Carpentry, Electrician"
                />
              </v-col>
              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="payroll.num_employees"
                  label="# of Employees"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="payroll.annual_payroll"
                  label="Annual Payroll"
                  type="number"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  min="0"
                />
              </v-col>
              <v-col cols="12">
                <v-textarea
                  v-model="payroll.duties"
                  label="Duties Description"
                  variant="outlined"
                  density="compact"
                  rows="2"
                  placeholder="Brief description of job duties"
                />
              </v-col>
            </v-row>
            <v-btn
              variant="outlined"
              color="primary"
              size="small"
              @click="addPayrollEntry"
              class="mt-2"
            >
              <v-icon start>mdi-plus</v-icon>
              Add Payroll Entry
            </v-btn>
            <div class="mt-4 pa-3 bg-grey-lighten-4 rounded">
              <v-row>
                <v-col cols="6">
                  <div class="text-caption text-grey">Total Employees (from payroll):</div>
                  <div class="text-h6">{{ totalPayrollEmployees }}</div>
                </v-col>
                <v-col cols="6">
                  <div class="text-caption text-grey">Total Annual Payroll:</div>
                  <div class="text-h6">${{ totalPayroll.toLocaleString() }}</div>
                </v-col>
              </v-row>
            </div>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- Independent Contractors -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Independent Contractors/Subcontractors</h3>
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model.number="localFormData.employees.num_contractors"
          label="Number of Independent Contractors Used"
          type="number"
          variant="outlined"
          density="comfortable"
          min="0"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model.number="localFormData.employees.contractor_costs"
          label="Annual Contractor Costs"
          type="number"
          variant="outlined"
          density="comfortable"
          prefix="$"
          min="0"
          hint="Total paid to contractors/subcontractors annually"
          persistent-hint
        />
      </v-col>

      <!-- WSIB/Workers Compensation -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Workers Compensation (WSIB)</h3>
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.employees.wsib_account_number"
          label="WSIB Account Number"
          variant="outlined"
          density="comfortable"
          placeholder="12345678-9"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-select
          v-model="localFormData.employees.wsib_clearance_status"
          label="WSIB Clearance Status"
          variant="outlined"
          density="comfortable"
          :items="clearanceStatuses"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.employees.wsib_clearance_date"
          label="Last Clearance Certificate Date"
          type="date"
          variant="outlined"
          density="comfortable"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model.number="localFormData.employees.wsib_rate"
          label="WSIB Rate Class (if known)"
          variant="outlined"
          density="comfortable"
          placeholder="e.g., 30501"
        />
      </v-col>

      <!-- Claims History -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Workers Compensation Claims History</h3>
        <p class="text-caption text-grey mb-4">
          List any workers compensation claims in the past 5 years
        </p>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <div v-if="localFormData.employees.workers_comp_claims.length === 0" class="text-center py-4 text-grey">
              No claims reported. Click "Add Claim" if applicable.
            </div>
            <v-row v-for="(claim, index) in localFormData.employees.workers_comp_claims" :key="index" class="mb-4 pa-2 border rounded">
              <v-col cols="12" class="d-flex justify-space-between align-center pb-0">
                <h4 class="text-subtitle-2">Claim #{{ index + 1 }}</h4>
                <v-btn
                  icon
                  size="x-small"
                  variant="text"
                  color="error"
                  @click="removeClaim(index)"
                >
                  <v-icon>mdi-close</v-icon>
                </v-btn>
              </v-col>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model="claim.date"
                  label="Date of Injury"
                  type="date"
                  variant="outlined"
                  density="compact"
                />
              </v-col>
              <v-col cols="12" md="6">
                <v-select
                  v-model="claim.type"
                  label="Type of Injury"
                  variant="outlined"
                  density="compact"
                  :items="injuryTypes"
                />
              </v-col>
              <v-col cols="12">
                <v-textarea
                  v-model="claim.description"
                  label="Description"
                  variant="outlined"
                  density="compact"
                  rows="2"
                  placeholder="Brief description of the injury/incident"
                />
              </v-col>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="claim.amount_paid"
                  label="Amount Paid"
                  type="number"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="claim.days_lost"
                  label="Days Lost"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="0"
                  suffix="days"
                />
              </v-col>
            </v-row>
            <v-btn
              variant="outlined"
              color="primary"
              size="small"
              @click="addClaim"
              class="mt-2"
            >
              <v-icon start>mdi-plus</v-icon>
              Add Claim
            </v-btn>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- Safety Program -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Safety & Training</h3>
      </v-col>

      <v-col cols="12">
        <v-checkbox
          v-model="localFormData.employees.has_safety_program"
          label="Do you have a written safety program?"
          density="comfortable"
        />
      </v-col>

      <v-col cols="12" v-if="localFormData.employees.has_safety_program">
        <v-textarea
          v-model="localFormData.employees.safety_program_description"
          label="Safety Program Description"
          variant="outlined"
          rows="3"
          placeholder="Describe your safety program, training procedures, and protocols..."
        />
      </v-col>

      <v-col cols="12">
        <v-checkbox
          v-model="localFormData.employees.provides_safety_training"
          label="Do you provide regular safety training to employees?"
          density="comfortable"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.employees.safety_officer_name"
          label="Safety Officer/Coordinator Name"
          variant="outlined"
          density="comfortable"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.employees.last_safety_audit_date"
          label="Last Safety Audit Date"
          type="date"
          variant="outlined"
          density="comfortable"
        />
      </v-col>
    </v-row>
  </v-form>
</template>

<script setup>
import { ref, watch, computed, onMounted } from 'vue'

const props = defineProps({
  modelValue: {
    type: Object,
    required: true
  }
})

const emit = defineEmits(['update:modelValue'])

const localFormData = ref(props.modelValue)
const form = ref(null)

const clearanceStatuses = [
  'Current/Good Standing',
  'Pending',
  'Not Applicable',
  'Other'
]

const injuryTypes = [
  'Slip/Trip/Fall',
  'Strain/Sprain',
  'Cut/Laceration',
  'Burn',
  'Fracture',
  'Back Injury',
  'Repetitive Strain',
  'Other'
]

const rules = {
  nonNegative: (v) => v >= 0 || 'Must be 0 or greater'
}

const totalEmployees = computed(() => {
  const fullTime = Number(localFormData.value.employees?.full_time) || 0
  const partTime = Number(localFormData.value.employees?.part_time) || 0
  const seasonal = Number(localFormData.value.employees?.seasonal) || 0
  return fullTime + partTime + seasonal
})

const totalPayrollEmployees = computed(() => {
  if (!localFormData.value.employees?.payroll_breakdown) return 0
  return localFormData.value.employees.payroll_breakdown.reduce((sum, item) => {
    return sum + (Number(item.num_employees) || 0)
  }, 0)
})

const totalPayroll = computed(() => {
  if (!localFormData.value.employees?.payroll_breakdown) return 0
  return localFormData.value.employees.payroll_breakdown.reduce((sum, item) => {
    return sum + (Number(item.annual_payroll) || 0)
  }, 0)
})

const initializeEmployees = () => {
  if (!localFormData.value.employees) {
    localFormData.value.employees = {}
  }
  if (!localFormData.value.employees.payroll_breakdown) {
    localFormData.value.employees.payroll_breakdown = []
  }
  if (!localFormData.value.employees.workers_comp_claims) {
    localFormData.value.employees.workers_comp_claims = []
  }
  
  // Set defaults
  if (localFormData.value.employees.full_time === undefined) {
    localFormData.value.employees.full_time = 0
  }
  if (localFormData.value.employees.part_time === undefined) {
    localFormData.value.employees.part_time = 0
  }
  if (localFormData.value.employees.seasonal === undefined) {
    localFormData.value.employees.seasonal = 0
  }
}

const addPayrollEntry = () => {
  localFormData.value.employees.payroll_breakdown.push({
    classification: '',
    num_employees: 0,
    annual_payroll: 0,
    duties: ''
  })
}

const removePayrollEntry = (index) => {
  localFormData.value.employees.payroll_breakdown.splice(index, 1)
}

const addClaim = () => {
  localFormData.value.employees.workers_comp_claims.push({
    date: '',
    type: '',
    description: '',
    amount_paid: 0,
    days_lost: 0
  })
}

const removeClaim = (index) => {
  localFormData.value.employees.workers_comp_claims.splice(index, 1)
}

watch(
  () => localFormData.value,
  (newValue) => {
    emit('update:modelValue', newValue)
  },
  { deep: true }
)

watch(
  () => props.modelValue,
  (newValue) => {
    localFormData.value = newValue
  },
  { deep: true }
)

onMounted(() => {
  initializeEmployees()
})
</script>

<style scoped>
.border {
  border: 1px solid rgba(0, 0, 0, 0.12);
}
</style>

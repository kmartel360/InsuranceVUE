<template>
  <v-form ref="form">
    <v-row>
      <!-- OPERATIONS & REVENUE -->
      <v-col cols="12">
        <h3 class="text-h5 mb-4">Operations & Revenue</h3>
      </v-col>

      <!-- Revenue Breakdown Table -->
      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-title class="bg-primary-lighten-5">
            Breakdown of Operations Performed by the Insured
          </v-card-title>
          <v-card-text>
            <v-data-table
              :headers="revenueHeaders"
              :items="localFormData.operations.revenue_breakdown"
              class="elevation-0"
              density="comfortable"
            >
              <template v-slot:item.operation="{ item }">
                <v-text-field
                  v-model="item.operation"
                  variant="plain"
                  density="compact"
                  hide-details
                  placeholder="e.g., Carpentry, Electrical, Plumbing"
                />
              </template>
              <template v-slot:item.revenue="{ item }">
                <v-text-field
                  v-model.number="item.revenue"
                  variant="plain"
                  density="compact"
                  hide-details
                  prefix="$"
                  type="number"
                  min="0"
                />
              </template>
              <template v-slot:item.actions="{ index }">
                <v-btn
                  icon="mdi-delete"
                  size="small"
                  variant="text"
                  color="error"
                  @click="removeRevenueItem(index)"
                />
              </template>
              <template v-slot:bottom>
                <div class="pa-4">
                  <v-btn
                    variant="outlined"
                    color="primary"
                    @click="addRevenueItem"
                    prepend-icon="mdi-plus"
                  >
                    Add Row
                  </v-btn>
                  <div class="mt-3 text-h6">
                    Total Annual Gross Revenue: ${{ totalRevenue.toLocaleString() }}
                  </div>
                </div>
              </template>
            </v-data-table>

            <v-row class="mt-4">
              <v-col cols="12">
                <v-radio-group
                  v-model="localFormData.operations.has_other_business_operations"
                  inline
                  hide-details
                >
                  <template #label>
                    <span class="text-body-2">Are there any other business operations or property ownership under the insured name listed above?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>
              <v-col cols="12" v-if="localFormData.operations.has_other_business_operations === 'Yes'">
                <v-textarea
                  v-model="localFormData.operations.other_business_details"
                  label="If yes, provide details"
                  variant="outlined"
                  rows="2"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- WORK SUB-CONTRACTED TO OTHERS -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Work Sub-Contracted to Others</h3>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12">
                <v-radio-group
                  v-model="localFormData.operations.subcontractors_hired"
                  inline
                >
                  <template #label>
                    <span class="text-body-2 font-weight-medium">Are sub-contractors hired by the Insured?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <template v-if="localFormData.operations.subcontractors_hired === 'Yes'">
                <v-col cols="12">
                  <v-text-field
                    v-model="localFormData.operations.percentage_subcontracted"
                    label="% of work sub-contracted"
                    variant="outlined"
                    suffix="%"
                    type="number"
                    min="0"
                    max="100"
                  />
                </v-col>

                <v-col cols="12">
                  <v-radio-group
                    v-model="localFormData.operations.subcontractor_insurance_required"
                    inline
                  >
                    <template #label>
                      <span class="text-body-2">Are sub-contractors required to provide proof of liability insurance coverage to the Insured?</span>
                    </template>
                    <v-radio label="Yes" value="Yes" />
                    <v-radio label="No" value="No" />
                  </v-radio-group>
                </v-col>

                <v-col cols="12" v-if="localFormData.operations.subcontractor_insurance_required === 'Yes'">
                  <v-text-field
                    v-model="localFormData.operations.subcontractor_minimum_limit"
                    label="If yes, for what minimum limit?"
                    variant="outlined"
                    prefix="$"
                    type="number"
                    min="0"
                  />
                </v-col>

                <v-col cols="12">
                  <v-textarea
                    v-model="localFormData.operations.subcontractor_work_type"
                    label="Type of work performed by sub-contractors?"
                    variant="outlined"
                    rows="2"
                  />
                </v-col>
              </template>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- EXPERIENCE -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Experience</h3>
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.operations.years_in_business_under_current_name"
          label="How long has the Insured been in business under the insured name listed above? *"
          variant="outlined"
          placeholder="e.g., 5 years, 18 months"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model="localFormData.operations.years_experience_in_operations"
          label="How many years of experience in the type of operations undertaken does the Insured have? *"
          variant="outlined"
          type="number"
          min="0"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12">
        <v-radio-group
          v-model="localFormData.operations.operated_under_different_name"
          inline
        >
          <template #label>
            <span class="text-body-2">Has the Insured ever operated under a different name?</span>
          </template>
          <v-radio label="Yes" value="Yes" />
          <v-radio label="No" value="No" />
        </v-radio-group>
      </v-col>

      <v-col cols="12" v-if="localFormData.operations.operated_under_different_name === 'Yes'">
        <v-textarea
          v-model="localFormData.operations.previous_business_names"
          label="If yes, provide details"
          variant="outlined"
          rows="2"
        />
      </v-col>

      <!-- EMPLOYEES -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Employees</h3>
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model.number="localFormData.employees.full_time"
          label="Full Time"
          variant="outlined"
          type="number"
          min="0"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-text-field
          v-model.number="localFormData.employees.part_time"
          label="Part Time"
          variant="outlined"
          type="number"
          min="0"
        />
      </v-col>
    </v-row>
  </v-form>
</template>

<script setup>
import { ref, watch, computed } from 'vue'

const props = defineProps({
  modelValue: {
    type: Object,
    required: true
  }
})

const emit = defineEmits(['update:modelValue'])

const form = ref(null)

// Store the full formData object, not just operations
const localFormData = ref({
  broker_info: {},
  insured_info: {},
  policy_info: {},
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
      operations: {
        ...localFormData.value.operations,
        ...(newVal.operations || {})
      }
    }
    // Initialize revenue_breakdown with 6 default rows if empty
    if (!localFormData.value.operations.revenue_breakdown || localFormData.value.operations.revenue_breakdown.length === 0) {
      localFormData.value.operations.revenue_breakdown = [
        { operation: '', revenue: 0 },
        { operation: '', revenue: 0 },
        { operation: '', revenue: 0 },
        { operation: '', revenue: 0 },
        { operation: '', revenue: 0 },
        { operation: '', revenue: 0 }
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

const revenueHeaders = [
  { title: 'Operation', key: 'operation', sortable: false },
  { title: 'Estimated Annual Revenue', key: 'revenue', sortable: false },
  { title: 'Actions', key: 'actions', sortable: false, width: 100 }
]

const totalRevenue = computed(() => {
  return localFormData.value.operations.revenue_breakdown.reduce((sum, item) => {
    return sum + (parseFloat(item.revenue) || 0)
  }, 0)
})

const rules = {
  required: (v) => !!v || 'This field is required'
}

function addRevenueItem() {
  localFormData.value.operations.revenue_breakdown.push({
    operation: '',
    revenue: 0
  })
}

function removeRevenueItem(index) {
  if (localFormData.value.operations.revenue_breakdown.length > 1) {
    localFormData.value.operations.revenue_breakdown.splice(index, 1)
  }
}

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

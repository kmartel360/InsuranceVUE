<template>
  <v-form ref="form">
    <v-row>
      <!-- Design Exposure Section -->
      <v-col cols="12">
        <h3 class="text-h6 mb-4">Design Exposure</h3>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-radio-group
              v-model="localFormData.design_exposure.provides_design_services"
              inline
            >
              <template #label>
                <div class="font-weight-medium mb-2">
                  Does the insured provide any design services? *
                </div>
              </template>
              <v-radio label="Yes" value="Yes" />
              <v-radio label="No" value="No" />
            </v-radio-group>

            <div v-if="localFormData.design_exposure.provides_design_services === 'Yes'" class="mt-4">
              <v-row>
                <v-col cols="12" md="6">
                  <v-select
                    v-model="localFormData.design_exposure.design_type"
                    label="Type of Design *"
                    variant="outlined"
                    density="comfortable"
                    :items="['Stamped by Professional Engineer', 'Unstamped/Shop Drawings', 'Build to Architect Plans', 'Custom Design']"
                    :rules="[rules.required]"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-select
                    v-model="localFormData.design_exposure.who_prepares"
                    label="Who Prepares Designs? *"
                    variant="outlined"
                    density="comfortable"
                    :items="['Licensed Engineer', 'In-house Designer', 'Architect', 'Other Professional']"
                    :rules="[rules.required]"
                  />
                </v-col>

                <v-col cols="12">
                  <v-textarea
                    v-model="localFormData.design_exposure.design_description"
                    label="Describe Design Services Provided *"
                    variant="outlined"
                    rows="3"
                    :rules="[rules.required]"
                    placeholder="Detail the scope and nature of design services..."
                  />
                </v-col>

                <v-col cols="12">
                  <v-radio-group
                    v-model="localFormData.design_exposure.has_professional_liability"
                    inline
                  >
                    <template #label>
                      <div class="font-weight-medium mb-2">
                        Professional Liability Insurance in Place? *
                      </div>
                    </template>
                    <v-radio label="Yes" value="Yes" />
                    <v-radio label="No" value="No" />
                  </v-radio-group>
                </v-col>

                <v-col cols="12" md="6" v-if="localFormData.design_exposure.has_professional_liability === 'Yes'">
                  <v-text-field
                    v-model="localFormData.design_exposure.professional_liability_limit"
                    label="Professional Liability Limit *"
                    variant="outlined"
                    density="comfortable"
                    :rules="[rules.required]"
                    placeholder="e.g., $2,000,000"
                  />
                </v-col>

                <v-col cols="12" md="6" v-if="localFormData.design_exposure.has_professional_liability === 'Yes'">
                  <v-text-field
                    v-model="localFormData.design_exposure.professional_liability_carrier"
                    label="Professional Liability Carrier"
                    variant="outlined"
                    density="comfortable"
                    placeholder="Insurance company name"
                  />
                </v-col>
              </v-row>
            </div>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- XCU Exposure Section -->
      <v-col cols="12">
        <v-divider class="my-6" />
        <h3 class="text-h6 mb-4">XCU Exposure (Explosion, Collapse, Underground)</h3>
      </v-col>

      <!-- Explosion -->
      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-title class="text-subtitle-1 bg-grey-lighten-4">Explosion Exposure</v-card-title>
          <v-card-text>
            <v-radio-group
              v-model="localFormData.xcu_exposure.explosion.has_exposure"
              inline
            >
              <template #label>
                <div class="font-weight-medium mb-2">
                  Any operations involving explosion hazards?
                </div>
              </template>
              <v-radio label="Yes" value="Yes" />
              <v-radio label="No" value="No" />
            </v-radio-group>

            <v-textarea
              v-if="localFormData.xcu_exposure.explosion.has_exposure === 'Yes'"
              v-model="localFormData.xcu_exposure.explosion.details"
              label="Provide Details *"
              variant="outlined"
              rows="2"
              :rules="[rules.required]"
              placeholder="Describe nature of explosion exposure, frequency, safety measures..."
              class="mt-2"
            />
          </v-card-text>
        </v-card>
      </v-col>

      <!-- Collapse -->
      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-title class="text-subtitle-1 bg-grey-lighten-4">Collapse Exposure</v-card-title>
          <v-card-text>
            <v-radio-group
              v-model="localFormData.xcu_exposure.collapse.has_exposure"
              inline
            >
              <template #label>
                <div class="font-weight-medium mb-2">
                  Any operations with structural collapse hazards?
                </div>
              </template>
              <v-radio label="Yes" value="Yes" />
              <v-radio label="No" value="No" />
            </v-radio-group>

            <v-textarea
              v-if="localFormData.xcu_exposure.collapse.has_exposure === 'Yes'"
              v-model="localFormData.xcu_exposure.collapse.details"
              label="Provide Details *"
              variant="outlined"
              rows="2"
              :rules="[rules.required]"
              placeholder="Describe nature of collapse exposure, engineering controls, monitoring..."
              class="mt-2"
            />
          </v-card-text>
        </v-card>
      </v-col>

      <!-- Underground -->
      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-title class="text-subtitle-1 bg-grey-lighten-4">Underground Exposure</v-card-title>
          <v-card-text>
            <v-radio-group
              v-model="localFormData.xcu_exposure.underground.has_exposure"
              inline
            >
              <template #label>
                <div class="font-weight-medium mb-2">
                  Any underground operations or excavation work?
                </div>
              </template>
              <v-radio label="Yes" value="Yes" />
              <v-radio label="No" value="No" />
            </v-radio-group>

            <div v-if="localFormData.xcu_exposure.underground.has_exposure === 'Yes'" class="mt-4">
              <v-row>
                <v-col cols="12">
                  <v-textarea
                    v-model="localFormData.xcu_exposure.underground.details"
                    label="Describe Underground Operations *"
                    variant="outlined"
                    rows="2"
                    :rules="[rules.required]"
                    placeholder="Type of underground work performed..."
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.xcu_exposure.underground.maximum_depth_feet"
                    label="Maximum Excavation Depth (feet) *"
                    type="number"
                    variant="outlined"
                    density="comfortable"
                    :rules="[rules.required]"
                    placeholder="e.g., 12"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-select
                    v-model="localFormData.xcu_exposure.underground.shoring_methods"
                    label="Shoring Methods Used *"
                    variant="outlined"
                    density="comfortable"
                    :items="['Trench Boxes', 'Hydraulic Shores', 'Timber Shoring', 'Steel Plates', 'Sloping/Benching', 'Combination']"
                    :rules="[rules.required]"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-radio-group
                    v-model="localFormData.xcu_exposure.underground.utilities_located"
                    inline
                    hide-details
                  >
                    <template #label>
                      <div class="text-body-2 mb-1">Utilities Located Before Digging? *</div>
                    </template>
                    <v-radio label="Yes" value="Yes" />
                    <v-radio label="No" value="No" />
                  </v-radio-group>
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.xcu_exposure.underground.one_call_system"
                    label="One Call System (Call Before You Dig) Always Used"
                    density="compact"
                  />
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.xcu_exposure.underground.competent_person_on_site"
                    label="Competent Person On-Site for Excavation"
                    density="compact"
                  />
                </v-col>
              </v-row>
            </div>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- Operations in USA -->
      <v-col cols="12">
        <v-divider class="my-6" />
        <h3 class="text-h6 mb-4">Operations in USA</h3>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-radio-group
              v-model="localFormData.usa_operations.has_usa_work"
              inline
            >
              <template #label>
                <div class="font-weight-medium mb-2">
                  Is any work performed in the United States?
                </div>
              </template>
              <v-radio label="Yes" value="Yes" />
              <v-radio label="No" value="No" />
            </v-radio-group>

            <div v-if="localFormData.usa_operations.has_usa_work === 'Yes'" class="mt-4">
              <v-row>
                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.usa_operations.percentage_of_revenue"
                    label="% of Revenue from USA Work *"
                    type="number"
                    variant="outlined"
                    density="comfortable"
                    :rules="[rules.required, rules.percentage]"
                    suffix="%"
                    placeholder="e.g., 15"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.usa_operations.annual_usa_revenue"
                    label="Average Annual USA Revenue *"
                    type="number"
                    variant="outlined"
                    density="comfortable"
                    :rules="[rules.required]"
                    prefix="$"
                    placeholder="e.g., 250000"
                  />
                </v-col>

                <v-col cols="12">
                  <v-combobox
                    v-model="localFormData.usa_operations.states"
                    label="States Where Work is Performed *"
                    variant="outlined"
                    density="comfortable"
                    :items="usStates"
                    multiple
                    chips
                    closable-chips
                    :rules="[rules.required]"
                    hint="Select or type state names"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12">
                  <v-select
                    v-model="localFormData.usa_operations.coverage_preference"
                    label="Coverage Preference *"
                    variant="outlined"
                    density="comfortable"
                    :items="['USA Admitted Market', 'Non-Admitted/Surplus Lines', 'No Preference']"
                    :rules="[rules.required]"
                  />
                </v-col>

                <v-col cols="12">
                  <v-textarea
                    v-model="localFormData.usa_operations.work_description"
                    label="Describe USA Work Performed"
                    variant="outlined"
                    rows="2"
                    placeholder="Type of projects, typical clients, etc..."
                  />
                </v-col>
              </v-row>
            </div>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- Foreign Operations -->
      <v-col cols="12">
        <v-divider class="my-6" />
        <h3 class="text-h6 mb-4">Operations in Foreign Countries (Other than USA)</h3>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-radio-group
              v-model="localFormData.foreign_operations.has_foreign_work"
              inline
            >
              <template #label>
                <div class="font-weight-medium mb-2">
                  Is any work performed in countries other than Canada/USA?
                </div>
              </template>
              <v-radio label="Yes" value="Yes" />
              <v-radio label="No" value="No" />
            </v-radio-group>

            <div v-if="localFormData.foreign_operations.has_foreign_work === 'Yes'" class="mt-4">
              <v-row>
                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.foreign_operations.percentage_of_revenue"
                    label="% of Revenue from Foreign Work *"
                    type="number"
                    variant="outlined"
                    density="comfortable"
                    :rules="[rules.required, rules.percentage]"
                    suffix="%"
                    placeholder="e.g., 5"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.foreign_operations.annual_foreign_revenue"
                    label="Average Annual Foreign Revenue *"
                    type="number"
                    variant="outlined"
                    density="comfortable"
                    :rules="[rules.required]"
                    prefix="$"
                    placeholder="e.g., 100000"
                  />
                </v-col>

                <v-col cols="12">
                  <v-combobox
                    v-model="localFormData.foreign_operations.countries"
                    label="Countries Where Work is Performed *"
                    variant="outlined"
                    density="comfortable"
                    multiple
                    chips
                    closable-chips
                    :rules="[rules.required]"
                    hint="Type country names"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12">
                  <v-textarea
                    v-model="localFormData.foreign_operations.work_description"
                    label="Describe Foreign Work Performed *"
                    variant="outlined"
                    rows="3"
                    :rules="[rules.required]"
                    placeholder="Type of projects, typical clients, local partnerships, etc..."
                  />
                </v-col>
              </v-row>
            </div>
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

const localFormData = ref(props.modelValue)
const form = ref(null)

const usStates = [
  'Alabama', 'Alaska', 'Arizona', 'Arkansas', 'California', 'Colorado', 'Connecticut', 'Delaware',
  'Florida', 'Georgia', 'Hawaii', 'Idaho', 'Illinois', 'Indiana', 'Iowa', 'Kansas', 'Kentucky',
  'Louisiana', 'Maine', 'Maryland', 'Massachusetts', 'Michigan', 'Minnesota', 'Mississippi',
  'Missouri', 'Montana', 'Nebraska', 'Nevada', 'New Hampshire', 'New Jersey', 'New Mexico',
  'New York', 'North Carolina', 'North Dakota', 'Ohio', 'Oklahoma', 'Oregon', 'Pennsylvania',
  'Rhode Island', 'South Carolina', 'South Dakota', 'Tennessee', 'Texas', 'Utah', 'Vermont',
  'Virginia', 'Washington', 'West Virginia', 'Wisconsin', 'Wyoming'
]

// Validation rules
const rules = {
  required: (v) => !!v || 'This field is required',
  percentage: (v) => (v >= 0 && v <= 100) || 'Must be between 0 and 100'
}

// Initialize structure if needed
if (!localFormData.value.design_exposure) {
  localFormData.value.design_exposure = {
    provides_design_services: 'No',
    design_type: '',
    who_prepares: '',
    design_description: '',
    has_professional_liability: 'No',
    professional_liability_limit: '',
    professional_liability_carrier: ''
  }
}

if (!localFormData.value.xcu_exposure) {
  localFormData.value.xcu_exposure = {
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
  }
}

if (!localFormData.value.usa_operations) {
  localFormData.value.usa_operations = {
    has_usa_work: 'No',
    percentage_of_revenue: null,
    annual_usa_revenue: null,
    states: [],
    coverage_preference: '',
    work_description: ''
  }
}

if (!localFormData.value.foreign_operations) {
  localFormData.value.foreign_operations = {
    has_foreign_work: 'No',
    percentage_of_revenue: null,
    annual_foreign_revenue: null,
    countries: [],
    work_description: ''
  }
}

// Watch for changes and emit
watch(
  () => localFormData.value,
  (newValue) => {
    emit('update:modelValue', newValue)
  },
  { deep: true }
)

// Watch for external changes
watch(
  () => props.modelValue,
  (newValue) => {
    localFormData.value = newValue
  },
  { deep: true }
)
</script>

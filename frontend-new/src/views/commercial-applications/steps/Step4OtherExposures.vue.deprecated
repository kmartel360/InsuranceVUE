<template>
  <v-form ref="form">
    <v-row>
      <v-col cols="12">
        <h3 class="text-h6 mb-4">Other Exposures</h3>
        <p class="text-body-2 text-grey mb-4">
          Please check all operations that apply to your business and provide details where indicated.
        </p>
      </v-col>

      <!-- High Hazard Operations Checklist -->
      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row dense>
              <v-col
                v-for="operation in hazardOperations"
                :key="operation.id"
                cols="12"
                md="6"
              >
                <v-checkbox
                  v-model="localFormData.high_hazard.operations[operation.id]"
                  :label="operation.label"
                  density="compact"
                  hide-details
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- Details for selected operations -->
      <v-col cols="12" v-if="hasSelectedOperations">
        <v-textarea
          v-model="localFormData.high_hazard.details"
          label="Provide Details for Selected Exposures *"
          variant="outlined"
          rows="4"
          :rules="[rules.required]"
          placeholder="For each selected operation above, provide specific details including frequency, safety measures, equipment used, training provided, etc."
        />
      </v-col>

      <!-- XCU Exposure -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-subtitle-1 mb-3">XCU Exposure (Explosion, Collapse, Underground)</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-radio-group
              v-model="localFormData.high_hazard.xcu_exposure"
              inline
            >
              <template #label>
                <div class="font-weight-medium mb-2">
                  Does the insured have any XCU exposure (Explosion, Collapse, or Underground operations)?
                </div>
              </template>
              <v-radio label="Yes" value="Yes" />
              <v-radio label="No" value="No" />
            </v-radio-group>

            <v-textarea
              v-if="localFormData.high_hazard.xcu_exposure === 'Yes'"
              v-model="localFormData.high_hazard.xcu_details"
              label="Describe XCU Operations *"
              variant="outlined"
              rows="3"
              :rules="[rules.required]"
              placeholder="Describe the nature of explosion, collapse, or underground operations including frequency, safety measures, engineering controls, excavation depth, shoring methods, etc."
              class="mt-3"
            />
          </v-card-text>
        </v-card>
      </v-col>

      <!-- Operations in USA -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-subtitle-1 mb-3">Operations in USA</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-radio-group
              v-model="localFormData.high_hazard.has_usa_work"
              inline
            >
              <template #label>
                <div class="font-weight-medium mb-2">
                  Are there any operations in the USA (i.e. physical work, installations, repairs, trade shows, etc.)?
                </div>
              </template>
              <v-radio label="Yes" value="Yes" />
              <v-radio label="No" value="No" />
            </v-radio-group>

            <v-textarea
              v-if="localFormData.high_hazard.has_usa_work === 'Yes'"
              v-model="localFormData.high_hazard.usa_work_description"
              label="Provide Details *"
              variant="outlined"
              rows="3"
              :rules="[rules.required]"
              placeholder="Describe the nature and scope of USA operations..."
              class="mt-3"
            />
          </v-card-text>
        </v-card>
      </v-col>

      <!-- Operations in Foreign Countries -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-subtitle-1 mb-3">Operations in Foreign Countries (Other Than USA)</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-radio-group
              v-model="localFormData.high_hazard.has_foreign_work"
              inline
            >
              <template #label>
                <div class="font-weight-medium mb-2">
                  Are there any operations in foreign countries other than USA (i.e. physical work, installations, repairs, trade shows, etc.)?
                </div>
              </template>
              <v-radio label="Yes" value="Yes" />
              <v-radio label="No" value="No" />
            </v-radio-group>

            <v-textarea
              v-if="localFormData.high_hazard.has_foreign_work === 'Yes'"
              v-model="localFormData.high_hazard.foreign_work_descript"
              label="Provide Details *"
              variant="outlined"
              rows="3"
              :rules="[rules.required]"
              placeholder="Describe the nature and scope of foreign operations..."
              class="mt-3"
            />
          </v-card-text>
        </v-card>
      </v-col>

      <!-- Design Exposure -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-subtitle-1 mb-3">Design Exposure</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-radio-group
              v-model="localFormData.high_hazard.is_registered_designer"
              inline
            >
              <template #label>
                <div class="font-weight-medium mb-2">
                  Is the Insured or any employee (other than professional engineers or architects) qualified as a Registered Designer under Bill 124/Ontario Building Code?
                </div>
              </template>
              <v-radio label="Yes" value="Yes" />
              <v-radio label="No" value="No" />
            </v-radio-group>

            <v-radio-group
              v-model="localFormData.high_hazard.is_registered_code_agent"
              inline
              class="mt-4"
            >
              <template #label>
                <div class="font-weight-medium mb-2">
                  Is the Insured or any employee (other than professional engineers or architects) qualified as a Registered Code Agent?
                </div>
              </template>
              <v-radio label="Yes" value="Yes" />
              <v-radio label="No" value="No" />
            </v-radio-group>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- Performed by Others -->
      <v-col cols="12">
        <v-divider class="my-4" />
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined" color="warning-lighten-5">
          <v-card-text>
            <v-radio-group
              v-model="localFormData.high_hazard.performed_by_others"
              inline
              hide-details
            >
              <template #label>
                <div class="font-weight-medium mb-2">
                  Are any of the above listed high hazard operations performed by others on behalf of the insured?
                </div>
              </template>
              <v-radio label="Yes" value="Yes" />
              <v-radio label="No" value="No" />
            </v-radio-group>

            <v-textarea
              v-if="localFormData.high_hazard.performed_by_others === 'Yes'"
              v-model="localFormData.high_hazard.performed_by_others_details"
              label="Provide Details *"
              variant="outlined"
              rows="3"
              class="mt-4"
              :rules="[rules.required]"
              placeholder="Describe which operations are subcontracted and to whom..."
            />
          </v-card-text>
        </v-card>
      </v-col>
    </v-row>
  </v-form>
</template>

<script setup>
import { ref, computed, watch } from 'vue'

const props = defineProps({
  modelValue: {
    type: Object,
    required: true
  }
})

const emit = defineEmits(['update:modelValue'])

const localFormData = ref(props.modelValue)
const form = ref(null)

// High hazard operations list (matching Word template placeholders)
const hazardOperations = [
  { id: 'airport', label: 'Airport Work' },
  { id: 'alarm_system', label: 'Alarm System Installation' },
  { id: 'asbestos', label: 'Asbestos Removal/Handling' },
  { id: 'blasting', label: 'Blasting/Explosives' },
  { id: 'bridge_dam', label: 'Bridge/Dam Work' },
  { id: 'caisson', label: 'Caisson Work' },
  { id: 'cranes', label: 'Crane Operation' },
  { id: 'demolition', label: 'Demolition' },
  { id: 'dock', label: 'Dock/Wharf Work' },
  { id: 'excavation', label: 'Excavation (Deep)' },
  { id: 'explosives', label: 'Explosives Handling' },
  { id: 'fire_restoration', label: 'Fire Restoration' },
  { id: 'gas_oil', label: 'Gas/Oil Tank Work' },
  { id: 'hot_tarring', label: 'Hot Tarring' },
  { id: 'land_clearing', label: 'Land Clearing' },
  { id: 'mould', label: 'Mold Remediation' },
  { id: 'pesticides', label: 'Pesticide Application' },
  { id: 'pile_driving', label: 'Pile Driving' },
  { id: 'raising_moving', label: 'Raising/Moving Buildings' },
  { id: 'shoring', label: 'Shoring' },
  { id: 'snow_removal', label: 'Snow Removal' },
  { id: 'sprinkler_system', label: 'Sprinkler System Installation' },
  { id: 'tunneling', label: 'Tunnel Work' },
  { id: 'underpinning', label: 'Underpinning' },
  { id: 'welding', label: 'Welding/Cutting Operations' }
]

const roofingPitchOptions = [
  'Flat (0-2/12)',
  'Low Slope (3/12-4/12)',
  'Medium Slope (5/12-8/12)',
  'Steep Slope (9/12-12/12)',
  'Very Steep (Over 12/12)'
]

// Validation rules
const rules = {
  required: (v) => !!v || 'This field is required'
}

// Computed
const hasSelectedOperations = computed(() => {
  if (!localFormData.value.high_hazard.operations) return false
  return Object.values(localFormData.value.high_hazard.operations).some(v => v === true)
})

// Initialize structure if needed
if (!localFormData.value.high_hazard) {
  localFormData.value.high_hazard = {
    operations: {},
    details: '',
    performed_by_others: 'No',
    performed_by_others_details: '',
    maximum_height_feet: null,
    maximum_excavation_depth_feet: null,
    xcu_exposure: 'No',
    xcu_details: '',
    has_usa_work: 'No',
    usa_work_description: '',
    has_foreign_work: 'No',
    foreign_work_descript: '',
    is_registered_designer: 'No',
    is_registered_code_agent: 'No'
  }
}

// Ensure operations object exists
if (!localFormData.value.high_hazard.operations) {
  localFormData.value.high_hazard.operations = {}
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
        // Deep merge to preserve structure using Object.assign
        if (newValue.high_hazard) {
          if (!localFormData.value.high_hazard) {
            localFormData.value.high_hazard = {}
          }
          
          // Merge operations to preserve nested objects
          if (newValue.high_hazard.operations) {
            if (!localFormData.value.high_hazard.operations) {
              localFormData.value.high_hazard.operations = {}
            }
            Object.assign(localFormData.value.high_hazard.operations, newValue.high_hazard.operations)
          }
          
          // Merge top-level properties
          Object.assign(localFormData.value.high_hazard, {
            details: newValue.high_hazard.details,
            performed_by_others: newValue.high_hazard.performed_by_others,
            performed_by_others_details: newValue.high_hazard.performed_by_others_details,
            maximum_height_feet: newValue.high_hazard.maximum_height_feet,
            maximum_excavation_depth_feet: newValue.high_hazard.maximum_excavation_depth_feet,
            xcu_exposure: newValue.high_hazard.xcu_exposure,
            xcu_details: newValue.high_hazard.xcu_details,
            has_usa_work: newValue.high_hazard.has_usa_work,
            usa_work_description: newValue.high_hazard.usa_work_description,
            has_foreign_work: newValue.high_hazard.has_foreign_work,
            foreign_work_descript: newValue.high_hazard.foreign_work_descript,
            is_registered_designer: newValue.high_hazard.is_registered_designer,
            is_registered_code_agent: newValue.high_hazard.is_registered_code_agent
          })
        }
      }
      
      setTimeout(() => {
        isUpdatingFromParent = false
      }, 0)
    }
  },
  { deep: true }
)
</script>

<style scoped>
.v-checkbox {
  margin-bottom: 8px;
}
</style>

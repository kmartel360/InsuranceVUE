<template>
  <v-form ref="form">
    <v-row>
      <v-col cols="12">
        <h3 class="text-h6 mb-4">High Hazard Operations</h3>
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
          label="Provide Details for Selected High Hazard Operations *"
          variant="outlined"
          rows="4"
          :rules="[rules.required]"
          placeholder="For each selected operation above, provide specific details including frequency, safety measures, equipment used, training provided, etc."
        />
      </v-col>

      <!-- Performed by Others -->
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

      <!-- Maximum Height -->
      <v-col cols="12" md="6">
        <v-text-field
          v-model.number="localFormData.high_hazard.maximum_height_feet"
          label="Maximum Height of Work (feet)"
          type="number"
          variant="outlined"
          density="comfortable"
          placeholder="e.g., 30"
          hint="Highest point where work is performed"
          persistent-hint
        />
      </v-col>

      <!-- Maximum Excavation Depth -->
      <v-col cols="12" md="6">
        <v-text-field
          v-model.number="localFormData.high_hazard.maximum_excavation_depth_feet"
          label="Maximum Excavation Depth (feet)"
          type="number"
          variant="outlined"
          density="comfortable"
          placeholder="e.g., 15"
          hint="Deepest excavation performed"
          persistent-hint
        />
      </v-col>

      <!-- Crane Capacity -->
      <v-col cols="12" md="6" v-if="localFormData.high_hazard.operations.crane_operation">
        <v-text-field
          v-model.number="localFormData.high_hazard.crane_capacity_tons"
          label="Maximum Crane Capacity (tons) *"
          type="number"
          variant="outlined"
          density="comfortable"
          :rules="[rules.required]"
          placeholder="e.g., 50"
        />
      </v-col>

      <!-- Roofing Pitch -->
      <v-col cols="12" md="6" v-if="localFormData.high_hazard.operations.roofing">
        <v-select
          v-model="localFormData.high_hazard.roofing_pitch"
          label="Maximum Roofing Pitch *"
          variant="outlined"
          density="comfortable"
          :items="roofingPitchOptions"
          :rules="[rules.required]"
        />
      </v-col>

      <!-- Safety Measures -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-subtitle-1 mb-3">Safety Measures for High Hazard Operations</h4>
      </v-col>

      <v-col cols="12" md="6">
        <v-checkbox
          v-model="localFormData.high_hazard.safety.fall_protection"
          label="Fall Protection Equipment Used"
          density="compact"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-checkbox
          v-model="localFormData.high_hazard.safety.confined_space_procedures"
          label="Confined Space Entry Procedures"
          density="compact"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-checkbox
          v-model="localFormData.high_hazard.safety.trench_shoring"
          label="Trench Shoring/Shielding Used"
          density="compact"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-checkbox
          v-model="localFormData.high_hazard.safety.hot_work_permits"
          label="Hot Work Permit System"
          density="compact"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-checkbox
          v-model="localFormData.high_hazard.safety.competent_person_on_site"
          label="Competent Person On-Site"
          density="compact"
        />
      </v-col>

      <v-col cols="12" md="6">
        <v-checkbox
          v-model="localFormData.high_hazard.safety.daily_toolbox_talks"
          label="Daily Toolbox Talks/Safety Meetings"
          density="compact"
        />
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

// High hazard operations list
const hazardOperations = [
  { id: 'airport_work', label: 'Airport Work' },
  { id: 'asbestos_removal', label: 'Asbestos Removal/Handling' },
  { id: 'blasting_explosives', label: 'Blasting/Explosives' },
  { id: 'bridge_work', label: 'Bridge Work' },
  { id: 'crane_operation', label: 'Crane Operation' },
  { id: 'dam_reservoir', label: 'Dam/Reservoir Work' },
  { id: 'demolition', label: 'Demolition' },
  { id: 'diving_operations', label: 'Diving Operations' },
  { id: 'excavation_deep', label: 'Excavation (Over 5 feet deep)' },
  { id: 'hazardous_waste', label: 'Hazardous Waste Handling' },
  { id: 'heights_over_15ft', label: 'Work at Heights Over 15 Feet' },
  { id: 'lead_paint_removal', label: 'Lead Paint Removal' },
  { id: 'mold_remediation', label: 'Mold Remediation' },
  { id: 'pile_driving', label: 'Pile Driving' },
  { id: 'roofing', label: 'Roofing' },
  { id: 'scaffolding_erection', label: 'Scaffolding Erection' },
  { id: 'shoring_underpinning', label: 'Shoring/Underpinning' },
  { id: 'structural_steel', label: 'Structural Steel Erection' },
  { id: 'swimming_pool', label: 'Swimming Pool Construction' },
  { id: 'tank_underground', label: 'Underground Tank Installation' },
  { id: 'tunnel_work', label: 'Tunnel Work' },
  { id: 'waterproofing_below_grade', label: 'Waterproofing (Below Grade)' },
  { id: 'welding_cutting', label: 'Welding/Cutting Operations' },
  { id: 'work_occupied_structures', label: 'Work on Occupied Structures' },
  { id: 'work_over_water', label: 'Work Over Water' },
  { id: 'confined_spaces', label: 'Confined Space Entry' },
  { id: 'power_line_proximity', label: 'Work Near Power Lines' },
  { id: 'trench_excavation', label: 'Trench Excavation' },
  { id: 'heavy_equipment', label: 'Heavy Equipment Operation' },
  { id: 'material_hoisting', label: 'Material Hoisting' }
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

<style scoped>
.v-checkbox {
  margin-bottom: 8px;
}
</style>

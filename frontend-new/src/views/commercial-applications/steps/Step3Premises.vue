<template>
  <v-form ref="form">
    <v-row>
      <v-col cols="12">
        <h3 class="text-h5 mb-4">Location & Premises Information</h3>
      </v-col>

      <!-- PHYSICAL ADDRESS -->
      <v-col cols="12">
        <h4 class="text-h6 mb-3">Physical Address of Insured Location</h4>
      </v-col>

      <v-col cols="12">
        <v-text-field
          v-model="localFormData.location.physical_address"
          label="Street Address *"
          variant="outlined"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12" md="4">
        <v-text-field
          v-model="localFormData.location.city"
          label="City *"
          variant="outlined"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12" md="4">
        <v-select
          v-model="localFormData.location.province"
          label="Province *"
          variant="outlined"
          :items="provinces"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12" md="4">
        <v-text-field
          v-model="localFormData.location.postal_code"
          label="Postal Code *"
          variant="outlined"
          :rules="[rules.required]"
        />
      </v-col>

      <!-- HAS BROKER VISITED -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Broker Site Visit</h4>
      </v-col>

      <v-col cols="12">
        <v-radio-group
          v-model="localFormData.location.broker_visited"
          inline
        >
          <template #label>
            <span class="text-body-2 font-weight-medium">Has the broker visited this location?</span>
          </template>
          <v-radio label="Yes" value="Yes" />
          <v-radio label="No" value="No" />
        </v-radio-group>
      </v-col>

      <template v-if="localFormData.location.broker_visited === 'Yes'">
        <v-col cols="12" md="4">
          <v-checkbox
            v-model="localFormData.location.broker_inside"
            label="Inside"
            density="compact"
          />
        </v-col>

        <v-col cols="12" md="4">
          <v-checkbox
            v-model="localFormData.location.broker_outside"
            label="Outside Only"
            density="compact"
          />
        </v-col>

        <v-col cols="12" md="4">
          <v-text-field
            v-model="localFormData.location.broker_visit_date"
            label="Date of Visit"
            type="date"
            variant="outlined"
            density="compact"
          />
        </v-col>

        <v-col cols="12">
          <v-textarea
            v-model="localFormData.location.broker_assessment"
            label="Broker's Assessment"
            variant="outlined"
            rows="2"
            placeholder="Broker's notes and observations..."
          />
        </v-col>
      </template>

      <!-- OPERATIONAL STATUS -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Operational Status</h4>
      </v-col>

      <v-col cols="12">
        <v-radio-group
          v-model="localFormData.location.is_operational"
          inline
        >
          <template #label>
            <span class="text-body-2 font-weight-medium">Is this location operational?</span>
          </template>
          <v-radio label="Yes" value="Yes" />
          <v-radio label="No" value="No" />
        </v-radio-group>
      </v-col>

      <v-col cols="12" v-if="localFormData.location.is_operational === 'No'">
        <v-textarea
          v-model="localFormData.location.not_operational_reason"
          label="If no, explain"
          variant="outlined"
          rows="2"
        />
      </v-col>

      <!-- RENOVATIONS -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Renovations</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="6">
                <v-radio-group
                  v-model="localFormData.location.renovations.planned"
                  inline
                  density="compact"
                >
                  <template #label>
                    <span class="text-body-2">Are there any renovations planned?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <v-col cols="12" md="6">
                <v-radio-group
                  v-model="localFormData.location.renovations.in_progress"
                  inline
                  density="compact"
                >
                  <template #label>
                    <span class="text-body-2">Are renovations currently in progress?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <v-col cols="12" md="6">
                <v-radio-group
                  v-model="localFormData.location.renovations.affects_structure"
                  inline
                  density="compact"
                >
                  <template #label>
                    <span class="text-body-2">Will/Do renovations affect structure?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <v-col cols="12" md="6">
                <v-radio-group
                  v-model="localFormData.location.renovations.affects_occupancy"
                  inline
                  density="compact"
                >
                  <template #label>
                    <span class="text-body-2">Will/Do renovations affect occupancy?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.renovations.estimated_cost"
                  label="Estimated Cost"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.renovations.completion_date"
                  label="Expected Completion Date"
                  type="date"
                  variant="outlined"
                  density="compact"
                />
              </v-col>

              <v-col cols="12">
                <v-textarea
                  v-model="localFormData.location.renovations.description"
                  label="Description of Renovations"
                  variant="outlined"
                  rows="2"
                  density="compact"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- CONSTRUCTION -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Construction Details</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.location.construction.stories"
                  label="Number of Stories *"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="1"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.location.construction.year_built"
                  label="Year Built *"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="1800"
                  :max="currentYear"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.location.construction.total_sq_ft"
                  label="Total Square Feet *"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="0"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.construction.exterior_walls"
                  label="Exterior Walls *"
                  variant="outlined"
                  density="compact"
                  :items="['Brick', 'Concrete Block', 'Wood Frame', 'Metal', 'Stone', 'Stucco', 'Other']"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.construction.floors"
                  label="Floors *"
                  variant="outlined"
                  density="compact"
                  :items="['Concrete', 'Wood', 'Tile', 'Other']"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.construction.basement"
                  label="Basement *"
                  variant="outlined"
                  density="compact"
                  :items="['Full', 'Partial', 'None']"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.construction.roof_construction"
                  label="Roof Construction *"
                  variant="outlined"
                  density="compact"
                  :items="['Wood Truss', 'Steel Truss', 'Concrete', 'Wood Joist', 'Steel Joist']"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.construction.roof_covering"
                  label="Roof Covering *"
                  variant="outlined"
                  density="compact"
                  :items="['Asphalt Shingles', 'Metal', 'Tar & Gravel', 'Membrane', 'Tile', 'Other']"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.construction.plumbing_type"
                  label="Plumbing Type *"
                  variant="outlined"
                  density="compact"
                  :items="['Copper', 'PVC', 'Galvanized', 'Mixed']"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.construction.heating_type"
                  label="Heating Type *"
                  variant="outlined"
                  density="compact"
                  :items="['Forced Air Gas', 'Electric', 'Hot Water', 'Steam', 'Heat Pump', 'Other']"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.construction.fuel"
                  label="Fuel *"
                  variant="outlined"
                  density="compact"
                  :items="['Natural Gas', 'Propane', 'Oil', 'Electric', 'Other']"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.construction.electrical"
                  label="Electrical *"
                  variant="outlined"
                  density="compact"
                  :items="['100 Amp', '200 Amp', '400 Amp', 'Other']"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.construction.breakers_or_fuses"
                  label="Breakers or Fuses *"
                  variant="outlined"
                  density="compact"
                  :items="['Breakers', 'Fuses']"
                  :rules="[rules.required]"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- UPDATES -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Building Updates</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.location.updates.electrical_year"
                  label="Electrical Updated (Year)"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="1900"
                  :max="currentYear"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.updates.electrical_extent"
                  label="Extent"
                  variant="outlined"
                  density="compact"
                  :items="['Complete', 'Partial', 'N/A']"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.location.updates.plumbing_year"
                  label="Plumbing Updated (Year)"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="1900"
                  :max="currentYear"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.updates.plumbing_extent"
                  label="Extent"
                  variant="outlined"
                  density="compact"
                  :items="['Complete', 'Partial', 'N/A']"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.location.updates.heating_year"
                  label="Heating Updated (Year)"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="1900"
                  :max="currentYear"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.updates.heating_extent"
                  label="Extent"
                  variant="outlined"
                  density="compact"
                  :items="['Complete', 'Partial', 'N/A']"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.location.updates.roof_year"
                  label="Roof Updated (Year)"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="1900"
                  :max="currentYear"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.updates.roof_extent"
                  label="Extent"
                  variant="outlined"
                  density="compact"
                  :items="['Complete', 'Partial', 'N/A']"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- FIRE PROTECTION -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Fire Protection</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model="localFormData.location.fire_protection.hydrants_distance"
                  label="Distance to Hydrants"
                  variant="outlined"
                  density="compact"
                  suffix="feet"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-text-field
                  v-model="localFormData.location.fire_protection.fire_dept_distance"
                  label="Distance to Fire Department"
                  variant="outlined"
                  density="compact"
                  suffix="km"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-radio-group
                  v-model="localFormData.location.fire_protection.portable_extinguishers"
                  inline
                  density="compact"
                >
                  <template #label>
                    <span class="text-body-2">Portable Fire Extinguishers?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.fire_protection.extinguishing_agent"
                  label="Extinguishing Agent Type"
                  variant="outlined"
                  density="compact"
                  :items="['ABC Dry Chemical', 'CO2', 'Foam', 'Water', 'Other', 'N/A']"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.location.fire_protection.sprinkler_percentage"
                  label="% Sprinklered"
                  type="number"
                  variant="outlined"
                  density="compact"
                  suffix="%"
                  min="0"
                  max="100"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-radio-group
                  v-model="localFormData.location.fire_protection.sprinkler_design_question"
                  inline
                  density="compact"
                >
                  <template #label>
                    <span class="text-body-2">Sprinkler Design Question?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <v-col cols="12" md="6">
                <v-radio-group
                  v-model="localFormData.location.fire_protection.standpipe_and_hose"
                  inline
                  density="compact"
                >
                  <template #label>
                    <span class="text-body-2">Standpipe & Hose?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <v-col cols="12" md="6">
                <v-select
                  v-model="localFormData.location.fire_protection.fire_alarm_type"
                  label="Fire Alarm Type"
                  variant="outlined"
                  density="compact"
                  :items="['Local', 'Central Station', 'Direct to Fire Dept', 'None']"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- CRIME PROTECTION -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Crime Protection</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.crime_protection.burglar_alarm_type"
                  label="Burglar Alarm Type"
                  variant="outlined"
                  density="compact"
                  :items="['Local', 'Central Station', 'Direct to Police', 'None']"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-text-field
                  v-model="localFormData.location.crime_protection.safe_type"
                  label="Safe Type"
                  variant="outlined"
                  density="compact"
                  placeholder="e.g., TL-15, TL-30"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-text-field
                  v-model="localFormData.location.crime_protection.safe_class"
                  label="Safe Class"
                  variant="outlined"
                  density="compact"
                />
              </v-col>

              <v-col cols="12">
                <v-textarea
                  v-model="localFormData.location.crime_protection.other_protection"
                  label="Other Crime Protection Measures"
                  variant="outlined"
                  rows="2"
                  density="compact"
                  placeholder="Cameras, security guards, etc."
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- OCCUPANCY -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Occupancy</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="localFormData.location.occupancy.sq_ft_by_insured"
                  label="Square Feet Occupied by Insured"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="0"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-select
                  v-model="localFormData.location.occupancy.occupied_as"
                  label="Occupied As"
                  variant="outlined"
                  density="compact"
                  :items="['Owner', 'Tenant']"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="localFormData.location.occupancy.sq_ft_by_others"
                  label="Square Feet Occupied by Others"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="0"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-textarea
                  v-model="localFormData.location.occupancy.other_occupants"
                  label="List Other Occupants"
                  variant="outlined"
                  rows="2"
                  density="compact"
                />
              </v-col>

              <v-col cols="12">
                <v-radio-group
                  v-model="localFormData.location.occupancy.portion_vacant"
                  inline
                  density="compact"
                >
                  <template #label>
                    <span class="text-body-2">Is any portion of the building vacant?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- EXPOSURES -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Exposures (Surrounding Buildings)</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.left_distance"
                  label="Left - Distance (feet)"
                  variant="outlined"
                  density="compact"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.left_occupancy"
                  label="Left - Occupancy"
                  variant="outlined"
                  density="compact"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.right_distance"
                  label="Right - Distance (feet)"
                  variant="outlined"
                  density="compact"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.right_occupancy"
                  label="Right - Occupancy"
                  variant="outlined"
                  density="compact"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.behind_distance"
                  label="Behind - Distance (feet)"
                  variant="outlined"
                  density="compact"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.behind_occupancy"
                  label="Behind - Occupancy"
                  variant="outlined"
                  density="compact"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.front_distance"
                  label="Front - Distance (feet)"
                  variant="outlined"
                  density="compact"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.front_occupancy"
                  label="Front - Occupancy"
                  variant="outlined"
                  density="compact"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-checkbox
                  v-model="localFormData.location.exposures.clear_all_directions"
                  label="Clear All Directions"
                  density="compact"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-checkbox
                  v-model="localFormData.location.exposures.exposures_unknown"
                  label="Exposures Unknown"
                  density="compact"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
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

const currentYear = new Date().getFullYear()

const provinces = [
  'AB', 'BC', 'MB', 'NB', 'NL', 'NS', 'NT', 'NU', 'ON', 'PE', 'QC', 'SK', 'YT'
]

const localFormData = ref({
  location: {
    physical_address: '',
    city: '',
    province: '',
    postal_code: '',
    broker_visited: 'No',
    broker_inside: false,
    broker_outside: false,
    broker_visit_date: '',
    broker_assessment: '',
    is_operational: 'Yes',
    not_operational_reason: '',
    renovations: {
      planned: 'No',
      in_progress: 'No',
      affects_structure: 'No',
      affects_occupancy: 'No',
      estimated_cost: '',
      completion_date: '',
      description: ''
    },
    construction: {
      stories: 1,
      year_built: 2000,
      total_sq_ft: 0,
      exterior_walls: '',
      floors: '',
      basement: '',
      roof_construction: '',
      roof_covering: '',
      plumbing_type: '',
      heating_type: '',
      fuel: '',
      electrical: '',
      breakers_or_fuses: ''
    },
    updates: {
      electrical_year: null,
      electrical_extent: 'N/A',
      plumbing_year: null,
      plumbing_extent: 'N/A',
      heating_year: null,
      heating_extent: 'N/A',
      roof_year: null,
      roof_extent: 'N/A'
    },
    fire_protection: {
      hydrants_distance: '',
      fire_dept_distance: '',
      portable_extinguishers: 'No',
      extinguishing_agent: 'N/A',
      sprinkler_percentage: 0,
      sprinkler_design_question: 'No',
      standpipe_and_hose: 'No',
      fire_alarm_type: 'None'
    },
    crime_protection: {
      burglar_alarm_type: 'None',
      safe_type: '',
      safe_class: '',
      other_protection: ''
    },
    occupancy: {
      sq_ft_by_insured: 0,
      occupied_as: 'Owner',
      sq_ft_by_others: 0,
      other_occupants: '',
      portion_vacant: 'No'
    },
    exposures: {
      left_distance: '',
      left_occupancy: '',
      right_distance: '',
      right_occupancy: '',
      behind_distance: '',
      behind_occupancy: '',
      front_distance: '',
      front_occupancy: '',
      clear_all_directions: false,
      exposures_unknown: false
    }
  }
})

// Initialize from parent
watch(() => props.modelValue, (newVal) => {
  if (newVal?.location) {
    localFormData.value.location = {
      ...localFormData.value.location,
      ...newVal.location,
      renovations: {
        ...localFormData.value.location.renovations,
        ...(newVal.location.renovations || {})
      },
      construction: {
        ...localFormData.value.location.construction,
        ...(newVal.location.construction || {})
      },
      updates: {
        ...localFormData.value.location.updates,
        ...(newVal.location.updates || {})
      },
      fire_protection: {
        ...localFormData.value.location.fire_protection,
        ...(newVal.location.fire_protection || {})
      },
      crime_protection: {
        ...localFormData.value.location.crime_protection,
        ...(newVal.location.crime_protection || {})
      },
      occupancy: {
        ...localFormData.value.location.occupancy,
        ...(newVal.location.occupancy || {})
      },
      exposures: {
        ...localFormData.value.location.exposures,
        ...(newVal.location.exposures || {})
      }
    }
  }
}, { immediate: true })

// Emit changes to parent
watch(localFormData, (newVal) => {
  emit('update:modelValue', newVal)
}, { deep: true })

const rules = {
  required: (v) => !!v || 'This field is required'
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

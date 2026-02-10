<template>
  <div>
    <div class="d-flex align-center justify-space-between mb-4">
      <div>
        <h3 class="text-h6">Vehicles</h3>
        <p class="text-caption text-medium-emphasis">
          Manage vehicles covered under this auto policy
        </p>
      </div>
      <VBtn
        color="primary"
        prepend-icon="ri-add-line"
        @click="addVehicle"
      >
        Add Vehicle
      </VBtn>
    </div>

    <VAlert
      v-if="localVehicles.length === 0"
      type="info"
      variant="tonal"
      class="mb-4"
    >
      No vehicles added yet. Click "Add Vehicle" to get started.
    </VAlert>

    <VRow>
      <VCol
        v-for="(vehicle, index) in localVehicles"
        :key="vehicle.id || index"
        cols="12"
      >
        <VCard variant="outlined">
          <VCardTitle class="d-flex align-center">
            <VIcon icon="ri-car-line" class="me-2" />
            {{ vehicle.year }} {{ vehicle.make }} {{ vehicle.model }}
            <VSpacer />
            <VBtn
              icon="ri-edit-line"
              size="small"
              variant="text"
              @click="editVehicle(index)"
            />
            <VBtn
              icon="ri-delete-bin-line"
              size="small"
              variant="text"
              color="error"
              @click="removeVehicle(index)"
            />
          </VCardTitle>

          <VCardText>
            <VRow dense>
              <VCol cols="12" sm="6" md="4">
                <div class="text-caption text-medium-emphasis">VIN</div>
                <div class="text-mono">{{ vehicle.vin || 'Not specified' }}</div>
              </VCol>
              <VCol cols="12" sm="6" md="4">
                <div class="text-caption text-medium-emphasis">Vehicle Type</div>
                <div>{{ formatVehicleType(vehicle.vehicle_type) }}</div>
              </VCol>
              <VCol cols="12" sm="6" md="4">
                <div class="text-caption text-medium-emphasis">Usage</div>
                <div>{{ formatUsage(vehicle.usage) }}</div>
              </VCol>
              <VCol cols="12" sm="6" md="4">
                <div class="text-caption text-medium-emphasis">Annual KM</div>
                <div>{{ vehicle.annual_kilometers?.toLocaleString() || 'Not specified' }}</div>
              </VCol>
              <VCol cols="12" sm="6" md="4">
                <div class="text-caption text-medium-emphasis">Ownership</div>
                <div>{{ formatOwnership(vehicle.ownership) }}</div>
              </VCol>
              <VCol cols="12" sm="6" md="4">
                <div class="text-caption text-medium-emphasis">Current Value</div>
                <div>{{ vehicle.current_value ? `$${vehicle.current_value.toLocaleString()}` : 'Not specified' }}</div>
              </VCol>
              <VCol v-if="vehicle.coverages && vehicle.coverages.length > 0" cols="12">
                <div class="text-caption text-medium-emphasis mb-1">Coverages</div>
                <VChip
                  v-for="(coverage, idx) in vehicle.coverages.filter(c => c.included)"
                  :key="idx"
                  size="small"
                  color="success"
                  variant="tonal"
                  class="me-1 mb-1"
                >
                  {{ coverage.name }}
                  <span v-if="coverage.deductible" class="ms-1">
                    (${{ coverage.deductible }} ded.)
                  </span>
                </VChip>
              </VCol>
            </VRow>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Vehicle Dialog -->
    <VDialog
      v-model="showDialog"
      max-width="900"
      persistent
      scrollable
    >
      <VCard>
        <VCardTitle>
          {{ editingIndex !== null ? 'Edit Vehicle' : 'Add Vehicle' }}
        </VCardTitle>

        <VCardText>
          <VTabs v-model="dialogTab" class="mb-4">
            <VTab value="details">Details</VTab>
            <VTab value="physical_damage">Physical Damage</VTab>
            <VTab value="liability">Liability & Statutory</VTab>
            <VTab value="endorsements">Endorsements</VTab>
          </VTabs>

          <VWindow v-model="dialogTab">
            <!-- Details Tab -->
            <VWindowItem value="details">
              <VRow>
                <VCol cols="12">
                  <VTextField
                    v-model="editingVehicle.vin"
                    label="VIN (17 characters)"
                    prepend-inner-icon="ri-barcode-line"
                    density="compact"
                    maxlength="17"
                    counter
                  />
                </VCol>

                <VCol cols="12" md="4">
                  <VTextField
                    v-model.number="editingVehicle.year"
                    label="Year"
                    type="number"
                    min="1900"
                    :max="new Date().getFullYear() + 1"
                    prepend-inner-icon="ri-calendar-line"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="4">
                  <VTextField
                    v-model="editingVehicle.make"
                    label="Make"
                    prepend-inner-icon="ri-car-line"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="4">
                  <VTextField
                    v-model="editingVehicle.model"
                    label="Model"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="6">
                  <VTextField
                    v-model="editingVehicle.trim"
                    label="Trim/Style"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="6">
                  <VSelect
                    v-model="editingVehicle.vehicle_type"
                    label="Vehicle Type"
                    :items="vehicleTypes"
                    item-title="label"
                    item-value="value"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="6">
                  <VSelect
                    v-model="editingVehicle.usage"
                    label="Usage"
                    :items="usageTypes"
                    item-title="label"
                    item-value="value"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="6">
                  <VTextField
                    v-model.number="editingVehicle.annual_kilometers"
                    label="Annual Kilometers"
                    type="number"
                    min="0"
                    prepend-inner-icon="ri-road-map-line"
                    density="compact"
                  />
                </VCol>

                <VCol v-if="editingVehicle.usage === 'commute'" cols="12" md="6">
                  <VTextField
                    v-model.number="editingVehicle.commute_distance"
                    label="One-way Commute Distance (km)"
                    type="number"
                    min="0"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="6" :md="editingVehicle.usage === 'commute' ? 6 : 12">
                  <VSelect
                    v-model="editingVehicle.ownership"
                    label="Ownership"
                    :items="ownershipTypes"
                    item-title="label"
                    item-value="value"
                    density="compact"
                  />
                </VCol>

                <VCol v-if="editingVehicle.ownership !== 'owned'" cols="12">
                  <VTextField
                    v-model="editingVehicle.lienholder_name"
                    label="Lienholder/Lessor Name"
                    prepend-inner-icon="ri-bank-line"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="4">
                  <VTextField
                    v-model="editingVehicle.purchase_date"
                    label="Purchase Date"
                    type="date"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="4">
                  <VTextField
                    v-model.number="editingVehicle.purchase_price"
                    label="Purchase Price"
                    type="number"
                    min="0"
                    prefix="$"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="4">
                  <VTextField
                    v-model.number="editingVehicle.current_value"
                    label="Current Value"
                    type="number"
                    min="0"
                    prefix="$"
                    density="compact"
                  />
                </VCol>

                <VCol v-if="drivers && drivers.length > 0" cols="12" md="6">
                  <VSelect
                    v-model="editingVehicle.primary_driver_id"
                    label="Primary Driver"
                    :items="driverOptions"
                    item-title="label"
                    item-value="value"
                    prepend-inner-icon="ri-user-line"
                    density="compact"
                    clearable
                  />
                </VCol>

                <VCol v-if="drivers && drivers.length > 0" cols="12" md="6">
                  <VSelect
                    v-model="editingVehicle.occasional_driver_ids"
                    label="Occasional Drivers"
                    :items="driverOptions"
                    item-title="label"
                    item-value="value"
                    prepend-inner-icon="ri-group-line"
                    density="compact"
                    multiple
                    chips
                    clearable
                  />
                </VCol>

                <VCol cols="12">
                  <VTextarea
                    v-model="editingVehicle.notes"
                    label="Notes"
                    rows="2"
                    density="compact"
                  />
                </VCol>
              </VRow>
            </VWindowItem>

            <!-- Physical Damage Tab -->
            <VWindowItem value="physical_damage">
              <VAlert type="info" variant="tonal" class="mb-4">
                Select physical damage coverages for this vehicle
              </VAlert>

              <VRow>
                <VCol
                  v-for="(coverage, idx) in editingVehicle.physical_damage_coverages"
                  :key="idx"
                  cols="12"
                >
                  <VCard variant="outlined">
                    <VCardText>
                      <VRow dense>
                        <VCol cols="12" class="d-flex align-center">
                          <VCheckbox
                            v-model="coverage.included"
                            :label="coverage.name"
                            density="compact"
                            hide-details
                          />
                        </VCol>

                        <VCol v-if="coverage.included" cols="12" md="4">
                          <VTextField
                            v-model.number="coverage.limit"
                            label="Limit"
                            type="number"
                            min="0"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>

                        <VCol v-if="coverage.included" cols="12" md="4">
                          <VTextField
                            v-model.number="coverage.deductible"
                            label="Deductible"
                            type="number"
                            min="0"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>

                        <VCol v-if="coverage.included" cols="12" md="4">
                          <VTextField
                            v-model.number="coverage.premium"
                            label="Premium"
                            type="number"
                            min="0"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VCol>
              </VRow>
            </VWindowItem>

            <!-- Liability & Statutory Tab -->
            <VWindowItem value="liability">
              <VAlert type="info" variant="tonal" class="mb-4">
                Configure liability and statutory coverages for this vehicle
              </VAlert>

              <VRow>
                <!-- Liability Coverage -->
                <VCol cols="12">
                  <VCard variant="outlined" class="mb-4">
                    <VCardTitle class="text-subtitle-1">Liability Coverage</VCardTitle>
                    <VCardText>
                      <VRow>
                        <VCol cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.liability.limit"
                            label="Liability Limit"
                            type="number"
                            prefix="$"
                            density="compact"
                            hint="Combined single limit"
                            persistent-hint
                          />
                        </VCol>
                        <VCol cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.liability.premium"
                            label="Premium"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VCol>

                <!-- Accident Benefits -->
                <VCol cols="12">
                  <VCard variant="outlined" class="mb-4">
                    <VCardTitle class="text-subtitle-1">Accident Benefits</VCardTitle>
                    <VCardText>
                      <VRow>
                        <VCol cols="12" md="4">
                          <VSelect
                            v-model="editingVehicle.accident_benefits.type"
                            label="Coverage Type"
                            :items="['Standard', 'Optional', 'Enhanced']"
                            density="compact"
                          />
                        </VCol>
                        <VCol cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.accident_benefits.medical_limit"
                            label="Medical Limit"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                        <VCol cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.accident_benefits.income_limit"
                            label="Income Replacement Limit"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                        <VCol cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.accident_benefits.premium"
                            label="Premium"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VCol>

                <!-- DCPD -->
                <VCol cols="12">
                  <VCard variant="outlined" class="mb-4">
                    <VCardTitle class="text-subtitle-1">Direct Compensation Property Damage (DCPD)</VCardTitle>
                    <VCardText>
                      <VRow>
                        <VCol cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.dcpd.deductible"
                            label="Deductible"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                        <VCol cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.dcpd.premium"
                            label="Premium"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VCol>

                <!-- Uninsured Auto -->
                <VCol cols="12">
                  <VCard variant="outlined" class="mb-4">
                    <VCardTitle class="text-subtitle-1">Uninsured Automobile Coverage</VCardTitle>
                    <VCardText>
                      <VRow>
                        <VCol cols="12" class="d-flex align-center">
                          <VCheckbox
                            v-model="editingVehicle.uninsured_auto.included"
                            label="Include Uninsured Auto Coverage"
                            density="compact"
                            hide-details
                          />
                        </VCol>
                        <VCol v-if="editingVehicle.uninsured_auto.included" cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.uninsured_auto.limit"
                            label="Limit"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                        <VCol v-if="editingVehicle.uninsured_auto.included" cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.uninsured_auto.premium"
                            label="Premium"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VCol>

                <!-- Family Protection -->
                <VCol cols="12">
                  <VCard variant="outlined">
                    <VCardTitle class="text-subtitle-1">Family Protection Coverage</VCardTitle>
                    <VCardText>
                      <VRow>
                        <VCol cols="12" class="d-flex align-center">
                          <VCheckbox
                            v-model="editingVehicle.family_protection.included"
                            label="Include Family Protection Coverage"
                            density="compact"
                            hide-details
                          />
                        </VCol>
                        <VCol v-if="editingVehicle.family_protection.included" cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.family_protection.limit"
                            label="Limit"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                        <VCol v-if="editingVehicle.family_protection.included" cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.family_protection.premium"
                            label="Premium"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VCol>
              </VRow>
            </VWindowItem>

            <!-- Endorsements Tab -->
            <VWindowItem value="endorsements">
              <VAlert type="info" variant="tonal" class="mb-4">
                Add OPCF endorsements specific to this vehicle
              </VAlert>

              <VBtn
                color="primary"
                variant="tonal"
                prepend-icon="ri-add-line"
                class="mb-4"
                @click="addEndorsement"
              >
                Add Endorsement
              </VBtn>

              <VRow>
                <VCol
                  v-for="(endorsement, idx) in editingVehicle.endorsements"
                  :key="idx"
                  cols="12"
                >
                  <VCard variant="outlined">
                    <VCardText>
                      <VRow dense>
                        <VCol cols="12" md="3">
                          <VTextField
                            v-model="endorsement.code"
                            label="OPCF Code"
                            density="compact"
                            placeholder="e.g., OPCF 27"
                          />
                        </VCol>
                        <VCol cols="12" md="5">
                          <VTextField
                            v-model="endorsement.description"
                            label="Description"
                            density="compact"
                          />
                        </VCol>
                        <VCol cols="12" md="3">
                          <VTextField
                            v-model.number="endorsement.premium"
                            label="Premium"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                        <VCol cols="12" md="1" class="d-flex align-center justify-end">
                          <VBtn
                            icon
                            size="small"
                            variant="text"
                            color="error"
                            @click="removeEndorsement(idx)"
                          >
                            <VIcon>ri-delete-bin-line</VIcon>
                          </VBtn>
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VCol>

                <VCol v-if="!editingVehicle.endorsements || editingVehicle.endorsements.length === 0" cols="12">
                  <VAlert type="info" variant="tonal">
                    No endorsements added yet
                  </VAlert>
                </VCol>
              </VRow>
            </VWindowItem>
          </VWindow>
        </VCardText>

        <VCardActions>
          <VSpacer />
          <VBtn variant="text" @click="cancelEdit">
            Cancel
          </VBtn>
          <VBtn color="primary" @click="saveVehicle">
            Save
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { VEHICLE_USAGE_TYPES } from '@/types/auto-coverage'

const props = defineProps({
  modelValue: {
    type: Array,
    default: () => []
  },
  drivers: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['update:modelValue'])

// Local state
const localVehicles = ref([...props.modelValue])
const showDialog = ref(false)
const dialogTab = ref('details')
const editingIndex = ref(null)
const editingVehicle = ref({})

// Options
const vehicleTypes = [
  { label: 'Private Passenger', value: 'private_passenger' },
  { label: 'Commercial', value: 'commercial' },
  { label: 'Motorcycle', value: 'motorcycle' },
  { label: 'Trailer', value: 'trailer' },
  { label: 'Other', value: 'other' }
]

const usageTypes = VEHICLE_USAGE_TYPES

const ownershipTypes = [
  { label: 'Owned', value: 'owned' },
  { label: 'Leased', value: 'leased' },
  { label: 'Financed', value: 'financed' }
]

// Default physical damage coverages for new vehicle
const defaultPhysicalDamageCoverages = [
  { code: 'collision', name: 'Collision', included: false, limit: null, deductible: 500, premium: null },
  { code: 'comprehensive', name: 'Comprehensive', included: false, limit: null, deductible: 300, premium: null },
  { code: 'specified_perils', name: 'Specified Perils', included: false, limit: null, deductible: 300, premium: null },
  { code: 'all_perils', name: 'All Perils', included: false, limit: null, deductible: 500, premium: null }
]

// Default liability coverage
const defaultLiability = {
  limit: 1000000,
  premium: null
}

// Default accident benefits
const defaultAccidentBenefits = {
  type: 'Standard',
  medical_limit: 65000,
  income_limit: 400,
  premium: null
}

// Default DCPD
const defaultDCPD = {
  deductible: 0,
  premium: null
}

// Default uninsured auto
const defaultUninsuredAuto = {
  included: false,
  limit: 200000,
  premium: null
}

// Default family protection
const defaultFamilyProtection = {
  included: false,
  limit: 1000000,
  premium: null
}

// Driver options for select
const driverOptions = computed(() => {
  return props.drivers.map(d => ({
    label: d.name || 'Unnamed Driver',
    value: d.id
  }))
})

// Generate unique ID
const generateId = () => {
  return `vehicle-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
}

// Format display text
const formatVehicleType = (type) => {
  const found = vehicleTypes.find(t => t.value === type)
  return found ? found.label : type || 'Not specified'
}

const formatUsage = (usage) => {
  const found = usageTypes.find(t => t.value === usage)
  return found ? found.label : usage || 'Not specified'
}

const formatOwnership = (ownership) => {
  const found = ownershipTypes.find(t => t.value === ownership)
  return found ? found.label : ownership || 'Not specified'
}

// Add new vehicle
const addVehicle = () => {
  editingVehicle.value = {
    id: generateId(),
    vin: '',
    year: new Date().getFullYear(),
    make: '',
    model: '',
    trim: '',
    vehicle_type: 'private_passenger',
    usage: 'pleasure',
    annual_kilometers: 12000,
    ownership: 'owned',
    physical_damage_coverages: [...defaultPhysicalDamageCoverages],
    liability: { ...defaultLiability },
    accident_benefits: { ...defaultAccidentBenefits },
    dcpd: { ...defaultDCPD },
    uninsured_auto: { ...defaultUninsuredAuto },
    family_protection: { ...defaultFamilyProtection },
    endorsements: []
  }
  editingIndex.value = null
  dialogTab.value = 'details'
  showDialog.value = true
}

// Edit existing vehicle
const editVehicle = (index) => {
  const vehicle = { ...localVehicles.value[index] }
  
  // Ensure physical damage coverages exist
  if (!vehicle.physical_damage_coverages || vehicle.physical_damage_coverages.length === 0) {
    vehicle.physical_damage_coverages = [...defaultPhysicalDamageCoverages]
  }
  
  // Ensure liability exists
  if (!vehicle.liability) {
    vehicle.liability = { ...defaultLiability }
  }
  
  // Ensure accident benefits exists
  if (!vehicle.accident_benefits) {
    vehicle.accident_benefits = { ...defaultAccidentBenefits }
  }
  
  // Ensure DCPD exists
  if (!vehicle.dcpd) {
    vehicle.dcpd = { ...defaultDCPD }
  }
  
  // Ensure uninsured auto exists
  if (!vehicle.uninsured_auto) {
    vehicle.uninsured_auto = { ...defaultUninsuredAuto }
  }
  
  // Ensure family protection exists
  if (!vehicle.family_protection) {
    vehicle.family_protection = { ...defaultFamilyProtection }
  }
  
  // Ensure endorsements array exists
  if (!vehicle.endorsements) {
    vehicle.endorsements = []
  }
  
  editingVehicle.value = vehicle
  editingIndex.value = index
  dialogTab.value = 'details'
  showDialog.value = true
}

// Save vehicle
const saveVehicle = () => {
  if (editingIndex.value !== null) {
    // Update existing vehicle
    localVehicles.value[editingIndex.value] = { ...editingVehicle.value }
  } else {
    // Add new vehicle
    localVehicles.value.push({ ...editingVehicle.value })
  }
  
  emit('update:modelValue', localVehicles.value)
  showDialog.value = false
  editingVehicle.value = {}
  editingIndex.value = null
}

// Cancel edit
const cancelEdit = () => {
  showDialog.value = false
  editingVehicle.value = {}
  editingIndex.value = null
}

// Remove vehicle
const removeVehicle = (index) => {
  if (confirm('Are you sure you want to remove this vehicle?')) {
    localVehicles.value.splice(index, 1)
    emit('update:modelValue', localVehicles.value)
  }
}

// Add endorsement
const addEndorsement = () => {
  if (!editingVehicle.value.endorsements) {
    editingVehicle.value.endorsements = []
  }
  editingVehicle.value.endorsements.push({
    id: `endorsement-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
    code: '',
    description: '',
    premium: null
  })
}

// Remove endorsement
const removeEndorsement = (index) => {
  if (confirm('Are you sure you want to remove this endorsement?')) {
    editingVehicle.value.endorsements.splice(index, 1)
  }
}

// Watch for external changes
watch(() => props.modelValue, (newVal) => {
  localVehicles.value = [...newVal]
}, { deep: true })
</script>

<style scoped>
.text-mono {
  font-family: monospace;
  font-size: 0.875rem;
}
</style>

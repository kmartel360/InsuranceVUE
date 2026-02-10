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
            <VTab value="coverages">Coverages</VTab>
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

            <!-- Coverages Tab -->
            <VWindowItem value="coverages">
              <VAlert type="info" variant="tonal" class="mb-4">
                Select which coverages apply to this vehicle
              </VAlert>

              <VRow>
                <VCol
                  v-for="(coverage, idx) in editingVehicle.coverages"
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

// Default coverages for new vehicle
const defaultCoverages = [
  { code: 'collision', name: 'Collision', included: false, limit: null, deductible: 500, premium: null },
  { code: 'comprehensive', name: 'Comprehensive', included: false, limit: null, deductible: 300, premium: null },
  { code: 'specified_perils', name: 'Specified Perils', included: false, limit: null, deductible: 300, premium: null },
  { code: 'all_perils', name: 'All Perils', included: false, limit: null, deductible: 500, premium: null }
]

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
    coverages: [...defaultCoverages]
  }
  editingIndex.value = null
  dialogTab.value = 'details'
  showDialog.value = true
}

// Edit existing vehicle
const editVehicle = (index) => {
  const vehicle = { ...localVehicles.value[index] }
  
  // Ensure coverages exist
  if (!vehicle.coverages || vehicle.coverages.length === 0) {
    vehicle.coverages = [...defaultCoverages]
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

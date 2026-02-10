<template>
  <VCard>
    <VCardTitle class="d-flex align-center">
      <VIcon icon="ri-car-line" class="me-2" />
      Auto Coverage
      <VSpacer />
      <VBtn
        v-if="hasChanges"
        color="primary"
        :loading="saving"
        @click="saveCoverage"
      >
        <VIcon start icon="ri-save-line" />
        Save Changes
      </VBtn>
    </VCardTitle>

    <VDivider />

    <VTabs
      v-model="currentTab"
      color="primary"
      class="px-4"
    >
      <VTab value="drivers">
        <VIcon start icon="ri-user-line" />
        Drivers
        <VChip
          v-if="localCoverage.drivers && localCoverage.drivers.length > 0"
          size="small"
          class="ms-2"
        >
          {{ localCoverage.drivers.length }}
        </VChip>
      </VTab>
      <VTab value="vehicles">
        <VIcon start icon="ri-car-line" />
        Vehicles
        <VChip
          v-if="localCoverage.vehicles && localCoverage.vehicles.length > 0"
          size="small"
          class="ms-2"
        >
          {{ localCoverage.vehicles.length }}
        </VChip>
      </VTab>
      <VTab value="coverages">
        <VIcon start icon="ri-shield-check-line" />
        Coverages
      </VTab>
      <VTab value="endorsements">
        <VIcon start icon="ri-file-text-line" />
        Endorsements
        <VChip
          v-if="localCoverage.endorsements && localCoverage.endorsements.length > 0"
          size="small"
          class="ms-2"
        >
          {{ localCoverage.endorsements.length }}
        </VChip>
      </VTab>
    </VTabs>

    <VDivider />

    <VCardText>
      <VAlert
        v-if="error"
        type="error"
        variant="tonal"
        closable
        class="mb-4"
        @click:close="error = null"
      >
        {{ error }}
      </VAlert>

      <VAlert
        v-if="success"
        type="success"
        variant="tonal"
        closable
        class="mb-4"
        @click:close="success = null"
      >
        {{ success }}
      </VAlert>

      <VWindow v-model="currentTab">
        <!-- Drivers Tab -->
        <VWindowItem value="drivers">
          <DriversSection
            v-model="localCoverage.drivers"
            @update:model-value="markAsChanged"
          />
        </VWindowItem>

        <!-- Vehicles Tab -->
        <VWindowItem value="vehicles">
          <VehiclesSection
            v-model="localCoverage.vehicles"
            :drivers="localCoverage.drivers"
            @update:model-value="markAsChanged"
          />
        </VWindowItem>

        <!-- Coverages Tab -->
        <VWindowItem value="coverages">
          <CoveragesSection
            v-model="localCoverage.coverages"
            @update:model-value="markAsChanged"
          />
        </VWindowItem>

        <!-- Endorsements Tab -->
        <VWindowItem value="endorsements">
          <EndorsementsSection
            v-model="localCoverage.endorsements"
            :vehicles="localCoverage.vehicles"
            @update:model-value="markAsChanged"
          />
        </VWindowItem>
      </VWindow>
    </VCardText>

    <VDivider />

    <VCardActions>
      <VSpacer />
      <VBtn
        v-if="hasChanges"
        variant="text"
        @click="resetChanges"
      >
        Reset Changes
      </VBtn>
      <VBtn
        v-if="hasChanges"
        color="primary"
        :loading="saving"
        @click="saveCoverage"
      >
        Save Coverage
      </VBtn>
    </VCardActions>
  </VCard>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import axios from 'axios'
import DriversSection from './auto-coverage/DriversSection.vue'
import VehiclesSection from './auto-coverage/VehiclesSection.vue'
import CoveragesSection from './auto-coverage/CoveragesSection.vue'
import EndorsementsSection from './auto-coverage/EndorsementsSection.vue'

const props = defineProps({
  policyId: {
    type: Number,
    required: true
  }
})

const emit = defineEmits(['saved', 'error'])

// State
const currentTab = ref('drivers')
const loading = ref(false)
const saving = ref(false)
const error = ref(null)
const success = ref(null)
const hasChanges = ref(false)

// Default empty coverage structure
const defaultCoverage = {
  policy_id: props.policyId,
  drivers: [],
  vehicles: [],
  coverages: {
    liability: { limit: 1000000 },
    accident_benefits: { 
      type: 'standard',
      medical_limit: 65000,
      income_replacement: true
    },
    dcpd: { included: true }
  },
  endorsements: []
}

const localCoverage = ref({ ...defaultCoverage })
const originalCoverage = ref(null)

// Load existing coverage
const loadCoverage = async () => {
  loading.value = true
  error.value = null
  
  try {
    const response = await axios.get(`/api/policies/${props.policyId}/auto-coverage`)
    
    if (response.data && Object.keys(response.data).length > 0) {
      localCoverage.value = response.data
      originalCoverage.value = JSON.parse(JSON.stringify(response.data))
    } else {
      // No coverage exists yet, use defaults
      localCoverage.value = { ...defaultCoverage }
      originalCoverage.value = null
    }
    
    hasChanges.value = false
  } catch (err) {
    console.error('Failed to load auto coverage:', err)
    error.value = 'Failed to load auto coverage data'
    emit('error', err)
  } finally {
    loading.value = false
  }
}

// Save coverage
const saveCoverage = async () => {
  saving.value = true
  error.value = null
  success.value = null
  
  try {
    const payload = {
      ...localCoverage.value,
      policy_id: props.policyId
    }
    
    const response = await axios.post(`/api/policies/${props.policyId}/auto-coverage`, payload)
    
    localCoverage.value = response.data
    originalCoverage.value = JSON.parse(JSON.stringify(response.data))
    hasChanges.value = false
    success.value = 'Auto coverage saved successfully'
    
    emit('saved', response.data)
    
    // Clear success message after 3 seconds
    setTimeout(() => {
      success.value = null
    }, 3000)
  } catch (err) {
    console.error('Failed to save auto coverage:', err)
    
    if (err.response?.data?.details) {
      // Validation errors
      const details = err.response.data.details
      const errorMessages = Object.entries(details)
        .map(([field, msgs]) => `${field}: ${Array.isArray(msgs) ? msgs.join(', ') : msgs}`)
        .join('; ')
      error.value = `Validation errors: ${errorMessages}`
    } else {
      error.value = err.response?.data?.error || 'Failed to save auto coverage'
    }
    
    emit('error', err)
  } finally {
    saving.value = false
  }
}

// Reset to original
const resetChanges = () => {
  if (originalCoverage.value) {
    localCoverage.value = JSON.parse(JSON.stringify(originalCoverage.value))
  } else {
    localCoverage.value = { ...defaultCoverage }
  }
  hasChanges.value = false
  error.value = null
  success.value = null
}

// Mark as changed
const markAsChanged = () => {
  hasChanges.value = true
}

// Watch for changes
watch(localCoverage, () => {
  if (originalCoverage.value) {
    const current = JSON.stringify(localCoverage.value)
    const original = JSON.stringify(originalCoverage.value)
    hasChanges.value = current !== original
  }
}, { deep: true })

onMounted(() => {
  loadCoverage()
})

// Expose methods for parent component
defineExpose({
  loadCoverage,
  saveCoverage,
  resetChanges
})
</script>

<style scoped>
.v-tab {
  text-transform: none;
}
</style>

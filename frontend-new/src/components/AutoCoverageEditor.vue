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

<script setup lang="ts">
import { ref, watch, onMounted, type Ref } from 'vue'
import axios from 'axios'
import DriversSection from './auto-coverage/DriversSection.vue'
import VehiclesSection from './auto-coverage/VehiclesSection.vue'

// Import types from types/index.ts
import type { Driver, Vehicle } from '@/types'

interface AutoCoverage {
  policy_id: number
  drivers: Driver[]
  vehicles: Vehicle[]
}

interface Props {
  policyId: number
}

interface Emits {
  (e: 'saved', data: AutoCoverage): void
  (e: 'error', error: any): void
}

const props = defineProps<Props>()

const emit = defineEmits<Emits>()

// State
const currentTab: Ref<string> = ref('drivers')
const loading: Ref<boolean> = ref(false)
const saving: Ref<boolean> = ref(false)
const error: Ref<string | null> = ref(null)
const success: Ref<string | null> = ref(null)
const hasChanges: Ref<boolean> = ref(false)

// Default empty coverage structure
const defaultCoverage: AutoCoverage = {
  policy_id: props.policyId,
  drivers: [],
  vehicles: []
}

const localCoverage: Ref<AutoCoverage> = ref({ ...defaultCoverage })
const originalCoverage: Ref<AutoCoverage | null> = ref(null)

// Load existing coverage
const loadCoverage = async (): Promise<void> => {
  loading.value = true
  error.value = null
  
  try {
    const response = await axios.get<AutoCoverage>(`/api/policies/${props.policyId}/auto-coverage`)
    
    if (response.data && Object.keys(response.data).length > 0) {
      localCoverage.value = response.data
      originalCoverage.value = JSON.parse(JSON.stringify(response.data))
    } else {
      // No coverage exists yet, use defaults
      localCoverage.value = { ...defaultCoverage }
      originalCoverage.value = null
    }
    
    hasChanges.value = false
  } catch (err: any) {
    console.error('Failed to load auto coverage:', err)
    error.value = 'Failed to load auto coverage data'
    emit('error', err)
  } finally {
    loading.value = false
  }
}

// Save coverage
const saveCoverage = async (): Promise<void> => {
  saving.value = true
  error.value = null
  success.value = null
  
  try {
    const payload: AutoCoverage = {
      ...localCoverage.value,
      policy_id: props.policyId
    }
    
    const response = await axios.post<AutoCoverage>(`/api/policies/${props.policyId}/auto-coverage`, payload)
    
    localCoverage.value = response.data
    originalCoverage.value = JSON.parse(JSON.stringify(response.data))
    hasChanges.value = false
    success.value = 'Auto coverage saved successfully'
    
    emit('saved', response.data)
    
    // Clear success message after 3 seconds
    setTimeout(() => {
      success.value = null
    }, 3000)
  } catch (err: any) {
    console.error('Failed to save auto coverage:', err)
    
    if (err.response?.data?.details) {
      // Validation errors
      const details = err.response.data.details
      const errorMessages = Object.entries(details)
        .map(([field, msgs]: [string, any]) => `${field}: ${Array.isArray(msgs) ? msgs.join(', ') : msgs}`)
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
const resetChanges = (): void => {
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
const markAsChanged = (): void => {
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

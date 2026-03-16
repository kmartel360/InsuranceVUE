<template>
  <div>
    <div class="d-flex align-center justify-space-between mb-4">
      <div>
        <h3 class="text-headline-small">Drivers</h3>
        <p class="text-body-small text-medium-emphasis">
          Manage drivers covered under this auto policy
        </p>
      </div>
      <VBtn
        color="primary"
        prepend-icon="lucide:plus"
        @click="addDriver"
      >
        Add Driver
      </VBtn>
    </div>

    <VAlert
      v-if="localDrivers.length === 0"
      type="info"
      variant="tonal"
      class="mb-4"
    >
      No drivers added yet. Click "Add Driver" to get started.
    </VAlert>

    <VRow>
      <VCol
        v-for="(driver, index) in localDrivers"
        :key="driver.id || index"
        cols="12"
      >
        <VCard variant="outlined">
          <VCardTitle class="d-flex align-center">
            <VIcon icon="lucide:user" class="me-2" />
            {{ driver.name || 'Unnamed Driver' }}
            <VChip
              v-if="driver.is_principal"
              size="small"
              color="primary"
              class="ms-2"
            >
              Principal
            </VChip>
            <VSpacer />
            <VBtn
              icon="lucide:pencil"
              size="small"
              variant="text"
              @click="editDriver(index)"
            />
            <VBtn
              icon="lucide:trash-2"
              size="small"
              variant="text"
              color="error"
              @click="removeDriver(index)"
            />
          </VCardTitle>

          <VCardText>
            <VRow density="compact">
              <VCol cols="12" sm="6" md="4">
                <div class="text-body-small text-medium-emphasis">Date of Birth</div>
                <div>{{ driver.date_of_birth || 'Not specified' }}</div>
              </VCol>
              <VCol cols="12" sm="6" md="4">
                <div class="text-body-small text-medium-emphasis">License Number</div>
                <div>{{ driver.license_number || 'Not specified' }}</div>
              </VCol>
              <VCol cols="12" sm="6" md="4">
                <div class="text-body-small text-medium-emphasis">License Class</div>
                <div>{{ driver.license_class || 'Not specified' }}</div>
              </VCol>
              <VCol cols="12" sm="6" md="4">
                <div class="text-body-small text-medium-emphasis">Years Licensed</div>
                <div>{{ driver.years_licensed !== undefined ? driver.years_licensed : 'Not specified' }}</div>
              </VCol>
              <VCol cols="12" sm="6" md="4">
                <div class="text-body-small text-medium-emphasis">Relationship</div>
                <div>{{ driver.relationship || 'Not specified' }}</div>
              </VCol>
              <VCol v-if="driver.claims_history && driver.claims_history.length > 0" cols="12">
                <div class="text-body-small text-medium-emphasis mb-1">Claims/Convictions</div>
                <VChip
                  v-for="(claim, idx) in driver.claims_history"
                  :key="idx"
                  size="small"
                  :color="claim.type === 'conviction' ? 'error' : 'warning'"
                  class="me-1 mb-1"
                >
                  {{ claim.type }}: {{ claim.description }}
                </VChip>
              </VCol>
            </VRow>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Driver Dialog -->
    <VDialog
      v-model="showDialog"
      max-width="800"
      persistent
    >
      <VCard>
        <VCardTitle>
          {{ editingIndex !== null ? 'Edit Driver' : 'Add Driver' }}
        </VCardTitle>

        <VCardText>
          <VRow>
            <VCol cols="12" md="6">
              <VTextField
                v-model="editingDriver.name"
                label="Full Legal Name"
                prepend-inner-icon="lucide:user"
                density="compact"
              />
            </VCol>

            <VCol cols="12" md="6">
              <VTextField
                v-model="editingDriver.date_of_birth"
                label="Date of Birth"
                type="date"
                prepend-inner-icon="lucide:calendar"
                density="compact"
              />
            </VCol>

            <VCol cols="12" md="6">
              <VTextField
                v-model="editingDriver.license_number"
                label="License Number"
                prepend-inner-icon="lucide:credit-card"
                density="compact"
              />
            </VCol>

            <VCol cols="12" md="6">
              <VSelect
                v-model="editingDriver.license_class"
                label="License Class"
                :items="licenseClasses"
                item-title="label"
                item-value="value"
                prepend-inner-icon="lucide:map"
                density="compact"
              />
            </VCol>

            <VCol cols="12" md="6">
              <VTextField
                v-model.number="editingDriver.years_licensed"
                label="Years Licensed"
                type="number"
                min="0"
                max="100"
                prepend-inner-icon="lucide:clock"
                density="compact"
              />
            </VCol>

            <VCol cols="12" md="6">
              <VSelect
                v-model="editingDriver.relationship"
                label="Relationship"
                :items="relationshipTypes"
                item-title="label"
                item-value="value"
                prepend-inner-icon="lucide:users"
                density="compact"
              />
            </VCol>

            <VCol cols="12" md="4">
              <VSelect
                v-model="editingDriver.gender"
                label="Gender"
                :items="genderOptions"
                density="compact"
                clearable
              />
            </VCol>

            <VCol cols="12" md="4">
              <VTextField
                v-model="editingDriver.marital_status"
                label="Marital Status"
                density="compact"
              />
            </VCol>

            <VCol cols="12" md="4">
              <VTextField
                v-model="editingDriver.occupation"
                label="Occupation"
                density="compact"
              />
            </VCol>

            <VCol cols="12">
              <VCheckbox
                v-model="editingDriver.is_principal"
                label="Principal Driver"
                density="compact"
                hide-details
              />
            </VCol>

            <VCol cols="12">
              <VTextarea
                v-model="editingDriver.notes"
                label="Notes"
                rows="2"
                density="compact"
              />
            </VCol>
          </VRow>
        </VCardText>

        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="cancelEdit"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            @click="saveDriver"
          >
            Save
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, type Ref } from 'vue'
import { LICENSE_CLASSES, RELATIONSHIP_TYPES } from '@/types/auto-coverage'
import type { Driver } from '@/types'

interface Props {
  modelValue?: Driver[]
}

interface Emits {
  (e: 'update:modelValue', value: Driver[]): void
}

const props = withDefaults(defineProps<Props>(), {
  modelValue: () => [],
})

const emit = defineEmits<Emits>()

interface GenderOption {
  title: string
  value: string
}

// Local state
const localDrivers: Ref<Driver[]> = ref([...props.modelValue])
const showDialog: Ref<boolean> = ref(false)
const editingIndex: Ref<number | null> = ref(null)
const editingDriver: Ref<Partial<Driver>> = ref({})

// Options
const licenseClasses = LICENSE_CLASSES
const relationshipTypes = RELATIONSHIP_TYPES
const genderOptions: GenderOption[] = [
  { title: 'Male', value: 'M' },
  { title: 'Female', value: 'F' },
  { title: 'Non-binary', value: 'X' },
  { title: 'Prefer not to say', value: 'prefer_not_to_say' }
]

// Generate unique ID
const generateId = (): string => {
  return `driver-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
}

// Add new driver
const addDriver = (): void => {
  editingDriver.value = {
    id: generateId(),
    name: '',
    date_of_birth: '',
    license_number: '',
    license_class: 'G',
    years_licensed: 0,
    is_principal: localDrivers.value.length === 0, // First driver is principal by default
    relationship: 'self',
    claims_history: []
  }
  editingIndex.value = null
  showDialog.value = true
}

// Edit existing driver
const editDriver = (index: number): void => {
  editingDriver.value = { ...localDrivers.value[index] }
  editingIndex.value = index
  showDialog.value = true
}

// Save driver
const saveDriver = (): void => {
  if (editingIndex.value !== null) {
    // Update existing driver
    localDrivers.value[editingIndex.value] = { ...editingDriver.value } as Driver
  } else {
    // Add new driver
    localDrivers.value.push({ ...editingDriver.value } as Driver)
  }
  
  emit('update:modelValue', localDrivers.value)
  showDialog.value = false
  editingDriver.value = {}
  editingIndex.value = null
}

// Cancel edit
const cancelEdit = (): void => {
  showDialog.value = false
  editingDriver.value = {}
  editingIndex.value = null
}

// Remove driver
const removeDriver = (index: number): void => {
  if (confirm('Are you sure you want to remove this driver?')) {
    localDrivers.value.splice(index, 1)
    emit('update:modelValue', localDrivers.value)
  }
}

// Watch for external changes
watch(() => props.modelValue, (newVal: Driver[]) => {
  localDrivers.value = [...newVal]
}, { deep: true })
</script>

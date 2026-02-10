<template>
  <div>
    <div class="d-flex align-center justify-space-between mb-4">
      <div>
        <h3 class="text-h6">Policy Endorsements (OPCF Forms)</h3>
        <p class="text-caption text-medium-emphasis">
          Add OPCF endorsements and specify which vehicles they apply to
        </p>
      </div>
      <VBtn color="primary" prepend-icon="ri-add-line" @click="addEndorsement">
        Add Endorsement
      </VBtn>
    </div>

    <!-- Quick Add Common Endorsements -->
    <VCard variant="outlined" class="mb-4">
      <VCardTitle class="text-subtitle-2">Quick Add Common Endorsements</VCardTitle>
      <VCardText>
        <div class="d-flex flex-wrap ga-2">
          <VBtn
            v-for="opcf in commonOPCF"
            :key="opcf.code"
            size="small"
            variant="outlined"
            @click="quickAddEndorsement(opcf)"
          >
            {{ opcf.code }} - {{ opcf.name }}
          </VBtn>
        </div>
      </VCardText>
    </VCard>

    <!-- No Endorsements Message -->
    <VAlert v-if="localEndorsements.length === 0" type="info" variant="tonal" class="mb-4">
      No endorsements added yet. Use the "Add Endorsement" button or quick-add buttons above.
    </VAlert>

    <!-- Endorsements List -->
    <VRow v-else>
      <VCol v-for="endorsement in localEndorsements" :key="endorsement.id" cols="12" md="6" lg="4">
        <VCard variant="outlined">
          <VCardTitle class="d-flex align-center">
            <span>{{ endorsement.opcf_code }}</span>
            <VSpacer />
            <VChip
              v-if="endorsement.active"
              size="small"
              color="success"
              variant="flat"
            >
              Active
            </VChip>
            <VChip
              v-else
              size="small"
              color="default"
              variant="outlined"
            >
              Inactive
            </VChip>
          </VCardTitle>
          <VCardSubtitle>{{ endorsement.name }}</VCardSubtitle>
          <VCardText>
            <div class="mb-2">
              <strong>Applies To:</strong>
              <VChip size="small" class="ms-2">
                {{ formatAppliesTo(endorsement) }}
              </VChip>
            </div>
            <div v-if="endorsement.description" class="text-caption mb-2">
              {{ endorsement.description }}
            </div>
            <div v-if="endorsement.premium" class="mb-1">
              <strong>Premium:</strong> ${{ endorsement.premium }}
            </div>
            <div v-if="endorsement.limit" class="mb-1">
              <strong>Limit:</strong> ${{ endorsement.limit }}
            </div>
          </VCardText>
          <VCardActions>
            <VBtn size="small" variant="text" @click="editEndorsement(endorsement)">
              <VIcon icon="ri-edit-line" start />
              Edit
            </VBtn>
            <VBtn size="small" variant="text" color="error" @click="removeEndorsement(endorsement.id)">
              <VIcon icon="ri-delete-bin-line" start />
              Delete
            </VBtn>
          </VCardActions>
        </VCard>
      </VCol>
    </VRow>

    <!-- Add/Edit Dialog -->
    <VDialog v-model="dialog" max-width="700px" persistent>
      <VCard>
        <VCardTitle>
          <span class="text-h6">{{ editingId ? 'Edit' : 'Add' }} Endorsement</span>
        </VCardTitle>
        <VCardText>
          <VRow>
            <VCol cols="12" md="6">
              <VTextField
                v-model="editingEndorsement.opcf_code"
                label="OPCF Code"
                density="compact"
                placeholder="e.g., OPCF 20"
                prepend-inner-icon="ri-file-text-line"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VTextField
                v-model="editingEndorsement.name"
                label="Endorsement Name"
                density="compact"
                placeholder="e.g., Loss of Use"
              />
            </VCol>
            <VCol cols="12">
              <VTextarea
                v-model="editingEndorsement.description"
                label="Description"
                density="compact"
                rows="2"
                placeholder="Brief description of coverage"
              />
            </VCol>
            <VCol cols="12">
              <VRadioGroup v-model="appliesTo" inline density="compact" hide-details>
                <VRadio label="All Vehicles" value="all" />
                <VRadio label="Specific Vehicles" value="specific" :disabled="vehicles.length === 0" />
              </VRadioGroup>
            </VCol>
            <VCol v-if="appliesTo === 'specific'" cols="12">
              <VSelect
                v-model="selectedVehicles"
                label="Select Vehicles"
                :items="vehicleOptions"
                item-title="label"
                item-value="value"
                multiple
                chips
                density="compact"
                prepend-inner-icon="ri-car-line"
              >
                <template #selection="{ item, index }">
                  <VChip v-if="index < 2" size="small">
                    {{ item.title }}
                  </VChip>
                  <span v-if="index === 2" class="text-caption text-medium-emphasis ms-2">
                    (+{{ selectedVehicles.length - 2 }} others)
                  </span>
                </template>
              </VSelect>
            </VCol>
            <VCol cols="12" md="6">
              <VTextField
                v-model.number="editingEndorsement.premium"
                label="Premium"
                type="number"
                min="0"
                prefix="$"
                density="compact"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VTextField
                v-model.number="editingEndorsement.limit"
                label="Coverage Limit"
                type="number"
                min="0"
                prefix="$"
                density="compact"
              />
            </VCol>
            <VCol cols="12">
              <VCheckbox
                v-model="editingEndorsement.active"
                label="Endorsement is Active"
                density="compact"
                hide-details
              />
            </VCol>
          </VRow>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn variant="text" @click="cancelEdit">
            Cancel
          </VBtn>
          <VBtn color="primary" variant="flat" @click="saveEndorsement">
            Save
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { COMMON_OPCF_CODES } from '@/types/auto-coverage'

const props = defineProps({
  modelValue: {
    type: Array,
    default: () => []
  },
  vehicles: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['update:modelValue'])

const localEndorsements = ref([...props.modelValue])
const dialog = ref(false)
const editingId = ref(null)
const editingEndorsement = ref({})
const appliesTo = ref('all')
const selectedVehicles = ref([])

// Common OPCF codes for quick add
const commonOPCF = COMMON_OPCF_CODES

// Vehicle options for select
const vehicleOptions = computed(() => {
  return props.vehicles.map(v => ({
    label: `${v.year} ${v.make} ${v.model} (${v.vin})`,
    value: v.id
  }))
})

// Helper function to generate unique IDs
function generateId() {
  return 'endorsement_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9)
}

// Format applies_to display
function formatAppliesTo(endorsement) {
  if (endorsement.applies_to === 'all' || !endorsement.applies_to) {
    return 'All Vehicles'
  }
  if (Array.isArray(endorsement.applies_to) && endorsement.applies_to.length > 0) {
    return `${endorsement.applies_to.length} Vehicle${endorsement.applies_to.length > 1 ? 's' : ''}`
  }
  return 'Not Specified'
}

// Add endorsement
function addEndorsement() {
  editingId.value = null
  editingEndorsement.value = {
    opcf_code: '',
    name: '',
    description: '',
    premium: null,
    limit: null,
    active: true
  }
  appliesTo.value = 'all'
  selectedVehicles.value = []
  dialog.value = true
}

// Quick add endorsement with preset values
function quickAddEndorsement(opcf) {
  editingId.value = null
  editingEndorsement.value = {
    opcf_code: opcf.code,
    name: opcf.name,
    description: opcf.description || '',
    premium: null,
    limit: null,
    active: true
  }
  appliesTo.value = 'all'
  selectedVehicles.value = []
  dialog.value = true
}

// Edit endorsement
function editEndorsement(endorsement) {
  editingId.value = endorsement.id
  editingEndorsement.value = { ...endorsement }
  
  // Determine applies_to setting
  if (endorsement.applies_to === 'all' || !endorsement.applies_to) {
    appliesTo.value = 'all'
    selectedVehicles.value = []
  } else if (Array.isArray(endorsement.applies_to)) {
    appliesTo.value = 'specific'
    selectedVehicles.value = [...endorsement.applies_to]
  } else {
    appliesTo.value = 'all'
    selectedVehicles.value = []
  }
  
  dialog.value = true
}

// Save endorsement
function saveEndorsement() {
  const endorsement = {
    ...editingEndorsement.value,
    applies_to: appliesTo.value === 'all' ? 'all' : selectedVehicles.value
  }
  
  if (editingId.value) {
    // Update existing
    const index = localEndorsements.value.findIndex(e => e.id === editingId.value)
    if (index !== -1) {
      endorsement.id = editingId.value
      localEndorsements.value[index] = endorsement
    }
  } else {
    // Add new
    endorsement.id = generateId()
    localEndorsements.value.push(endorsement)
  }
  
  emit('update:modelValue', localEndorsements.value)
  cancelEdit()
}

// Cancel edit
function cancelEdit() {
  dialog.value = false
  editingId.value = null
  editingEndorsement.value = {}
  appliesTo.value = 'all'
  selectedVehicles.value = []
}

// Remove endorsement
function removeEndorsement(id) {
  if (confirm('Remove this endorsement?')) {
    localEndorsements.value = localEndorsements.value.filter(e => e.id !== id)
    emit('update:modelValue', localEndorsements.value)
  }
}

// Watch for external changes
watch(() => props.modelValue, (newVal) => {
  localEndorsements.value = [...newVal]
}, { deep: true })
</script>

<template>
  <div>
    <h3 class="text-h6 mb-4">Policy-Level Coverages</h3>
    <p class="text-caption text-medium-emphasis mb-6">
      Configure coverages that apply to all vehicles on this policy
    </p>

    <VRow>
      <!-- Liability Coverage -->
      <VCol cols="12">
        <VCard variant="outlined">
          <VCardTitle class="bg-primary-lighten-5">
            <VIcon icon="ri-shield-check-line" class="me-2" />
            Third Party Liability
            <VChip size="small" color="error" class="ms-2">Required</VChip>
          </VCardTitle>
          <VCardText>
            <VRow>
              <VCol cols="12" md="6">
                <VSelect
                  v-model="localCoverages.liability.limit"
                  label="Liability Limit"
                  :items="liabilityLimits"
                  item-title="label"
                  item-value="value"
                  prepend-inner-icon="ri-money-dollar-circle-line"
                  density="compact"
                />
              </VCol>
              <VCol cols="12" md="6">
                <VTextField
                  v-model.number="localCoverages.liability.premium"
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

      <!-- Accident Benefits -->
      <VCol cols="12">
        <VCard variant="outlined">
          <VCardTitle class="bg-primary-lighten-5">
            <VIcon icon="ri-heart-pulse-line" class="me-2" />
            Accident Benefits
            <VChip size="small" color="error" class="ms-2">Required</VChip>
          </VCardTitle>
          <VCardText>
            <VRow>
              <VCol cols="12" md="4">
                <VSelect
                  v-model="localCoverages.accident_benefits.type"
                  label="Coverage Type"
                  :items="accidentBenefitsTypes"
                  item-title="label"
                  item-value="value"
                  density="compact"
                />
              </VCol>
              <VCol cols="12" md="4">
                <VTextField
                  v-model.number="localCoverages.accident_benefits.medical_limit"
                  label="Medical/Rehab Limit"
                  type="number"
                  min="0"
                  prefix="$"
                  density="compact"
                />
              </VCol>
              <VCol cols="12" md="4">
                <VTextField
                  v-model.number="localCoverages.accident_benefits.premium"
                  label="Premium"
                  type="number"
                  min="0"
                  prefix="$"
                  density="compact"
                />
              </VCol>
              <VCol cols="12">
                <VCheckbox
                  v-model="localCoverages.accident_benefits.income_replacement"
                  label="Income Replacement Benefits"
                  density="compact"
                  hide-details
                />
              </VCol>
            </VRow>
          </VCardText>
        </VCard>
      </VCol>

      <!-- DCPD -->
      <VCol cols="12">
        <VCard variant="outlined">
          <VCardTitle class="bg-primary-lighten-5">
            <VIcon icon="ri-shield-line" class="me-2" />
            Direct Compensation Property Damage (DCPD)
            <VChip size="small" color="error" class="ms-2">Required in Ontario</VChip>
          </VCardTitle>
          <VCardText>
            <VRow>
              <VCol cols="12" md="4">
                <VCheckbox
                  v-model="localCoverages.dcpd.included"
                  label="Include DCPD Coverage"
                  density="compact"
                  hide-details
                  disabled
                  :model-value="true"
                />
              </VCol>
              <VCol cols="12" md="4">
                <VTextField
                  v-model.number="localCoverages.dcpd.deductible"
                  label="Deductible"
                  type="number"
                  min="0"
                  prefix="$"
                  density="compact"
                />
              </VCol>
              <VCol cols="12" md="4">
                <VTextField
                  v-model.number="localCoverages.dcpd.premium"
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

      <!-- Uninsured Automobile -->
      <VCol cols="12">
        <VCard variant="outlined">
          <VCardTitle>
            <VIcon icon="ri-car-washing-line" class="me-2" />
            Uninsured Automobile Coverage
            <VChip size="small" color="info" variant="outlined" class="ms-2">Optional</VChip>
          </VCardTitle>
          <VCardText>
            <VRow>
              <VCol cols="12" md="4">
                <VCheckbox
                  v-model="localCoverages.uninsured_auto.included"
                  label="Include Coverage"
                  density="compact"
                  hide-details
                />
              </VCol>
              <VCol v-if="localCoverages.uninsured_auto.included" cols="12" md="4">
                <VTextField
                  v-model.number="localCoverages.uninsured_auto.limit"
                  label="Limit"
                  type="number"
                  min="0"
                  prefix="$"
                  density="compact"
                />
              </VCol>
              <VCol v-if="localCoverages.uninsured_auto.included" cols="12" md="4">
                <VTextField
                  v-model.number="localCoverages.uninsured_auto.premium"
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

      <!-- Family Protection (SEF 44) -->
      <VCol cols="12">
        <VCard variant="outlined">
          <VCardTitle>
            <VIcon icon="ri-parent-line" class="me-2" />
            Family Protection Coverage (SEF 44)
            <VChip size="small" color="info" variant="outlined" class="ms-2">Optional</VChip>
          </VCardTitle>
          <VCardText>
            <VRow>
              <VCol cols="12" md="4">
                <VCheckbox
                  v-model="localCoverages.family_protection.included"
                  label="Include Coverage"
                  density="compact"
                  hide-details
                />
              </VCol>
              <VCol v-if="localCoverages.family_protection.included" cols="12" md="4">
                <VTextField
                  v-model.number="localCoverages.family_protection.limit"
                  label="Limit"
                  type="number"
                  min="0"
                  prefix="$"
                  density="compact"
                />
              </VCol>
              <VCol v-if="localCoverages.family_protection.included" cols="12" md="4">
                <VTextField
                  v-model.number="localCoverages.family_protection.premium"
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
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { LIABILITY_LIMITS } from '@/types/auto-coverage'

const props = defineProps({
  modelValue: {
    type: Object,
    default: () => ({
      liability: { limit: 1000000 },
      accident_benefits: {
        type: 'standard',
        medical_limit: 65000,
        income_replacement: true
      },
      dcpd: { included: true }
    })
  }
})

const emit = defineEmits(['update:modelValue'])

// Initialize localCoverages with default values
const localCoverages = ref({
  liability: {
    limit: 1000000,
    premium: null,
    ...props.modelValue.liability
  },
  accident_benefits: {
    type: 'standard',
    medical_limit: 65000,
    income_replacement: true,
    premium: null,
    ...props.modelValue.accident_benefits
  },
  dcpd: {
    included: true,
    deductible: null,
    premium: null,
    ...props.modelValue.dcpd
  },
  uninsured_auto: {
    included: false,
    limit: null,
    premium: null,
    ...props.modelValue.uninsured_auto
  },
  family_protection: {
    included: false,
    limit: null,
    premium: null,
    ...props.modelValue.family_protection
  },
  additional: props.modelValue.additional || []
})

// Options
const liabilityLimits = LIABILITY_LIMITS

const accidentBenefitsTypes = [
  { label: 'Standard', value: 'standard' },
  { label: 'Increased Medical', value: 'increased_medical' },
  { label: 'Optional Enhanced', value: 'optional_enhanced' }
]

// Emit changes
watch(localCoverages, (newVal) => {
  emit('update:modelValue', newVal)
}, { deep: true })

// Watch for external changes
watch(() => props.modelValue, (newVal) => {
  localCoverages.value = {
    liability: { limit: 1000000, premium: null, ...newVal.liability },
    accident_benefits: {
      type: 'standard',
      medical_limit: 65000,
      income_replacement: true,
      premium: null,
      ...newVal.accident_benefits
    },
    dcpd: { included: true, deductible: null, premium: null, ...newVal.dcpd },
    uninsured_auto: {
      included: false,
      limit: null,
      premium: null,
      ...newVal.uninsured_auto
    },
    family_protection: {
      included: false,
      limit: null,
      premium: null,
      ...newVal.family_protection
    },
    additional: newVal.additional || []
  }
}, { deep: true })
</script>

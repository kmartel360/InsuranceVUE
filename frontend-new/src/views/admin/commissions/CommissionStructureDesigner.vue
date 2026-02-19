<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import commissionsApi, { type CreateStructureRequest, type UpdateStructureRequest } from '@/services/commissionsApi'
import organizationsApi from '@/services/organizationsApi'
import type { CommissionStructure, Branch, TransactionType } from '@/types'

const router = useRouter()
const route = useRoute()

// State
const loading = ref(false)
const saving = ref(false)
const structure = ref<Partial<CommissionStructure>>({
  code: '',
  name: '',
  brokerage_percentage: 10,
  branch_percentage: 25,
  user_percentage: 65,
  is_active: true,
  is_default: false,
  transaction_types: '',
})

const branches = ref<Branch[]>([])
const selectedTransactionTypes = ref<TransactionType[]>([])

// Available transaction types
const transactionTypeOptions: { value: TransactionType; title: string; description: string }[] = [
  { value: 'NBS', title: 'New Business', description: 'New policies sold' },
  { value: 'RWL', title: 'Renewal', description: 'Policy renewals' },
  { value: 'END', title: 'Endorsement', description: 'Policy changes' },
  { value: 'CNC', title: 'Cancellation', description: 'Policy cancellations' },
  { value: 'CHG', title: 'Change', description: 'Mid-term changes' },
]

// Computed
const isEditMode = computed(() => !!route.params.id)

const totalPercentage = computed(() => {
  return (
    (structure.value.brokerage_percentage || 0) +
    (structure.value.branch_percentage || 0) +
    (structure.value.user_percentage || 0)
  )
})

const isValidPercentage = computed(() => {
  return Math.abs(totalPercentage.value - 100) < 0.01 // Allow for floating point errors
})

const percentageColor = computed(() => {
  if (isValidPercentage.value) return 'success'
  return 'error'
})

const canSave = computed(() => {
  return (
    structure.value.code &&
    structure.value.name &&
    isValidPercentage.value &&
    !saving.value
  )
})

// Calculate preview commission for example premium
const examplePremium = ref(10000)
const exampleRate = ref(12.5)

const previewCommission = computed(() => {
  const premium = examplePremium.value || 0
  const rate = (exampleRate.value || 0) / 100
  const total = premium * rate
  const brokerage = total * ((structure.value.brokerage_percentage || 0) / 100)
  const branch = total * ((structure.value.branch_percentage || 0) / 100)
  const user = total * ((structure.value.user_percentage || 0) / 100)
  
  return {
    total: total.toFixed(2),
    brokerage: brokerage.toFixed(2),
    branch: branch.toFixed(2),
    user: user.toFixed(2),
  }
})

// Methods
const fetchBranches = async () => {
  try {
    const response = await organizationsApi.getBranches({ is_active: true })
    branches.value = response.data
  } catch (error) {
    console.error('Error fetching branches:', error)
  }
}

const fetchStructure = async (id: number) => {
  loading.value = true
  try {
    const response = await commissionsApi.getStructure(id)
    structure.value = response.structure
    
    // Parse transaction types
    if (structure.value.transaction_types) {
      selectedTransactionTypes.value = structure.value.transaction_types
        .split(',')
        .map(t => t.trim() as TransactionType)
    }
  } catch (error: any) {
    console.error('Error fetching structure:', error)
  } finally {
    loading.value = false
  }
}

const handleSave = async () => {
  if (!canSave.value) return

  saving.value = true
  try {
    // Build transaction_types string
    const transactionTypesString = selectedTransactionTypes.value.length > 0
      ? selectedTransactionTypes.value.join(',')
      : undefined

    if (isEditMode.value) {
      const data: UpdateStructureRequest = {
        code: structure.value.code,
        name: structure.value.name,
        brokerage_percentage: structure.value.brokerage_percentage,
        branch_percentage: structure.value.branch_percentage,
        user_percentage: structure.value.user_percentage,
        effective_date: structure.value.effective_date,
        end_date: structure.value.end_date,
        transaction_types: selectedTransactionTypes.value,
        is_active: structure.value.is_active,
        is_default: structure.value.is_default,
        user_id: structure.value.user_id,
        branch_id: structure.value.branch_id,
        notes: structure.value.notes,
      }
      await commissionsApi.updateStructure(Number(route.params.id), data)
    } else {
      const data: CreateStructureRequest = {
        code: structure.value.code!,
        name: structure.value.name!,
        brokerage_percentage: structure.value.brokerage_percentage!,
        branch_percentage: structure.value.branch_percentage!,
        user_percentage: structure.value.user_percentage!,
        effective_date: structure.value.effective_date,
        end_date: structure.value.end_date,
        transaction_types: selectedTransactionTypes.value,
        is_active: structure.value.is_active,
        is_default: structure.value.is_default,
        user_id: structure.value.user_id,
        branch_id: structure.value.branch_id,
        notes: structure.value.notes,
      }
      await commissionsApi.createStructure(data)
    }

    router.push('/admin/commissions/structures')
  } catch (error: any) {
    console.error('Error saving structure:', error)
    // TODO: Show error notification
  } finally {
    saving.value = false
  }
}

const handleCancel = () => {
  router.back()
}

const autoBalance = () => {
  // Auto-balance to make total 100%
  const brokerage = structure.value.brokerage_percentage || 0
  const branch = structure.value.branch_percentage || 0
  const user = structure.value.user_percentage || 0
  const current = brokerage + branch + user
  
  if (current > 0) {
    const factor = 100 / current
    structure.value.brokerage_percentage = Math.round(brokerage * factor * 100) / 100
    structure.value.branch_percentage = Math.round(branch * factor * 100) / 100
    structure.value.user_percentage = Math.round(user * factor * 100) / 100
    
    // Fix rounding errors
    const newTotal = structure.value.brokerage_percentage + structure.value.branch_percentage + structure.value.user_percentage
    if (newTotal !== 100) {
      structure.value.user_percentage += (100 - newTotal)
      structure.value.user_percentage = Math.round(structure.value.user_percentage * 100) / 100
    }
  }
}

// Lifecycle
onMounted(() => {
  fetchBranches()
  if (isEditMode.value) {
    fetchStructure(Number(route.params.id))
  }
})
</script>

<template>
  <div>
    <!-- Header -->
    <VRow>
      <VCol cols="12">
        <div class="mb-6">
          <h2 class="text-h4 font-weight-bold mb-1">
            {{ isEditMode ? 'Edit' : 'Create' }} Commission Structure
          </h2>
          <p class="text-body-1 text-medium-emphasis">
            Design how commissions are split between brokerage, branch, and agent
          </p>
        </div>
      </VCol>
    </VRow>

    <!-- Loading State -->
    <VRow v-if="loading">
      <VCol cols="12">
        <div class="text-center py-12">
          <VProgressCircular
            indeterminate
            color="primary"
            size="64"
          />
        </div>
      </VCol>
    </VRow>

    <template v-else>
      <VForm @submit.prevent="handleSave">
        <VRow>
          <!-- Left Column: Basic Info -->
          <VCol
            cols="12"
            md="6"
          >
            <VCard class="mb-4">
              <VCardText>
                <h3 class="text-h6 mb-4">
                  Basic Information
                </h3>

                <VTextField
                  v-model="structure.code"
                  label="Structure Code"
                  hint="Unique identifier for this structure"
                  persistent-hint
                  required
                  :disabled="isEditMode"
                />

                <VTextField
                  v-model="structure.name"
                  label="Name"
                  hint="Descriptive name"
                  persistent-hint
                  class="mt-4"
                  required
                />

                <VTextarea
                  v-model="structure.notes"
                  label="Notes"
                  rows="3"
                  class="mt-4"
                />

                <VRow class="mt-4">
                  <VCol cols="6">
                    <VTextField
                      v-model="structure.effective_date"
                      label="Effective Date"
                      type="date"
                    />
                  </VCol>
                  <VCol cols="6">
                    <VTextField
                      v-model="structure.end_date"
                      label="End Date"
                      type="date"
                      hint="Optional"
                      persistent-hint
                    />
                  </VCol>
                </VRow>

                <div class="mt-4">
                  <VSwitch
                    v-model="structure.is_active"
                    label="Active"
                    color="success"
                  />
                  <VSwitch
                    v-model="structure.is_default"
                    label="Set as Default Structure"
                    color="primary"
                  />
                </div>
              </VCardText>
            </VCard>

            <!-- Transaction Types -->
            <VCard>
              <VCardText>
                <h3 class="text-h6 mb-4">
                  Transaction Types
                </h3>
                <p class="text-body-2 text-medium-emphasis mb-4">
                  Select which transaction types this structure applies to (leave empty for all)
                </p>

                <div class="d-flex flex-column gap-2">
                  <VCheckbox
                    v-for="option in transactionTypeOptions"
                    :key="option.value"
                    v-model="selectedTransactionTypes"
                    :value="option.value"
                    :label="option.title"
                    density="compact"
                    hide-details
                  >
                    <template #label>
                      <div>
                        <div class="font-weight-medium">
                          {{ option.title }}
                        </div>
                        <div class="text-caption text-medium-emphasis">
                          {{ option.description }}
                        </div>
                      </div>
                    </template>
                  </VCheckbox>
                </div>
              </VCardText>
            </VCard>
          </VCol>

          <!-- Right Column: Commission Split Designer -->
          <VCol
            cols="12"
            md="6"
          >
            <VCard class="mb-4">
              <VCardText>
                <div class="d-flex justify-space-between align-center mb-4">
                  <h3 class="text-h6">
                    Commission Split Designer
                  </h3>
                  <VChip
                    :color="percentageColor"
                    size="small"
                  >
                    Total: {{ totalPercentage.toFixed(2) }}%
                  </VChip>
                </div>

                <!-- Visual Percentage Bars -->
                <div class="percentage-bars mb-6">
                  <div class="percentage-bar brokerage-bar">
                    <div
                      class="bar-fill"
                      :style="{ width: structure.brokerage_percentage + '%' }"
                    />
                    <span class="bar-label">Brokerage: {{ structure.brokerage_percentage }}%</span>
                  </div>
                  <div class="percentage-bar branch-bar">
                    <div
                      class="bar-fill"
                      :style="{ width: structure.branch_percentage + '%' }"
                    />
                    <span class="bar-label">Branch: {{ structure.branch_percentage }}%</span>
                  </div>
                  <div class="percentage-bar user-bar">
                    <div
                      class="bar-fill"
                      :style="{ width: structure.user_percentage + '%' }"
                    />
                    <span class="bar-label">Agent: {{ structure.user_percentage }}%</span>
                  </div>
                </div>

                <!-- Sliders -->
                <div>
                  <VSlider
                    v-model="structure.brokerage_percentage"
                    label="Brokerage %"
                    :min="0"
                    :max="100"
                    :step="0.5"
                    thumb-label
                    color="primary"
                  >
                    <template #append>
                      <VTextField
                        v-model.number="structure.brokerage_percentage"
                        type="number"
                        style="width: 100px"
                        density="compact"
                        hide-details
                        suffix="%"
                      />
                    </template>
                  </VSlider>

                  <VSlider
                    v-model="structure.branch_percentage"
                    label="Branch %"
                    :min="0"
                    :max="100"
                    :step="0.5"
                    thumb-label
                    color="secondary"
                    class="mt-4"
                  >
                    <template #append>
                      <VTextField
                        v-model.number="structure.branch_percentage"
                        type="number"
                        style="width: 100px"
                        density="compact"
                        hide-details
                        suffix="%"
                      />
                    </template>
                  </VSlider>

                  <VSlider
                    v-model="structure.user_percentage"
                    label="Agent %"
                    :min="0"
                    :max="100"
                    :step="0.5"
                    thumb-label
                    color="info"
                    class="mt-4"
                  >
                    <template #append>
                      <VTextField
                        v-model.number="structure.user_percentage"
                        type="number"
                        style="width: 100px"
                        density="compact"
                        hide-details
                        suffix="%"
                      />
                    </template>
                  </VSlider>
                </div>

                <VAlert
                  v-if="!isValidPercentage"
                  type="error"
                  variant="tonal"
                  class="mt-4"
                >
                  Total percentage must equal 100%. Current: {{ totalPercentage.toFixed(2) }}%
                </VAlert>

                <VBtn
                  v-if="!isValidPercentage"
                  color="primary"
                  variant="outlined"
                  block
                  class="mt-2"
                  @click="autoBalance"
                >
                  Auto-Balance to 100%
                </VBtn>
              </VCardText>
            </VCard>

            <!-- Preview Calculator -->
            <VCard>
              <VCardText>
                <h3 class="text-h6 mb-4">
                  Preview Calculator
                </h3>
                <p class="text-body-2 text-medium-emphasis mb-4">
                  See how this structure splits commission on an example policy
                </p>

                <VRow>
                  <VCol cols="6">
                    <VTextField
                      v-model.number="examplePremium"
                      label="Premium"
                      type="number"
                      prefix="$"
                    />
                  </VCol>
                  <VCol cols="6">
                    <VTextField
                      v-model.number="exampleRate"
                      label="Commission Rate"
                      type="number"
                      suffix="%"
                    />
                  </VCol>
                </VRow>

                <VDivider class="my-4" />

                <div class="preview-results">
                  <div class="result-row total-row">
                    <span>Total Commission:</span>
                    <span class="font-weight-bold">${{ previewCommission.total }}</span>
                  </div>
                  <div class="result-row">
                    <span>Brokerage ({{ structure.brokerage_percentage }}%):</span>
                    <span>${{ previewCommission.brokerage }}</span>
                  </div>
                  <div class="result-row">
                    <span>Branch ({{ structure.branch_percentage }}%):</span>
                    <span>${{ previewCommission.branch }}</span>
                  </div>
                  <div class="result-row">
                    <span>Agent ({{ structure.user_percentage }}%):</span>
                    <span>${{ previewCommission.user }}</span>
                  </div>
                </div>
              </VCardText>
            </VCard>
          </VCol>
        </VRow>

        <!-- Actions -->
        <VRow>
          <VCol cols="12">
            <VCard>
              <VCardActions class="justify-end pa-4">
                <VBtn
                  variant="outlined"
                  @click="handleCancel"
                >
                  Cancel
                </VBtn>
                <VBtn
                  type="submit"
                  color="primary"
                  :disabled="!canSave"
                  :loading="saving"
                >
                  {{ isEditMode ? 'Update' : 'Create' }} Structure
                </VBtn>
              </VCardActions>
            </VCard>
          </VCol>
        </VRow>
      </VForm>
    </template>
  </div>
</template>

<style scoped>
.percentage-bars {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.percentage-bar {
  position: relative;
  height: 40px;
  background-color: rgba(0, 0, 0, 0.05);
  border-radius: 8px;
  overflow: hidden;
}

.bar-fill {
  height: 100%;
  transition: width 0.3s ease;
  border-radius: 8px;
}

.brokerage-bar .bar-fill {
  background: linear-gradient(90deg, rgb(var(--v-theme-primary)) 0%, rgb(var(--v-theme-primary)) 100%);
}

.branch-bar .bar-fill {
  background: linear-gradient(90deg, rgb(var(--v-theme-secondary)) 0%, rgb(var(--v-theme-secondary)) 100%);
}

.user-bar .bar-fill {
  background: linear-gradient(90deg, rgb(var(--v-theme-info)) 0%, rgb(var(--v-theme-info)) 100%);
}

.bar-label {
  position: absolute;
  top: 50%;
  left: 12px;
  transform: translateY(-50%);
  font-weight: 600;
  color: white;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.3);
  z-index: 1;
}

.preview-results {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.result-row {
  display: flex;
  justify-content: space-between;
  padding: 8px 12px;
  background-color: rgba(0, 0, 0, 0.02);
  border-radius: 4px;
}

.result-row.total-row {
  background-color: rgba(var(--v-theme-primary), 0.1);
  font-size: 1.1em;
  font-weight: 600;
}
</style>

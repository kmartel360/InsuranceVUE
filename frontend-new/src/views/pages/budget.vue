<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import type { ComputedRef } from 'vue'
import axios from 'axios'
import { budgetApi } from '@/services/api'
import TaxDocuments from './business/TaxDocuments.vue'
import type { Budget } from '@/types'

interface EditedBudget {
  id: number | null
  category: string
  description: string
  initial_amount: number
  is_deductible: boolean
  tax_category_id: number | null
  year: number
}

interface EditedMonth {
  budget_id: number | null
  budget_category: string
  month: number
  amount: number
  notes: string
  rollover: boolean
}

interface TaxCategoryOption {
  title: string
  value: number
}

// Active tab
const activeTab = ref<string>('budget')

const loading = ref<boolean>(false)
const budgets = ref<Budget[]>([])
const totalItems = ref<number>(0)
const itemsPerPage = ref<number>(25)
const expandedRows = ref<Budget[]>([])
const selectedYear = ref<number>(new Date().getFullYear())

const monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

const headers = [
  { title: '', key: 'data-table-expand', sortable: false },
  { title: 'Category', key: 'category', sortable: true },
  { title: 'Description', key: 'description', sortable: false },
  { title: 'Annual Total', key: 'annual_total', sortable: true },
  { title: 'Tax Deductible', key: 'is_deductible', sortable: true },
  { title: 'Year', key: 'year', sortable: true },
  { title: 'Actions', key: 'actions', sortable: false },
]

// Dialogs
const showEditDialog = ref<boolean>(false)
const showMonthEditDialog = ref<boolean>(false)
const showDeleteDialog = ref<boolean>(false)
const editedBudget = ref<EditedBudget>({
  id: null,
  category: '',
  description: '',
  initial_amount: 0,
  is_deductible: false,
  tax_category_id: null,
  year: new Date().getFullYear(),
})
const defaultBudget: EditedBudget = {
  id: null,
  category: '',
  description: '',
  initial_amount: 0,
  is_deductible: false,
  tax_category_id: null,
  year: new Date().getFullYear(),
}
const budgetToDelete = ref<Budget | null>(null)

// Month editing
const editedMonth = ref<EditedMonth>({
  budget_id: null,
  budget_category: '',
  month: 1,
  amount: 0,
  notes: '',
  rollover: false,
})
const savingMonth = ref<boolean>(false)

const taxCategoryOptions = ref<TaxCategoryOption[]>([])
const loadingTaxCategories = ref<boolean>(false)

const currentYear = new Date().getFullYear()
const yearOptions = Array.from({ length: 5 }, (_, i) => currentYear - 2 + i)

// Computed properties for display
const formatCurrency = (value: number): string => {
  return new Intl.NumberFormat('en-CA', {
    style: 'currency',
    currency: 'CAD',
  }).format(value)
}

const filteredBudgets: ComputedRef<Budget[]> = computed(() => {
  return budgets.value.filter(budget => budget.year === selectedYear.value)
})

const totalBudget: ComputedRef<number> = computed(() => {
  return filteredBudgets.value.reduce((sum, budget) => {
    // Sum all monthly amounts for each budget
    const monthlyTotal = budget.monthly?.reduce((mSum, month) => mSum + parseFloat(String(month.amount || 0)), 0) || 0
    return sum + monthlyTotal
  }, 0)
})

const currentMonthBudget: ComputedRef<number> = computed(() => {
  const currentMonth = new Date().getMonth() + 1 // 1-12
  return filteredBudgets.value.reduce((sum, budget) => {
    const month = budget.monthly?.find(m => m.month === currentMonth)
    return sum + parseFloat(String(month?.amount || 0))
  }, 0)
})

const currentMonthName: ComputedRef<string> = computed(() => {
  const currentMonth = new Date().getMonth()
  return monthNames[currentMonth] || 'Jan'
})

const getAnnualTotal = (budget: Budget): number => {
  return budget.monthly?.reduce((sum, month) => sum + parseFloat(String(month.amount || 0)), 0) || 0
}

const getMonthAmount = (budget: Budget, monthNum: number): number => {
  const month = budget.monthly?.find(m => m.month === monthNum)
  return month?.amount || 0
}

const loadTaxCategories = async (): Promise<void> => {
  loadingTaxCategories.value = true
  try {
    const response = await budgetApi.getTaxCategories()
    // API already returns { title, value } format - use directly
    taxCategoryOptions.value = response.data
  } catch (error) {
    console.error('Error loading tax categories:', error)
  } finally {
    loadingTaxCategories.value = false
  }
}

const loadBudgets = async (): Promise<void> => {
  loading.value = true
  try {
    const response = await budgetApi.getAll({ include_monthly: true })
    // Handle both direct data array and paginated response
    const data = response.data.data || response.data || []
    // Map monthly_amounts to monthly for backward compatibility
    budgets.value = data.map((budget: any) => ({
      ...budget,
      monthly: budget.monthly_amounts || budget.monthly || []
    }))
    totalItems.value = budgets.value.length
  } catch (error: any) {
    console.error('Error loading budgets:', error)
    if (error.response?.status === 401) {
      console.warn('Authentication required for budget items')
    }
  } finally {
    loading.value = false
  }
}

const editBudget = (budget: Budget): void => {
  editedBudget.value = {
    id: budget.id,
    category: budget.category,
    description: budget.description || '',
    initial_amount: budget.monthly?.[0]?.amount || 0,  // Get amount from first month
    is_deductible: budget.is_deductible,
    tax_category_id: budget.tax_category_id || null,
    year: budget.year,
  }
  showEditDialog.value = true
}

const editMonth = (budget: Budget, monthNum: number): void => {
  
  if (!budget || !budget.id) {
    console.error('Invalid budget object:', budget)
    return
  }
  
  const monthData = budget.monthly?.find(m => m.month === monthNum)
  editedMonth.value = {
    budget_id: budget.id,
    budget_category: budget.category,
    month: monthNum,
    amount: parseFloat(String(monthData?.amount || 0)),
    notes: monthData?.notes || '',
    rollover: false,
  }
  
  showMonthEditDialog.value = true
}

const saveMonth = async (): Promise<void> => {
  savingMonth.value = true
  try {
    const url = `/api/budgets/${editedMonth.value.budget_id}/monthly/${editedMonth.value.month}${editedMonth.value.rollover ? '?rollover=true' : ''}`
    await axios.put(url, {
      amount: editedMonth.value.amount,
      notes: editedMonth.value.notes,
    })
    showMonthEditDialog.value = false
    loadBudgets()
  } catch (error: any) {
    console.error('Error saving month:', error)
    alert(`Error: ${error.response?.data?.error || 'Failed to save month'}`)
  } finally {
    savingMonth.value = false
  }
}

const deleteBudget = (budget: Budget): void => {
  budgetToDelete.value = budget
  showDeleteDialog.value = true
}

const saveBudget = async (): Promise<void> => {
  try {
    // Remove dump_only fields and computed fields that shouldn't be sent
    const { id, user_id, created_at, updated_at, monthly, monthly_amounts, tax_category_value, tax_category_label, initial_amount, ...budgetData } = editedBudget.value as any
    
    // Ensure required fields
    budgetData.category = editedBudget.value.category
    budgetData.year = editedBudget.value.year
    budgetData.is_deductible = editedBudget.value.is_deductible || false
    budgetData.description = editedBudget.value.description || ''
    budgetData.tax_category_id = editedBudget.value.tax_category_id || null
    
    if (editedBudget.value.id) {
      // Update existing - don't include initial_amount
      await axios.put(`/api/budgets/${editedBudget.value.id}`, budgetData)
    } else {
      // Create new with initial_amount
      budgetData.initial_amount = editedBudget.value.initial_amount || 0
      await axios.post('/api/budgets', budgetData)
    }
    showEditDialog.value = false
    loadBudgets()
  } catch (error: any) {
    console.error('Error saving budget:', error)
    console.error('Error response:', error.response?.data)
    
    if (error.response?.status === 401) {
      alert('Authentication required. Please log in.')
    } else if (error.response?.data) {
      // Handle validation errors from Marshmallow
      const errors = error.response.data
      if (typeof errors === 'object') {
        const errorMessages = Object.entries(errors)
          .map(([field, msgs]) => `${field}: ${Array.isArray(msgs) ? msgs.join(', ') : msgs}`)
          .join('\n')
        alert(`Validation errors:\n${errorMessages}`)
      } else {
        alert(`Error: ${error.response?.data?.error || 'Failed to save budget'}`)
      }
    } else {
      alert('Failed to save budget')
    }
  }
}

const confirmDelete = async (): Promise<void> => {
  try {
    await axios.delete(`/api/budgets/${budgetToDelete.value?.id || ''}`)
    showDeleteDialog.value = false
    loadBudgets()
  } catch (error: any) {
    console.error('Error deleting budget:', error)
    if (error.response?.status === 401) {
      alert('Authentication required. Please log in.')
    }
  }
}

const newBudget = (): void => {
  editedBudget.value = { ...defaultBudget }
  showEditDialog.value = true
}

onMounted(() => {
  loadTaxCategories()
  loadBudgets()
})
</script>

<template>
  <div>
    <!-- Tabs -->
    <VTabs v-model="activeTab" class="mb-6">
      <VTab value="budget">
        <VIcon icon="lucide:circle-dollar-sign" class="me-2" />
        Budget Planning
      </VTab>
      <VTab value="tax-documents">
        <VIcon icon="lucide:receipt" class="me-2" />
        Tax Documents
      </VTab>
    </VTabs>

    <!-- Tab Content -->
    <VWindow v-model="activeTab">
      <!-- Budget Planning Tab -->
      <VWindowItem value="budget">
        <VCard class="mb-4">
          <VCardText>
            <VRow>
              <VCol cols="12" md="4">
                <VCard color="primary" variant="tonal">
                  <VCardText>
                <div class="text-headline-small">Total Annual Budget</div>
                <div class="text-headline-large">{{ formatCurrency(totalBudget) }}</div>
                    <div class="text-body-small mt-1">{{ selectedYear }}</div>
              </VCardText>
            </VCard>
          </VCol>
              <VCol cols="12" md="4">
                <VCard color="info" variant="tonal">
                  <VCardText>
                    <div class="text-headline-small">{{ currentMonthName }} Budget</div>
                    <div class="text-headline-large">{{ formatCurrency(currentMonthBudget) }}</div>
                    <div class="text-body-small mt-1">Current Month</div>
                  </VCardText>
                </VCard>
              </VCol>
          <VCol cols="12" md="4">
            <VCard color="success" variant="tonal">
              <VCardText>
                <div class="text-headline-small">Budget Items</div>
                <div class="text-headline-large">{{ filteredBudgets.length }}</div>
                <div class="text-body-small mt-1">Active Categories</div>
              </VCardText>
            </VCard>
          </VCol>
        </VRow>
            <VRow class="mt-2">
              <VCol cols="12">
            <VSelect
              v-model="selectedYear"
              :items="yearOptions"
              label="Select Year"
              density="comfortable"
              variant="outlined"
            />
          </VCol>
        </VRow>
      </VCardText>
    </VCard>

    <VCard>
      <VCardTitle class="d-flex align-center pe-2">
        <VIcon icon="lucide:circle-dollar-sign" />
        <span class="ms-2">Budget Management</span>
        <VSpacer />
        <VBtn
          color="primary"
          @click="newBudget"
        >
          <VIcon
            start
            icon="lucide:plus"
          />
          New Budget Item
        </VBtn>
      </VCardTitle>

      <VDivider />

      <VDataTable
        :headers="headers"
        :items="filteredBudgets as any"
        :loading="loading"
        :items-per-page="itemsPerPage"
        show-expand
        v-model:expanded="expandedRows as any"
        @update:items-per-page="itemsPerPage = $event"
      >
        <template #item.annual_total="{ item }">
          <strong>{{ formatCurrency(getAnnualTotal((item as any).raw || item)) }}</strong>
        </template>

        <template #item.is_deductible="{ item }">
          <VChip
            :color="((item as any).raw || item).is_deductible ? 'success' : 'default'"
            size="small"
          >
            {{ ((item as any).raw || item).is_deductible ? 'Yes' : 'No' }}
          </VChip>
        </template>

        <template #item.actions="{ item }">
          <VBtn
            size="small"
            variant="text"
            icon
            @click="editBudget((item as any).raw || item)"
          >
            <VIcon icon="lucide:pencil" />
          </VBtn>
          <VBtn
            size="small"
            variant="text"
            icon
            color="error"
            @click="deleteBudget((item as any).raw || item)"
          >
            <VIcon icon="lucide:trash-2" />
          </VBtn>
        </template>

        <template v-slot:expanded-row="{ item, columns }">
          <tr>
            <td :colspan="columns.length" class="pa-4">
              <VCard variant="flat" color="grey-lighten-5">
                <VCardText>
                  <div class="text-body-large font-weight-bold mb-3">Monthly Breakdown - {{ ((item as any)?.raw || item)?.category || 'Unknown' }}</div>
                  <VRow density="compact">
                    <VCol
                      v-for="monthNum in 12"
                      :key="`month-${((item as any)?.raw || item)?.id || 'temp'}-${monthNum}`"
                      cols="6"
                      sm="4"
                      md="3"
                      lg="2"
                    >
                      <VCard
                        v-if="(item as any)?.raw || item"
                        variant="outlined"
                        class="text-center"
                        hover
                        @click.stop="editMonth((item as any).raw || item, monthNum)"
                        style="cursor: pointer;"
                      >
                        <VCardText class="pa-2">
                          <div class="text-body-small text-medium-emphasis">{{ monthNames[monthNum - 1] }}</div>
                          <div class="text-body-large font-weight-medium">
                            {{ formatCurrency(getMonthAmount((item as any).raw || item, monthNum)) }}
                          </div>
                        </VCardText>
                      </VCard>
                    </VCol>
                  </VRow>
                  <div class="text-body-small text-medium-emphasis mt-2">
                    Click any month to edit. Use rollover to apply changes to remaining months.
                  </div>
                </VCardText>
              </VCard>
            </td>
          </tr>
        </template>
      </VDataTable>
    </VCard>

    <!-- Edit Dialog -->
    <VDialog
      v-model="showEditDialog"
      max-width="700"
    >
      <VCard>
        <VCardTitle>{{ editedBudget.id ? 'Edit Budget Item' : 'New Budget Item' }}</VCardTitle>
        <VCardText>
          <VRow>
            <VCol cols="12" md="6">
              <VTextField
                v-model="editedBudget.category"
                label="Category"
                required
              />
            </VCol>
            <VCol cols="12" md="6">
              <VTextField
                v-model.number="editedBudget.initial_amount"
                label="Monthly Amount"
                type="number"
                step="0.01"
                prefix="$"
                required
                hint="This amount will be applied to all 12 months"
                persistent-hint
              />
            </VCol>
          </VRow>

          <VRow>
            <VCol cols="12" md="6">
              <VTextField
                v-model="editedBudget.description"
                label="Description"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VSelect
                v-model="editedBudget.year"
                label="Year"
                :items="yearOptions"
              />
            </VCol>
          </VRow>

          <VRow>
            <VCol cols="12" md="6">
              <VSwitch
                v-model="editedBudget.is_deductible"
                label="Tax Deductible"
                color="success"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VSelect
                v-model="editedBudget.tax_category_id"
                label="Tax Category"
                :items="taxCategoryOptions"
                item-title="title"
                item-value="value"
                :loading="loadingTaxCategories"
                :disabled="!editedBudget.is_deductible"
                clearable
              />
            </VCol>
          </VRow>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="showEditDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            @click="saveBudget"
          >
            Save
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Delete Dialog -->
    <VDialog
      v-model="showDeleteDialog"
      max-width="400"
    >
      <VCard>
        <VCardTitle>Confirm Delete</VCardTitle>
        <VCardText>
          Are you sure you want to delete budget item "{{ budgetToDelete?.category }}"?
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="showDeleteDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="error"
            @click="confirmDelete"
          >
            Delete
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Month Edit Dialog -->
    <VDialog
      v-model="showMonthEditDialog"
      max-width="500"
      persistent
    >
      <VCard>
        <VCardTitle>
          Edit {{ monthNames[editedMonth.month - 1] }} - {{ editedMonth.budget_category }}
        </VCardTitle>
        <VCardText>
          <VTextField
            v-model.number="editedMonth.amount"
            label="Amount"
            type="number"
            step="0.01"
            prefix="$"
            required
            autofocus
          />

          <VTextarea
            v-model="editedMonth.notes"
            label="Notes (optional)"
            rows="2"
            class="mt-3"
          />

          <VCheckbox
            v-model="editedMonth.rollover"
            color="primary"
          >
            <template #label>
              <div>
                <div class="font-weight-medium">Apply to all remaining months</div>
                <div class="text-body-small text-medium-emphasis">
                  This will set {{ monthNames[editedMonth.month - 1] }}-Dec to ${{ editedMonth.amount?.toFixed(2) || '0.00' }}
                </div>
              </div>
            </template>
          </VCheckbox>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="showMonthEditDialog = false"
            :disabled="savingMonth"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            @click="saveMonth"
            :loading="savingMonth"
          >
            Save
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
      </VWindowItem>

      <!-- Tax Documents Tab -->
      <VWindowItem value="tax-documents">
        <TaxDocuments />
      </VWindowItem>
    </VWindow>
  </div>
</template>

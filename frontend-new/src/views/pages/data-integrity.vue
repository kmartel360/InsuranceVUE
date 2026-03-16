<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import type { ComputedRef } from 'vue'
import { lineOfBusinessApi, insuranceCompanyApi } from '@/services/api'
import axios from 'axios'
import { API_BASE_URL } from '@/config/api'

interface Policy {
  id: number
  policy_number: string
  client_name: string
  customer_code: string
  customer_type: string
  line_of_business_id: number | null
  insurance_company_id: number | null
  latest_premium: number
  is_active: boolean
  missing_line_of_business: boolean
  missing_insurance_company: boolean
}

interface LineOfBusiness {
  id: number
  name: string
}

interface InsuranceCompany {
  id: number
  name: string
}

interface StatsCard {
  title: string
  value: number
  icon: string
  color: string
}

interface MissingFilterOption {
  title: string
  value: string
}

const loading = ref<boolean>(false)
const saving = ref<boolean>(false)
const policies = ref<Policy[]>([])
const totalItems = ref<number>(0)
const page = ref<number>(1)
const itemsPerPage = ref<number>(25)
const snackbar = ref<boolean>(false)
const snackbarText = ref<string>('')
const snackbarColor = ref<string>('success')

// Reference data
const linesOfBusiness = ref<LineOfBusiness[]>([])
const insuranceCompanies = ref<InsuranceCompany[]>([])
const loadingRefData = ref<boolean>(false)

// Filters
const missingFilter = ref<string>('')

const headers = [
  { title: 'Policy Number', key: 'policy_number', sortable: false, width: '150px' },
  { title: 'Client', key: 'client_name', sortable: false, width: '200px' },
  { title: 'Customer Code', key: 'customer_code', sortable: false, width: '120px' },
  { title: 'Line of Business', key: 'line_of_business_id', sortable: false, width: '250px' },
  { title: 'Insurance Company', key: 'insurance_company_id', sortable: false, width: '250px' },
  { title: 'Premium', key: 'latest_premium', sortable: false, width: '120px' },
  { title: 'Status', key: 'is_active', sortable: false, width: '100px' },
  { title: 'Actions', key: 'actions', sortable: false, width: '100px' },
]

const missingFilterOptions: MissingFilterOption[] = [
  { title: 'All Missing Fields', value: '' },
  { title: 'Missing Line of Business', value: 'line_of_business' },
  { title: 'Missing Insurance Company', value: 'insurance_company' },
]

const statsCards: ComputedRef<StatsCard[]> = computed(() => {
  const total = totalItems.value
  const missingLob = policies.value.filter(p => p.missing_line_of_business).length
  const missingIc = policies.value.filter(p => p.missing_insurance_company).length
  const bothMissing = policies.value.filter(p => p.missing_line_of_business && p.missing_insurance_company).length
  
  return [
    { title: 'Total Issues', value: total, icon: 'lucide:alert-circle', color: 'error' },
    { title: 'Missing LOB', value: missingLob, icon: 'lucide:tag', color: 'warning' },
    { title: 'Missing Carrier', value: missingIc, icon: 'lucide:building', color: 'warning' },
    { title: 'Missing Both', value: bothMissing, icon: 'lucide:triangle-alert', color: 'error' },
  ]
})

const loadReferenceData = async (): Promise<void> => {
  loadingRefData.value = true
  try {
    const [lobResponse, icResponse] = await Promise.all([
      lineOfBusinessApi.getAll(),
      insuranceCompanyApi.getAll()
    ])
    
    // Handle paginated response structure
    linesOfBusiness.value = lobResponse.data.data || lobResponse.data || []
    insuranceCompanies.value = icResponse.data.data || icResponse.data || []
  } catch (error: any) {
    console.error('Error loading reference data:', error)
    showSnackbar('Error loading reference data', 'error')
  } finally {
    loadingRefData.value = false
  }
}

const loadPolicies = async (): Promise<void> => {
  loading.value = true
  try {
    const token = localStorage.getItem('auth_token')
    const params: any = {
      page: page.value,
      limit: itemsPerPage.value,
    }
    
    if (missingFilter.value) {
      params.missing = missingFilter.value
    }
    
    const response = await axios.get(
      `${API_BASE_URL}/api/data-integrity/policies`,
      {
        params,
        headers: {
          'Authorization': `Bearer ${token}`,
          'X-Operator': localStorage.getItem('operator') || 'system'
        }
      }
    )
    
    policies.value = response.data.data
    totalItems.value = response.data.pagination.total
  } catch (error: any) {
    console.error('Error loading policies:', error)
    showSnackbar('Error loading policies with missing data', 'error')
  } finally {
    loading.value = false
  }
}

const updatePolicy = async (policy: Policy): Promise<void> => {
  saving.value = true
  try {
    const token = localStorage.getItem('auth_token')
    const updateData = {
      line_of_business_id: policy.line_of_business_id,
      insurance_company_id: policy.insurance_company_id
    }
    
    await axios.patch(
      `${API_BASE_URL}/api/data-integrity/policies/${policy.id}`,
      updateData,
      {
        headers: {
          'Authorization': `Bearer ${token}`,
          'X-Operator': localStorage.getItem('operator') || 'system',
          'Content-Type': 'application/json'
        }
      }
    )
    
    showSnackbar(`Policy ${policy.policy_number} updated successfully`, 'success')
    
    // Reload to refresh the list
    await loadPolicies()
  } catch (error: any) {
    console.error('Error updating policy:', error)
    showSnackbar(error.response?.data?.error || 'Error updating policy', 'error')
  } finally {
    saving.value = false
  }
}

const showSnackbar = (text: string, color: string = 'success'): void => {
  snackbarText.value = text
  snackbarColor.value = color
  snackbar.value = true
}

const formatCurrency = (value: number): string => {
  return new Intl.NumberFormat('en-CA', {
    style: 'currency',
    currency: 'CAD'
  }).format(value || 0)
}

const applyFilter = (): void => {
  page.value = 1
  loadPolicies()
}

onMounted(() => {
  loadReferenceData()
  loadPolicies()
})
</script>

<template>
  <div>
    <!-- Header -->
    <div class="mb-6">
      <h1 class="text-headline-large font-weight-bold mb-2">
        <VIcon icon="lucide:database" class="me-2" />
        Data Integrity - Policies
      </h1>
      <p class="text-body-large text-medium-emphasis">
        Review and fix policies with missing critical information
      </p>
    </div>

    <!-- Stats Cards -->
    <VRow class="mb-6">
      <VCol
        v-for="card in statsCards"
        :key="card.title"
        cols="12"
        sm="6"
        md="3"
      >
        <VCard>
          <VCardText>
            <div class="d-flex align-center justify-space-between">
              <div>
                <p class="text-body-small text-medium-emphasis mb-1">
                  {{ card.title }}
                </p>
                <h3 class="text-headline-large font-weight-bold">
                  {{ card.value }}
                </h3>
              </div>
              <VAvatar
                :color="card.color"
                variant="tonal"
                size="42"
              >
                <VIcon
                  :icon="card.icon"
                  size="24"
                />
              </VAvatar>
            </div>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Filters -->
    <VCard class="mb-6">
      <VCardText>
        <VRow>
          <VCol cols="12" md="4">
            <VSelect
              v-model="missingFilter"
              :items="missingFilterOptions"
              label="Filter by Missing Field"
              clearable
              @update:model-value="applyFilter"
            />
          </VCol>
          <VCol cols="12" md="8" class="d-flex align-center">
            <VChip
              v-if="totalItems > 0"
              color="warning"
              variant="tonal"
              prepend-icon="lucide:triangle-alert"
            >
              {{ totalItems }} {{ totalItems === 1 ? 'policy' : 'policies' }} need{{ totalItems === 1 ? 's' : '' }} attention
            </VChip>
          </VCol>
        </VRow>
      </VCardText>
    </VCard>

    <!-- Data Table -->
    <VCard>
      <VDataTable
        :headers="headers"
        :items="policies"
        :loading="loading || loadingRefData"
        :items-per-page="itemsPerPage"
        hide-default-footer
      >
        <!-- Client Name -->
        <template #item.client_name="{ item }">
          <div>
            <div class="font-weight-medium">{{ item.client_name }}</div>
            <div class="text-body-small text-medium-emphasis">
              {{ item.customer_type === 'commercial' ? 'Commercial' : 'Personal' }}
            </div>
          </div>
        </template>

        <!-- Customer Code -->
        <template #item.customer_code="{ item }">
          <VChip size="small" variant="tonal" color="primary">
            {{ item.customer_code }}
          </VChip>
        </template>

        <!-- Line of Business -->
        <template #item.line_of_business_id="{ item }">
          <VSelect
            v-model="item.line_of_business_id"
            :items="linesOfBusiness"
            item-title="name"
            item-value="id"
            density="compact"
            :placeholder="item.missing_line_of_business ? 'Select Line of Business' : ''"
            :variant="item.missing_line_of_business ? 'outlined' : 'plain'"
            :color="item.missing_line_of_business ? 'error' : 'default'"
            hide-details
            :disabled="saving"
          />
        </template>

        <!-- Insurance Company -->
        <template #item.insurance_company_id="{ item }">
          <VSelect
            v-model="item.insurance_company_id"
            :items="insuranceCompanies"
            item-title="name"
            item-value="id"
            density="compact"
            :placeholder="item.missing_insurance_company ? 'Select Insurance Company' : ''"
            :variant="item.missing_insurance_company ? 'outlined' : 'plain'"
            :color="item.missing_insurance_company ? 'error' : 'default'"
            hide-details
            :disabled="saving"
          />
        </template>

        <!-- Premium -->
        <template #item.latest_premium="{ item }">
          <span class="font-weight-medium">
            {{ formatCurrency(item.latest_premium) }}
          </span>
        </template>

        <!-- Status -->
        <template #item.is_active="{ item }">
          <VChip
            :color="item.is_active ? 'success' : 'default'"
            size="small"
            variant="tonal"
          >
            {{ item.is_active ? 'Active' : 'Inactive' }}
          </VChip>
        </template>

        <!-- Actions -->
        <template #item.actions="{ item }">
          <VBtn
            color="primary"
            variant="tonal"
            size="small"
            :loading="saving"
            :disabled="!item.line_of_business_id && !item.insurance_company_id"
            @click="updatePolicy(item)"
          >
            Save
          </VBtn>
        </template>

        <!-- No data -->
        <template #no-data>
          <div class="text-center pa-4">
            <VIcon icon="lucide:check-circle" size="48" color="success" class="mb-2" />
            <p class="text-headline-small mb-1">All Clear!</p>
            <p class="text-body-medium text-medium-emphasis">
              No policies found with missing critical data
            </p>
          </div>
        </template>
      </VDataTable>

      <!-- Pagination -->
      <VCardText v-if="totalItems > 0">
        <VPagination
          v-model="page"
          :length="Math.ceil(totalItems / itemsPerPage)"
          @update:model-value="loadPolicies"
        />
      </VCardText>
    </VCard>

    <!-- Snackbar -->
    <VSnackbar
      v-model="snackbar"
      :color="snackbarColor"
      :timeout="3000"
    >
      {{ snackbarText }}
    </VSnackbar>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { policyApi } from '@/services/api'

const router = useRouter()

const loading = ref(false)
const policies = ref([])
const totalItems = ref(0)
const page = ref(1)
const itemsPerPage = ref(10)
const sortBy = ref([{ key: 'policy_number', order: 'asc' }])

const filters = ref({
  policy_number: '',
  customer_code: '',
  is_active: null,
})

const headers = [
  { title: 'Policy Number', key: 'policy_number', sortable: true },
  { title: 'Customer Code', key: 'customer_code', sortable: true },
  { title: 'Carrier', key: 'carrier_name', sortable: false },
  { title: 'Line of Business', key: 'line_of_business_name', sortable: false },
  { title: 'Premium', key: 'latest_premium', sortable: true },
  { title: 'Status', key: 'is_active', sortable: true },
  { title: 'Actions', key: 'actions', sortable: false },
]

const loadPolicies = async () => {
  loading.value = true
  try {
    const params = {
      page: page.value,
      limit: itemsPerPage.value,
    }

    if (sortBy.value.length > 0) {
      params.sort = sortBy.value[0].key
      params.order = sortBy.value[0].order
    }

    if (filters.value.policy_number) {
      params['filter[policy_number_contains]'] = filters.value.policy_number
    }
    if (filters.value.customer_code) {
      params['filter[customer_code_eq]'] = filters.value.customer_code
    }
    if (filters.value.is_active !== null) {
      params['filter[is_active_eq]'] = filters.value.is_active
    }

    const response = await policyApi.getAll(params)

    if (response.data.pagination) {
      policies.value = response.data.data
      totalItems.value = response.data.pagination.total
    } else {
      policies.value = response.data
      totalItems.value = response.data.length
    }
  } catch (error) {
    console.error('Error loading policies:', error)
  } finally {
    loading.value = false
  }
}

const applyFilters = () => {
  page.value = 1
  loadPolicies()
}

const viewPolicy = id => {
  router.push(`/policies/${id}`)
}

const viewClient = customerCode => {
  router.push(`/clients/${customerCode}`)
}

onMounted(() => {
  loadPolicies()
})
</script>

<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center pe-2">
        <VIcon icon="ri-file-text-line" class="me-2" />
        Policies
      </VCardTitle>

      <VCardText>
        <VRow>
          <VCol cols="12" md="4">
            <VTextField
              v-model="filters.policy_number"
              label="Policy Number"
              clearable
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
          <VCol cols="12" md="4">
            <VTextField
              v-model="filters.customer_code"
              label="Customer Code"
              clearable
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
          <VCol cols="12" md="4">
            <VSelect
              v-model="filters.is_active"
              label="Status"
              :items="[{ title: 'Active', value: true }, { title: 'Inactive', value: false }]"
              clearable
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
        </VRow>
      </VCardText>

      <VDataTableServer
        v-model:items-per-page="itemsPerPage"
        v-model:page="page"
        v-model:sort-by="sortBy"
        :headers="headers"
        :items="policies"
        :items-length="totalItems"
        :loading="loading"
        @update:options="loadPolicies"
      >
        <template #item.is_active="{ item }">
          <VChip
            :color="item.is_active ? 'success' : 'error'"
            size="small"
          >
            {{ item.is_active ? 'Active' : 'Inactive' }}
          </VChip>
        </template>

        <template #item.latest_premium="{ item }">
          <span v-if="item.latest_premium">
            ${{ Number(item.latest_premium).toLocaleString('en-US', { minimumFractionDigits: 2 }) }}
          </span>
          <span v-else class="text-disabled">
            —
          </span>
        </template>

        <template #item.actions="{ item }">
          <VBtn
            icon
            size="small"
            variant="text"
            @click="viewPolicy(item.id)"
          >
            <VIcon icon="ri-eye-line" />
          </VBtn>
          <VBtn
            icon
            size="small"
            variant="text"
            @click="viewClient(item.customer_code)"
          >
            <VIcon icon="ri-user-line" />
          </VBtn>
        </template>
      </VDataTableServer>
    </VCard>
  </div>
</template>

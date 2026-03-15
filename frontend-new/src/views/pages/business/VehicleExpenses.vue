<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { vehicleExpenseApi } from '@/services/api'

const loading = ref(false)
const vehicles = ref<any[]>([])
const totalItems = ref(0)
const currentPage = ref(1)
const itemsPerPage = ref(25)
const selectedYear = ref(new Date().getFullYear())

const headers = [
  { title: 'Year', key: 'year', sortable: true },
  { title: 'Vehicle', key: 'vehicle_description', sortable: true },
  { title: 'Purchase Date', key: 'purchase_date', sortable: true },
  { title: 'Purchase Price', key: 'purchase_price', sortable: true },
  { title: 'Business KM', key: 'business_km', sortable: true },
  { title: 'Personal KM', key: 'personal_km', sortable: true },
  { title: 'Business %', key: 'business_percent', sortable: true },
  { title: 'Actions', key: 'actions', sortable: false }
]

const loadVehicles = async () => {
  loading.value = true
  try {
    const response = await vehicleExpenseApi.getAll({
      page: currentPage.value,
      per_page: itemsPerPage.value,
      year: selectedYear.value
    } as unknown as Parameters<typeof vehicleExpenseApi.getAll>[0])
    
    // Handle paginated response
    vehicles.value = response.data.data // Access .data property from paginated response
    totalItems.value = response.data.total
    
  } catch (error) {
    console.error('Error loading vehicle expenses:', error)
  } finally {
    loading.value = false
  }
}

const totalPages = computed(() => Math.ceil(totalItems.value / itemsPerPage.value))

const deleteVehicle = async (id: number) => {
  if (!confirm('Are you sure you want to delete this vehicle expense?')) return
  
  try {
    await vehicleExpenseApi.delete(id)
    await loadVehicles()
  } catch (error) {
    console.error('Error deleting vehicle expense:', error)
    alert('Failed to delete vehicle expense')
  }
}

const formatCurrency = (value: number) => {
  return new Intl.NumberFormat('en-CA', {
    style: 'currency',
    currency: 'CAD'
  }).format(value || 0)
}

const formatDate = (date: string | null | undefined) => {
  if (!date) return '-'
  return new Date(date).toLocaleDateString('en-CA')
}

const formatPercent = (value: number) => {
  return `${(value || 0).toFixed(1)}%`
}

onMounted(() => {
  loadVehicles()
})
</script>

<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center">
        <VIcon icon="lucide:car" class="me-2" />
        Vehicle Expenses
        <VSpacer />
        <VBtn color="primary" prepend-icon="lucide:plus">
          Add Vehicle
        </VBtn>
      </VCardTitle>
      
      <VCardText>
        <VRow class="mb-4">
          <VCol cols="12" md="3">
            <VSelect
              v-model="selectedYear"
              :items="[2024, 2025, 2026]"
              label="Tax Year"
              @update:model-value="loadVehicles"
            />
          </VCol>
        </VRow>
        
        <VDataTable
          :headers="headers"
          :items="vehicles"
          :loading="loading"
          :items-per-page="itemsPerPage"
          hide-default-footer
        >
          <template #item.purchase_price="{ item }">
            {{ formatCurrency(item.purchase_price) }}
          </template>
          
          <template #item.purchase_date="{ item }">
            {{ formatDate(item.purchase_date) }}
          </template>
          
          <template #item.business_percent="{ item }">
            {{ formatPercent(item.business_percent) }}
          </template>
          
          <template #item.actions="{ item }">
            <VBtn
              icon="lucide:pencil"
              size="small"
              variant="text"
              @click="() => {}"
            />
            <VBtn
              icon="lucide:trash-2"
              size="small"
              variant="text"
              color="error"
              @click="deleteVehicle(item.id)"
            />
          </template>
          
          <template #bottom>
            <div class="d-flex justify-space-between align-center pa-4">
              <div>
                Showing {{ ((currentPage - 1) * itemsPerPage) + 1 }} to {{ Math.min(currentPage * itemsPerPage, totalItems) }} of {{ totalItems }} vehicles
              </div>
              
              <VPagination
                v-model="currentPage"
                :length="totalPages"
                :total-visible="7"
                @update:model-value="loadVehicles"
              />
            </div>
          </template>
        </VDataTable>
      </VCardText>
    </VCard>
  </div>
</template>

<style scoped>
/* Add any custom styles here */
</style>


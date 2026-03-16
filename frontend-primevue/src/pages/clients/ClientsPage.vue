<template>
  <div>
    <div class="flex items-center justify-between mb-6">
      <h2 class="text-xl font-semibold text-surface-900 m-0">Clients</h2>
      <Button label="Add Client" icon="pi pi-plus" @click="showAddDialog = true" />
    </div>

    <!-- Search / filter bar -->
    <Card class="mb-4">
      <template #content>
        <div class="flex gap-3 flex-wrap">
          <IconField class="flex-1 min-w-[200px]">
            <InputIcon class="pi pi-search" />
            <InputText
              v-model="search"
              placeholder="Search clients..."
              class="w-full"
              @update:model-value="onSearch"
            />
          </IconField>
        </div>
      </template>
    </Card>

    <!-- Data table -->
    <Card>
      <template #content>
        <DataTable
          :value="clients"
          :loading="loading"
          lazy
          paginator
          :rows="pagination.per_page"
          :total-records="pagination.total"
          :rows-per-page-options="[15, 25, 50]"
          @page="onPage"
          striped-rows
          size="small"
          class="p-datatable-sm"
        >
          <template #empty>No clients found.</template>
          <template #loading>Loading clients...</template>

          <Column field="customer_code" header="Code" style="width: 120px" />
          <Column field="first_name" header="First Name" />
          <Column field="last_name" header="Last Name" />
          <Column field="email" header="Email" />
          <Column field="phone" header="Phone" />
          <Column header="Actions" style="width: 100px" body-class="text-right">
            <template #body="{ data }">
              <Button
                icon="pi pi-eye"
                text
                rounded
                severity="secondary"
                size="small"
                v-tooltip="'View'"
                @click="router.push(`/clients/${data.id}`)"
              />
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useDebounceFn } from '@vueuse/core'
import { api } from '@/services/api'

const router = useRouter()

const clients = ref([])
const loading = ref(false)
const search = ref('')
const showAddDialog = ref(false)

const pagination = ref({ page: 1, per_page: 15, total: 0 })

async function loadClients() {
  loading.value = true
  try {
    const { data } = await api.get('/clients', {
      params: {
        page: pagination.value.page,
        per_page: pagination.value.per_page,
        search: search.value || undefined,
      },
    })
    clients.value = data.data?.clients ?? data.clients ?? []
    pagination.value.total = data.data?.total ?? data.total ?? 0
  } finally {
    loading.value = false
  }
}

const onSearch = useDebounceFn(() => {
  pagination.value.page = 1
  loadClients()
}, 300)

function onPage(event: any) {
  pagination.value.page = event.page + 1
  pagination.value.per_page = event.rows
  loadClients()
}

onMounted(loadClients)
</script>

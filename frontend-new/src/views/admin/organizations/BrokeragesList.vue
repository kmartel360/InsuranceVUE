<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import organizationsApi, { type BrokerageSearchParams } from '@/services/organizationsApi'
import type { Brokerage } from '@/types'

const router = useRouter()

// State
const brokerages = ref<Brokerage[]>([])
const loading = ref(false)
const saving = ref(false)
const searchQuery = ref('')
const activeFilter = ref<boolean | undefined>(undefined)
const brokerageDialog = ref(false)
const editingBrokerage = ref<Partial<Brokerage> | null>(null)
const deleteDialog = ref(false)
const brokerageToDelete = ref<Brokerage | null>(null)
const deleting = ref(false)

// Computed
const displayBrokerages = computed(() => {
  return brokerages.value
})

const dialogTitle = computed(() => {
  return editingBrokerage.value?.id ? 'Edit Brokerage' : 'New Brokerage'
})

// Methods
const fetchBrokerages = async () => {
  loading.value = true
  try {
    const params: BrokerageSearchParams = {
      search: searchQuery.value || undefined,
      is_active: activeFilter.value,
    }
    const response = await organizationsApi.getBrokerages(params)
    brokerages.value = response.brokerages || []
  } catch (error: any) {
    console.error('Error fetching brokerages:', error)
    brokerages.value = []
    // TODO: Show error notification
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  fetchBrokerages()
}

const handleFilterChange = () => {
  fetchBrokerages()
}

const openCreateDialog = () => {
  editingBrokerage.value = {
    name: '',
    is_active: true,
  }
  brokerageDialog.value = true
}

const openEditDialog = (brokerage: Brokerage) => {
  editingBrokerage.value = { ...brokerage }
  brokerageDialog.value = true
}

const closeDialog = () => {
  brokerageDialog.value = false
  editingBrokerage.value = null
}

const saveBrokerage = async () => {
  if (!editingBrokerage.value) return

  saving.value = true
  try {
    if (editingBrokerage.value.id) {
      await organizationsApi.updateBrokerage(editingBrokerage.value.id, editingBrokerage.value)
    } else {
      await organizationsApi.createBrokerage(editingBrokerage.value as import('@/services/organizationsApi').CreateBrokerageRequest)
    }
    await fetchBrokerages()
    closeDialog()
  } catch (error: any) {
    console.error('Error saving brokerage:', error)
    alert('Failed to save brokerage: ' + (error.response?.data?.error || error.message))
  } finally {
    saving.value = false
  }
}

const viewBrokerage = (brokerageId: number) => {
  router.push({
    path: '/admin/organizations/branches',
    query: { brokerage_id: brokerageId }
  })
}

const confirmDelete = (brokerage: Brokerage) => {
  brokerageToDelete.value = brokerage
  deleteDialog.value = true
}

const deleteBrokerage = async () => {
  if (!brokerageToDelete.value) return

  deleting.value = true
  try {
    await organizationsApi.deleteBrokerage(brokerageToDelete.value.id!)
    await fetchBrokerages()
    deleteDialog.value = false
    brokerageToDelete.value = null
  } catch (error: any) {
    console.error('Error deleting brokerage:', error)
    alert('Failed to delete brokerage: ' + (error.response?.data?.error || error.message))
  } finally {
    deleting.value = false
  }
}

// Lifecycle
onMounted(() => {
  fetchBrokerages()
})
</script>

<template>
  <div>
    <!-- Header -->
    <VRow>
      <VCol cols="12">
        <div class="d-flex justify-space-between align-center mb-6">
          <div>
            <h2 class="text-headline-large font-weight-bold mb-1">
              Brokerages
            </h2>
            <p class="text-body-large text-medium-emphasis">
              Manage broker organizations and their settings
            </p>
          </div>
          <VBtn
            color="primary"
            prepend-icon="lucide:plus"
            @click="openCreateDialog"
          >
            New Brokerage
          </VBtn>
        </div>
      </VCol>
    </VRow>

    <!-- Filters -->
    <VRow>
      <VCol
        cols="12"
        md="6"
      >
        <VTextField
          v-model="searchQuery"
          prepend-inner-icon="lucide:search"
          label="Search by name or code"
          clearable
          @keyup.enter="handleSearch"
          @click:clear="handleSearch"
        />
      </VCol>
      <VCol
        cols="12"
        md="3"
      >
        <VSelect
          v-model="activeFilter"
          :items="[
            { title: 'All', value: undefined },
            { title: 'Active', value: true },
            { title: 'Inactive', value: false },
          ]"
          label="Status"
          @update:model-value="handleFilterChange"
        />
      </VCol>
      <VCol
        cols="12"
        md="3"
        class="d-flex align-center"
      >
        <VBtn
          color="primary"
          block
          @click="fetchBrokerages"
        >
          <VIcon
            start
            icon="lucide:refresh-cw"
          />
          Refresh
        </VBtn>
      </VCol>
    </VRow>

    <!-- Loading State -->
    <VRow v-if="loading">
      <VCol cols="12">
        <div class="text-center py-8">
          <VProgressCircular
            indeterminate
            color="primary"
            size="64"
          />
          <p class="text-body-large mt-4">
            Loading brokerages...
          </p>
        </div>
      </VCol>
    </VRow>

    <!-- Brokerages Grid -->
    <VRow v-else-if="displayBrokerages.length > 0">
      <VCol
        v-for="brokerage in displayBrokerages"
        :key="brokerage.id"
        cols="12"
        md="6"
        lg="4"
      >
        <VCard
          class="brokerage-card"
          :class="{ 'inactive-card': !brokerage.is_active }"
        >
          <VCardItem>
            <VCardTitle class="d-flex align-center justify-space-between">
              <span>{{ brokerage.name }}</span>
              <VChip
                :color="brokerage.is_active ? 'success' : 'error'"
                size="small"
              >
                {{ brokerage.is_active ? 'Active' : 'Inactive' }}
              </VChip>
            </VCardTitle>
            <VCardSubtitle v-if="brokerage.legal_name">
              {{ brokerage.legal_name }}
            </VCardSubtitle>
          </VCardItem>

          <VCardText>
            <div
              v-if="brokerage.phone || brokerage.email"
              class="d-flex flex-column gap-1"
            >
              <div
                v-if="brokerage.phone"
                class="text-body-medium"
              >
                <VIcon
                  size="small"
                  icon="lucide:phone"
                  class="me-1"
                />
                {{ brokerage.phone }}
              </div>
              <div
                v-if="brokerage.email"
                class="text-body-medium"
              >
                <VIcon
                  size="small"
                  icon="lucide:mail"
                  class="me-1"
                />
                {{ brokerage.email }}
              </div>
            </div>
            <div
              v-if="brokerage.city && brokerage.province"
              class="text-body-medium mt-2"
            >
              <VIcon
                size="small"
                icon="lucide:map-pin"
                class="me-1"
              />
              {{ brokerage.city }}, {{ brokerage.province }}
            </div>
          </VCardText>

          <VCardActions>
            <VBtn
              size="small"
              variant="text"
              @click="viewBrokerage(brokerage.id)"
            >
              View Branches
            </VBtn>
            <VSpacer />
            <VBtn
              size="small"
              color="primary"
              variant="text"
              @click="openEditDialog(brokerage)"
            >
              <VIcon
                start
                icon="lucide:pencil"
              />
              Edit
            </VBtn>
            <VBtn
              size="small"
              color="error"
              variant="text"
              @click="confirmDelete(brokerage)"
            >
              <VIcon
                start
                icon="lucide:trash-2"
              />
              Delete
            </VBtn>
          </VCardActions>
        </VCard>
      </VCol>
    </VRow>

    <!-- Empty State -->
    <VRow v-else>
      <VCol cols="12">
        <VCard class="text-center py-12">
          <VIcon
            icon="lucide:building"
            size="64"
            color="grey-lighten-2"
            class="mb-4"
          />
          <h3 class="text-headline-medium mb-2">
            No Brokerages Found
          </h3>
          <p class="text-body-large text-medium-emphasis mb-4">
            {{ searchQuery ? 'No brokerages match your search criteria.' : 'Get started by creating your first brokerage.' }}
          </p>
          <VBtn
            v-if="!searchQuery"
            color="primary"
            @click="openCreateDialog"
          >
            Create Brokerage
          </VBtn>
        </VCard>
      </VCol>
    </VRow>

    <!-- Brokerage Dialog -->
    <VDialog
      v-model="brokerageDialog"
      max-width="600"
    >
      <VCard v-if="editingBrokerage">
        <VCardTitle>{{ dialogTitle }}</VCardTitle>
        <VCardText>
          <VForm @submit.prevent="saveBrokerage">
            <VTextField
              v-model="editingBrokerage.name"
              label="Brokerage Name"
              required
            />
            <VTextField
              v-model="editingBrokerage.legal_name"
              label="Legal Name"
              class="mt-4"
            />
            <VTextField
              v-model="editingBrokerage.address"
              label="Address"
              class="mt-4"
            />
            <VRow class="mt-4">
              <VCol cols="6">
                <VTextField
                  v-model="editingBrokerage.city"
                  label="City"
                />
              </VCol>
              <VCol cols="3">
                <VTextField
                  v-model="editingBrokerage.province"
                  label="Province"
                />
              </VCol>
              <VCol cols="3">
                <VTextField
                  v-model="editingBrokerage.postal_code"
                  label="Postal Code"
                />
              </VCol>
            </VRow>
            <VRow class="mt-4">
              <VCol cols="6">
                <VTextField
                  v-model="editingBrokerage.phone"
                  label="Phone"
                />
              </VCol>
              <VCol cols="6">
                <VTextField
                  v-model="editingBrokerage.email"
                  label="Email"
                  type="email"
                />
              </VCol>
            </VRow>
            <VTextField
              v-model="editingBrokerage.website"
              label="Website"
              class="mt-4"
            />

            <VCheckbox
              v-model="editingBrokerage.is_active"
              label="Active"
              class="mt-4"
            />
          </VForm>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            @click="closeDialog"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            :loading="saving"
            @click="saveBrokerage"
          >
            Save
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Delete Confirmation Dialog -->
    <VDialog
      v-model="deleteDialog"
      max-width="500"
    >
      <VCard>
        <VCardTitle class="text-headline-medium">
          Delete Brokerage?
        </VCardTitle>
        <VCardText>
          <p class="mb-2">
            Are you sure you want to delete <strong>{{ brokerageToDelete?.name }}</strong>?
          </p>
          <VAlert
            type="warning"
            variant="tonal"
            density="compact"
          >
            This action cannot be undone. The brokerage must have no branches or users to be deleted.
          </VAlert>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            @click="deleteDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="error"
            :loading="deleting"
            @click="deleteBrokerage"
          >
            Delete
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>

<style scoped>
.brokerage-card {
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
}

.brokerage-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
}

.inactive-card {
  opacity: 0.7;
}
</style>

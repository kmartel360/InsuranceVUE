<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import organizationsApi, { type BranchSearchParams } from '@/services/organizationsApi'
import type { Branch, Brokerage } from '@/types'

const router = useRouter()
const route = useRoute()

// State
const branches = ref<Branch[]>([])
const brokerages = ref<Brokerage[]>([])
const loading = ref(false)
const saving = ref(false)
const searchQuery = ref('')
const activeFilter = ref<boolean | undefined>(undefined)
const brokerageFilter = ref<number | undefined>(undefined)
const branchDialog = ref(false)
const editingBranch = ref<Partial<Branch> | null>(null)
const deleteDialog = ref(false)
const branchToDelete = ref<Branch | null>(null)
const deleting = ref(false)

// Computed
const displayBranches = computed(() => {
  return branches.value
})

const dialogTitle = computed(() => {
  return editingBranch.value?.id ? 'Edit Branch' : 'New Branch'
})

const filteredBrokerageName = computed(() => {
  if (!brokerageFilter.value) return null
  const brokerage = brokerages.value.find(b => b.id === brokerageFilter.value)
  return brokerage?.name
})

const clearBrokerageFilter = () => {
  brokerageFilter.value = undefined
  router.replace({ query: {} })
  fetchBranches()
}

// Methods
const fetchBrokerages = async () => {
  try {
    const response = await organizationsApi.getBrokerages({ is_active: true })
    brokerages.value = response.brokerages || []
  } catch (error) {
    console.error('Error fetching brokerages:', error)
    brokerages.value = []
  }
}

const fetchBranches = async () => {
  loading.value = true
  try {
    const params: BranchSearchParams = {
      search: searchQuery.value || undefined,
      is_active: activeFilter.value,
      brokerage_id: brokerageFilter.value,
    }
    const response = await organizationsApi.getBranches(params)
    branches.value = response.branches || []
  } catch (error: any) {
    console.error('Error fetching branches:', error)
    branches.value = []
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  fetchBranches()
}

const handleFilterChange = () => {
  fetchBranches()
}

const openCreateDialog = () => {
  editingBranch.value = {
    name: '',
    office_code: '',
    is_active: true,
    brokerage_id: undefined,
    address1: '',
  }
  branchDialog.value = true
}

const openEditDialog = (branch: Branch) => {
  editingBranch.value = { ...branch }
  branchDialog.value = true
}

const closeDialog = () => {
  branchDialog.value = false
  editingBranch.value = null
}

const saveBranch = async () => {
  if (!editingBranch.value) return

  saving.value = true
  try {
    if (editingBranch.value.id) {
      await organizationsApi.updateBranch(editingBranch.value.id, editingBranch.value)
    } else {
      await organizationsApi.createBranch(editingBranch.value as import('@/services/organizationsApi').CreateBranchRequest)
    }
    await fetchBranches()
    closeDialog()
  } catch (error: any) {
    console.error('Error saving branch:', error)
    alert('Failed to save branch: ' + (error.response?.data?.error || error.message))
  } finally {
    saving.value = false
  }
}

const viewBranch = (branchId: number) => {
  router.push({
    name: 'BranchDetails',
    params: { id: branchId }
  })
}

const confirmDelete = (branch: Branch) => {
  branchToDelete.value = branch
  deleteDialog.value = true
}

const deleteBranch = async () => {
  if (!branchToDelete.value) return
  deleting.value = true
  try {
    await organizationsApi.deleteBranch(branchToDelete.value.id!)
    await fetchBranches()
    deleteDialog.value = false
    branchToDelete.value = null
  } catch (error: any) {
    console.error('Error deleting branch:', error)
    alert('Failed to delete branch: ' + (error.response?.data?.error || error.message))
  } finally {
    deleting.value = false
  }
}

const getBrokerageName = (brokerageId: number) => {
  const brokerage = brokerages.value.find(b => b.id === brokerageId)
  return brokerage?.name || 'Unknown'
}

// Lifecycle
onMounted(async () => {
  // Check for brokerage_id in query params
  const brokerageIdParam = route.query.brokerage_id
  if (brokerageIdParam) {
    brokerageFilter.value = parseInt(brokerageIdParam as string, 10)
  }
  
  await fetchBrokerages()
  await fetchBranches()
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
              Branches
            </h2>
            <p class="text-body-large text-medium-emphasis">
              Manage branch locations and their settings
            </p>
          </div>
          <VBtn
            color="primary"
            prepend-icon="lucide:plus"
            @click="openCreateDialog"
          >
            New Branch
          </VBtn>
        </div>
      </VCol>
    </VRow>

    <!-- Brokerage Filter Indicator -->
    <VRow v-if="filteredBrokerageName">
      <VCol cols="12">
        <VAlert
          type="info"
          variant="tonal"
          closable
          @click:close="clearBrokerageFilter"
        >
          <div class="d-flex align-center">
            <VIcon
              icon="lucide:filter"
              class="me-2"
            />
            <span>Showing branches for: <strong>{{ filteredBrokerageName }}</strong></span>
          </div>
        </VAlert>
      </VCol>
    </VRow>

    <!-- Filters -->
    <VRow>
      <VCol
        cols="12"
        md="4"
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
          v-model="brokerageFilter"
          :items="[
            { title: 'All Brokerages', value: undefined },
            ...(brokerages || []).map(b => ({ title: b.name, value: b.id })),
          ]"
          label="Brokerage"
          @update:model-value="handleFilterChange"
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
        md="2"
        class="d-flex align-center"
      >
        <VBtn
          color="primary"
          block
          @click="fetchBranches"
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
            Loading branches...
          </p>
        </div>
      </VCol>
    </VRow>

    <!-- Branches Table -->
    <VRow v-else-if="displayBranches.length > 0">
      <VCol cols="12">
        <VCard>
          <VTable>
            <thead>
              <tr>
                <th>Branch</th>
                <th>Brokerage</th>
                <th>Office Code</th>
                <th>Location</th>
                <th>Contact</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="branch in displayBranches"
                :key="branch.id"
                :class="{ 'inactive-row': !branch.is_active }"
                class="branch-row clickable-row"
                @click="viewBranch(branch.id)"
              >
                <td>
                  <div class="font-weight-medium">
                    {{ branch.name }}
                  </div>
                  <div class="text-body-small text-medium-emphasis">
                    Code: {{ branch.code }}
                  </div>
                </td>
                <td>{{ getBrokerageName(branch.brokerage_id) }}</td>
                <td>
                  <VChip
                    size="small"
                    color="info"
                    variant="outlined"
                  >
                    {{ branch.office_code }}
                  </VChip>
                </td>
                <td>
                  <div
                    v-if="branch.city || branch.province"
                    class="text-body-medium"
                  >
                    {{ branch.city }}{{ branch.city && branch.province ? ', ' : '' }}{{ branch.province }}
                  </div>
                  <div
                    v-else
                    class="text-body-small text-medium-emphasis"
                  >
                    No location
                  </div>
                </td>
                <td>
                  <div
                    v-if="branch.phone"
                    class="text-body-medium"
                  >
                    <VIcon
                      size="x-small"
                      icon="lucide:phone"
                      class="me-1"
                    />
                    {{ branch.phone }}
                  </div>
                  <div
                    v-if="branch.email"
                    class="text-body-medium"
                  >
                    <VIcon
                      size="x-small"
                      icon="lucide:mail"
                      class="me-1"
                    />
                    {{ branch.email }}
                  </div>
                </td>
                <td>
                  <VChip
                    :color="branch.is_active ? 'success' : 'error'"
                    size="small"
                  >
                    {{ branch.is_active ? 'Active' : 'Inactive' }}
                  </VChip>
                </td>
                <td>
                  <div class="d-flex gap-1">
                    <VBtn
                      size="small"
                      icon
                      variant="text"
                      @click.stop="viewBranch(branch.id)"
                    >
                      <VIcon icon="lucide:eye" />
                      <VTooltip activator="parent">
                        View Details
                      </VTooltip>
                    </VBtn>
                    <VBtn
                      size="small"
                      icon
                      variant="text"
                      color="primary"
                      @click.stop="openEditDialog(branch)"
                    >
                      <VIcon icon="lucide:pencil" />
                      <VTooltip activator="parent">
                        Edit
                      </VTooltip>
                    </VBtn>
                    <VBtn
                      size="small"
                      icon
                      variant="text"
                      color="error"
                      @click.stop="confirmDelete(branch)"
                    >
                      <VIcon icon="lucide:trash-2" />
                      <VTooltip activator="parent">
                        Delete
                      </VTooltip>
                    </VBtn>
                  </div>
                </td>
              </tr>
            </tbody>
          </VTable>
        </VCard>
      </VCol>
    </VRow>

    <!-- Empty State -->
    <VRow v-else>
      <VCol cols="12">
        <VCard class="text-center py-12">
          <VIcon
            icon="lucide:map-pin"
            size="64"
            color="grey-lighten-2"
            class="mb-4"
          />
          <h3 class="text-headline-medium mb-2">
            No Branches Found
          </h3>
          <p class="text-body-large text-medium-emphasis mb-4">
            {{ searchQuery ? 'No branches match your search criteria.' : 'Get started by creating your first branch.' }}
          </p>
          <VBtn
            v-if="!searchQuery"
            color="primary"
            @click="openCreateDialog"
          >
            Create Branch
          </VBtn>
        </VCard>
      </VCol>
    </VRow>

    <!-- Delete Confirmation Dialog -->
    <VDialog
      v-model="deleteDialog"
      max-width="480"
    >
      <VCard>
        <VCardTitle class="pa-4">
          Delete Branch?
        </VCardTitle>
        <VCardText>
          <p>Are you sure you want to delete <strong>{{ branchToDelete?.name }}</strong>?</p>
          <p class="text-body-medium text-medium-emphasis mt-2">
            This action cannot be undone. The branch must have no users, policies, or child branches to be deleted.
          </p>
        </VCardText>
        <VCardActions class="pa-4">
          <VSpacer />
          <VBtn
            variant="text"
            @click="deleteDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="error"
            :loading="deleting"
            @click="deleteBranch"
          >
            Delete
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Branch Dialog -->
    <VDialog
      v-model="branchDialog"
      max-width="600"
    >
      <VCard v-if="editingBranch">
        <VCardTitle>{{ dialogTitle }}</VCardTitle>
        <VCardText>
          <VForm @submit.prevent="saveBranch">
            <VSelect
              v-model="editingBranch.brokerage_id"
              :items="brokerages"
              item-title="name"
              item-value="id"
              label="Brokerage"
              required
            />
            <VTextField
              v-model="editingBranch.name"
              label="Branch Name"
              class="mt-4"
              required
            />
            <VTextField
              v-model="editingBranch.office_code"
              label="Office Code"
              class="mt-4"
              required
            />
            <VTextField
              v-model="editingBranch.address1"
              label="Address"
              class="mt-4"
            />
            <VRow class="mt-4">
              <VCol cols="6">
                <VTextField
                  v-model="editingBranch.city"
                  label="City"
                />
              </VCol>
              <VCol cols="3">
                <VTextField
                  v-model="editingBranch.province"
                  label="Province"
                />
              </VCol>
              <VCol cols="3">
                <VTextField
                  v-model="editingBranch.postal_code"
                  label="Postal Code"
                />
              </VCol>
            </VRow>
            <VRow class="mt-4">
              <VCol cols="6">
                <VTextField
                  v-model="editingBranch.phone"
                  label="Phone"
                />
              </VCol>
              <VCol cols="6">
                <VTextField
                  v-model="editingBranch.email"
                  label="Email"
                  type="email"
                />
              </VCol>
            </VRow>
            <VCheckbox
              v-model="editingBranch.is_active"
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
            @click="saveBranch"
          >
            Save
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>

<style scoped>
.branch-row {
  transition: background-color 0.2s;
}

.clickable-row {
  cursor: pointer;
}

.branch-row:hover {
  background-color: rgba(var(--v-theme-primary), 0.04);
}

.inactive-row {
  opacity: 0.6;
}
</style>

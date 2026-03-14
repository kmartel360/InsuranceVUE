<script setup lang="ts">
// @ts-nocheck
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import userManagementApi from '@/services/userManagementApi'
import organizationsApi from '@/services/organizationsApi'
import { formatDate as formatDateUtil } from '@/utils/dateFormat'

const router = useRouter()

// State
const users = ref([])
const roles = ref([])
const brokerages = ref([])
const branches = ref([])
const loading = ref(false)
const searchQuery = ref('')
const activeFilter = ref('')
const roleFilter = ref('')
const brokerageFilter = ref('')
const page = ref(1)
const perPage = ref(25)
const totalUsers = ref(0)
const totalPages = ref(1)

// Dialogs
const showPasswordDialog = ref(false)
const showDeleteDialog = ref(false)

const passwordForm = ref({
  userId: null,
  userEmail: '',
  newPassword: '',
  confirmPassword: ''
})

const deleteTarget = ref(null)

// Snackbar
const snackbar = ref({
  show: false,
  message: '',
  color: 'success'
})

// Computed
const filteredUsersCount = computed(() => totalUsers.value)

const paginationOptions = computed(() => [10, 25, 50, 100])

const selectedBrokerageBranches = computed(() => {
  const brokerageId = editForm.value.brokerage_id || createForm.value.brokerage_id
  if (!brokerageId) return []
  return branches.value.filter(b => b.brokerage_id === brokerageId)
})

// Table headers
const headers = [
  { title: 'Name/Email', key: 'email', sortable: true },
  { title: 'Employee #', key: 'employee_number', sortable: true },
  { title: 'Branch', key: 'branch', sortable: false },
  { title: 'Role/Level', key: 'role', sortable: false },
  { title: 'License', key: 'license', sortable: false },
  { title: 'Status', key: 'active', sortable: true },
  { title: 'Actions', key: 'actions', sortable: false, align: 'end' }
]

// Methods
const loadUsers = async () => {
  loading.value = true
  try {
    const params = {
      page: page.value,
      per_page: perPage.value
    }
    
    if (searchQuery.value) {
      params.search = searchQuery.value
    }
    
    if (activeFilter.value !== '') {
      params.active = activeFilter.value
    }
    
    if (roleFilter.value) {
      params.role = roleFilter.value
    }
    
    if (brokerageFilter.value) {
      params.brokerage_id = brokerageFilter.value
    }
    
    const response = await userManagementApi.getUsers(params)
    
    // Handle response structure - backend sends {data: [...], total: X, page: Y}
    if (Array.isArray(response)) {
      // If response is already unwrapped to just the array (shouldn't happen)
      users.value = response
      totalUsers.value = response.length
      totalPages.value = 1
      console.warn('[USER_MGMT] Received array directly, pagination info lost')
    } else if (response && response.data) {
      // Correct structure: {data: [...], total: X, page: Y}
      users.value = response.data
      totalUsers.value = response.total || 0
      totalPages.value = response.total_pages || 1
    } else {
      // Fallback
      users.value = []
      totalUsers.value = 0
      totalPages.value = 1
      console.error('[USER_MGMT] Unexpected response structure:', response)
    }
  } catch (error) {
    console.error('Error loading users:', error)
    showSnackbar('Failed to load users', 'error')
  } finally {
    loading.value = false
  }
}

const loadRoles = async () => {
  try {
    const response = await userManagementApi.getRoles()
    roles.value = response.data || []
  } catch (error) {
    console.error('Error loading roles:', error)
  }
}

const loadBrokerages = async () => {
  try {
    const response = await organizationsApi.getBrokerages({ is_active: true })
    brokerages.value = response.brokerages || []
  } catch (error) {
    console.error('Error loading brokerages:', error)
  }
}

const loadBranches = async () => {
  try {
    const response = await organizationsApi.getBranches({ is_active: true })
    branches.value = response.branches || []
  } catch (error) {
    console.error('Error loading branches:', error)
  }
}

const createNewUser = () => {
  router.push('/admin/user-management/new')
}

const editUser = (userId) => {
  router.push(`/admin/user-management/${userId}/edit`)
}

const openPasswordDialog = (user) => {
  passwordForm.value = {
    userId: user.id,
    userEmail: user.email,
    newPassword: '',
    confirmPassword: ''
  }
  showPasswordDialog.value = true
}

const openDeleteDialog = (user) => {
  deleteTarget.value = user
  showDeleteDialog.value = true
}

const resetPassword = async () => {
  if (!validatePasswordForm()) return
  
  loading.value = true
  try {
    await userManagementApi.resetPassword(
      passwordForm.value.userId,
      passwordForm.value.newPassword
    )
    
    showSnackbar('Password reset successfully', 'success')
    showPasswordDialog.value = false
  } catch (error) {
    console.error('Error resetting password:', error)
    showSnackbar(error.response?.data?.error || 'Failed to reset password', 'error')
  } finally {
    loading.value = false
  }
}

const deleteUser = async () => {
  if (!deleteTarget.value) return
  
  loading.value = true
  try {
    await userManagementApi.deleteUser(deleteTarget.value.id)
    showSnackbar('User deactivated successfully', 'success')
    showDeleteDialog.value = false
    deleteTarget.value = null
    loadUsers()
  } catch (error) {
    console.error('Error deleting user:', error)
    showSnackbar(error.response?.data?.error || 'Failed to deactivate user', 'error')
  } finally {
    loading.value = false
  }
}

const validatePasswordForm = () => {
  if (!passwordForm.value.newPassword) {
    showSnackbar('New password is required', 'error')
    return false
  }
  if (passwordForm.value.newPassword !== passwordForm.value.confirmPassword) {
    showSnackbar('Passwords do not match', 'error')
    return false
  }
  if (passwordForm.value.newPassword.length < 6) {
    showSnackbar('Password must be at least 6 characters', 'error')
    return false
  }
  return true
}

const showSnackbar = (message, color = 'success') => {
  snackbar.value = {
    show: true,
    message,
    color
  }
}

const formatDate = (dateString) => {
  if (!dateString) return 'N/A'
  return formatDateUtil(dateString)
}

const getRoleNames = (userRoles) => {
  return userRoles.map(r => r.name).join(', ') || 'None'
}

const getUserFullName = (user) => {
  const first = user.personal_info?.first_name || ''
  const last = user.personal_info?.last_name || ''
  return `${first} ${last}`.trim() || user.username || user.email
}

const getBrokerageName = (brokerageId) => {
  const brokerage = brokerages.value.find(b => b.id === brokerageId)
  return brokerage?.name || ''
}

const getBranchName = (branchId) => {
  const branch = branches.value.find(b => b.id === branchId)
  return branch?.name || ''
}

// Lifecycle
onMounted(() => {
  loadUsers()
  loadRoles()
  loadBrokerages()
  loadBranches()
})
</script>

<template>
  <VRow>
    <VCol cols="12">
      <VCard>
        <VCardTitle class="d-flex align-center justify-space-between">
          <div class="d-flex align-center gap-2">
            <VIcon icon="lucide:user-cog" />
            <span>User Management</span>
          </div>
          <VBtn
            color="primary"
            @click="createNewUser"
            prepend-icon="lucide:user-plus"
          >
            Create User
          </VBtn>
        </VCardTitle>

        <VCardText>
          <!-- Filters -->
          <VRow class="mb-4">
            <VCol cols="12" md="3">
              <VTextField
                v-model="searchQuery"
                placeholder="Search..."
                prepend-inner-icon="lucide:search"
                clearable
                @update:model-value="loadUsers"
              />
            </VCol>
            <VCol cols="12" md="2">
              <VSelect
                v-model="activeFilter"
                :items="[
                  { title: 'All Status', value: '' },
                  { title: 'Active', value: 'true' },
                  { title: 'Inactive', value: 'false' }
                ]"
                placeholder="Status"
                clearable
                @update:model-value="loadUsers"
              />
            </VCol>
            <VCol cols="12" md="2">
              <VSelect
                v-model="roleFilter"
                :items="[
                  { title: 'All Roles', value: '' },
                  ...roles.map(r => ({ title: r.name, value: r.name }))
                ]"
                placeholder="Role"
                clearable
                @update:model-value="loadUsers"
              />
            </VCol>
            <VCol cols="12" md="3">
              <VSelect
                v-model="brokerageFilter"
                :items="brokerages"
                item-title="name"
                item-value="id"
                placeholder="Brokerage"
                clearable
                @update:model-value="loadUsers"
              />
            </VCol>
            <VCol cols="12" md="2">
              <VBtn
                color="secondary"
                variant="outlined"
                block
                @click="loadUsers"
                prepend-icon="lucide:refresh-cw"
              >
                Refresh
              </VBtn>
            </VCol>
          </VRow>

          <!-- Users Table -->
          <VDataTable
            :headers="headers"
            :items="users"
            :loading="loading"
            :items-per-page="perPage"
            hide-default-footer
          >
            <template #item.email="{ item }">
              <div>
                <div class="font-weight-medium">
                  {{ getUserFullName(item) }}
                </div>
                <div class="text-caption text-medium-emphasis">
                  {{ item.email }}
                </div>
              </div>
            </template>

            <template #item.employee_number="{ item }">
              <VChip
                v-if="item.employee_number"
                size="small"
                variant="outlined"
              >
                {{ item.employee_number }}
              </VChip>
              <span v-else class="text-grey">-</span>
            </template>

            <template #item.branch="{ item }">
              <div v-if="item.branch_id">
                <div class="text-body-2">
                  {{ getBranchName(item.branch_id) }}
                </div>
                <div class="text-caption text-medium-emphasis">
                  {{ getBrokerageName(item.brokerage_id) }}
                </div>
              </div>
              <span v-else class="text-grey">Not assigned</span>
            </template>

            <template #item.role="{ item }">
              <div>
                <VChip
                  v-for="role in item.roles"
                  :key="role.id"
                  size="small"
                  class="mr-1 mb-1"
                  color="info"
                >
                  {{ role.name }}
                </VChip>
                <div v-if="item.user_level" class="text-caption text-medium-emphasis mt-1">
                  {{ item.user_level.replace('_', ' ').toUpperCase() }}
                </div>
              </div>
            </template>

            <template #item.license="{ item }">
              <div v-if="item.license_number">
                <div class="text-body-2">
                  {{ item.license_number }}
                </div>
                <div class="text-caption text-medium-emphasis">
                  {{ item.license_province }} • Exp: {{ formatDate(item.license_expiry) }}
                </div>
              </div>
              <span v-else class="text-grey">-</span>
            </template>

            <template #item.active="{ item }">
              <VChip
                :color="item.active ? 'success' : 'error'"
                size="small"
              >
                {{ item.active ? 'Active' : 'Inactive' }}
              </VChip>
            </template>

            <template #item.actions="{ item }">
              <VBtn
                icon
                size="small"
                variant="text"
                @click="editUser(item.id)"
              >
                <VIcon icon="lucide:pencil" />
                <VTooltip activator="parent">
                  Edit
                </VTooltip>
              </VBtn>
              <VBtn
                icon
                size="small"
                variant="text"
                @click="openPasswordDialog(item)"
              >
                <VIcon icon="lucide:key-round" />
                <VTooltip activator="parent">
                  Reset Password
                </VTooltip>
              </VBtn>
              <VBtn
                icon
                size="small"
                variant="text"
                color="error"
                @click="openDeleteDialog(item)"
              >
                <VIcon icon="lucide:user-x" />
                <VTooltip activator="parent">
                  Deactivate
                </VTooltip>
              </VBtn>
            </template>
          </VDataTable>

          <!-- Pagination -->
          <div class="d-flex justify-space-between align-center mt-4">
            <VSelect
              v-model="perPage"
              :items="paginationOptions"
              label="Items per page"
              style="max-width: 150px"
              @update:model-value="loadUsers"
            />
            <VPagination
              v-model="page"
              :length="totalPages"
              :total-visible="7"
              @update:model-value="loadUsers"
            />
            <div class="text-body-2">
              Showing {{ users.length }} of {{ totalUsers }} users
            </div>
          </div>
        </VCardText>
      </VCard>
    </VCol>
  </VRow>

  <!-- Password Reset Dialog -->
  <VDialog v-model="showPasswordDialog" max-width="500">
    <VCard>
      <VCardTitle>Reset Password</VCardTitle>
      <VCardText>
        <p class="mb-4 text-body-2">
          Resetting password for: <strong>{{ passwordForm.userEmail }}</strong>
        </p>
        <VForm @submit.prevent="resetPassword">
          <VTextField
            v-model="passwordForm.newPassword"
            label="New Password *"
            type="password"
            required
            class="mb-3"
          />
          <VTextField
            v-model="passwordForm.confirmPassword"
            label="Confirm Password *"
            type="password"
            required
          />
        </VForm>
      </VCardText>
      <VCardActions>
        <VSpacer />
        <VBtn variant="text" @click="showPasswordDialog = false">Cancel</VBtn>
        <VBtn color="primary" @click="resetPassword">Reset Password</VBtn>
      </VCardActions>
    </VCard>
  </VDialog>

  <!-- Delete Confirmation Dialog -->
  <VDialog v-model="showDeleteDialog" max-width="450">
    <VCard>
      <VCardTitle>Deactivate User</VCardTitle>
      <VCardText>
        <p>Are you sure you want to deactivate this user?</p>
        <p class="mt-2">
          <strong>Email:</strong> {{ deleteTarget?.email }}<br>
          <strong>Username:</strong> {{ deleteTarget?.username || 'N/A' }}
        </p>
        <VAlert type="warning" class="mt-3">
          The user will be deactivated (set to inactive status) and will not be able to log in.
        </VAlert>
      </VCardText>
      <VCardActions>
        <VSpacer />
        <VBtn variant="text" @click="showDeleteDialog = false">Cancel</VBtn>
        <VBtn color="error" @click="deleteUser">Deactivate</VBtn>
      </VCardActions>
    </VCard>
  </VDialog>

  <!-- Snackbar -->
  <VSnackbar
    v-model="snackbar.show"
    :color="snackbar.color"
    :timeout="3000"
    location="top"
  >
    {{ snackbar.message }}
  </VSnackbar>
</template>

<style scoped>
.gap-2 {
  gap: 0.5rem;
}
</style>

<script setup>
import { ref, computed, onMounted } from 'vue'
import userManagementApi from '@/services/userManagementApi'
import { formatDate as formatDateUtil } from '@/utils/dateFormat'

// State
const users = ref([])
const roles = ref([])
const loading = ref(false)
const searchQuery = ref('')
const activeFilter = ref('')
const roleFilter = ref('')
const page = ref(1)
const perPage = ref(25)
const totalUsers = ref(0)
const totalPages = ref(1)

// Dialogs
const showCreateDialog = ref(false)
const showEditDialog = ref(false)
const showPasswordDialog = ref(false)
const showDeleteDialog = ref(false)

// Form data
const createForm = ref({
  email: '',
  username: '',
  password: '',
  confirmPassword: '',
  active: true,
  is_admin: false,
  role_ids: []
})

const editForm = ref({
  id: null,
  email: '',
  username: '',
  active: true,
  is_admin: false,
  role_ids: []
})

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

// Table headers
const headers = [
  { title: 'Email', key: 'email', sortable: true },
  { title: 'Username', key: 'username', sortable: true },
  { title: 'Roles', key: 'roles', sortable: false },
  { title: 'Admin', key: 'is_admin', sortable: true },
  { title: 'Status', key: 'active', sortable: true },
  { title: 'Created', key: 'created_at', sortable: true },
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
    
    const response = await userManagementApi.getUsers(params)
    console.log('[USER_MGMT] API Response:', response)
    console.log('[USER_MGMT] Response type:', typeof response)
    console.log('[USER_MGMT] Is array:', Array.isArray(response))
    console.log('[USER_MGMT] Response keys:', response ? Object.keys(response) : 'null')
    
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

const openCreateDialog = () => {
  createForm.value = {
    email: '',
    username: '',
    password: '',
    confirmPassword: '',
    active: true,
    is_admin: false,
    role_ids: []
  }
  showCreateDialog.value = true
}

const openEditDialog = (user) => {
  editForm.value = {
    id: user.id,
    email: user.email,
    username: user.username || '',
    active: user.active,
    is_admin: user.is_admin,
    role_ids: user.roles.map(r => r.id)
  }
  showEditDialog.value = true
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

const createUser = async () => {
  if (!validateCreateForm()) return
  
  loading.value = true
  try {
    await userManagementApi.createUser({
      email: createForm.value.email,
      username: createForm.value.username || null,
      password: createForm.value.password,
      active: createForm.value.active,
      is_admin: createForm.value.is_admin,
      role_ids: createForm.value.role_ids,
      confirmed: true
    })
    
    showSnackbar('User created successfully', 'success')
    showCreateDialog.value = false
    loadUsers()
  } catch (error) {
    console.error('Error creating user:', error)
    showSnackbar(error.response?.data?.error || 'Failed to create user', 'error')
  } finally {
    loading.value = false
  }
}

const updateUser = async () => {
  if (!validateEditForm()) return
  
  loading.value = true
  try {
    await userManagementApi.updateUser(editForm.value.id, {
      email: editForm.value.email,
      username: editForm.value.username || null,
      active: editForm.value.active,
      is_admin: editForm.value.is_admin,
      role_ids: editForm.value.role_ids
    })
    
    showSnackbar('User updated successfully', 'success')
    showEditDialog.value = false
    loadUsers()
  } catch (error) {
    console.error('Error updating user:', error)
    showSnackbar(error.response?.data?.error || 'Failed to update user', 'error')
  } finally {
    loading.value = false
  }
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

const validateCreateForm = () => {
  if (!createForm.value.email) {
    showSnackbar('Email is required', 'error')
    return false
  }
  if (!createForm.value.password) {
    showSnackbar('Password is required', 'error')
    return false
  }
  if (createForm.value.password !== createForm.value.confirmPassword) {
    showSnackbar('Passwords do not match', 'error')
    return false
  }
  if (createForm.value.password.length < 6) {
    showSnackbar('Password must be at least 6 characters', 'error')
    return false
  }
  return true
}

const validateEditForm = () => {
  if (!editForm.value.email) {
    showSnackbar('Email is required', 'error')
    return false
  }
  return true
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

// Lifecycle
onMounted(() => {
  loadUsers()
  loadRoles()
})
</script>

<template>
  <VRow>
    <VCol cols="12">
      <VCard>
        <VCardTitle class="d-flex align-center justify-space-between">
          <div class="d-flex align-center gap-2">
            <VIcon icon="ri-user-settings-line" />
            <span>User Management</span>
          </div>
          <VBtn
            color="primary"
            @click="openCreateDialog"
            prepend-icon="ri-user-add-line"
          >
            Create User
          </VBtn>
        </VCardTitle>

        <VCardText>
          <!-- Filters -->
          <VRow class="mb-4">
            <VCol cols="12" md="4">
              <VTextField
                v-model="searchQuery"
                placeholder="Search by email or username..."
                prepend-inner-icon="ri-search-line"
                clearable
                @update:model-value="loadUsers"
              />
            </VCol>
            <VCol cols="12" md="3">
              <VSelect
                v-model="activeFilter"
                :items="[
                  { title: 'All Status', value: '' },
                  { title: 'Active', value: 'true' },
                  { title: 'Inactive', value: 'false' }
                ]"
                placeholder="Filter by status"
                clearable
                @update:model-value="loadUsers"
              />
            </VCol>
            <VCol cols="12" md="3">
              <VSelect
                v-model="roleFilter"
                :items="[
                  { title: 'All Roles', value: '' },
                  ...roles.map(r => ({ title: r.name, value: r.name }))
                ]"
                placeholder="Filter by role"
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
                prepend-icon="ri-refresh-line"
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
            <template #item.roles="{ item }">
              <VChip
                v-for="role in item.roles"
                :key="role.id"
                size="small"
                class="mr-1"
                color="info"
              >
                {{ role.name }}
              </VChip>
              <span v-if="item.roles.length === 0" class="text-grey">None</span>
            </template>

            <template #item.is_admin="{ item }">
              <VChip
                :color="item.is_admin ? 'success' : 'default'"
                size="small"
              >
                {{ item.is_admin ? 'Yes' : 'No' }}
              </VChip>
            </template>

            <template #item.active="{ item }">
              <VChip
                :color="item.active ? 'success' : 'error'"
                size="small"
              >
                {{ item.active ? 'Active' : 'Inactive' }}
              </VChip>
            </template>

            <template #item.created_at="{ item }">
              {{ formatDate(item.created_at) }}
            </template>

            <template #item.actions="{ item }">
              <VBtn
                icon
                size="small"
                variant="text"
                @click="openEditDialog(item)"
                title="Edit user"
              >
                <VIcon icon="ri-pencil-line" />
              </VBtn>
              <VBtn
                icon
                size="small"
                variant="text"
                @click="openPasswordDialog(item)"
                title="Reset password"
              >
                <VIcon icon="ri-lock-password-line" />
              </VBtn>
              <VBtn
                icon
                size="small"
                variant="text"
                color="error"
                @click="openDeleteDialog(item)"
                title="Deactivate user"
              >
                <VIcon icon="ri-user-unfollow-line" />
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

  <!-- Create User Dialog -->
  <VDialog v-model="showCreateDialog" max-width="600">
    <VCard>
      <VCardTitle>Create New User</VCardTitle>
      <VCardText>
        <VForm @submit.prevent="createUser">
          <VTextField
            v-model="createForm.email"
            label="Email *"
            type="email"
            required
            class="mb-3"
          />
          <VTextField
            v-model="createForm.username"
            label="Username"
            class="mb-3"
          />
          <VTextField
            v-model="createForm.password"
            label="Password *"
            type="password"
            required
            class="mb-3"
          />
          <VTextField
            v-model="createForm.confirmPassword"
            label="Confirm Password *"
            type="password"
            required
            class="mb-3"
          />
          <VSelect
            v-model="createForm.role_ids"
            :items="roles"
            item-title="name"
            item-value="id"
            label="Roles"
            multiple
            chips
            class="mb-3"
          />
          <VCheckbox
            v-model="createForm.is_admin"
            label="Admin User"
            class="mb-2"
          />
          <VCheckbox
            v-model="createForm.active"
            label="Active"
          />
        </VForm>
      </VCardText>
      <VCardActions>
        <VSpacer />
        <VBtn variant="text" @click="showCreateDialog = false">Cancel</VBtn>
        <VBtn color="primary" @click="createUser">Create</VBtn>
      </VCardActions>
    </VCard>
  </VDialog>

  <!-- Edit User Dialog -->
  <VDialog v-model="showEditDialog" max-width="600">
    <VCard>
      <VCardTitle>Edit User</VCardTitle>
      <VCardText>
        <VForm @submit.prevent="updateUser">
          <VTextField
            v-model="editForm.email"
            label="Email *"
            type="email"
            required
            class="mb-3"
          />
          <VTextField
            v-model="editForm.username"
            label="Username"
            class="mb-3"
          />
          <VSelect
            v-model="editForm.role_ids"
            :items="roles"
            item-title="name"
            item-value="id"
            label="Roles"
            multiple
            chips
            class="mb-3"
          />
          <VCheckbox
            v-model="editForm.is_admin"
            label="Admin User"
            class="mb-2"
          />
          <VCheckbox
            v-model="editForm.active"
            label="Active"
          />
        </VForm>
      </VCardText>
      <VCardActions>
        <VSpacer />
        <VBtn variant="text" @click="showEditDialog = false">Cancel</VBtn>
        <VBtn color="primary" @click="updateUser">Update</VBtn>
      </VCardActions>
    </VCard>
  </VDialog>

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

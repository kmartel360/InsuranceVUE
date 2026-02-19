<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import userManagementApi from '@/services/userManagementApi'
import organizationsApi from '@/services/organizationsApi'
import { formatDate as formatDateUtil } from '@/utils/dateFormat'

const route = useRoute()
const router = useRouter()

// State
const loading = ref(false)
const roles = ref([])
const brokerages = ref([])
const branches = ref([])
const activeTab = ref(0)
const isEditMode = computed(() => !!route.params.id)
const pageTitle = computed(() => isEditMode.value ? 'Edit User' : 'Create New User')

// ─── Commission Agreements ────────────────────────────────────────────────
const agreements = ref([])
const loadingAgreements = ref(false)
const agrDialog = ref(false)
const editingAgr = ref(null)
const savingAgr = ref(false)
const agrForm = ref({
  transaction_type: 'NBS',
  user_percentage: 0,
  effective_date: new Date().toISOString().slice(0, 10),
  end_date: '',
  notes: '',
})

// Form data
const form = ref({
  id: null,
  email: '',
  username: '',
  password: '',
  confirmPassword: '',
  active: true,
  is_admin: false,
  role_ids: [],
  first_name: '',
  middle_name: '',
  last_name: '',
  brokerage_id: null,
  branch_id: null,
  user_level: 'agent',
  department: '',
  employment_type: 'full_time',
  employee_number: '',
  hire_date: null,
  license_number: '',
  license_expiry: null,
  license_province: ''
})

// Snackbar
const snackbar = ref({ show: false, message: '', color: 'success' })

// Constants
const userLevels = [
  { title: 'Agent', value: 'agent' },
  { title: 'Branch Manager', value: 'branch_manager' },
  { title: 'Regional Manager', value: 'regional_manager' },
  { title: 'Corporate', value: 'corporate' }
]

const employmentTypes = [
  { title: 'Full Time', value: 'full_time' },
  { title: 'Part Time', value: 'part_time' },
  { title: 'Contractor', value: 'contractor' },
  { title: 'Commission Only', value: 'commission_only' }
]

const provinces = ['AB', 'BC', 'MB', 'NB', 'NL', 'NS', 'NT', 'NU', 'ON', 'PE', 'QC', 'SK', 'YT']

const agrHeaders = [
  { title: 'Type', key: 'transaction_type', width: 90 },
  { title: 'User %', key: 'user_percentage', align: 'end' },
  { title: 'Branch', key: 'branch_name' },
  { title: 'Effective', key: 'effective_date' },
  { title: 'End Date', key: 'end_date' },
  { title: 'Status', key: 'is_active', align: 'center' },
  { title: 'Notes', key: 'notes' },
  { title: '', key: 'actions', sortable: false, align: 'end', width: 80 },
]

// Computed
const selectedBrokerageBranches = computed(() => {
  if (!form.value.brokerage_id) return []
  return branches.value.filter(b => b.brokerage_id === form.value.brokerage_id)
})

const formValid = computed(() => {
  if (!form.value.email) return false
  if (!isEditMode.value) {
    if (!form.value.password) return false
    if (form.value.password !== form.value.confirmPassword) return false
    if (form.value.password.length < 6) return false
  }
  return true
})

// Methods
const loadUser = async () => {
  if (!route.params.id) return
  loading.value = true
  try {
    const user = await userManagementApi.getUser(Number(route.params.id))
    const pi = user.personal_info || {}
    form.value = {
      id: user.id,
      email: user.email,
      username: user.username || '',
      password: '',
      confirmPassword: '',
      active: user.active,
      is_admin: user.is_admin,
      role_ids: user.roles?.map(r => r.id) || [],
      first_name: pi.first_name || '',
      middle_name: pi.middle_name || '',
      last_name: pi.last_name || '',
      brokerage_id: user.brokerage_id,
      branch_id: user.branch_id,
      user_level: user.user_level || 'agent',
      department: user.department || '',
      employment_type: user.employment_type || 'full_time',
      employee_number: user.employee_number || '',
      hire_date: user.hire_date || null,
      license_number: user.license_number || '',
      license_expiry: user.license_expiry || null,
      license_province: user.license_province || ''
    }
  } catch (error) {
    console.error('Error loading user:', error)
    showSnackbar('Failed to load user', 'error')
  } finally {
    loading.value = false
  }
}

const loadAgreements = async () => {
  if (!route.params.id) return
  loadingAgreements.value = true
  try {
    const res = await organizationsApi.getUserCommissionAgreements(Number(route.params.id), true)
    agreements.value = res.agreements || []
  } catch (e) {
    console.error('Failed to load commission agreements', e)
  } finally {
    loadingAgreements.value = false
  }
}

const loadRoles = async () => {
  try {
    const response = await userManagementApi.getRoles()
    roles.value = response.data || []
  } catch (error) { console.error('Error loading roles:', error) }
}

const loadBrokerages = async () => {
  try {
    const response = await organizationsApi.getBrokerages({ is_active: true })
    brokerages.value = response.brokerages || []
  } catch (error) { console.error('Error loading brokerages:', error) }
}

const loadBranches = async () => {
  try {
    const response = await organizationsApi.getBranches({ is_active: true })
    branches.value = response.branches || []
  } catch (error) { console.error('Error loading branches:', error) }
}

const saveUser = async () => {
  if (!formValid.value) { showSnackbar('Please fill in all required fields correctly', 'error'); return }
  loading.value = true
  try {
    const userData = {
      email: form.value.email,
      username: form.value.username || null,
      active: form.value.active,
      is_admin: form.value.is_admin,
      role_ids: form.value.role_ids,
      first_name: form.value.first_name,
      middle_name: form.value.middle_name,
      last_name: form.value.last_name,
      brokerage_id: form.value.brokerage_id,
      branch_id: form.value.branch_id,
      user_level: form.value.user_level,
      department: form.value.department,
      employment_type: form.value.employment_type,
      employee_number: form.value.employee_number,
      hire_date: form.value.hire_date,
      license_number: form.value.license_number,
      license_expiry: form.value.license_expiry,
      license_province: form.value.license_province
    }
    if (isEditMode.value) {
      await userManagementApi.updateUser(Number(route.params.id), userData)
      showSnackbar('User updated successfully', 'success')
    } else {
      await userManagementApi.createUser({ ...userData, password: form.value.password, confirmed: true })
      showSnackbar('User created successfully', 'success')
    }
    setTimeout(() => { router.push(backRoute.value) }, 1000)
  } catch (error) {
    console.error('Error saving user:', error)
    showSnackbar(error.response?.data?.error || 'Failed to save user', 'error')
  } finally {
    loading.value = false
  }
}

function openAddAgreement() {
  editingAgr.value = null
  Object.assign(agrForm.value, {
    transaction_type: 'NBS', user_percentage: 0,
    effective_date: new Date().toISOString().slice(0, 10), end_date: '', notes: '',
  })
  agrDialog.value = true
}

function openEditAgreement(agr) {
  editingAgr.value = agr
  Object.assign(agrForm.value, {
    transaction_type: agr.transaction_type,
    user_percentage: agr.user_percentage,
    effective_date: agr.effective_date || '',
    end_date: agr.end_date || '',
    notes: agr.notes || '',
  })
  agrDialog.value = true
}

async function saveAgreement() {
  if (!form.value.branch_id) { showSnackbar('User must be assigned to a branch first', 'error'); return }
  savingAgr.value = true
  try {
    const payload = { ...agrForm.value, user_id: Number(route.params.id), end_date: agrForm.value.end_date || null }
    let res
    if (editingAgr.value) {
      res = await organizationsApi.updateUserAgreement(form.value.branch_id, editingAgr.value.id, payload)
    } else {
      res = await organizationsApi.createUserAgreement(form.value.branch_id, payload)
    }
    if (res.success) { agrDialog.value = false; showSnackbar('Agreement saved'); await loadAgreements() }
    else showSnackbar(res.error || 'Save failed', 'error')
  } catch (e) {
    showSnackbar(e.response?.data?.error || 'Save failed', 'error')
  } finally {
    savingAgr.value = false
  }
}

async function deactivateAgreement(agr) {
  if (!confirm(`Deactivate this ${agr.transaction_type} agreement?`)) return
  try {
    const branchId = agr.branch_id || form.value.branch_id
    const res = await organizationsApi.deleteUserAgreement(branchId, agr.id)
    if (res.success) { showSnackbar('Agreement deactivated'); await loadAgreements() }
    else showSnackbar(res.error || 'Failed', 'error')
  } catch (e) { showSnackbar(e.response?.data?.error || 'Failed', 'error') }
}

function formatPct(v) { return `${Number(v).toFixed(2)}%` }

const backRoute = computed(() => {
  if (route.query.back === 'branch' && route.query.branchId) {
    return `/admin/organizations/branches/${route.query.branchId}`
  }
  return '/admin/user-management'
})
const cancel = () => { router.push(backRoute.value) }

const showSnackbar = (message, color = 'success') => {
  snackbar.value = { show: true, message, color }
}

// Lifecycle
onMounted(() => {
  loadRoles(); loadBrokerages(); loadBranches()
  if (isEditMode.value) {
    loadUser()
    loadAgreements()
  }
})
</script>

<template>
  <VRow>
    <VCol cols="12">
      <VCard :loading="loading">
        <VCardTitle class="d-flex align-center">
          <VBtn icon variant="text" @click="cancel" class="mr-2">
            <VIcon icon="ri-arrow-left-line" />
          </VBtn>
          <div class="d-flex align-center gap-2">
            <VIcon icon="ri-user-settings-line" />
            <span>{{ pageTitle }}</span>
          </div>
        </VCardTitle>

        <VTabs v-model="activeTab" bg-color="transparent" class="px-4">
          <VTab value="0">
            <VIcon start icon="ri-user-3-line" />Profile
          </VTab>
          <VTab v-if="isEditMode" value="1">
            <VIcon start icon="ri-money-dollar-circle-line" />Commission Agreements
          </VTab>
        </VTabs>
        <VDivider />

        <!-- ── Tab 0: Profile ──────────────────────────────────────────── -->
        <VWindow v-model="activeTab">
          <VWindowItem value="0">
            <VCardText>
              <VForm @submit.prevent="saveUser">
                <VRow>
                  <!-- Account Information -->
                  <VCol cols="12">
                    <div class="d-flex align-center mb-3">
                      <VIcon icon="ri-lock-line" class="mr-2" />
                      <h3 class="text-h6">Account Information</h3>
                    </div>
                  </VCol>
                  <VCol cols="12" md="6">
                    <VTextField v-model="form.email" label="Email *" type="email" required
                      prepend-inner-icon="ri-mail-line" />
                  </VCol>
                  <VCol cols="12" md="6">
                    <VTextField v-model="form.username" label="Username" prepend-inner-icon="ri-user-line" />
                  </VCol>
                  <VCol v-if="!isEditMode" cols="12" md="6">
                    <VTextField v-model="form.password" label="Password *" type="password" required
                      prepend-inner-icon="ri-lock-password-line" hint="Minimum 6 characters" />
                  </VCol>
                  <VCol v-if="!isEditMode" cols="12" md="6">
                    <VTextField v-model="form.confirmPassword" label="Confirm Password *" type="password" required
                      prepend-inner-icon="ri-lock-password-line"
                      :error="form.password !== form.confirmPassword"
                      :error-messages="form.password !== form.confirmPassword ? ['Passwords do not match'] : []" />
                  </VCol>

                  <!-- Personal Information -->
                  <VCol cols="12">
                    <VDivider class="my-4" />
                    <div class="d-flex align-center mb-3">
                      <VIcon icon="ri-user-3-line" class="mr-2" />
                      <h3 class="text-h6">Personal Information</h3>
                    </div>
                  </VCol>
                  <VCol cols="12" md="4">
                    <VTextField v-model="form.first_name" label="First Name" prepend-inner-icon="ri-user-line" />
                  </VCol>
                  <VCol cols="12" md="4">
                    <VTextField v-model="form.middle_name" label="Middle Name" prepend-inner-icon="ri-user-line" />
                  </VCol>
                  <VCol cols="12" md="4">
                    <VTextField v-model="form.last_name" label="Last Name" prepend-inner-icon="ri-user-line" />
                  </VCol>

                  <!-- Organization -->
                  <VCol cols="12">
                    <VDivider class="my-4" />
                    <div class="d-flex align-center mb-3">
                      <VIcon icon="ri-building-line" class="mr-2" />
                      <h3 class="text-h6">Organization</h3>
                    </div>
                  </VCol>
                  <VCol cols="12" md="6">
                    <VSelect v-model="form.brokerage_id" :items="brokerages" item-title="name" item-value="id"
                      label="Brokerage" clearable prepend-inner-icon="ri-building-2-line" />
                  </VCol>
                  <VCol cols="12" md="6">
                    <VSelect v-model="form.branch_id" :items="selectedBrokerageBranches" item-title="name" item-value="id"
                      label="Branch" clearable :disabled="!form.brokerage_id" prepend-inner-icon="ri-map-pin-line" />
                  </VCol>
                  <VCol cols="12" md="6">
                    <VSelect v-model="form.user_level" :items="userLevels" label="User Level"
                      prepend-inner-icon="ri-shield-user-line" />
                  </VCol>
                  <VCol cols="12" md="6">
                    <VTextField v-model="form.department" label="Department" prepend-inner-icon="ri-team-line" />
                  </VCol>

                  <!-- Employment -->
                  <VCol cols="12">
                    <VDivider class="my-4" />
                    <div class="d-flex align-center mb-3">
                      <VIcon icon="ri-briefcase-line" class="mr-2" />
                      <h3 class="text-h6">Employment</h3>
                    </div>
                  </VCol>
                  <VCol cols="12" md="6">
                    <VTextField v-model="form.employee_number" label="Employee Number" prepend-inner-icon="ri-number-1" />
                  </VCol>
                  <VCol cols="12" md="6">
                    <VSelect v-model="form.employment_type" :items="employmentTypes" label="Employment Type"
                      prepend-inner-icon="ri-calendar-line" />
                  </VCol>
                  <VCol cols="12" md="6">
                    <VTextField v-model="form.hire_date" label="Hire Date" type="date"
                      prepend-inner-icon="ri-calendar-check-line" />
                  </VCol>

                  <!-- Licensing -->
                  <VCol cols="12">
                    <VDivider class="my-4" />
                    <div class="d-flex align-center mb-3">
                      <VIcon icon="ri-file-shield-line" class="mr-2" />
                      <h3 class="text-h6">Licensing</h3>
                    </div>
                  </VCol>
                  <VCol cols="12" md="4">
                    <VTextField v-model="form.license_number" label="License Number"
                      prepend-inner-icon="ri-file-list-line" />
                  </VCol>
                  <VCol cols="12" md="4">
                    <VSelect v-model="form.license_province" :items="provinces" label="License Province"
                      clearable prepend-inner-icon="ri-map-pin-2-line" />
                  </VCol>
                  <VCol cols="12" md="4">
                    <VTextField v-model="form.license_expiry" label="License Expiry" type="date"
                      prepend-inner-icon="ri-calendar-event-line" />
                  </VCol>

                  <!-- Roles & Permissions -->
                  <VCol cols="12">
                    <VDivider class="my-4" />
                    <div class="d-flex align-center mb-3">
                      <VIcon icon="ri-shield-check-line" class="mr-2" />
                      <h3 class="text-h6">Roles & Permissions</h3>
                    </div>
                  </VCol>
                  <VCol cols="12">
                    <VSelect v-model="form.role_ids" :items="roles" item-title="name" item-value="id"
                      label="Roles" multiple chips prepend-inner-icon="ri-user-settings-line" />
                  </VCol>
                  <VCol cols="12" md="6">
                    <VCheckbox v-model="form.is_admin" label="Admin User" color="primary" />
                  </VCol>
                  <VCol cols="12" md="6">
                    <VCheckbox v-model="form.active" label="Active" color="success" />
                  </VCol>
                </VRow>
              </VForm>
            </VCardText>

            <VCardActions class="pa-4">
              <VSpacer />
              <VBtn variant="outlined" @click="cancel" prepend-icon="ri-close-line">Cancel</VBtn>
              <VBtn color="primary" @click="saveUser" :disabled="!formValid" :loading="loading"
                prepend-icon="ri-save-line">
                {{ isEditMode ? 'Update User' : 'Create User' }}
              </VBtn>
            </VCardActions>
          </VWindowItem>

          <!-- ── Tab 1: Commission Agreements ──────────────────────────── -->
          <VWindowItem v-if="isEditMode" value="1">
            <VCardText>
              <div class="d-flex align-center justify-space-between mb-4">
                <div>
                  <div class="text-h6">Commission Agreements</div>
                  <div class="text-caption text-medium-emphasis">
                    Managed per branch. User must be assigned to a branch to add agreements.
                  </div>
                </div>
                <VBtn color="primary" prepend-icon="mdi-plus" :disabled="!form.branch_id"
                  @click="openAddAgreement">
                  Add Agreement
                </VBtn>
              </div>

              <v-alert v-if="!form.branch_id" type="info" variant="tonal" density="compact" class="mb-4">
                This user is not assigned to a branch. Assign them on the Profile tab first.
              </v-alert>

              <v-data-table
                :items="agreements"
                :headers="agrHeaders"
                :loading="loadingAgreements"
                density="compact"
                hide-default-footer
                :items-per-page="-1"
              >
                <template #item.transaction_type="{ item }">
                  <v-chip size="x-small" :color="item.transaction_type === 'NBS' ? 'primary' : 'secondary'" label>
                    {{ item.transaction_type }}
                  </v-chip>
                </template>
                <template #item.user_percentage="{ item }">{{ formatPct(item.user_percentage) }}</template>
                <template #item.end_date="{ item }">{{ item.end_date || '—' }}</template>
                <template #item.is_active="{ item }">
                  <v-chip size="x-small" :color="item.is_active ? 'success' : 'default'" label>
                    {{ item.is_active ? 'Active' : 'Inactive' }}
                  </v-chip>
                </template>
                <template #item.actions="{ item }">
                  <v-btn icon size="x-small" variant="text" @click="openEditAgreement(item)">
                    <v-icon size="small">mdi-pencil</v-icon>
                  </v-btn>
                  <v-btn icon size="x-small" variant="text" color="error" :disabled="!item.is_active"
                    @click="deactivateAgreement(item)">
                    <v-icon size="small">mdi-cancel</v-icon>
                  </v-btn>
                </template>
                <template #no-data>
                  <div class="text-center py-4 text-medium-emphasis">No commission agreements yet</div>
                </template>
              </v-data-table>
            </VCardText>
          </VWindowItem>
        </VWindow>
      </VCard>
    </VCol>
  </VRow>

  <!-- Agreement Dialog -->
  <v-dialog v-model="agrDialog" max-width="480" persistent>
    <v-card rounded="lg">
      <v-card-title class="pa-4">
        {{ editingAgr ? 'Edit' : 'Add' }} Commission Agreement
      </v-card-title>
      <v-card-text>
        <v-row dense>
          <v-col cols="12">
            <v-select v-model="agrForm.transaction_type" :items="['NBS', 'RWL']"
              label="Transaction Type" density="compact" variant="outlined"
              :disabled="!!editingAgr" />
          </v-col>
          <v-col cols="12">
            <v-text-field v-model.number="agrForm.user_percentage"
              label="User % (0–100)" type="number" min="0" max="100" step="0.01"
              density="compact" variant="outlined" />
          </v-col>
          <v-col cols="12">
            <v-text-field v-model="agrForm.effective_date" label="Effective Date"
              type="date" density="compact" variant="outlined" />
          </v-col>
          <v-col cols="12">
            <v-text-field v-model="agrForm.end_date" label="End Date (optional)"
              type="date" density="compact" variant="outlined" />
          </v-col>
          <v-col cols="12">
            <v-textarea v-model="agrForm.notes" label="Notes" rows="2" density="compact" variant="outlined" />
          </v-col>
        </v-row>
      </v-card-text>
      <v-card-actions class="pa-4">
        <v-spacer />
        <v-btn variant="text" @click="agrDialog = false">Cancel</v-btn>
        <v-btn color="primary" :loading="savingAgr" @click="saveAgreement">Save</v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>

  <!-- Snackbar -->
  <VSnackbar v-model="snackbar.show" :color="snackbar.color" :timeout="3000" location="top">
    {{ snackbar.message }}
  </VSnackbar>
</template>

<style scoped>
.gap-2 { gap: 0.5rem; }
</style>

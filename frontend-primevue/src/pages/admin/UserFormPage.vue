<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import userManagementApi from '@/services/userManagementApi'
import { brokeragesApi, branchesApi, userAgreementsApi } from '@/services/organizationsApi'

const route = useRoute()
const router = useRouter()
const toast = useToast()

// ─── Page state ───────────────────────────────────────────────────────────────

const loading = ref(false)
const roles = ref<any[]>([])
const brokerages = ref<any[]>([])
const branches = ref<any[]>([])
const activeTab = ref('profile')

const isEditMode = computed(() => !!route.params.id)
const pageTitle = computed(() => isEditMode.value ? 'Edit User' : 'Create New User')

const backRoute = computed(() => {
  if (route.query.back === 'branch' && route.query.branchId) {
    return `/admin/organizations/branches/${route.query.branchId}`
  }
  return '/admin/users'
})

// ─── Form ─────────────────────────────────────────────────────────────────────

const form = ref({
  id: null as number | null,
  email: '',
  username: '',
  password: '',
  confirmPassword: '',
  active: true,
  is_admin: false,
  role_ids: [] as number[],
  first_name: '',
  middle_name: '',
  last_name: '',
  brokerage_id: null as number | null,
  branch_id: null as number | null,
  user_level: 'agent',
  department: '',
  employment_type: 'full_time',
  employee_number: '',
  hire_date: null as string | null,
  license_number: '',
  license_expiry: null as string | null,
  license_province: '',
})

const selectedBrokerageBranches = computed(() =>
  form.value.brokerage_id
    ? branches.value.filter(b => b.brokerage_id === form.value.brokerage_id)
    : []
)

const formValid = computed(() => {
  if (!form.value.email) return false
  if (!isEditMode.value) {
    if (!form.value.password) return false
    if (form.value.password !== form.value.confirmPassword) return false
    if (form.value.password.length < 6) return false
  }
  return true
})

// ─── Constants ────────────────────────────────────────────────────────────────

const userLevels = [
  { label: 'Agent', value: 'agent' },
  { label: 'Branch Manager', value: 'branch_manager' },
  { label: 'Regional Manager', value: 'regional_manager' },
  { label: 'Corporate', value: 'corporate' },
]

const employmentTypes = [
  { label: 'Full Time', value: 'full_time' },
  { label: 'Part Time', value: 'part_time' },
  { label: 'Contractor', value: 'contractor' },
  { label: 'Commission Only', value: 'commission_only' },
]

const provinces = ['AB', 'BC', 'MB', 'NB', 'NL', 'NS', 'NT', 'NU', 'ON', 'PE', 'QC', 'SK', 'YT']

// ─── Commission agreements ────────────────────────────────────────────────────

const agreements = ref<any[]>([])
const loadingAgreements = ref(false)
const agrDialog = ref(false)
const editingAgr = ref<any>(null)
const savingAgr = ref(false)
const deactivatingAgr = ref<number | null>(null)

const agrForm = ref({
  transaction_type: 'NBS' as 'NBS' | 'RWL',
  user_percentage: 0,
  effective_date: new Date().toISOString().slice(0, 10),
  end_date: '',
  notes: '',
})

// ─── Data loaders ─────────────────────────────────────────────────────────────

const loadUser = async () => {
  if (!route.params.id) return
  loading.value = true
  try {
    const user = await userManagementApi.getUser(Number(route.params.id))
    const pi = (user as any).personal_info || {}
    form.value = {
      id: user.id ?? null,
      email: user.email,
      username: user.username || '',
      password: '',
      confirmPassword: '',
      active: user.active,
      is_admin: user.is_admin,
      role_ids: user.roles?.map((r: any) => r.id) || [],
      first_name: (user as any).first_name || pi.first_name || '',
      middle_name: (user as any).middle_name || pi.middle_name || '',
      last_name: (user as any).last_name || pi.last_name || '',
      brokerage_id: user.brokerage_id ?? null,
      branch_id: user.branch_id ?? null,
      user_level: (user as any).user_level || 'agent',
      department: (user as any).department || '',
      employment_type: (user as any).employment_type || 'full_time',
      employee_number: (user as any).employee_number || '',
      hire_date: (user as any).hire_date || null,
      license_number: (user as any).license_number || '',
      license_expiry: (user as any).license_expiry || null,
      license_province: (user as any).license_province || '',
    }
  } catch (err) {
    console.error('Error loading user:', err)
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to load user.', life: 4000 })
  } finally {
    loading.value = false
  }
}

const loadAgreements = async () => {
  if (!route.params.id) return
  loadingAgreements.value = true
  try {
    const res = await userAgreementsApi.getUserCommissionAgreements(Number(route.params.id), true)
    agreements.value = res.agreements || []
  } catch (e) {
    console.error('Failed to load commission agreements', e)
  } finally {
    loadingAgreements.value = false
  }
}

const loadSupporting = async () => {
  const [rolesRes, brokeragesRes, branchesRes] = await Promise.allSettled([
    userManagementApi.getRoles(),
    brokeragesApi.list({ is_active: true }),
    branchesApi.list({ is_active: true }),
  ])
  if (rolesRes.status === 'fulfilled') roles.value = rolesRes.value.data ?? []
  if (brokeragesRes.status === 'fulfilled') brokerages.value = (brokeragesRes.value as any).brokerages ?? []
  if (branchesRes.status === 'fulfilled') branches.value = (branchesRes.value as any).branches ?? []
}

// ─── Save user ────────────────────────────────────────────────────────────────

const saveUser = async () => {
  if (!formValid.value) {
    toast.add({ severity: 'warn', summary: 'Validation', detail: 'Please fix form errors before saving.', life: 3000 })
    return
  }
  loading.value = true
  try {
    const userData: any = {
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
      license_province: form.value.license_province,
    }
    if (isEditMode.value) {
      await userManagementApi.updateUser(Number(route.params.id), userData)
      toast.add({ severity: 'success', summary: 'Saved', detail: 'User updated successfully.', life: 3000 })
    } else {
      await userManagementApi.createUser({ ...userData, password: form.value.password, confirmed: true })
      toast.add({ severity: 'success', summary: 'Created', detail: 'User created successfully.', life: 3000 })
    }
    setTimeout(() => router.push(backRoute.value), 800)
  } catch (err: any) {
    toast.add({ severity: 'error', summary: 'Error', detail: err.response?.data?.error || 'Failed to save user.', life: 4000 })
  } finally {
    loading.value = false
  }
}

// ─── Agreement actions ─────────────────────────────────────────────────────────

const openAddAgreement = () => {
  editingAgr.value = null
  Object.assign(agrForm.value, {
    transaction_type: 'NBS', user_percentage: 0,
    effective_date: new Date().toISOString().slice(0, 10), end_date: '', notes: '',
  })
  agrDialog.value = true
}

const openEditAgreement = (agr: any) => {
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

const saveAgreement = async () => {
  if (!form.value.branch_id) {
    toast.add({ severity: 'warn', summary: 'No Branch', detail: 'User must be assigned to a branch first.', life: 3000 })
    return
  }
  savingAgr.value = true
  try {
    const payload = {
      ...agrForm.value,
      user_id: Number(route.params.id),
      end_date: agrForm.value.end_date || null,
    }
    let res
    if (editingAgr.value) {
      res = await branchesApi.updateUserAgreement(form.value.branch_id!, editingAgr.value.id, payload as any)
    } else {
      res = await branchesApi.createUserAgreement(form.value.branch_id!, payload as any)
    }
    if ((res as any).success) {
      agrDialog.value = false
      toast.add({ severity: 'success', summary: 'Saved', detail: 'Agreement saved.', life: 3000 })
      await loadAgreements()
    } else {
      toast.add({ severity: 'error', summary: 'Error', detail: (res as any).error || 'Save failed.', life: 4000 })
    }
  } catch (e: any) {
    toast.add({ severity: 'error', summary: 'Error', detail: e.response?.data?.error || 'Save failed.', life: 4000 })
  } finally {
    savingAgr.value = false
  }
}

const deactivateAgreement = async (agr: any) => {
  deactivatingAgr.value = agr.id
  try {
    const branchId = agr.branch_id ?? form.value.branch_id
    const res = await branchesApi.deleteUserAgreement(branchId, agr.id)
    if ((res as any).success) {
      toast.add({ severity: 'success', summary: 'Deactivated', detail: 'Agreement deactivated.', life: 3000 })
      await loadAgreements()
    } else {
      toast.add({ severity: 'error', summary: 'Error', detail: (res as any).error || 'Failed.', life: 4000 })
    }
  } catch (e: any) {
    toast.add({ severity: 'error', summary: 'Error', detail: e.response?.data?.error || 'Failed.', life: 4000 })
  } finally {
    deactivatingAgr.value = null
  }
}

const formatPct = (v: any) => `${Number(v).toFixed(2)}%`
const formatDate = (d: any) => d ? new Date(d).toLocaleDateString('en-CA') : '—'

// ─── Lifecycle ────────────────────────────────────────────────────────────────

onMounted(async () => {
  await loadSupporting()
  if (isEditMode.value) {
    await Promise.all([loadUser(), loadAgreements()])
  }
})
</script>

<template>
  <div>
    <!-- ── Page Header ──────────────────────────────────────────────────────── -->
    <div class="flex items-center gap-3 mb-6">
      <Button
        icon="pi pi-arrow-left"
        severity="secondary"
        text
        rounded
        @click="router.push(backRoute)"
      />
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">{{ pageTitle }}</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          {{ isEditMode ? 'Update user details and commission agreements' : 'Fill in the details to create a new system user' }}
        </p>
      </div>
    </div>

    <!-- ── Tabs ────────────────────────────────────────────────────────────── -->
    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="profile">
          <i class="pi pi-user mr-2" />Profile
        </Tab>
        <Tab v-if="isEditMode" value="agreements">
          <i class="pi pi-dollar mr-2" />Commission Agreements
        </Tab>
      </TabList>

      <TabPanels>
        <!-- ── Profile Tab ─────────────────────────────────────────────────── -->
        <TabPanel value="profile">
          <Card>
            <template #content>

              <!-- Account Information -->
              <div class="mb-6">
                <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider mb-4 border-b border-surface-100 pb-2">
                  Account Information
                </h3>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Email <span class="text-red-500">*</span>
                    </label>
                    <InputText v-model="form.email" type="email" placeholder="user@example.com" class="w-full" />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Username
                    </label>
                    <InputText v-model="form.username" placeholder="Optional login username" class="w-full" />
                  </div>
                  <div v-if="!isEditMode">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Password <span class="text-red-500">*</span>
                    </label>
                    <InputText
                      v-model="form.password"
                      type="password"
                      placeholder="Min. 6 characters"
                      class="w-full"
                    />
                  </div>
                  <div v-if="!isEditMode">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Confirm Password <span class="text-red-500">*</span>
                    </label>
                    <InputText
                      v-model="form.confirmPassword"
                      type="password"
                      placeholder="Repeat password"
                      class="w-full"
                      :class="form.confirmPassword && form.password !== form.confirmPassword ? 'p-invalid' : ''"
                    />
                    <small
                      v-if="form.confirmPassword && form.password !== form.confirmPassword"
                      class="text-red-500 text-xs mt-1"
                    >Passwords do not match</small>
                  </div>
                </div>
              </div>

              <!-- Personal Information -->
              <div class="mb-6">
                <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider mb-4 border-b border-surface-100 pb-2">
                  Personal Information
                </h3>
                <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      First Name
                    </label>
                    <InputText v-model="form.first_name" placeholder="First name" class="w-full" />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Middle Name
                    </label>
                    <InputText v-model="form.middle_name" placeholder="Middle name" class="w-full" />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Last Name
                    </label>
                    <InputText v-model="form.last_name" placeholder="Last name" class="w-full" />
                  </div>
                </div>
              </div>

              <!-- Organization -->
              <div class="mb-6">
                <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider mb-4 border-b border-surface-100 pb-2">
                  Organization
                </h3>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Brokerage
                    </label>
                    <Select
                      v-model="form.brokerage_id"
                      :options="brokerages"
                      option-label="name"
                      option-value="id"
                      placeholder="Select brokerage"
                      show-clear
                      class="w-full"
                      @change="form.branch_id = null"
                    />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Branch
                    </label>
                    <Select
                      v-model="form.branch_id"
                      :options="selectedBrokerageBranches"
                      option-label="name"
                      option-value="id"
                      placeholder="Select branch"
                      show-clear
                      :disabled="!form.brokerage_id"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      User Level
                    </label>
                    <Select
                      v-model="form.user_level"
                      :options="userLevels"
                      option-label="label"
                      option-value="value"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Department
                    </label>
                    <InputText v-model="form.department" placeholder="e.g. Personal Lines" class="w-full" />
                  </div>
                </div>
              </div>

              <!-- Employment -->
              <div class="mb-6">
                <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider mb-4 border-b border-surface-100 pb-2">
                  Employment
                </h3>
                <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Employee Number
                    </label>
                    <InputText v-model="form.employee_number" placeholder="EMP-001" class="w-full" />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Employment Type
                    </label>
                    <Select
                      v-model="form.employment_type"
                      :options="employmentTypes"
                      option-label="label"
                      option-value="value"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Hire Date
                    </label>
                    <InputText v-model="form.hire_date" type="date" class="w-full" />
                  </div>
                </div>
              </div>

              <!-- Licensing -->
              <div class="mb-6">
                <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider mb-4 border-b border-surface-100 pb-2">
                  Licensing
                </h3>
                <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      License Number
                    </label>
                    <InputText v-model="form.license_number" placeholder="License #" class="w-full" />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Province
                    </label>
                    <Select
                      v-model="form.license_province"
                      :options="provinces"
                      placeholder="Province"
                      show-clear
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Expiry Date
                    </label>
                    <InputText v-model="form.license_expiry" type="date" class="w-full" />
                  </div>
                </div>
              </div>

              <!-- Roles & Permissions -->
              <div class="mb-6">
                <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider mb-4 border-b border-surface-100 pb-2">
                  Roles & Permissions
                </h3>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Roles
                    </label>
                    <MultiSelect
                      v-model="form.role_ids"
                      :options="roles"
                      option-label="name"
                      option-value="id"
                      placeholder="Select roles"
                      display="chip"
                      class="w-full"
                    />
                  </div>
                  <div class="flex flex-col gap-3 justify-center">
                    <div class="flex items-center gap-2">
                      <Checkbox v-model="form.is_admin" binary input-id="chk-admin" />
                      <label for="chk-admin" class="text-sm text-surface-700 cursor-pointer">Admin User</label>
                    </div>
                    <div class="flex items-center gap-2">
                      <Checkbox v-model="form.active" binary input-id="chk-active" />
                      <label for="chk-active" class="text-sm text-surface-700 cursor-pointer">Active</label>
                    </div>
                  </div>
                </div>
              </div>

              <!-- Actions -->
              <div class="flex justify-end gap-2 pt-4 border-t border-surface-100">
                <Button label="Cancel" severity="secondary" outlined @click="router.push(backRoute)" />
                <Button
                  :label="isEditMode ? 'Update User' : 'Create User'"
                  icon="pi pi-save"
                  :loading="loading"
                  :disabled="!formValid"
                  @click="saveUser"
                />
              </div>
            </template>
          </Card>
        </TabPanel>

        <!-- ── Commission Agreements Tab (edit mode only) ───────────────────── -->
        <TabPanel v-if="isEditMode" value="agreements">
          <Card>
            <template #content>
              <div class="flex items-start justify-between gap-4 mb-4">
                <div>
                  <h3 class="text-sm font-semibold text-surface-900 m-0">Commission Agreements</h3>
                  <p class="text-sm text-surface-500 m-0 mt-0.5">Managed per branch. User must be assigned to a branch to add agreements.</p>
                </div>
                <Button
                  label="Add Agreement"
                  icon="pi pi-plus"
                  :disabled="!form.branch_id"
                  @click="openAddAgreement"
                />
              </div>

              <Message v-if="!form.branch_id" severity="info" :closable="false" class="mb-4 text-sm">
                This user is not assigned to a branch. Assign them on the Profile tab first.
              </Message>

              <DataTable
                :value="agreements"
                :loading="loadingAgreements"
                size="small"
                striped-rows
                class="w-full"
              >
                <template #empty>
                  <div class="text-center py-6 text-surface-400 text-sm">No commission agreements yet</div>
                </template>

                <Column header="Type" class="w-24">
                  <template #body="{ data }">
                    <Tag
                      :value="data.transaction_type"
                      :severity="data.transaction_type === 'NBS' ? 'info' : 'secondary'"
                    />
                  </template>
                </Column>

                <Column header="User %" class="w-24 text-right">
                  <template #body="{ data }">
                    <span class="text-sm font-semibold text-primary">{{ formatPct(data.user_percentage) }}</span>
                  </template>
                </Column>

                <Column header="Branch" class="min-w-36">
                  <template #body="{ data }">
                    <span class="text-sm text-surface-700">{{ data.branch_name || '—' }}</span>
                  </template>
                </Column>

                <Column header="Effective" class="w-32">
                  <template #body="{ data }">
                    <span class="text-sm text-surface-700">{{ formatDate(data.effective_date) }}</span>
                  </template>
                </Column>

                <Column header="End Date" class="w-32">
                  <template #body="{ data }">
                    <span class="text-sm text-surface-500">{{ data.end_date ? formatDate(data.end_date) : '—' }}</span>
                  </template>
                </Column>

                <Column header="Status" class="w-24">
                  <template #body="{ data }">
                    <Tag
                      :value="data.is_active ? 'Active' : 'Inactive'"
                      :severity="data.is_active ? 'success' : 'danger'"
                    />
                  </template>
                </Column>

                <Column header="Notes" class="min-w-32">
                  <template #body="{ data }">
                    <span class="text-sm text-surface-500">{{ data.notes || '—' }}</span>
                  </template>
                </Column>

                <Column header="" class="w-20">
                  <template #body="{ data }">
                    <div class="flex items-center gap-1 justify-end">
                      <Button
                        icon="pi pi-pencil"
                        severity="secondary"
                        text
                        rounded
                        size="small"
                        v-tooltip.top="'Edit'"
                        @click="openEditAgreement(data)"
                      />
                      <Button
                        icon="pi pi-ban"
                        severity="danger"
                        text
                        rounded
                        size="small"
                        v-tooltip.top="'Deactivate'"
                        :disabled="!data.is_active"
                        :loading="deactivatingAgr === data.id"
                        @click="deactivateAgreement(data)"
                      />
                    </div>
                  </template>
                </Column>
              </DataTable>
            </template>
          </Card>
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>

  <!-- ── Agreement Dialog ───────────────────────────────────────────────────── -->
  <Dialog
    v-model:visible="agrDialog"
    modal
    :header="editingAgr ? 'Edit Commission Agreement' : 'Add Commission Agreement'"
    :style="{ width: '480px' }"
  >
    <div class="flex flex-col gap-4">
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Transaction Type <span class="text-red-500">*</span>
        </label>
        <SelectButton
          v-model="agrForm.transaction_type"
          :options="['NBS', 'RWL']"
          :disabled="!!editingAgr"
        />
      </div>
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          User Percentage (0–100) <span class="text-red-500">*</span>
        </label>
        <InputNumber
          v-model="agrForm.user_percentage"
          :min="0"
          :max="100"
          :min-fraction-digits="2"
          :max-fraction-digits="2"
          suffix="%"
          class="w-full"
        />
      </div>
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Effective Date <span class="text-red-500">*</span>
        </label>
        <InputText v-model="agrForm.effective_date" type="date" class="w-full" />
      </div>
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          End Date <span class="text-xs font-normal text-surface-400 ml-1">(optional)</span>
        </label>
        <InputText v-model="agrForm.end_date" type="date" class="w-full" />
      </div>
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Notes
        </label>
        <Textarea v-model="agrForm.notes" rows="2" class="w-full" />
      </div>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="agrDialog = false" />
      <Button label="Save" icon="pi pi-check" :loading="savingAgr" @click="saveAgreement" />
    </template>
  </Dialog>
</template>

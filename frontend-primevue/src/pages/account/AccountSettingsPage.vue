<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import { api } from '@/services/api'

const toast = useToast()

// ─── Tab ──────────────────────────────────────────────────────────────────────

const activeTab = ref('account')

// ─── Account tab ──────────────────────────────────────────────────────────────

interface PersonalInfo {
  id: number | null
  user_id: number | null
  full_name: string
  business_name: string
  email: string
  phone: string
  address: string
  city: string
  province: string
  postal_code: string
  country: string
  timezone: string
  has_spouse: boolean
  num_dependent_children: number
}

interface AccountData {
  id: number | null
  email: string
  username: string
  active: boolean
  is_admin: boolean
  roles: { id: number; name: string }[] | string[]
  created_at: string
  personal_info: PersonalInfo
}

const emptyPersonalInfo = (): PersonalInfo => ({
  id: null, user_id: null, full_name: '', business_name: '', email: '', phone: '',
  address: '', city: '', province: '', postal_code: '', country: 'Canada', timezone: '',
  has_spouse: false, num_dependent_children: 0,
})

const emptyAccount = (): AccountData => ({
  id: null, email: '', username: '', active: true, is_admin: false,
  roles: [], created_at: '', personal_info: emptyPersonalInfo(),
})

const accountData = ref<AccountData>(emptyAccount())
const accountLocal = ref<AccountData>(emptyAccount())
const accountLoading = ref(false)
const accountSaving = ref(false)

const rolesDisplay = computed(() => {
  const roles = accountData.value.roles
  if (!roles || roles.length === 0) return 'User'
  if (typeof roles[0] === 'string') return (roles as string[]).join(', ')
  return (roles as { id: number; name: string }[]).map((r) => r.name).join(', ')
})

const loadUserData = async () => {
  accountLoading.value = true
  try {
    const { data } = await api.get('/api/users/me')
    if (!data.personal_info) data.personal_info = emptyPersonalInfo()
    accountData.value = { ...data }
    accountLocal.value = JSON.parse(JSON.stringify(data))
  } catch (err) {
    console.error('Failed to load user data', err)
    toast.add({ severity: 'error', summary: 'Load failed', detail: 'Could not load user data.', life: 4000 })
  } finally {
    accountLoading.value = false
  }
}

const resetAccountForm = () => {
  accountLocal.value = JSON.parse(JSON.stringify(accountData.value))
}

const saveAccountChanges = async () => {
  accountSaving.value = true
  try {
    const payload = {
      ...accountLocal.value.personal_info,
      email: accountLocal.value.email,
      username: accountLocal.value.username,
      active: accountLocal.value.active,
    }
    const { data } = await api.put('/api/users/me', payload)
    if (!data.personal_info) data.personal_info = emptyPersonalInfo()
    accountData.value = { ...data }
    accountLocal.value = JSON.parse(JSON.stringify(data))
    toast.add({ severity: 'success', summary: 'Saved', detail: 'Account updated successfully.', life: 3000 })
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string }
    toast.add({ severity: 'error', summary: 'Save failed', detail: e.response?.data?.error ?? e.message ?? 'Unknown error', life: 5000 })
  } finally {
    accountSaving.value = false
  }
}

const provinces = [
  'Alberta', 'British Columbia', 'Manitoba', 'New Brunswick',
  'Newfoundland and Labrador', 'Northwest Territories', 'Nova Scotia',
  'Nunavut', 'Ontario', 'Prince Edward Island', 'Quebec', 'Saskatchewan', 'Yukon',
]

const timezones = [
  'America/St_Johns', 'America/Halifax', 'America/Toronto',
  'America/Winnipeg', 'America/Regina', 'America/Edmonton', 'America/Vancouver',
]

// ─── Security tab ─────────────────────────────────────────────────────────────

const showCurrentPw = ref(false)
const showNewPw = ref(false)
const showConfirmPw = ref(false)
const currentPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const securityLoading = ref(false)

const passwordRequirements = [
  'Minimum 8 characters long — the more, the better',
  'At least one lowercase character',
  'At least one number, symbol, or whitespace character',
]

const pwMatch = computed(() => !confirmPassword.value || newPassword.value === confirmPassword.value)
const pwValid = computed(
  () =>
    !!currentPassword.value &&
    newPassword.value.length >= 8 &&
    newPassword.value === confirmPassword.value,
)

const resetSecurityForm = () => {
  currentPassword.value = ''
  newPassword.value = ''
  confirmPassword.value = ''
  showCurrentPw.value = false
  showNewPw.value = false
  showConfirmPw.value = false
}

const savePassword = async () => {
  if (!pwValid.value) {
    toast.add({ severity: 'warn', summary: 'Validation', detail: 'Please fill in all fields correctly.', life: 3000 })
    return
  }
  securityLoading.value = true
  try {
    await api.post('/api/users/me/change-password', {
      current_password: currentPassword.value,
      new_password: newPassword.value,
      confirm_password: confirmPassword.value,
    })
    toast.add({ severity: 'success', summary: 'Password changed', detail: 'Your password has been updated successfully.', life: 5000 })
    resetSecurityForm()
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string }
    toast.add({ severity: 'error', summary: 'Failed', detail: e.response?.data?.error ?? e.message ?? 'Unknown error', life: 5000 })
  } finally {
    securityLoading.value = false
  }
}

// ─── Notifications tab ────────────────────────────────────────────────────────

interface NotificationRow { type: string; email: boolean; browser: boolean; app: boolean }

const notificationRows = ref<NotificationRow[]>([
  { type: 'New for you',                   email: true,  browser: true,  app: true  },
  { type: 'Account activity',              email: true,  browser: true,  app: true  },
  { type: 'A new browser used to sign in', email: true,  browser: true,  app: false },
  { type: 'A new device is linked',        email: true,  browser: false, app: false },
])

const notificationFrequency = ref("Only when I'm online")
const frequencyOptions = ["Only when I'm online", 'Anytime']

const saveNotifications = () => {
  toast.add({ severity: 'success', summary: 'Saved', detail: 'Notification preferences saved.', life: 3000 })
}

onMounted(loadUserData)
</script>

<template>
  <div>
    <!-- Page Header -->
    <div class="mb-6">
      <h2 class="text-xl font-semibold text-surface-900 m-0">Account Settings</h2>
      <p class="text-sm text-surface-500 m-0 mt-0.5">Manage your profile, password, and notification preferences</p>
    </div>

    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="account">
          <i class="pi pi-user mr-2" />
          Account
        </Tab>
        <Tab value="security">
          <i class="pi pi-lock mr-2" />
          Security
        </Tab>
        <Tab value="notifications">
          <i class="pi pi-bell mr-2" />
          Notifications
        </Tab>
      </TabList>

      <TabPanels>

        <!-- ── Account Tab ─────────────────────────────────────────────────── -->
        <TabPanel value="account">
          <div class="pt-4">
            <!-- Loading skeleton -->
            <div v-if="accountLoading" class="space-y-4">
              <Skeleton height="200px" />
            </div>

            <Card v-else>
              <template #content>

                <!-- User Information -->
                <p class="text-sm font-semibold text-surface-900 mb-4">User Information</p>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Email <span class="text-red-500">*</span>
                    </label>
                    <InputText
                      v-model="accountLocal.email"
                      type="email"
                      placeholder="email@example.com"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Username
                    </label>
                    <InputText
                      v-model="accountLocal.username"
                      placeholder="username"
                      class="w-full"
                    />
                  </div>
                </div>

                <Divider class="my-4" />

                <!-- Personal Information -->
                <p class="text-sm font-semibold text-surface-900 mb-4">Personal Information</p>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Full Name</label>
                    <InputText v-model="accountLocal.personal_info.full_name" placeholder="John Doe" class="w-full" />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Business Name</label>
                    <InputText v-model="accountLocal.personal_info.business_name" placeholder="Insurance Agency Inc." class="w-full" />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Phone</label>
                    <InputText v-model="accountLocal.personal_info.phone" placeholder="+1 (555) 123-4567" class="w-full" />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Timezone</label>
                    <Select
                      v-model="accountLocal.personal_info.timezone"
                      :options="timezones"
                      placeholder="Select timezone"
                      class="w-full"
                    />
                  </div>
                </div>

                <Divider class="my-4" />

                <!-- Address -->
                <p class="text-sm font-semibold text-surface-900 mb-4">Address</p>
                <div class="grid grid-cols-1 gap-4 mb-6">
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Street Address</label>
                    <InputText v-model="accountLocal.personal_info.address" placeholder="123 Main Street" class="w-full" />
                  </div>
                </div>
                <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">City</label>
                    <InputText v-model="accountLocal.personal_info.city" placeholder="Toronto" class="w-full" />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Province</label>
                    <Select
                      v-model="accountLocal.personal_info.province"
                      :options="provinces"
                      placeholder="Select province"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Postal Code</label>
                    <InputText v-model="accountLocal.personal_info.postal_code" placeholder="M5V 3A8" class="w-full" />
                  </div>
                </div>

                <Divider class="my-4" />

                <!-- Family Information -->
                <p class="text-sm font-semibold text-surface-900 mb-4">Family Information <span class="text-xs font-normal text-surface-400 ml-1">for tax purposes</span></p>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
                  <div class="flex items-center gap-3">
                    <ToggleSwitch v-model="accountLocal.personal_info.has_spouse" />
                    <span class="text-sm text-surface-700">Has Spouse / Partner</span>
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Number of Dependent Children</label>
                    <InputNumber
                      v-model="accountLocal.personal_info.num_dependent_children"
                      :min="0"
                      :max="20"
                      show-buttons
                      class="w-full"
                    />
                  </div>
                </div>

                <Divider class="my-4" />

                <!-- Account Status -->
                <p class="text-sm font-semibold text-surface-900 mb-4">Account Status</p>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-2">
                  <div>
                    <div class="flex items-center gap-3 mb-1">
                      <ToggleSwitch v-model="accountLocal.active" :disabled="true" />
                      <span class="text-sm text-surface-700">Account Active</span>
                    </div>
                    <p class="text-xs text-surface-400 ml-12">Contact administrator to change account status</p>
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Roles</label>
                    <InputText :model-value="rolesDisplay" readonly class="w-full bg-surface-50" />
                  </div>
                </div>

              </template>

              <template #footer>
                <div class="flex items-center gap-3 pt-2">
                  <Button
                    label="Save Changes"
                    icon="pi pi-save"
                    :loading="accountSaving"
                    @click="saveAccountChanges"
                  />
                  <Button
                    label="Reset"
                    icon="pi pi-refresh"
                    severity="secondary"
                    outlined
                    :disabled="accountSaving"
                    @click="resetAccountForm"
                  />
                </div>
              </template>
            </Card>
          </div>
        </TabPanel>

        <!-- ── Security Tab ────────────────────────────────────────────────── -->
        <TabPanel value="security">
          <div class="pt-4">
            <Card>
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Change Password</span>
              </template>
              <template #content>

                <!-- Current Password -->
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Current Password <span class="text-red-500">*</span>
                    </label>
                    <IconField>
                      <InputIcon>
                        <i
                          :class="showCurrentPw ? 'pi pi-eye-slash' : 'pi pi-eye'"
                          class="cursor-pointer"
                          @click="showCurrentPw = !showCurrentPw"
                        />
                      </InputIcon>
                      <InputText
                        v-model="currentPassword"
                        :type="showCurrentPw ? 'text' : 'password'"
                        placeholder="············"
                        autocomplete="current-password"
                        class="w-full"
                      />
                    </IconField>
                  </div>
                </div>

                <!-- New / Confirm Password -->
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      New Password <span class="text-red-500">*</span>
                    </label>
                    <IconField>
                      <InputIcon>
                        <i
                          :class="showNewPw ? 'pi pi-eye-slash' : 'pi pi-eye'"
                          class="cursor-pointer"
                          @click="showNewPw = !showNewPw"
                        />
                      </InputIcon>
                      <InputText
                        v-model="newPassword"
                        :type="showNewPw ? 'text' : 'password'"
                        placeholder="············"
                        autocomplete="new-password"
                        class="w-full"
                      />
                    </IconField>
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                      Confirm New Password <span class="text-red-500">*</span>
                    </label>
                    <IconField>
                      <InputIcon>
                        <i
                          :class="showConfirmPw ? 'pi pi-eye-slash' : 'pi pi-eye'"
                          class="cursor-pointer"
                          @click="showConfirmPw = !showConfirmPw"
                        />
                      </InputIcon>
                      <InputText
                        v-model="confirmPassword"
                        :type="showConfirmPw ? 'text' : 'password'"
                        placeholder="············"
                        autocomplete="new-password"
                        :class="['w-full', !pwMatch ? 'p-invalid' : '']"
                      />
                    </IconField>
                    <p v-if="!pwMatch" class="text-xs text-red-500 mt-1">Passwords do not match</p>
                  </div>
                </div>

                <!-- Password Requirements -->
                <div>
                  <p class="text-sm font-semibold text-surface-900 mb-3">Password Requirements</p>
                  <ul class="list-none m-0 p-0 flex flex-col gap-2">
                    <li
                      v-for="req in passwordRequirements"
                      :key="req"
                      class="flex items-center gap-2 text-sm text-surface-700"
                    >
                      <i class="pi pi-circle-fill text-surface-300" style="font-size: 0.4rem" />
                      {{ req }}
                    </li>
                  </ul>
                </div>

              </template>

              <template #footer>
                <div class="flex items-center gap-3 pt-2">
                  <Button
                    label="Save Changes"
                    icon="pi pi-key"
                    :loading="securityLoading"
                    :disabled="!pwValid"
                    @click="savePassword"
                  />
                  <Button
                    label="Reset"
                    icon="pi pi-refresh"
                    severity="secondary"
                    outlined
                    :disabled="securityLoading"
                    @click="resetSecurityForm"
                  />
                </div>
              </template>
            </Card>
          </div>
        </TabPanel>

        <!-- ── Notifications Tab ───────────────────────────────────────────── -->
        <TabPanel value="notifications">
          <div class="pt-4">
            <Card>
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Notification Preferences</span>
              </template>
              <template #content>

                <p class="text-sm text-surface-700 mb-4">
                  We need permission from your browser to show notifications.
                  <a href="javascript:void(0)" class="text-primary hover:underline">Request Permission</a>
                </p>

                <DataTable :value="notificationRows" size="small" class="mb-6">
                  <Column field="type" header="Type">
                    <template #body="{ data }">
                      <span class="text-sm text-surface-700">{{ data.type }}</span>
                    </template>
                  </Column>
                  <Column header="Email" style="width: 90px">
                    <template #body="{ data }">
                      <Checkbox v-model="data.email" :binary="true" />
                    </template>
                  </Column>
                  <Column header="Browser" style="width: 90px">
                    <template #body="{ data }">
                      <Checkbox v-model="data.browser" :binary="true" />
                    </template>
                  </Column>
                  <Column header="App" style="width: 90px">
                    <template #body="{ data }">
                      <Checkbox v-model="data.app" :binary="true" />
                    </template>
                  </Column>
                </DataTable>

                <div class="max-w-xs">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                    When should we send notifications?
                  </label>
                  <Select
                    v-model="notificationFrequency"
                    :options="frequencyOptions"
                    class="w-full"
                  />
                </div>

              </template>

              <template #footer>
                <div class="flex items-center gap-3 pt-2">
                  <Button label="Save Changes" icon="pi pi-save" @click="saveNotifications" />
                  <Button label="Reset" icon="pi pi-refresh" severity="secondary" outlined />
                </div>
              </template>
            </Card>
          </div>
        </TabPanel>

      </TabPanels>
    </Tabs>
  </div>
</template>

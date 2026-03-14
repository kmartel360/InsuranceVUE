<script setup lang="ts">
import { ref, onMounted } from 'vue'
import axios from 'axios'

const accountData = ref({
  id: null,
  email: '',
  username: '',
  active: true,
  confirmed_at: null,
  is_admin: false,
  created_at: '',
  personal_info: {
    id: null,
    user_id: null,
    full_name: '',
    business_name: '',
    email: '',
    phone: '',
    address: '',
    city: '',
    province: '',
    postal_code: '',
    country: 'Canada',
    timezone: '',
    has_spouse: false,
    num_dependent_children: 0,
  },
})

const loading = ref(false)
const saving = ref(false)
const error = ref<string | null>(null)
const success = ref(false)
const accountDataLocal = ref({
  email: '',
  username: '',
  active: true,
  roles: [],
  created_at: '',
  personal_info: {
    id: null,
    user_id: null,
    full_name: '',
    business_name: '',
    email: '',
    phone: '',
    address: '',
    city: '',
    province: '',
    postal_code: '',
    country: 'Canada',
    timezone: '',
    has_spouse: false,
    num_dependent_children: 0,
  },
})

const loadUserData = async () => {
  loading.value = true
  error.value = null
  try {
    const response = await axios.get('/api/users/me')
    // Ensure personal_info exists, even if empty
    if (!response.data.personal_info) {
      response.data.personal_info = {
        id: null,
        user_id: null,
        full_name: '',
        business_name: '',
        email: '',
        phone: '',
        address: '',
        city: '',
        province: '',
        postal_code: '',
        country: 'Canada',
        timezone: '',
        has_spouse: false,
        num_dependent_children: 0,
      }
    }
    accountData.value = { ...response.data }
    accountDataLocal.value = JSON.parse(JSON.stringify(response.data))
  } catch (err) {
    console.error('Error loading user data:', err)
    error.value = 'Failed to load user data'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadUserData()
})

const resetForm = () => {
  accountDataLocal.value = JSON.parse(JSON.stringify(accountData.value))
  error.value = null
  success.value = false
}

const saveChanges = async () => {
  saving.value = true
  error.value = null
  success.value = false
  try {
    // Prepare payload with both user fields and personal_info fields
    const payload = {
      ...accountDataLocal.value.personal_info,
      email: accountDataLocal.value.email,
      username: accountDataLocal.value.username,
      active: accountDataLocal.value.active,
    }
    
    const response = await axios.put('/api/users/me', payload)
    
    // Ensure personal_info exists in response
    if (!response.data.personal_info) {
      response.data.personal_info = {
        id: null,
        user_id: null,
        full_name: '',
        business_name: '',
        email: '',
        phone: '',
        address: '',
        city: '',
        province: '',
        postal_code: '',
        country: 'Canada',
        timezone: '',
        has_spouse: false,
        num_dependent_children: 0,
      }
    }
    
    accountData.value = { ...response.data }
    accountDataLocal.value = JSON.parse(JSON.stringify(response.data))
    success.value = true
    setTimeout(() => {
      success.value = false
    }, 3000)
  } catch (err) {
    console.error('Error saving account:', err)
    error.value = (err as { response?: { data?: { error?: string } } }).response?.data?.error || 'Failed to save changes'
  } finally {
    saving.value = false
  }
}

const provinces = [
  'Alberta',
  'British Columbia',
  'Manitoba',
  'New Brunswick',
  'Newfoundland and Labrador',
  'Northwest Territories',
  'Nova Scotia',
  'Nunavut',
  'Ontario',
  'Prince Edward Island',
  'Quebec',
  'Saskatchewan',
  'Yukon',
]

const timezones = [
  'America/St_Johns',
  'America/Halifax',
  'America/Toronto',
  'America/Winnipeg',
  'America/Regina',
  'America/Edmonton',
  'America/Vancouver',
]
</script>

<template>
  <VRow>
    <VCol cols="12">
      <VCard title="Account Details">
        <VCardText>
          <!-- Loading State -->
          <VProgressLinear
            v-if="loading"
            indeterminate
            color="primary"
            class="mb-4"
          />

          <!-- Error Alert -->
          <VAlert
            v-if="error"
            type="error"
            closable
            class="mb-4"
            @click:close="error = null"
          >
            {{ error }}
          </VAlert>

          <!-- Success Alert -->
          <VAlert
            v-if="success"
            type="success"
            closable
            class="mb-4"
            @click:close="success = false"
          >
            Account updated successfully!
          </VAlert>

          <VForm @submit.prevent="saveChanges">
            <VRow>
              <!-- User Information -->
              <VCol cols="12">
                <div class="text-subtitle-1 font-weight-medium mb-2">User Information</div>
              </VCol>
              
              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  v-model="accountDataLocal.email"
                  label="Email *"
                  type="email"
                  placeholder="email@example.com"
                  required
                />
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  v-model="accountDataLocal.username"
                  label="Username"
                  placeholder="username"
                />
              </VCol>

              <!-- Personal Information -->
              <VCol cols="12">
                <VDivider class="my-2" />
                <div class="text-subtitle-1 font-weight-medium mb-2 mt-4">Personal Information</div>
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  v-model="accountDataLocal.personal_info.full_name"
                  label="Full Name"
                  placeholder="John Doe"
                />
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  v-model="accountDataLocal.personal_info.business_name"
                  label="Business Name"
                  placeholder="Insurance Agency Inc."
                />
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  v-model="accountDataLocal.personal_info.phone"
                  label="Phone"
                  placeholder="+1 (555) 123-4567"
                />
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VSelect
                  v-model="accountDataLocal.personal_info.timezone"
                  label="Timezone"
                  :items="timezones"
                  placeholder="Select timezone"
                />
              </VCol>

              <!-- Address Information -->
              <VCol cols="12">
                <VDivider class="my-2" />
                <div class="text-subtitle-1 font-weight-medium mb-2 mt-4">Address</div>
              </VCol>

              <VCol cols="12">
                <VTextField
                  v-model="accountDataLocal.personal_info.address"
                  label="Address"
                  placeholder="123 Main Street"
                />
              </VCol>

              <VCol
                cols="12"
                md="4"
              >
                <VTextField
                  v-model="accountDataLocal.personal_info.city"
                  label="City"
                  placeholder="Toronto"
                />
              </VCol>

              <VCol
                cols="12"
                md="4"
              >
                <VSelect
                  v-model="accountDataLocal.personal_info.province"
                  label="Province"
                  :items="provinces"
                  placeholder="Select province"
                />
              </VCol>

              <VCol
                cols="12"
                md="4"
              >
                <VTextField
                  v-model="accountDataLocal.personal_info.postal_code"
                  label="Postal Code"
                  placeholder="M5V 3A8"
                />
              </VCol>

              <!-- Family Information -->
              <VCol cols="12">
                <VDivider class="my-2" />
                <div class="text-subtitle-1 font-weight-medium mb-2 mt-4">Family Information (for Tax Purposes)</div>
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VSwitch
                  v-model="accountDataLocal.personal_info.has_spouse"
                  label="Has Spouse/Partner"
                  color="primary"
                />
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  v-model.number="accountDataLocal.personal_info.num_dependent_children"
                  label="Number of Dependent Children"
                  type="number"
                  min="0"
                  placeholder="0"
                />
              </VCol>

              <!-- Account Status -->
              <VCol cols="12">
                <VDivider class="my-2" />
                <div class="text-subtitle-1 font-weight-medium mb-2 mt-4">Account Status</div>
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VSwitch
                  v-model="accountDataLocal.active"
                  label="Account Active"
                  color="success"
                  disabled
                  hint="Contact administrator to change account status"
                  persistent-hint
                />
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  :model-value="accountDataLocal.roles?.join(', ') || 'User'"
                  label="Roles"
                  readonly
                  variant="filled"
                  bg-color="grey-lighten-4"
                />
              </VCol>

              <!-- Form Actions -->
              <VCol
                cols="12"
                class="d-flex gap-4 mt-4"
              >
                <VBtn
                  type="submit"
                  :loading="saving"
                  color="primary"
                >
                  <VIcon start icon="lucide:save" />
                  Save changes
                </VBtn>

                <VBtn
                  color="secondary"
                  variant="outlined"
                  type="reset"
                  @click.prevent="resetForm"
                  :disabled="saving"
                >
                  <VIcon start icon="lucide:refresh-cw" />
                  Reset
                </VBtn>
              </VCol>
            </VRow>
          </VForm>
        </VCardText>
      </VCard>
    </VCol>
  </VRow>
</template>

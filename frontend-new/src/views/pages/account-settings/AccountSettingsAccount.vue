<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'

const accountData = ref({
  email: '',
  username: '',
  active: true,
  roles: [],
  created_at: '',
  full_name: '',
  business_name: '',
  phone: '',
  address: '',
  city: '',
  province: '',
  postal_code: '',
  country: 'Canada',
  timezone: '',
})

const loading = ref(false)
const saving = ref(false)
const accountDataLocal = ref({})

onMounted(async () => {
  // TODO: Load current user data from API
  // For now, using placeholder data
  accountDataLocal.value = { ...accountData.value }
})

const resetForm = () => {
  accountDataLocal.value = { ...accountData.value }
}

const saveChanges = async () => {
  saving.value = true
  try {
    // TODO: API call to update user account
    await new Promise(resolve => setTimeout(resolve, 1000)) // Simulated delay
    accountData.value = { ...accountDataLocal.value }
  } catch (error) {
    console.error('Error saving account:', error)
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
          <VForm @submit.prevent="saveChanges">
            <VRow>
              <!-- User Information -->
              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  v-model="accountDataLocal.email"
                  label="Email"
                  type="email"
                  placeholder="email@example.com"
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

              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  v-model="accountDataLocal.full_name"
                  label="Full Name"
                  placeholder="John Doe"
                />
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  v-model="accountDataLocal.business_name"
                  label="Business Name"
                  placeholder="Insurance Agency Inc."
                />
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  v-model="accountDataLocal.phone"
                  label="Phone"
                  placeholder="+1 (555) 123-4567"
                />
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VSelect
                  v-model="accountDataLocal.timezone"
                  label="Timezone"
                  :items="timezones"
                  placeholder="Select timezone"
                />
              </VCol>

              <!-- Address Information -->
              <VCol cols="12">
                <VTextField
                  v-model="accountDataLocal.address"
                  label="Address"
                  placeholder="123 Main Street"
                />
              </VCol>

              <VCol
                cols="12"
                md="4"
              >
                <VTextField
                  v-model="accountDataLocal.city"
                  label="City"
                  placeholder="Toronto"
                />
              </VCol>

              <VCol
                cols="12"
                md="4"
              >
                <VSelect
                  v-model="accountDataLocal.province"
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
                  v-model="accountDataLocal.postal_code"
                  label="Postal Code"
                  placeholder="M5V 3A8"
                />
              </VCol>

              <!-- Account Status -->
              <VCol cols="12">
                <VDivider class="my-2" />
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VSwitch
                  v-model="accountDataLocal.active"
                  label="Account Active"
                />
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  :model-value="accountDataLocal.roles?.join(', ') || ''"
                  label="Roles"
                  readonly
                />
              </VCol>

              <!-- Form Actions -->
              <VCol
                cols="12"
                class="d-flex gap-4"
              >
                <VBtn
                  type="submit"
                  :loading="saving"
                >
                  Save changes
                </VBtn>

                <VBtn
                  color="secondary"
                  variant="outlined"
                  type="reset"
                  @click.prevent="resetForm"
                >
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

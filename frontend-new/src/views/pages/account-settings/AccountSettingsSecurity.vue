<script setup lang="ts">
import { ref } from 'vue'
import axios from 'axios'

const isCurrentPasswordVisible = ref(false)
const isNewPasswordVisible = ref(false)
const isConfirmPasswordVisible = ref(false)
const currentPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')

const loading = ref(false)
const error = ref<string | null>(null)
const success = ref(false)
const formValid = ref(false)

const passwordRequirements = [
  'Minimum 8 characters long - the more, the better',
  'At least one lowercase character',
  'At least one number, symbol, or whitespace character',
]

const validatePasswords = () => {
  // Reset validation
  formValid.value = false
  
  if (!currentPassword.value) {
    return false
  }
  
  if (!newPassword.value || newPassword.value.length < 8) {
    return false
  }
  
  if (newPassword.value !== confirmPassword.value) {
    return false
  }
  
  formValid.value = true
  return true
}

const resetForm = () => {
  currentPassword.value = ''
  newPassword.value = ''
  confirmPassword.value = ''
  error.value = null
  success.value = false
  formValid.value = false
}

const saveChanges = async () => {
  if (!validatePasswords()) {
    error.value = 'Please fill in all fields correctly'
    return
  }
  
  loading.value = true
  error.value = null
  success.value = false
  
  try {
    await axios.post('/api/users/me/change-password', {
      current_password: currentPassword.value,
      new_password: newPassword.value,
      confirm_password: confirmPassword.value,
    })
    
    success.value = true
    resetForm()
    
    setTimeout(() => {
      success.value = false
    }, 5000)
  } catch (err) {
    console.error('Error changing password:', err)
    error.value = (err as { response?: { data?: { error?: string } } }).response?.data?.error || 'Failed to change password'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <VRow>
    <!-- SECTION: Change Password -->
    <VCol cols="12">
      <VCard title="Change Password">
        <VCardText>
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
            Password changed successfully!
          </VAlert>
        </VCardText>

        <VForm @submit.prevent="saveChanges">
          <VCardText>
            <!-- 👉 Current Password -->
            <VRow class="mb-3">
              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  v-model="currentPassword"
                  :type="isCurrentPasswordVisible ? 'text' : 'password'"
                  :append-inner-icon="isCurrentPasswordVisible ? 'lucide:eye-off' : 'lucide:eye'"
                  autocomplete="current-password"
                  label="Current Password *"
                  placeholder="············"
                  required
                  @click:append-inner="isCurrentPasswordVisible = !isCurrentPasswordVisible"
                  @input="validatePasswords"
                />
              </VCol>
            </VRow>

            <!-- 👉 New Password -->
            <VRow>
              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  v-model="newPassword"
                  :type="isNewPasswordVisible ? 'text' : 'password'"
                  :append-inner-icon="isNewPasswordVisible ? 'lucide:eye-off' : 'lucide:eye'"
                  label="New Password *"
                  autocomplete="new-password"
                  placeholder="············"
                  required
                  @click:append-inner="isNewPasswordVisible = !isNewPasswordVisible"
                  @input="validatePasswords"
                />
              </VCol>

              <VCol
                cols="12"
                md="6"
              >
                <VTextField
                  v-model="confirmPassword"
                  :type="isConfirmPasswordVisible ? 'text' : 'password'"
                  :append-inner-icon="isConfirmPasswordVisible ? 'lucide:eye-off' : 'lucide:eye'"
                  autocomplete="new-password"
                  label="Confirm New Password *"
                  placeholder="············"
                  required
                  :error="!!confirmPassword && newPassword !== confirmPassword"
                  :error-messages="confirmPassword && newPassword !== confirmPassword ? 'Passwords do not match' : ''"
                  @click:append-inner="isConfirmPasswordVisible = !isConfirmPasswordVisible"
                  @input="validatePasswords"
                />
              </VCol>
            </VRow>
          </VCardText>

          <!-- 👉 Password Requirements -->
          <VCardText>
            <p class="text-base font-weight-medium mt-2">
              Password Requirements:
            </p>

            <ul class="d-flex flex-column gap-y-3">
              <li
                v-for="item in passwordRequirements"
                :key="item"
                class="d-flex"
              >
                <div>
                  <VIcon
                    size="7"
                    icon="lucide:circle"
                    class="me-3"
                  />
                </div>
                <span class="font-weight-medium">{{ item }}</span>
              </li>
            </ul>
          </VCardText>

          <!-- 👉 Action Buttons -->
          <VCardText class="d-flex flex-wrap gap-4">
            <VBtn
              type="submit"
              :loading="loading"
              :disabled="!formValid"
              color="primary"
            >
              <VIcon start icon="lucide:key-round" />
              Save changes
            </VBtn>

            <VBtn
              type="reset"
              color="secondary"
              variant="outlined"
              @click="resetForm"
              :disabled="loading"
            >
              <VIcon start icon="lucide:refresh-cw" />
              Reset
            </VBtn>
          </VCardText>
        </VForm>
      </VCard>
    </VCol>
    <!-- !SECTION -->
  </VRow>
</template>

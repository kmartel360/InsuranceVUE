<script setup lang="ts">
import { ref, computed } from 'vue'
import type { Ref, ComputedRef } from 'vue'
import { useRouter } from 'vue-router'
import { useTheme } from 'vuetify'
import { getApiUrl } from '@/config/api'
import axios, { type AxiosError } from 'axios'
import logo from '@images/logo.svg?raw'
import authV1MaskDark from '@images/pages/auth-v1-mask-dark.png'
import authV1MaskLight from '@images/pages/auth-v1-mask-light.png'
import authV1Tree2 from '@images/pages/auth-v1-tree-2.png'
import authV1Tree from '@images/pages/auth-v1-tree.png'

interface ForgotPasswordForm {
  email: string
}

interface ResetPasswordResponse {
  reset_token?: string
  message?: string
}

interface ErrorResponse {
  error?: string
}

const router = useRouter()

const form: Ref<ForgotPasswordForm> = ref({
  email: '',
})

const loading: Ref<boolean> = ref(false)
const errorMessage: Ref<string> = ref('')
const successMessage: Ref<string> = ref('')
const showResetForm: Ref<boolean> = ref(false)
const resetToken: Ref<string> = ref('')
const newPassword: Ref<string> = ref('')
const confirmPassword: Ref<string> = ref('')
const isPasswordVisible: Ref<boolean> = ref(false)

const vuetifyTheme = useTheme()

const authThemeMask: ComputedRef<string> = computed(() => {
  return vuetifyTheme.global.name.value === 'light' ? authV1MaskLight : authV1MaskDark
})

const handleForgotPassword = async (): Promise<void> => {
  if (!form.value.email) {
    errorMessage.value = 'Please enter your email address'
    return
  }

  loading.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const response = await axios.post<ResetPasswordResponse>(getApiUrl('api/auth/forgot-password'), {
      email: form.value.email
    })
    
    successMessage.value = 'Password reset instructions have been sent to your email'
    
    // For testing purposes, if we get a reset_token in response, show reset form
    if (response.data.reset_token) {
      resetToken.value = response.data.reset_token
      showResetForm.value = true
      successMessage.value = 'Please enter your new password below'
    }
  } catch (error) {
    console.error('Forgot password error:', error)
    const axiosError = error as AxiosError<ErrorResponse>
    errorMessage.value = axiosError.response?.data?.error || 'An error occurred. Please try again.'
  } finally {
    loading.value = false
  }
}

const handleResetPassword = async (): Promise<void> => {
  if (!newPassword.value) {
    errorMessage.value = 'Please enter a new password'
    return
  }

  if (newPassword.value.length < 8) {
    errorMessage.value = 'Password must be at least 8 characters long'
    return
  }

  if (newPassword.value !== confirmPassword.value) {
    errorMessage.value = 'Passwords do not match'
    return
  }

  loading.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    await axios.post(getApiUrl('api/auth/reset-password'), {
      reset_token: resetToken.value,
      new_password: newPassword.value
    })
    
    successMessage.value = 'Password reset successful! Redirecting to login...'
    
    setTimeout(() => {
      router.push('/login')
    }, 2000)
  } catch (error) {
    console.error('Reset password error:', error)
    const axiosError = error as AxiosError<ErrorResponse>
    errorMessage.value = axiosError.response?.data?.error || 'Failed to reset password. Please try again.'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="auth-wrapper d-flex align-center justify-center pa-4">
    <VCard
      class="auth-card pa-4 pt-7"
      max-width="448"
    >
      <VCardItem class="justify-center">
        <RouterLink
          to="/"
          class="d-flex align-center gap-3"
        >
          <div
            class="d-flex"
            v-html="logo"
          />
          <h2 class="font-weight-medium text-2xl text-uppercase">
            Insurance Manager
          </h2>
        </RouterLink>
      </VCardItem>

      <VCardText class="pt-2">
        <h4 class="text-headline-large mb-1">
          Forgot Password? 🔒
        </h4>
        <p class="mb-0">
          {{ showResetForm ? 'Enter your new password' : 'Enter your email and we\'ll send you instructions to reset your password' }}
        </p>
      </VCardText>

      <VCardText>
        <!-- Email form -->
        <VForm
          v-if="!showResetForm"
          @submit.prevent="handleForgotPassword"
        >
          <VAlert
            v-if="errorMessage"
            type="error"
            class="mb-4"
          >
            {{ errorMessage }}
          </VAlert>

          <VAlert
            v-if="successMessage"
            type="success"
            class="mb-4"
          >
            {{ successMessage }}
          </VAlert>

          <VRow>
            <VCol cols="12">
              <VTextField
                v-model="form.email"
                label="Email"
                type="email"
                placeholder="Enter your email"
              />
            </VCol>

            <VCol cols="12">
              <VBtn
                block
                type="submit"
                :loading="loading"
              >
                Send Reset Link
              </VBtn>
            </VCol>

            <VCol
              cols="12"
              class="text-center"
            >
              <RouterLink
                class="text-primary"
                to="/login"
              >
                <VIcon
                  icon="lucide:chevron-left"
                  class="flip-in-rtl"
                />
                <span>Back to login</span>
              </RouterLink>
            </VCol>
          </VRow>
        </VForm>

        <!-- Reset password form -->
        <VForm
          v-else
          @submit.prevent="handleResetPassword"
        >
          <VAlert
            v-if="errorMessage"
            type="error"
            class="mb-4"
          >
            {{ errorMessage }}
          </VAlert>

          <VAlert
            v-if="successMessage"
            type="success"
            class="mb-4"
          >
            {{ successMessage }}
          </VAlert>

          <VRow>
            <VCol cols="12">
              <VTextField
                v-model="newPassword"
                label="New Password"
                :type="isPasswordVisible ? 'text' : 'password'"
                :append-inner-icon="isPasswordVisible ? 'lucide:eye-off' : 'lucide:eye'"
                @click:append-inner="isPasswordVisible = !isPasswordVisible"
                placeholder="············"
              />
            </VCol>

            <VCol cols="12">
              <VTextField
                v-model="confirmPassword"
                label="Confirm Password"
                :type="isPasswordVisible ? 'text' : 'password'"
                placeholder="············"
              />
            </VCol>

            <VCol cols="12">
              <VBtn
                block
                type="submit"
                :loading="loading"
              >
                Reset Password
              </VBtn>
            </VCol>

            <VCol
              cols="12"
              class="text-center"
            >
              <RouterLink
                class="text-primary"
                to="/login"
              >
                <VIcon
                  icon="lucide:chevron-left"
                  class="flip-in-rtl"
                />
                <span>Back to login</span>
              </RouterLink>
            </VCol>
          </VRow>
        </VForm>
      </VCardText>
    </VCard>

    <VImg
      class="auth-footer-start-tree d-none d-md-block"
      :src="authV1Tree"
      :width="250"
    />

    <VImg
      :src="authV1Tree2"
      class="auth-footer-end-tree d-none d-md-block"
      :width="350"
    />

    <VImg
      class="auth-footer-mask d-none d-md-block"
      :src="authThemeMask"
    />
  </div>
</template>

<style lang="scss" scoped>
@use "@core/scss/template/pages/page-auth.scss";
</style>

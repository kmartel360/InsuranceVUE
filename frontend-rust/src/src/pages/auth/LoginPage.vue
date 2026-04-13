<template>
  <div class="min-h-screen bg-surface-ground flex items-center justify-center p-4">
    <div class="w-full max-w-sm">
      <!-- Logo -->
      <div class="text-center mb-8">
        <div class="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-primary mb-4">
          <i class="pi pi-shield text-white text-xl" />
        </div>
        <h1 class="text-2xl font-bold text-surface-900 m-0">InsureManager</h1>
        <p class="text-surface-500 mt-1 text-sm">Sign in to your account</p>
      </div>

      <!-- Card -->
      <Card>
        <template #content>
          <form @submit.prevent="handleLogin" class="space-y-4">
            <div class="flex flex-col gap-1">
              <label for="email" class="text-sm font-medium text-surface-700">Email</label>
              <InputText
                id="email"
                v-model="form.email"
                type="email"
                placeholder="you@example.com"
                :invalid="!!errors.email"
                class="w-full"
                autocomplete="username"
              />
              <small v-if="errors.email" class="text-red-500">{{ errors.email }}</small>
            </div>

            <div class="flex flex-col gap-1">
              <label for="password" class="text-sm font-medium text-surface-700">Password</label>
              <Password
                id="password"
                v-model="form.password"
                :feedback="false"
                toggle-mask
                :invalid="!!errors.password"
                input-class="w-full"
                class="w-full"
                :pt="{ input: { autocomplete: 'current-password' } }"
              />
              <small v-if="errors.password" class="text-red-500">{{ errors.password }}</small>
            </div>

            <Message v-if="loginError" severity="error" :closable="false">
              {{ loginError }}
            </Message>

            <Button
              type="submit"
              label="Sign in"
              icon="pi pi-sign-in"
              :loading="loading"
              class="w-full"
            />

            <div class="text-center">
              <RouterLink to="/forgot-password" class="text-sm text-primary hover:underline">
                Forgot your password?
              </RouterLink>
            </div>
          </form>
        </template>
      </Card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()

const loading = ref(false)
const loginError = ref('')
const form = reactive({ email: '', password: '' })
const errors = reactive({ email: '', password: '' })

function validate() {
  errors.email = form.email ? '' : 'Email is required'
  errors.password = form.password ? '' : 'Password is required'
  return !errors.email && !errors.password
}

async function handleLogin() {
  loginError.value = ''
  if (!validate()) return

  loading.value = true
  try {
    await auth.login(form.email, form.password)
    const redirect = (route.query.redirect as string) ?? '/clients'
    await router.push(redirect)
  } catch (err: any) {
    loginError.value = err?.response?.data?.error ?? err?.response?.data?.message ?? 'Invalid credentials'
  } finally {
    loading.value = false
  }
}
</script>

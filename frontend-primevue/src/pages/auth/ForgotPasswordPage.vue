<template>
  <div class="min-h-screen bg-surface-ground flex items-center justify-center p-4">
    <div class="w-full max-w-sm">
      <!-- Logo -->
      <div class="text-center mb-6">
        <div
          class="inline-flex items-center justify-center w-11 h-11 rounded-[2px] bg-navy-900 border border-navy-700 mb-3"
        >
          <i class="pi pi-shield text-white text-lg" aria-hidden="true" />
        </div>
        <h1 class="text-xl font-semibold tracking-tight text-surface-900 m-0">InsureManager</h1>
        <p class="text-surface-500 mt-1 text-xs">Reset your password</p>
      </div>

      <Card>
        <template #content>
          <!-- Success state -->
          <div v-if="sent" class="text-center space-y-4">
            <div
              class="mx-auto inline-flex h-10 w-10 items-center justify-center rounded-[2px] border border-emerald-200 bg-emerald-50 dark:border-emerald-800/70 dark:bg-emerald-950/35"
            >
              <i class="pi pi-check text-base text-emerald-700 dark:text-emerald-300" aria-hidden="true" />
            </div>
            <p class="text-sm text-surface-700">
              If that email is registered, a reset link has been sent. Check your inbox (and spam
              folder).
            </p>
            <Button
              label="Back to sign in"
              severity="secondary"
              class="w-full"
              @click="router.push('/login')"
            />
          </div>

          <!-- Form state -->
          <form v-else @submit.prevent="handleSubmit" class="space-y-4">
            <p class="text-sm text-surface-600 m-0">
              Enter your account email and we'll send you a link to reset your password.
            </p>

            <div class="flex flex-col gap-1">
              <label for="email" class="text-sm font-medium text-surface-700">Email</label>
              <InputText
                id="email"
                v-model="email"
                type="email"
                placeholder="you@example.com"
                :invalid="!!emailError"
                class="w-full"
                autocomplete="email"
              />
              <small v-if="emailError" class="text-red-500">{{ emailError }}</small>
            </div>

            <Message v-if="serverError" severity="error" :closable="false">
              {{ serverError }}
            </Message>

            <Button
              type="submit"
              label="Send reset link"
              icon="pi pi-envelope"
              :loading="loading"
              class="w-full"
            />

            <div class="text-center">
              <RouterLink to="/login" class="text-sm text-primary hover:underline">
                Back to sign in
              </RouterLink>
            </div>
          </form>
        </template>
      </Card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { api } from "@/services/api";

const router = useRouter();

const email = ref("");
const emailError = ref("");
const serverError = ref("");
const loading = ref(false);
const sent = ref(false);

async function handleSubmit() {
  emailError.value = "";
  serverError.value = "";

  if (!email.value.trim()) {
    emailError.value = "Email is required";
    return;
  }

  loading.value = true;
  try {
    await api.post("/auth/forgot-password", { email: email.value.trim() });
    sent.value = true;
  } catch {
    serverError.value = "Something went wrong. Please try again.";
  } finally {
    loading.value = false;
  }
}
</script>

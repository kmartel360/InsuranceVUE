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
        <p class="text-surface-500 mt-1 text-xs">Choose a new password</p>
      </div>

      <Card>
        <template #content>
          <!-- No token state -->
          <div v-if="!token" class="text-center space-y-4">
            <Message severity="error" :closable="false">
              This reset link is invalid or has expired.
            </Message>
            <Button
              label="Request a new link"
              class="w-full"
              @click="router.push('/forgot-password')"
            />
          </div>

          <!-- Success state -->
          <div v-else-if="success" class="text-center space-y-4">
            <div
              class="mx-auto inline-flex h-10 w-10 items-center justify-center rounded-[2px] border border-emerald-200 bg-emerald-50 dark:border-emerald-800/70 dark:bg-emerald-950/35"
            >
              <i class="pi pi-check text-base text-emerald-700 dark:text-emerald-300" aria-hidden="true" />
            </div>
            <p class="text-sm text-surface-700">
              Your password has been reset. You can now sign in.
            </p>
            <Button
              label="Sign in"
              icon="pi pi-sign-in"
              class="w-full"
              @click="router.push('/login')"
            />
          </div>

          <!-- Form state -->
          <form v-else @submit.prevent="handleSubmit" class="space-y-4">
            <div class="flex flex-col gap-1">
              <label for="password" class="text-sm font-medium text-surface-700"
                >New password</label
              >
              <Password
                id="password"
                v-model="form.password"
                toggle-mask
                :feedback="true"
                :invalid="!!errors.password"
                input-class="w-full"
                class="w-full"
                :pt="{ input: { autocomplete: 'new-password' } }"
              />
              <small v-if="errors.password" class="text-red-500">{{ errors.password }}</small>
              <small class="text-surface-400">
                Min. 12 characters, uppercase, lowercase, and a number.
              </small>
            </div>

            <div class="flex flex-col gap-1">
              <label for="confirm" class="text-sm font-medium text-surface-700"
                >Confirm password</label
              >
              <Password
                id="confirm"
                v-model="form.confirm"
                :feedback="false"
                toggle-mask
                :invalid="!!errors.confirm"
                input-class="w-full"
                class="w-full"
                :pt="{ input: { autocomplete: 'new-password' } }"
              />
              <small v-if="errors.confirm" class="text-red-500">{{ errors.confirm }}</small>
            </div>

            <Message v-if="serverError" severity="error" :closable="false">
              {{ serverError }}
            </Message>

            <Button
              type="submit"
              label="Set new password"
              icon="pi pi-check"
              :loading="loading"
              class="w-full"
            />
          </form>
        </template>
      </Card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from "vue";
import { useRouter, useRoute } from "vue-router";
import { api } from "@/services/api";

const router = useRouter();
const route = useRoute();

const token = ref("");
const loading = ref(false);
const success = ref(false);
const serverError = ref("");
const form = reactive({ password: "", confirm: "" });
const errors = reactive({ password: "", confirm: "" });

onMounted(() => {
  token.value = (route.query.token as string) ?? "";
  if (token.value && typeof window !== "undefined") {
    // Strip the single-use reset token from browser history and Referer headers.
    window.history.replaceState(window.history.state, "", "/reset-password");
  }
});

function validate(): boolean {
  errors.password = "";
  errors.confirm = "";
  if (!form.password) {
    errors.password = "Password is required";
  } else if (
    form.password.length < 12 ||
    !/[A-Z]/.test(form.password) ||
    !/[a-z]/.test(form.password) ||
    !/[0-9]/.test(form.password)
  ) {
    errors.password = "Must be at least 12 characters with uppercase, lowercase, and a number";
  }
  if (!form.confirm) {
    errors.confirm = "Please confirm your password";
  } else if (form.password && form.password !== form.confirm) {
    errors.confirm = "Passwords do not match";
  }
  return !errors.password && !errors.confirm;
}

async function handleSubmit() {
  serverError.value = "";
  if (!validate()) return;

  loading.value = true;
  try {
    await api.post("/auth/reset-password", {
      reset_token: token.value,
      new_password: form.password,
    });
    success.value = true;
  } catch (err: any) {
    const details = err?.response?.data?.details;
    const fieldMsg =
      details && typeof details === "object"
        ? Object.values(details).flat().find((m): m is string => typeof m === "string")
        : undefined;
    const msg =
      fieldMsg ??
      err?.response?.data?.error ??
      err?.response?.data?.message ??
      "Something went wrong. The link may have expired.";
    serverError.value = msg;
  } finally {
    loading.value = false;
  }
}
</script>

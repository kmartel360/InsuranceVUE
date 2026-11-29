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
        <p class="text-surface-500 mt-1 text-xs">Sign in to your brokerage desk</p>
      </div>

      <!-- Card -->
      <Card>
        <template #content>
          <form method="post" autocomplete="on" @submit.prevent="handleLogin" class="space-y-4">
            <div class="flex flex-col gap-1">
              <label for="email" class="text-sm font-medium text-surface-700">Email</label>
              <InputText
                id="email"
                name="username"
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
                input-id="password"
                v-model="form.password"
                :feedback="false"
                toggle-mask
                :invalid="!!errors.password"
                input-class="w-full"
                class="w-full"
                :input-props="{ name: 'password', autocomplete: 'current-password' }"
              />
              <small v-if="errors.password" class="text-red-500">{{ errors.password }}</small>
            </div>

            <div class="flex items-center gap-2">
              <Checkbox v-model="rememberMe" inputId="rememberMe" :binary="true" />
              <label for="rememberMe" class="text-sm text-surface-700 cursor-pointer select-none"
                >Remember me</label
              >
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

            <!-- Biometric: sign in when credentials are saved -->
            <Button
              v-if="biometricsAvailable && hasSavedCredentials"
              type="button"
              label="Sign in with Biometrics"
              icon="pi pi-fingerprint"
              severity="secondary"
              outlined
              class="w-full"
              :loading="biometricLoading"
              @click="handleBiometricLogin"
            />

            <!-- Biometric: first-time nudge — available but no creds saved yet -->
            <div
              v-else-if="biometricsAvailable && !hasSavedCredentials"
              class="flex items-center gap-2 text-xs text-surface-400 justify-center"
            >
              <i class="pi pi-fingerprint" />
              <span>Sign in with your password once to enable biometric login</span>
            </div>

            <div class="text-center">
              <RouterLink to="/forgot-password" class="text-sm text-primary hover:underline">
                Forgot your password?
              </RouterLink>
            </div>

            <Divider align="center" class="!my-2">
              <span class="text-xs text-surface-400">or</span>
            </Divider>

            <Button
              type="button"
              label="Sign in with Google"
              icon="pi pi-google"
              severity="secondary"
              outlined
              class="w-full"
              :loading="googleLoading"
              @click="handleGoogleLogin"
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
import { useToast } from "primevue/usetoast";
import { useAuthStore } from "@/stores/auth";
import Checkbox from "primevue/checkbox";
import Divider from "primevue/divider";
import { googleAuthApi } from "@/services/googleAuthApi";
import {
  isNative,
  isBiometricsAvailable,
  authenticateWithBiometrics,
  isBiometricUnlockEnabled,
  enableBiometricUnlock,
  disableBiometricUnlock,
  hapticSuccess,
  hapticError,
} from "@/composables/useCapacitor";

const router = useRouter();
const route = useRoute();
const auth = useAuthStore();
const toast = useToast();

const REMEMBER_ME_KEY = "icm_remember_me";
const REMEMBERED_EMAIL_KEY = "icm_remembered_email";

function readStoredRememberMe(): boolean {
  try {
    const stored = localStorage.getItem(REMEMBER_ME_KEY);
    return stored === null ? true : stored === "true";
  } catch {
    return true;
  }
}

function readRememberedEmail(): string {
  try {
    return localStorage.getItem(REMEMBERED_EMAIL_KEY) ?? "";
  } catch {
    return "";
  }
}

function persistRememberPreference(email: string, remember: boolean) {
  try {
    localStorage.setItem(REMEMBER_ME_KEY, String(remember));
    if (remember && email.trim()) {
      localStorage.setItem(REMEMBERED_EMAIL_KEY, email.trim());
    } else {
      localStorage.removeItem(REMEMBERED_EMAIL_KEY);
    }
  } catch {
    // Storage unavailable (e.g. private browsing quota) — non-fatal
  }
}

const loading = ref(false);
const loginError = ref("");
const rememberMe = ref(readStoredRememberMe());
const form = reactive({
  email: rememberMe.value ? readRememberedEmail() : "",
  password: "",
});
const errors = reactive({ email: "", password: "" });

const biometricsAvailable = ref(false);
const hasSavedCredentials = ref(false);
const biometricLoading = ref(false);
const googleLoading = ref(false);

const googleErrorMessages: Record<string, string> = {
  account_not_linked:
    "That Google account isn't linked to any InsureManager account. Sign in with your password, then link Google from Account Settings.",
  token_exchange_failed: "Failed to complete Google sign-in. Please try again.",
  invalid_response: "Invalid response from Google. Please try again.",
};

onMounted(async () => {
  // Check biometry availability silently — never auto-prompt, never block the form
  try {
    biometricsAvailable.value = await isBiometricsAvailable();
    hasSavedCredentials.value = isBiometricUnlockEnabled();
  } catch {
    // Plugin unavailable or error — biometrics simply stay disabled
  }

  const googleError = route.query.google_error as string | undefined;
  if (googleError) {
    loginError.value = googleErrorMessages[googleError] ?? `Google sign-in error: ${googleError}`;
  }
});

function validate() {
  errors.email = form.email ? "" : "Email is required";
  errors.password = form.password ? "" : "Password is required";
  return !errors.email && !errors.password;
}

function safeRedirect(raw: unknown): string {
  if (
    typeof raw === "string" &&
    raw.startsWith("/") &&
    !raw.startsWith("//") &&
    !raw.startsWith("/\\")
  ) {
    return raw;
  }
  return "/dashboard";
}

async function handleLogin() {
  loginError.value = "";
  if (!validate()) return;

  loading.value = true;
  try {
    await auth.login(form.email.trim(), form.password, rememberMe.value);
    persistRememberPreference(form.email, rememberMe.value);

    // On native: opt into refresh-token-backed biometric unlock (never stores plaintext password)
    if (isNative) {
      const isFirstTime = !isBiometricUnlockEnabled();
      enableBiometricUnlock();
      if (biometricsAvailable.value && isFirstTime) {
        toast.add({
          severity: "success",
          summary: "Biometric unlock enabled",
          detail: "Next time you can unlock your session with fingerprint or face unlock.",
          life: 4000,
        });
      }
    }

    await hapticSuccess();
    await router.replace(safeRedirect(route.query.redirect));
  } catch (err: any) {
    await hapticError();
    loginError.value =
      err?.response?.data?.error ?? err?.response?.data?.message ?? "Invalid credentials";
  } finally {
    loading.value = false;
  }
}

async function handleGoogleLogin() {
  googleLoading.value = true;
  loginError.value = "";
  try {
    const { data } = await googleAuthApi.getLoginUrl();
    window.location.href = data.auth_url;
  } catch (err: any) {
    loginError.value =
      err?.response?.data?.error ?? err?.response?.data?.message ?? "Could not start Google sign-in";
    googleLoading.value = false;
  }
}

async function handleBiometricLogin() {
  biometricLoading.value = true;
  loginError.value = "";
  try {
    const ok = await authenticateWithBiometrics("Unlock InsureManager");
    if (!ok) {
      // User cancelled — not an error, just dismiss silently
      return;
    }
    if (!isBiometricUnlockEnabled()) {
      hasSavedCredentials.value = false;
      loginError.value = "Please sign in with your password to enable biometric unlock.";
      return;
    }
    await auth.refreshAccessToken();
    auth._initPromise = null;
    await auth.init();
    if (!auth.isAuthenticated) {
      disableBiometricUnlock();
      hasSavedCredentials.value = false;
      loginError.value = "Session expired — please sign in with your password.";
      return;
    }
    await hapticSuccess();
    await router.replace(safeRedirect(route.query.redirect));
  } catch (err: any) {
    await hapticError();
    disableBiometricUnlock();
    hasSavedCredentials.value = false;
    const message = err?.response?.data?.error ?? err?.response?.data?.message;
    loginError.value = message ?? "Session expired — please sign in with your password.";
  } finally {
    biometricLoading.value = false;
  }
}
</script>

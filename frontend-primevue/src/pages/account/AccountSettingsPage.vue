<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRoute } from "vue-router";
import { useToast } from "primevue/usetoast";
import { api } from "@/services/api";
import { googleAuthApi, type GoogleSignInStatus } from "@/services/googleAuthApi";
import { githubCopilotApi, type GitHubCopilotStatus } from "@/services/githubCopilotApi";

const toast = useToast();

// ─── Tab ──────────────────────────────────────────────────────────────────────

const activeTab = ref("account");

// ─── Account tab ──────────────────────────────────────────────────────────────

interface PersonalInfo {
  id: number | null;
  user_id: number | null;
  full_name: string;
  business_name: string;
  email: string;
  phone: string;
  address: string;
  city: string;
  province: string;
  postal_code: string;
  country: string;
  timezone: string;
  has_spouse: boolean;
  num_dependent_children: number;
}

interface AccountData {
  id: number | null;
  email: string;
  username: string;
  active: boolean;
  is_admin: boolean;
  roles: { id: number; name: string }[] | string[];
  created_at: string;
  personal_info: PersonalInfo;
}

const emptyPersonalInfo = (): PersonalInfo => ({
  id: null,
  user_id: null,
  full_name: "",
  business_name: "",
  email: "",
  phone: "",
  address: "",
  city: "",
  province: "",
  postal_code: "",
  country: "Canada",
  timezone: "",
  has_spouse: false,
  num_dependent_children: 0,
});

const emptyAccount = (): AccountData => ({
  id: null,
  email: "",
  username: "",
  active: true,
  is_admin: false,
  roles: [],
  created_at: "",
  personal_info: emptyPersonalInfo(),
});

const accountData = ref<AccountData>(emptyAccount());
const accountLocal = ref<AccountData>(emptyAccount());
const accountLoading = ref(false);
const accountSaving = ref(false);

const rolesDisplay = computed(() => {
  const roles = accountData.value.roles;
  if (!roles || roles.length === 0) return "User";
  if (typeof roles[0] === "string") return (roles as string[]).join(", ");
  return (roles as { id: number; name: string }[]).map((r) => r.name).join(", ");
});

const loadUserData = async () => {
  accountLoading.value = true;
  try {
    const { data } = await api.get("/users/me");
    if (!data.personal_info) data.personal_info = emptyPersonalInfo();
    accountData.value = { ...data };
    accountLocal.value = JSON.parse(JSON.stringify(data));
  } catch (err) {
    console.error("Failed to load user data", err);
    toast.add({
      severity: "error",
      summary: "Load failed",
      detail: "Could not load user data.",
      life: 4000,
    });
  } finally {
    accountLoading.value = false;
  }
};

const resetAccountForm = () => {
  accountLocal.value = JSON.parse(JSON.stringify(accountData.value));
};

const saveAccountChanges = async () => {
  accountSaving.value = true;
  try {
    const payload = {
      ...accountLocal.value.personal_info,
      email: accountLocal.value.email,
      username: accountLocal.value.username,
      active: accountLocal.value.active,
    };
    const { data } = await api.put("/users/me", payload);
    if (!data.personal_info) data.personal_info = emptyPersonalInfo();
    accountData.value = { ...data };
    accountLocal.value = JSON.parse(JSON.stringify(data));
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: "Account updated successfully.",
      life: 3000,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: e.response?.data?.error ?? e.message ?? "Unknown error",
      life: 5000,
    });
  } finally {
    accountSaving.value = false;
  }
};

const provinces = [
  "Alberta",
  "British Columbia",
  "Manitoba",
  "New Brunswick",
  "Newfoundland and Labrador",
  "Northwest Territories",
  "Nova Scotia",
  "Nunavut",
  "Ontario",
  "Prince Edward Island",
  "Quebec",
  "Saskatchewan",
  "Yukon",
];

const timezones = [
  "America/St_Johns",
  "America/Halifax",
  "America/Toronto",
  "America/Winnipeg",
  "America/Regina",
  "America/Edmonton",
  "America/Vancouver",
];

// ─── Security tab ─────────────────────────────────────────────────────────────

const showCurrentPw = ref(false);
const showNewPw = ref(false);
const showConfirmPw = ref(false);
const currentPassword = ref("");
const newPassword = ref("");
const confirmPassword = ref("");
const securityLoading = ref(false);

const passwordRequirements = [
  "Minimum 12 characters long",
  "At least one uppercase letter and one lowercase letter",
  "At least one number",
];

const pwMatch = computed(
  () => !confirmPassword.value || newPassword.value === confirmPassword.value,
);
const pwValid = computed(
  () =>
    !!currentPassword.value &&
    newPassword.value.length >= 12 &&
    /[A-Z]/.test(newPassword.value) &&
    /[a-z]/.test(newPassword.value) &&
    /[0-9]/.test(newPassword.value) &&
    newPassword.value === confirmPassword.value,
);

const resetSecurityForm = () => {
  currentPassword.value = "";
  newPassword.value = "";
  confirmPassword.value = "";
  showCurrentPw.value = false;
  showNewPw.value = false;
  showConfirmPw.value = false;
};

const savePassword = async () => {
  if (!pwValid.value) {
    toast.add({
      severity: "warn",
      summary: "Validation",
      detail: "Please fill in all fields correctly.",
      life: 3000,
    });
    return;
  }
  securityLoading.value = true;
  try {
    await api.post("/users/me/change-password", {
      current_password: currentPassword.value,
      new_password: newPassword.value,
      confirm_password: confirmPassword.value,
    });
    toast.add({
      severity: "success",
      summary: "Password changed",
      detail: "Your password has been updated successfully.",
      life: 5000,
    });
    resetSecurityForm();
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Failed",
      detail: e.response?.data?.error ?? e.message ?? "Unknown error",
      life: 5000,
    });
  } finally {
    securityLoading.value = false;
  }
};

// ─── Notifications tab ────────────────────────────────────────────────────────

interface NotificationRow {
  type: string;
  email: boolean;
  browser: boolean;
  app: boolean;
}

const notificationRows = ref<NotificationRow[]>([
  { type: "New for you", email: true, browser: true, app: true },
  { type: "Account activity", email: true, browser: true, app: true },
  { type: "A new browser used to sign in", email: true, browser: true, app: false },
  { type: "A new device is linked", email: true, browser: false, app: false },
]);

const notificationFrequency = ref("Only when I'm online");
const frequencyOptions = ["Only when I'm online", "Anytime"];

const saveNotifications = () => {
  toast.add({
    severity: "success",
    summary: "Saved",
    detail: "Notification preferences saved.",
    life: 3000,
  });
};

// ─── Integrations tab ─────────────────────────────────────────────────────────

interface GoogleStatus {
  connected: boolean;
  email: string | null;
}

const googleStatus = ref<GoogleStatus>({ connected: false, email: null });
const googleLoading = ref(false);
const googleConnecting = ref(false);
const googleDisconnecting = ref(false);

const signInStatus = ref<GoogleSignInStatus>({ linked: false, email: null });
const signInLoading = ref(false);
const signInLinking = ref(false);
const signInUnlinking = ref(false);
const copilotStatus = ref<GitHubCopilotStatus>({
  configured: false,
  connected: false,
  username: null,
  connected_at: null,
});
const copilotLoading = ref(false);
const copilotConnecting = ref(false);
const copilotDisconnecting = ref(false);

const loadGoogleStatus = async () => {
  googleLoading.value = true;
  try {
    const { data } = await api.get("/google-calendar/status");
    googleStatus.value = data.data;
  } catch {
    // non-fatal
  } finally {
    googleLoading.value = false;
  }
};

const connectGoogle = async () => {
  googleConnecting.value = true;
  try {
    const { data } = await api.get("/google-calendar/auth-url");
    window.location.href = data.auth_url;
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e.response?.data?.error ?? e.message ?? "Could not get authorization URL",
      life: 5000,
    });
    googleConnecting.value = false;
  }
};

const disconnectGoogle = async () => {
  googleDisconnecting.value = true;
  try {
    await api.delete("/google-calendar/disconnect");
    googleStatus.value = { connected: false, email: null };
    toast.add({
      severity: "success",
      summary: "Disconnected",
      detail: "Google account has been disconnected.",
      life: 3000,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e.response?.data?.error ?? e.message ?? "Failed to disconnect",
      life: 5000,
    });
  } finally {
    googleDisconnecting.value = false;
  }
};

const loadSignInStatus = async () => {
  signInLoading.value = true;
  try {
    const { data } = await googleAuthApi.getStatus();
    signInStatus.value = data;
  } catch {
    // non-fatal
  } finally {
    signInLoading.value = false;
  }
};

const linkGoogleSignIn = async () => {
  signInLinking.value = true;
  try {
    const { data } = await googleAuthApi.getLinkUrl();
    window.location.href = data.auth_url;
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e.response?.data?.error ?? e.message ?? "Could not get authorization URL",
      life: 5000,
    });
    signInLinking.value = false;
  }
};

const unlinkGoogleSignIn = async () => {
  signInUnlinking.value = true;
  try {
    await googleAuthApi.unlink();
    signInStatus.value = { linked: false, email: null };
    toast.add({
      severity: "success",
      summary: "Unlinked",
      detail: "Google Sign-In has been removed from your account.",
      life: 3000,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e.response?.data?.error ?? e.message ?? "Failed to unlink",
      life: 5000,
    });
  } finally {
    signInUnlinking.value = false;
  }
};

const loadCopilotStatus = async () => {
  copilotLoading.value = true;
  try {
    const { data } = await githubCopilotApi.getStatus();
    copilotStatus.value = data;
  } catch {
    // non-fatal
  } finally {
    copilotLoading.value = false;
  }
};

const connectCopilot = async () => {
  copilotConnecting.value = true;
  try {
    const { data } = await githubCopilotApi.getConnectUrl();
    window.location.href = data.auth_url;
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Connection failed",
      detail: e.response?.data?.error ?? e.message ?? "Could not start GitHub authorization.",
      life: 5000,
    });
    copilotConnecting.value = false;
  }
};

const disconnectCopilot = async () => {
  copilotDisconnecting.value = true;
  try {
    await githubCopilotApi.disconnect();
    copilotStatus.value = { ...copilotStatus.value, connected: false, username: null, connected_at: null };
    toast.add({
      severity: "success",
      summary: "Disconnected",
      detail: "GitHub Copilot has been disconnected from your account.",
      life: 3000,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Disconnect failed",
      detail: e.response?.data?.error ?? e.message ?? "Could not disconnect GitHub Copilot.",
      life: 5000,
    });
  } finally {
    copilotDisconnecting.value = false;
  }
};

// Handle redirect back from Google OAuth
const route = useRoute();
const handleOAuthRedirect = () => {
  const tab = route.query.tab as string | undefined;
  if (tab === "integrations") {
    activeTab.value = "integrations";
  }

  const connected = route.query.google_connected;
  const error = route.query.google_error as string | undefined;
  if (connected) {
    activeTab.value = "integrations";
    toast.add({
      severity: "success",
      summary: "Connected",
      detail: "Your Google account has been connected successfully.",
      life: 4000,
    });
    loadGoogleStatus();
  } else if (error) {
    activeTab.value = "integrations";
    const messages: Record<string, string> = {
      access_denied: "Google authorization was denied.",
      invalid_response: "Invalid response from Google. Please try again.",
      state_invalid: "Authorization session expired. Please try again.",
      user_not_found: "User account not found.",
      token_exchange_failed: "Failed to complete authorization. Please try again.",
    };
    toast.add({
      severity: "error",
      summary: "Connection failed",
      detail: messages[error] ?? `Google error: ${error}`,
      life: 6000,
    });
  }

  const signinLinked = route.query.google_signin_linked;
  const signinError = route.query.google_signin_error as string | undefined;
  if (signinLinked) {
    activeTab.value = "integrations";
    toast.add({
      severity: "success",
      summary: "Linked",
      detail: "Google Sign-In has been linked to your account.",
      life: 4000,
    });
    loadSignInStatus();
  } else if (signinError) {
    activeTab.value = "integrations";
    const signinMessages: Record<string, string> = {
      already_linked: "That Google account is already linked to a different user.",
      invalid_response: "Invalid response from Google. Please try again.",
      token_exchange_failed: "Failed to complete authorization. Please try again.",
      user_not_found: "User account not found.",
    };
    toast.add({
      severity: "error",
      summary: "Linking failed",
      detail: signinMessages[signinError] ?? `Google error: ${signinError}`,
      life: 6000,
    });
  }

  const copilotConnected = route.query.copilot_connected;
  const copilotError = route.query.copilot_error as string | undefined;
  if (copilotConnected) {
    activeTab.value = "integrations";
    toast.add({
      severity: "success",
      summary: "Connected",
      detail: "Your GitHub Copilot account has been connected.",
      life: 4000,
    });
    loadCopilotStatus();
  } else if (copilotError) {
    activeTab.value = "integrations";
    const copilotMessages: Record<string, string> = {
      access_denied: "GitHub authorization was denied.",
      state_invalid: "The authorization session expired. Please try again.",
      user_not_found: "Your InsureManager account could not be found.",
      account_already_linked: "That GitHub account is already connected to another InsureManager user.",
      connection_failed: "GitHub authorization could not be completed. Please try again.",
    };
    toast.add({
      severity: "error",
      summary: "GitHub connection failed",
      detail: copilotMessages[copilotError] ?? "Could not connect GitHub Copilot.",
      life: 6000,
    });
  }
};

onMounted(() => {
  loadUserData();
  loadGoogleStatus();
  loadSignInStatus();
  loadCopilotStatus();
  handleOAuthRedirect();
});
</script>

<template>
  <div>
    <!-- Page Header -->
    <div class="mb-6">
      <h2 class="text-xl font-semibold text-surface-900 m-0">Account Settings</h2>
      <p class="text-sm text-surface-500 m-0 mt-0.5">
        Manage your profile, password, and notification preferences
      </p>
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
        <Tab value="integrations">
          <i class="pi pi-share-alt mr-2" />
          Integrations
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
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >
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
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >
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
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                      >Full Name</label
                    >
                    <InputText
                      v-model="accountLocal.personal_info.full_name"
                      placeholder="John Doe"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                      >Business Name</label
                    >
                    <InputText
                      v-model="accountLocal.personal_info.business_name"
                      placeholder="Insurance Agency Inc."
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                      >Phone</label
                    >
                    <InputText
                      v-model="accountLocal.personal_info.phone"
                      placeholder="+1 (555) 123-4567"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                      >Timezone</label
                    >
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
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                      >Street Address</label
                    >
                    <InputText
                      v-model="accountLocal.personal_info.address"
                      placeholder="123 Main Street"
                      class="w-full"
                    />
                  </div>
                </div>
                <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
                  <div>
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                      >City</label
                    >
                    <InputText
                      v-model="accountLocal.personal_info.city"
                      placeholder="Toronto"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                      >Province</label
                    >
                    <Select
                      v-model="accountLocal.personal_info.province"
                      :options="provinces"
                      placeholder="Select province"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                      >Postal Code</label
                    >
                    <InputText
                      v-model="accountLocal.personal_info.postal_code"
                      placeholder="M5V 3A8"
                      class="w-full"
                    />
                  </div>
                </div>

                <Divider class="my-4" />

                <!-- Family Information -->
                <p class="text-sm font-semibold text-surface-900 mb-4">
                  Family Information
                  <span class="text-xs font-normal text-surface-400 ml-1">for tax purposes</span>
                </p>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
                  <div class="flex items-center gap-3">
                    <ToggleSwitch v-model="accountLocal.personal_info.has_spouse" />
                    <span class="text-sm text-surface-700">Has Spouse / Partner</span>
                  </div>
                  <div>
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                      >Number of Dependent Children</label
                    >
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
                    <p class="text-xs text-surface-400 ml-12">
                      Contact administrator to change account status
                    </p>
                  </div>
                  <div>
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                      >Roles</label
                    >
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
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                  >Change Password</span
                >
              </template>
              <template #content>
                <!-- Current Password -->
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
                  <div>
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >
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
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >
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
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >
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

        <!-- ── Notifications Tab ───────────────────────────────────────── -->
        <TabPanel value="notifications">
          <div class="pt-4">
            <Card>
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                  >Notification Preferences</span
                >
              </template>
              <template #content>
                <DataTable :value="notificationRows" size="small" class="mb-6">
                  <Column field="type" header="Notification Type">
                    <template #body="{ data }">
                      <span class="text-sm font-semibold text-surface-900">{{ data.type }}</span>
                    </template>
                  </Column>
                  <Column field="email" header="Email" style="width: 100px">
                    <template #body="{ data }">
                      <Checkbox v-model="data.email" :binary="true" />
                    </template>
                  </Column>
                  <Column field="browser" header="Browser" style="width: 100px">
                    <template #body="{ data }">
                      <Checkbox v-model="data.browser" :binary="true" />
                    </template>
                  </Column>
                  <Column field="app" header="App" style="width: 100px">
                    <template #body="{ data }">
                      <Checkbox v-model="data.app" :binary="true" />
                    </template>
                  </Column>
                </DataTable>

                <Divider class="my-4" />

                <div class="mb-6">
                  <label
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >Notification Frequency</label
                  >
                  <Select
                    v-model="notificationFrequency"
                    :options="frequencyOptions"
                    placeholder="Select frequency"
                    class="w-full md:w-72"
                  />
                </div>
              </template>
              <template #footer>
                <Button label="Save Preferences" icon="pi pi-save" @click="saveNotifications" />
              </template>
            </Card>
          </div>
        </TabPanel>

        <!-- ── Integrations Tab ────────────────────────────────────────── -->
        <TabPanel value="integrations">
          <div class="pt-4">
            <Card>
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                  >Connected Accounts</span
                >
              </template>
              <template #content>
                <!-- Google -->
                <div class="flex items-center justify-between py-4">
                  <div class="flex items-center gap-4">
                    <!-- Google "G" logo -->
                    <div
                      class="w-10 h-10 rounded-full flex items-center justify-center bg-surface-50 border border-surface-200"
                    >
                      <svg viewBox="0 0 24 24" class="w-5 h-5" xmlns="http://www.w3.org/2000/svg">
                        <path
                          d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                          fill="#4285F4"
                        />
                        <path
                          d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                          fill="#34A853"
                        />
                        <path
                          d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l3.66-2.84z"
                          fill="#FBBC05"
                        />
                        <path
                          d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
                          fill="#EA4335"
                        />
                      </svg>
                    </div>
                    <div>
                      <p class="text-sm font-semibold text-surface-900 m-0">Google</p>
                      <p class="text-xs text-surface-500 m-0 mt-0.5">
                        Calendar sync &amp; Contacts import
                      </p>
                      <div v-if="googleLoading" class="mt-1">
                        <Skeleton width="140px" height="14px" />
                      </div>
                      <div
                        v-else-if="googleStatus.connected"
                        class="flex items-center gap-1.5 mt-1"
                      >
                        <i class="pi pi-check-circle text-emerald-600" style="font-size: 0.75rem" />
                        <span class="text-xs text-emerald-600"
                          >Connected{{
                            googleStatus.email ? ` as ${googleStatus.email}` : ""
                          }}</span
                        >
                      </div>
                      <div v-else class="flex items-center gap-1.5 mt-1">
                        <i class="pi pi-times-circle text-surface-400" style="font-size: 0.75rem" />
                        <span class="text-xs text-surface-400">Not connected</span>
                      </div>
                    </div>
                  </div>

                  <div>
                    <Button
                      v-if="!googleStatus.connected && !googleLoading"
                      label="Connect"
                      icon="pi pi-link"
                      :loading="googleConnecting"
                      @click="connectGoogle"
                    />
                    <div v-else-if="googleStatus.connected" class="flex items-center gap-2">
                      <Button
                        label="Reconnect"
                        icon="pi pi-refresh"
                        severity="secondary"
                        outlined
                        size="small"
                        :loading="googleConnecting"
                        @click="connectGoogle"
                      />
                      <Button
                        label="Disconnect"
                        icon="pi pi-times"
                        severity="danger"
                        outlined
                        size="small"
                        :loading="googleDisconnecting"
                        @click="disconnectGoogle"
                      />
                    </div>
                  </div>
                </div>

                <Divider class="my-1" />

                <p class="text-xs text-surface-400 mt-3">
                  Connecting your Google account grants access to Google Calendar (read &amp; write)
                  and Contacts (read-only) for this application only. You can disconnect at any
                  time.
                </p>
              </template>
            </Card>

            <Card class="mt-4">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                  >Sign In With Google</span
                >
              </template>
              <template #content>
                <div class="flex items-center justify-between py-4">
                  <div class="flex items-center gap-4">
                    <div
                      class="w-10 h-10 rounded-full flex items-center justify-center bg-surface-50 border border-surface-200"
                    >
                      <i class="pi pi-google text-xl" />
                    </div>
                    <div>
                      <p class="text-sm font-semibold text-surface-900 m-0">Password-less sign-in</p>
                      <p class="text-xs text-surface-500 m-0 mt-0.5">
                        Use your Google account to sign in instead of a password
                      </p>
                      <div v-if="signInLoading" class="mt-1">
                        <Skeleton width="140px" height="14px" />
                      </div>
                      <div
                        v-else-if="signInStatus.linked"
                        class="flex items-center gap-1.5 mt-1"
                      >
                        <i class="pi pi-check-circle text-emerald-600" style="font-size: 0.75rem" />
                        <span class="text-xs text-emerald-600"
                          >Linked{{ signInStatus.email ? ` to ${signInStatus.email}` : "" }}</span
                        >
                      </div>
                      <div v-else class="flex items-center gap-1.5 mt-1">
                        <i class="pi pi-times-circle text-surface-400" style="font-size: 0.75rem" />
                        <span class="text-xs text-surface-400">Not linked</span>
                      </div>
                    </div>
                  </div>

                  <div>
                    <Button
                      v-if="!signInStatus.linked && !signInLoading"
                      label="Connect"
                      icon="pi pi-link"
                      :loading="signInLinking"
                      @click="linkGoogleSignIn"
                    />
                    <Button
                      v-else-if="signInStatus.linked"
                      label="Disconnect"
                      icon="pi pi-times"
                      severity="danger"
                      outlined
                      size="small"
                      :loading="signInUnlinking"
                      @click="unlinkGoogleSignIn"
                    />
                  </div>
                </div>

                <p class="text-xs text-surface-400 mt-3">
                  You must already be signed in with your password to link a Google account. Once
                  linked, you can use either your password or Google to sign in.
                </p>
              </template>
            </Card>

            <Card class="mt-4">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                  >GitHub Copilot</span
                >
              </template>
              <template #content>
                <div class="flex flex-wrap items-center justify-between gap-4 py-4">
                  <div class="flex items-center gap-4">
                    <div
                      class="flex h-10 w-10 items-center justify-center rounded-full border border-surface-200 bg-surface-50"
                    >
                      <i class="pi pi-github text-xl" />
                    </div>
                    <div>
                      <p class="m-0 text-sm font-semibold text-surface-900">GitHub account</p>
                      <p class="m-0 mt-0.5 text-xs text-surface-500">
                        Connect the GitHub account that has your Copilot subscription.
                      </p>
                      <div v-if="copilotLoading" class="mt-1">
                        <Skeleton width="140px" height="14px" />
                      </div>
                      <div v-else-if="copilotStatus.connected" class="mt-1 flex items-center gap-1.5">
                        <i class="pi pi-check-circle text-emerald-600" style="font-size: 0.75rem" />
                        <span class="text-xs text-emerald-700">Connected as {{ copilotStatus.username }}</span>
                      </div>
                      <div v-else class="mt-1 flex items-center gap-1.5">
                        <i class="pi pi-times-circle text-surface-400" style="font-size: 0.75rem" />
                        <span class="text-xs text-surface-500">
                          {{ copilotStatus.configured ? "Not connected" : "Not configured by administrator" }}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div v-if="copilotStatus.connected" class="flex items-center gap-2">
                    <Button
                      label="Disconnect"
                      icon="pi pi-times"
                      severity="danger"
                      outlined
                      size="small"
                      :loading="copilotDisconnecting"
                      @click="disconnectCopilot"
                    />
                  </div>
                  <Button
                    v-else-if="copilotStatus.configured && !copilotLoading"
                    label="Connect GitHub"
                    icon="pi pi-link"
                    :loading="copilotConnecting"
                    @click="connectCopilot"
                  />
                </div>

                <p class="m-0 mt-3 text-xs text-surface-500">
                  Copilot usage is billed to your GitHub plan. Generated posts stay editable until
                  you save them; nothing is published automatically. Disconnecting removes the
                  encrypted credentials from InsureManager.
                </p>
              </template>
            </Card>
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>
</template>


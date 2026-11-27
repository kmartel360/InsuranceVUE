<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";

import Button from "primevue/button";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Divider from "primevue/divider";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import SelectButton from "primevue/selectbutton";
import Skeleton from "primevue/skeleton";
import Tab from "primevue/tab";
import TabList from "primevue/tablist";
import TabPanel from "primevue/tabpanel";
import TabPanels from "primevue/tabpanels";
import Tabs from "primevue/tabs";
import Tag from "primevue/tag";

import { api } from "@/services/api";
import iamApi, { type IamUser, type UserSession } from "@/services/iamApi";
import { googleAuthApi, type GoogleSignInStatus } from "@/services/googleAuthApi";
import { githubCopilotApi, type GitHubCopilotStatus } from "@/services/githubCopilotApi";
import {
  socialIntegrationsApi,
  type BufferIntegrationStatus,
  type GeminiIntegrationStatus,
} from "@/services/socialIntegrationsApi";
import { useAuthStore } from "@/stores/auth";
import { fmtDate, fmtDateTime } from "@/utils/datetime";

const route = useRoute();
const router = useRouter();
const toast = useToast();
const authStore = useAuthStore();

// ─── Tab state ────────────────────────────────────────────────────────────────

const activeTab = ref("profile");

// ─── Profile & Phone Numbers state ────────────────────────────────────────────

const profile = ref<IamUser | null>(null);
const profileLoading = ref(false);

const editingPhones = ref(false);
const savingPhones = ref(false);
const phoneForm = ref({
  office_phone: "",
  mobile_phone: "",
  primary_phone_type: "office" as "office" | "mobile",
});

const primaryPhoneOptions = computed(() => [
  { label: "Office Phone", value: "office", disabled: !phoneForm.value.office_phone.trim() },
  { label: "Mobile / Cell", value: "mobile", disabled: !phoneForm.value.mobile_phone.trim() },
]);

const displayName = computed(() => {
  const u = profile.value;
  if (!u) return "";
  if (u.personal_info?.full_name) return u.personal_info.full_name;
  const parts = [u.first_name, u.middle_name, u.last_name].filter(Boolean);
  if (parts.length) return parts.join(" ");
  return u.username || u.email;
});

const avatarInitials = computed(() => {
  const name = displayName.value.trim();
  if (!name) return "?";
  const parts = name.split(/\s+/);
  if (parts.length >= 2) {
    return `${parts[0]?.[0] ?? ""}${parts[parts.length - 1]?.[0] ?? ""}`.toUpperCase();
  }
  return name.slice(0, 2).toUpperCase();
});

const userLevelLabel = computed(() => {
  const map: Record<string, string> = {
    agent: "Agent / Broker",
    branch_manager: "Branch Manager",
    regional_manager: "Regional Manager",
    corporate: "Corporate",
  };
  const lvl = profile.value?.user_level;
  return lvl ? map[lvl] ?? lvl : "Not assigned";
});

const employmentTypeLabel = computed(() => {
  const map: Record<string, string> = {
    full_time: "Full Time",
    part_time: "Part Time",
    contractor: "Contractor",
    commission_only: "Commission Only",
  };
  const emp = profile.value?.employment_type;
  return emp ? map[emp] ?? emp : "—";
});

const scopeSeverity = computed<"info" | "success" | "secondary" | "danger">(() => {
  const scope = profile.value?.effective_access?.scope;
  if (scope === "unrestricted") return "info";
  if (scope === "brokerage") return "success";
  if (scope === "branch") return "secondary";
  return "danger";
});

const licenseStatus = computed<{
  label: string;
  severity: "success" | "warn" | "danger" | "secondary";
} | null>(() => {
  const expiry = profile.value?.license_expiry;
  if (!expiry) return null;
  const expiryDate = new Date(`${expiry}T00:00:00`);
  if (isNaN(expiryDate.getTime())) return null;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const diffDays = Math.ceil((expiryDate.getTime() - today.getTime()) / (1000 * 60 * 60 * 24));
  if (diffDays < 0) return { label: "Expired", severity: "danger" };
  if (diffDays <= 60) return { label: `Expires in ${diffDays}d`, severity: "warn" };
  return { label: "Active", severity: "success" };
});

const resolvedOfficePhone = computed(() => {
  const pi = profile.value?.personal_info;
  if (!pi) return "";
  return pi.office_phone || (!pi.mobile_phone ? pi.phone || "" : "");
});

const resolvedMobilePhone = computed(() => profile.value?.personal_info?.mobile_phone || "");

const resolvedPrimaryType = computed<"office" | "mobile" | null>(() => {
  const pi = profile.value?.personal_info;
  if (!pi) return null;
  if (pi.primary_phone_type === "mobile" && resolvedMobilePhone.value) return "mobile";
  if (pi.primary_phone_type === "office" && resolvedOfficePhone.value) return "office";
  if (resolvedMobilePhone.value && !resolvedOfficePhone.value) return "mobile";
  if (resolvedOfficePhone.value) return "office";
  return null;
});

const formattedAddress = computed(() => {
  const pi = profile.value?.personal_info;
  if (!pi) return "";
  const cityProv = [pi.city, pi.province].filter(Boolean).join(", ");
  return [pi.address, cityProv, pi.postal_code].filter(Boolean).join(" · ");
});

const syncPhoneFormFromProfile = () => {
  phoneForm.value = {
    office_phone: resolvedOfficePhone.value,
    mobile_phone: resolvedMobilePhone.value,
    primary_phone_type: resolvedPrimaryType.value ?? "office",
  };
};

const loadProfile = async () => {
  profileLoading.value = true;
  try {
    profile.value = await iamApi.getMe();
    syncPhoneFormFromProfile();
  } catch (err) {
    console.error("Failed to load profile", err);
    toast.add({
      severity: "error",
      summary: "Load failed",
      detail: "Could not load your profile.",
      life: 4000,
    });
  } finally {
    profileLoading.value = false;
  }
};

const startEditPhones = () => {
  syncPhoneFormFromProfile();
  editingPhones.value = true;
};

const cancelEditPhones = () => {
  syncPhoneFormFromProfile();
  editingPhones.value = false;
};

const onPhoneInputChange = () => {
  const hasOffice = !!phoneForm.value.office_phone.trim();
  const hasMobile = !!phoneForm.value.mobile_phone.trim();
  if (phoneForm.value.primary_phone_type === "mobile" && !hasMobile && hasOffice) {
    phoneForm.value.primary_phone_type = "office";
  } else if (phoneForm.value.primary_phone_type === "office" && !hasOffice && hasMobile) {
    phoneForm.value.primary_phone_type = "mobile";
  }
};

const savePhones = async () => {
  const office = phoneForm.value.office_phone.trim();
  const mobile = phoneForm.value.mobile_phone.trim();
  let primaryType: "office" | "mobile" | null = null;
  if (office || mobile) {
    if (phoneForm.value.primary_phone_type === "mobile" && mobile) {
      primaryType = "mobile";
    } else if (office) {
      primaryType = "office";
    } else {
      primaryType = "mobile";
    }
  }

  savingPhones.value = true;
  try {
    profile.value = await iamApi.updateMe({
      office_phone: office || null,
      mobile_phone: mobile || null,
      primary_phone_type: primaryType,
    });
    syncPhoneFormFromProfile();
    editingPhones.value = false;
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: "Your phone numbers have been updated.",
      life: 3000,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: e.response?.data?.error ?? e.message ?? "Could not update phone numbers.",
      life: 5000,
    });
  } finally {
    savingPhones.value = false;
  }
};

// ─── Security tab: Password & Active Sessions ─────────────────────────────────

const showCurrentPw = ref(false);
const showNewPw = ref(false);
const showConfirmPw = ref(false);
const currentPassword = ref("");
const newPassword = ref("");
const confirmPassword = ref("");
const securityLoading = ref(false);

const pwChecks = computed(() => [
  { label: "Minimum 12 characters long", met: newPassword.value.length >= 12 },
  {
    label: "At least one uppercase letter and one lowercase letter",
    met: /[A-Z]/.test(newPassword.value) && /[a-z]/.test(newPassword.value),
  },
  { label: "At least one number", met: /[0-9]/.test(newPassword.value) },
]);

const pwMatch = computed(
  () => !confirmPassword.value || newPassword.value === confirmPassword.value,
);
const pwValid = computed(
  () =>
    !!currentPassword.value &&
    pwChecks.value.every((c) => c.met) &&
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
    const res = await iamApi.changeMyPassword({
      current_password: currentPassword.value,
      new_password: newPassword.value,
      confirm_password: confirmPassword.value,
    });
    toast.add({
      severity: "success",
      summary: "Password changed",
      detail: res.message || "Your password has been updated successfully.",
      life: 5000,
    });
    resetSecurityForm();
    await loadMySessions();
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

const mySessions = ref<UserSession[]>([]);
const sessionsLoading = ref(false);
const revokingOthers = ref(false);
const revokingSessionId = ref<number | null>(null);

const otherSessionsCount = computed(() => mySessions.value.filter((s) => !s.is_current).length);

const loadMySessions = async () => {
  sessionsLoading.value = true;
  try {
    mySessions.value = await iamApi.getMySessions();
  } catch {
    mySessions.value = [];
  } finally {
    sessionsLoading.value = false;
  }
};

const revokeOtherSessions = async () => {
  revokingOthers.value = true;
  try {
    const res = await iamApi.revokeMyOtherSessions();
    toast.add({
      severity: "success",
      summary: "Sessions Signed Out",
      detail: res.message,
      life: 3500,
    });
    await loadMySessions();
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e.response?.data?.error ?? e.message ?? "Could not sign out other sessions.",
      life: 4500,
    });
  } finally {
    revokingOthers.value = false;
  }
};

const revokeSingleSession = async (sessionId: number) => {
  revokingSessionId.value = sessionId;
  try {
    await iamApi.revokeMySession(sessionId);
    toast.add({
      severity: "success",
      summary: "Session Revoked",
      detail: "That session has been signed out.",
      life: 3000,
    });
    await loadMySessions();
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e.response?.data?.error ?? e.message ?? "Could not revoke session.",
      life: 4500,
    });
  } finally {
    revokingSessionId.value = null;
  }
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

const bufferStatus = ref<BufferIntegrationStatus>({
  configured: false,
  connected: false,
  organization_name: null,
  connected_at: null,
  publish_now_enabled: false,
  channels: [],
  channel_error: null,
});
const bufferLoading = ref(false);
const bufferSaving = ref(false);
const bufferDisconnecting = ref(false);
const bufferApiKeyInput = ref("");

const geminiStatus = ref<GeminiIntegrationStatus>({
  configured: false,
  connected: false,
  source: "none",
  connected_at: null,
  text_model: "gemini-3.8-flash",
  image_model: "gemini-nano-banana-2.1",
});
const geminiLoading = ref(false);
const geminiSaving = ref(false);
const geminiDisconnecting = ref(false);
const geminiApiKeyInput = ref("");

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
    copilotStatus.value = {
      ...copilotStatus.value,
      connected: false,
      username: null,
      connected_at: null,
    };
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

const handleOAuthRedirect = () => {
  const tab = route.query.tab as string | undefined;
  if (tab === "integrations" || tab === "security" || tab === "profile") {
    activeTab.value = tab;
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
      account_already_linked:
        "That GitHub account is already connected to another InsureManager user.",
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

const loadBufferStatus = async () => {
  bufferLoading.value = true;
  try {
    const { data } = await socialIntegrationsApi.getBufferStatus(true);
    bufferStatus.value = data;
  } catch {
    // non-fatal
  } finally {
    bufferLoading.value = false;
  }
};

const connectBuffer = async () => {
  const key = bufferApiKeyInput.value.trim();
  if (!key) return;
  bufferSaving.value = true;
  try {
    const { data } = await socialIntegrationsApi.connectBuffer(key);
    bufferStatus.value = data;
    bufferApiKeyInput.value = "";
    toast.add({
      severity: "success",
      summary: "Buffer connected",
      detail: `Found ${data.channels.length} Facebook/Instagram channel${data.channels.length === 1 ? "" : "s"}.`,
      life: 4000,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Buffer connection failed",
      detail: e.response?.data?.error ?? e.message ?? "Could not validate Buffer API key.",
      life: 5000,
    });
  } finally {
    bufferSaving.value = false;
  }
};

const disconnectBuffer = async () => {
  bufferDisconnecting.value = true;
  try {
    await socialIntegrationsApi.disconnectBuffer();
    bufferStatus.value = {
      ...bufferStatus.value,
      connected: false,
      organization_name: null,
      connected_at: null,
      channels: [],
      channel_error: null,
    };
    toast.add({
      severity: "success",
      summary: "Buffer disconnected",
      detail: "Your encrypted Buffer API key has been removed.",
      life: 3000,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Disconnect failed",
      detail: e.response?.data?.error ?? e.message ?? "Could not disconnect Buffer.",
      life: 5000,
    });
  } finally {
    bufferDisconnecting.value = false;
  }
};

const loadGeminiStatus = async () => {
  geminiLoading.value = true;
  try {
    const { data } = await socialIntegrationsApi.getGeminiStatus();
    geminiStatus.value = data;
  } catch {
    // non-fatal
  } finally {
    geminiLoading.value = false;
  }
};

const connectGemini = async () => {
  const key = geminiApiKeyInput.value.trim();
  if (!key) return;
  geminiSaving.value = true;
  try {
    const { data } = await socialIntegrationsApi.connectGemini(key);
    geminiStatus.value = data;
    geminiApiKeyInput.value = "";
    toast.add({
      severity: "success",
      summary: "Google Gemini connected",
      detail: "Your Gemini API key is saved and ready for Social Content generation.",
      life: 4000,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Gemini connection failed",
      detail: e.response?.data?.error ?? e.message ?? "Could not validate Gemini API key.",
      life: 5000,
    });
  } finally {
    geminiSaving.value = false;
  }
};

const disconnectGemini = async () => {
  geminiDisconnecting.value = true;
  try {
    await socialIntegrationsApi.disconnectGemini();
    await loadGeminiStatus();
    toast.add({
      severity: "success",
      summary: "Google Gemini disconnected",
      detail: "Your personal Gemini API key has been removed.",
      life: 3000,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Disconnect failed",
      detail: e.response?.data?.error ?? e.message ?? "Could not disconnect Google Gemini.",
      life: 5000,
    });
  } finally {
    geminiDisconnecting.value = false;
  }
};

onMounted(() => {
  loadProfile();
  loadMySessions();
  loadGoogleStatus();
  loadSignInStatus();
  loadCopilotStatus();
  loadBufferStatus();
  loadGeminiStatus();
  handleOAuthRedirect();
});
</script>

<template>
  <div class="space-y-4">
    <!-- Page Header -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">My Profile</h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          View your brokerage profile, manage your phone numbers, security, and connected accounts
        </p>
      </div>
      <Button
        v-if="authStore.isAdmin && profile?.id"
        label="Edit Full User in Admin"
        icon="pi pi-sliders-h"
        severity="secondary"
        outlined
        size="small"
        @click="router.push(`/admin/users/${profile.id}/edit`)"
      />
    </header>

    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="profile">
          <i class="pi pi-user mr-2" />
          Profile
        </Tab>
        <Tab value="security">
          <i class="pi pi-lock mr-2" />
          Security
        </Tab>
        <Tab value="integrations">
          <i class="pi pi-share-alt mr-2" />
          Integrations
        </Tab>
      </TabList>

      <TabPanels>
        <!-- ── Profile Tab ─────────────────────────────────────────────────── -->
        <TabPanel value="profile">
          <div class="space-y-4 pt-2">
            <div v-if="profileLoading" class="space-y-4">
              <Skeleton height="110px" border-radius="2px" />
              <Skeleton height="160px" border-radius="2px" />
              <Skeleton height="240px" border-radius="2px" />
            </div>

            <template v-else-if="profile">
              <!-- Identity Summary Panel -->
              <section class="im-panel p-4">
                <div class="flex flex-wrap items-center justify-between gap-4">
                  <div class="flex items-center gap-3.5">
                    <div
                      class="flex h-12 w-12 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50 text-base font-bold text-surface-700"
                    >
                      {{ avatarInitials }}
                    </div>
                    <div>
                      <div class="flex flex-wrap items-center gap-2">
                        <h3 class="m-0 text-lg font-semibold tracking-tight text-surface-900">
                          {{ displayName }}
                        </h3>
                        <Tag
                          :value="profile.active ? 'Active' : 'Inactive'"
                          :severity="profile.active ? 'success' : 'danger'"
                        />
                        <Tag
                          v-if="profile.is_admin"
                          value="Administrator"
                          severity="info"
                          icon="pi pi-shield"
                        />
                      </div>
                      <p class="m-0 mt-1 text-sm text-surface-600">
                        {{ profile.email }}
                        <span v-if="profile.username" class="text-surface-400">
                          · @{{ profile.username }}
                        </span>
                      </p>
                      <p class="m-0 mt-0.5 text-xs text-surface-500">
                        {{ profile.brokerage_name || "No brokerage assigned" }}
                        <span v-if="profile.branch_name"> · {{ profile.branch_name }}</span>
                        <span v-if="profile.department"> · {{ profile.department }}</span>
                      </p>
                    </div>
                  </div>

                  <div class="flex items-center gap-2 text-xs text-surface-500">
                    <i class="pi pi-lock text-surface-400" />
                    <span>Identity managed by administrator</span>
                  </div>
                </div>
              </section>

              <!-- Phone Numbers Panel (Self-Service, Locked by Default) -->
              <section class="im-panel overflow-hidden">
                <div class="im-panel-header">
                  <div class="flex items-center gap-2">
                    <i class="pi pi-phone text-xs text-surface-500" />
                    <h3
                      class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Phone Numbers
                    </h3>
                    <Tag value="Self-Service" severity="secondary" />
                  </div>
                  <div v-if="!editingPhones">
                    <Button
                      label="Edit Phone Numbers"
                      icon="pi pi-pencil"
                      severity="secondary"
                      outlined
                      size="small"
                      @click="startEditPhones"
                    />
                  </div>
                  <div v-else class="flex items-center gap-2">
                    <Button
                      label="Cancel"
                      severity="secondary"
                      outlined
                      size="small"
                      :disabled="savingPhones"
                      @click="cancelEditPhones"
                    />
                    <Button
                      label="Save"
                      icon="pi pi-check"
                      size="small"
                      :loading="savingPhones"
                      @click="savePhones"
                    />
                  </div>
                </div>

                <div class="p-4">
                  <!-- Read-Only Locked Display -->
                  <template v-if="!editingPhones">
                    <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
                      <div class="rounded-[2px] border border-surface-200 bg-surface-50 p-3.5">
                        <div class="mb-1 flex items-center justify-between gap-2">
                          <span
                            class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                          >
                            Office Phone
                          </span>
                          <Tag
                            v-if="resolvedPrimaryType === 'office' && resolvedOfficePhone"
                            value="Primary"
                            severity="success"
                          />
                        </div>
                        <p class="m-0 text-sm font-medium tabular-nums text-surface-900">
                          {{ resolvedOfficePhone || "Not set" }}
                        </p>
                      </div>

                      <div class="rounded-[2px] border border-surface-200 bg-surface-50 p-3.5">
                        <div class="mb-1 flex items-center justify-between gap-2">
                          <span
                            class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                          >
                            Mobile / Cell Phone
                          </span>
                          <Tag
                            v-if="resolvedPrimaryType === 'mobile' && resolvedMobilePhone"
                            value="Primary"
                            severity="success"
                          />
                        </div>
                        <p class="m-0 text-sm font-medium tabular-nums text-surface-900">
                          {{ resolvedMobilePhone || "Not set" }}
                        </p>
                      </div>
                    </div>
                    <p class="m-0 mt-3 text-xs text-surface-500">
                      Your primary phone number is used as your default broker contact number.
                    </p>
                  </template>

                  <!-- Unlocked Edit Mode -->
                  <template v-else>
                    <div class="mb-4 grid grid-cols-1 gap-4 md:grid-cols-2">
                      <div>
                        <label
                          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          Office Phone
                        </label>
                        <InputText
                          v-model="phoneForm.office_phone"
                          placeholder="e.g. (416) 555-0100"
                          size="small"
                          class="w-full tabular-nums"
                          @input="onPhoneInputChange"
                        />
                      </div>
                      <div>
                        <label
                          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          Mobile / Cell Phone
                        </label>
                        <InputText
                          v-model="phoneForm.mobile_phone"
                          placeholder="e.g. (416) 555-0199"
                          size="small"
                          class="w-full tabular-nums"
                          @input="onPhoneInputChange"
                        />
                      </div>
                    </div>

                    <div
                      v-if="phoneForm.office_phone.trim() || phoneForm.mobile_phone.trim()"
                      class="mb-2"
                    >
                      <label
                        class="mb-1.5 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Primary Contact Phone
                      </label>
                      <SelectButton
                        v-model="phoneForm.primary_phone_type"
                        :options="primaryPhoneOptions"
                        option-label="label"
                        option-value="value"
                        option-disabled="disabled"
                        size="small"
                        :allow-empty="false"
                      />
                    </div>
                  </template>
                </div>
              </section>

              <!-- Admin-Managed Read-Only Details Grid -->
              <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <!-- Organization & Licensing -->
                <section class="im-panel overflow-hidden">
                  <div class="im-panel-header">
                    <h3
                      class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Organization &amp; Licensing
                    </h3>
                    <Tag value="Admin-Managed" severity="secondary" icon="pi pi-lock" />
                  </div>

                  <div class="p-4">
                    <dl class="m-0 grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
                      <div>
                        <dt
                          class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          Brokerage
                        </dt>
                        <dd class="m-0 mt-0.5 font-medium text-surface-900">
                          {{ profile.brokerage_name || "—" }}
                        </dd>
                      </div>
                      <div>
                        <dt
                          class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          Primary Branch
                        </dt>
                        <dd class="m-0 mt-0.5 font-medium text-surface-900">
                          {{ profile.branch_name || "—" }}
                        </dd>
                      </div>
                      <div>
                        <dt
                          class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          User Level
                        </dt>
                        <dd class="m-0 mt-0.5 font-medium text-surface-900">
                          {{ userLevelLabel }}
                        </dd>
                      </div>
                      <div>
                        <dt
                          class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          Department
                        </dt>
                        <dd class="m-0 mt-0.5 font-medium text-surface-900">
                          {{ profile.department || "—" }}
                        </dd>
                      </div>
                      <div>
                        <dt
                          class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          Employment Type
                        </dt>
                        <dd class="m-0 mt-0.5 font-medium text-surface-900">
                          {{ employmentTypeLabel }}
                        </dd>
                      </div>
                      <div>
                        <dt
                          class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          Employee #
                        </dt>
                        <dd class="m-0 mt-0.5 font-medium tabular-nums text-surface-900">
                          {{ profile.employee_number || "—" }}
                        </dd>
                      </div>
                      <div>
                        <dt
                          class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          Hire Date
                        </dt>
                        <dd class="m-0 mt-0.5 font-medium tabular-nums text-surface-900">
                          {{ profile.hire_date ? fmtDate(profile.hire_date) : "—" }}
                        </dd>
                      </div>
                    </dl>

                    <Divider class="my-4" />

                    <dl class="m-0 grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
                      <div>
                        <dt
                          class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          License Number
                        </dt>
                        <dd class="m-0 mt-0.5 font-medium tabular-nums text-surface-900">
                          {{ profile.license_number || "—" }}
                        </dd>
                      </div>
                      <div>
                        <dt
                          class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          Province
                        </dt>
                        <dd class="m-0 mt-0.5 font-medium text-surface-900">
                          {{ profile.license_province || "—" }}
                        </dd>
                      </div>
                      <div class="col-span-2">
                        <dt
                          class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          License Expiry
                        </dt>
                        <dd
                          class="m-0 mt-0.5 flex items-center gap-2 font-medium tabular-nums text-surface-900"
                        >
                          <span>{{
                            profile.license_expiry ? fmtDate(profile.license_expiry) : "—"
                          }}</span>
                          <Tag
                            v-if="licenseStatus"
                            :value="licenseStatus.label"
                            :severity="licenseStatus.severity"
                          />
                        </dd>
                      </div>
                    </dl>

                    <template v-if="profile.personal_info?.business_name || formattedAddress">
                      <Divider class="my-4" />
                      <dl class="m-0 space-y-2 text-sm">
                        <div v-if="profile.personal_info?.business_name">
                          <dt
                            class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                          >
                            Business / Producer Name
                          </dt>
                          <dd class="m-0 mt-0.5 font-medium text-surface-900">
                            {{ profile.personal_info.business_name }}
                          </dd>
                        </div>
                        <div v-if="formattedAddress">
                          <dt
                            class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                          >
                            Address
                          </dt>
                          <dd class="m-0 mt-0.5 font-medium text-surface-900">
                            {{ formattedAddress }}
                          </dd>
                        </div>
                      </dl>
                    </template>
                  </div>
                </section>

                <!-- Access & Permissions -->
                <section class="im-panel overflow-hidden">
                  <div class="im-panel-header">
                    <h3
                      class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Access &amp; Permissions
                    </h3>
                    <Tag value="Admin-Managed" severity="secondary" icon="pi pi-lock" />
                  </div>

                  <div class="p-4">
                    <div class="space-y-4 text-sm">
                      <div>
                        <p
                          class="m-0 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          Effective Client Scope
                        </p>
                        <Tag
                          :value="profile.effective_access.scope_label"
                          :severity="scopeSeverity"
                        />
                        <Message
                          v-for="warning in profile.effective_access.warnings"
                          :key="warning"
                          severity="warn"
                          :closable="false"
                          class="mt-2 text-xs"
                        >
                          {{ warning }}
                        </Message>
                      </div>

                      <div>
                        <p
                          class="m-0 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          Assigned Roles
                        </p>
                        <div class="flex flex-wrap gap-1.5">
                          <Tag
                            v-for="role in profile.roles"
                            :key="role.id"
                            :value="role.name"
                            severity="info"
                          />
                          <span v-if="!profile.roles?.length" class="text-surface-400">
                            No roles assigned
                          </span>
                        </div>
                      </div>

                      <div v-if="profile.accessible_branches?.length">
                        <p
                          class="m-0 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          Additional Accessible Branches
                        </p>
                        <div class="flex flex-wrap gap-1.5">
                          <Tag
                            v-for="branch in profile.accessible_branches"
                            :key="branch.id"
                            :value="branch.name"
                            severity="secondary"
                          />
                        </div>
                      </div>

                      <div>
                        <p
                          class="m-0 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          Effective Permissions
                        </p>
                        <p v-if="profile.is_admin" class="m-0 text-surface-700">
                          Full administrative permissions across all modules.
                        </p>
                        <div
                          v-else-if="profile.effective_access.permissions.length"
                          class="flex flex-wrap gap-1.5"
                        >
                          <Tag
                            v-for="perm in profile.effective_access.permissions"
                            :key="perm"
                            :value="perm"
                            severity="secondary"
                          />
                        </div>
                        <span v-else class="text-surface-400">Standard broker access</span>
                      </div>
                    </div>

                    <Divider class="my-4" />
                    <p class="m-0 text-xs text-surface-500">
                      Need to update your name, email, branch, license, or permissions? Contact your
                      administrator.
                    </p>
                  </div>
                </section>
              </div>
            </template>
          </div>
        </TabPanel>

        <!-- ── Security Tab ────────────────────────────────────────────────── -->
        <TabPanel value="security">
          <div class="space-y-4 pt-2">
            <section class="im-panel overflow-hidden">
              <div class="im-panel-header">
                <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  Change Password
                </h3>
              </div>
              <div class="p-4">
                <div class="mb-4 grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Current Password <span class="text-red-600">*</span>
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
                        size="small"
                        class="w-full"
                      />
                    </IconField>
                  </div>
                </div>

                <div class="mb-4 grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      New Password <span class="text-red-600">*</span>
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
                        size="small"
                        class="w-full"
                      />
                    </IconField>
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Confirm New Password <span class="text-red-600">*</span>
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
                        size="small"
                        :class="['w-full', !pwMatch ? 'p-invalid' : '']"
                      />
                    </IconField>
                    <p v-if="!pwMatch" class="m-0 mt-1 text-xs text-red-600">
                      Passwords do not match
                    </p>
                  </div>
                </div>

                <div class="rounded-[2px] border border-surface-200 bg-surface-50 p-3">
                  <p class="m-0 mb-2 text-xs font-semibold text-surface-900">
                    Password Requirements
                  </p>
                  <ul class="m-0 flex list-none flex-col gap-1.5 p-0">
                    <li
                      v-for="check in pwChecks"
                      :key="check.label"
                      class="flex items-center gap-2 text-xs"
                      :class="check.met ? 'text-emerald-700' : 'text-surface-600'"
                    >
                      <i
                        :class="
                          check.met
                            ? 'pi pi-check-circle text-emerald-600'
                            : 'pi pi-circle text-surface-300'
                        "
                        style="font-size: 0.75rem"
                      />
                      {{ check.label }}
                    </li>
                  </ul>
                  <p class="m-0 mt-2.5 text-xs text-surface-500">
                    Changing your password keeps this device signed in and signs out all other
                    devices.
                  </p>
                </div>
              </div>

              <div
                class="flex items-center gap-2 border-t border-surface-200 bg-surface-50 px-4 py-3"
              >
                <Button
                  label="Update Password"
                  icon="pi pi-key"
                  size="small"
                  :loading="securityLoading"
                  :disabled="!pwValid"
                  @click="savePassword"
                />
                <Button
                  label="Reset"
                  icon="pi pi-refresh"
                  severity="secondary"
                  outlined
                  size="small"
                  :disabled="securityLoading"
                  @click="resetSecurityForm"
                />
              </div>
            </section>

            <!-- Active Sessions Panel -->
            <section class="im-panel overflow-hidden">
              <div class="im-panel-header">
                <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  Active Sessions
                </h3>
                <div class="flex items-center gap-2">
                  <Button
                    icon="pi pi-refresh"
                    severity="secondary"
                    outlined
                    size="small"
                    :loading="sessionsLoading"
                    @click="loadMySessions"
                  />
                  <Button
                    label="Sign Out Other Devices"
                    icon="pi pi-sign-out"
                    severity="danger"
                    outlined
                    size="small"
                    :disabled="otherSessionsCount === 0"
                    :loading="revokingOthers"
                    @click="revokeOtherSessions"
                  />
                </div>
              </div>

              <DataTable
                :value="mySessions"
                :loading="sessionsLoading"
                size="small"
                striped-rows
                class="w-full"
              >
                <template #empty>
                  <div class="py-6 text-center text-sm text-surface-400">
                    No active refresh sessions found
                  </div>
                </template>
                <Column header="Session">
                  <template #body="{ data }">
                    <div class="flex items-center gap-2">
                      <span class="text-xs font-medium tabular-nums text-surface-700">{{
                        data.jti_prefix
                      }}</span>
                      <Tag v-if="data.is_current" value="Current Device" severity="success" />
                    </div>
                  </template>
                </Column>
                <Column header="Signed In">
                  <template #body="{ data }">
                    <span class="text-xs tabular-nums">{{ fmtDateTime(data.issued_at) }}</span>
                  </template>
                </Column>
                <Column header="Expires">
                  <template #body="{ data }">
                    <span class="text-xs tabular-nums">{{ fmtDateTime(data.expires_at) }}</span>
                  </template>
                </Column>
                <Column header="" class="w-28 text-right">
                  <template #body="{ data }">
                    <Button
                      v-if="!data.is_current"
                      label="Revoke"
                      severity="danger"
                      text
                      size="small"
                      :loading="revokingSessionId === data.id"
                      @click="revokeSingleSession(data.id)"
                    />
                  </template>
                </Column>
              </DataTable>
            </section>
          </div>
        </TabPanel>

        <!-- ── Integrations Tab ────────────────────────────────────────── -->
        <TabPanel value="integrations">
          <div class="space-y-4 pt-2">
            <!-- Google Calendar & Contacts -->
            <section class="im-panel overflow-hidden">
              <div class="im-panel-header">
                <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  Connected Accounts
                </h3>
              </div>
              <div class="p-4">
                <div class="flex flex-wrap items-center justify-between gap-4">
                  <div class="flex items-center gap-3.5">
                    <div
                      class="flex h-9 w-9 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50"
                    >
                      <svg viewBox="0 0 24 24" class="h-5 w-5" xmlns="http://www.w3.org/2000/svg">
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
                      <p class="m-0 text-sm font-semibold text-surface-900">Google</p>
                      <p class="m-0 mt-0.5 text-xs text-surface-500">
                        Calendar sync &amp; Contacts import
                      </p>
                      <div v-if="googleLoading" class="mt-1">
                        <Skeleton width="140px" height="14px" border-radius="2px" />
                      </div>
                      <div
                        v-else-if="googleStatus.connected"
                        class="mt-1 flex items-center gap-1.5"
                      >
                        <i class="pi pi-check-circle text-emerald-600" style="font-size: 0.75rem" />
                        <span class="text-xs text-emerald-700">
                          Connected{{ googleStatus.email ? ` as ${googleStatus.email}` : "" }}
                        </span>
                      </div>
                      <div v-else class="mt-1 flex items-center gap-1.5">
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
                      size="small"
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

                <Divider class="my-3" />

                <p class="m-0 text-xs text-surface-500">
                  Connecting your Google account grants access to Google Calendar (read &amp; write)
                  and Contacts (read-only) for this application only. You can disconnect at any
                  time.
                </p>
              </div>
            </section>

            <!-- Sign In With Google -->
            <section class="im-panel overflow-hidden">
              <div class="im-panel-header">
                <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  Sign In With Google
                </h3>
              </div>
              <div class="p-4">
                <div class="flex flex-wrap items-center justify-between gap-4">
                  <div class="flex items-center gap-3.5">
                    <div
                      class="flex h-9 w-9 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50"
                    >
                      <i class="pi pi-google text-base text-surface-700" />
                    </div>
                    <div>
                      <p class="m-0 text-sm font-semibold text-surface-900">
                        Password-less sign-in
                      </p>
                      <p class="m-0 mt-0.5 text-xs text-surface-500">
                        Use your Google account to sign in instead of a password
                      </p>
                      <div v-if="signInLoading" class="mt-1">
                        <Skeleton width="140px" height="14px" border-radius="2px" />
                      </div>
                      <div
                        v-else-if="signInStatus.linked"
                        class="mt-1 flex items-center gap-1.5"
                      >
                        <i class="pi pi-check-circle text-emerald-600" style="font-size: 0.75rem" />
                        <span class="text-xs text-emerald-700">
                          Linked{{ signInStatus.email ? ` to ${signInStatus.email}` : "" }}
                        </span>
                      </div>
                      <div v-else class="mt-1 flex items-center gap-1.5">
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
                      size="small"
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

                <p class="m-0 mt-3 text-xs text-surface-500">
                  You must already be signed in with your password to link a Google account. Once
                  linked, you can use either your password or Google to sign in.
                </p>
              </div>
            </section>

            <!-- Buffer Social Publishing -->
            <section class="im-panel overflow-hidden">
              <div class="im-panel-header">
                <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  Buffer Social Publishing
                </h3>
              </div>
              <div class="p-4">
                <div class="flex flex-wrap items-start justify-between gap-4">
                  <div class="flex items-start gap-3.5">
                    <div
                      class="flex h-9 w-9 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50"
                    >
                      <i class="pi pi-send text-base text-surface-700" />
                    </div>
                    <div>
                      <p class="m-0 text-sm font-semibold text-surface-900">Buffer API key</p>
                      <p class="m-0 mt-0.5 text-xs text-surface-500">
                        Send Facebook and Instagram drafts from Social Content into your Buffer
                        drafts, queue, or schedule.
                      </p>
                      <div v-if="bufferLoading" class="mt-1.5">
                        <Skeleton width="180px" height="14px" border-radius="2px" />
                      </div>
                      <div
                        v-else-if="bufferStatus.connected"
                        class="mt-1.5 flex flex-col gap-1.5"
                      >
                        <div class="flex items-center gap-1.5">
                          <i class="pi pi-check-circle text-emerald-600" style="font-size: 0.75rem" />
                          <span class="text-xs text-emerald-700">
                            Connected{{
                              bufferStatus.organization_name
                                ? ` to ${bufferStatus.organization_name}`
                                : ""
                            }}
                          </span>
                        </div>
                        <div v-if="bufferStatus.channels.length" class="flex flex-wrap gap-1.5">
                          <Tag
                            v-for="ch in bufferStatus.channels"
                            :key="ch.id"
                            :value="`${ch.service === 'instagram' ? 'Instagram' : 'Facebook'}: ${ch.name}`"
                            severity="info"
                          />
                        </div>
                        <span
                          v-else-if="bufferStatus.channel_error"
                          class="text-xs text-amber-700"
                        >
                          {{ bufferStatus.channel_error }}
                        </span>
                        <span v-else class="text-xs text-surface-500">
                          No Facebook or Instagram channels found in this Buffer account yet.
                        </span>
                      </div>
                      <div v-else class="mt-1.5 flex items-center gap-1.5">
                        <i class="pi pi-times-circle text-surface-400" style="font-size: 0.75rem" />
                        <span class="text-xs text-surface-500">
                          {{
                            bufferStatus.configured
                              ? "Not connected"
                              : "Encryption key not configured by administrator"
                          }}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div v-if="bufferStatus.connected" class="flex items-center gap-2">
                    <Button
                      label="Refresh"
                      icon="pi pi-refresh"
                      severity="secondary"
                      outlined
                      size="small"
                      :loading="bufferLoading"
                      @click="loadBufferStatus"
                    />
                    <Button
                      label="Disconnect"
                      icon="pi pi-times"
                      severity="danger"
                      outlined
                      size="small"
                      :loading="bufferDisconnecting"
                      @click="disconnectBuffer"
                    />
                  </div>
                </div>

                <div
                  v-if="bufferStatus.configured"
                  class="mt-3 flex flex-wrap items-end gap-2 border-t border-surface-100 pt-3"
                >
                  <div class="min-w-64 flex-1">
                    <label
                      for="buffer-api-key-input"
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      {{ bufferStatus.connected ? "Replace Buffer API key" : "Buffer API key" }}
                    </label>
                    <InputText
                      id="buffer-api-key-input"
                      v-model="bufferApiKeyInput"
                      type="password"
                      autocomplete="off"
                      size="small"
                      class="w-full"
                      placeholder="Paste your key from publish.buffer.com/settings/api"
                    />
                  </div>
                  <Button
                    :label="bufferStatus.connected ? 'Update Key' : 'Connect Buffer'"
                    icon="pi pi-link"
                    size="small"
                    :loading="bufferSaving"
                    :disabled="bufferApiKeyInput.trim().length < 8"
                    @click="connectBuffer"
                  />
                </div>

                <p class="m-0 mt-3 text-xs text-surface-500">
                  Generate a personal key at
                  <a
                    href="https://publish.buffer.com/settings/api"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="text-surface-700 underline hover:text-surface-900"
                  >
                    publish.buffer.com/settings/api </a
                  >. Your key is encrypted at rest and never shown again. Immediate publishing
                  (Publish Now) is disabled for safety while testing.
                </p>
              </div>
            </section>

            <!-- Google Gemini -->
            <section class="im-panel overflow-hidden">
              <div class="im-panel-header">
                <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  Google Gemini (Social Content AI)
                </h3>
              </div>
              <div class="p-4">
                <div class="flex flex-wrap items-start justify-between gap-4">
                  <div class="flex items-start gap-3.5">
                    <div
                      class="flex h-9 w-9 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50"
                    >
                      <i class="pi pi-sparkles text-base text-surface-700" />
                    </div>
                    <div>
                      <p class="m-0 text-sm font-semibold text-surface-900">Google Gemini API</p>
                      <p class="m-0 mt-0.5 text-xs text-surface-500">
                        Generates editable campaign captions ({{ geminiStatus.text_model }}) and
                        artwork previews ({{ geminiStatus.image_model }}) in Social Content.
                      </p>
                      <div v-if="geminiLoading" class="mt-1.5">
                        <Skeleton width="180px" height="14px" border-radius="2px" />
                      </div>
                      <div
                        v-else-if="geminiStatus.connected"
                        class="mt-1.5 flex items-center gap-1.5"
                      >
                        <i class="pi pi-check-circle text-emerald-600" style="font-size: 0.75rem" />
                        <span class="text-xs text-emerald-700">
                          {{
                            geminiStatus.source === "user"
                              ? "Connected with your personal API key"
                              : "Active via server-configured Gemini API key"
                          }}
                        </span>
                      </div>
                      <div v-else class="mt-1.5 flex items-center gap-1.5">
                        <i class="pi pi-times-circle text-surface-400" style="font-size: 0.75rem" />
                        <span class="text-xs text-surface-500">
                          {{
                            geminiStatus.configured
                              ? "Not connected"
                              : "Encryption key not configured by administrator"
                          }}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div v-if="geminiStatus.source === 'user'" class="flex items-center gap-2">
                    <Button
                      label="Disconnect"
                      icon="pi pi-times"
                      severity="danger"
                      outlined
                      size="small"
                      :loading="geminiDisconnecting"
                      @click="disconnectGemini"
                    />
                  </div>
                </div>

                <div
                  v-if="geminiStatus.configured"
                  class="mt-3 flex flex-wrap items-end gap-2 border-t border-surface-100 pt-3"
                >
                  <div class="min-w-64 flex-1">
                    <label
                      for="gemini-api-key-input"
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      {{
                        geminiStatus.source === "user"
                          ? "Replace Gemini API key"
                          : "Personal Gemini API key"
                      }}
                    </label>
                    <InputText
                      id="gemini-api-key-input"
                      v-model="geminiApiKeyInput"
                      type="password"
                      autocomplete="off"
                      size="small"
                      class="w-full"
                      placeholder="Paste your key from aistudio.google.com/apikey"
                    />
                  </div>
                  <Button
                    :label="geminiStatus.source === 'user' ? 'Update Key' : 'Connect Gemini'"
                    icon="pi pi-link"
                    size="small"
                    :loading="geminiSaving"
                    :disabled="geminiApiKeyInput.trim().length < 10"
                    @click="connectGemini"
                  />
                </div>

                <p class="m-0 mt-3 text-xs text-surface-500">
                  Create an API key in
                  <a
                    href="https://aistudio.google.com/apikey"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="text-surface-700 underline hover:text-surface-900"
                  >
                    Google AI Studio </a
                  >. Your key is encrypted at rest. Generated drafts and images are never saved or
                  published automatically.
                </p>
              </div>
            </section>

            <!-- GitHub Copilot -->
            <section class="im-panel overflow-hidden">
              <div class="im-panel-header">
                <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  GitHub Copilot
                </h3>
              </div>
              <div class="p-4">
                <div class="flex flex-wrap items-center justify-between gap-4">
                  <div class="flex items-center gap-3.5">
                    <div
                      class="flex h-9 w-9 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50"
                    >
                      <i class="pi pi-github text-base text-surface-700" />
                    </div>
                    <div>
                      <p class="m-0 text-sm font-semibold text-surface-900">GitHub account</p>
                      <p class="m-0 mt-0.5 text-xs text-surface-500">
                        Connect the GitHub account that has your Copilot subscription.
                      </p>
                      <div v-if="copilotLoading" class="mt-1">
                        <Skeleton width="140px" height="14px" border-radius="2px" />
                      </div>
                      <div
                        v-else-if="copilotStatus.connected"
                        class="mt-1 flex items-center gap-1.5"
                      >
                        <i class="pi pi-check-circle text-emerald-600" style="font-size: 0.75rem" />
                        <span class="text-xs text-emerald-700">
                          Connected as {{ copilotStatus.username }}
                        </span>
                      </div>
                      <div v-else class="mt-1 flex items-center gap-1.5">
                        <i class="pi pi-times-circle text-surface-400" style="font-size: 0.75rem" />
                        <span class="text-xs text-surface-500">
                          {{
                            copilotStatus.configured
                              ? "Not connected"
                              : "Not configured by administrator"
                          }}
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
                    size="small"
                    :loading="copilotConnecting"
                    @click="connectCopilot"
                  />
                </div>

                <p class="m-0 mt-3 text-xs text-surface-500">
                  Copilot usage is billed to your GitHub plan. Generated posts stay editable until
                  you save them; nothing is published automatically. Disconnecting removes the
                  encrypted credentials from InsureManager.
                </p>
              </div>
            </section>
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";

import Button from "primevue/button";
import Card from "primevue/card";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import Toast from "primevue/toast";
import ToggleSwitch from "primevue/toggleswitch";

import {
  systemSettingsApi,
  type SystemOperationalStatus,
  type SystemSetting,
} from "@/services/systemSettingsApi";

const router = useRouter();
const toast = useToast();

const loading = ref(true);
const settings = ref<SystemSetting[]>([]);
const status = ref<SystemOperationalStatus | null>(null);

const selectedTimezone = ref("America/Toronto");
const savingTimezone = ref(false);
const savingTestReset = ref(false);

const timezoneOptions = [
  { label: "Newfoundland — America/St_Johns", value: "America/St_Johns" },
  { label: "Atlantic — America/Halifax", value: "America/Halifax" },
  { label: "Eastern — America/Toronto", value: "America/Toronto" },
  { label: "Central — America/Winnipeg", value: "America/Winnipeg" },
  { label: "Central (No DST) — America/Regina", value: "America/Regina" },
  { label: "Mountain — America/Edmonton", value: "America/Edmonton" },
  { label: "Pacific — America/Vancouver", value: "America/Vancouver" },
  { label: "UTC", value: "UTC" },
];

const byKey = computed(() => {
  const map = new Map<string, SystemSetting>();
  for (const s of settings.value) map.set(s.key, s);
  return map;
});

const timezoneSetting = computed(() => byKey.value.get("system.timezone") ?? null);
const testResetSetting = computed(() => byKey.value.get("testing.account_reset_enabled") ?? null);

const testResetEnabled = computed(() => Boolean(testResetSetting.value?.value));

const timezoneDirty = computed(
  () => !!timezoneSetting.value && String(timezoneSetting.value.value ?? "") !== selectedTimezone.value,
);

const timezonePreview = computed(() => {
  try {
    return new Date().toLocaleString("en-CA", {
      timeZone: selectedTimezone.value,
      dateStyle: "medium",
      timeStyle: "short",
    });
  } catch {
    return "Invalid timezone";
  }
});

const extractError = (err: unknown, fallback: string): string => {
  const e = err as { response?: { data?: { error?: string; message?: string } }; message?: string };
  return e?.response?.data?.error || e?.response?.data?.message || e?.message || fallback;
};

const load = async () => {
  loading.value = true;
  try {
    const [systemSettings, opStatus] = await Promise.all([
      systemSettingsApi.getCategory("system"),
      systemSettingsApi.getStatus(),
    ]);
    settings.value = systemSettings;
    status.value = opStatus;
    selectedTimezone.value = String(
      systemSettings.find((s) => s.key === "system.timezone")?.value ?? opStatus.timezone ?? "America/Toronto",
    );
  } catch {
    toast.add({
      severity: "error",
      summary: "Load failed",
      detail: "Could not load system settings.",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
};

const saveTimezone = async () => {
  if (!timezoneSetting.value) return;
  savingTimezone.value = true;
  try {
    const updated = await systemSettingsApi.update(timezoneSetting.value.id, selectedTimezone.value);
    const idx = settings.value.findIndex((s) => s.id === updated.id);
    if (idx !== -1) settings.value[idx] = updated;
    if (status.value) status.value.timezone = String(updated.value ?? selectedTimezone.value);
    toast.add({
      severity: "success",
      summary: "Timezone Saved",
      detail: `Brokerage display timezone set to ${selectedTimezone.value}.`,
      life: 3000,
    });
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: extractError(err, "Could not update timezone."),
      life: 4500,
    });
  } finally {
    savingTimezone.value = false;
  }
};

const toggleTestReset = async (nextVal: boolean) => {
  if (!testResetSetting.value) return;
  savingTestReset.value = true;
  try {
    const updated = await systemSettingsApi.update(testResetSetting.value.id, nextVal);
    const idx = settings.value.findIndex((s) => s.id === updated.id);
    if (idx !== -1) settings.value[idx] = updated;
    toast.add({
      severity: nextVal ? "warn" : "success",
      summary: nextVal ? "Test Account Reset Enabled" : "Test Account Reset Disabled",
      detail: nextVal
        ? "Administrators can now mark and reset fake test accounts."
        : "Test account reset protection restored.",
      life: 3500,
    });
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Update failed",
      detail: extractError(err, "Could not update setting."),
      life: 4500,
    });
  } finally {
    savingTestReset.value = false;
  }
};

onMounted(load);
</script>

<template>
  <Toast />
  <div class="space-y-5">
    <!-- Header -->
    <div class="flex flex-wrap items-start justify-between gap-4">
      <div>
        <div class="flex items-center gap-2">
          <Button
            icon="pi pi-arrow-left"
            severity="secondary"
            text
            rounded
            size="small"
            @click="router.push('/admin')"
          />
          <h2 class="text-2xl font-bold text-surface-900 m-0">System Settings</h2>
        </div>
        <p class="text-sm text-surface-500 m-0 mt-1 ml-10">
          Application-wide defaults, safety controls, and runtime environment status
        </p>
      </div>
      <Button
        label="Document Settings"
        icon="pi pi-folder-open"
        severity="secondary"
        outlined
        size="small"
        @click="router.push('/admin/document-settings')"
      />
    </div>

    <div v-if="loading" class="space-y-4">
      <Skeleton height="150px" />
      <Skeleton height="150px" />
      <Skeleton height="200px" />
    </div>

    <template v-else>
      <!-- General Settings -->
      <Card class="!shadow-sm">
        <template #content>
          <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div>
              <h3 class="text-sm font-semibold text-surface-900 m-0">General</h3>
              <p class="text-xs text-surface-500 m-0 mt-0.5">
                Brokerage-wide display timezone used across all users and generated documents
              </p>
            </div>
            <Button
              label="Save Timezone"
              icon="pi pi-check"
              size="small"
              :disabled="!timezoneDirty"
              :loading="savingTimezone"
              @click="saveTimezone"
            />
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 gap-4 items-end">
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >
                Display Timezone
              </label>
              <Select
                v-model="selectedTimezone"
                :options="timezoneOptions"
                option-label="label"
                option-value="value"
                filter
                class="w-full"
              />
            </div>
            <div class="p-3 rounded-lg border border-surface-200 bg-surface-50/70">
              <span class="text-xs text-surface-500 uppercase tracking-wider block">
                Current Time Preview
              </span>
              <span class="text-sm font-semibold text-surface-900">{{ timezonePreview }}</span>
            </div>
          </div>
        </template>
      </Card>

      <!-- Testing & Safety -->
      <Card v-if="testResetSetting" class="!shadow-sm">
        <template #content>
          <div class="flex flex-wrap items-start justify-between gap-4">
            <div class="flex-1 min-w-[240px]">
              <div class="flex items-center gap-2 mb-1">
                <i class="pi pi-exclamation-triangle text-amber-600 text-sm" />
                <h3 class="text-sm font-semibold text-surface-900 m-0">
                  Allow Test Account Reset
                </h3>
                <Tag
                  :value="testResetEnabled ? 'Enabled' : 'Disabled'"
                  :severity="testResetEnabled ? 'danger' : 'secondary'"
                />
              </div>
              <p class="text-xs text-surface-600 m-0">
                Allows administrators to mark fake test accounts and permanently wipe them via the
                <strong>Reset test account</strong> action inside an Account's header menu (<code
                  class="text-[11px]"
                  >...</code
                >). Keep disabled outside testing.
              </p>
            </div>
            <ToggleSwitch
              :model-value="testResetEnabled"
              :disabled="savingTestReset"
              @update:model-value="toggleTestReset"
            />
          </div>

          <Message v-if="testResetEnabled" severity="warn" :closable="false" class="mt-3 text-xs">
            Test account deletion is currently enabled. Remember to switch this back off after
            finishing QA cleanup.
          </Message>
        </template>
      </Card>

      <!-- System & Integration Status (Read-Only) -->
      <Card v-if="status" class="!shadow-sm">
        <template #content>
          <div class="flex items-center justify-between gap-2 mb-4">
            <div>
              <h3 class="text-sm font-semibold text-surface-900 m-0">
                System &amp; Integration Status
              </h3>
              <p class="text-xs text-surface-500 m-0 mt-0.5">
                Read-only operational overview of hardcoded security limits and connected services
              </p>
            </div>
            <Tag :value="status.environment" severity="secondary" />
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
            <div class="p-3.5 rounded-lg border border-surface-200 bg-surface-50/50 space-y-2">
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
                Authentication &amp; Token Policy
              </p>
              <div class="flex flex-wrap gap-1.5">
                <Tag
                  v-for="provider in status.auth_providers"
                  :key="provider.id"
                  :value="provider.name"
                  :severity="provider.enabled ? 'success' : 'secondary'"
                />
              </div>
              <p class="text-xs text-surface-600 m-0 pt-1">
                Access token: <strong>{{ status.token_policy.access_token_hours }}h</strong> ·
                Refresh rotation: <strong>{{ status.token_policy.refresh_token_days }}d</strong> ·
                Password reset: <strong>{{ status.token_policy.password_reset_hours }}h</strong>
              </p>
            </div>

            <div class="p-3.5 rounded-lg border border-surface-200 bg-surface-50/50 space-y-2">
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
                External Integrations
              </p>
              <div class="flex flex-wrap gap-1.5">
                <Tag
                  :value="status.google_oauth_configured ? 'Google OAuth: Configured' : 'Google OAuth: Not Set'"
                  :severity="status.google_oauth_configured ? 'success' : 'secondary'"
                />
                <Tag
                  :value="
                    status.github_copilot_configured
                      ? 'GitHub Copilot: Configured'
                      : 'GitHub Copilot: Not Set'
                  "
                  :severity="status.github_copilot_configured ? 'success' : 'secondary'"
                />
                <Tag
                  :value="status.smtp_configured ? 'SMTP Email: Configured' : 'SMTP Email: Not Set'"
                  :severity="status.smtp_configured ? 'success' : 'warn'"
                />
                <Tag
                  :value="
                    !status.redis.configured
                      ? 'Redis: Not Set'
                      : status.redis.connected
                        ? `Redis: Connected${status.redis.latency_ms !== null && status.redis.latency_ms !== undefined ? ` (${status.redis.latency_ms} ms)` : ''}`
                        : 'Redis: Unavailable'
                  "
                  :severity="
                    !status.redis.configured
                      ? 'secondary'
                      : status.redis.connected
                        ? 'success'
                        : 'danger'
                  "
                />
              </div>
              <p
                v-if="status.redis.configured && status.redis.connected && status.redis.server_version"
                class="text-xs text-surface-600 m-0"
              >
                Redis server v{{ status.redis.server_version }}
              </p>
              <p
                v-else-if="status.redis.configured && !status.redis.connected && status.redis.error"
                class="text-xs text-red-600 m-0"
              >
                Redis error: {{ status.redis.error }}
              </p>
              <p class="text-xs text-surface-500 m-0 pt-1">
                Document upload limits and storage paths are managed under
                <button
                  type="button"
                  class="text-primary underline bg-transparent border-none p-0 cursor-pointer text-xs"
                  @click="router.push('/admin/document-settings')"
                >
                  Templates &amp; Documents → Document Settings</button
                >.
              </p>
            </div>
          </div>
        </template>
      </Card>
    </template>
  </div>
</template>

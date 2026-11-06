<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useToast } from "primevue/usetoast";
import { api } from "@/services/api";

import Button from "primevue/button";
import Card from "primevue/card";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import ToggleSwitch from "primevue/toggleswitch";
import Skeleton from "primevue/skeleton";
import Tab from "primevue/tab";
import TabList from "primevue/tablist";
import TabPanel from "primevue/tabpanel";
import TabPanels from "primevue/tabpanels";
import Tabs from "primevue/tabs";
import Tag from "primevue/tag";
import Message from "primevue/message";
import Toast from "primevue/toast";

import {
  systemSettingsApi,
  type SystemSetting,
  type SettingsByCategory,
} from "@/services/systemSettingsApi";

const toast = useToast();

// ─── State ────────────────────────────────────────────────────────────────────

const loading = ref(true);
const saving = ref<number | null>(null); // id of setting being saved
const clearing = ref(false);
const migratingDirs = ref(false);
const activeTab = ref("documents");

/** All settings grouped by category as returned by the API. */
const settingsByCategory = ref<SettingsByCategory>({});

/** Local edit buffer: id → stringified working value */
const editBuffer = ref<Record<number, string>>({});

/** Track which rows have unsaved changes */
const dirty = ref<Set<number>>(new Set());

// ─── Tab definitions ─────────────────────────────────────────────────────────

interface TabDef {
  key: string;
  label: string;
  icon: string;
  description: string;
}

const tabs: TabDef[] = [
  {
    key: "documents",
    label: "Documents",
    icon: "pi-folder-open",
    description: "File storage paths and upload limits",
  },
  {
    key: "pagination",
    label: "Pagination",
    icon: "pi-list",
    description: "Default and maximum page sizes across all list endpoints",
  },
  {
    key: "auth",
    label: "Auth",
    icon: "pi-lock",
    description: "Token lifetimes for login sessions and password resets",
  },
  {
    key: "renewals",
    label: "Renewals",
    icon: "pi-calendar",
    description: "Policy renewal reminder windows and grace periods",
  },
  {
    key: "commissions",
    label: "Commissions",
    icon: "pi-percentage",
    description: "Commission rate validation rules",
  },
  {
    key: "branding",
    label: "Branding",
    icon: "pi-id-card",
    description: "Brokerage identity used in documents and emails",
  },
  {
    key: "system",
    label: "System",
    icon: "pi-globe",
    description:
      "App-wide timezone, policy rewrite pilot switch and guarded fake-test-account reset",
  },
];

// ─── Computed helpers ─────────────────────────────────────────────────────────

/** Settings for the currently visible tab, with a stable order. */
const currentSettings = computed<SystemSetting[]>(() => {
  const raw = settingsByCategory.value[activeTab.value];
  if (!Array.isArray(raw)) return [];
  return [...raw].sort((a, b) => a.key.localeCompare(b.key));
});

/** Derive a human-readable label from the dotted key, e.g. "documents.max_upload_size_mb" → "Max Upload Size Mb" */
function labelFromKey(key: string): string {
  const suffix = key.split(".").slice(1).join(" ");
  return suffix.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

// ─── Edit buffer helpers ───────────────────────────────────────────────────────

function bufferValue(setting: SystemSetting): string {
  if (setting.id in editBuffer.value) return editBuffer.value[setting.id];
  return String(setting.value ?? "");
}

function onInput(setting: SystemSetting, raw: string) {
  editBuffer.value[setting.id] = raw;
  dirty.value = new Set(dirty.value).add(setting.id);
}

function onBoolChange(setting: SystemSetting, val: boolean) {
  editBuffer.value[setting.id] = val ? "true" : "false";
  dirty.value = new Set(dirty.value).add(setting.id);
}

function boolValue(setting: SystemSetting): boolean {
  const v = bufferValue(setting);
  return v === "true" || v === "1" || v === "yes";
}

function numericValue(setting: SystemSetting): number | null {
  const v = bufferValue(setting);
  const n = Number(v);
  return isNaN(n) ? null : n;
}

function onNumericChange(setting: SystemSetting, val: number | null) {
  editBuffer.value[setting.id] = val !== null ? String(val) : "";
  dirty.value = new Set(dirty.value).add(setting.id);
}

// ─── Data loading ─────────────────────────────────────────────────────────────

async function load() {
  loading.value = true;
  editBuffer.value = {};
  dirty.value = new Set();
  try {
    settingsByCategory.value = await systemSettingsApi.getAll();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load system settings",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
}

onMounted(load);

// ─── Save ─────────────────────────────────────────────────────────────────────

async function saveSetting(setting: SystemSetting) {
  const raw = editBuffer.value[setting.id] ?? String(setting.value ?? "");
  saving.value = setting.id;

  let payload: SystemSetting["value"];
  try {
    if (setting.value_type === "int") {
      payload = parseInt(raw, 10);
      if (isNaN(payload as number)) throw new Error("Not a valid integer");
    } else if (setting.value_type === "float") {
      payload = parseFloat(raw);
      if (isNaN(payload as number)) throw new Error("Not a valid number");
    } else if (setting.value_type === "bool") {
      payload = raw === "true" || raw === "1" || raw === "yes";
    } else {
      payload = raw;
    }

    const updated = await systemSettingsApi.update(setting.id, payload);

    // Update local cache
    const list = settingsByCategory.value[setting.category];
    if (list) {
      const idx = list.findIndex((s) => s.id === setting.id);
      if (idx !== -1) list[idx] = updated;
    }
    delete editBuffer.value[setting.id];
    const next = new Set(dirty.value);
    next.delete(setting.id);
    dirty.value = next;

    toast.add({
      severity: "success",
      summary: "Saved",
      detail: `${labelFromKey(setting.key)} updated`,
      life: 2500,
    });
  } catch (err: any) {
    const msg = err?.response?.data?.message ?? err?.message ?? "Save failed";
    toast.add({ severity: "error", summary: "Error", detail: msg, life: 5000 });
  } finally {
    saving.value = null;
  }
}

async function saveAll() {
  const toSave = currentSettings.value.filter((s) => dirty.value.has(s.id));
  for (const s of toSave) await saveSetting(s);
}

// ─── Cache clear ──────────────────────────────────────────────────────────────

async function clearCache() {
  clearing.value = true;
  try {
    await systemSettingsApi.clearCache();
    toast.add({
      severity: "success",
      summary: "Cache cleared",
      detail: "Server-side settings cache has been invalidated",
      life: 3000,
    });
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to clear cache", life: 4000 });
  } finally {
    clearing.value = false;
  }
}

async function migrateClientDirs(force = false) {
  migratingDirs.value = true;
  try {
    const { data } = await api.post("/system-settings/migrate-client-dirs", { force });
    const r = data.data;
    if (r.already_done && !force) {
      toast.add({
        severity: "info",
        summary: "Already done",
        detail: "Directory migration was already completed.",
        life: 4000,
      });
    } else {
      toast.add({
        severity: "success",
        summary: "Migration complete",
        detail: `Renamed ${r.renamed} director${r.renamed === 1 ? "y" : "ies"}, updated ${r.db_rows} DB record${r.db_rows === 1 ? "" : "s"}.`,
        life: 5000,
      });
    }
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Migration failed", life: 4000 });
  } finally {
    migratingDirs.value = false;
  }
}

// ─── Tab change resets unsaved dirty state warning ───────────────────────────
const unsavedOnCurrentTab = computed(() =>
  currentSettings.value.some((s) => dirty.value.has(s.id)),
);
</script>

<template>
  <Toast />

  <div class="space-y-5">
    <!-- ── Page header ──────────────────────────────────────────────────── -->
    <div class="flex items-start justify-between gap-4">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">System Settings</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Runtime configuration — changes take effect immediately after saving
        </p>
      </div>

      <div class="flex items-center gap-2 shrink-0">
        <Button
          label="Rename Client Dirs"
          icon="pi pi-folder"
          severity="secondary"
          size="small"
          :loading="migratingDirs"
          v-tooltip.left="
            'Rename client doc directories from {code}_{name} to {name}_{code} format'
          "
          @click="migrateClientDirs()"
        />
        <Button
          label="Clear Cache"
          icon="pi pi-refresh"
          severity="secondary"
          size="small"
          :loading="clearing"
          v-tooltip.left="
            'Invalidate the server-side settings cache so new values are picked up immediately'
          "
          @click="clearCache"
        />
        <Button
          v-if="unsavedOnCurrentTab"
          label="Save All"
          icon="pi pi-check"
          size="small"
          @click="saveAll"
        />
      </div>
    </div>

    <!-- ── Unsaved changes warning ──────────────────────────────────────── -->
    <Message v-if="unsavedOnCurrentTab" severity="warn" :closable="false">
      <div class="flex items-center gap-2 text-sm">
        <i class="pi pi-exclamation-triangle" />
        You have unsaved changes on this tab — click <strong>Save</strong> next to each field or
        <strong>Save All</strong> above.
      </div>
    </Message>

    <!-- ── Loading skeleton ─────────────────────────────────────────────── -->
    <div v-if="loading" class="space-y-3">
      <Skeleton height="40px" border-radius="8px" />
      <Card class="!shadow-sm">
        <template #content>
          <div class="space-y-4">
            <Skeleton v-for="n in 5" :key="n" height="52px" border-radius="6px" />
          </div>
        </template>
      </Card>
    </div>

    <!-- ── Tabs ─────────────────────────────────────────────────────────── -->
    <Tabs v-else v-model:value="activeTab">
      <TabList>
        <Tab v-for="tab in tabs" :key="tab.key" :value="tab.key">
          <i :class="['pi mr-2', tab.icon]" />
          {{ tab.label }}
        </Tab>
      </TabList>

      <TabPanels>
        <TabPanel v-for="tab in tabs" :key="tab.key" :value="tab.key">
          <div class="space-y-4 pt-2">
            <!-- Tab description -->
            <p class="text-sm text-surface-500 m-0">{{ tab.description }}</p>

            <!-- Empty state -->
            <div
              v-if="currentSettings.length === 0"
              class="flex flex-col items-center justify-center py-12 text-center"
            >
              <i class="pi pi-database text-3xl text-surface-300 mb-3" />
              <p class="text-sm text-surface-500 m-0">
                No settings found for this category.<br />
                Run
                <code class="text-xs bg-surface-100 px-1.5 py-0.5 rounded">flask db upgrade</code>
                to seed the default values.
              </p>
            </div>

            <!-- Settings table -->
            <Card v-else class="!shadow-sm">
              <template #content>
                <div class="divide-y divide-surface-100">
                  <div
                    v-for="setting in currentSettings"
                    :key="setting.id"
                    class="flex flex-wrap items-start gap-x-4 gap-y-2 py-4 first:pt-1 last:pb-1"
                  >
                    <!-- Left: label + description -->
                    <div class="flex-1 min-w-0 min-w-[180px]">
                      <div class="flex items-center gap-2 mb-0.5">
                        <span class="text-sm font-semibold text-surface-900">
                          {{ labelFromKey(setting.key) }}
                        </span>
                        <Tag
                          v-if="!setting.is_editable"
                          value="Read-only"
                          severity="secondary"
                          class="!text-[10px] !py-0"
                        />
                        <Tag
                          v-if="dirty.has(setting.id)"
                          value="Unsaved"
                          severity="warn"
                          class="!text-[10px] !py-0"
                        />
                      </div>
                      <p v-if="setting.description" class="text-xs text-surface-500 m-0">
                        {{ setting.description }}
                      </p>
                      <p class="text-xs text-surface-400 m-0 mt-0.5 font-mono">
                        {{ setting.key }}
                      </p>
                    </div>

                    <!-- Right: input + save button -->
                    <div class="flex items-center gap-2 min-w-0 max-w-full">
                      <!-- bool -->
                      <template v-if="setting.value_type === 'bool'">
                        <ToggleSwitch
                          :model-value="boolValue(setting)"
                          :disabled="!setting.is_editable"
                          @update:model-value="(v: boolean) => onBoolChange(setting, v)"
                        />
                      </template>

                      <!-- int / float -->
                      <template
                        v-else-if="setting.value_type === 'int' || setting.value_type === 'float'"
                      >
                        <InputNumber
                          :model-value="numericValue(setting)"
                          :disabled="!setting.is_editable"
                          :min-fraction-digits="setting.value_type === 'float' ? 0 : undefined"
                          :max-fraction-digits="setting.value_type === 'float' ? 4 : 0"
                          :use-grouping="false"
                          class="w-36 max-w-full"
                          input-class="text-right"
                          @update:model-value="(v: number | null) => onNumericChange(setting, v)"
                        />
                      </template>

                      <!-- string -->
                      <template v-else>
                        <InputText
                          :model-value="bufferValue(setting)"
                          :disabled="!setting.is_editable"
                          class="w-72 max-w-full min-w-0"
                          @update:model-value="(v: string | undefined) => onInput(setting, v ?? '')"
                        />
                      </template>

                      <!-- Save button (only shown for editable, dirty or to confirm) -->
                      <Button
                        v-if="setting.is_editable"
                        icon="pi pi-check"
                        text
                        rounded
                        size="small"
                        :loading="saving === setting.id"
                        :severity="dirty.has(setting.id) ? 'success' : 'secondary'"
                        v-tooltip.top="'Save this value'"
                        @click="saveSetting(setting)"
                      />
                      <div v-else class="w-8" />
                    </div>
                  </div>
                </div>
              </template>
            </Card>
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>
</template>

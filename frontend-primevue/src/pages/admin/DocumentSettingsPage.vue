<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";

import Button from "primevue/button";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import Toast from "primevue/toast";

import { getAllCategories, type DocumentCategory } from "@/services/documentCategoriesApi";
import { systemSettingsApi, type SystemSetting } from "@/services/systemSettingsApi";

const router = useRouter();
const toast = useToast();

const loading = ref(true);
const settings = ref<SystemSetting[]>([]);
const categories = ref<DocumentCategory[]>([]);

// Editable working values
const maxUploadSizeMb = ref<number>(10);
const liabilitySlipCategory = ref<string>("LIABILITY SLIP");
const savingGeneral = ref(false);

// Locked-by-default storage paths
const pathsUnlocked = ref(false);
const savingPaths = ref(false);
const pathDraft = ref({
  client_storage_path: "",
  template_storage_path: "",
  generated_output_path: "",
});

const byKey = computed(() => {
  const map = new Map<string, SystemSetting>();
  for (const s of settings.value) map.set(s.key, s);
  return map;
});

const maxUploadSetting = computed(() => byKey.value.get("documents.max_upload_size_mb") ?? null);
const liabilityCategorySetting = computed(
  () => byKey.value.get("liability_slip_category_name") ?? null,
);
const clientPathSetting = computed(() => byKey.value.get("documents.client_storage_path") ?? null);
const templatePathSetting = computed(
  () => byKey.value.get("documents.template_storage_path") ?? null,
);
const generatedPathSetting = computed(
  () => byKey.value.get("documents.generated_output_path") ?? null,
);

const categoryOptions = computed(() => {
  const names = new Set<string>(
    categories.value.filter((c) => c.is_active).map((c) => c.name),
  );
  if (liabilitySlipCategory.value) names.add(liabilitySlipCategory.value);
  return Array.from(names).sort((a, b) => a.localeCompare(b));
});

const syncDraftsFromLoaded = () => {
  maxUploadSizeMb.value = Number(maxUploadSetting.value?.value ?? 10);
  liabilitySlipCategory.value = String(liabilityCategorySetting.value?.value ?? "LIABILITY SLIP");
  pathDraft.value = {
    client_storage_path: String(clientPathSetting.value?.value ?? ""),
    template_storage_path: String(templatePathSetting.value?.value ?? ""),
    generated_output_path: String(generatedPathSetting.value?.value ?? ""),
  };
};

const load = async () => {
  loading.value = true;
  try {
    const [docSettings, docCategories] = await Promise.all([
      systemSettingsApi.getCategory("documents"),
      getAllCategories().catch(() => [] as DocumentCategory[]),
    ]);
    settings.value = docSettings;
    categories.value = docCategories;
    syncDraftsFromLoaded();
  } catch {
    toast.add({
      severity: "error",
      summary: "Load failed",
      detail: "Could not load document settings.",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
};

const extractError = (err: unknown, fallback: string): string => {
  const e = err as { response?: { data?: { error?: string; message?: string } }; message?: string };
  return e?.response?.data?.error || e?.response?.data?.message || e?.message || fallback;
};

const saveGeneralSettings = async () => {
  savingGeneral.value = true;
  try {
    const updates: Promise<SystemSetting>[] = [];
    if (maxUploadSetting.value) {
      updates.push(systemSettingsApi.update(maxUploadSetting.value.id, maxUploadSizeMb.value));
    }
    if (liabilityCategorySetting.value) {
      updates.push(
        systemSettingsApi.update(
          liabilityCategorySetting.value.id,
          liabilitySlipCategory.value.trim(),
        ),
      );
    }
    const results = await Promise.all(updates);
    for (const updated of results) {
      const idx = settings.value.findIndex((s) => s.id === updated.id);
      if (idx !== -1) settings.value[idx] = updated;
    }
    syncDraftsFromLoaded();
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: "Document upload and category settings updated.",
      life: 3000,
    });
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: extractError(err, "Failed to save document settings."),
      life: 5000,
    });
  } finally {
    savingGeneral.value = false;
  }
};

const cancelPathEdit = () => {
  syncDraftsFromLoaded();
  pathsUnlocked.value = false;
};

const saveStoragePaths = async () => {
  savingPaths.value = true;
  try {
    const pairs: Array<[SystemSetting | null, string]> = [
      [clientPathSetting.value, pathDraft.value.client_storage_path.trim()],
      [templatePathSetting.value, pathDraft.value.template_storage_path.trim()],
      [generatedPathSetting.value, pathDraft.value.generated_output_path.trim()],
    ];
    for (const [setting, val] of pairs) {
      if (!setting) continue;
      if (String(setting.value ?? "") === val) continue;
      const updated = await systemSettingsApi.update(setting.id, val);
      const idx = settings.value.findIndex((s) => s.id === updated.id);
      if (idx !== -1) settings.value[idx] = updated;
    }
    syncDraftsFromLoaded();
    pathsUnlocked.value = false;
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: "Document storage paths updated.",
      life: 3000,
    });
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: extractError(err, "Failed to update storage paths."),
      life: 5000,
    });
  } finally {
    savingPaths.value = false;
  }
};

onMounted(load);
</script>

<template>
  <Toast />
  <div class="space-y-4">
    <!-- Header -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex min-w-0 items-center gap-2.5">
        <Button
          icon="pi pi-arrow-left"
          severity="secondary"
          outlined
          size="small"
          aria-label="Back to admin"
          @click="router.push('/admin')"
        />
        <div class="min-w-0">
          <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
            Document Settings
          </h2>
          <p class="m-0 mt-0.5 text-sm text-surface-500">
            Upload limits, auto-generated document category mapping, and file storage directories
          </p>
        </div>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <Button
          label="Templates & Categories"
          icon="pi pi-folder"
          severity="secondary"
          outlined
          size="small"
          @click="router.push('/admin/document-templates')"
        />
        <Button
          label="Policy Templates"
          icon="pi pi-file-export"
          severity="secondary"
          outlined
          size="small"
          @click="router.push('/admin/policy-rewrite/document-templates')"
        />
      </div>
    </header>

    <div v-if="loading" class="space-y-4">
      <Skeleton height="180px" border-radius="2px" />
      <Skeleton height="220px" border-radius="2px" />
    </div>

    <template v-else>
      <!-- Upload Limits & Category Defaults -->
      <section class="im-panel overflow-hidden">
        <div class="im-panel-header">
          <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Upload Limits &amp; Category Mapping
          </h3>
          <Button
            label="Save Changes"
            icon="pi pi-check"
            size="small"
            :loading="savingGeneral"
            @click="saveGeneralSettings"
          />
        </div>

        <div class="space-y-4 p-4">
          <p class="m-0 text-xs text-surface-500">
            Runtime rules applied to uploaded documents, templates, and generated liability slips
          </p>

          <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label
                class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Max Upload Size (MB)
              </label>
              <InputNumber
                v-model="maxUploadSizeMb"
                :min="1"
                :max="100"
                suffix=" MB"
                show-buttons
                size="small"
                class="w-full"
              />
              <p class="m-0 mt-1.5 text-xs text-surface-500">
                Applies to client document uploads and .docx template uploads (1–100 MB).
              </p>
            </div>

            <div>
              <label
                class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Auto Liability Slip Category
              </label>
              <Select
                v-model="liabilitySlipCategory"
                :options="categoryOptions"
                editable
                size="small"
                placeholder="Select or enter category name"
                class="w-full"
              />
              <p class="m-0 mt-1.5 text-xs text-surface-500">
                Document category assigned automatically when generating Auto liability slips.
              </p>
            </div>
          </div>
        </div>
      </section>

      <!-- Storage Paths (Locked by Default) -->
      <section class="im-panel overflow-hidden">
        <div class="im-panel-header">
          <div class="flex items-center gap-2">
            <i class="pi pi-folder-open text-xs text-surface-500" />
            <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              File Storage Paths
            </h3>
            <Tag
              :value="pathsUnlocked ? 'Unlocked' : 'Locked'"
              :severity="pathsUnlocked ? 'warn' : 'secondary'"
              :icon="pathsUnlocked ? 'pi pi-lock-open' : 'pi pi-lock'"
            />
          </div>

          <Button
            v-if="!pathsUnlocked"
            label="Unlock Storage Paths"
            icon="pi pi-lock-open"
            severity="secondary"
            outlined
            size="small"
            @click="pathsUnlocked = true"
          />
          <div v-else class="flex items-center gap-2">
            <Button
              label="Cancel"
              severity="secondary"
              outlined
              size="small"
              :disabled="savingPaths"
              @click="cancelPathEdit"
            />
            <Button
              label="Save Paths"
              icon="pi pi-check"
              severity="warn"
              size="small"
              :loading="savingPaths"
              @click="saveStoragePaths"
            />
          </div>
        </div>

        <div class="space-y-4 p-4">
          <Message v-if="pathsUnlocked" severity="warn" :closable="false" class="text-xs">
            Changing storage paths in production without matching container volume mounts or moving
            existing files can break document downloads. Verify paths before saving.
          </Message>

          <div>
            <label
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Client Document Storage Path
            </label>
            <InputText
              v-model="pathDraft.client_storage_path"
              :disabled="!pathsUnlocked"
              size="small"
              class="w-full tabular-nums text-sm"
            />
            <p class="m-0 mt-1 text-xs text-surface-500">
              Root directory where client uploads and generated policy PDFs are stored.
            </p>
          </div>

          <div>
            <label
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Template Storage Path
            </label>
            <InputText
              v-model="pathDraft.template_storage_path"
              :disabled="!pathsUnlocked"
              size="small"
              class="w-full tabular-nums text-sm"
            />
            <p class="m-0 mt-1 text-xs text-surface-500">
              Root directory where uploaded .docx general and policy templates are stored.
            </p>
          </div>

          <div>
            <label
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Generated Output Fallback Path
            </label>
            <InputText
              v-model="pathDraft.generated_output_path"
              :disabled="!pathsUnlocked"
              size="small"
              class="w-full tabular-nums text-sm"
            />
            <p class="m-0 mt-1 text-xs text-surface-500">
              Output folder for template-generated documents that have no associated client.
            </p>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

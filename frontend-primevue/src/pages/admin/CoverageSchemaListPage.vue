<template>
  <div class="p-6">
    <!-- Header -->
    <div class="flex items-start justify-between mb-6">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Coverage Schemas</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Define dynamic coverage forms for policies
        </p>
      </div>
      <Button
        label="New Schema"
        icon="pi pi-plus"
        @click="router.push('/admin/coverage-schemas/new')"
      />
    </div>

    <!-- Loading -->
    <div v-if="loading" class="flex justify-center py-16">
      <ProgressSpinner style="width: 40px; height: 40px" />
    </div>

    <!-- Table -->
    <Card v-else>
      <template #content>
        <DataTable
          :value="schemas"
          :rows="25"
          paginator
          :rows-per-page-options="[25, 50, 100]"
          size="small"
          :global-filter-fields="['name', 'slug', 'description']"
          v-model:filters="filters"
        >
          <template #header>
            <div class="flex items-center justify-between">
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
                {{ schemas.length }} schema{{ schemas.length !== 1 ? "s" : "" }}
              </span>
              <IconField>
                <InputIcon class="pi pi-search" />
                <InputText
                  v-model="filters['global'].value"
                  placeholder="Search schemas…"
                  class="text-sm"
                />
              </IconField>
            </div>
          </template>

          <template #empty>
            <div class="py-10 text-center text-sm text-surface-400">
              No coverage schemas defined yet.
              <Button
                label="Create your first schema"
                text
                class="ml-2"
                @click="router.push('/admin/coverage-schemas/new')"
              />
            </div>
          </template>

          <!-- Sort / drag handle (sort order) -->
          <Column header="" style="width: 3rem">
            <template #body="{ data }: { data: CoverageSchemaRecord }">
              <span class="text-xs text-surface-300 font-semibold">{{ data.sort_order }}</span>
            </template>
          </Column>

          <!-- Icon + Name -->
          <Column header="Schema" field="name" sortable>
            <template #body="{ data }: { data: CoverageSchemaRecord }">
              <div class="flex items-center gap-2">
                <i v-if="data.icon" :class="['pi', data.icon, 'text-primary text-sm']" />
                <div>
                  <div class="text-sm font-semibold text-surface-900">{{ data.name }}</div>
                  <div class="text-xs text-surface-400">{{ data.slug }}</div>
                </div>
              </div>
            </template>
          </Column>

          <!-- Description -->
          <Column header="Description" field="description">
            <template #body="{ data }: { data: CoverageSchemaRecord }">
              <span class="text-sm text-surface-500">{{ data.description || "—" }}</span>
            </template>
          </Column>

          <!-- Sections count -->
          <Column header="Sections" style="width: 8rem">
            <template #body="{ data }: { data: CoverageSchemaRecord }">
              <span class="text-sm text-surface-700">{{ data.sections?.length ?? 0 }}</span>
            </template>
          </Column>

          <!-- Fields count -->
          <Column header="Fields" style="width: 7rem">
            <template #body="{ data }: { data: CoverageSchemaRecord }">
              <span class="text-sm text-surface-700">{{ totalFields(data) }}</span>
            </template>
          </Column>

          <!-- Status -->
          <Column header="Status" style="width: 8rem">
            <template #body="{ data }: { data: CoverageSchemaRecord }">
              <Tag
                :value="data.is_active ? 'Active' : 'Inactive'"
                :severity="data.is_active ? 'success' : 'secondary'"
              />
            </template>
          </Column>

          <!-- Actions -->
          <Column header="" style="width: 8rem">
            <template #body="{ data }: { data: CoverageSchemaRecord }">
              <div class="flex gap-1 justify-end">
                <Button
                  icon="pi pi-pencil"
                  text
                  rounded
                  size="small"
                  severity="secondary"
                  v-tooltip.top="'Edit'"
                  @click="router.push(`/admin/coverage-schemas/${data.id}`)"
                />
                <Button
                  :icon="data.is_active ? 'pi pi-eye-slash' : 'pi pi-eye'"
                  text
                  rounded
                  size="small"
                  :severity="data.is_active ? 'warn' : 'secondary'"
                  v-tooltip.top="data.is_active ? 'Deactivate' : 'Activate'"
                  @click="toggleActive(data)"
                />
                <Button
                  icon="pi pi-trash"
                  text
                  rounded
                  size="small"
                  severity="danger"
                  v-tooltip.top="'Delete'"
                  @click="confirmDelete(data)"
                />
              </div>
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>

    <!-- Delete confirm -->
    <ConfirmDialog />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import { FilterMatchMode } from "@primevue/core/api";
import {
  listCoverageSchemas,
  updateCoverageSchema,
  deleteCoverageSchema,
} from "@/services/coverageSchemaApi";
import type { CoverageSchemaRecord } from "@/services/coverageSchemaApi";

const router = useRouter();
const toast = useToast();
const confirm = useConfirm();

const loading = ref(true);
const schemas = ref<CoverageSchemaRecord[]>([]);

const filters = ref({
  global: { value: "", matchMode: FilterMatchMode.CONTAINS },
});

// ─── Load ─────────────────────────────────────────────────────────────────────

async function load() {
  loading.value = true;
  try {
    schemas.value = await listCoverageSchemas(false);
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load schemas",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
}

onMounted(load);

// ─── Helpers ──────────────────────────────────────────────────────────────────

function totalFields(schema: CoverageSchemaRecord): number {
  return (schema.sections ?? []).reduce((sum, s) => sum + (s.fields?.length ?? 0), 0);
}

// ─── Toggle active ────────────────────────────────────────────────────────────

async function toggleActive(schema: CoverageSchemaRecord) {
  try {
    await updateCoverageSchema(schema.id, { is_active: !schema.is_active });
    schema.is_active = !schema.is_active;
    toast.add({
      severity: schema.is_active ? "success" : "info",
      summary: schema.is_active ? "Activated" : "Deactivated",
      detail: schema.name,
      life: 2500,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to update schema",
      life: 4000,
    });
  }
}

// ─── Delete ───────────────────────────────────────────────────────────────────

function confirmDelete(schema: CoverageSchemaRecord) {
  confirm.require({
    message: `Delete "${schema.name}"? This cannot be undone.`,
    header: "Delete Schema",
    icon: "pi pi-trash",
    rejectProps: { label: "Cancel", severity: "secondary" },
    acceptProps: { label: "Delete", severity: "danger" },
    accept: async () => {
      try {
        await deleteCoverageSchema(schema.id);
        schemas.value = schemas.value.filter((s) => s.id !== schema.id);
        toast.add({
          severity: "success",
          summary: "Deleted",
          detail: `"${schema.name}" deleted`,
          life: 3000,
        });
      } catch {
        toast.add({
          severity: "error",
          summary: "Error",
          detail: "Failed to delete schema",
          life: 4000,
        });
      }
    },
  });
}
</script>

<template>
  <div class="p-6">
    <!-- Header -->
    <div class="flex items-start justify-between mb-6">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Coverage Schemas</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Define coverage types and their form fields for dynamic coverage pages
        </p>
      </div>
      <Button label="New Schema" icon="pi pi-plus" @click="router.push('/admin/coverage-schemas/new')" />
    </div>

    <!-- Table -->
    <DataTable :value="schemas" :loading="loading" size="small" row-hover striped-rows>
      <!-- Name -->
      <Column header="Name" field="name" sortable>
        <template #body="{ data }: { data: CoverageSchemaRecord }">
          <div class="flex items-center gap-2">
            <i v-if="data.icon" :class="['pi', data.icon, 'text-surface-400 text-sm']" />
            <RouterLink
              :to="`/admin/coverage-schemas/${data.id}`"
              class="text-sm font-semibold text-primary hover:underline"
            >
              {{ data.name }}
            </RouterLink>
          </div>
        </template>
      </Column>

      <!-- Slug -->
      <Column header="Slug" field="slug" sortable>
        <template #body="{ data }: { data: CoverageSchemaRecord }">
          <code class="text-xs bg-surface-100 px-2 py-0.5 rounded text-surface-700">{{ data.slug }}</code>
        </template>
      </Column>

      <!-- Sections / Fields -->
      <Column header="Sections / Fields">
        <template #body="{ data }: { data: CoverageSchemaRecord }">
          <span class="text-sm text-surface-700">
            {{ data.sections?.length ?? 0 }} sections,
            {{ data.sections?.reduce((acc, s) => acc + (s.fields?.length ?? 0), 0) ?? 0 }} fields
          </span>
        </template>
      </Column>

      <!-- Sort order -->
      <Column header="Order" field="sort_order" sortable style="width: 6rem">
        <template #body="{ data }: { data: CoverageSchemaRecord }">
          <span class="text-sm text-surface-700">{{ data.sort_order }}</span>
        </template>
      </Column>

      <!-- Status -->
      <Column header="Status" style="width: 7rem">
        <template #body="{ data }: { data: CoverageSchemaRecord }">
          <Tag
            :severity="data.is_active ? 'success' : 'secondary'"
            :value="data.is_active ? 'Active' : 'Inactive'"
          />
        </template>
      </Column>

      <!-- Actions -->
      <Column header="Actions" style="width: 8rem">
        <template #body="{ data }: { data: CoverageSchemaRecord }">
          <div class="flex gap-1">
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

      <template #empty>
        <div class="text-center py-10 text-sm text-surface-400">
          {{ loading ? 'Loading…' : 'No coverage schemas yet — create one to get started' }}
        </div>
      </template>
    </DataTable>

    <!-- Delete confirm dialog -->
    <ConfirmDialog />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import { useConfirm } from 'primevue/useconfirm'
import { listCoverageSchemas, deleteCoverageSchema } from '@/services/coverageSchemaApi'
import type { CoverageSchemaRecord } from '@/services/coverageSchemaApi'

const router = useRouter()
const toast = useToast()
const confirm = useConfirm()

const schemas = ref<CoverageSchemaRecord[]>([])
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    schemas.value = await listCoverageSchemas()
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to load coverage schemas', life: 4000 })
  } finally {
    loading.value = false
  }
}

function confirmDelete(schema: CoverageSchemaRecord) {
  confirm.require({
    message: `Delete "${schema.name}"? This cannot be undone if no policy coverages reference it.`,
    header: 'Delete Coverage Schema',
    icon: 'pi pi-trash',
    rejectProps: { label: 'Cancel', severity: 'secondary' },
    acceptProps: { label: 'Delete', severity: 'danger' },
    accept: () => doDelete(schema),
  })
}

async function doDelete(schema: CoverageSchemaRecord) {
  try {
    await deleteCoverageSchema(schema.id)
    toast.add({ severity: 'success', summary: 'Deleted', detail: `"${schema.name}" removed`, life: 3000 })
    await load()
  } catch (err: unknown) {
    const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error
      ?? 'Failed to delete schema'
    toast.add({ severity: 'error', summary: 'Error', detail: msg, life: 5000 })
  }
}

onMounted(load)
</script>

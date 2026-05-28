<template>
  <div>
    <!-- Loading -->
    <div v-if="loading" class="flex justify-center py-10">
      <ProgressSpinner style="width: 40px; height: 40px" />
    </div>

    <template v-else-if="schema">
      <!-- Optional insurance company selector -->
      <Card v-if="showInsurer" class="mb-4">
        <template #content>
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                Insurance Company
              </label>
              <AutoComplete
                v-model="selectedInsurer"
                :suggestions="insurerSuggestions"
                option-label="name"
                placeholder="Search insurer…"
                class="w-full"
                @complete="searchInsurers"
              />
            </div>
          </div>
        </template>
      </Card>

      <!-- Sections -->
      <div class="flex flex-col gap-3">
        <DynamicCoverageSection
          v-for="section in schema.sections"
          :key="section.key"
          :section="section"
          :section-data="getSectionData(section.key)"
          @update:section-data="onSectionUpdate(section.key, $event)"
        />
      </div>

      <!-- Save bar -->
      <div class="flex justify-end gap-2 mt-4">
        <Button label="Reset" severity="secondary" :disabled="saving" @click="reset" />
        <Button label="Save" icon="pi pi-check" :loading="saving" @click="save" />
      </div>
    </template>

    <div v-else class="text-sm text-surface-400 py-4">Coverage schema not found.</div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import {
  getCoverageSchema,
  getPolicyCoverage,
  upsertPolicyCoverage,
} from '@/services/coverageSchemaApi'
import type { CoverageSchemaRecord } from '@/services/coverageSchemaApi'
import DynamicCoverageSection from './DynamicCoverageSection.vue'
import { api } from '@/services/api'

// ─── Props ────────────────────────────────────────────────────────────────────

const props = withDefaults(
  defineProps<{
    policyId: number
    schemaSlug: string
    /** Show insurance company selector at the top */
    showInsurer?: boolean
  }>(),
  { showInsurer: false }
)

const emit = defineEmits<{
  saved: [formData: Record<string, unknown>]
}>()

const toast = useToast()

// ─── State ────────────────────────────────────────────────────────────────────

const loading = ref(true)
const saving = ref(false)
const schema = ref<CoverageSchemaRecord | null>(null)
/** Flat map: section_key → { field_key: value } */
const formData = reactive<Record<string, Record<string, unknown>>>({})
const originalJson = ref('')

const selectedInsurer = ref<{ id: number; name: string } | null>(null)
const insurerSuggestions = ref<Array<{ id: number; name: string }>>([])

// ─── Load ─────────────────────────────────────────────────────────────────────

async function load() {
  loading.value = true
  try {
    // Load schema definition
    const schemas = await getCoverageSchema(0) // placeholder — we need by slug
    void schemas // unused; real load via slug below
  } catch { /* handled below */ }

  try {
    // Resolve schema id by listing and finding slug (getCoverageSchema takes id)
    // We'll call the list endpoint with active_only=false then find by slug
    const listRes = await api.get('/coverage-schemas', { params: { active_only: 'false' } })
    const found = (listRes.data.data as CoverageSchemaRecord[]).find(s => s.slug === props.schemaSlug)
    if (!found) throw new Error('Schema not found')
    schema.value = found

    // Initialise formData keys from sections
    for (const sec of found.sections) {
      if (!formData[sec.key]) formData[sec.key] = {}
    }

    // Load existing saved data
    const existing = await getPolicyCoverage(props.policyId, props.schemaSlug)
    if (existing) {
      // form_data is stored flat: { "section_key.field_key": value }
      // or as nested: { section_key: { field_key: value } } — we store nested
      const saved = existing.form_data as Record<string, unknown>
      for (const sec of found.sections) {
        const secSaved = saved[sec.key]
        if (secSaved && typeof secSaved === 'object') {
          formData[sec.key] = { ...(secSaved as Record<string, unknown>) }
        }
      }
      // Insurance company
      if (existing.insurance_company_id) {
        selectedInsurer.value = { id: existing.insurance_company_id, name: '' }
      }
    }
    originalJson.value = JSON.stringify(formData)
  } catch (err: unknown) {
    const msg = (err as { message?: string })?.message ?? 'Failed to load coverage data'
    if (msg !== 'Schema not found') {
      toast.add({ severity: 'error', summary: 'Error', detail: msg, life: 5000 })
    }
  } finally {
    loading.value = false
  }
}

onMounted(load)

watch(() => [props.policyId, props.schemaSlug], load)

// ─── Section helpers ──────────────────────────────────────────────────────────

function getSectionData(sectionKey: string): Record<string, unknown> {
  return formData[sectionKey] ?? {}
}

function onSectionUpdate(sectionKey: string, data: Record<string, unknown>) {
  formData[sectionKey] = data
}

// ─── Insurer autocomplete ─────────────────────────────────────────────────────

async function searchInsurers(event: { query: string }) {
  try {
    const res = await api.get('/insurance-companies', { params: { search: event.query, per_page: 20 } })
    insurerSuggestions.value = (res.data.data ?? res.data).map(
      (c: { id: number; name: string }) => ({ id: c.id, name: c.name })
    )
  } catch {
    insurerSuggestions.value = []
  }
}

// ─── Save / Reset ─────────────────────────────────────────────────────────────

async function save() {
  saving.value = true
  try {
    // Build nested form_data: { section_key: { field_key: value } }
    const nested: Record<string, unknown> = {}
    for (const key of Object.keys(formData)) {
      nested[key] = { ...formData[key] }
    }
    await upsertPolicyCoverage(props.policyId, props.schemaSlug, {
      form_data: nested,
      insurance_company_id: selectedInsurer.value?.id ?? null,
    })
    originalJson.value = JSON.stringify(formData)
    toast.add({ severity: 'success', summary: 'Saved', detail: 'Coverage data saved', life: 3000 })
    emit('saved', nested)
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to save coverage data', life: 5000 })
  } finally {
    saving.value = false
  }
}

function reset() {
  const original = JSON.parse(originalJson.value) as Record<string, Record<string, unknown>>
  for (const key of Object.keys(formData)) {
    formData[key] = original[key] ?? {}
  }
}
</script>

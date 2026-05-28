<template>
  <div class="p-6 max-w-5xl">
    <!-- Header -->
    <div class="flex items-center gap-3 mb-6">
      <Button icon="pi pi-arrow-left" text rounded severity="secondary" @click="router.push('/admin/coverage-schemas')" />
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">
          {{ isNew ? 'New Coverage Schema' : form.name || 'Edit Schema' }}
        </h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          {{ isNew ? 'Define a new coverage type and its form fields' : `slug: ${form.slug}` }}
        </p>
      </div>
      <div class="ml-auto flex gap-2">
        <Button label="Cancel" severity="secondary" @click="router.push('/admin/coverage-schemas')" />
        <Button label="Save" icon="pi pi-check" :loading="saving" @click="save" />
      </div>
    </div>

    <!-- Metadata card -->
    <Card class="mb-4">
      <template #title><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Schema Details</span></template>
      <template #content>
        <div class="grid grid-cols-2 gap-4">
          <!-- Name -->
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
              Name <span class="text-red-500">*</span>
            </label>
            <InputText v-model="form.name" class="w-full" placeholder="e.g. Home Insurance" @input="autoSlug" />
          </div>
          <!-- Slug -->
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
              Slug <span class="text-red-500">*</span>
              <span class="text-xs text-surface-400 font-normal ml-1 normal-case tracking-normal">(URL key, must be unique)</span>
            </label>
            <InputText v-model="form.slug" class="w-full" placeholder="home_insurance" />
          </div>
          <!-- Description -->
          <div class="col-span-2">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Description</label>
            <Textarea v-model="form.description" rows="2" class="w-full" placeholder="Optional description…" />
          </div>
          <!-- Icon -->
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Icon</label>
            <Select
              v-model="form.icon"
              :options="iconOptions"
              option-label="label"
              option-value="value"
              show-clear
              placeholder="Choose icon…"
              class="w-full"
            >
              <template #option="{ option }">
                <div class="flex items-center gap-2">
                  <i :class="['pi', option.value, 'text-sm']" />
                  <span class="text-sm">{{ option.label }}</span>
                </div>
              </template>
              <template #value="{ value }">
                <div v-if="value" class="flex items-center gap-2">
                  <i :class="['pi', value, 'text-sm']" />
                  <span class="text-sm">{{ value }}</span>
                </div>
                <span v-else class="text-surface-400 text-sm">Choose icon…</span>
              </template>
            </Select>
          </div>
          <!-- Sort order + active -->
          <div class="flex gap-4 items-end">
            <div class="flex-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Sort Order</label>
              <InputNumber v-model="form.sort_order" class="w-full" :min="0" />
            </div>
            <div class="flex items-center gap-2 pb-2">
              <Checkbox v-model="form.is_active" :binary="true" input-id="is-active" />
              <label for="is-active" class="text-sm text-surface-700 cursor-pointer">Active</label>
            </div>
          </div>
        </div>
      </template>
    </Card>

    <!-- Sections -->
    <div class="flex items-center justify-between mb-3">
      <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider m-0">Sections</h3>
      <Button label="Add Section" icon="pi pi-plus" size="small" severity="secondary" @click="addSection" />
    </div>

    <div v-if="form.sections.length === 0" class="border border-dashed border-surface-200 rounded-lg p-8 text-center text-sm text-surface-400 mb-4">
      No sections yet. Click "Add Section" to define the form structure.
    </div>

    <div v-for="(section, si) in form.sections" :key="si" class="mb-3">
      <Card>
        <template #content>
          <!-- Section header row -->
          <div class="flex items-center gap-3 mb-3">
            <div class="flex gap-1 shrink-0">
              <Button icon="pi pi-angle-up" text rounded size="small" severity="secondary"
                :disabled="si === 0" @click="moveSection(si, -1)" />
              <Button icon="pi pi-angle-down" text rounded size="small" severity="secondary"
                :disabled="si === form.sections.length - 1" @click="moveSection(si, 1)" />
            </div>
            <div class="grid grid-cols-2 gap-3 flex-1">
              <div>
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Section Label</label>
                <InputText v-model="section.label" class="w-full" placeholder="e.g. Liability Limits"
                  @input="autoSectionKey(section)" />
              </div>
              <div>
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Section Key</label>
                <InputText v-model="section.key" class="w-full" placeholder="liability_limits" />
              </div>
            </div>
            <div class="flex items-center gap-2 shrink-0 mt-4">
              <Checkbox v-model="section.collapsible" :binary="true" :input-id="`coll-${si}`" />
              <label :for="`coll-${si}`" class="text-xs text-surface-500 cursor-pointer">Collapsible</label>
            </div>
            <Button icon="pi pi-trash" text rounded size="small" severity="danger"
              class="mt-4 shrink-0" v-tooltip.top="'Remove section'" @click="removeSection(si)" />
          </div>

          <!-- Fields table -->
          <DataTable :value="section.fields" size="small" class="text-xs" striped-rows>
            <Column header="Key" field="key" style="width: 14rem">
              <template #body="{ data }: { data: CoverageFieldDef }">
                <code class="text-xs text-surface-700">{{ data.key }}</code>
              </template>
            </Column>
            <Column header="Label" field="label">
              <template #body="{ data }: { data: CoverageFieldDef }">
                <span class="text-surface-700">{{ data.label }}</span>
              </template>
            </Column>
            <Column header="Type" field="type" style="width: 8rem">
              <template #body="{ data }: { data: CoverageFieldDef }">
                <Tag :value="data.type" severity="secondary" />
              </template>
            </Column>
            <Column header="Width" field="width" style="width: 7rem">
              <template #body="{ data }: { data: CoverageFieldDef }">
                <span class="text-surface-500">{{ data.width ?? 'full' }}</span>
              </template>
            </Column>
            <Column header="Cond." style="width: 5rem">
              <template #body="{ data }: { data: CoverageFieldDef }">
                <i v-if="data.show_if" class="pi pi-filter text-blue-400" v-tooltip.top="`show if ${data.show_if.field}`" />
                <span v-else class="text-surface-300">—</span>
              </template>
            </Column>
            <Column header="" style="width: 9rem">
              <template #body="{ index }: { index: number }">
                <div class="flex gap-1 justify-end">
                  <Button icon="pi pi-angle-up" text rounded size="small" severity="secondary"
                    :disabled="index === 0" @click="moveField(section, index, -1)" />
                  <Button icon="pi pi-angle-down" text rounded size="small" severity="secondary"
                    :disabled="index === section.fields.length - 1" @click="moveField(section, index, 1)" />
                  <Button icon="pi pi-pencil" text rounded size="small" severity="secondary"
                    @click="editField(si, index)" />
                  <Button icon="pi pi-trash" text rounded size="small" severity="danger"
                    @click="removeField(section, index)" />
                </div>
              </template>
            </Column>
            <template #empty>
              <div class="py-3 text-center text-surface-400">No fields — click Add Field</div>
            </template>
          </DataTable>

          <div class="mt-2 flex justify-end">
            <Button label="Add Field" icon="pi pi-plus" size="small" text @click="addField(si)" />
          </div>
        </template>
      </Card>
    </div>

    <!-- Field editor dialog -->
    <Dialog
      v-model:visible="fieldDialog.visible"
      :header="fieldDialog.isNew ? 'Add Field' : 'Edit Field'"
      modal
      :style="{ width: '520px' }"
      :draggable="false"
    >
      <div class="flex flex-col gap-4 mt-1">
        <div class="grid grid-cols-2 gap-3">
          <!-- Label -->
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Label *</label>
            <InputText v-model="fieldDialog.field.label" class="w-full" @input="autoFieldKey" />
          </div>
          <!-- Key -->
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Key *</label>
            <InputText v-model="fieldDialog.field.key" class="w-full" placeholder="my_field_key" />
          </div>
          <!-- Type -->
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Type *</label>
            <Select
              v-model="fieldDialog.field.type"
              :options="fieldTypeOptions"
              option-label="label"
              option-value="value"
              class="w-full"
            />
          </div>
          <!-- Width -->
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Width</label>
            <Select
              v-model="fieldDialog.field.width"
              :options="widthOptions"
              option-label="label"
              option-value="value"
              class="w-full"
            />
          </div>
          <!-- Placeholder -->
          <div class="col-span-2">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Placeholder</label>
            <InputText v-model="fieldDialog.field.placeholder" class="w-full" />
          </div>
          <!-- Options (select only) -->
          <div v-if="fieldDialog.field.type === 'select'" class="col-span-2">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
              Options <span class="font-normal text-surface-400 normal-case tracking-normal">(one per line)</span>
            </label>
            <Textarea
              :model-value="(fieldDialog.field.options ?? []).join('\n')"
              @update:model-value="(v: string) => fieldDialog.field.options = v.split('\n').map((s: string) => s.trim()).filter(Boolean)"
              rows="4"
              class="w-full"
            />
          </div>
          <!-- show_if -->
          <div class="col-span-2">
            <div class="flex items-center gap-2 mb-2">
              <Checkbox v-model="fieldDialog.showIfEnabled" :binary="true" input-id="show-if-toggle" />
              <label for="show-if-toggle" class="text-xs font-semibold text-surface-500 uppercase tracking-wider cursor-pointer">
                Conditional (show_if)
              </label>
            </div>
            <div v-if="fieldDialog.showIfEnabled" class="grid grid-cols-2 gap-3">
              <div>
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Field Key</label>
                <InputText v-model="fieldDialog.showIfField" class="w-full" placeholder="other_field_key" />
              </div>
              <div>
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Value</label>
                <InputText v-model="fieldDialog.showIfValue" class="w-full" placeholder="true / false / text" />
              </div>
            </div>
          </div>
          <!-- Required -->
          <div class="flex items-center gap-2">
            <Checkbox v-model="fieldDialog.field.required" :binary="true" input-id="field-required" />
            <label for="field-required" class="text-sm text-surface-700 cursor-pointer">Required</label>
          </div>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" @click="fieldDialog.visible = false" />
        <Button label="Apply" icon="pi pi-check" @click="applyFieldDialog" />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import {
  getCoverageSchema,
  createCoverageSchema,
  updateCoverageSchema,
} from '@/services/coverageSchemaApi'
import type { CoverageSchemaRecord, CoverageSectionDef, CoverageFieldDef, FieldType, FieldWidth } from '@/services/coverageSchemaApi'

const route = useRoute()
const router = useRouter()
const toast = useToast()

const isNew = computed(() => route.params.id === 'new')
const saving = ref(false)

// ─── Form state ───────────────────────────────────────────────────────────────

const form = reactive<{
  name: string
  slug: string
  description: string
  icon: string | null
  is_active: boolean
  sort_order: number
  sections: CoverageSectionDef[]
}>({
  name: '',
  slug: '',
  description: '',
  icon: null,
  is_active: true,
  sort_order: 0,
  sections: [],
})

// ─── Options ─────────────────────────────────────────────────────────────────

const iconOptions = [
  { label: 'Building', value: 'pi-building' },
  { label: 'Car', value: 'pi-car' },
  { label: 'Home', value: 'pi-home' },
  { label: 'Shield', value: 'pi-shield' },
  { label: 'Heart (Life)', value: 'pi-heart' },
  { label: 'Briefcase', value: 'pi-briefcase' },
  { label: 'Umbrella', value: 'pi-umbrella' },
  { label: 'Truck', value: 'pi-truck' },
  { label: 'Anchor', value: 'pi-anchor' },
  { label: 'Wrench', value: 'pi-wrench' },
]

const fieldTypeOptions: Array<{ label: string; value: FieldType }> = [
  { label: 'Text', value: 'text' },
  { label: 'Number', value: 'number' },
  { label: 'Currency', value: 'currency' },
  { label: 'Date', value: 'date' },
  { label: 'Checkbox', value: 'checkbox' },
  { label: 'Select (dropdown)', value: 'select' },
  { label: 'Textarea', value: 'textarea' },
]

const widthOptions: Array<{ label: string; value: FieldWidth }> = [
  { label: 'Full width', value: 'full' },
  { label: 'Half (1/2)', value: 'half' },
  { label: 'Third (1/3)', value: 'third' },
  { label: 'Quarter (1/4)', value: 'quarter' },
]

// ─── Load ─────────────────────────────────────────────────────────────────────

async function load() {
  if (isNew.value) return
  try {
    const schema = await getCoverageSchema(Number(route.params.id))
    form.name = schema.name
    form.slug = schema.slug
    form.description = schema.description ?? ''
    form.icon = schema.icon
    form.is_active = schema.is_active
    form.sort_order = schema.sort_order
    form.sections = JSON.parse(JSON.stringify(schema.sections ?? []))
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to load schema', life: 4000 })
    router.push('/admin/coverage-schemas')
  }
}

onMounted(load)

// ─── Auto-slug helpers ────────────────────────────────────────────────────────

function toKey(str: string): string {
  return str.toLowerCase().replace(/\s+/g, '_').replace(/[^a-z0-9_]/g, '')
}

let slugManuallyEdited = false
function autoSlug() {
  if (!slugManuallyEdited || !form.slug) {
    form.slug = toKey(form.name)
  }
}

function autoSectionKey(section: CoverageSectionDef) {
  if (!section.key) section.key = toKey(section.label)
}

// ─── Section management ───────────────────────────────────────────────────────

function addSection() {
  form.sections.push({ key: '', label: '', collapsible: false, fields: [] })
}

function removeSection(si: number) {
  form.sections.splice(si, 1)
}

function moveSection(si: number, dir: -1 | 1) {
  const target = si + dir
  if (target < 0 || target >= form.sections.length) return
  const tmp = form.sections[si]
  form.sections[si] = form.sections[target]
  form.sections[target] = tmp
}

// ─── Field management ─────────────────────────────────────────────────────────

function moveField(section: CoverageSectionDef, fi: number, dir: -1 | 1) {
  const target = fi + dir
  if (target < 0 || target >= section.fields.length) return
  const tmp = section.fields[fi]
  section.fields[fi] = section.fields[target]
  section.fields[target] = tmp
}

function removeField(section: CoverageSectionDef, fi: number) {
  section.fields.splice(fi, 1)
}

// ─── Field editor dialog ──────────────────────────────────────────────────────

const fieldDialog = reactive<{
  visible: boolean
  isNew: boolean
  sectionIdx: number
  fieldIdx: number
  field: Partial<CoverageFieldDef>
  showIfEnabled: boolean
  showIfField: string
  showIfValue: string
}>({
  visible: false,
  isNew: true,
  sectionIdx: 0,
  fieldIdx: 0,
  field: {},
  showIfEnabled: false,
  showIfField: '',
  showIfValue: '',
})

function addField(si: number) {
  fieldDialog.isNew = true
  fieldDialog.sectionIdx = si
  fieldDialog.fieldIdx = -1
  fieldDialog.field = { type: 'text', width: 'half', required: false }
  fieldDialog.showIfEnabled = false
  fieldDialog.showIfField = ''
  fieldDialog.showIfValue = ''
  fieldDialog.visible = true
}

function editField(si: number, fi: number) {
  const f = form.sections[si].fields[fi]
  fieldDialog.isNew = false
  fieldDialog.sectionIdx = si
  fieldDialog.fieldIdx = fi
  fieldDialog.field = JSON.parse(JSON.stringify(f))
  fieldDialog.showIfEnabled = !!f.show_if
  fieldDialog.showIfField = f.show_if?.field ?? ''
  fieldDialog.showIfValue = f.show_if?.value !== undefined ? String(f.show_if.value) : ''
  fieldDialog.visible = true
}

let fieldLabelManuallyEditedKey = false
function autoFieldKey() {
  if (!fieldLabelManuallyEditedKey || !fieldDialog.field.key) {
    fieldDialog.field.key = toKey(fieldDialog.field.label ?? '')
  }
}

function applyFieldDialog() {
  const f = fieldDialog.field
  if (!f.key || !f.label || !f.type) {
    toast.add({ severity: 'warn', summary: 'Validation', detail: 'Key, Label, and Type are required', life: 3000 })
    return
  }
  // Build show_if
  if (fieldDialog.showIfEnabled && fieldDialog.showIfField) {
    let val: unknown = fieldDialog.showIfValue
    if (val === 'true') val = true
    else if (val === 'false') val = false
    else if (!isNaN(Number(val)) && val !== '') val = Number(val)
    f.show_if = { field: fieldDialog.showIfField, value: val }
  } else {
    delete f.show_if
  }

  const field = f as CoverageFieldDef
  const section = form.sections[fieldDialog.sectionIdx]
  if (fieldDialog.isNew) {
    section.fields.push(field)
  } else {
    section.fields[fieldDialog.fieldIdx] = field
  }
  fieldDialog.visible = false
  fieldLabelManuallyEditedKey = false
}

// ─── Save ─────────────────────────────────────────────────────────────────────

async function save() {
  if (!form.name.trim() || !form.slug.trim()) {
    toast.add({ severity: 'warn', summary: 'Validation', detail: 'Name and Slug are required', life: 3000 })
    return
  }

  saving.value = true
  try {
    const payload: Partial<CoverageSchemaRecord> = {
      name: form.name.trim(),
      slug: form.slug.trim(),
      description: form.description || null,
      icon: form.icon,
      is_active: form.is_active,
      sort_order: form.sort_order,
      sections: form.sections,
    }

    if (isNew.value) {
      const created = await createCoverageSchema(payload)
      toast.add({ severity: 'success', summary: 'Created', detail: `"${created.name}" saved`, life: 3000 })
      router.replace(`/admin/coverage-schemas/${created.id}`)
    } else {
      await updateCoverageSchema(Number(route.params.id), payload)
      toast.add({ severity: 'success', summary: 'Saved', detail: 'Schema updated', life: 3000 })
    }
  } catch (err: unknown) {
    const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error
      ?? 'Failed to save schema'
    toast.add({ severity: 'error', summary: 'Error', detail: msg, life: 5000 })
  } finally {
    saving.value = false
  }
}
</script>

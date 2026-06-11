<template>
  <div class="p-6" :class="previewMode ? 'max-w-full' : 'max-w-5xl'">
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
        <Button
          :label="previewMode ? 'Close Preview' : 'Preview'"
          :icon="previewMode ? 'pi pi-times' : 'pi pi-eye'"
          :severity="previewMode ? 'secondary' : 'info'"
          outlined
          @click="previewMode = !previewMode"
        />
        <Button label="Cancel" severity="secondary" @click="router.push('/admin/coverage-schemas')" />
        <Button label="Save" icon="pi pi-check" :loading="saving" @click="save" />
      </div>
    </div>

    <!-- Split: builder left, preview right -->
    <div :class="previewMode ? 'grid grid-cols-2 gap-6 items-start' : ''">

      <!-- ── Builder panel ───────────────────────────────────────────────── -->
      <div>

        <!-- Metadata card -->
        <Card class="mb-4">
          <template #title><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Schema Details</span></template>
          <template #content>
            <div class="grid grid-cols-2 gap-4">
              <div>
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                  Name <span class="text-red-500">*</span>
                </label>
                <InputText v-model="form.name" class="w-full" placeholder="e.g. Home Insurance" @input="autoSlug" />
              </div>
              <div>
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                  Slug <span class="text-red-500">*</span>
                  <span class="text-xs text-surface-400 font-normal ml-1 normal-case tracking-normal">(URL key, must be unique)</span>
                </label>
                <InputText v-model="form.slug" class="w-full" placeholder="home_insurance" />
              </div>
              <div class="col-span-2">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Description</label>
                <Textarea v-model="form.description" rows="2" class="w-full" placeholder="Optional description…" />
              </div>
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

        <!-- Sections header -->
        <div class="flex items-center justify-between mb-3">
          <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider m-0">Sections</h3>
          <Button label="Add Section" icon="pi pi-plus" size="small" severity="secondary" @click="addSection" />
        </div>

        <div v-if="form.sections.length === 0"
          class="border border-dashed border-surface-200 rounded-lg p-8 text-center text-sm text-surface-400 mb-4">
          No sections yet. Click "Add Section" to define the form structure.
        </div>

        <!-- Draggable sections -->
        <VueDraggable
          v-model="form.sections"
          handle=".section-drag-handle"
          :animation="150"
          class="flex flex-col gap-3"
        >
          <div v-for="(section, si) in form.sections" :key="`sec-${si}`">
            <Card>
              <template #content>
                <!-- Section header -->
                <div class="flex items-center gap-3 mb-3">
                  <i class="pi pi-bars section-drag-handle text-surface-300 cursor-grab text-base shrink-0 mt-0.5" />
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

                <!-- Draggable fields -->
                <VueDraggable
                  v-model="section.fields"
                  handle=".field-drag-handle"
                  :animation="150"
                  class="flex flex-col gap-1"
                >
                  <template v-for="(field, fi) in section.fields" :key="`f-${si}-${fi}`">
                    <!-- Field row -->
                    <div
                      :class="[
                        'flex items-center gap-2 px-3 py-2 rounded border transition-colors',
                        expandedFieldKey === `${si}-${fi}`
                          ? 'border-primary/40 bg-primary/5'
                          : 'border-surface-200 bg-surface-50 hover:border-surface-300',
                      ]"
                    >
                      <i class="pi pi-bars field-drag-handle text-surface-300 cursor-grab text-xs shrink-0" />
                      <Tag
                        :value="fieldTypeLabel(field.type)"
                        :severity="fieldTypeSeverity(field.type)"
                        style="font-size: 0.65rem; padding: 2px 6px; line-height: 1.2"
                        class="shrink-0"
                      />
                      <div class="flex-1 min-w-0">
                        <span class="text-sm font-semibold text-surface-900">{{ field.label || '(unlabelled)' }}</span>
                        <span v-if="field.type !== 'heading' && field.type !== 'divider'" class="text-xs text-surface-400 ml-2">{{ field.key }}</span>
                        <i v-if="field.show_if" class="pi pi-filter text-blue-400 text-xs ml-1"
                          v-tooltip.top="`shown when ${field.show_if.field} = ${field.show_if.value}`" />
                      </div>
                      <span v-if="field.type !== 'heading' && field.type !== 'divider'"
                        class="text-xs text-surface-400 shrink-0">{{ field.width ?? 'full' }}</span>
                      <div class="flex gap-1 shrink-0">
                        <Button
                          :icon="expandedFieldKey === `${si}-${fi}` ? 'pi pi-chevron-up' : 'pi pi-pencil'"
                          text rounded size="small" severity="secondary"
                          v-tooltip.top="expandedFieldKey === `${si}-${fi}` ? 'Collapse' : 'Edit'"
                          @click="toggleFieldExpand(si, fi)"
                        />
                        <Button icon="pi pi-copy" text rounded size="small" severity="secondary"
                          v-tooltip.top="'Duplicate'" @click="duplicateField(si, fi)" />
                        <Button icon="pi pi-trash" text rounded size="small" severity="danger"
                          @click="removeField(section, fi)" />
                      </div>
                    </div>

                    <!-- Inline field editor (expands under the row) -->
                    <div
                      v-if="expandedFieldKey === `${si}-${fi}`"
                      class="border border-primary/20 rounded-lg bg-white px-4 py-4 mb-1"
                    >
                      <InlineFieldEditor
                        :section-idx="si"
                        :field-idx="fi"
                        :sections="form.sections"
                        @close="expandedFieldKey = null"
                      />
                    </div>
                  </template>
                </VueDraggable>

                <!-- Add field toolbar -->
                <div class="mt-3 pt-2 border-t border-surface-100 flex flex-wrap gap-1">
                  <span class="text-xs text-surface-400 self-center mr-1">Add:</span>
                  <Button v-for="ft in addFieldButtons" :key="ft.type"
                    :label="ft.label" :icon="ft.icon"
                    size="small" text severity="secondary"
                    class="!text-xs !py-1"
                    @click="addField(si, ft.type as FieldType)" />
                </div>
              </template>
            </Card>
          </div>
        </VueDraggable>

      </div><!-- end builder panel -->

      <!-- ── Live Preview panel ──────────────────────────────────────────── -->
      <div v-if="previewMode" class="sticky top-4">
        <Card>
          <template #title>
            <div class="flex items-center justify-between">
              <div class="flex items-center gap-2">
                <i class="pi pi-eye text-sm text-primary" />
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Form Preview</span>
                <span class="text-xs text-surface-400 font-normal ml-1 normal-case tracking-normal">live — interactions are not saved</span>
              </div>
              <Button label="Reset" icon="pi pi-refresh" text size="small" severity="secondary" @click="resetPreviewData" />
            </div>
          </template>
          <template #content>
            <div v-if="form.sections.length === 0" class="text-sm text-surface-400 py-4 text-center">
              Add sections and fields to see a preview.
            </div>
            <div v-else class="flex flex-col gap-3 max-h-[calc(100vh-160px)] overflow-y-auto pr-1">
              <DynamicCoverageSection
                v-for="section in form.sections"
                :key="section.key || section.label"
                :section="section"
                :section-data="previewData[section.key] ?? {}"
                @update:section-data="previewData[section.key] = $event"
              />
            </div>
          </template>
        </Card>
      </div>

    </div><!-- end split grid -->
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch, onMounted, defineComponent, resolveComponent, h } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import { VueDraggable } from 'vue-draggable-plus'
import DynamicCoverageSection from '@/components/coverage/DynamicCoverageSection.vue'
import {
  getCoverageSchema,
  createCoverageSchema,
  updateCoverageSchema,
} from '@/services/coverageSchemaApi'
import type {
  CoverageSchemaRecord,
  CoverageSectionDef,
  CoverageFieldDef,
  FieldType,
  FieldWidth,
} from '@/services/coverageSchemaApi'

const route = useRoute()
const router = useRouter()
const toast = useToast()

const isNew = computed(() => route.params.id === 'new')
const saving = ref(false)
const previewMode = ref(false)

// ─── Preview data (live interactive state, never persisted) ───────────────────

const previewData = reactive<Record<string, Record<string, unknown>>>({})

watch(
  () => form.sections.map(s => s.key),
  (keys) => {
    for (const key of keys) {
      if (key && !previewData[key]) previewData[key] = {}
    }
  },
  { deep: true },
)

function resetPreviewData() {
  for (const key of Object.keys(previewData)) {
    delete previewData[key]
  }
}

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

// ─── Inline field expansion ───────────────────────────────────────────────────

const expandedFieldKey = ref<string | null>(null)

function toggleFieldExpand(si: number, fi: number) {
  const key = `${si}-${fi}`
  expandedFieldKey.value = expandedFieldKey.value === key ? null : key
}

// ─── Add-field toolbar buttons ────────────────────────────────────────────────

const addFieldButtons = [
  { type: 'text',      label: 'Text',     icon: 'pi pi-pencil' },
  { type: 'number',    label: 'Number',   icon: 'pi pi-hashtag' },
  { type: 'currency',  label: 'Currency', icon: 'pi pi-dollar' },
  { type: 'date',      label: 'Date',     icon: 'pi pi-calendar' },
  { type: 'checkbox',  label: 'Checkbox', icon: 'pi pi-check-square' },
  { type: 'select',    label: 'Select',   icon: 'pi pi-list' },
  { type: 'radio',     label: 'Radio',    icon: 'pi pi-circle' },
  { type: 'textarea',  label: 'Textarea', icon: 'pi pi-align-left' },
  { type: 'heading',   label: 'Heading',  icon: 'pi pi-minus' },
  { type: 'divider',   label: 'Divider',  icon: 'pi pi-minus' },
]

// ─── Static option lists ──────────────────────────────────────────────────────

const iconOptions = [
  { label: 'Building',       value: 'pi-building' },
  { label: 'Car',            value: 'pi-car' },
  { label: 'Home',           value: 'pi-home' },
  { label: 'Shield',         value: 'pi-shield' },
  { label: 'Heart (Life)',   value: 'pi-heart' },
  { label: 'Briefcase',      value: 'pi-briefcase' },
  { label: 'Umbrella',       value: 'pi-umbrella' },
  { label: 'Truck',          value: 'pi-truck' },
  { label: 'Anchor',         value: 'pi-anchor' },
  { label: 'Wrench',         value: 'pi-wrench' },
]

// ─── Field type helpers ───────────────────────────────────────────────────────

function fieldTypeLabel(type: FieldType): string {
  const map: Record<FieldType, string> = {
    text: 'Text', number: '#', currency: '$', date: 'Date',
    checkbox: 'Check', select: 'Select', textarea: 'Area',
    radio: 'Radio', heading: 'Heading', divider: 'Divider',
  }
  return map[type] ?? type
}

function fieldTypeSeverity(type: FieldType): 'secondary' | 'info' | 'success' | 'warn' {
  if (type === 'heading' || type === 'divider') return 'secondary'
  if (type === 'checkbox' || type === 'radio') return 'info'
  if (type === 'currency') return 'success'
  return 'secondary'
}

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

// ─── Auto-slug/key helpers ────────────────────────────────────────────────────

function toKey(str: string): string {
  return str.toLowerCase().replace(/\s+/g, '_').replace(/[^a-z0-9_]/g, '')
}

let slugManuallyEdited = false
function autoSlug() {
  if (!slugManuallyEdited || !form.slug) form.slug = toKey(form.name)
}

function autoSectionKey(section: CoverageSectionDef) {
  if (!section.key) section.key = toKey(section.label)
}

// ─── Section management ───────────────────────────────────────────────────────

function addSection() {
  form.sections.push({ key: '', label: '', collapsible: false, fields: [] })
}

function removeSection(si: number) {
  if (expandedFieldKey.value?.startsWith(`${si}-`)) expandedFieldKey.value = null
  form.sections.splice(si, 1)
}

// ─── Field management ─────────────────────────────────────────────────────────

function addField(si: number, type: FieldType) {
  const isLayout = type === 'heading' || type === 'divider'
  const newField: CoverageFieldDef = {
    key: isLayout ? `${type}_${Date.now()}` : '',
    label: isLayout ? (type === 'heading' ? 'New Heading' : '') : '',
    type,
    width: 'full',
    required: false,
  }
  form.sections[si].fields.push(newField)
  if (!isLayout) {
    const fi = form.sections[si].fields.length - 1
    expandedFieldKey.value = `${si}-${fi}`
  }
}

function removeField(section: CoverageSectionDef, fi: number) {
  section.fields.splice(fi, 1)
  expandedFieldKey.value = null
}

function duplicateField(si: number, fi: number) {
  const copy = JSON.parse(JSON.stringify(form.sections[si].fields[fi])) as CoverageFieldDef
  copy.key = copy.key ? `${copy.key}_copy` : `copy_${Date.now()}`
  form.sections[si].fields.splice(fi + 1, 0, copy)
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
    const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error ?? 'Failed to save schema'
    toast.add({ severity: 'error', summary: 'Error', detail: msg, life: 5000 })
  } finally {
    saving.value = false
  }
}

// ─── Inline FieldEditor component ─────────────────────────────────────────────
// Defined here so it has access to the file-level toKey() helper

const InlineFieldEditor = defineComponent({
  name: 'InlineFieldEditor',
  props: {
    sectionIdx: { type: Number, required: true },
    fieldIdx:   { type: Number, required: true },
    sections:   { type: Array as () => CoverageSectionDef[], required: true },
  },
  emits: ['close'],
  setup(props, { emit }) {
    const field = computed(() => props.sections[props.sectionIdx]?.fields[props.fieldIdx])

    const local = reactive<CoverageFieldDef>(JSON.parse(JSON.stringify(field.value ?? { key: '', label: '', type: 'text', width: 'half' })))
    const showIfEnabled = ref(!!field.value?.show_if)
    const showIfFieldKey = ref(field.value?.show_if?.field ?? '')
    const showIfValue = ref(field.value?.show_if?.value !== undefined ? String(field.value.show_if.value) : '')
    const optionsText = ref((field.value?.options ?? []).join('\n'))

    const isLayout = computed(() => local.type === 'heading' || local.type === 'divider')
    const hasOptions = computed(() => local.type === 'select' || local.type === 'radio')

    const siblingKeys = computed<string[]>(() =>
      (props.sections[props.sectionIdx]?.fields ?? [])
        .filter((_, i) => i !== props.fieldIdx)
        .map(f => f.key)
        .filter(Boolean)
    )

    function autoKey() {
      if (!local.key) local.key = toKey(local.label ?? '')
    }

    function apply() {
      if (!isLayout.value && (!local.key?.trim() || !local.label?.trim())) {
        return
      }
      if (hasOptions.value) {
        local.options = optionsText.value.split('\n').map((s: string) => s.trim()).filter(Boolean)
      } else {
        delete local.options
      }
      if (showIfEnabled.value && showIfFieldKey.value.trim()) {
        let val: unknown = showIfValue.value
        if (val === 'true') val = true
        else if (val === 'false') val = false
        else if (!isNaN(Number(val as string)) && (val as string) !== '') val = Number(val as string)
        local.show_if = { field: showIfFieldKey.value.trim(), value: val }
      } else {
        delete local.show_if
      }
      Object.assign(field.value!, local)
      emit('close')
    }

    const typeOpts: Array<{ label: string; value: FieldType }> = [
      { label: 'Text', value: 'text' },
      { label: 'Number', value: 'number' },
      { label: 'Currency ($)', value: 'currency' },
      { label: 'Date', value: 'date' },
      { label: 'Checkbox', value: 'checkbox' },
      { label: 'Select (dropdown)', value: 'select' },
      { label: 'Radio Buttons', value: 'radio' },
      { label: 'Textarea', value: 'textarea' },
      { label: '— Heading (layout)', value: 'heading' },
      { label: '— Divider (layout)', value: 'divider' },
    ]
    const widthOpts: Array<{ label: string; value: FieldWidth }> = [
      { label: 'Full (12/12)', value: 'full' },
      { label: 'Half (6/12)', value: 'half' },
      { label: 'Third (4/12)', value: 'third' },
      { label: 'Quarter (3/12)', value: 'quarter' },
    ]

    return () => {
      const RC = resolveComponent
      const LField = (label: string, req = false) => h('label', {
        class: 'text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block',
      }, [label, req ? h('span', { class: 'text-red-500 ml-0.5' }, '*') : null])

      const rows: ReturnType<typeof h>[] = []

      // Label + Key / Label + Type for layout
      if (isLayout.value) {
        rows.push(h('div', { class: 'grid grid-cols-2 gap-3 mb-3' }, [
          h('div', {}, [LField('Label'), h(RC('InputText'), { class: 'w-full', modelValue: local.label, 'onUpdate:modelValue': (v: string) => { local.label = v } })]),
          h('div', {}, [LField('Type'), h(RC('Select'), { class: 'w-full', modelValue: local.type, 'onUpdate:modelValue': (v: FieldType) => { local.type = v }, options: typeOpts, optionLabel: 'label', optionValue: 'value' })]),
        ]))
      } else {
        rows.push(h('div', { class: 'grid grid-cols-2 gap-3 mb-3' }, [
          h('div', {}, [LField('Label', true), h(RC('InputText'), { class: 'w-full', modelValue: local.label, 'onUpdate:modelValue': (v: string) => { local.label = v; autoKey() } })]),
          h('div', {}, [LField('Key', true), h(RC('InputText'), { class: 'w-full', placeholder: 'field_key', modelValue: local.key, 'onUpdate:modelValue': (v: string) => { local.key = v } })]),
          h('div', {}, [LField('Type'), h(RC('Select'), { class: 'w-full', modelValue: local.type, 'onUpdate:modelValue': (v: FieldType) => { local.type = v }, options: typeOpts, optionLabel: 'label', optionValue: 'value' })]),
          h('div', {}, [LField('Width'), h(RC('Select'), { class: 'w-full', modelValue: local.width ?? 'full', 'onUpdate:modelValue': (v: FieldWidth) => { local.width = v }, options: widthOpts, optionLabel: 'label', optionValue: 'value' })]),
        ]))
        // Placeholder
        rows.push(h('div', { class: 'mb-3' }, [
          LField('Placeholder'),
          h(RC('InputText'), { class: 'w-full', modelValue: local.placeholder ?? '', 'onUpdate:modelValue': (v: string) => { local.placeholder = v } }),
        ]))
      }

      // Options for select/radio
      if (hasOptions.value) {
        rows.push(h('div', { class: 'mb-3' }, [
          LField('Options (one per line)'),
          h(RC('Textarea'), { class: 'w-full', rows: 4, modelValue: optionsText.value, 'onUpdate:modelValue': (v: string) => { optionsText.value = v } }),
        ]))
      }

      // Conditional show_if (non-layout)
      if (!isLayout.value) {
        rows.push(h('div', { class: 'mb-3' }, [
          h('div', { class: 'flex items-center gap-2 mb-2' }, [
            h(RC('Checkbox'), { binary: true, inputId: `si-${props.sectionIdx}-${props.fieldIdx}`, modelValue: showIfEnabled.value, 'onUpdate:modelValue': (v: boolean) => { showIfEnabled.value = v } }),
            h('label', { for: `si-${props.sectionIdx}-${props.fieldIdx}`, class: 'text-xs font-semibold text-surface-500 uppercase tracking-wider cursor-pointer' }, 'Conditional (Show If)'),
          ]),
          showIfEnabled.value ? h('div', { class: 'grid grid-cols-2 gap-3 pl-6' }, [
            h('div', {}, [
              LField('When field key'),
              h(RC('AutoComplete'), { class: 'w-full', placeholder: 'other_field_key', modelValue: showIfFieldKey.value, 'onUpdate:modelValue': (v: string) => { showIfFieldKey.value = v }, suggestions: siblingKeys.value.filter((k: string) => k.startsWith(showIfFieldKey.value)) }),
            ]),
            h('div', {}, [
              LField('Equals value'),
              h(RC('InputText'), { class: 'w-full', placeholder: 'true / false / text / number', modelValue: showIfValue.value, 'onUpdate:modelValue': (v: string) => { showIfValue.value = v } }),
            ]),
          ]) : null,
        ]))

        // Required (skip for checkbox type)
        if (local.type !== 'checkbox') {
          rows.push(h('div', { class: 'flex items-center gap-2 mb-3' }, [
            h(RC('Checkbox'), { binary: true, inputId: `req-${props.sectionIdx}-${props.fieldIdx}`, modelValue: local.required ?? false, 'onUpdate:modelValue': (v: boolean) => { local.required = v } }),
            h('label', { for: `req-${props.sectionIdx}-${props.fieldIdx}`, class: 'text-sm text-surface-700 cursor-pointer' }, 'Required'),
          ]))
        }
      }

      // Footer
      rows.push(h('div', { class: 'flex justify-end gap-2 pt-2 border-t border-surface-100 mt-1' }, [
        h(RC('Button'), { label: 'Cancel', severity: 'secondary', size: 'small', onClick: () => emit('close') }),
        h(RC('Button'), { label: 'Apply', icon: 'pi pi-check', size: 'small', onClick: apply }),
      ]))

      return h('div', {}, rows)
    }
  },
})
</script>
<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import { VueDraggable } from 'vue-draggable-plus'
import {
  templateManagementApi,
  type ApplicationType,
  type WizardStep,
  type WizardComponent,
} from '@/services/templateManagementApi'

const toast = useToast()

// ─── State ────────────────────────────────────────────────────────────────────

const loading = ref(true)
const applicationTypes = ref<ApplicationType[]>([])
const availableSteps = ref<WizardStep[]>([])

// Wizard state
const wizardMode = ref(false)
const currentTabValue = ref('0')
const editingApplication = ref<ApplicationType | null>(null)
const previewMode = ref(false)

// Dialog state
const newApplicationDialog = ref(false)
const deleteConfirmDialog = ref(false)
const reorderDialog = ref(false)
const applicationToDelete = ref<ApplicationType | null>(null)

// New application form
const applicationData = ref({ name: '', code: '', description: '' })
const selectedFile = ref<File | null>(null)
const fileInputRef = ref<HTMLInputElement | null>(null)
const formSaving = ref(false)

// Drag-and-drop (native HTML5 for component rows)
const draggedIndex = ref<number | null>(null)

// ─── Coverage sections (hardcoded, same as original) ─────────────────────────

interface CoverageSection {
  code: string
  label: string
  description: string
  enabled: boolean
}

const coverageSections = ref<CoverageSection[]>([
  { code: 'property',               label: '1. Property Coverage',             description: 'Building, contents, equipment, and property-related coverages', enabled: true },
  { code: 'multi_peril',            label: '2. Multi-Peril Coverage',          description: 'CEF, tool floater, and installation floater coverages',         enabled: true },
  { code: 'business_interruption',  label: '3. Business Interruption',         description: 'ALS and specified limit business income protection',             enabled: true },
  { code: 'equipment_breakdown',    label: '4. Equipment Breakdown',           description: 'Coverage for mechanical and electrical equipment failures',      enabled: true },
  { code: 'crime',                  label: '5. Crime Coverage',                description: 'Employee dishonesty and crime-related coverages',               enabled: true },
  { code: 'liability',              label: '6. Liability Coverage',            description: 'CGL, umbrella, and additional liability coverages',             enabled: true },
  { code: 'cyber',                  label: '7. Cyber / Privacy Breach',        description: 'Cyber liability and data breach coverage',                      enabled: true },
  { code: 'legal',                  label: '8. Legal Advice & Legal Expense',  description: 'Legal advice and expense coverage',                            enabled: true },
])

// ─── Data loading ──────────────────────────────────────────────────────────────

const loadData = async () => {
  loading.value = true
  try {
    const [appRes, stepsRes] = await Promise.all([
      templateManagementApi.getApplicationTypes({ is_active: true }),
      templateManagementApi.getSections(),
    ])

    applicationTypes.value = appRes.data.application_types ?? []

    const rawSteps = (stepsRes.data.steps ?? []).sort(
      (a, b) => a.order_priority - b.order_priority,
    )

    const hydrated = await Promise.all(
      rawSteps.map(async (step) => {
        try {
          const childRes = await templateManagementApi.getSectionComponents(step.id)
          return {
            ...step,
            included: true,
            children: (childRes.data.components ?? []).map((c) => ({ ...c, included: true })),
          } satisfies WizardStep
        } catch {
          return { ...step, included: true, children: [] } satisfies WizardStep
        }
      }),
    )

    availableSteps.value = hydrated
  } catch (err) {
    console.error('Failed to load application builder data', err)
    toast.add({ severity: 'error', summary: 'Load failed', detail: 'Could not load application types.', life: 4000 })
  } finally {
    loading.value = false
  }
}

// ─── New application dialog ────────────────────────────────────────────────────

const openNewApplicationDialog = () => {
  applicationData.value = { name: '', code: '', description: '' }
  selectedFile.value = null
  newApplicationDialog.value = true
}

const autoGenerateCode = () => {
  applicationData.value.code = applicationData.value.name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '')
}

const onFileSelected = (evt: Event) => {
  const input = evt.target as HTMLInputElement
  selectedFile.value = input.files?.[0] ?? null
}

const createApplication = async () => {
  if (!applicationData.value.name.trim()) {
    toast.add({ severity: 'warn', summary: 'Required', detail: 'Please enter a name for the application type.', life: 3000 })
    return
  }
  if (!selectedFile.value) {
    toast.add({ severity: 'warn', summary: 'Required', detail: 'Please upload a Word template (.docx) — required for document generation.', life: 4000 })
    return
  }

  formSaving.value = true
  try {
    const formData = new FormData()
    formData.append('name', applicationData.value.name)
    formData.append('code', applicationData.value.code)
    if (applicationData.value.description) {
      formData.append('description', applicationData.value.description)
    }
    formData.append('enabled_components', JSON.stringify([]))
    formData.append('template_file', selectedFile.value)

    const response = await templateManagementApi.createApplicationType(formData)
    newApplicationDialog.value = false
    await loadData()

    // Open wizard for newly created application
    const newApp = applicationTypes.value.find((a) => a.id === response.data.id)
    if (newApp) editApplication(newApp)
  } catch (err) {
    const e = err as { response?: { data?: { message?: string } }; message?: string }
    toast.add({ severity: 'error', summary: 'Create failed', detail: e.response?.data?.message ?? e.message ?? 'Unknown error', life: 5000 })
  } finally {
    formSaving.value = false
  }
}

// ─── Edit / wizard ─────────────────────────────────────────────────────────────

const editApplication = (app: ApplicationType) => {
  editingApplication.value = app

  // Reset all steps to included
  availableSteps.value.forEach((step) => {
    step.included = true
    step.children.forEach((c) => { c.included = true })
  })

  // Reset coverages to enabled
  coverageSections.value.forEach((c) => { c.enabled = true })

  // Apply saved coverage configuration
  if (app.available_coverages != null && app.available_coverages.length > 0) {
    coverageSections.value.forEach((c) => { c.enabled = false })
    app.available_coverages.forEach((code) => {
      const section = coverageSections.value.find((c) => c.code === code)
      if (section) section.enabled = true
    })
  } else if (Array.isArray(app.available_coverages) && app.available_coverages.length === 0) {
    coverageSections.value.forEach((c) => { c.enabled = false })
  }

  // Apply saved enabled components
  if (app.enabled_components && app.enabled_components.length > 0) {
    const enabledIds = new Set(app.enabled_components)
    availableSteps.value.forEach((step) => {
      step.included = step.children.some((c) => enabledIds.has(c.id))
      step.children.forEach((c) => { c.included = enabledIds.has(c.id) })
    })
  }

  // Apply saved component order from wizard_config
  if (app.wizard_config?.steps) {
    app.wizard_config.steps.forEach((configStep) => {
      const step = availableSteps.value.find((s) => s.id === configStep.step_id)
      if (!step) return
      const ordered: WizardComponent[] = []
      configStep.components.forEach((compId) => {
        const comp = step.children.find((c) => c.id === compId)
        if (comp) ordered.push(comp)
      })
      step.children.forEach((c) => { if (!ordered.includes(c)) ordered.push(c) })
      step.children = ordered
    })
  }

  currentTabValue.value = '0'
  previewMode.value = false
  wizardMode.value = true
}

const closeWizard = () => {
  wizardMode.value = false
  editingApplication.value = null
  previewMode.value = false
}

const togglePreviewMode = () => {
  previewMode.value = !previewMode.value
}

// ─── Coverage helpers ──────────────────────────────────────────────────────────

const getCoverageConfiguration = () =>
  coverageSections.value.filter((c) => c.enabled).map((c) => c.code)

const selectAllCoverages = (value: boolean) => {
  coverageSections.value.forEach((c) => { c.enabled = value })
}

const isCoverageScheduleStep = (step: WizardStep): boolean => {
  if (step.code === 'commercial_coverage_schedule' || step.name === 'Schedule of Coverage') {
    return true
  }
  return step.children.some(
    (c) => c.code === 'commercial_coverage_schedule' || c.name === 'Schedule of Coverage',
  )
}

// ─── Step component toggle helpers ────────────────────────────────────────────

const onStepToggle = (step: WizardStep) => {
  step.children.forEach((c) => { c.included = step.included })
}

const selectAllComponents = (step: WizardStep, value: boolean) => {
  step.children.forEach((c) => { c.included = value })
}

// ─── Component drag-and-drop (HTML5 native, within a step) ────────────────────

const onDragStart = (evt: DragEvent, index: number) => {
  draggedIndex.value = index
  if (evt.dataTransfer) evt.dataTransfer.effectAllowed = 'move'
}

const onDrop = (_evt: DragEvent, step: WizardStep, targetIndex: number) => {
  if (draggedIndex.value === null) return
  const items = [...step.children]
  const [dragged] = items.splice(draggedIndex.value, 1)
  if (dragged) items.splice(targetIndex, 0, dragged)
  step.children = items
  draggedIndex.value = null
}

// ─── Save configuration ────────────────────────────────────────────────────────

const saveConfiguration = async () => {
  if (!editingApplication.value) return

  const enabledComponents: number[] = []
  availableSteps.value.forEach((step) => {
    if (step.included) {
      step.children.forEach((comp) => { if (comp.included) enabledComponents.push(comp.id) })
    }
  })

  const wizardConfig = {
    steps: availableSteps.value
      .filter((s) => s.included)
      .map((s) => ({
        step_id: s.id,
        name: s.name,
        components: s.children.filter((c) => c.included).map((c) => c.id),
      })),
  }

  const availableCoverages = getCoverageConfiguration()

  try {
    await templateManagementApi.updateApplicationType(editingApplication.value.id, {
      enabled_components: enabledComponents,
      wizard_config: wizardConfig,
      available_coverages: availableCoverages,
    })
    toast.add({ severity: 'success', summary: 'Saved', detail: 'Configuration saved successfully.', life: 3000 })
    await loadData()
    closeWizard()
  } catch (err) {
    const e = err as { response?: { data?: { message?: string } }; message?: string }
    toast.add({ severity: 'error', summary: 'Save failed', detail: e.response?.data?.message ?? e.message ?? 'Unknown error', life: 5000 })
  }
}

// ─── Generate placeholder reference ───────────────────────────────────────────

const generatePlaceholderReference = async (app: ApplicationType) => {
  try {
    const response = await templateManagementApi.generatePlaceholderReference(app.id)
    const blob = new Blob([response.data], {
      type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${app.code}_placeholder_reference.docx`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
  } catch (err) {
    const e = err as { response?: { data?: { message?: string } }; message?: string }
    toast.add({ severity: 'error', summary: 'Download failed', detail: e.response?.data?.message ?? e.message ?? 'Unknown error', life: 5000 })
  }
}

// ─── Delete ────────────────────────────────────────────────────────────────────

const deleteApplication = (app: ApplicationType) => {
  applicationToDelete.value = app
  deleteConfirmDialog.value = true
}

const confirmDelete = async () => {
  if (!applicationToDelete.value) return
  try {
    await templateManagementApi.deleteApplicationType(applicationToDelete.value.id)
    deleteConfirmDialog.value = false
    applicationToDelete.value = null
    await loadData()
    toast.add({ severity: 'success', summary: 'Deleted', detail: 'Application type deleted.', life: 3000 })
  } catch (err) {
    const e = err as { response?: { data?: { message?: string } }; message?: string }
    toast.add({ severity: 'error', summary: 'Delete failed', detail: e.response?.data?.message ?? e.message ?? 'Unknown error', life: 5000 })
  }
}

// ─── Step reordering ──────────────────────────────────────────────────────────

const onStepReorder = () => {
  // availableSteps v-model already updated by VueDraggable
}

const saveStepOrder = async () => {
  try {
    await Promise.all(
      availableSteps.value.map((step, index) =>
        templateManagementApi.updateSection(step.id, { order_priority: (index + 1) * 10 }),
      ),
    )
    reorderDialog.value = false
    toast.add({ severity: 'success', summary: 'Order saved', detail: 'Step order saved successfully.', life: 3000 })
  } catch (err) {
    const e = err as { response?: { data?: { message?: string } }; message?: string }
    toast.add({ severity: 'error', summary: 'Save failed', detail: e.response?.data?.message ?? e.message ?? 'Unknown error', life: 5000 })
  }
}

onMounted(loadData)
</script>

<template>
  <Toast />
  <div>

    <!-- ── List View ───────────────────────────────────────────────────────── -->
    <template v-if="!wizardMode">
      <div class="flex items-start justify-between mb-6">
        <div>
          <h2 class="text-xl font-semibold text-surface-900 m-0">Application Type Builder</h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">Configure wizard steps and components for each commercial application type</p>
        </div>
        <Button
          label="New Application Type"
          icon="pi pi-plus"
          @click="openNewApplicationDialog"
        />
      </div>

      <Card>
        <template #content>
          <DataTable
            :value="applicationTypes"
            :loading="loading"
            size="small"
            row-hover
          >
            <Column field="name" header="Name">
              <template #body="{ data }">
                <span class="text-sm font-semibold text-surface-900">{{ data.name }}</span>
              </template>
            </Column>
            <Column field="code" header="Code">
              <template #body="{ data }">
                <span class="text-sm text-surface-500">{{ data.code }}</span>
              </template>
            </Column>
            <Column field="description" header="Description">
              <template #body="{ data }">
                <span class="text-sm text-surface-700">{{ data.description ?? '—' }}</span>
              </template>
            </Column>
            <Column header="Components" style="width: 130px">
              <template #body="{ data }">
                <Tag
                  :value="`${data.enabled_components?.length ?? 0} components`"
                  severity="secondary"
                />
              </template>
            </Column>
            <Column header="Actions" style="width: 120px">
              <template #body="{ data }">
                <div class="flex items-center gap-1">
                  <Button
                    icon="pi pi-file-word"
                    size="small"
                    text
                    rounded
                    severity="info"
                    v-tooltip.top="'Generate Placeholder Reference'"
                    @click="generatePlaceholderReference(data)"
                  />
                  <Button
                    icon="pi pi-pencil"
                    size="small"
                    text
                    rounded
                    v-tooltip.top="'Configure'"
                    @click="editApplication(data)"
                  />
                  <Button
                    icon="pi pi-trash"
                    size="small"
                    text
                    rounded
                    severity="danger"
                    v-tooltip.top="'Delete'"
                    @click="deleteApplication(data)"
                  />
                </div>
              </template>
            </Column>
            <template #empty>
              <div class="text-center py-10 text-surface-400 text-sm">
                No application types found. Create one to get started.
              </div>
            </template>
          </DataTable>
        </template>
      </Card>
    </template>

    <!-- ── Wizard View ─────────────────────────────────────────────────────── -->
    <template v-else>
      <!-- Wizard header -->
      <div class="flex flex-wrap items-center gap-3 mb-4">
        <div class="flex items-center gap-2">
          <i class="pi pi-sliders-h text-surface-500" />
          <h2 class="text-xl font-semibold text-surface-900 m-0">
            Configure: {{ editingApplication?.name }}
          </h2>
        </div>
        <div class="ml-auto flex items-center gap-2">
          <Button
            :label="previewMode ? 'Exit Preview' : 'Preview Mode'"
            :icon="previewMode ? 'pi pi-times' : 'pi pi-eye'"
            severity="secondary"
            @click="togglePreviewMode"
          />
          <Button
            icon="pi pi-sort-alt"
            label="Reorder Steps"
            severity="secondary"
            @click="reorderDialog = true"
          />
          <Button
            icon="pi pi-times"
            label="Close"
            severity="secondary"
            text
            @click="closeWizard"
          />
        </div>
      </div>

      <Message v-if="previewMode" severity="info" :closable="false" class="mb-4">
        <strong>Preview Mode</strong> — showing included components for each step as they would appear in the wizard.
      </Message>

      <!-- Tabs for steps -->
      <Card class="mb-4">
        <template #content>
          <Tabs v-model:value="currentTabValue" scrollable>
            <TabList>
              <Tab
                v-for="(step, index) in availableSteps"
                :key="step.id"
                :value="String(index)"
              >
                <div class="flex items-center gap-1.5">
                  <i
                    :class="[
                      'pi text-xs',
                      step.included ? 'pi-check-circle text-emerald-500' : 'pi-circle text-surface-400',
                    ]"
                  />
                  <span>{{ step.name }}</span>
                </div>
              </Tab>
            </TabList>

            <TabPanels>
              <TabPanel
                v-for="(step, index) in availableSteps"
                :key="step.id"
                :value="String(index)"
              >
                <!-- Step header -->
                <div class="flex justify-between items-start mb-6">
                  <div>
                    <h3 class="text-base font-semibold text-surface-900 m-0 mb-1">{{ step.name }}</h3>
                    <p class="text-sm text-surface-500 m-0">{{ step.description }}</p>
                  </div>
                  <div class="flex items-center gap-2 shrink-0">
                    <span class="text-sm text-surface-700">{{ step.included ? 'Included' : 'Excluded' }}</span>
                    <ToggleSwitch
                      v-model="step.included"
                      @update:model-value="onStepToggle(step)"
                    />
                  </div>
                </div>

                <!-- ── Preview Mode ───────────────────────────────────────── -->
                <div v-if="previewMode">
                  <Message v-if="!step.included" severity="warn" :closable="false">
                    This step is excluded and will not appear in the wizard.
                  </Message>
                  <div v-else>
                    <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-3">
                      Included Components
                    </p>
                    <div v-if="step.children.filter(c => c.included).length === 0" class="text-sm text-surface-400 italic">
                      No components included for this step.
                    </div>
                    <div class="flex flex-col gap-2">
                      <div
                        v-for="comp in step.children.filter(c => c.included)"
                        :key="comp.id"
                        class="flex items-center gap-3 px-4 py-3 rounded-lg border border-surface-200 bg-surface-50"
                      >
                        <i class="pi pi-file text-surface-400 text-sm" />
                        <div>
                          <p class="text-sm font-semibold text-surface-900 m-0">{{ comp.name }}</p>
                          <p class="text-xs text-surface-500 m-0">{{ comp.section_type }}</p>
                        </div>
                      </div>
                    </div>

                    <!-- Coverage summary for coverage schedule step -->
                    <div v-if="isCoverageScheduleStep(step)" class="mt-4">
                      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-3">
                        Enabled Coverage Sections
                      </p>
                      <div class="flex flex-wrap gap-2">
                        <Tag
                          v-for="c in coverageSections.filter(s => s.enabled)"
                          :key="c.code"
                          :value="c.label"
                          severity="success"
                        />
                        <span v-if="coverageSections.filter(s => s.enabled).length === 0" class="text-sm text-surface-400 italic">
                          No coverage sections enabled.
                        </span>
                      </div>
                    </div>
                  </div>
                </div>

                <!-- ── Builder Mode ───────────────────────────────────────── -->
                <div v-else>
                  <Message v-if="!step.included" severity="info" :closable="false" class="mb-4">
                    This step is excluded. Enable it using the toggle above to configure its components.
                  </Message>

                  <template v-else>
                    <!-- Coverage Schedule special configuration -->
                    <div v-if="isCoverageScheduleStep(step)" class="mb-6">
                      <Message severity="info" :closable="false" class="mb-4">
                        <strong>Coverage Schedule Configuration:</strong> Select which coverage sections should be available in this application type.
                      </Message>
                      <div class="flex items-center justify-between mb-4">
                        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
                          Available Coverage Sections
                        </p>
                        <div class="flex gap-2">
                          <Button label="Select All" size="small" text @click="selectAllCoverages(true)" />
                          <Button label="Deselect All" size="small" text severity="secondary" @click="selectAllCoverages(false)" />
                        </div>
                      </div>
                      <div class="grid grid-cols-1 md:grid-cols-2 gap-3 mb-6">
                        <div
                          v-for="coverage in coverageSections"
                          :key="coverage.code"
                          :class="[
                            'flex items-center gap-3 px-4 py-3 rounded-lg border transition-colors cursor-pointer',
                            coverage.enabled
                              ? 'border-primary bg-primary/5'
                              : 'border-surface-200 bg-surface-50',
                          ]"
                          @click="coverage.enabled = !coverage.enabled"
                        >
                          <Checkbox
                            v-model="coverage.enabled"
                            :binary="true"
                            @click.stop
                          />
                          <div class="flex-1 min-w-0">
                            <p class="text-sm font-semibold text-surface-900 m-0">{{ coverage.label }}</p>
                            <p class="text-xs text-surface-500 m-0 mt-0.5">{{ coverage.description }}</p>
                          </div>
                          <Tag
                            :value="coverage.enabled ? 'Enabled' : 'Disabled'"
                            :severity="coverage.enabled ? 'success' : 'secondary'"
                            class="shrink-0"
                          />
                        </div>
                      </div>
                    </div>

                    <!-- Component list -->
                    <div class="flex items-center justify-between mb-3">
                      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">Components</p>
                      <div class="flex gap-2">
                        <Button label="Select All" size="small" text @click="selectAllComponents(step, true)" />
                        <Button label="Deselect All" size="small" text severity="secondary" @click="selectAllComponents(step, false)" />
                      </div>
                    </div>

                    <div
                      v-for="(component, idx) in step.children"
                      :key="component.id"
                      class="mb-2"
                      draggable="true"
                      @dragstart="onDragStart($event, idx)"
                      @dragover.prevent
                      @drop="onDrop($event, step, idx)"
                    >
                      <div
                        :class="[
                          'flex items-center gap-3 px-4 py-3 rounded-lg border transition-colors',
                          component.included
                            ? 'border-surface-200 bg-white'
                            : 'border-surface-100 bg-surface-50',
                        ]"
                      >
                        <i class="pi pi-bars text-surface-300 cursor-grab text-sm shrink-0" />
                        <Checkbox
                          v-model="component.included"
                          :binary="true"
                        />
                        <div class="flex-1 min-w-0">
                          <p class="text-sm font-semibold text-surface-900 m-0">{{ component.name }}</p>
                          <p class="text-xs text-surface-500 m-0">{{ component.section_type }}</p>
                        </div>
                        <Tag
                          :value="component.included ? 'Included' : 'Excluded'"
                          :severity="component.included ? 'success' : 'secondary'"
                          class="shrink-0"
                        />
                      </div>
                    </div>

                    <div v-if="step.children.length === 0" class="text-center py-8 text-surface-400 text-sm">
                      No components available for this step.
                    </div>
                  </template>
                </div>
              </TabPanel>
            </TabPanels>
          </Tabs>
        </template>
      </Card>

      <!-- Wizard footer -->
      <div class="flex items-center justify-between">
        <Button
          label="Cancel"
          severity="secondary"
          text
          @click="closeWizard"
        />
        <div class="flex items-center gap-2">
          <Button
            v-if="Number(currentTabValue) > 0"
            label="Previous"
            icon="pi pi-arrow-left"
            severity="secondary"
            @click="currentTabValue = String(Number(currentTabValue) - 1)"
          />
          <Button
            v-if="Number(currentTabValue) < availableSteps.length - 1"
            label="Next"
            icon="pi pi-arrow-right"
            icon-pos="right"
            @click="currentTabValue = String(Number(currentTabValue) + 1)"
          />
          <Button
            v-else
            label="Save Configuration"
            icon="pi pi-save"
            severity="success"
            @click="saveConfiguration"
          />
        </div>
      </div>
    </template>

    <!-- ── New Application Dialog ──────────────────────────────────────────── -->
    <Dialog
      v-model:visible="newApplicationDialog"
      header="New Application Type"
      :style="{ width: '560px' }"
      modal
      :closable="!formSaving"
    >
      <div class="flex flex-col gap-4 py-2">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Application Name <span class="text-red-500">*</span>
          </label>
          <InputText
            v-model="applicationData.name"
            class="w-full"
            placeholder="e.g. Commercial General Liability"
            @input="autoGenerateCode"
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Application Code
          </label>
          <InputText
            v-model="applicationData.code"
            class="w-full"
            readonly
            :pt="{ root: { class: 'bg-surface-50 cursor-not-allowed opacity-70' } }"
          />
          <p class="text-xs text-surface-400 mt-1">Auto-generated from name</p>
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Description
          </label>
          <Textarea
            v-model="applicationData.description"
            class="w-full"
            rows="3"
            auto-resize
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Word Template (.docx) <span class="text-red-500">*</span>
          </label>
          <div class="flex items-center gap-3">
            <Button
              label="Choose File"
              icon="pi pi-upload"
              severity="secondary"
              @click="fileInputRef?.click()"
            />
            <span :class="['text-sm', selectedFile ? 'text-surface-700' : 'text-surface-400 italic']">
              {{ selectedFile ? selectedFile.name : 'No file chosen' }}
            </span>
          </div>
          <input
            ref="fileInputRef"
            type="file"
            accept=".docx"
            class="hidden"
            @change="onFileSelected"
          />
          <p class="text-xs text-surface-400 mt-1">Required for document generation</p>
        </div>
      </div>

      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="newApplicationDialog = false" :disabled="formSaving" />
        <Button label="Create & Configure" icon="pi pi-check" :loading="formSaving" @click="createApplication" />
      </template>
    </Dialog>

    <!-- ── Delete Confirmation Dialog ──────────────────────────────────────── -->
    <Dialog
      v-model:visible="deleteConfirmDialog"
      header="Confirm Delete"
      :style="{ width: '460px' }"
      modal
    >
      <div class="flex items-start gap-3 py-2">
        <i class="pi pi-exclamation-triangle text-2xl text-red-500 shrink-0 mt-0.5" />
        <p class="text-sm text-surface-700 m-0">
          Are you sure you want to delete application type
          <strong>&ldquo;{{ applicationToDelete?.name }}&rdquo;</strong>?
          This action cannot be undone.
        </p>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="deleteConfirmDialog = false" />
        <Button label="Delete" icon="pi pi-trash" severity="danger" @click="confirmDelete" />
      </template>
    </Dialog>

    <!-- ── Reorder Steps Dialog ─────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="reorderDialog"
      header="Reorder Wizard Steps"
      :style="{ width: '520px' }"
      modal
    >
      <p class="text-sm text-surface-500 mb-4">
        Drag steps to reorder them. Coverage and Declarations steps should remain last.
      </p>

      <VueDraggable
        v-model="availableSteps"
        handle=".drag-handle"
        @end="onStepReorder"
        class="flex flex-col gap-2"
      >
        <div
          v-for="(step, index) in availableSteps"
          :key="step.id"
          :class="[
            'flex items-center gap-3 px-4 py-3 rounded-lg border',
            index >= availableSteps.length - 2
              ? 'border-surface-200 bg-surface-50'
              : 'border-surface-200 bg-white',
          ]"
        >
          <i class="pi pi-bars drag-handle text-surface-400 cursor-grab text-sm" />
          <span class="text-sm font-semibold text-surface-900 flex-1">
            {{ index + 1 }}. {{ step.name }}
          </span>
          <span
            v-if="index >= availableSteps.length - 2"
            class="text-xs text-surface-400 italic"
          >
            should remain last
          </span>
        </div>
      </VueDraggable>

      <template #footer>
        <Button label="Close" severity="secondary" text @click="reorderDialog = false" />
        <Button label="Save Order" icon="pi pi-save" @click="saveStepOrder" />
      </template>
    </Dialog>

  </div>
</template>

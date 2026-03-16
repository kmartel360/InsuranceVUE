<template>
  <v-container fluid class="pa-6">
    <!-- List View -->
    <v-card v-if="!wizardMode">
      <v-card-title class="d-flex align-center pa-4 bg-grey-lighten-4">
        <v-icon class="mr-2" color="secondary">lucide:settings-2</v-icon>
        <span class="text-headline-small">Application Type Builder</span>
        <v-spacer></v-spacer>
        <v-btn
          color="primary"
          variant="text"
          prepend-icon="lucide:plus"
          @click="openNewApplicationDialog()"
        >
          New Application Type
        </v-btn>
      </v-card-title>

      <v-divider></v-divider>

      <v-card-text>
        <v-data-table
          :headers="tableHeaders"
          :items="applicationTypes"
          :loading="loading"
          item-value="id"
        >
          <template #item.component_count="{ item }">
            <v-chip size="small" variant="tonal">
              {{ item.enabled_components?.length || 0 }} components
            </v-chip>
          </template>

          <template #item.actions="{ item }">
            <v-btn
              icon="lucide:file-text"
              size="small"
              variant="text"
              color="info"
              @click="generatePlaceholderReference(item)"
              title="Generate Placeholder Reference"
            ></v-btn>
            <v-btn
              icon="lucide:pencil"
              size="small"
              variant="text"
              @click="editApplication(item)"
            ></v-btn>
            <v-btn
              icon="lucide:trash-2"
              size="small"
              variant="text"
              color="error"
              @click="deleteApplication(item)"
            ></v-btn>
          </template>
        </v-data-table>
      </v-card-text>
    </v-card>

    <!-- Wizard Mode (like Visual Builder) -->
    <v-card v-else>
      <!-- Wizard Header -->
      <v-card-title class="d-flex align-center pa-4 bg-grey-lighten-4">
        <v-icon class="mr-2" color="secondary">lucide:ruler</v-icon>
        <span class="text-headline-small">Configure: {{ editingApplication?.name }}</span>
        <v-spacer></v-spacer>
        <v-btn
          color="primary"
          variant="text"
          prepend-icon="lucide:eye"
          @click="togglePreviewMode"
        >
          {{ previewMode ? 'Exit Preview' : 'Preview Mode' }}
        </v-btn>
        <v-btn
          variant="text"
          prepend-icon="lucide:x"
          @click="closeWizard"
        >
          Close
        </v-btn>
      </v-card-title>

      <v-divider></v-divider>

      <!-- Stepper Tabs -->
      <div class="d-flex align-center bg-grey-lighten-5">
        <v-tabs v-model="currentStepIndex" show-arrows grow color="primary">
          <v-tab
            v-for="(step, index) in availableSteps"
            :key="step.id"
            :value="index"
          >
            <v-icon v-if="step.included" size="small" class="mr-1" color="success">lucide:check-circle-2</v-icon>
            <v-icon v-else size="small" class="mr-1" color="grey">lucide:circle</v-icon>
            {{ step.name }}
          </v-tab>
        </v-tabs>
        
        <!-- Reorder Button -->
        <v-btn
          icon
          variant="text"
          size="small"
          @click="reorderDialog = true"
          class="ml-2"
        >
          <v-icon>lucide:move</v-icon>
          <v-tooltip activator="parent" location="bottom">Reorder Steps</v-tooltip>
        </v-btn>
      </div>

      <v-divider></v-divider>

      <!-- Step Content -->
      <v-card-text class="pa-6 position-relative" style="min-height: 500px">
        <v-window v-model="currentStepIndex">
          <v-window-item
            v-for="(step, index) in availableSteps"
            :key="step.id"
            :value="index"
          >
            <!-- Step Header -->
            <div class="d-flex justify-space-between align-center mb-6">
              <div>
                <h2 class="text-headline-large mb-1">{{ step.name }}</h2>
                <p class="text-body-small text-grey">{{ step.description }}</p>
              </div>
              <v-switch
                v-model="step.included"
                :label="step.included ? 'Included' : 'Excluded'"
                color="success"
                @update:model-value="onStepToggle(step)"
              ></v-switch>
            </div>

            <!-- Preview Mode -->
            <div v-if="previewMode && step.included" class="preview-container">
              <DynamicStep
                :stepConfig="step"
                :model-value="previewData[step.id] || (previewData[step.id] = {})"
                :isBuilderMode="false"
                :initialSections="step.children.filter((c: any) => c.included)"
                :enabled-coverages="getCoverageConfiguration()"
              />
            </div>

            <!-- Builder Mode: Component Selection -->
            <div v-else>
              <v-alert v-if="!step.included" type="info" variant="tonal" class="mb-4">
                This step is excluded. Enable it to configure components.
              </v-alert>

              <div v-else>
                <!-- Coverage Schedule Special Configuration -->
                <div v-if="isCoverageScheduleStep(step)" class="mb-6">
                  <v-alert type="info" variant="tonal" class="mb-4">
                    <strong>Coverage Schedule Configuration:</strong> Select which coverage sections should be available in this application type.
                  </v-alert>
                  
                  <div class="d-flex align-center mb-4">
                    <h3 class="text-headline-small">Available Coverage Sections</h3>
                    <v-spacer></v-spacer>
                    <v-btn
                      size="small"
                      variant="text"
                      @click="selectAllCoverages(true)"
                    >
                      Select All
                    </v-btn>
                    <v-btn
                      size="small"
                      variant="text"
                      @click="selectAllCoverages(false)"
                    >
                      Deselect All
                    </v-btn>
                  </div>

                  <v-row>
                    <v-col
                      v-for="(coverage, idx) in coverageSections"
                      :key="idx"
                      cols="12"
                      md="6"
                    >
                      <v-card
                        variant="outlined"
                        :class="{ 'bg-grey-lighten-4': !coverage.enabled }"
                        class="mb-3"
                      >
                        <v-card-text class="d-flex align-center py-3">
                          <v-checkbox
                            v-model="coverage.enabled"
                            hide-details
                            density="compact"
                            class="flex-grow-0"
                          ></v-checkbox>
                          <div class="ml-3 flex-grow-1">
                            <div class="text-body-large font-weight-medium">{{ coverage.label }}</div>
                            <div class="text-body-small text-grey">{{ coverage.description }}</div>
                          </div>
                          <v-chip size="small" :color="coverage.enabled ? 'success' : 'grey'">
                            {{ coverage.enabled ? 'Enabled' : 'Disabled' }}
                          </v-chip>
                        </v-card-text>
                      </v-card>
                    </v-col>
                  </v-row>
                </div>

                <div class="d-flex align-center mb-4">
                  <h3 class="text-headline-small">Components</h3>
                  <v-spacer></v-spacer>
                  <v-btn
                    size="small"
                    variant="text"
                    @click="selectAllComponents(step, true)"
                  >
                    Select All
                  </v-btn>
                  <v-btn
                    size="small"
                    variant="text"
                    @click="selectAllComponents(step, false)"
                  >
                    Deselect All
                  </v-btn>
                </div>

                <!-- Draggable Component List -->
                <div
                  v-for="(component, idx) in step.children"
                  :key="component.id"
                  class="mb-3"
                  draggable="true"
                  @dragstart="onDragStart($event, idx)"
                  @dragover.prevent
                  @drop="onDrop($event, step, idx)"
                >
                  <v-card
                    variant="outlined"
                    :class="{ 'bg-grey-lighten-4': !component.included }"
                  >
                    <v-card-text class="d-flex align-center py-3">
                      <v-icon class="mr-3 cursor-grab" color="grey">lucide:grip-vertical</v-icon>
                      <v-checkbox
                        v-model="component.included"
                        hide-details
                        density="compact"
                        class="flex-grow-0"
                      ></v-checkbox>
                      <div class="ml-3 flex-grow-1">
                        <div class="text-body-large font-weight-medium">{{ component.name }}</div>
                        <div class="text-body-small text-grey">{{ component.section_type }}</div>
                      </div>
                      <v-chip size="small" :color="component.included ? 'success' : 'grey'">
                        {{ component.included ? 'Included' : 'Excluded' }}
                      </v-chip>
                    </v-card-text>
                  </v-card>
                </div>

                <div v-if="step.children.length === 0" class="text-center pa-8 text-grey">
                  No components available for this step
                </div>
              </div>
            </div>
          </v-window-item>
        </v-window>
      </v-card-text>

      <!-- Wizard Footer -->
      <v-divider></v-divider>
      <v-card-actions class="pa-4">
        <v-btn
          variant="text"
          @click="closeWizard"
        >
          Cancel
        </v-btn>
        <v-spacer></v-spacer>
        <v-btn
          v-if="currentStepIndex > 0"
          variant="text"
          prepend-icon="lucide:arrow-left"
          @click="currentStepIndex--"
        >
          Previous
        </v-btn>
        <v-btn
          v-if="currentStepIndex < availableSteps.length - 1"
          color="primary"
          append-icon="lucide:arrow-right"
          @click="currentStepIndex++"
        >
          Next
        </v-btn>
        <v-btn
          v-else
          color="success"
          prepend-icon="lucide:save"
          @click="saveConfiguration"
        >
          Save Configuration
        </v-btn>
      </v-card-actions>
    </v-card>

    <!-- New Application Dialog -->
    <v-dialog v-model="newApplicationDialog" max-width="600" persistent>
      <v-card>
        <v-card-title>New Application Type</v-card-title>
        <v-card-text>
          <v-form ref="applicationForm">
            <v-text-field
              v-model="applicationData.name"
              label="Application Name"
              :rules="[v => !!v || 'Required']"
              variant="outlined"
              class="mb-3"
              @input="autoGenerateCode"
            ></v-text-field>
            <v-text-field
              v-model="applicationData.code"
              label="Application Code (Auto-generated)"
              variant="outlined"
              class="mb-3"
              readonly
              hint="Automatically generated from name"
              persistent-hint
            ></v-text-field>
            <v-textarea
              v-model="applicationData.description"
              label="Description"
              variant="outlined"
              rows="3"
              class="mb-3"
            ></v-textarea>
            <v-file-input
              v-model="applicationData.file"
              label="Upload Word Template (.docx) *"
              accept=".docx"
              variant="outlined"
              prepend-icon="lucide:file-type-2"
              show-size
              :rules="[rules.required]"
              hint="Required for document generation"
              persistent-hint
            ></v-file-input>
          </v-form>
        </v-card-text>
        <v-card-actions>
          <v-spacer></v-spacer>
          <v-btn variant="text" @click="newApplicationDialog = false">Cancel</v-btn>
          <v-btn color="primary" @click="createApplication">Create & Configure</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Delete Confirmation Dialog -->
    <v-dialog v-model="deleteConfirmDialog" max-width="500">
      <v-card>
        <v-card-title class="text-headline-medium">
          Confirm Delete
        </v-card-title>
        <v-card-text>
          Are you sure you want to delete application type "{{ applicationToDelete?.name }}"?
          This action cannot be undone.
        </v-card-text>
        <v-card-actions>
          <v-spacer></v-spacer>
          <v-btn variant="text" @click="deleteConfirmDialog = false">Cancel</v-btn>
          <v-btn color="error" @click="confirmDelete">Delete</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Reorder Steps Dialog -->
    <v-dialog v-model="reorderDialog" max-width="600">
      <v-card>
        <v-card-title class="d-flex align-center">
          <v-icon class="mr-2">lucide:move</v-icon>
          Reorder Wizard Steps
        </v-card-title>
        <v-card-text>
          <p class="text-body-medium text-grey mb-4">
            Drag steps to reorder. Coverage and Declarations steps should remain last.
          </p>
          
          <v-list>
            <draggable
              v-model="availableSteps"
              item-key="id"
              handle=".drag-handle"
              @end="onStepReorder"
            >
              <template #item="{ element: step, index }">
                <v-list-item
                  class="mb-2 border rounded"
                  :class="{ 'bg-grey-lighten-4': index >= availableSteps.length - 2 }"
                >
                  <template #prepend>
                    <v-icon class="drag-handle" style="cursor: move">lucide:grip-vertical</v-icon>
                  </template>
                  <v-list-item-title>
                    {{ index + 1 }}. {{ step.name }}
                  </v-list-item-title>
                  <v-list-item-subtitle v-if="index >= availableSteps.length - 2" class="text-body-small">
                    (Should remain last)
                  </v-list-item-subtitle>
                </v-list-item>
              </template>
            </draggable>
          </v-list>
        </v-card-text>
        <v-card-actions>
          <v-spacer></v-spacer>
          <v-btn variant="text" @click="reorderDialog = false">Close</v-btn>
          <v-btn color="primary" @click="saveStepOrder">Save Order</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </v-container>
</template>

<script setup lang="ts">

import { ref, onMounted } from 'vue'
import templateManagementService from '@/services/templateManagementService'
import DynamicStep from '@/views/commercial-applications/steps/DynamicStep.vue'
import draggable from 'vuedraggable'

// State
const loading = ref(true)
const applicationTypes = ref<any[]>([])
const availableSteps = ref<any[]>([])

// Wizard state
const wizardMode = ref(false)
const currentStepIndex = ref(0)
const editingApplication = ref<any>(null)
const previewMode = ref(false)
const previewData = ref<Record<string, any>>({})

// Dialog state
const newApplicationDialog = ref(false)
const deleteConfirmDialog = ref(false)
const reorderDialog = ref(false)
const applicationToDelete = ref<any>(null)
const applicationData = ref({
  name: '',
  code: '',
  description: '',
  file: null
})
const applicationForm = ref(null)

// Drag and drop state
const draggedIndex = ref(null)

// Coverage sections configuration
const coverageSections = ref([
  {
    code: 'property',
    label: '1. Property Coverage',
    description: 'Building, contents, equipment, and property-related coverages',
    enabled: true
  },
  {
    code: 'multi_peril',
    label: '2. Multi-Peril Coverage',
    description: 'CEF, tool floater, and installation floater coverages',
    enabled: true
  },
  {
    code: 'business_interruption',
    label: '3. Business Interruption',
    description: 'ALS and specified limit business income protection',
    enabled: true
  },
  {
    code: 'equipment_breakdown',
    label: '4. Equipment Breakdown',
    description: 'Coverage for mechanical and electrical equipment failures',
    enabled: true
  },
  {
    code: 'crime',
    label: '5. Crime Coverage',
    description: 'Employee dishonesty and crime-related coverages',
    enabled: true
  },
  {
    code: 'liability',
    label: '6. Liability Coverage',
    description: 'CGL, umbrella, and additional liability coverages',
    enabled: true
  },
  {
    code: 'cyber',
    label: '7. Cyber/Privacy Breach',
    description: 'Cyber liability and data breach coverage',
    enabled: true
  },
  {
    code: 'legal',
    label: '8. Legal Advice & Legal Expense',
    description: 'Legal advice and expense coverage',
    enabled: true
  }
])

// Table headers
const tableHeaders = [
  { title: 'Name', key: 'name' },
  { title: 'Code', key: 'code' },
  { title: 'Description', key: 'description' },
  { title: 'Components', key: 'component_count' },
  { title: 'Actions', key: 'actions', sortable: false }
]

// Computed
// currentStep removed (unused)

// Validation rules
const rules = {
  required: (v: any) => !!v || 'Required'
}

// Actions
const loadData = async () => {
  loading.value = true
  try {
    const appTypesRes = await templateManagementService.getApplicationTypes({ is_active: true })
    applicationTypes.value = (appTypesRes as any).application_types || []

    const stepsRes = await templateManagementService.getSections()
    const rawSteps = ((stepsRes as any).steps || []).sort((a: any, b: any) => a.order_priority - b.order_priority)

    const hydratedSteps = await Promise.all(rawSteps.map(async (step: any) => {
      try {
        const childrenRes = await templateManagementService.getSectionComponents(step.id)
        return {
          ...step,
          children: ((childrenRes as any).components || []).map((c: any) => ({ ...c, included: true })),
          included: true
        }
      } catch (e) {
        return { ...step, children: [], included: true }
      }
    }))

    availableSteps.value = hydratedSteps
  } catch (err) {
    console.error("Failed to load data", err)
  } finally {
    loading.value = false
  }
}

const openNewApplicationDialog = () => {
  applicationData.value = {
    name: '',
    code: '',
    description: '',
    file: null
  }
  newApplicationDialog.value = true
}

const autoGenerateCode = () => {
  if (applicationData.value.name) {
    // Convert to snake_case: lowercase, replace spaces/special chars with underscores
    applicationData.value.code = applicationData.value.name
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '_')
      .replace(/^_+|_+$/g, '') // Remove leading/trailing underscores
  }
}

const createApplication = async () => {
  if (!applicationData.value.name || !applicationData.value.code) {
    alert('Please provide application name')
    return
  }
  
  if (!applicationData.value.file) {
    alert('Please upload a Word template file. This is required for document generation.')
    return
  }

  try {
    const formData = new FormData()
    formData.append('name', applicationData.value.name)
    formData.append('code', applicationData.value.code)
    formData.append('description', applicationData.value.description || '')
    formData.append('enabled_components', JSON.stringify([]))  // Required field - start with empty array

    // v-file-input returns File object directly, not an array
    if (applicationData.value.file) {
      formData.append('template_file', applicationData.value.file as File)
    }

    const response = await templateManagementService.createApplicationType(formData as any)
    
    newApplicationDialog.value = false
    await loadData()
    
    // Open wizard for newly created application
    const newApp = applicationTypes.value.find((a: any) => a.id === (response as any).id)
    if (newApp) {
      editApplication(newApp)
    }
  } catch (error) {
    const err = error as any
    console.error('Failed to create application:', error)
    alert('Failed to create: ' + (err.response?.data?.message || err.message))
  }
}

const editApplication = (app: any) => {
  editingApplication.value = app
  
  // Reset all steps to default (all included)
  availableSteps.value.forEach(step => {
    step.included = true
    if (step.children) {
      step.children.forEach((c: any) => c.included = true)
    }
  })
  
  // Reset coverage sections to default (all enabled)
  coverageSections.value.forEach((c: any) => c.enabled = true)
  
  // Apply coverage configuration if available
  console.log('Loading application:', app.name, 'available_coverages:', app.available_coverages)
  if (app.available_coverages && app.available_coverages.length > 0) {
    // First disable all, then enable only those in the configuration
    coverageSections.value.forEach((c: any) => c.enabled = false)
    app.available_coverages.forEach((code: any) => {
      const coverage = coverageSections.value.find(c => c.code === code)
      if (coverage) coverage.enabled = true
    })
  } else if (app.available_coverages !== null && app.available_coverages !== undefined) {
    // Empty array means explicitly no coverages selected
    console.log('Empty coverage array - disabling all')
    coverageSections.value.forEach((c: any) => c.enabled = false)
  }
  
  // Apply existing configuration if available
  if (app.enabled_components && app.enabled_components.length > 0) {
    const enabledIds = new Set(app.enabled_components)
    availableSteps.value.forEach(step => {
      const hasEnabledComponents = step.children?.some((c: any) => enabledIds.has(c.id))
      step.included = hasEnabledComponents
      
      if (step.children) {
        step.children.forEach((comp: any) => {
          comp.included = enabledIds.has(comp.id)
        })
      }
    })
  }
  
  // Apply component order from wizard_config if available
  if (app.wizard_config?.steps) {
    app.wizard_config.steps.forEach((configStep: any) => {
      const step = availableSteps.value.find((s: any) => s.id === configStep.step_id)
      if (step && configStep.components) {
        // Reorder children based on wizard_config
        const orderedChildren: any[] = []
        configStep.components.forEach((compId: any) => {
          const comp = step.children.find((c: any) => c.id === compId)
          if (comp) orderedChildren.push(comp)
        })
        // Add any remaining children not in config
        step.children.forEach((c: any) => {
          if (!orderedChildren.includes(c)) {
            orderedChildren.push(c)
          }
        })
        step.children = orderedChildren
      }
    })
  }
  
  currentStepIndex.value = 0
  previewMode.value = false
  wizardMode.value = true
}

const closeWizard = () => {
  wizardMode.value = false
  editingApplication.value = null
  previewMode.value = false
  previewData.value = {}
}

const togglePreviewMode = () => {
  previewMode.value = !previewMode.value
}

const getCoverageConfiguration = () => {
  // Return current coverage configuration for preview
  return coverageSections.value
    .filter((c: any) => c.enabled)
    .map((c: any) => c.code)
}

const onStepToggle = (step: any) => {
  if (step.children) {
    step.children.forEach((c: any) => c.included = step.included)
  }
}

const selectAllComponents = (step: any, value: any) => {
  if (step.children) {
    step.children.forEach((c: any) => c.included = value)
  }
}

const isCoverageScheduleStep = (step: any) => {
  // Check if the step itself is the coverage schedule
  if (step.code === 'commercial_coverage_schedule' || step.name === 'Schedule of Coverage') {
    return true
  }
  // Check if any of the step's children (components) is the coverage schedule
  if (step.children && step.children.length > 0) {
    return step.children.some((child: any) => 
      child.code === 'commercial_coverage_schedule' || child.name === 'Schedule of Coverage'
    )
  }
  return false
}

const selectAllCoverages = (value: any) => {
  coverageSections.value.forEach((c: any) => c.enabled = value)
}

const onDragStart = (evt: any, index: any) => {
  draggedIndex.value = index
  evt.dataTransfer.effectAllowed = 'move'
}

const onDrop = (_evt: any, step: any, targetIndex: any) => {
  if (draggedIndex.value === null) return
  
  const items = [...step.children]
  const draggedItem = items[draggedIndex.value]
  items.splice(draggedIndex.value, 1)
  items.splice(targetIndex, 0, draggedItem)
  
  step.children = items
  draggedIndex.value = null
}

const saveConfiguration = async () => {
  try {
    const enabledComponents: any[] = []
    availableSteps.value.forEach((step: any) => {
      if (step.included && step.children) {
        step.children.forEach((comp: any) => {
          if (comp.included) {
            enabledComponents.push(comp.id)
          }
        })
      }
    })

    const wizardConfig = {
      steps: availableSteps.value
        .filter(step => step.included)
        .map((step: any) => ({
          step_id: step.id,
          name: step.name,
          components: step.children
            ?.filter((c: any) => c.included)
            .map((c: any) => c.id) || []
        }))
    }
    
    // Collect enabled coverage sections
    const availableCoverages = coverageSections.value
      .filter(c => c.enabled)
      .map(c => c.code)

    console.log('Saving coverage configuration:', availableCoverages)

    await templateManagementService.updateApplicationType((editingApplication.value as any).id, {
      enabled_components: enabledComponents,
      wizard_config: wizardConfig,
      available_coverages: availableCoverages
    } as any)

    alert('Configuration saved successfully!')
    await loadData()
    closeWizard()
  } catch (error) {
    const err = error as any
    console.error('Failed to save configuration:', error)
    alert('Failed to save configuration: ' + (err.response?.data?.message || err.message))
  }
}

const generatePlaceholderReference = async (app: any) => {
  try {
    const response = await templateManagementService.generatePlaceholderReference(app.id)
    
    // Download the file
    const blob = new Blob([response], { type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' })
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${app.code}_placeholder_reference.docx`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
  }
  catch (error) {
    const err = error as any
    console.error('Failed to generate placeholder reference:', error)
    alert('Failed to generate reference: ' + (err.response?.data?.message || err.message))
  }
}

const deleteApplication = (app: any) => {
  applicationToDelete.value = app
  deleteConfirmDialog.value = true
}

const confirmDelete = async () => {
  try {
    await templateManagementService.deleteApplicationType((applicationToDelete.value as any).id)
    deleteConfirmDialog.value = false
    applicationToDelete.value = null
    await loadData()
  } catch (error) {
    const err = error as any
    console.error('Failed to delete application:', error)
    alert('Failed to delete: ' + (err.response?.data?.message || err.message))
  }
}

// Step Reordering
const onStepReorder = () => {
  // Visual feedback - order updated in UI via v-model
  console.log('Steps reordered')
}

const saveStepOrder = async () => {
  try {
    // Update order_priority for each step based on new position
    const updates = availableSteps.value.map((step: any, index: number) => ({
      id: step.id,
      order_priority: (index + 1) * 10  // Use multiples of 10 for future insertions
    }))
    
    // Save each step's new order
    await Promise.all(updates.map((update: any) =>
      templateManagementService.updateSection(update.id, { order_priority: update.order_priority } as any)
    ))
    
    reorderDialog.value = false
    alert('Step order saved successfully!')
  } catch (error) {
    const err = error as any
    console.error('Failed to save step order:', error)
    alert('Failed to save step order: ' + (err.response?.data?.message || err.message))
  }
}

onMounted(loadData)
</script>

<style scoped>
.cursor-grab {
  cursor: grab;
}

.cursor-grab:active {
  cursor: grabbing;
}

.preview-container {
  border: 2px dashed #e0e0e0;
  border-radius: 8px;
  padding: 16px;
  background-color: #fafafa;
}
</style>

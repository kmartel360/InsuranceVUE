<template>
  <v-container fluid class="pa-6">
    <!-- List View -->
    <v-card v-if="!wizardMode">
      <v-card-title class="d-flex align-center pa-4 bg-grey-lighten-4">
        <v-icon class="mr-2" color="secondary">ri-settings-3-line</v-icon>
        <span class="text-h6">Application Type Builder</span>
        <v-spacer></v-spacer>
        <v-btn
          color="primary"
          variant="text"
          prepend-icon="ri-add-line"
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
              icon="ri-file-text-line"
              size="small"
              variant="text"
              color="info"
              @click="generatePlaceholderReference(item)"
              title="Generate Placeholder Reference"
            ></v-btn>
            <v-btn
              icon="ri-pencil-line"
              size="small"
              variant="text"
              @click="editApplication(item)"
            ></v-btn>
            <v-btn
              icon="ri-delete-bin-line"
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
        <v-icon class="mr-2" color="secondary">ri-pencil-ruler-2-line</v-icon>
        <span class="text-h6">Configure: {{ editingApplication?.name }}</span>
        <v-spacer></v-spacer>
        <v-btn
          color="primary"
          variant="text"
          prepend-icon="ri-eye-line"
          @click="togglePreviewMode"
        >
          {{ previewMode ? 'Exit Preview' : 'Preview Mode' }}
        </v-btn>
        <v-btn
          variant="text"
          prepend-icon="ri-close-line"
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
            <v-icon v-if="step.included" size="small" class="mr-1" color="success">ri-checkbox-circle-fill</v-icon>
            <v-icon v-else size="small" class="mr-1" color="grey">ri-checkbox-blank-circle-line</v-icon>
            {{ step.name }}
          </v-tab>
        </v-tabs>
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
                <h2 class="text-h4 mb-1">{{ step.name }}</h2>
                <p class="text-caption text-grey">{{ step.description }}</p>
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
                :initialSections="step.children.filter(c => c.included)"
              />
            </div>

            <!-- Builder Mode: Component Selection -->
            <div v-else>
              <v-alert v-if="!step.included" type="info" variant="tonal" class="mb-4">
                This step is excluded. Enable it to configure components.
              </v-alert>

              <div v-else>
                <div class="d-flex align-center mb-4">
                  <h3 class="text-h6">Components</h3>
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
                      <v-icon class="mr-3 cursor-grab" color="grey">ri-draggable</v-icon>
                      <v-checkbox
                        v-model="component.included"
                        hide-details
                        density="compact"
                        class="flex-grow-0"
                      ></v-checkbox>
                      <div class="ml-3 flex-grow-1">
                        <div class="text-body-1 font-weight-medium">{{ component.name }}</div>
                        <div class="text-caption text-grey">{{ component.section_type }}</div>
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
          prepend-icon="ri-arrow-left-line"
          @click="currentStepIndex--"
        >
          Previous
        </v-btn>
        <v-btn
          v-if="currentStepIndex < availableSteps.length - 1"
          color="primary"
          append-icon="ri-arrow-right-line"
          @click="currentStepIndex++"
        >
          Next
        </v-btn>
        <v-btn
          v-else
          color="success"
          prepend-icon="ri-save-line"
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
            ></v-text-field>
            <v-text-field
              v-model="applicationData.code"
              label="Application Code"
              :rules="[v => !!v || 'Required']"
              variant="outlined"
              class="mb-3"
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
              label="Upload Word Template (.docx)"
              accept=".docx"
              variant="outlined"
              prepend-icon="ri-file-word-line"
              show-size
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
        <v-card-title class="text-h5">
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
  </v-container>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import templateManagementService from '@/services/templateManagementService'
import DynamicStep from '@/views/commercial-applications/steps/DynamicStep.vue'

// State
const loading = ref(true)
const applicationTypes = ref([])
const availableSteps = ref([])

// Wizard state
const wizardMode = ref(false)
const currentStepIndex = ref(0)
const editingApplication = ref(null)
const previewMode = ref(false)
const previewData = ref({})

// Dialog state
const newApplicationDialog = ref(false)
const deleteConfirmDialog = ref(false)
const applicationToDelete = ref(null)
const applicationData = ref({
  name: '',
  code: '',
  description: '',
  file: null
})
const applicationForm = ref(null)

// Drag and drop state
const draggedIndex = ref(null)

// Table headers
const tableHeaders = [
  { title: 'Name', key: 'name' },
  { title: 'Code', key: 'code' },
  { title: 'Description', key: 'description' },
  { title: 'Components', key: 'component_count' },
  { title: 'Actions', key: 'actions', sortable: false }
]

// Computed
const currentStep = computed(() => availableSteps.value[currentStepIndex.value])

// Actions
const loadData = async () => {
  loading.value = true
  try {
    const appTypesRes = await templateManagementService.getApplicationTypes()
    applicationTypes.value = appTypesRes.application_types || []

    const stepsRes = await templateManagementService.getSections()
    const rawSteps = (stepsRes.steps || []).sort((a, b) => a.order_priority - b.order_priority)

    const hydratedSteps = await Promise.all(rawSteps.map(async (step) => {
      try {
        const childrenRes = await templateManagementService.getSectionComponents(step.id)
        return {
          ...step,
          children: (childrenRes.components || []).map(c => ({ ...c, included: true })),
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

const createApplication = async () => {
  if (!applicationData.value.name || !applicationData.value.code) return

  try {
    const formData = new FormData()
    formData.append('name', applicationData.value.name)
    formData.append('code', applicationData.value.code)
    formData.append('description', applicationData.value.description || '')
    formData.append('enabled_components', JSON.stringify([]))  // Required field - start with empty array

    if (applicationData.value.file && applicationData.value.file.length > 0) {
      formData.append('template_file', applicationData.value.file[0])
    }

    const response = await templateManagementService.createApplicationType(formData)
    
    newApplicationDialog.value = false
    await loadData()
    
    // Open wizard for newly created application
    const newApp = applicationTypes.value.find(a => a.id === response.application_type.id)
    if (newApp) {
      editApplication(newApp)
    }
  } catch (error) {
    console.error('Failed to create application:', error)
    alert('Failed to create: ' + (error.response?.data?.message || error.message))
  }
}

const editApplication = (app) => {
  editingApplication.value = app
  
  // Reset all steps to default (all included)
  availableSteps.value.forEach(step => {
    step.included = true
    if (step.children) {
      step.children.forEach(c => c.included = true)
    }
  })
  
  // Apply existing configuration if available
  if (app.enabled_components && app.enabled_components.length > 0) {
    const enabledIds = new Set(app.enabled_components)
    availableSteps.value.forEach(step => {
      const hasEnabledComponents = step.children?.some(c => enabledIds.has(c.id))
      step.included = hasEnabledComponents
      
      if (step.children) {
        step.children.forEach(comp => {
          comp.included = enabledIds.has(comp.id)
        })
      }
    })
  }
  
  // Apply component order from wizard_config if available
  if (app.wizard_config?.steps) {
    app.wizard_config.steps.forEach(configStep => {
      const step = availableSteps.value.find(s => s.id === configStep.step_id)
      if (step && configStep.components) {
        // Reorder children based on wizard_config
        const orderedChildren = []
        configStep.components.forEach(compId => {
          const comp = step.children.find(c => c.id === compId)
          if (comp) orderedChildren.push(comp)
        })
        // Add any remaining children not in config
        step.children.forEach(c => {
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

const onStepToggle = (step) => {
  if (step.children) {
    step.children.forEach(c => c.included = step.included)
  }
}

const selectAllComponents = (step, value) => {
  if (step.children) {
    step.children.forEach(c => c.included = value)
  }
}

const onDragStart = (evt, index) => {
  draggedIndex.value = index
  evt.dataTransfer.effectAllowed = 'move'
}

const onDrop = (evt, step, targetIndex) => {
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
    const enabledComponents = []
    availableSteps.value.forEach(step => {
      if (step.included && step.children) {
        step.children.forEach(comp => {
          if (comp.included) {
            enabledComponents.push(comp.id)
          }
        })
      }
    })

    const wizardConfig = {
      steps: availableSteps.value
        .filter(step => step.included)
        .map(step => ({
          step_id: step.id,
          name: step.name,
          components: step.children
            ?.filter(c => c.included)
            .map(c => c.id) || []
        }))
    }

    await templateManagementService.updateApplicationType(editingApplication.value.id, {
      enabled_components: enabledComponents,
      wizard_config: wizardConfig
    })

    alert('Configuration saved successfully!')
    await loadData()
    closeWizard()
  } catch (error) {
    console.error('Failed to save configuration:', error)
    alert('Failed to save configuration: ' + (error.response?.data?.message || error.message))
  }
}

const generatePlaceholderReference = async (app) => {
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
    console.error('Failed to generate placeholder reference:', error)
    alert('Failed to generate reference: ' + (error.response?.data?.message || error.message))
  }
}

const deleteApplication = (app) => {
  applicationToDelete.value = app
  deleteConfirmDialog.value = true
}

const confirmDelete = async () => {
  try {
    await templateManagementService.deleteApplicationType(applicationToDelete.value.id)
    deleteConfirmDialog.value = false
    applicationToDelete.value = null
    await loadData()
  } catch (error) {
    console.error('Failed to delete application:', error)
    alert('Failed to delete: ' + (error.response?.data?.message || error.message))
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

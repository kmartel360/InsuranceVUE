<template>
  <v-container fluid class="pa-6">
    <v-card v-if="loading" class="d-flex justify-center align-center" height="400">
        <v-progress-circular indeterminate color="primary" />
    </v-card>

    <v-card v-else>
      <!-- Mode Toggle Header -->
      <v-card-title class="d-flex align-center pa-4 bg-grey-lighten-4">
        <v-icon class="mr-2" color="secondary">lucide:ruler</v-icon>
        <span class="text-headline-small">Wizard Visual Editor</span>
        <v-spacer />
        <v-btn
            color="primary"
            variant="text"
            prepend-icon="lucide:eye"
            @click="togglePreviewMode"
        >
            {{ previewMode ? 'Exit Preview' : 'Preview Mode' }}
        </v-btn>
      </v-card-title>

      <v-divider />

      <!-- Tabs Header -->
      <div class="d-flex align-center bg-grey-lighten-5">
          <v-tabs v-model="currentStep" show-arrows grow color="primary">
             <v-tab
                v-for="(step, index) in steps"
                :key="step.id"
                :value="index + 1"
             >
                {{ step.name }}
             </v-tab>
          </v-tabs>
           <v-btn icon="lucide:plus" variant="text" color="success" class="ml-2" @click="openStepDialog()" title="Add Step" />
      </div>

      <v-divider />

      <!-- Step Content Area -->
      <v-card-text class="pa-6 position-relative" style="min-height: 500px">
         <!-- Active Step Editor -->
         <v-window v-model="currentStep">
            <v-window-item 
                v-for="(step, index) in steps" 
                :key="step.id" 
                :value="index + 1"
            >
                <!-- Step Toolbar -->
                <div class="d-flex justify-space-between align-center mb-6">
                    <div>
                        <h2 class="text-headline-large mb-1">{{ step.name }}</h2>
                        <p class="text-body-small text-grey">{{ step.description }}</p>
                    </div>
                    <div>
                        <v-btn size="small" variant="text" prepend-icon="lucide:pencil" @click="openStepDialog(step)">Edit Step</v-btn>
                        <v-btn size="small" variant="text" prepend-icon="lucide:trash-2" color="error" @click="deleteStep(step)">Delete Step</v-btn>
                    </div>
                </div>

                <!-- Drop Zone Overlay -->
                <div 
                    class="drop-zone pa-6 border-dashed rounded mb-4"
                    :class="{'drag-over': isDragOver}"
                    @dragover.prevent="isDragOver = true"
                    @dragleave="isDragOver = false"
                    @drop="onDrop($event, step)"
                >
                    <div v-if="isDragOver" class="d-flex flex-column align-center text-primary">
                        <v-icon size="large" class="mb-2">lucide:download</v-icon>
                        <h3 class="text-headline-small">Drop Component Here</h3>
                    </div>

                    <!-- Dynamic Step Content -->
                    <DynamicStep
                        :stepConfig="step"
                        :model-value="previewData[step.id] || (previewData[step.id] = {})" 
                        :isBuilderMode="!previewMode"
                        :initialSections="step.children" 
                        @remove-section="(form) => unlinkForm(step, form)"
                        @edit-section="openFormDialog"
                    />
                    
                    <div v-if="!isDragOver && !previewMode" class="text-center mt-4">
                        <v-btn variant="tonal" prepend-icon="lucide:plus" @click="drawer = true">Add Component from Library</v-btn>
                    </div>
                </div>
            </v-window-item>
         </v-window>
      </v-card-text>
    </v-card>

    <!-- Right Drawer: Component Library -->
    <v-navigation-drawer
        v-model="drawer"
        location="right"
        width="350"
        temporary
        scrim="false"
        class="elevation-3"
    >
        <v-toolbar density="compact" title="Component Library">
             <v-btn icon="lucide:x" @click="drawer = false" />
        </v-toolbar>
        
        <v-divider />
        
        <div class="pa-4">
            <v-text-field
                v-model="searchQuery"
                prepend-inner-icon="lucide:search"
                label="Search components..."
                density="compact"
                hide-details
                variant="outlined"
                class="mb-4"
            />
            
            <div 
                v-for="form in filteredForms" 
                :key="form.id" 
                class="mb-3"
                draggable="true"
                @dragstart="onDragStart($event, form)"
            >
                <v-card 
                    variant="outlined" 
                    class="cursor-grab hover-elevate"
                    @dblclick="linkFormToStep(form, activeStep)"
                >
                    <v-card-text class="py-2 px-3 d-flex align-center">
                         <v-icon :icon="form.icon || 'lucide:file-text'" size="small" class="mr-3 text-grey" />
                         <div class="flex-grow-1">
                             <div class="text-body-medium font-weight-medium">{{ form.name }}</div>
                             <div class="text-body-small text-grey">{{ form.section_type }}</div>
                         </div>
                         <div class="d-flex">
                             <v-btn icon="lucide:pencil" size="x-small" variant="text" color="grey-darken-1" class="mr-1" @click.stop="openFormDialog(form)" title="Edit definition" />
                             <v-btn icon="lucide:circle-plus" size="small" variant="text" color="primary" @click.stop="linkFormToStep(form, activeStep)" title="Add to step" />
                         </div>
                    </v-card-text>
                </v-card>
            </div>
            
             <v-btn block class="mt-4" variant="outlined" prepend-icon="lucide:plus" @click="openFormDialog()">Create New Component</v-btn>
        </div>
    </v-navigation-drawer>

    <!-- Dialogs -->
    <!-- (Reusing existing dialog logic from sections.vue essentially) -->
     <!-- Step Dialog -->
    <v-dialog v-model="stepDialog" max-width="500">
        <v-card>
            <v-card-title>{{ editMode ? 'Edit Step' : 'New Step' }}</v-card-title>
            <v-card-text>
                <v-form ref="editForm">
                    <v-text-field 
                      v-model="stepData.name" 
                      label="Name" 
                      :rules="[v => !!v || 'Required']"
                      @input="autoGenerateStepCode"
                    />
                    <v-text-field 
                      v-model="stepData.description" 
                      label="Description"
                      hint="Optional description of this step"
                      persistent-hint
                    />
                    <v-text-field 
                      v-if="editMode"
                      v-model="stepData.code" 
                      label="Code (Auto-generated)" 
                      readonly
                      hint="Cannot be changed after creation"
                      persistent-hint
                    />
                    <v-alert v-else type="info" variant="tonal" density="compact" class="mt-3">
                      Code will be auto-generated from name. Step will be inserted before Coverage and Declarations.
                    </v-alert>
                </v-form>
            </v-card-text>
             <v-card-actions>
                <v-spacer />
                <v-btn variant="text" @click="stepDialog = false">Cancel</v-btn>
                <v-btn color="primary" @click="saveStep">Save</v-btn>
            </v-card-actions>
        </v-card>
    </v-dialog>

    <!-- Create Component Dialog -->
    <v-dialog v-model="componentDialog" max-width="900" persistent>
        <v-card>
            <v-card-title class="d-flex align-center">
                {{ componentData.id ? 'Edit Component' : 'Create New Component' }}
                <v-spacer />
                <v-btn icon="lucide:x" variant="text" @click="componentDialog = false" />
            </v-card-title>
            <v-card-text>
                <v-row>
                    <v-col cols="12" md="6">
                        <v-text-field v-model="componentData.name" label="Component Name" variant="outlined" density="compact" />
                    </v-col>
                    <v-col cols="12" md="6">
                        <v-text-field v-model="componentData.code" label="Code (Auto-generated if empty)" variant="outlined" density="compact" :disabled="!!componentData.id" />
                    </v-col>
                    <v-col cols="12" md="6">
                        <v-select 
                            v-model="componentData.section_type" 
                            label="Type" 
                            :items="['form', 'form_group', 'table', 'checkbox_group', 'repeater']"
                            variant="outlined" 
                            density="compact" 
                        />
                    </v-col>
                    <v-col cols="12">
                         <v-divider class="mb-4" />
                         <div class="d-flex align-center mb-2">
                            <span class="text-body-large">Fields</span>
                            <v-spacer />
                            <v-btn size="small" prepend-icon="lucide:plus" color="secondary" @click="addFieldToComponent">Add Field</v-btn>
                         </div>
                         
                         <v-table density="compact" class="border">
                            <thead>
                                <tr>
                                    <th style="width: 18%">Label</th>
                                    <th style="width: 14%">Name (Key)</th>
                                    <th style="width: 12%">Type</th>
                                    <th style="width: 12%">Options (CSV)</th>
                                    <th style="width: 8%">Width</th>
                                    <th style="width: 7%">Required</th>
                                    <th style="width: 12%">Visibility</th>
                                    <th style="width: 8%">Sort</th>
                                    <th style="width: 9%">Actions</th>
                                </tr>
                            </thead>
                            <tbody>
                                <template v-for="(field, idx) in componentData.field_schema.fields" :key="idx">
                                    <tr>
                                        <td>
                                            <v-text-field 
                                                v-model="field.label" 
                                                density="compact" 
                                                variant="plain" 
                                                hide-details 
                                                placeholder="Label"
                                                @update:model-value="v => field.name = v.toLowerCase().replace(/[^a-z0-9]/g, '_')" 
                                            />
                                        </td>
                                        <td><v-text-field v-model="field.name" density="compact" variant="plain" hide-details /></td>
                                        <td>
                                            <v-select 
                                                v-model="field.type" 
                                                :items="fieldTypes" 
                                                density="compact" 
                                                variant="plain" 
                                                hide-details 
                                            />
                                        </td>
                                        <td>
                                            <v-text-field 
                                                v-if="['select','radio'].includes(field.type)"
                                                v-model="field.optionsStr" 
                                                density="compact" 
                                                variant="plain" 
                                                hide-details 
                                                placeholder="Opt1, Opt2"
                                            />
                                            <span v-else class="text-body-small text-grey">N/A</span>
                                        </td>
                                        <td>
                                            <v-select 
                                                v-model="field.md" 
                                                :items="[2,3,4,6,12]" 
                                                density="compact" 
                                                variant="plain" 
                                                hide-details 
                                            />
                                        </td>
                                        <td><v-checkbox v-model="field.required" density="compact" hide-details /></td>
                                        <td>
                                            <v-chip 
                                                v-if="field.conditional" 
                                                size="small" 
                                                color="warning" 
                                                variant="tonal"
                                                class="text-body-small"
                                                @click="field.showConditions = !field.showConditions"
                                            >
                                                <v-icon size="x-small" start>lucide:eye-off</v-icon>
                                                Conditional
                                            </v-chip>
                                            <v-btn 
                                                v-else
                                                size="x-small" 
                                                variant="text" 
                                                prepend-icon="lucide:plus"
                                                @click="addCondition(field)"
                                            >
                                                Add Rule
                                            </v-btn>
                                        </td>
                                        <td>
                                            <v-btn 
                                                icon="lucide:chevron-up" 
                                                size="x-small" 
                                                variant="text" 
                                                color="grey-darken-1" 
                                                :disabled="idx === 0"
                                                @click="moveFieldUp(idx)" 
                                                title="Move Up"
                                            />
                                            <v-btn 
                                                icon="lucide:chevron-down" 
                                                size="x-small" 
                                                variant="text" 
                                                color="grey-darken-1" 
                                                :disabled="idx === componentData.field_schema.fields.length - 1"
                                                @click="moveFieldDown(idx)" 
                                                title="Move Down"
                                            />
                                        </td>
                                        <td>
                                            <v-btn icon="lucide:trash-2" size="small" variant="text" color="error" @click="removeFieldFromComponent(idx)" />
                                        </td>
                                    </tr>
                                    <!-- Conditional Visibility Configuration Row -->
                                    <tr v-if="field.conditional && field.showConditions">
                                        <td colspan="9" class="pa-3" style="background-color: #f5f5f5;">
                                            <div class="d-flex align-center gap-2">
                                                <v-icon size="small" color="warning">lucide:eye-off</v-icon>
                                                <span class="text-body-small font-weight-bold">Show this field only when:</span>
                                                
                                                <v-select
                                                    v-model="field.conditional.field"
                                                    :items="getAvailableFields(idx)"
                                                    label="Field"
                                                    density="compact"
                                                    variant="outlined"
                                                    hide-details
                                                    style="max-width: 200px;"
                                                />
                                                
                                                <v-select
                                                    v-model="field.conditional.operator"
                                                    :items="[
                                                        { title: 'Equals', value: 'equals' },
                                                        { title: 'Not Equals', value: 'not_equals' },
                                                        { title: 'Is True/Yes', value: 'truthy' },
                                                        { title: 'Is False/No', value: 'falsy' }
                                                    ]"
                                                    label="Operator"
                                                    density="compact"
                                                    variant="outlined"
                                                    hide-details
                                                    style="max-width: 150px;"
                                                />
                                                
                                                <v-text-field
                                                    v-if="!['truthy', 'falsy'].includes(field.conditional.operator)"
                                                    v-model="field.conditional.value"
                                                    label="Value"
                                                    density="compact"
                                                    variant="outlined"
                                                    hide-details
                                                    style="max-width: 150px;"
                                                    placeholder="e.g., Yes, No"
                                                />
                                                
                                                <v-btn
                                                    icon="lucide:trash-2"
                                                    size="small"
                                                    variant="text"
                                                    color="error"
                                                    @click="removeCondition(field)"
                                                    title="Remove condition"
                                                />
                                            </div>
                                        </td>
                                    </tr>
                                </template>
                                <tr v-if="componentData.field_schema.fields.length === 0">
                                    <td colspan="9" class="text-center text-grey">No fields. Click 'Add Field' to start.</td>
                                </tr>
                            </tbody>
                         </v-table>
                    </v-col>
                </v-row>
            </v-card-text>
            <v-card-actions>
                <v-spacer />
                <v-btn variant="text" @click="componentDialog = false">Cancel</v-btn>
                <v-btn color="success" @click="saveComponent">{{ componentData.id ? 'Save Changes' : 'Create Component' }}</v-btn>
            </v-card-actions>
        </v-card>
    </v-dialog>

  </v-container>
</template>

<script setup lang="ts">

import { ref, computed, onMounted } from 'vue'
import templateManagementService from '@/services/templateManagementService'
import DynamicStep from '@/views/commercial-applications/steps/DynamicStep.vue'

// State
const currentStep = ref(1)
const steps = ref<any[]>([])
const forms = ref<any[]>([]) // Component Library
const loading = ref(true)
const drawer = ref(false)
const previewMode = ref(false)
const searchQuery = ref('')
const isDragOver = ref(false)
const previewData = ref<Record<string,any>>({})

// Component Creation State
const componentDialog = ref(false)
const componentData = ref<Record<string,any>>({
    name: '',
    code: '',
    section_type: 'form',
    field_schema: { fields: [] as any[] }
})
const fieldTypes = [
    { title: 'Text', value: 'text' },
    { title: 'Number', value: 'number' },
    { title: 'Currency', value: 'currency' },
    { title: 'Date', value: 'date' },
    { title: 'Email', value: 'email' },
    { title: 'Phone', value: 'tel' },
    { title: 'Checkbox', value: 'checkbox' },
    { title: 'Switch', value: 'switch' },
    { title: 'Select', value: 'select' },
    { title: 'Radio Group', value: 'radio' },
    { title: 'Textarea', value: 'textarea' },
    { title: 'Label (Display Text Only)', value: 'label' },
]

// Edit State
const stepDialog = ref(false)
const editMode = ref(false)
const stepData = ref<Record<string,any>>({})
const editForm = ref(null)

// Computed
const activeStep = computed(() => steps.value[currentStep.value - 1])

const filteredForms = computed(() => {
    if (!searchQuery.value) return forms.value
    const q = searchQuery.value.toLowerCase()
    return forms.value.filter(f => f.name.toLowerCase().includes(q) || f.code.toLowerCase().includes(q))
})

// Actions
const loadData = async () => {
  loading.value = true
  try {
    const stepsRes = await templateManagementService.getSections()
    const formsRes = await templateManagementService.getComponents()
    
    // Process steps and fetch their children immediately for standard view
    const rawSteps = ((stepsRes as any).steps || []).sort((a: any,b: any) => a.order_priority - b.order_priority)
    const formsList = (formsRes as any).components || []
    
    // Hydrate steps with children (N+1 query but needed for this detailed view)
    // Parallelizing
    const hydratedSteps = await Promise.all(rawSteps.map(async (step: any) => {
        try {
            const childrenRes = await templateManagementService.getSectionComponents(step.id)
            return {
                ...step,
                children: (childrenRes as any).components || []
            }
        } catch (e) {
            return { ...step, children: [] }
        }
    }))
    
    steps.value = hydratedSteps
    forms.value = formsList
    
  } catch (err) {
    console.error("Layout load failed", err)
  } finally {
    loading.value = false
  }
}

// Drag & Drop
const onDragStart = (evt: any, form: any) => {
  evt.dataTransfer.dropEffect = 'copy'
  evt.dataTransfer.effectAllowed = 'copy'
  evt.dataTransfer.setData('formId', form.id)
}

const onDrop = async (evt: any, step: any) => {
  isDragOver.value = false
  const formId = parseInt(evt.dataTransfer.getData('formId'))
  if (formId) {
    const form = forms.value.find(f => f.id === formId)
    if (form) await linkFormToStep(form, step)
  }
}

const linkFormToStep = async (form: any, step: any) => {
  try {
    await templateManagementService.linkComponent(step.id, form.id, {
      order_position: (step.children?.length || 0) + 1,
      is_required: false
    } as any)
    await loadData() // Refresh full tree
  } catch (err) {
    console.error("Link failed", err)
  }
}

const unlinkForm = async (step: any, form: any) => {
    if (!confirm(`Remove "${form.name}"?`)) return
    try {
        await templateManagementService.unlinkComponent(step.id, form.id)
        await loadData()
    } catch (e) {
        console.error(e)
    }
}

// Steps Management
const openFormDialog = (existingComponent = null) => {
    if (existingComponent) {
        componentData.value = JSON.parse(JSON.stringify(existingComponent))
        // Ensure schema structure
        if (!componentData.value.field_schema) {
            componentData.value.field_schema = { version: '1.0', fields: [] }
        }
        // Hydrate UI helpers
        componentData.value.field_schema.fields.forEach((f: any) => {
            if (Array.isArray(f.options)) {
                f.optionsStr = f.options.join(', ')
            }
        })
    } else {
        // Reset form data
        componentData.value = {
            name: '',
            code: '',
            description: '',
            section_type: 'form',
            field_schema: {
                version: '1.0',
                fields: [] as any[]
            }
        }
    }
    componentDialog.value = true
}

const saveComponent = async () => {
    if (!componentData.value.name) return
    
    // Auto-generate code if empty
    if (!componentData.value.code) {
        componentData.value.code = 'commercial_' + componentData.value.name.toLowerCase().replace(/[^a-z0-9]/g, '_')
    }
    
    // Ensure schema type matches
    if (componentData.value.section_type === 'checkbox_group') {
        componentData.value.field_schema.type = 'checkbox_group'
    } else {
        componentData.value.field_schema.type = 'form_group'
    }

    // Process options and clean up UI-only properties
    componentData.value.field_schema.fields.forEach((f: any) => {
        if (f.optionsStr) {
            f.options = f.optionsStr.split(',').map((s: any) => s.trim()).filter((s: any) => s)
        }
        // Remove UI helpers
        delete f.optionsStr
        delete f.showConditions
        
        // Set default operator if not specified
        if (f.conditional && !f.conditional.operator) {
            f.conditional.operator = 'equals'
        }
    })

    // CONSTANT payload construction to avoid sending read-only fields
    const payload = {
        name: componentData.value.name,
        code: componentData.value.code,
        section_type: componentData.value.section_type,
        description: componentData.value.description || '',
        field_schema: componentData.value.field_schema,
        default_props: componentData.value.default_props || {},
        placeholder_map: componentData.value.placeholder_map || {},
        is_active: componentData.value.is_active !== false, // default true
        icon: componentData.value.icon || null,
        vue_component_name: componentData.value.vue_component_name || null
    }

    try {
        if (componentData.value.id) {
            await templateManagementService.updateComponent(componentData.value.id, payload)
        } else {
            await templateManagementService.createComponent(payload)
        }
        componentDialog.value = false
        loadData() // Refresh list
    } catch (e) {
        const err = e as any
        console.error("Failed to save component", e)
        alert("Failed to save component: " + (JSON.stringify(err.response?.data?.errors) || err.message))
    }
}

const addFieldToComponent = () => {
    componentData.value.field_schema.fields.push({
        name: '',
        label: '',
        type: 'text',
        required: false,
        cols: 12,
        md: 12
    } as any)
}

const removeFieldFromComponent = (index: any) => {
    componentData.value.field_schema.fields.splice(index, 1)
}

const addCondition = (field: any) => {
    field.conditional = {
        field: '',
        operator: 'equals',
        value: ''
    }
    field.showConditions = true
}

const removeCondition = (field: any) => {
    delete field.conditional
    delete field.showConditions
}

const getAvailableFields = (currentIndex: any) => {
    // Return all fields before current field (they exist first in form)
    return componentData.value.field_schema.fields
        .slice(0, currentIndex)
        .filter((f: any) => f.name)
        .map((f: any) => ({ title: f.label || f.name, value: f.name }))
}

const moveFieldUp = (index: any) => {
    if (index === 0) return
    const temp = componentData.value.field_schema.fields[index] as any
    componentData.value.field_schema.fields[index] = componentData.value.field_schema.fields[index - 1] as any
    componentData.value.field_schema.fields[index - 1] = temp
}

const moveFieldDown = (index: any) => {
    if (index === componentData.value.field_schema.fields.length - 1) return
    const temp = componentData.value.field_schema.fields[index] as any
    componentData.value.field_schema.fields[index] = componentData.value.field_schema.fields[index + 1] as any
    componentData.value.field_schema.fields[index + 1] = temp
}

const openStepDialog = (step: any = null) => {
    editMode.value = !!step
    if (step) {
        stepData.value = { ...step }
    } else {
        // New step - will be inserted before last 2 steps
        stepData.value = { 
            code: '', 
            name: '',
            description: '',
            order_priority: 0  // Will be calculated in saveStep
        }
    }
    stepDialog.value = true
}

const autoGenerateStepCode = () => {
    if (!editMode.value && stepData.value.name) {
        stepData.value.code = stepData.value.name
            .toLowerCase()
            .replace(/[^a-z0-9\s-]/g, '')
            .replace(/\s+/g, '_')
            .replace(/_+/g, '_')
            .replace(/^_+|_+$/g, '')
    }
}

const saveStep = async () => {
    const payload = { ...stepData.value }
    
    if (editMode.value) {
        // Update existing step
        await templateManagementService.updateSection(stepData.value.id, payload as any)
    } else {
        // Create new step - insert before last 2 steps (Coverage and Declarations)
        const sortedSteps = [...steps.value].sort((a, b) => a.order_priority - b.order_priority)
        if (sortedSteps.length >= 2) {
            // Get order_priority of 3rd to last step (or 0 if less than 3 steps)
            const beforeLastTwo = sortedSteps[sortedSteps.length - 2].order_priority
            payload.order_priority = beforeLastTwo - 5  // Insert 5 units before Coverage step
        } else {
            // Less than 2 steps total, just append
            payload.order_priority = (sortedSteps[sortedSteps.length - 1]?.order_priority || 0) + 10
        }
        
        await templateManagementService.createSection(payload)
    }
    
    stepDialog.value = false
    loadData()
}

const deleteStep = async (step: any) => {
    if (confirm(`Delete step ${step.name}?`)) {
        await templateManagementService.deleteSection(step.id)
        loadData()
    }
}

const togglePreviewMode = () => {
    previewMode.value = !previewMode.value
}

onMounted(loadData)
</script>

<style scoped>
.drop-zone {
    transition: all 0.2s;
    border: 2px dashed #e0e0e0;
}
.drop-zone.drag-over {
    border-color: var(--v-theme-primary);
    background-color: rgba(var(--v-theme-primary), 0.05);
}
.cursor-grab {
    cursor: grab;
}
.hover-elevate:hover {
    background-color: #f5f5f5;
}
</style>

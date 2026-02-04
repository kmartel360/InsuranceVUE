<script setup>
import { ref, computed, onMounted } from 'vue'
import templateManagementService from '@/services/templateManagementService'

const steps = ref([])
const forms = ref([])
const links = ref([])
const loading = ref(true)

// Create/Edit Dialogs
const stepDialog = ref(false)
const formDialog = ref(false)
const editMode = ref(false)
const formValid = ref(false)
const editForm = ref(null)

// Data Models
const stepData = ref({
  order_priority: 0,
  code: '',
  name: '',
  description: '',
  category: 'core',
  is_active: true
})

const formData = ref({
  code: '',
  name: '',
  description: '',
  section_type: 'form',
  form_schema: { fields: [] },
  is_active: true
})

// Categories
const stepCategories = [
  { title: 'Core', value: 'core' },
  { title: 'Coverage', value: 'coverage' },
  { title: 'Additional', value: 'additional' },
]

const formTypes = [
  { title: 'Form', value: 'form' },
  { title: 'Table', value: 'table' },
  { title: 'Repeater', value: 'repeater' },
]

// Drag & Drop State
const draggingForm = ref(null)

// Computed: Organized Tree
const organizedSteps = computed(() => {
  return steps.value.map(step => {
    // Find all links for this step
    const stepLinks = links.value
      .filter(l => l.component_id === step.id) // component_id in Link matches Step ID
      .sort((a, b) => a.order_position - b.order_position)
    
    // Map links to forms
    const childForms = stepLinks.map(link => {
      const form = forms.value.find(f => f.id === link.section_id) // section_id in Link matches Form ID
      return form ? { ...form, linkId: link.id, linkData: link } : null
    }).filter(f => f !== null)

    return {
      ...step,
      children: childForms
    }
  })
})

const unassignedForms = computed(() => {
  // Find all form IDs that are linked
  const linkedFormIds = new Set(links.value.map(l => l.section_id))
  // Return forms not in that set
  return forms.value.filter(f => !linkedFormIds.has(f.id))
})

// Actions
const loadData = async () => {
  loading.value = true
  try {
    // Parallel fetch for efficiency
    const [stepsRes, formsRes] = await Promise.all([
      templateManagementService.getSections(), // ApplicationComponents
      templateManagementService.getComponents() // SectionLibrary
    ])
    
    steps.value = (stepsRes.sections || []).sort((a,b) => a.order_priority - b.order_priority)
    forms.value = formsRes.components || []
    
    // Now we need links. Since we don't have a "get all links" API, 
    // we have to iterate steps. This might be slow but it's the current API structure.
    // IMPROVEMENT: We should add a 'getAllLinks' endpoint or include links in getSections
    const allLinks = []
    for (const step of steps.value) {
      const childrenRes = await templateManagementService.getSectionComponents(step.id)
      // The response.components contains form data + link metadata (order_position, etc)
      // But we need the raw link structure to manage state locally? 
      // Actually getComponentSections returns hydrated objects.
      // Let's re-map them to our local 'links' state structure
      if (childrenRes.components) {
        childrenRes.components.forEach(child => {
          allLinks.push({
            id: `link_${step.id}_${child.id}`, // Synthetic ID since API doesn't return link ID easily
            component_id: step.id,
            section_id: child.id,
            order_position: child.order_position,
            is_required: child.is_required
          })
        })
      }
    }
    links.value = allLinks
  } catch (err) {
    console.error("Failed to load builder data:", err)
  } finally {
    loading.value = false
  }
}

// Linking
const linkFormToStep = async (form, step) => {
  try {
    // API Call
    await templateManagementService.linkComponent(step.id, form.id, {
      order_position: (step.children?.length || 0) + 1,
      is_required: false
    })
    // Refresh
    await loadData() 
  } catch (err) {
    console.error("Failed to link:", err)
  }
}

const unlinkForm = async (step, form) => {
  if (!confirm(`Remove "${form.name}" from this step?`)) return
  
  try {
    // Ensure IDs are integers
    const stepId = parseInt(step.id)
    const formId = parseInt(form.id)
    
    if (!stepId || !formId) {
       console.error("Missing IDs:", { stepId, formId })
       return
    }

    await templateManagementService.unlinkComponent(stepId, formId)
    await loadData()
  } catch (err) {
    console.error("Failed to unlink:", err)
    alert("Failed to remove component. Please check console.")
  }
}

// Drag Handlers
const onDragStart = (evt, form) => {
  evt.dataTransfer.dropEffect = 'move'
  evt.dataTransfer.effectAllowed = 'move'
  evt.dataTransfer.setData('formId', form.id)
  draggingForm.value = form
}

const onDrop = async (evt, step) => {
  const formId = parseInt(evt.dataTransfer.getData('formId'))
  if (formId) {
    const form = forms.value.find(f => f.id === formId)
    if (form) {
        await linkFormToStep(form, step)
    }
  }
  draggingForm.value = null
}

// Dialog Handlers
const openStepDialog = (step=null) => {
    editMode.value = !!step
    stepData.value = step ? { ...step } : { order_priority: steps.value.length + 1, category: 'core', is_active: true }
    stepDialog.value = true
}

const saveStep = async () => {
    const { valid } = await editForm.value.validate()
    if (!valid) return
    
    // Only send allowed fields
    const payload = {
        code: stepData.value.code,
        name: stepData.value.name,
        description: stepData.value.description,
        category: stepData.value.category,
        order_priority: stepData.value.order_priority,
        is_active: stepData.value.is_active
    }

    if (editMode.value) {
        await templateManagementService.updateSection(stepData.value.id, payload)
    } else {
        await templateManagementService.createSection(payload)
    }
    stepDialog.value = false
    loadData()
}

const deleteStep = async (step) => {
    if(confirm(`Delete step "${step.name}"?`)) {
        await templateManagementService.deleteSection(step.id)
        loadData()
    }
}

// Form management
const openFormDialog = (form=null) => {
    editMode.value = !!form
    formData.value = form ? { 
        ...form, 
        section_type: form.section_type || form.component_type,  
        form_schema: form.field_schema || form.form_schema
    } : { section_type: 'form', form_schema: {fields:[]}, is_active: true }
    formDialog.value = true
}

const saveForm = async () => {
    const { valid } = await editForm.value.validate()
    if (!valid) return

    const payload = {
        code: formData.value.code,
        name: formData.value.name,
        description: formData.value.description,
        section_type: formData.value.section_type,
        // Match backend field_schema expectation
        field_schema: formData.value.form_schema || { fields: [] },
        is_active: formData.value.is_active
    }

    if (editMode.value) {
        await templateManagementService.updateComponent(formData.value.id, payload)
    } else {
        await templateManagementService.createComponent(payload)
    }
    formDialog.value = false
    loadData()
}

const deleteForm = async (form) => {
     if(confirm(`Delete form "${form.name}"?`)) {
        await templateManagementService.deleteComponent(form.id)
        loadData()
    }
}


onMounted(loadData)
</script>

<template>
  <VContainer fluid class="pa-6">
    <!-- Header -->
    <div class="d-flex align-center justify-space-between mb-6">
       <div>
          <h2 class="text-h4 mb-1">Wizard Builder</h2>
          <p class="text-body-2 text-medium-emphasis mb-0">
            Define steps and drag-and-drop forms to build your application.
          </p>
        </div>
        <div class="d-flex gap-2">
            <VBtn prepend-icon="mdi-plus" color="primary" @click="openStepDialog()">New Step</VBtn>
            <VBtn prepend-icon="mdi-plus" variant="outlined" @click="openFormDialog()">New Form</VBtn>
        </div>
    </div>

    <div v-if="loading" class="d-flex justify-center pa-12">
        <VProgressCircular indeterminate color="primary" />
    </div>

    <div v-else>
        <!-- Steps List (Droppable Zones) -->
        <VRow>
            <VCol cols="12" md="8">
                <h3 class="text-h6 mb-4">Wizard Steps</h3>
                
                <div 
                    v-for="step in organizedSteps" 
                    :key="step.id" 
                    class="step-card mb-4"
                    @dragover.prevent
                    @drop="onDrop($event, step)"
                >
                   <VCard border flat :class="{'bg-grey-lighten-4': !step.is_active}">
                        <VCardTitle class="d-flex align-center py-3">
                             <VAvatar color="primary" variant="tonal" size="32" class="me-3">
                                {{ step.order_priority }}
                             </VAvatar>
                             <div>
                                 <div class="text-subtitle-1 font-weight-bold">{{ step.name }}</div>
                                 <div class="text-caption text-medium-emphasis">{{ step.code }}</div>
                             </div>
                             <VSpacer />
                             <VBtn icon size="small" variant="text" @click="openStepDialog(step)">
                                 <VIcon>mdi-pencil</VIcon>
                             </VBtn>
                             <VBtn icon size="small" variant="text" color="error" @click="deleteStep(step)">
                                 <VIcon>mdi-delete</VIcon>
                             </VBtn>
                        </VCardTitle>
                        
                        <VDivider />
                        
                        <VCardText class="pa-0">
                            <!-- Helper Text for Empty Step -->
                            <div v-if="step.children.length === 0" class="pa-4 text-center text-medium-emphasis border-dashed ma-3 rounded">
                                <VIcon icon="mdi-arrow-down-bold" class="mb-2" />
                                <div>Drag forms here</div>
                            </div>

                            <!-- Assigned Forms List -->
                            <VList v-else bg-color="transparent">
                                <VListItem v-for="form in step.children" :key="form.id" density="compact">
                                    <template #prepend>
                                        <VIcon icon="mdi-file-document-outline" size="small" class="me-2" />
                                    </template>
                                    <VListItemTitle>{{ form.name }}</VListItemTitle>
                                    <template #append>
                                         <VChip size="x-small" label class="me-2">{{ form.section_type }}</VChip>
                                         <VBtn 
                                            icon="mdi-close" 
                                            size="x-small" 
                                            variant="text" 
                                            color="error" 
                                            @click.stop="unlinkForm(step, form)" 
                                            title="Remove from step"
                                         />
                                    </template>
                                </VListItem>
                            </VList>
                        </VCardText>
                   </VCard>
                </div>
            </VCol>

            <!-- Unassigned Forms (Draggable Sources) -->
            <VCol cols="12" md="4">
                <div class="sticky-top">
                    <h3 class="text-h6 mb-4">Component Library</h3>
                    <VCard border flat>
                         <VCardText class="pa-2 form-library-list">
                             <div v-if="unassignedForms.length === 0" class="text-center pa-4">
                                 <VIcon icon="mdi-check-all" color="success" class="mb-2" />
                                 <div class="text-caption">All components assigned!</div>
                             </div>

                             <VCard 
                                v-for="form in unassignedForms" 
                                :key="form.id" 
                                class="mb-2 cursor-grab"
                                variant="outlined"
                                draggable="true"
                                @dragstart="onDragStart($event, form)"
                             >
                                <VCardText class="pa-3 d-flex align-center">
                                    <VIcon icon="mdi-drag-vertical" size="small" class="me-2 text-medium-emphasis" />
                                    <div class="text-truncate flex-grow-1">
                                        <div class="text-body-2 font-weight-medium">{{ form.name }}</div>
                                        <div class="text-caption text-medium-emphasis">{{ form.section_type }}</div>
                                    </div>
                                    <VBtn icon="mdi-pencil" size="x-small" variant="text" @click="openFormDialog(form)" />
                                    <VBtn icon="mdi-delete" size="x-small" variant="text" color="error" @click="deleteForm(form)" />
                                </VCardText>
                             </VCard>
                         </VCardText>
                    </VCard>
                </div>
            </VCol>
        </VRow>
    </div>

    <!-- Step Dialog -->
    <VDialog v-model="stepDialog" max-width="500">
        <VCard>
            <VCardTitle>{{ editMode ? 'Edit Step' : 'New Step' }}</VCardTitle>
            <VCardText>
                <VForm ref="editForm">
                    <VTextField v-model="stepData.name" label="Name" :rules="[v => !!v || 'Required']" />
                    <VTextField v-model="stepData.code" label="Code" :rules="[v => !!v || 'Required']" :disabled="editMode" />
                    <VTextField v-model.number="stepData.order_priority" label="Order" type="number" />
                    <VSelect v-model="stepData.category" :items="stepCategories" label="Category" />
                    <VSwitch v-model="stepData.is_active" label="Active" color="success" />
                </VForm>
            </VCardText>
             <VCardActions>
                <VSpacer />
                <VBtn variant="text" @click="stepDialog = false">Cancel</VBtn>
                <VBtn color="primary" @click="saveStep">Save</VBtn>
            </VCardActions>
        </VCard>
    </VDialog>

    <!-- Form Dialog (Simple version for now) -->
    <VDialog v-model="formDialog" max-width="500">
        <VCard>
            <VCardTitle>{{ editMode ? 'Edit Component' : 'New Component' }}</VCardTitle>
             <VCardText>
                <VForm ref="editForm">
                    <VTextField v-model="formData.name" label="Name" :rules="[v => !!v || 'Required']" />
                    <VTextField v-model="formData.code" label="Code" :rules="[v => !!v || 'Required']" :disabled="editMode" />
                    <VSelect v-model="formData.section_type" :items="formTypes" label="Type" />
                     <VSwitch v-model="formData.is_active" label="Active" color="success" />
                </VForm>
            </VCardText>
             <VCardActions>
                <VSpacer />
                <VBtn variant="text" @click="formDialog = false">Cancel</VBtn>
                <VBtn color="primary" @click="saveForm">Save</VBtn>
            </VCardActions>
        </VCard>
    </VDialog>

  </VContainer>
</template>

<style scoped>
.sticky-top {
    position: sticky;
    top: 20px;
}
.cursor-grab {
    cursor: grab;
}
.cursor-grab:active {
    cursor: grabbing;
}
.form-library-list {
    max-height: calc(100vh - 200px);
    overflow-y: auto;
}
</style>
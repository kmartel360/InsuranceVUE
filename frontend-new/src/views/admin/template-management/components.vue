<script setup>
import { ref, onMounted } from 'vue'
import templateManagementService from '@/services/templateManagementService'

const components = ref([])
const loading = ref(false)

// Create/Edit dialog
const dialog = ref(false)
const editMode = ref(false)
const formValid = ref(false)
const editForm = ref(null)

const componentData = ref({
  code: '',
  name: '',
  description: '',
  component_type: 'form',
  field_schema: {
    fields: []
  },
  default_config: {},
  is_active: true
})

const componentTypes = [
  { title: 'Form', value: 'form' },
  { title: 'Coverage', value: 'coverage' },
  { title: 'Table', value: 'table' },
  { title: 'Repeater', value: 'repeater' },
]

const fieldTypes = [
  { title: 'Label (Display Text Only)', value: 'label' },
  { title: 'Text', value: 'text' },
  { title: 'Email', value: 'email' },
  { title: 'Phone', value: 'tel' },
  { title: 'Number', value: 'number' },
  { title: 'Date', value: 'date' },
  { title: 'Switch (Yes/No)', value: 'switch' },
  { title: 'Select (Dropdown)', value: 'select' },
  { title: 'Textarea', value: 'textarea' },
  { title: 'Radio', value: 'radio' },
  { title: 'Checkbox', value: 'checkbox' },
  { title: 'Currency', value: 'currency' },
]

// Field being edited
const fieldDialog = ref(false)
const fieldData = ref({
  name: '',
  label: '',
  type: 'text',
  required: false,
  placeholder: '',
  hint: '',
  min: null,
  max: null,
  min_length: null,
  max_length: null,
  pattern: '',
  options: []
})
const editingFieldIndex = ref(-1)

const loadComponents = async () => {
  loading.value = true
  try {
    const response = await templateManagementService.getComponents()
    // Backend returns { components: [...] } for SectionLibrary list
    // Map section_type to component_type for frontend compatibility
    components.value = (response.components || []).map(c => ({
      ...c,
      component_type: c.section_type
    }))
  }
  catch (error) {
    console.error('Failed to load components:', error)
  }
  finally {
    loading.value = false
  }
}

const openCreateDialog = () => {
  editMode.value = false
  componentData.value = {
    code: '',
    name: '',
    description: '',
    component_type: 'form',
    field_schema: {
      fields: []
    },
    default_config: {},
    is_active: true
  }
  dialog.value = true
}

const editComponent = async (component) => {
  editMode.value = true
  try {
    const response = await templateManagementService.getComponent(component.id)
    componentData.value = {
      id: response.id,
      code: response.code,
      name: response.name,
      description: response.description,
      component_type: response.section_type || response.component_type,
      field_schema: response.field_schema || { fields: [] },
      default_config: response.default_config || {},
      is_active: response.is_active
    }
    dialog.value = true
  }
  catch (error) {
    console.error('Failed to load component:', error)
  }
}

const saveComponent = async () => {
  const { valid } = await editForm.value.validate()
  if (!valid) return

  // Map frontend component_type to backend section_type
  const payload = {
    ...componentData.value,
    section_type: componentData.value.component_type
  }

  loading.value = true
  try {
    if (editMode.value) {
      await templateManagementService.updateComponent(componentData.value.id, payload)
    }
    else {
      await templateManagementService.createComponent(payload)
    }
    dialog.value = false
    loadComponents()
  }
  catch (error) {
    console.error('Failed to save component:', error)
  }
  finally {
    loading.value = false
  }
}

const deleteComponent = async (component) => {
  if (!confirm(`Delete component "${component.name}"?`)) return
  
  try {
    await templateManagementService.deleteComponent(component.id)
    loadComponents()
  }
  catch (error) {
    console.error('Failed to delete component:', error)
  }
}

// Field management
const openFieldDialog = (index = -1) => {
  editingFieldIndex.value = index
  if (index >= 0) {
    fieldData.value = { ...componentData.value.field_schema.fields[index] }
  }
  else {
    fieldData.value = {
      name: '',
      label: '',
      type: 'text',
      required: false,
      placeholder: '',
      hint: '',
      min: null,
      max: null,
      min_length: null,
      max_length: null,
      pattern: '',
      options: []
    }
  }
  fieldDialog.value = true
}

const saveField = () => {
  if (!componentData.value.field_schema.fields) {
    componentData.value.field_schema.fields = []
  }

  if (editingFieldIndex.value >= 0) {
    componentData.value.field_schema.fields[editingFieldIndex.value] = { ...fieldData.value }
  }
  else {
    componentData.value.field_schema.fields.push({ ...fieldData.value })
  }
  
  fieldDialog.value = false
}

const removeField = (index) => {
  componentData.value.field_schema.fields.splice(index, 1)
}

const moveFieldUp = (index) => {
  if (index > 0) {
    const temp = componentData.value.field_schema.fields[index]
    componentData.value.field_schema.fields[index] = componentData.value.field_schema.fields[index - 1]
    componentData.value.field_schema.fields[index - 1] = temp
  }
}

const moveFieldDown = (index) => {
  if (index < componentData.value.field_schema.fields.length - 1) {
    const temp = componentData.value.field_schema.fields[index]
    componentData.value.field_schema.fields[index] = componentData.value.field_schema.fields[index + 1]
    componentData.value.field_schema.fields[index + 1] = temp
  }
}

onMounted(() => {
  loadComponents()
})
</script>

<template>
  <VContainer fluid class="pa-6">
    <!-- Header -->
    <div class="d-flex align-center justify-space-between mb-6">
      <div class="d-flex align-center">
        <VBtn
          icon
          variant="text"
          @click="$router.push('/admin/template-management')"
        >
          <VIcon>mdi-arrow-left</VIcon>
        </VBtn>
        <div class="ms-3">
          <h2 class="text-h4 mb-1">
            Component Library
          </h2>
          <p class="text-body-2 text-medium-emphasis mb-0">
            Create reusable form components with field schemas
          </p>
        </div>
      </div>

      <VBtn
        color="primary"
        prepend-icon="mdi-plus"
        @click="openCreateDialog"
      >
        New Component
      </VBtn>
    </div>

    <!-- Components List -->
    <VRow v-if="!loading">
      <VCol
        v-for="component in components"
        :key="component.id"
        cols="12"
        md="6"
        lg="4"
      >
        <VCard>
          <VCardText>
            <div class="d-flex align-center mb-3">
              <VAvatar
                size="48"
                color="success"
                variant="tonal"
              >
                <VIcon size="24">
                  mdi-puzzle-outline
                </VIcon>
              </VAvatar>
              <VSpacer />
              <VChip
                :color="component.is_active ? 'success' : 'default'"
                size="small"
                label
              >
                {{ component.is_active ? 'Active' : 'Inactive' }}
              </VChip>
            </div>

            <h3 class="text-h6 mb-2">
              {{ component.name }}
            </h3>
            <p class="text-body-2 text-medium-emphasis mb-3">
              {{ component.description || 'No description' }}
            </p>

            <div class="mb-3">
              <VChip size="small" class="me-2">
                <VIcon start size="16">
                  mdi-shape
                </VIcon>
                {{ component.component_type }}
              </VChip>
              <VChip size="small">
                <VIcon start size="16">
                  mdi-form-textbox
                </VIcon>
                {{ (component.field_schema?.fields || []).length }} fields
              </VChip>
            </div>

            <div class="d-flex gap-2">
              <VBtn
                size="small"
                variant="outlined"
                prepend-icon="mdi-pencil"
                @click="editComponent(component)"
              >
                Edit
              </VBtn>
              <VBtn
                size="small"
                variant="outlined"
                color="error"
                icon="mdi-delete"
                @click="deleteComponent(component)"
              />
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <!-- Empty State -->
      <VCol v-if="components.length === 0" cols="12">
        <VCard>
          <VCardText class="text-center pa-12">
            <VIcon size="64" color="grey" class="mb-4">
              mdi-puzzle-outline
            </VIcon>
            <h3 class="text-h6 mb-2">
              No components found
            </h3>
            <p class="text-body-2 text-medium-emphasis mb-4">
              Create your first reusable component
            </p>
            <VBtn
              color="primary"
              prepend-icon="mdi-plus"
              @click="openCreateDialog"
            >
              New Component
            </VBtn>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Component Edit Dialog -->
    <VDialog
      v-model="dialog"
      max-width="900"
      persistent
      scrollable
    >
      <VCard>
        <VCardTitle>
          {{ editMode ? 'Edit' : 'Create' }} Component
        </VCardTitle>
        <VDivider />

        <VCardText style="max-height: 70vh">
          <VForm ref="editForm" v-model="formValid">
            <!-- Basic Info -->
            <VTextField
              v-model="componentData.code"
              label="Code"
              hint="Unique identifier (e.g., broker_info_form)"
              persistent-hint
              :rules="[v => !!v || 'Code is required']"
              :disabled="editMode"
            />

            <VTextField
              v-model="componentData.name"
              label="Name"
              :rules="[v => !!v || 'Name is required']"
            />

            <VTextarea
              v-model="componentData.description"
              label="Description"
              rows="2"
            />

            <VSelect
              v-model="componentData.component_type"
              :items="componentTypes"
              label="Component Type"
              :rules="[v => !!v || 'Type is required']"
            />

            <VSwitch
              v-model="componentData.is_active"
              label="Active"
              color="success"
            />

            <VDivider class="my-6" />

            <!-- Field Schema Builder -->
            <div class="mb-4">
              <div class="d-flex align-center justify-space-between mb-3">
                <h3 class="text-h6">
                  Field Schema
                </h3>
                <VBtn
                  size="small"
                  color="primary"
                  prepend-icon="mdi-plus"
                  @click="openFieldDialog()"
                >
                  Add Field
                </VBtn>
              </div>

              <VList v-if="componentData.field_schema.fields.length > 0">
                <VListItem
                  v-for="(field, index) in componentData.field_schema.fields"
                  :key="index"
                >
                  <template #prepend>
                    <VIcon>mdi-form-textbox</VIcon>
                  </template>

                  <VListItemTitle>
                    {{ field.label }} ({{ field.name }})
                  </VListItemTitle>
                  <VListItemSubtitle>
                    Type: {{ field.type }} | Required: {{ field.required ? 'Yes' : 'No' }}
                  </VListItemSubtitle>

                  <template #append>
                    <div class="d-flex gap-1">
                      <VBtn
                        icon
                        size="x-small"
                        variant="text"
                        @click="moveFieldUp(index)"
                        :disabled="index === 0"
                      >
                        <VIcon>mdi-arrow-up</VIcon>
                      </VBtn>
                      <VBtn
                        icon
                        size="x-small"
                        variant="text"
                        @click="moveFieldDown(index)"
                        :disabled="index === componentData.field_schema.fields.length - 1"
                      >
                        <VIcon>mdi-arrow-down</VIcon>
                      </VBtn>
                      <VBtn
                        icon
                        size="x-small"
                        variant="text"
                        @click="openFieldDialog(index)"
                      >
                        <VIcon>mdi-pencil</VIcon>
                      </VBtn>
                      <VBtn
                        icon
                        size="x-small"
                        variant="text"
                        color="error"
                        @click="removeField(index)"
                      >
                        <VIcon>mdi-delete</VIcon>
                      </VBtn>
                    </div>
                  </template>
                </VListItem>
              </VList>

              <VAlert v-else type="info" variant="tonal">
                No fields defined. Click "Add Field" to create fields.
              </VAlert>
            </div>
          </VForm>
        </VCardText>

        <VDivider />
        <VCardActions>
          <VSpacer />
          <VBtn variant="text" @click="dialog = false">
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            :loading="loading"
            @click="saveComponent"
          >
            {{ editMode ? 'Save Changes' : 'Create' }}
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Field Edit Dialog -->
    <VDialog v-model="fieldDialog" max-width="600">
      <VCard>
        <VCardTitle>
          {{ editingFieldIndex >= 0 ? 'Edit' : 'Add' }} Field
        </VCardTitle>
        <VDivider />

        <VCardText>
          <VTextField
            v-model="fieldData.name"
            label="Field Name"
            hint="Internal name (e.g., broker_name)"
            persistent-hint
            :rules="[v => !!v || 'Name is required']"
          />

          <VTextField
            v-model="fieldData.label"
            label="Label"
            hint="Display label for users"
            persistent-hint
            :rules="[v => !!v || 'Label is required']"
          />

          <VSelect
            v-model="fieldData.type"
            :items="fieldTypes"
            label="Field Type"
            :rules="[v => !!v || 'Type is required']"
          />

          <VSwitch
            v-model="fieldData.required"
            label="Required"
            color="error"
          />

          <VTextField
            v-model="fieldData.placeholder"
            label="Placeholder"
          />

          <VTextField
            v-model="fieldData.hint"
            label="Hint Text"
          />

          <!-- Number/Text validations -->
          <VRow v-if="['number', 'text', 'textarea'].includes(fieldData.type)">
            <VCol cols="6">
              <VTextField
                v-model.number="fieldData.min"
                label="Min Value/Length"
                type="number"
              />
            </VCol>
            <VCol cols="6">
              <VTextField
                v-model.number="fieldData.max"
                label="Max Value/Length"
                type="number"
              />
            </VCol>
          </VRow>

          <VTextField
            v-model="fieldData.pattern"
            label="Validation Pattern (Regex)"
            hint="e.g., [0-9]{3}-[0-9]{4} for phone"
            persistent-hint
          />
        </VCardText>

        <VDivider />
        <VCardActions>
          <VSpacer />
          <VBtn variant="text" @click="fieldDialog = false">
            Cancel
          </VBtn>
          <VBtn color="primary" @click="saveField">
            Save Field
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </VContainer>
</template>

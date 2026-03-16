<template>
  <VContainer fluid class="pa-6">
    <!-- Page Header -->
    <div class="d-flex align-center justify-space-between mb-6">
      <div class="d-flex align-center">
        <VBtn
          icon
          variant="text"
          @click="$router.push('/admin/template-management')"
        >
          <VIcon>lucide:arrow-left</VIcon>
        </VBtn>
        <div class="ms-3">
          <h2 class="text-headline-large mb-1">
            Application Type Builder
          </h2>
          <p class="text-body-medium text-medium-emphasis mb-0">
            Configure application types, select sections, and assign templates
          </p>
        </div>
      </div>

      <VBtn
        color="primary"
        prepend-icon="lucide:plus"
        @click="createNew"
      >
        New Application Type
      </VBtn>
    </div>

    <!-- Application Types List -->
    <VRow>
      <VCol
        v-for="appType in applicationTypes"
        :key="appType.id"
        cols="12"
        md="6"
        lg="4"
      >
        <VCard>
          <VCardText>
            <!-- Header -->
            <div class="d-flex align-center mb-3">
              <VAvatar
                size="48"
                color="info"
                variant="tonal"
              >
                <VIcon size="24">
                  lucide:grid-2x2
                </VIcon>
              </VAvatar>
              <VSpacer />
              <VChip
                :color="appType.is_active ? 'success' : 'default'"
                size="small"
                label
              >
                {{ appType.is_active ? 'Active' : 'Inactive' }}
              </VChip>
            </div>

            <!-- Info -->
            <h3 class="text-headline-small mb-2">
              {{ appType.name }}
            </h3>
            <p class="text-body-medium text-medium-emphasis mb-3">
              {{ appType.description || 'No description' }}
            </p>

            <!-- Stats -->
            <div class="mb-3">
              <VChip size="small" class="me-2 mb-2">
                <VIcon start size="16">
                  lucide:list-ordered
                </VIcon>
                {{ (appType.enabled_sections || []).length }} sections
              </VChip>
              <VChip size="small" class="me-2 mb-2">
                <VIcon start size="16">
                  lucide:shield-check
                </VIcon>
                {{ (appType.enabled_coverages || []).length }} coverages
              </VChip>
              <VChip
                v-if="appType.template_id"
                size="small"
                color="primary"
                class="mb-2"
              >
                <VIcon start size="16">
                  lucide:file-text
                </VIcon>
                Template assigned
              </VChip>
            </div>

            <!-- Actions -->
            <div class="d-flex gap-2">
              <VBtn
                size="small"
                variant="outlined"
                prepend-icon="lucide:pencil"
                @click="editApplicationType(appType)"
              >
                Configure
              </VBtn>
              <VBtn
                size="small"
                variant="outlined"
                color="error"
                icon="lucide:trash-2"
                @click="confirmDelete(appType)"
              />
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <!-- Empty State -->
      <VCol v-if="applicationTypes.length === 0" cols="12">
        <VCard>
          <VCardText class="text-center pa-12">
            <VIcon size="64" color="grey" class="mb-4">
              lucide:grid-2x2
            </VIcon>
            <h3 class="text-headline-small mb-2">
              No application types found
            </h3>
            <p class="text-body-medium text-medium-emphasis mb-4">
              Create your first application type to get started
            </p>
            <VBtn
              color="primary"
              prepend-icon="lucide:plus"
              @click="createNew"
            >
              New Application Type
            </VBtn>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Edit/Create Dialog -->
    <VDialog
      v-model="editDialog"
      max-width="900"
      persistent
      scrollable
    >
      <VCard v-if="editData">
        <VCardTitle>
          <VIcon class="me-2">
            {{ editData.id ? 'lucide:pencil' : 'lucide:plus' }}
          </VIcon>
          {{ editData.id ? 'Edit' : 'Create' }} Application Type
        </VCardTitle>
        <VDivider />

        <VCardText class="pa-6" style="max-height: 70vh;">
          <VForm ref="editForm">
            <!-- Basic Info -->
            <div class="mb-6">
              <h3 class="text-headline-small mb-4">
                Basic Information
              </h3>

              <VTextField
                v-model="editData.code"
                label="Code"
                hint="Unique identifier (e.g., commercial_general)"
                persistent-hint
                :rules="[v => !!v || 'Code is required']"
                :disabled="!!editData.id"
              />

              <VTextField
                v-model="editData.name"
                label="Name"
                :rules="[v => !!v || 'Name is required']"
              />

              <VTextarea
                v-model="editData.description"
                label="Description"
                rows="2"
              />

              <VSelect
                v-model="editData.category"
                :items="categoryOptions"
                label="Category"
                :rules="[v => !!v || 'Category is required']"
              />

              <VSwitch
                v-model="editData.is_active"
                label="Active"
                color="success"
              />
            </div>

            <VDivider class="my-6" />

            <!-- Template Assignment -->
            <div class="mb-6">
              <h3 class="text-headline-small mb-4">
                <VIcon class="me-2">
                  lucide:file-text
                </VIcon>
                Template Assignment
              </h3>

              <VSelect
                v-model="editData.template_id"
                :items="templates"
                item-title="name"
                item-value="id"
                label="Document Template"
                clearable
                :loading="loadingTemplates"
              >
                <template #item="{ props, item }">
                  <VListItem v-bind="props">
                    <template #prepend>
                      <VIcon>lucide:file-text</VIcon>
                    </template>
                    <VListItemTitle>{{ item.name }}</VListItemTitle>
                    <VListItemSubtitle>
                      {{ item.placeholder_count }} placeholders
                    </VListItemSubtitle>
                  </VListItem>
                </template>
              </VSelect>
            </div>

            <VDivider class="my-6" />

            <!-- Section Selection -->
            <div class="mb-6">
              <div class="d-flex align-center justify-space-between mb-4">
                <h3 class="text-headline-small">
                  <VIcon class="me-2">
                    lucide:list-ordered
                  </VIcon>
                  Enabled Sections
                </h3>
                <VBtn
                  size="small"
                  variant="text"
                  @click="selectAllSections"
                >
                  Select All
                </VBtn>
              </div>

              <VAlert
                v-if="!loadingSections && sections.length === 0"
                type="info"
                variant="tonal"
              >
                No sections available. Create sections first.
              </VAlert>

              <VList v-if="sections.length > 0">
                <VListItem
                  v-for="section in sections"
                  :key="section.id"
                  class="px-0"
                >
                  <template #prepend>
                    <VCheckbox
                      v-model="editData.enabled_sections"
                      :value="section.code"
                      hide-details
                    />
                  </template>

                  <VListItemTitle>
                    {{ section.name }}
                  </VListItemTitle>
                  <VListItemSubtitle>
                    {{ section.description }}
                  </VListItemSubtitle>

                  <template #append>
                    <VCheckbox
                      v-model="editData.required_sections"
                      :value="section.code"
                      :disabled="!editData.enabled_sections.includes(section.code)"
                      hide-details
                      label="Required"
                    />
                  </template>
                </VListItem>
              </VList>
            </div>

            <VDivider class="my-6" />

            <!-- Coverage Selection -->
            <div class="mb-6">
              <div class="d-flex align-center justify-space-between mb-4">
                <h3 class="text-headline-small">
                  <VIcon class="me-2">
                    lucide:shield-check
                  </VIcon>
                  Enabled Coverages
                </h3>
                <VBtn
                  size="small"
                  variant="text"
                  @click="selectAllCoverages"
                >
                  Select All
                </VBtn>
              </div>

              <VAlert
                v-if="!loadingCoverages && coverages.length === 0"
                type="info"
                variant="tonal"
              >
                No coverages available. Create coverages first.
              </VAlert>

              <VList v-if="coverages.length > 0">
                <VListItem
                  v-for="coverage in coverages"
                  :key="coverage.id"
                  class="px-0"
                >
                  <template #prepend>
                    <VCheckbox
                      v-model="editData.enabled_coverages"
                      :value="coverage.code"
                      hide-details
                    />
                  </template>

                  <VListItemTitle>
                    {{ coverage.name }}
                  </VListItemTitle>
                  <VListItemSubtitle>
                    {{ coverage.description }}
                  </VListItemSubtitle>
                </VListItem>
              </VList>
            </div>
          </VForm>
        </VCardText>

        <VDivider />
        <VCardActions>
          <VBtn
            v-if="editData.id"
            variant="outlined"
            color="info"
            prepend-icon="lucide:file-text"
            :loading="generatingReference"
            @click="generatePlaceholderReference"
          >
            Generate Placeholder Reference
          </VBtn>
          <VSpacer />
          <VBtn
            variant="text"
            @click="editDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            :loading="saving"
            @click="saveApplicationType"
          >
            {{ editData.id ? 'Save Changes' : 'Create' }}
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Delete Confirmation Dialog -->
    <VDialog
      v-model="deleteDialog"
      max-width="400"
    >
      <VCard>
        <VCardTitle>
          Confirm Delete
        </VCardTitle>
        <VDivider />
        <VCardText>
          Are you sure you want to delete this application type?
          <strong>{{ selectedAppType?.name }}</strong>
        </VCardText>
        <VDivider />
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="deleteDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="error"
            :loading="deleting"
            @click="deleteApplicationType"
          >
            Delete
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </VContainer>
</template>

<script setup lang="ts">

import { ref, onMounted } from 'vue'
import templateManagementService from '@/services/templateManagementService'

const applicationTypes = ref<any[]>([])
const sections = ref<any[]>([])
const coverages = ref<any[]>([])
const templates = ref<any[]>([])

const loadingSections = ref(false)
const loadingCoverages = ref(false)
const loadingTemplates = ref(false)
const generatingReference = ref(false)

const categoryOptions = [
  { title: 'Commercial', value: 'commercial' },
  { title: 'Personal', value: 'personal' },
  { title: 'Specialty', value: 'specialty' },
]

// Edit dialog
const editDialog = ref(false)
const editForm = ref(null)
const editData = ref<any>(null)
const saving = ref(false)
const selectedAppType = ref<any>(null)

// Delete dialog
const deleteDialog = ref(false)
const deleting = ref(false)

const loadApplicationTypes = async () => {
  try {
    const response = await templateManagementService.getApplicationTypes()
    applicationTypes.value = (response as any).application_types || response || []
  }
  catch (error) {
    console.error('Failed to load application types:', error)
  }
}

const loadSections = async () => {
  loadingSections.value = true
  try {
    const response = await templateManagementService.getSections({ is_active: true })
    sections.value = (response as any).steps || []
  }
  catch (error) {
    console.error('Failed to load sections:', error)
  }
  finally {
    loadingSections.value = false
  }
}

const loadCoverages = async () => {
  loadingCoverages.value = true
  try {
    const response = await templateManagementService.getCoverages({ is_active: true })
    coverages.value = (response as any).coverages || []
  }
  catch (error) {
    console.error('Failed to load coverages:', error)
  }
  finally {
    loadingCoverages.value = false
  }
}

const loadTemplates = async () => {
  loadingTemplates.value = true
  try {
    const response = await templateManagementService.getTemplates({ is_active: true })
    templates.value = (response as any).templates || []
  }
  catch (error) {
    console.error('Failed to load templates:', error)
  }
  finally {
    loadingTemplates.value = false
  }
}

const createNew = () => {
  editData.value = {
    code: '',
    name: '',
    description: '',
    category: 'commercial',
    template_id: null,
    enabled_components: [],  // Required field
    required_components: [],
    optional_components: [],
    available_coverages: [],
    default_coverages: [],
    step_order: [],
    wizard_config: {},
    is_active: true,
  }
  editDialog.value = true
}

const editApplicationType = async (appType: any) => {
  selectedAppType.value = appType
  
  // Load full details
  try {
    const response = await templateManagementService.getApplicationType(appType.id)
    editData.value = {
      id: (response as any).id,
      code: (response as any).code,
      name: (response as any).name,
      description: (response as any).description,
      template_id: (response as any).template_id,
      enabled_components: (response as any).enabled_components || [],
      required_components: (response as any).required_components || [],
      optional_components: (response as any).optional_components || [],
      available_coverages: (response as any).available_coverages || [],
      default_coverages: (response as any).default_coverages || [],
      step_order: (response as any).step_order || [],
      wizard_config: (response as any).wizard_config || {},
      is_active: (response as any).is_active,
    }
    editDialog.value = true
  }
  catch (error) {
    console.error('Failed to load application type:', error)
  }
}

const selectAllSections = () => {
  editData.value.enabled_sections = sections.value.map(s => s.code)
}

const selectAllCoverages = () => {
  editData.value.enabled_coverages = coverages.value.map(c => c.code)
}

const saveApplicationType = async () => {
  const { valid } = await (editForm.value as any).validate()
  if (!valid) return

  saving.value = true
  try {
    if (editData.value.id) {
      await templateManagementService.updateApplicationType(editData.value.id, editData.value as any)
    }
    else {
      await templateManagementService.createApplicationType(editData.value as any)
    }
    
    editDialog.value = false
    loadApplicationTypes()
  }
  catch (error) {
    console.error('Failed to save application type:', error)
  }
  finally {
    saving.value = false
  }
}

const confirmDelete = (appType: any) => {
  selectedAppType.value = appType
  deleteDialog.value = true
}

const deleteApplicationType = async () => {
  deleting.value = true
  try {
    await templateManagementService.deleteApplicationType((selectedAppType.value as any).id)
    deleteDialog.value = false
    loadApplicationTypes()
  }
  catch (error) {
    console.error('Failed to delete application type:', error)
  }
  finally {
    deleting.value = false
  }
}

const generatePlaceholderReference = async () => {
  generatingReference.value = true
  try {
    const response = await templateManagementService.generatePlaceholderReference(editData.value.id)
    
    // Download the file
    const blob = new Blob([response], { type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' })
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${editData.value.code}_placeholder_reference.docx`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
  }
  catch (error) {
    console.error('Failed to generate placeholder reference:', error)
  }
  finally {
    generatingReference.value = false
  }
}

onMounted(() => {
  loadApplicationTypes()
  loadSections()
  loadCoverages()
  loadTemplates()
})
</script>

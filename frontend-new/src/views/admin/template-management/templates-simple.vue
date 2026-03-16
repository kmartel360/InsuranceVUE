<script setup lang="ts">

import { ref, onMounted } from 'vue'
import templateManagementService from '@/services/templateManagementService'

const templates = ref<any[]>([])
const loading = ref(false)

const categoryOptions = [
  { title: 'Commercial Application', value: 'commercial_application' },
  { title: 'Binder', value: 'binder' },
  { title: 'Certificate', value: 'certificate' },
  { title: 'Other', value: 'other' },
]

const getCategoryLabel = (category: string) => {
  const option = categoryOptions.find(opt => opt.value === category)
  return option?.title || category
}

const loadTemplates = async () => {
  loading.value = true
  try {
    const response = await templateManagementService.getTemplates({ per_page: 50 })
    templates.value = (response as any).templates || []
  }
  catch (error) {
    console.error('Failed to load templates:', error)
  }
  finally {
    loading.value = false
  }
}

onMounted(() => {
  loadTemplates()
})
</script>

<template>
  <VContainer fluid class="pa-6">
    <!--  Header -->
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
            Template Manager
          </h2>
          <p class="text-body-medium text-medium-emphasis mb-0">
            Upload and manage Word document templates
          </p>
        </div>
      </div>

      <VBtn
        color="primary"
        prepend-icon="lucide:plus"
      >
        Upload Template
      </VBtn>
    </div>

    <!-- Templates Grid -->
    <VRow v-if="!loading">
      <VCol
        v-for="template in templates"
        :key="template.id"
        cols="12"
        md="6"
        lg="4"
      >
        <VCard>
          <VCardText>
            <div class="d-flex align-center mb-3">
              <VAvatar
                size="48"
                color="primary"
                variant="tonal"
              >
                <VIcon size="24">
                  lucide:file-text
                </VIcon>
              </VAvatar>
              <VSpacer />
              <VChip
                :color="template.is_active ? 'success' : 'default'"
                size="small"
                label
              >
                {{ template.is_active ? 'Active' : 'Inactive' }}
              </VChip>
            </div>

            <h3 class="text-headline-small mb-2">
              {{ template.name }}
            </h3>
            <p class="text-body-medium text-medium-emphasis mb-3">
              {{ template.description || 'No description' }}
            </p>

            <div class="mb-3">
              <VChip size="small" class="me-2">
                <VIcon start size="16">
                  lucide:tag
                </VIcon>
                {{ getCategoryLabel(template.category) }}
              </VChip>
              <VChip size="small">
                <VIcon start size="16">
                  lucide:code-2
                </VIcon>
                {{ template.placeholder_count || 0 }} placeholders
              </VChip>
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <!-- Empty State -->
      <VCol v-if="templates.length === 0" cols="12">
        <VCard>
          <VCardText class="text-center pa-12">
            <VIcon size="64" color="grey" class="mb-4">
              lucide:file-text
            </VIcon>
            <h3 class="text-headline-small mb-2">
              No templates found
            </h3>
            <p class="text-body-medium text-medium-emphasis mb-4">
              Upload your first Word template to get started
            </p>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Loading -->
    <VRow v-else>
      <VCol cols="12">
        <div class="text-center pa-12">
          <VProgressCircular indeterminate color="primary" />
        </div>
      </VCol>
    </VRow>
  </VContainer>
</template>

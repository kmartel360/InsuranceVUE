<script setup lang="ts">

import { ref, onMounted } from 'vue'
import templateManagementService from '@/services/templateManagementService'

const applicationTypes = ref<any[]>([])
const loading = ref(false)

const loadApplicationTypes = async () => {
  loading.value = true
  try {
    const response = await templateManagementService.getApplicationTypes()
    applicationTypes.value = (response as any).application_types || response || []
  }
  catch (error) {
    console.error('Failed to load application types:', error)
  }
  finally {
    loading.value = false
  }
}

onMounted(() => {
  loadApplicationTypes()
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
      >
        New Application Type
      </VBtn>
    </div>

    <!-- Application Types List -->
    <VRow v-if="!loading">
      <VCol
        v-for="appType in applicationTypes"
        :key="appType.id"
        cols="12"
        md="6"
        lg="4"
      >
        <VCard>
          <VCardText>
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

            <h3 class="text-headline-small mb-2">
              {{ appType.name }}
            </h3>
            <p class="text-body-medium text-medium-emphasis mb-3">
              {{ appType.description || 'No description' }}
            </p>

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

<template>
  <VContainer fluid class="pa-6">
    <!-- Page Header -->
    <div class="d-flex align-center mb-6">
      <VIcon size="32" color="primary" class="me-3">
        lucide:settings
      </VIcon>
      <div>
        <h2 class="text-headline-large mb-1">
          Template Management
        </h2>
        <p class="text-body-large text-medium-emphasis mb-0">
          Configure modular document system - templates, components, sections & application types
        </p>
      </div>
    </div>

    <!-- Quick Stats -->
    <VRow class="mb-6">
      <VCol cols="12" sm="6" md="3">
        <VCard>
          <VCardText>
            <div class="d-flex align-center">
              <VAvatar color="primary" variant="tonal" class="me-3">
                <VIcon>lucide:file-text</VIcon>
              </VAvatar>
              <div>
                <h4 class="text-headline-large mb-0">
                  {{ stats.templates }}
                </h4>
                <p class="text-body-medium text-medium-emphasis mb-0">
                  Templates
                </p>
              </div>
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <VCol cols="12" sm="6" md="3">
        <VCard>
          <VCardText>
            <div class="d-flex align-center">
              <VAvatar color="success" variant="tonal" class="me-3">
                <VIcon>lucide:grid-3x3</VIcon>
              </VAvatar>
              <div>
                <h4 class="text-headline-large mb-0">
                  {{ stats.components }}
                </h4>
                <p class="text-body-medium text-medium-emphasis mb-0">
                  Components
                </p>
              </div>
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <VCol cols="12" sm="6" md="3">
        <VCard>
          <VCardText>
            <div class="d-flex align-center">
              <VAvatar color="warning" variant="tonal" class="me-3">
                <VIcon>lucide:list-ordered</VIcon>
              </VAvatar>
              <div>
                <h4 class="text-headline-large mb-0">
                  {{ stats.sections }}
                </h4>
                <p class="text-body-medium text-medium-emphasis mb-0">
                  Sections
                </p>
              </div>
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <VCol cols="12" sm="6" md="3">
        <VCard>
          <VCardText>
            <div class="d-flex align-center">
              <VAvatar color="info" variant="tonal" class="me-3">
                <VIcon>lucide:grid-2x2</VIcon>
              </VAvatar>
              <div>
                <h4 class="text-headline-large mb-0">
                  {{ stats.applicationTypes }}
                </h4>
                <p class="text-body-medium text-medium-emphasis mb-0">
                  Application Types
                </p>
              </div>
            </div>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Main Builder Cards -->
    <VRow>
      <!-- Visual Builder Card -->
      <VCol cols="12" md="6">
        <VCard
          class="cursor-pointer"
          hover
          @click="navigateTo('builder')"
          color="purple-lighten-5"
          elevation="2"
        >
          <VCardText class="text-center pa-6">
            <VAvatar size="72" color="purple" variant="tonal" class="mb-4">
              <VIcon size="36">
                lucide:layout-panel-top
              </VIcon>
            </VAvatar>
            <h3 class="text-headline-medium mb-2">
              🎨 WYSIWYG Editor
            </h3>
            <p class="text-body-large mb-0">
              <strong>Visual Builder:</strong> Create & arrange form components for wizard steps
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <!-- Application Builder Card -->
      <VCol cols="12" md="6">
        <VCard
          class="cursor-pointer"
          hover
          @click="navigateTo('application-builder')"
          color="indigo-lighten-5"
          elevation="2"
        >
          <VCardText class="text-center pa-6">
            <VAvatar size="72" color="indigo" variant="tonal" class="mb-4">
              <VIcon size="36">
                lucide:file-cog
              </VIcon>
            </VAvatar>
            <h3 class="text-headline-medium mb-2">
              📋 Configure Applications
            </h3>
            <p class="text-body-large mb-0">
              <strong>Application Builder:</strong> Select steps & components for each application type
            </p>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Recent Activity -->
    <VCard class="mt-6">
      <VCardTitle>
        <VIcon class="me-2">
          lucide:history
        </VIcon>
        Recent Activity
      </VCardTitle>
      <VDivider />
      <VCardText>
        <VList>
          <VListItem
            v-for="(activity, index) in recentActivity"
            :key="index"
          >
            <template #prepend>
              <VAvatar :color="activity.color" size="40" variant="tonal">
                <VIcon>{{ activity.icon }}</VIcon>
              </VAvatar>
            </template>
            <VListItemTitle>{{ activity.title }}</VListItemTitle>
            <VListItemSubtitle>{{ activity.subtitle }}</VListItemSubtitle>
            <template #append>
              <span class="text-body-small text-medium-emphasis">
                {{ activity.time }}
              </span>
            </template>
          </VListItem>
        </VList>
      </VCardText>
    </VCard>
  </VContainer>
</template>

<script setup lang="ts">

import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import templateManagementService from '@/services/templateManagementService'

const router = useRouter()

const stats = ref({
  templates: 0,
  components: 0,
  sections: 0,
  applicationTypes: 0,
})

const recentActivity = ref([
  {
    icon: 'lucide:file-plus',
    title: 'Template uploaded',
    subtitle: 'Commercial Application Template',
    time: '2 hours ago',
    color: 'primary',
  },
  {
    icon: 'lucide:puzzle',
    title: 'Component created',
    subtitle: 'Broker Information Form',
    time: '5 hours ago',
    color: 'success',
  },
  {
    icon: 'lucide:link',
    title: 'Section updated',
    subtitle: 'Linked 3 components to Business Info section',
    time: '1 day ago',
    color: 'warning',
  },
])

const navigateTo = (page: string) => {
  router.push(`/admin/template-management/${page}`)
}

const loadStats = async () => {
  try {
    // Load stats in parallel
    const [templates, components, sections, applicationTypes] = await Promise.all([
      templateManagementService.getTemplates({ per_page: 1 }),
      templateManagementService.getComponents({ per_page: 1 }),
      templateManagementService.getSections({ per_page: 1 }),
      templateManagementService.getApplicationTypes({ per_page: 1 }),
    ])

    stats.value = {
      templates: (templates as any).pagination?.total || 0,
      components: (components as any).pagination?.total || 0,
      sections: (sections as any).pagination?.total || 0,
      applicationTypes: (applicationTypes as any).length || 0,
    }
  }
  catch (error) {
    console.error('Failed to load stats:', error)
  }
}

onMounted(() => {
  loadStats()
})
</script>

<style scoped>
.cursor-pointer {
  cursor: pointer;
  transition: transform 0.2s;
}

.cursor-pointer:hover {
  transform: translateY(-4px);
}
</style>

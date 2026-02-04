<template>
  <VContainer fluid class="pa-6">
    <!-- Page Header -->
    <div class="d-flex align-center mb-6">
      <VIcon size="32" color="primary" class="me-3">
        mdi-cog-outline
      </VIcon>
      <div>
        <h2 class="text-h4 mb-1">
          Template Management
        </h2>
        <p class="text-body-1 text-medium-emphasis mb-0">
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
                <VIcon>mdi-file-document-outline</VIcon>
              </VAvatar>
              <div>
                <h4 class="text-h4 mb-0">
                  {{ stats.templates }}
                </h4>
                <p class="text-body-2 text-medium-emphasis mb-0">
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
                <VIcon>mdi-view-module-outline</VIcon>
              </VAvatar>
              <div>
                <h4 class="text-h4 mb-0">
                  {{ stats.components }}
                </h4>
                <p class="text-body-2 text-medium-emphasis mb-0">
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
                <VIcon>mdi-view-sequential-outline</VIcon>
              </VAvatar>
              <div>
                <h4 class="text-h4 mb-0">
                  {{ stats.sections }}
                </h4>
                <p class="text-body-2 text-medium-emphasis mb-0">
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
                <VIcon>mdi-application-outline</VIcon>
              </VAvatar>
              <div>
                <h4 class="text-h4 mb-0">
                  {{ stats.applicationTypes }}
                </h4>
                <p class="text-body-2 text-medium-emphasis mb-0">
                  Application Types
                </p>
              </div>
            </div>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Management Cards -->
    <VRow>
      <!-- Visual Builder Card (NEW - Primary Tool) -->
      <VCol cols="12" md="6" lg="4">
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
                ri-layout-masonry-line
              </VIcon>
            </VAvatar>
            <h3 class="text-h6 mb-2">
              🎨 Visual Builder
            </h3>
            <p class="text-body-2 text-medium-emphasis mb-0">
              <strong>WYSIWYG Editor:</strong> Create & arrange form components for wizard steps
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <!-- Application Builder Card (NEW - Primary Tool) -->
      <VCol cols="12" md="6" lg="4">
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
                ri-file-settings-line
              </VIcon>
            </VAvatar>
            <h3 class="text-h6 mb-2">
              📋 Application Builder
            </h3>
            <p class="text-body-2 text-medium-emphasis mb-0">
              <strong>Configure Applications:</strong> Select steps & components for each application type
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <!-- Template Manager Card -->
      <VCol cols="12" md="6" lg="4">
        <VCard
          class="cursor-pointer"
          hover
          @click="navigateTo('templates')"
        >
          <VCardText class="text-center pa-6">
            <VAvatar size="64" color="primary" variant="tonal" class="mb-4">
              <VIcon size="32">
                mdi-file-document-multiple-outline
              </VIcon>
            </VAvatar>
            <h3 class="text-h6 mb-2">
              Template Manager
            </h3>
            <p class="text-body-2 text-medium-emphasis mb-0">
              Upload Word templates, extract placeholders, manage template library
            </p>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Secondary Tools -->
    <VRow class="mt-4">
      <!-- Component Library Card -->
      <VCol cols="12" md="6" lg="3">
        <VCard
          class="cursor-pointer"
          hover
          @click="navigateTo('components')"
        >
          <VCardText class="text-center pa-6">
            <VAvatar size="64" color="success" variant="tonal" class="mb-4">
              <VIcon size="32">
                mdi-puzzle-outline
              </VIcon>
            </VAvatar>
            <h3 class="text-h6 mb-2">
              Component Library
            </h3>
            <p class="text-body-2 text-medium-emphasis mb-0">
              View all reusable form components (advanced)
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <!-- Section Manager Card -->
      <VCol cols="12" md="6" lg="3">
        <VCard
          class="cursor-pointer"
          hover
          @click="navigateTo('sections')"
        >
          <VCardText class="text-center pa-6">
            <VAvatar size="64" color="warning" variant="tonal" class="mb-4">
              <VIcon size="32">
                mdi-group
              </VIcon>
            </VAvatar>
            <h3 class="text-h6 mb-2">
              Section Manager
            </h3>
            <p class="text-body-2 text-medium-emphasis mb-0">
              View wizard steps & linked components (advanced)
            </p>
          </VCardText>
        </VCard>
      </VCol>

      <!-- Application Type Builder Card -->
      <VCol cols="12" md="6" lg="3">
        <VCard
          class="cursor-pointer"
          hover
          @click="navigateTo('application-types')"
        >
          <VCardText class="text-center pa-6">
            <VAvatar size="64" color="info" variant="tonal" class="mb-4">
              <VIcon size="32">
                mdi-file-cog-outline
              </VIcon>
            </VAvatar>
            <h3 class="text-h6 mb-2">
              Application Types
            </h3>
            <p class="text-body-2 text-medium-emphasis mb-0">
              View all application type configurations (advanced)
            </p>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Recent Activity -->
    <VCard class="mt-6">
      <VCardTitle>
        <VIcon class="me-2">
          mdi-history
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
              <span class="text-caption text-medium-emphasis">
                {{ activity.time }}
              </span>
            </template>
          </VListItem>
        </VList>
      </VCardText>
    </VCard>
  </VContainer>
</template>

<script setup>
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
    icon: 'mdi-file-document-plus',
    title: 'Template uploaded',
    subtitle: 'Commercial Application Template',
    time: '2 hours ago',
    color: 'primary',
  },
  {
    icon: 'mdi-puzzle',
    title: 'Component created',
    subtitle: 'Broker Information Form',
    time: '5 hours ago',
    color: 'success',
  },
  {
    icon: 'mdi-link',
    title: 'Section updated',
    subtitle: 'Linked 3 components to Business Info section',
    time: '1 day ago',
    color: 'warning',
  },
])

const navigateTo = (page) => {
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
      templates: templates.pagination?.total || 0,
      components: components.pagination?.total || 0,
      sections: sections.pagination?.total || 0,
      applicationTypes: applicationTypes.length || 0,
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

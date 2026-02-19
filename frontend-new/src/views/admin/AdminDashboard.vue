<script setup lang="ts">

interface AdminCard {
  title: string
  description: string
  icon: string
  color: string
  links: { label: string; to: string; icon?: string }[]
}

const sections: AdminCard[] = [
  {
    title: 'People & Organization',
    description: 'Manage users, brokerages, and branches.',
    icon: 'ri-team-line',
    color: 'primary',
    links: [
      { label: 'User Management', to: '/admin/user-management', icon: 'ri-user-settings-line' },
      { label: 'Brokerages', to: '/admin/organizations/brokerages', icon: 'ri-building-line' },
      { label: 'Branches', to: '/admin/organizations/branches', icon: 'ri-building-2-line' },
      { label: 'Lines of Business', to: '/admin/organizations/line-of-business', icon: 'ri-file-list-3-line' },
    ],
  },
  {
    title: 'Templates & Categories',
    description: 'Manage document templates, application types, and categories.',
    icon: 'ri-file-settings-line',
    color: 'success',
    links: [
      { label: 'System Templates', to: '/admin/templates', icon: 'ri-file-list-3-line' },
      { label: 'Visual Builder', to: '/admin/template-management/builder', icon: 'ri-brush-line' },
      { label: 'Application Builder', to: '/admin/template-management/application-builder', icon: 'ri-layout-masonry-line' },
      { label: 'Application Types', to: '/admin/template-management/application-types', icon: 'ri-apps-line' },
    ],
  },
  {
    title: 'Insurance Companies',
    description: 'Update company information and configure commission agreements per company.',
    icon: 'ri-building-4-line',
    color: 'warning',
    links: [
      { label: 'Manage Companies', to: '/insurance-companies', icon: 'ri-building-4-line' },
    ],
  },
  {
    title: 'Commission System',
    description: 'View commission reports and track earnings.',
    icon: 'ri-percent-line',
    color: 'info',
    links: [
      { label: 'Commission Reports', to: '/admin/commissions/reports', icon: 'ri-bar-chart-box-line' },
    ],
  },
  {
    title: 'Billing & Statements',
    description: 'Reconcile insurer statements and track billing ledger entries.',
    icon: 'ri-file-list-2-line',
    color: 'secondary',
    links: [
      { label: 'Insurer Statements', to: '/admin/billing/statements', icon: 'ri-file-list-2-line' },
    ],
  },
  {
    title: 'System',
    description: 'System settings, data integrity tools, and email templates.',
    icon: 'ri-settings-3-line',
    color: 'error',
    links: [
      { label: 'System Settings', to: '/admin/system-settings', icon: 'ri-settings-3-line' },
      { label: 'Data Integrity', to: '/data-integrity', icon: 'ri-database-2-line' },
      { label: 'Email Templates', to: '/email-templates', icon: 'ri-mail-settings-line' },
    ],
  },
]

const colorMap: Record<string, string> = {
  primary: 'rgb(var(--v-theme-primary))',
  success: 'rgb(var(--v-theme-success))',
  warning: 'rgb(var(--v-theme-warning))',
  info: 'rgb(var(--v-theme-info))',
  secondary: 'rgb(var(--v-theme-secondary))',
  error: 'rgb(var(--v-theme-error))',
}
</script>

<template>
  <VContainer fluid class="pa-6">
    <!-- Header -->
    <div class="d-flex align-center mb-6">
      <VIcon icon="ri-shield-user-line" size="32" color="primary" class="me-3" />
      <div>
        <h1 class="text-h4 font-weight-bold mb-0">
          Admin Dashboard
        </h1>
        <p class="text-body-2 text-medium-emphasis mb-0">
          Administrative controls — restricted to administrators only
        </p>
      </div>
    </div>

    <VRow>
      <VCol
        v-for="section in sections"
        :key="section.title"
        cols="12"
        md="6"
        lg="4"
      >
        <VCard height="100%" elevation="1">
          <!-- Card Header -->
          <div
            class="pa-4 d-flex align-center"
            :style="`background: ${colorMap[section.color]}18; border-bottom: 3px solid ${colorMap[section.color]}`"
          >
            <VIcon
              :icon="section.icon"
              size="28"
              :color="section.color"
              class="me-3"
            />
            <div>
              <div class="text-subtitle-1 font-weight-bold">
                {{ section.title }}
              </div>
              <div class="text-caption text-medium-emphasis">
                {{ section.description }}
              </div>
            </div>
          </div>

          <!-- Links -->
          <VList density="compact" nav class="pa-2">
            <VListItem
              v-for="link in section.links"
              :key="link.to"
              :to="link.to"
              rounded="lg"
              class="mb-1"
            >
              <template #prepend>
                <VIcon
                  :icon="link.icon || 'ri-arrow-right-s-line'"
                  size="18"
                  :color="section.color"
                  class="me-1"
                />
              </template>
              <VListItemTitle class="text-body-2">
                {{ link.label }}
              </VListItemTitle>
              <template #append>
                <VIcon icon="ri-arrow-right-s-line" size="16" color="medium-emphasis" />
              </template>
            </VListItem>
          </VList>
        </VCard>
      </VCol>
    </VRow>
  </VContainer>
</template>

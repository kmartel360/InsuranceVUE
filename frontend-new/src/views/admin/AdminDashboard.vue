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
    icon: 'lucide:users',
    color: 'primary',
    links: [
      { label: 'User Management', to: '/admin/user-management', icon: 'lucide:user-cog' },
      { label: 'Brokerages', to: '/admin/organizations/brokerages', icon: 'lucide:building' },
      { label: 'Branches', to: '/admin/organizations/branches', icon: 'lucide:building-2' },
      { label: 'Lines of Business', to: '/admin/organizations/line-of-business', icon: 'lucide:files' },
    ],
  },
  {
    title: 'Templates & Categories',
    description: 'Manage document templates, application types, and categories.',
    icon: 'lucide:file-cog',
    color: 'success',
    links: [
      { label: 'System Templates', to: '/admin/templates', icon: 'lucide:files' },
      { label: 'Template Management', to: '/admin/template-management', icon: 'lucide:settings' },
      { label: 'Visual Builder', to: '/admin/template-management/builder', icon: 'lucide:paintbrush' },
      { label: 'Application Builder', to: '/admin/template-management/application-builder', icon: 'lucide:layout-panel-top' },
      { label: 'Application Types', to: '/admin/template-management/application-types', icon: 'lucide:grid-2x2' },
    ],
  },
  {
    title: 'Insurance Companies',
    description: 'Update company information and configure commission agreements per company.',
    icon: 'lucide:building',
    color: 'warning',
    links: [
      { label: 'Manage Companies', to: '/insurance-companies', icon: 'lucide:building' },
    ],
  },
  {
    title: 'Commission System',
    description: 'View commission reports and track earnings.',
    icon: 'lucide:percent',
    color: 'info',
    links: [
      { label: 'Commission Reports', to: '/admin/commissions/reports', icon: 'lucide:bar-chart-3' },
    ],
  },
  {
    title: 'Billing & Statements',
    description: 'Reconcile insurer statements and track billing ledger entries.',
    icon: 'lucide:file-text',
    color: 'secondary',
    links: [
      { label: 'Insurer Statements', to: '/admin/billing/statements', icon: 'lucide:file-text' },
    ],
  },
  {
    title: 'System',
    description: 'System settings, data integrity tools, and email templates.',
    icon: 'lucide:settings-2',
    color: 'error',
    links: [
      { label: 'System Settings', to: '/admin/system-settings', icon: 'lucide:settings-2' },
      { label: 'Data Integrity', to: '/data-integrity', icon: 'lucide:database' },
      { label: 'Data Migration', to: '/admin/data-migration', icon: 'lucide:database-zap' },
      { label: 'Email Templates', to: '/email-templates', icon: 'lucide:mail' },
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
      <VIcon icon="lucide:shield-check" size="32" color="primary" class="me-3" />
      <div>
        <h1 class="text-headline-large font-weight-bold mb-0">
          Admin Dashboard
        </h1>
        <p class="text-body-medium text-medium-emphasis mb-0">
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
              <div class="text-body-large font-weight-bold">
                {{ section.title }}
              </div>
              <div class="text-body-small text-medium-emphasis">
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
                  :icon="link.icon || 'lucide:chevron-right'"
                  size="18"
                  :color="section.color"
                  class="me-1"
                />
              </template>
              <VListItemTitle class="text-body-medium">
                {{ link.label }}
              </VListItemTitle>
              <template #append>
                <VIcon icon="lucide:chevron-right" size="16" color="medium-emphasis" />
              </template>
            </VListItem>
          </VList>
        </VCard>
      </VCol>
    </VRow>
  </VContainer>
</template>

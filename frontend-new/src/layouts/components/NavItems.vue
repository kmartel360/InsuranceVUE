<script setup lang="ts">
import VerticalNavSectionTitle from '@/@layouts/components/VerticalNavSectionTitle.vue'
import VerticalNavGroup from '@layouts/components/VerticalNavGroup.vue'
import VerticalNavLink from '@layouts/components/VerticalNavLink.vue'
</script>

<template>  <!-- 👉 Dashboard -->
  <VerticalNavLink
    :item="{
      title: 'Dashboard',
      to: '/dashboard',
      icon: 'ri-dashboard-line',
    }"
  />
  <!-- 👉 Insurance Management -->
  <VerticalNavSectionTitle
    :item="{
      heading: 'Insurance Management',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Clients',
      to: '/clients',
      icon: 'ri-group-line',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Activities',
      to: '/activities',
      icon: 'ri-list-check-2',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Renewals',
      to: '/renewals',
      icon: 'ri-restart-line',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Marketing',
      to: '/marketing',
      icon: 'ri-megaphone-line',
    }"
  />

  <!-- 👉 Analytics -->
  <VerticalNavSectionTitle
    :item="{
      heading: 'Analytics',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Book of Business',
      to: '/analytics/book-of-business',
      icon: 'ri-building-line',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Earnings',
      to: '/analytics/earnings',
      icon: 'ri-money-dollar-circle-line',
    }"
  />

  <!-- 👉 Financials -->
  <VerticalNavSectionTitle
    :item="{
      heading: 'Financials',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Budget',
      to: '/budget',
      icon: 'ri-money-dollar-box-line',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Tax Estimator',
      to: '/tax-estimator',
      icon: 'ri-calculator-line',
    }"
  />

  <!-- 👉 Reference Data -->
  <VerticalNavSectionTitle
    :item="{
      heading: 'Contact Management',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Insurance Companies',
      to: '/insurance-companies',
      icon: 'ri-building-4-line',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Contacts',
      to: '/contacts',
      icon: 'ri-contacts-line',
    }"
  />

  <!-- 👉 Settings -->
  <VerticalNavSectionTitle
    :item="{
      heading: 'Settings',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Data Integrity',
      icon: 'ri-database-2-line',
      to: '/data-integrity',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Email Templates',
      icon: 'ri-mail-settings-line',
      to: '/email-templates',
    }"
  />

  <VerticalNavGroup
    :item="{
      title: 'Template Builder',
      icon: 'ri-brush-line',
    }"
  >
    <VerticalNavLink
      :item="{
        title: 'Visual Builder',
        to: '/admin/template-management/builder',
      }"
    />
    <VerticalNavLink
      :item="{
        title: 'Application Builder',
        to: '/admin/template-management/application-builder',
      }"
    />
  </VerticalNavGroup>

  
  <VerticalNavLink
    :item="{
      title: 'Account Settings',
      icon: 'ri-user-settings-line',
      to: '/account-settings',
    }"
  />

  <!-- 👉 Administration -->
  <VerticalNavSectionTitle
    :item="{
      heading: 'Administration',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'System Settings',
      icon: 'ri-settings-3-line',
      to: '/admin/system-settings',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'User Management',
      icon: 'ri-user-settings-line',
      to: '/admin/user-management',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Templates & Categories',
      icon: 'ri-file-list-3-line',
      to: '/admin/templates',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Template Management',
      icon: 'ri-file-settings-line',
      to: '/admin/template-management',
    }"
  />

  <!-- 👉 Organizations -->
  <VerticalNavSectionTitle
    :item="{
      heading: 'Organizations',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Brokerages',
      icon: 'ri-building-line',
      to: '/admin/organizations/brokerages',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Branches',
      icon: 'ri-building-2-line',
      to: '/admin/organizations/branches',
    }"
  />

  <!-- 👉 Commissions -->
  <VerticalNavSectionTitle
    :item="{
      heading: 'Commissions',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Commission Structures',
      icon: 'ri-percent-line',
      to: '/admin/commissions/structures',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Company Agreements',
      icon: 'ri-file-text-line',
      to: '/admin/commissions/agreements',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Commission Reports',
      icon: 'ri-bar-chart-box-line',
      to: '/admin/commissions/reports',
    }"
  />

  <!-- 👉 Billing -->
  <VerticalNavSectionTitle
    :item="{
      heading: 'Billing',
    }"
  />

  <VerticalNavLink
    :item="{
      title: 'Insurer Statements',
      icon: 'ri-file-list-2-line',
      to: '/admin/billing/statements',
    }"
  />
</template>
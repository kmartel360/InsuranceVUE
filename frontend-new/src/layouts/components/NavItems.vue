<script setup>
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
      title: 'Todos',
      to: '/todos',
      icon: 'ri-todo-line',
    }"
  />
  
  <!-- <VerticalNavLink
    :item="{
      title: 'Certificates',
      to: '/certificates',
      icon: 'ri-award-line',
    }"
  /> -->
  <!-- ARCHIVED: Old certificate page - use Templates page instead -->
  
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
      title: 'Document Categories',
      icon: 'ri-folder-settings-line',
      to: '/admin/document-categories',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Document Templates',
      icon: 'ri-file-text-line',
      to: '/admin/templates',
    }"
  />
</template>
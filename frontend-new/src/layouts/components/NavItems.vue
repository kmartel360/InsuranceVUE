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
      icon: 'mdi-view-dashboard',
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
      icon: 'mdi-account-group',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Policies',
      to: '/policies',
      icon: 'mdi-file-document',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Todos',
      to: '/todos',
      icon: 'mdi-checkbox-marked-circle',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Contacts',
      to: '/contacts',
      icon: 'mdi-account-box',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Certificates',
      to: '/certificates',
      icon: 'mdi-certificate',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Renewals',
      to: '/renewals',
      icon: 'mdi-refresh-circle',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Insurance Companies',
      to: '/insurance-companies',
      icon: 'mdi-domain',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Budget',
      to: '/budget',
      icon: 'mdi-cash-multiple',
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

  <!-- 👉 Tax Tools -->
  <VerticalNavSectionTitle
    :item="{
      heading: 'Tax Tools',
    }"
  />
  
  <VerticalNavLink
    :item="{
      title: 'Tax Estimator',
      to: '/tax-estimator',
      icon: 'ri-calculator-line',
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
      title: 'Account Settings',
      icon: 'ri-user-settings-line',
      to: '/account-settings',
    }"
  />
</template>

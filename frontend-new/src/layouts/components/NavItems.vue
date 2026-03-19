<script setup lang="ts">
import VerticalNavSectionTitle from '@/@layouts/components/VerticalNavSectionTitle.vue'
import VerticalNavLink from '@layouts/components/VerticalNavLink.vue'
import { computed } from 'vue'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const isAdmin = computed(() => authStore.user?.is_admin === true)
</script>

<template>
  <!-- 👉 Dashboard -->
  <VerticalNavLink
    :item="{
      title: 'Dashboard',
      to: '/dashboard',
      icon: 'lucide:layout-dashboard',
    }"
  />

  <!-- 👉 Insurance Management -->
  <VerticalNavSectionTitle
    :item="{ heading: 'Insurance Management' }"
  />
  <VerticalNavLink
    :item="{
      title: 'Clients',
      to: '/clients',
      icon: 'lucide:users',
    }"
  />
  <VerticalNavLink
    :item="{
      title: 'Activities',
      to: '/activities',
      icon: 'lucide:list-checks-2',
    }"
  />
  <VerticalNavLink
    :item="{
      title: 'Renewals',
      to: '/renewals',
      icon: 'lucide:rotate-ccw',
    }"
  />
  <VerticalNavLink
    :item="{
      title: 'Marketing',
      to: '/marketing',
      icon: 'lucide:megaphone',
    }"
  />

  <!-- 👉 Analytics -->
  <VerticalNavSectionTitle
    :item="{ heading: 'Analytics' }"
  />
  <VerticalNavLink
    :item="{
      title: 'Book of Business',
      to: '/analytics/book-of-business',
      icon: 'lucide:building',
    }"
  />
  <VerticalNavLink
    :item="{
      title: 'Earnings',
      to: '/analytics/earnings',
      icon: 'lucide:circle-dollar-sign',
    }"
  />

  <!-- 👉 Financials -->
  <VerticalNavSectionTitle
    :item="{ heading: 'Financials' }"
  />
  <VerticalNavLink
    :item="{
      title: 'Budget',
      to: '/budget',
      icon: 'lucide:dollar-sign',
    }"
  />
  <VerticalNavLink
    :item="{
      title: 'Tax Estimator',
      to: '/tax-estimator',
      icon: 'lucide:calculator',
    }"
  />

  <!-- 👉 Reference -->
  <VerticalNavSectionTitle
    :item="{ heading: 'Reference' }"
  />
  <VerticalNavLink
    :item="{
      title: 'Insurance Companies',
      to: '/insurance-companies',
      icon: 'lucide:building',
    }"
  />
  <VerticalNavLink
    :item="{
      title: 'Contacts',
      to: '/contacts',
      icon: 'lucide:contact-2',
    }"
  />

  <!-- 👉 Account -->
  <VerticalNavSectionTitle
    :item="{ heading: 'Account' }"
  />
  <VerticalNavLink
    :item="{
      title: 'Email Templates',
      icon: 'lucide:mail',
      to: '/email-templates',
    }"
  />
  <VerticalNavLink
    :item="{
      title: 'Account Settings',
      icon: 'lucide:settings',
      to: '/account-settings',
     }"
  />

  <!-- 👉 Admin — visible to admins only -->
  <template v-if="isAdmin">
    <VerticalNavSectionTitle
      :item="{ heading: 'Administration' }"
    />
    <VerticalNavLink
      :item="{
        title: 'Admin Panel',
        icon: 'lucide:shield-check',
        to: '/admin/dashboard',
      }"
    />
    <VerticalNavLink
      :item="{
        title: 'Template Management',
        icon: 'lucide:layout-panel-top',
        to: '/admin/template-management',
      }"
    />
    <VerticalNavLink
      :item="{
        title: 'Visual Builder',
        icon: 'lucide:pencil-ruler',
        to: '/admin/template-management/builder',
      }"
    />
    <VerticalNavLink
      :item="{
        title: 'Application Builder',
        icon: 'lucide:file-cog',
        to: '/admin/template-management/application-builder',
      }"
    />
  </template>
</template>

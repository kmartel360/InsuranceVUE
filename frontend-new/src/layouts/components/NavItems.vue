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
      icon: 'ri-dashboard-line',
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
    :item="{ heading: 'Analytics' }"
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
    :item="{ heading: 'Financials' }"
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

  <!-- 👉 Reference -->
  <VerticalNavSectionTitle
    :item="{ heading: 'Reference' }"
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

  <!-- 👉 Account -->
  <VerticalNavSectionTitle
    :item="{ heading: 'Account' }"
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

  <!-- 👉 Admin — visible to admins only -->
  <template v-if="isAdmin">
    <VerticalNavSectionTitle
      :item="{ heading: 'Administration' }"
    />
    <VerticalNavLink
      :item="{
        title: 'Admin Panel',
        icon: 'ri-shield-user-line',
        to: '/admin/dashboard',
      }"
    />
  </template>
</template>

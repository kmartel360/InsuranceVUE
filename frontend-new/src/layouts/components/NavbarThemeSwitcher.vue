<script setup lang="ts">
const themes = [
  {
    name: 'light',
    icon: 'lucide:sun',
  },
  {
    name: 'dark',
    icon: 'lucide:moon',
  },
]
</script>

<template>
  <ThemeSwitcher :themes="themes" />
</template>

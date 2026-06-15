<template>
  <div class="min-h-screen bg-surface-ground flex items-center justify-center">
    <div class="text-center">
      <h1 class="text-6xl font-bold text-surface-300 mb-4">404</h1>
      <p class="text-surface-500 mb-6">Page not found</p>
      <Button label="Go Home" icon="pi pi-home" @click="router.push('/')" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from "vue-router";
const router = useRouter();
</script>

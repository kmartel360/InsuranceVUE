<template>
  <!-- Loading state -->
  <div v-if="loading" class="space-y-4">
    <slot name="loading">
      <Skeleton height="2rem" width="16rem" />
      <Skeleton height="10rem" />
      <Skeleton height="10rem" />
    </slot>
  </div>

  <!-- Error state -->
  <div
    v-else-if="error"
    class="flex flex-col items-center justify-center h-64 gap-3 text-surface-500"
  >
    <slot name="error" :error="error">
      <i class="pi pi-exclamation-circle text-4xl text-red-400" />
      <p class="m-0 text-sm">{{ error }}</p>
      <Button v-if="onRetry" label="Retry" size="small" severity="secondary" @click="onRetry" />
    </slot>
  </div>

  <!-- Content -->
  <slot v-else />
</template>

<script setup lang="ts">
defineProps<{
  loading: boolean;
  error?: string | null;
  onRetry?: () => void;
}>();
</script>

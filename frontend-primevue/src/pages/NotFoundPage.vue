<template>
  <div class="min-h-screen bg-surface-ground flex items-center justify-center p-4">
    <section
      class="w-full max-w-sm rounded-[2px] border border-surface-200 bg-surface-0 px-6 py-8 text-center"
    >
      <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500 mb-1">
        Error
      </div>
      <h1 class="text-4xl font-bold tabular-nums tracking-tight text-surface-900 m-0 mb-2">404</h1>
      <p class="text-sm text-surface-500 m-0 mb-5">The requested page could not be found.</p>
      <Button label="Go to Dashboard" icon="pi pi-home" size="small" @click="router.push('/')" />
    </section>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from "vue-router";
const router = useRouter();
</script>

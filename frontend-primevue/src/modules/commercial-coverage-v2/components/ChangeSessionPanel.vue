<template>
  <Card class="detail-card">
    <template #title>
      <div class="flex w-full items-center justify-between">
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
          >Pending Changes</span
        >
        <Tag v-if="entries.length" :value="String(entries.length)" severity="info" />
      </div>
    </template>
    <template #content>
      <div v-if="entries.length === 0" class="py-6 text-center text-sm text-surface-400">
        No changes yet. Edit the coverage to see a summary here.
      </div>
      <div v-else class="flex max-h-[28rem] flex-col divide-y divide-surface-200 overflow-y-auto">
        <div v-for="(e, i) in entries" :key="i" class="py-2">
          <p class="text-xs text-surface-400 m-0">{{ e.section }}</p>
          <p class="text-sm font-semibold text-surface-900 m-0">{{ e.field }}</p>
          <p class="text-sm text-surface-700 m-0">
            <span class="text-surface-400">{{ e.before }}</span>
            <i class="pi pi-arrow-right mx-1 text-xs text-surface-400" />
            <span>{{ e.after }}</span>
          </p>
        </div>
      </div>
      <Button
        label="Commit Changes"
        icon="pi pi-check"
        class="mt-4 w-full"
        :disabled="entries.length === 0"
        @click="$emit('commit')"
      />
    </template>
  </Card>
</template>

<script setup lang="ts">
import Card from "primevue/card";
import Tag from "primevue/tag";
import Button from "primevue/button";
import type { DiffEntry } from "../utils/diffSnapshot";

defineProps<{ entries: DiffEntry[] }>();
defineEmits<{ commit: [] }>();
</script>

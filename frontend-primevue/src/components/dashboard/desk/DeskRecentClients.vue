<template>
  <section class="rounded-xl border border-surface-200 bg-surface-0 p-4 space-y-2.5">
    <div class="flex items-center justify-between gap-2">
      <h3 class="m-0 text-sm font-semibold uppercase tracking-wider text-surface-700">
        Recently Viewed
      </h3>
      <RouterLink to="/accounts" class="text-xs font-medium text-primary hover:underline">
        All clients →
      </RouterLink>
    </div>

    <p v-if="clients.length === 0" class="m-0 py-2 text-xs text-surface-500">
      Clients you open will appear here for 1-click return.
    </p>

    <div v-else class="divide-y divide-surface-100">
      <RouterLink
        v-for="client in clients.slice(0, 7)"
        :key="client.customer_code"
        :to="`/accounts/${client.customer_code}`"
        class="flex items-center justify-between gap-2 py-2 first:pt-0 last:pb-0 text-sm hover:text-primary transition-colors"
      >
        <span class="font-medium text-surface-900 truncate">{{ client.name }}</span>
        <span class="text-xs text-surface-400 shrink-0">{{ client.city || client.customer_code }}</span>
      </RouterLink>
    </div>
  </section>
</template>

<script setup lang="ts">
import type { RecentClientRecord } from "@/utils/recentClients";

defineProps<{
  clients: RecentClientRecord[];
}>();
</script>

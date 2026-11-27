<template>
  <section class="im-panel overflow-hidden">
    <div class="im-panel-header">
      <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
        Recently Viewed
      </h3>
    </div>

    <div class="p-4">
      <p v-if="clients.length === 0" class="m-0 py-2 text-xs text-surface-500">
        Clients you open will appear here for 1-click return.
      </p>

      <div v-else class="divide-y divide-surface-100">
        <RouterLink
          v-for="client in clients.slice(0, 7)"
          :key="client.customer_code"
          :to="`/accounts/${client.customer_code}`"
          class="flex items-center justify-between gap-2 py-2 first:pt-0 last:pb-0 text-sm no-underline hover:text-primary transition-colors"
        >
          <span class="font-medium text-surface-900 truncate">{{ client.name }}</span>
          <span class="text-xs text-surface-400 tabular-nums shrink-0">{{
            client.city || client.customer_code
          }}</span>
        </RouterLink>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import type { RecentClientRecord } from "@/utils/recentClients";

defineProps<{
  clients: RecentClientRecord[];
}>();
</script>

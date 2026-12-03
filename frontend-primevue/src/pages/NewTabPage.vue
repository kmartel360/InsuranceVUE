<template>
  <div class="mx-auto max-w-3xl space-y-4 py-4 sm:py-8">
    <!-- Header / Search prompt -->
    <section class="im-panel flex flex-wrap items-center justify-between gap-3 px-4 py-4">
      <div class="flex min-w-0 items-center gap-3">
        <div
          class="flex h-10 w-10 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50"
        >
          <i class="pi pi-compass text-base text-surface-600" aria-hidden="true" />
        </div>
        <div class="min-w-0">
          <h2 class="m-0 text-base font-semibold tracking-tight text-surface-900">New Tab</h2>
          <p class="m-0 mt-0.5 text-xs text-surface-500">
            Jump to a recent client, pick a workspace below, or search across accounts and policies.
          </p>
        </div>
      </div>
      <Button
        label="Search"
        icon="pi pi-search"
        severity="secondary"
        outlined
        size="small"
        @click="focusGlobalSearch"
      >
        <template #default>
          <i class="pi pi-search mr-1.5 text-xs" aria-hidden="true" />
          <span>Search</span>
          <kbd
            class="ml-2 hidden sm:inline-flex items-center rounded-[2px] border border-surface-200 bg-surface-50 px-1 py-0.5 text-[10px] font-semibold font-sans text-surface-500"
          >
            Ctrl K
          </kbd>
        </template>
      </Button>
    </section>

    <!-- Recent Clients -->
    <section v-if="recentClients.length > 0" class="im-panel overflow-hidden">
      <div class="im-panel-header">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Recent Clients
        </h3>
        <span class="text-[11px] tabular-nums text-surface-400">
          {{ recentClients.length }} recent
        </span>
      </div>
      <div class="grid grid-cols-1 divide-y divide-surface-100 sm:grid-cols-2 sm:divide-y-0">
        <button
          v-for="client in recentClients"
          :key="client.customer_code"
          type="button"
          class="flex w-full cursor-pointer items-center justify-between gap-3 border-0 border-b border-surface-100 bg-transparent px-4 py-2.5 text-left transition-colors hover:bg-surface-50 sm:odd:border-r"
          @click="router.replace(`/accounts/${client.customer_code}`)"
        >
          <div class="min-w-0 flex-1">
            <p class="m-0 truncate text-sm font-semibold text-surface-900">{{ client.name }}</p>
            <p class="m-0 mt-0.5 truncate text-xs tabular-nums text-surface-500">
              {{ client.customer_code
              }}<template v-if="client.city">
                · {{ client.city }}<template v-if="client.province">, {{ client.province }}</template>
              </template>
            </p>
          </div>
          <i class="pi pi-arrow-right shrink-0 text-[11px] text-surface-400" aria-hidden="true" />
        </button>
      </div>
    </section>

    <!-- Quick Workspaces -->
    <section class="im-panel overflow-hidden">
      <div class="im-panel-header">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Workspaces
        </h3>
      </div>
      <div class="grid grid-cols-2 gap-px bg-surface-200 sm:grid-cols-3 md:grid-cols-4">
        <button
          v-for="ws in workspaces"
          :key="ws.to"
          type="button"
          class="flex cursor-pointer items-center gap-2.5 border-none bg-surface-0 px-3.5 py-3 text-left transition-colors hover:bg-surface-50"
          @click="router.replace(ws.to)"
        >
          <i :class="['pi shrink-0 text-sm text-surface-500', ws.icon]" aria-hidden="true" />
          <span class="truncate text-xs font-semibold text-surface-800">{{ ws.label }}</span>
        </button>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onActivated, ref } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import { useAuthStore } from "@/stores/auth";
import { getRecentClients, type RecentClientRecord } from "@/utils/recentClients";

const router = useRouter();
const auth = useAuthStore();

const recentClients = ref<RecentClientRecord[]>(getRecentClients().slice(0, 8));

onActivated(() => {
  recentClients.value = getRecentClients().slice(0, 8);
});

const workspaces = computed(() => {
  const canAccess = (permission?: string): boolean => {
    if (!permission) return true;
    return auth.isAdmin || (typeof auth.hasPermission === "function" ? auth.hasPermission(permission) : true);
  };
  const base: Array<{ label: string; to: string; icon: string; permission?: string }> = [
    { label: "Dashboard", to: "/dashboard", icon: "pi-home" },
    { label: "Book of Business", to: "/rewrite-book-of-business", icon: "pi-briefcase" },
    { label: "Renewals", to: "/rewrite-renewals", icon: "pi-calendar" },
    { label: "Prospects", to: "/prospects", icon: "pi-user-plus" },
    { label: "To-Do & Activities", to: "/activities", icon: "pi-list-check" },
    { label: "Earnings", to: "/rewrite-earnings", icon: "pi-chart-line", permission: "commissions.read" },
    { label: "Email Templates", to: "/email-templates", icon: "pi-envelope" },
    { label: "Social Content", to: "/social-content", icon: "pi-images", permission: "marketing.manage" },
  ];
  const visible = base.filter((ws) => canAccess(ws.permission));
  if (auth.isAdmin) {
    visible.push({ label: "Admin", to: "/admin", icon: "pi-cog" });
  }
  return visible;
});

function focusGlobalSearch() {
  const input = document.getElementById("global-workspace-search") as HTMLInputElement | null;
  input?.focus();
}
</script>

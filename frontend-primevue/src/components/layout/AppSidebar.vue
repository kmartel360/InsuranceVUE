<template>
  <aside
    :class="[
      'flex flex-col bg-navy-900 border-r border-white/10 transition-all duration-200 pt-[env(safe-area-inset-top)]',
      // Mobile: fixed overlay controlled by transform and shadow
      'fixed inset-y-0 left-0 z-50 w-[248px]',
      mobileOpen ? 'translate-x-0 shadow-[0_4px_20px_rgba(0,0,0,0.28)]' : '-translate-x-full',
      // Desktop: back to normal flow
      'md:static md:z-auto md:translate-x-0 md:shadow-none md:h-full md:shrink-0',
      collapsed ? 'md:w-[60px]' : 'md:w-[248px]',
    ]"
    aria-label="Primary navigation"
  >
    <!-- Brand Lockup -->
    <div
      :class="[
        'flex items-center h-14 shrink-0 border-b border-white/10',
        collapsed ? 'justify-center px-2' : 'gap-2.5 px-3.5',
      ]"
    >
      <div
        class="w-7 h-7 rounded-[2px] bg-navy-700 border border-white/15 flex items-center justify-center shrink-0"
      >
        <i class="pi pi-shield text-white text-xs" aria-hidden="true" />
      </div>
      <div v-if="!collapsed" class="min-w-0 flex-1">
        <span class="block font-semibold text-white tracking-tight truncate text-sm leading-tight">
          InsureManager
        </span>
      </div>
      <!-- Close button — mobile only -->
      <button
        type="button"
        aria-label="Close navigation"
        class="md:hidden ml-auto flex items-center justify-center w-9 h-9 rounded text-navy-300 hover:text-white hover:bg-navy-800 border-none cursor-pointer bg-transparent shrink-0 transition-colors"
        @click.stop="emit('close')"
      >
        <i class="pi pi-times text-xs" aria-hidden="true" />
      </button>
    </div>

    <!-- Navigation: clicking any item closes the mobile drawer -->
    <nav class="flex-1 overflow-y-auto py-2.5" @click="emit('close')">
      <ul class="list-none m-0 p-0 space-y-0.5 px-2">
        <li v-for="item in navItems" :key="item.to">
          <RouterLink :to="item.to" custom v-slot="{ navigate, isActive }">
            <button
              type="button"
              :title="collapsed ? item.label : undefined"
              :aria-current="isActive ? 'page' : undefined"
              @click="onNavClick($event, item.to, navigate)"
              @auxclick.middle.prevent="openPathInNewTab(item.to)"
              :class="[
                'relative w-full flex items-center rounded-[2px] text-[13px] transition-colors cursor-pointer border-none text-left',
                collapsed ? 'justify-center px-0 py-2' : 'gap-2.5 px-2.5 py-2',
                isActive
                  ? 'bg-navy-700 text-white font-semibold'
                  : 'bg-transparent text-navy-300 font-medium hover:bg-navy-800 hover:text-white',
              ]"
            >
              <!-- Crisp 2px architectural active indicator -->
              <span
                v-if="isActive"
                class="absolute inset-y-1 left-0 w-[2px] bg-white"
                aria-hidden="true"
              />
              <i
                :class="[
                  'pi text-sm shrink-0',
                  item.icon,
                  isActive ? 'text-white' : 'text-navy-300',
                ]"
                aria-hidden="true"
              />
              <span v-if="!collapsed" class="truncate flex-1">{{ item.label }}</span>

              <!-- Collapsed micro-indicator for active counts -->
              <span
                v-if="collapsed && item.to === '/activities' && workQueueBadgeCount > 0"
                class="absolute top-1.5 right-2 h-1.5 w-1.5 rounded-none"
                :class="workQueueOverdue > 0 ? 'bg-red-500' : 'bg-navy-200'"
                aria-hidden="true"
              />
              <span
                v-if="collapsed && item.to === '/prospects' && xDateCount > 0"
                class="absolute top-1.5 right-2 h-1.5 w-1.5 rounded-none bg-amber-500"
                aria-hidden="true"
              />

              <!-- Work queue badge on To-Do & Activities -->
              <span
                v-if="!collapsed && item.to === '/activities' && workQueueBadgeCount > 0"
                class="shrink-0 min-w-[20px] h-[18px] px-1 rounded-[2px] text-[11px] font-semibold tabular-nums inline-flex items-center justify-center"
                :class="
                  workQueueOverdue > 0
                    ? 'bg-red-600 text-white'
                    : 'bg-white/10 border border-white/15 text-navy-100'
                "
                >{{ workQueueBadgeCount }}</span
              >
              <!-- X-Dates badge -->
              <span
                v-if="!collapsed && item.to === '/prospects' && xDateCount > 0"
                class="shrink-0 min-w-[20px] h-[18px] px-1 rounded-[2px] text-[11px] font-semibold tabular-nums inline-flex items-center justify-center border border-amber-400/35 bg-amber-500/20 text-amber-300"
                >{{ xDateCount }}</span
              >
            </button>
          </RouterLink>
        </li>

        <!-- Template Management (non-admin roles with templates.manage) -->
        <template v-if="!auth.isAdmin && canManageTemplates">
          <li class="pt-3 pb-1">
            <div
              v-if="!collapsed"
              class="text-[10px] font-semibold uppercase tracking-wider px-2.5 text-navy-400"
            >
              Templates
            </div>
            <div v-else class="border-t border-white/10 mx-1.5" />
          </li>
          <li v-for="tItem in templateManagerItems" :key="tItem.to">
            <RouterLink :to="tItem.to" custom v-slot="{ navigate, isActive }">
              <button
                type="button"
                :title="collapsed ? tItem.label : undefined"
                :aria-current="isActive ? 'page' : undefined"
                @click="onNavClick($event, tItem.to, navigate)"
                @auxclick.middle.prevent="openPathInNewTab(tItem.to)"
                :class="[
                  'relative w-full flex items-center rounded-[2px] text-[13px] transition-colors cursor-pointer border-none text-left',
                  collapsed ? 'justify-center px-0 py-2' : 'gap-2.5 px-2.5 py-2',
                  isActive
                    ? 'bg-navy-700 text-white font-semibold'
                    : 'bg-transparent text-navy-300 font-medium hover:bg-navy-800 hover:text-white',
                ]"
              >
                <span
                  v-if="isActive"
                  class="absolute inset-y-1 left-0 w-[2px] bg-white"
                  aria-hidden="true"
                />
                <i :class="['pi text-sm shrink-0', tItem.icon]" aria-hidden="true" />
                <span v-if="!collapsed" class="truncate">{{ tItem.label }}</span>
              </button>
            </RouterLink>
          </li>
        </template>

        <!-- Admin item (admin-only) -->
        <template v-if="auth.isAdmin">
          <li class="pt-3 pb-1">
            <div
              v-if="!collapsed"
              class="text-[10px] font-semibold uppercase tracking-wider px-2.5 text-navy-400"
            >
              Admin
            </div>
            <div v-else class="border-t border-white/10 mx-1.5" />
          </li>
          <li>
            <RouterLink :to="adminItem.to" custom v-slot="{ navigate, isActive }">
              <button
                type="button"
                :title="collapsed ? adminItem.label : undefined"
                :aria-current="isActive ? 'page' : undefined"
                @click="onNavClick($event, adminItem.to, navigate)"
                @auxclick.middle.prevent="openPathInNewTab(adminItem.to)"
                :class="[
                  'relative w-full flex items-center rounded-[2px] text-[13px] transition-colors cursor-pointer border-none text-left',
                  collapsed ? 'justify-center px-0 py-2' : 'gap-2.5 px-2.5 py-2',
                  isActive
                    ? 'bg-amber-500/15 text-amber-300 font-semibold'
                    : 'bg-transparent text-amber-400/80 font-medium hover:bg-amber-500/10 hover:text-amber-300',
                ]"
              >
                <span
                  v-if="isActive"
                  class="absolute inset-y-1 left-0 w-[2px] bg-amber-400"
                  aria-hidden="true"
                />
                <i :class="['pi text-sm shrink-0', adminItem.icon]" aria-hidden="true" />
                <span v-if="!collapsed" class="truncate">{{ adminItem.label }}</span>
              </button>
            </RouterLink>
          </li>
        </template>
      </ul>
    </nav>

    <!-- User / logout -->
    <div class="p-2 border-t border-white/10">
      <div v-if="!collapsed && auth.user" class="px-2.5 py-1 mb-0.5">
        <p class="text-[11px] font-medium text-navy-400 m-0 truncate">{{ auth.user.username }}</p>
      </div>
      <button
        type="button"
        :title="collapsed ? 'Sign out' : undefined"
        :aria-label="collapsed ? 'Sign out' : undefined"
        @click="handleLogout"
        :class="[
          'w-full flex items-center rounded-[2px] text-[13px] font-medium transition-colors cursor-pointer border-none bg-transparent text-navy-300 hover:bg-red-600/20 hover:text-red-300',
          collapsed ? 'justify-center px-0 py-2' : 'gap-2.5 px-2.5 py-2',
        ]"
      >
        <i class="pi pi-sign-out text-sm shrink-0" aria-hidden="true" />
        <span v-if="!collapsed">Sign out</span>
      </button>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useAuthStore } from "@/stores/auth";
import { useTabStore, NEW_TAB_PATH } from "@/stores/tabs";
import { prospectsApi } from "@/services/prospectsApi";
import {
  workQueueApi,
  WORK_QUEUE_UPDATED_EVENT,
  type WorkQueueCounts,
} from "@/services/workQueueApi";

defineProps<{ collapsed: boolean; mobileOpen?: boolean }>();
const emit = defineEmits<{ close: [] }>();

const route = useRoute();

function openPathInNewTab(path: string) {
  try {
    useTabStore().pendingNewTab = true;
  } catch {
    // Pinia unavailable in isolated unit tests
  }
  void router.push(path);
}

function onNavClick(event: MouseEvent, path: string, navigate: (e?: MouseEvent) => void) {
  if (event.ctrlKey || event.metaKey) {
    event.preventDefault();
    openPathInNewTab(path);
    return;
  }
  if (route?.path === NEW_TAB_PATH) {
    event.preventDefault();
    void router.replace(path);
    return;
  }
  navigate(event);
}

const router = useRouter();
const auth = useAuthStore();

// Live count of X-dates due within 45 days (shown as a badge on the nav item)
const xDateCount = ref(0);
async function loadXDateCount() {
  try {
    const records = await prospectsApi.listXDates({ days: 45 });
    xDateCount.value = records.length;
  } catch {
    /* non-fatal */
  }
}

// Live work queue counts (badge on To-Do & Activities)
const workQueueOverdue = ref(0);
const workQueueTotal = ref(0);
const workQueueBadgeCount = computed(() =>
  workQueueOverdue.value > 0 ? workQueueOverdue.value : workQueueTotal.value,
);

async function loadWorkQueueCounts() {
  try {
    const data = await workQueueApi.get({ limit: 1 });
    workQueueOverdue.value = data.counts.overdue;
    workQueueTotal.value = data.counts.total;
  } catch {
    /* non-fatal */
  }
}

function handleWorkQueueUpdated(event: Event) {
  const detail = (event as CustomEvent<{ counts?: WorkQueueCounts }>).detail;
  if (detail?.counts) {
    workQueueOverdue.value = detail.counts.overdue;
    workQueueTotal.value = detail.counts.total;
  } else {
    void loadWorkQueueCounts();
  }
  void loadXDateCount();
}

onMounted(() => {
  void loadXDateCount();
  void loadWorkQueueCounts();
  window.addEventListener(WORK_QUEUE_UPDATED_EVENT, handleWorkQueueUpdated);
});

onUnmounted(() => {
  window.removeEventListener(WORK_QUEUE_UPDATED_EVENT, handleWorkQueueUpdated);
});

interface NavItem {
  label: string;
  to: string;
  icon: string;
  permission?: string;
}

const allNavItems: NavItem[] = [
  { label: "Dashboard", to: "/dashboard", icon: "pi-home" },
  { label: "Prospects", to: "/prospects", icon: "pi-user" },
  { label: "To-Do & Activities", to: "/activities", icon: "pi-list-check" },
  { label: "Book of Business", to: "/rewrite-book-of-business", icon: "pi-briefcase" },
  { label: "Renewals", to: "/rewrite-renewals", icon: "pi-calendar" },
  { label: "Social Content", to: "/social-content", icon: "pi-images", permission: "marketing.manage" },
  { label: "Earnings", to: "/rewrite-earnings", icon: "pi-chart-line", permission: "commissions.read" },
  { label: "Budget & Tax", to: "/budget", icon: "pi-wallet", permission: "finance.personal" },
  { label: "Additional Interests", to: "/contacts", icon: "pi-address-book" },
  { label: "Insurers", to: "/insurance-companies", icon: "pi-building" },
  { label: "Google Contacts", to: "/google-contacts", icon: "pi-google" },
  { label: "Email Templates", to: "/email-templates", icon: "pi-envelope" },
  { label: "My Profile", to: "/account-settings", icon: "pi-user" },
];

const navItems = computed(() =>
  allNavItems.filter((item) => {
    if (!item.permission) return true;
    return typeof auth.hasPermission === "function" ? auth.hasPermission(item.permission) : true;
  }),
);

const canManageTemplates = computed(() =>
  typeof auth.hasPermission === "function" ? auth.hasPermission("templates.manage") : false,
);

const templateManagerItems: NavItem[] = [
  { label: "Document Templates", to: "/admin/policy-rewrite/document-templates", icon: "pi-file-export" },
  { label: "Document Categories", to: "/admin/document-categories", icon: "pi-folder" },
];

const adminItem = { label: "Admin", to: "/admin", icon: "pi-shield" };

async function handleLogout() {
  await auth.logout();
  await router.push("/login");
}
</script>

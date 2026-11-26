<template>
  <aside
    :class="[
      'flex flex-col bg-navy-900 transition-all duration-300',
      // Mobile: fixed overlay controlled by transform and shadow
      'fixed inset-y-0 left-0 z-50 w-[260px]',
      mobileOpen ? 'translate-x-0 shadow-2xl' : '-translate-x-full',
      // Desktop: back to normal flow
      'md:static md:z-auto md:translate-x-0 md:shadow-none md:h-full md:shrink-0',
      collapsed ? 'md:w-[68px]' : 'md:w-[260px]',
    ]"
    style="border-right: 1px solid rgba(255, 255, 255, 0.08)"
  >
    <!-- Logo -->
    <div
      class="flex items-center gap-3 px-4 h-16 shrink-0"
      style="border-bottom: 1px solid rgba(255, 255, 255, 0.08)"
    >
      <div class="w-8 h-8 rounded-lg bg-navy-300 flex items-center justify-center shrink-0">
        <i class="pi pi-shield text-navy-900 text-sm" />
      </div>
      <span v-if="!collapsed" class="font-semibold text-white truncate text-sm flex-1">
        InsureManager
      </span>
      <!-- Close button — mobile only -->
      <button
        class="md:hidden ml-auto flex items-center justify-center w-8 h-8 rounded-lg text-navy-300 hover:text-white hover:bg-white/10 border-none cursor-pointer bg-transparent shrink-0"
        @click.stop="emit('close')"
      >
        <i class="pi pi-times text-sm" />
      </button>
    </div>

    <!-- Navigation: clicking any item closes the mobile drawer -->
    <nav class="flex-1 overflow-y-auto py-3" @click="emit('close')">
      <ul class="list-none m-0 p-0 space-y-0.5 px-2">
        <li v-for="item in navItems" :key="item.to">
          <RouterLink :to="item.to" custom v-slot="{ navigate, isActive }">
            <button
              @click="navigate"
              :class="[
                'w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors cursor-pointer border-none',
                isActive
                  ? 'bg-navy-600 text-white'
                  : 'bg-transparent text-navy-300 hover:bg-white/10 hover:text-white',
              ]"
            >
              <i :class="['pi', item.icon, 'text-base shrink-0']" />
              <span v-if="!collapsed" class="truncate flex-1">{{ item.label }}</span>
              <!-- Work queue badge on To-Do & Activities -->
              <span
                v-if="!collapsed && item.to === '/activities' && workQueueBadgeCount > 0"
                class="shrink-0 min-w-[20px] h-5 px-1.5 rounded-full text-[11px] font-bold flex items-center justify-center"
                :class="
                  workQueueOverdue > 0
                    ? 'bg-red-500 text-white'
                    : 'bg-white/15 text-white'
                "
                >{{ workQueueBadgeCount }}</span
              >
              <!-- X-Dates badge -->
              <span
                v-if="!collapsed && item.to === '/prospects' && xDateCount > 0"
                class="shrink-0 min-w-[20px] h-5 px-1.5 rounded-full text-[11px] font-bold flex items-center justify-center"
                :class="xDateCount > 0 ? 'bg-orange-500 text-white' : 'bg-white/10 text-navy-300'"
                >{{ xDateCount }}</span
              >
            </button>
          </RouterLink>
        </li>

        <!-- Admin item (admin-only) -->
        <template v-if="auth.isAdmin">
          <li class="pt-2 pb-1 px-1">
            <div
              v-if="!collapsed"
              class="text-xs font-semibold uppercase tracking-widest px-2"
              style="color: rgba(255, 255, 255, 0.25)"
            >
              Admin
            </div>
            <div
              v-else
              style="border-top: 1px solid rgba(255, 255, 255, 0.12); margin: 4px 4px 0"
            />
          </li>
          <li>
            <RouterLink :to="adminItem.to" custom v-slot="{ navigate, isActive }">
              <button
                @click="navigate"
                :class="[
                  'w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors cursor-pointer border-none',
                  isActive
                    ? 'bg-amber-500/20 text-amber-300'
                    : 'bg-transparent text-amber-400/80 hover:bg-amber-500/15 hover:text-amber-300',
                ]"
              >
                <i :class="['pi', adminItem.icon, 'text-base shrink-0']" />
                <span v-if="!collapsed" class="truncate">{{ adminItem.label }}</span>
              </button>
            </RouterLink>
          </li>
          <li v-for="sub in adminSubItems" :key="sub.to">
            <RouterLink :to="sub.to" custom v-slot="{ navigate, isActive }">
              <button
                @click="navigate"
                :class="[
                  'w-full flex items-center gap-3 rounded-lg text-sm font-medium transition-colors cursor-pointer border-none',
                  collapsed ? 'px-3 py-2.5' : 'pl-9 pr-3 py-2',
                  isActive
                    ? 'bg-amber-500/20 text-amber-300'
                    : 'bg-transparent text-amber-400/60 hover:bg-amber-500/10 hover:text-amber-300',
                ]"
              >
                <i :class="['pi', sub.icon, 'text-sm shrink-0']" />
                <span v-if="!collapsed" class="truncate">{{ sub.label }}</span>
              </button>
            </RouterLink>
          </li>
        </template>
      </ul>
    </nav>

    <!-- User / logout -->
    <div class="p-3" style="border-top: 1px solid rgba(255, 255, 255, 0.08)">
      <div v-if="!collapsed && auth.user" class="px-3 py-1.5 mb-1">
        <p class="text-xs text-navy-400 m-0 truncate">{{ auth.user.username }}</p>
      </div>
      <button
        @click="handleLogout"
        class="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors cursor-pointer border-none bg-transparent text-navy-300 hover:bg-red-500/20 hover:text-red-300"
      >
        <i class="pi pi-sign-out text-base shrink-0" />
        <span v-if="!collapsed">Sign out</span>
      </button>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "@/stores/auth";
import { prospectsApi } from "@/services/prospectsApi";
import {
  workQueueApi,
  WORK_QUEUE_UPDATED_EVENT,
  type WorkQueueCounts,
} from "@/services/workQueueApi";

defineProps<{ collapsed: boolean; mobileOpen?: boolean }>();
const emit = defineEmits<{ close: [] }>();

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
  { label: "Tax Estimator", to: "/tax-estimator", icon: "pi-calculator", permission: "finance.personal" },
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

const adminItem = { label: "Admin", to: "/admin", icon: "pi-shield" };
const adminSubItems: Array<{ label: string; to: string; icon: string }> = [];

async function handleLogout() {
  await auth.logout();
  await router.push("/login");
}
</script>

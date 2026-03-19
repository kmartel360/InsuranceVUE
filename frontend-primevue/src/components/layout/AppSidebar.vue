<template>
  <aside
    :class="[
      'flex flex-col h-full transition-all duration-200 shrink-0 bg-navy-900',
      collapsed ? 'w-[68px]' : 'w-[260px]',
    ]"
    style="border-right: 1px solid rgba(255,255,255,0.08);"
  >
    <!-- Logo -->
    <div
      class="flex items-center gap-3 px-4 h-16 shrink-0"
      style="border-bottom: 1px solid rgba(255,255,255,0.08);"
    >
      <div class="w-8 h-8 rounded-lg bg-navy-300 flex items-center justify-center shrink-0">
        <i class="pi pi-shield text-navy-900 text-sm" />
      </div>
      <span v-if="!collapsed" class="font-semibold text-white truncate text-sm">
        InsureManager
      </span>
    </div>

    <!-- Navigation -->
    <nav class="flex-1 overflow-y-auto py-3">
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
              <span v-if="!collapsed" class="truncate">{{ item.label }}</span>
            </button>
          </RouterLink>
        </li>

        <!-- Admin item (admin-only) -->
        <template v-if="auth.isAdmin">
          <li class="pt-2 pb-1 px-1">
            <div
              v-if="!collapsed"
              class="text-xs font-semibold uppercase tracking-widest px-2"
              style="color: rgba(255,255,255,0.25)"
            >
              Admin
            </div>
            <div v-else style="border-top: 1px solid rgba(255,255,255,0.12); margin: 4px 4px 0" />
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
    <div class="p-3" style="border-top: 1px solid rgba(255,255,255,0.08);">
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
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

defineProps<{ collapsed: boolean }>()

const router = useRouter()
const auth = useAuthStore()

const navItems = [
  { label: 'Dashboard',   to: '/dashboard',   icon: 'pi-home'        },
  { label: 'Clients',     to: '/clients',     icon: 'pi-users'       },
  { label: 'Contacts',    to: '/contacts',    icon: 'pi-address-book' },
  { label: 'Policies',    to: '/policies',    icon: 'pi-file'        },
  { label: 'Renewals',    to: '/renewals',    icon: 'pi-refresh'     },
  { label: 'Commissions', to: '/commissions',     icon: 'pi-percentage'    },
  { label: 'Earnings',    to: '/earnings',         icon: 'pi-wallet'        },
  { label: 'Book of Business', to: '/book-of-business', icon: 'pi-briefcase'     },
  { label: 'Reports',     to: '/reports',          icon: 'pi-chart-bar'     },
  { label: 'Budget & Tax', to: '/budget',           icon: 'pi-wallet'        },
  { label: 'Tax Estimator',     to: '/tax-estimator',    icon: 'pi-calculator'    },
  { label: 'Account Settings',   to: '/account-settings', icon: 'pi-user-edit'     },
]

const adminItem = { label: 'Admin', to: '/admin', icon: 'pi-shield' }

const adminSubItems = [
  { label: 'Template Management', to: '/admin/template-management', icon: 'pi-cog' },
  { label: 'Visual Builder',      to: '/admin/visual-builder',      icon: 'pi-pen-to-square' },
  { label: 'Application Builder', to: '/admin/application-builder', icon: 'pi-file-edit' },
  { label: 'Document Templates',  to: '/admin/document-templates',  icon: 'pi-file' },
]

async function handleLogout() {
  auth.logout()
  await router.push('/login')
}
</script>

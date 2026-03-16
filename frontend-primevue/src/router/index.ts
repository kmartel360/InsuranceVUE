import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    // ─── Auth ────────────────────────────────────────────────────
    {
      path: '/login',
      name: 'login',
      component: () => import('@/pages/auth/LoginPage.vue'),
      meta: { public: true },
    },

    // ─── App shell ───────────────────────────────────────────────
    {
      path: '/',
      component: () => import('@/layouts/AppLayout.vue'),
      meta: { requiresAuth: true },
      children: [
        {
          path: '',
          redirect: '/clients',
        },
        {
          path: 'clients',
          name: 'clients',
          component: () => import('@/pages/clients/ClientsPage.vue'),
          meta: { title: 'Clients' },
        },
        {
          path: 'clients/:id',
          name: 'client-detail',
          component: () => import('@/pages/clients/ClientDetailPage.vue'),
          meta: { title: 'Client Detail' },
        },
        {
          path: 'policies',
          name: 'policies',
          component: () => import('@/pages/policies/PoliciesPage.vue'),
          meta: { title: 'Policies' },
        },
        {
          path: 'commissions',
          name: 'commissions',
          component: () => import('@/pages/commissions/CommissionsPage.vue'),
          meta: { title: 'Commissions' },
        },
        {
          path: 'reports',
          name: 'reports',
          component: () => import('@/pages/reports/ReportsPage.vue'),
          meta: { title: 'Reports' },
        },
      ],
    },

    // ─── 404 ─────────────────────────────────────────────────────
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/pages/NotFoundPage.vue'),
    },
  ],
})

// Navigation guard
router.beforeEach((to) => {
  const auth = useAuthStore()

  if (!to.meta.public && !auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.name === 'login' && auth.isAuthenticated) {
    return { name: 'clients' }
  }
})

export default router

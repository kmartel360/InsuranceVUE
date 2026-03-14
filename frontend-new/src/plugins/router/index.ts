import type { App } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { routes } from './routes'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: routes as RouteRecordRaw[],
})

// Authentication guard
router.beforeEach((to, _from, next) => {
  const token = localStorage.getItem('auth_token')
  const publicPages = ['/login', '/register']
  const authRequired = !publicPages.includes(to.path)

  if (authRequired && !token) {
    return next('/login')
  }

  // If user is logged in and tries to access login/register, redirect to dashboard
  if (!authRequired && token) {
    return next('/')
  }

  // Admin-only route guard
  if (to.meta?.requiresAdmin) {
    const user = JSON.parse(localStorage.getItem('user') || 'null') as { is_admin?: boolean } | null
    if (!user?.is_admin) {
      return next('/dashboard')
    }
  }

  next()
})

export default function (app: App): void {
  app.use(router)
}

export { router }

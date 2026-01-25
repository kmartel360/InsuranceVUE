export const routes = [
  { path: '/', redirect: '/dashboard' },
  {
    path: '/',
    component: () => import('@/layouts/default.vue'),
    children: [
      {
        path: 'dashboard',
        component: () => import('@/views/pages/dashboard.vue'),
      },
      {
        path: 'clients',
        component: () => import('@/views/pages/clients.vue'),
      },
      {
        path: 'clients/:customerCode',
        component: () => import('@/views/pages/clients/[customerCode].vue'),
      },
      {
        path: 'clients/:clientCode/commercial-applications/:id',
        component: () => import('@/views/commercial-applications/ApplicationWizard.vue'),
      },
      {
        path: 'policies/:policyId/commercial-coverage',
        component: () => import('@/views/pages/policies/[policyId]/commercial-coverage.vue'),
      },
      {
        path: 'policies',
        component: () => import('@/views/pages/policies.vue'),
      },
      {
        path: 'todos',
        component: () => import('@/views/pages/todos.vue'),
      },
      {
        path: 'contacts',
        component: () => import('@/views/pages/contacts.vue'),
      },
      // {
      //   path: 'certificates',
      //   component: () => import('@/views/pages/certificates.vue'),
      // },  // ARCHIVED: Old certificate page - use Templates page instead
      {
        path: 'insurance-companies',
        component: () => import('@/views/pages/insurance-companies.vue'),
      },
      {
        path: 'insurance-companies/:id',
        component: () => import('@/views/pages/insurance-companies/_id.vue'),
      },
      {
        path: 'budget',
        component: () => import('@/views/pages/budget.vue'),
      },
      {
        path: 'renewals',
        component: () => import('@/views/pages/renewals.vue'),
      },
      {
        path: 'data-integrity',
        component: () => import('@/views/pages/data-integrity.vue'),
      },
      {
        path: 'marketing',
        component: () => import('@/views/pages/marketing/index.vue'),
      },
      {
        path: 'email-templates',
        component: () => import('@/views/pages/email-templates.vue'),
      },
      {
        path: 'analytics/book-of-business',
        component: () => import('@/views/pages/analytics/book-of-business.vue'),
      },
      {
        path: 'analytics/earnings',
        name: 'earnings',
        component: () => import('@/views/pages/analytics/earnings.vue'),
      },
      {
        path: 'analytics/earnings/:month',
        name: 'earnings-month-detail',
        component: () => import('@/views/pages/analytics/earnings-month-detail.vue'),
      },
      {
        path: 'tax-estimator',
        component: () => import('@/views/pages/tax-estimator.vue'),
      },
      {
        path: 'account-settings',
        component: () => import('@/views/pages/account-settings/account-settings.vue'),
      },
      {
        path: 'admin/document-categories',
        component: () => import('@/views/pages/admin/document-categories.vue'),
      },
      {
        path: 'admin/system-settings',
        component: () => import('@/views/pages/admin/SystemSettings.vue'),
      },
      {
        path: 'admin/user-management',
        component: () => import('@/views/pages/admin/UserManagement.vue'),
      },
      {
        path: 'admin/templates',
        component: () => import('@/views/pages/admin/templates.vue'),
      },
    ],
  },
  {
    path: '/',
    component: () => import('@/layouts/blank.vue'),
    children: [
      {
        path: 'login',
        component: () => import('@/pages/login.vue'),
      },
      {
        path: 'register',
        component: () => import('@/pages/register.vue'),
      },
      {
        path: 'forgot-password',
        component: () => import('@/pages/forgot-password.vue'),
      },
      {
        path: '/:pathMatch(.*)*',
        component: () => import('@/pages/[...error].vue'),
      },
    ],
  },
]

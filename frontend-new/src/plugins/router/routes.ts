import type { RouteRecordRaw } from 'vue-router'

export const routes: RouteRecordRaw[] = [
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
        name: 'commercial-application-wizard',
        component: () => import('@/views/commercial-applications/ApplicationWizard.vue'),
      },
      {
        path: 'policies/:policyId/commercial-coverage',
        component: () => import('@/views/pages/policies/[policyId]/commercial-coverage.vue'),
      },
      {
        path: 'policies/:policyId/auto-coverage',
        component: () => import('@/views/pages/policies/[policyId]/auto-coverage.vue'),
      },
      {
        path: 'todos',
        redirect: '/activities',
      },
      {
        path: 'activities',
        component: () => import('@/pages/activities.vue'),
      },
      {
        path: 'contacts',
        component: () => import('@/views/pages/contacts.vue'),
      },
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
      // ─── Admin Dashboard ─────────────────────────────────────────
      {
        path: 'admin/dashboard',
        name: 'AdminDashboard',
        component: () => import('@/views/admin/AdminDashboard.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/templates',
        component: () => import('@/views/pages/admin/templates-unified.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/system-settings',
        component: () => import('@/views/pages/admin/SystemSettings.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/user-management',
        component: () => import('@/views/pages/admin/UserManagement.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/user-management/new',
        component: () => import('@/views/pages/admin/UserForm.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/user-management/:id/edit',
        component: () => import('@/views/pages/admin/UserForm.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/data-migration',
        name: 'DataMigration',
        component: () => import('@/views/pages/admin/DataMigration.vue'),
        meta: { requiresAdmin: true },
      },
      // Template Management System (Phase 2)
      {
        path: 'admin/template-management',
        component: () => import('@/views/admin/template-management/index.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/template-management/templates',
        component: () => import('@/views/admin/template-management/templates-simple.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/template-management/components',
        redirect: '/admin/template-management/builder',
      },
      {
        path: 'admin/template-management/sections',
        redirect: '/admin/template-management/builder',
      },
      {
        path: 'admin/template-management/builder',
        name: 'VisualBuilder',
        component: () => import('@/views/admin/template-management/VisualBuilder.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/template-management/application-builder',
        name: 'ApplicationBuilder',
        component: () => import('@/views/admin/template-management/ApplicationBuilder.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/template-management/application-types',
        component: () => import('@/views/admin/template-management/application-types-simple.vue'),
        meta: { requiresAdmin: true },
      },
      // Organization Management
      {
        path: 'admin/organizations/brokerages',
        name: 'BrokeragesList',
        component: () => import('@/views/admin/organizations/BrokeragesList.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/organizations/branches',
        name: 'BranchesList',
        component: () => import('@/views/admin/organizations/BranchesList.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/organizations/branches/:id',
        name: 'BranchDetails',
        component: () => import('@/views/admin/organizations/BranchDetails.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/organizations/line-of-business',
        name: 'LineOfBusinessList',
        component: () => import('@/views/admin/organizations/LineOfBusinessList.vue'),
        meta: { requiresAdmin: true },
      },
      // Commission System
      {
        path: 'admin/commissions/structures',
        name: 'CommissionStructures',
        component: () => import('@/views/admin/commissions/CommissionStructureDesigner.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/commissions/structures/new',
        name: 'CreateCommissionStructure',
        component: () => import('@/views/admin/commissions/CommissionStructureDesigner.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/commissions/structures/:id/edit',
        name: 'EditCommissionStructure',
        component: () => import('@/views/admin/commissions/CommissionStructureDesigner.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/commissions/agreements',
        name: 'CompanyAgreements',
        component: () => import('@/views/admin/commissions/CompanyAgreements.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/commissions/reports',
        name: 'CommissionReports',
        component: () => import('@/views/admin/commissions/CommissionReports.vue'),
        meta: { requiresAdmin: true },
      },
      // User Performance
      {
        path: 'admin/users/:id/performance',
        name: 'UserPerformance',
        component: () => import('@/views/admin/users/UserPerformance.vue'),
        meta: { requiresAdmin: true },
      },
      // Billing / Statement Reconciliation
      {
        path: 'admin/billing/statements',
        name: 'InsurerStatements',
        component: () => import('@/views/admin/billing/Statements.vue'),
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/billing/statements/:id',
        name: 'StatementDetail',
        component: () => import('@/views/admin/billing/StatementDetail.vue'),
        meta: { requiresAdmin: true },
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

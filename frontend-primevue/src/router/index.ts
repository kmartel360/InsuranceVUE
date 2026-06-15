import { createRouter, createWebHistory } from "vue-router";
import { useAuthStore } from "@/stores/auth";

declare module "vue-router" {
  interface RouteMeta {
    public?: boolean;
    title?: string;
    icon?: string;
    requiresAdmin?: boolean;
  }
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    // ─── Auth ────────────────────────────────────────────────────
    {
      path: "/login",
      name: "login",
      component: () => import("@/pages/auth/LoginPage.vue"),
      meta: { public: true },
    },
    {
      path: "/forgot-password",
      name: "forgot-password",
      component: () => import("@/pages/auth/ForgotPasswordPage.vue"),
      meta: { public: true },
    },
    {
      path: "/reset-password",
      name: "reset-password",
      component: () => import("@/pages/auth/ResetPasswordPage.vue"),
      meta: { public: true },
    },

    // ─── App shell ───────────────────────────────────────────────
    {
      path: "/",
      component: () => import("@/layouts/AppLayout.vue"),
      children: [
        {
          path: "",
          redirect: "/dashboard",
        },
        {
          path: "dashboard",
          name: "dashboard",
          component: () => import("@/pages/dashboard/DashboardPage.vue"),
          meta: { title: "Dashboard", icon: "pi-home" },
        },
        {
          path: "new-tab",
          name: "new-tab",
          component: () => import("@/pages/NewTabPage.vue"),
          meta: { title: "New Tab", icon: "pi-plus" },
        },
        {
          path: "clients",
          name: "clients",
          component: () => import("@/pages/clients/ClientsPage.vue"),
          meta: { title: "Clients", icon: "pi-users" },
        },
        {
          path: "prospects",
          name: "prospects",
          component: () => import("@/pages/prospects/ProspectsPage.vue"),
          meta: { title: "Prospects", icon: "pi-user-plus" },
        },
        {
          path: "prospects/new",
          name: "prospect-new",
          component: () => import("@/pages/prospects/ProspectFormPage.vue"),
          meta: { title: "New Prospect", icon: "pi-user-plus" },
        },
        {
          path: "prospects/:id/edit",
          name: "prospect-edit",
          component: () => import("@/pages/prospects/ProspectFormPage.vue"),
          meta: { title: "Edit Prospect", icon: "pi-user-plus" },
        },
        {
          path: "clients/:id",
          name: "client-detail",
          component: () => import("@/pages/clients/ClientDetailPage.vue"),
          meta: { title: "Client Detail", icon: "pi-user" },
        },
        {
          path: "contacts",
          name: "contacts",
          component: () => import("@/pages/contacts/ContactsPage.vue"),
          meta: { title: "Additional Interests", icon: "pi-address-book" },
        },
        {
          path: "google-contacts",
          name: "google-contacts",
          component: () => import("@/pages/google-contacts/GoogleContactsPage.vue"),
          meta: { title: "Google Contacts", icon: "pi-address-book" },
        },
        {
          path: "activities",
          name: "activities",
          component: () => import("@/pages/activities/ActivitiesPage.vue"),
          meta: { title: "Activities", icon: "pi-list-check" },
        },
        {
          path: "policies",
          name: "policies",
          component: () => import("@/pages/policies/PoliciesPage.vue"),
          meta: { title: "Policies", icon: "pi-file" },
        },
        {
          path: "renewals",
          name: "renewals",
          component: () => import("@/pages/renewals/RenewalsPage.vue"),
          meta: { title: "Renewals", icon: "pi-calendar" },
        },
        {
          path: "marketing",
          name: "marketing",
          component: () => import("@/pages/marketing/MarketingDashboardPage.vue"),
          meta: { title: "Marketing", icon: "pi-megaphone" },
        },
        {
          path: "marketing/segments",
          name: "marketing-segments",
          component: () => import("@/pages/marketing/SegmentsPage.vue"),
          meta: { title: "Segments", icon: "pi-users" },
        },
        {
          path: "marketing/campaigns",
          name: "marketing-campaigns",
          component: () => import("@/pages/marketing/CampaignsPage.vue"),
          meta: { title: "Campaigns", icon: "pi-send" },
        },
        {
          path: "marketing/automations",
          name: "marketing-automations",
          component: () => import("@/pages/marketing/AutomationsPage.vue"),
          meta: { title: "Automations", icon: "pi-bolt" },
        },
        {
          path: "email-templates",
          name: "email-templates",
          component: () => import("@/pages/email-templates/EmailTemplatesPage.vue"),
          meta: { title: "Email Templates", icon: "pi-envelope" },
        },
        {
          path: "commissions",
          name: "commissions",
          component: () => import("@/pages/commissions/CommissionsPage.vue"),
          meta: { title: "Commissions", icon: "pi-percentage" },
        },
        {
          path: "earnings",
          name: "earnings",
          component: () => import("@/pages/analytics/EarningsPage.vue"),
          meta: { title: "Earnings", icon: "pi-chart-line" },
        },
        {
          path: "earnings/:month",
          name: "earnings-month-detail",
          component: () => import("@/pages/analytics/EarningsMonthDetailPage.vue"),
          meta: { title: "Earnings Detail", icon: "pi-chart-line" },
        },
        {
          path: "book-of-business",
          name: "book-of-business",
          component: () => import("@/pages/analytics/BookOfBusinessPage.vue"),
          meta: { title: "Book of Business", icon: "pi-book" },
        },
        {
          path: "reports",
          name: "reports",
          component: () => import("@/pages/reports/ReportsPage.vue"),
          meta: { title: "Reports", icon: "pi-chart-bar" },
        },
        {
          path: "budget",
          name: "budget",
          component: () => import("@/pages/budget/BudgetPage.vue"),
          meta: { title: "Budget & Tax", icon: "pi-wallet" },
        },
        {
          path: "tax-estimator",
          name: "tax-estimator",
          component: () => import("@/pages/tax/TaxEstimatorPage.vue"),
          meta: { title: "Tax Estimator", icon: "pi-calculator" },
        },
        {
          path: "account-settings",
          name: "account-settings",
          component: () => import("@/pages/account/AccountSettingsPage.vue"),
          meta: { title: "Account Settings", icon: "pi-cog" },
        },
        {
          path: "insurance-companies",
          name: "insurance-companies",
          component: () => import("@/pages/insurance-companies/InsuranceCompaniesPage.vue"),
          meta: { title: "Insurance Companies", icon: "pi-building" },
        },
        {
          path: "insurance-companies/:id",
          name: "insurance-company-detail",
          component: () => import("@/pages/insurance-companies/InsuranceCompanyDetailPage.vue"),
          meta: { title: "Insurance Company Detail", icon: "pi-building" },
        },
        {
          path: "admin",
          name: "admin",
          component: () => import("@/pages/admin/AdminPage.vue"),
          meta: { title: "Admin", icon: "pi-cog", requiresAdmin: true },
        },
        {
          path: "admin/document-categories",
          name: "admin-document-categories",
          component: () => import("@/pages/admin/DocumentCategoriesPage.vue"),
          meta: { title: "Document Categories", requiresAdmin: true },
        },
        {
          path: "admin/document-templates",
          name: "admin-document-templates",
          component: () => import("@/pages/admin/DocumentTemplatesPage.vue"),
          meta: { title: "Document Templates", requiresAdmin: true },
        },
        {
          path: "admin/template-management",
          name: "admin-template-management",
          component: () => import("@/pages/admin/TemplateManagementDashboardPage.vue"),
          meta: { title: "Template Management", requiresAdmin: true },
        },
        {
          path: "admin/visual-builder",
          name: "admin-visual-builder",
          component: () => import("@/pages/admin/VisualBuilderPage.vue"),
          meta: { title: "Visual Builder", requiresAdmin: true },
        },
        {
          path: "admin/application-builder",
          name: "admin-application-builder",
          component: () => import("@/pages/admin/ApplicationBuilderPage.vue"),
          meta: { title: "Application Builder", requiresAdmin: true },
        },
        {
          path: "admin/insurance-companies",
          name: "admin-insurance-companies",
          component: () => import("@/pages/admin/InsuranceCompaniesPage.vue"),
          meta: { title: "Insurance Companies", requiresAdmin: true },
        },
        {
          path: "admin/insurance-companies/:id",
          name: "admin-insurance-company-detail",
          component: () => import("@/pages/admin/InsuranceCompanyDetailPage.vue"),
          meta: { title: "Insurance Company Detail", requiresAdmin: true },
        },
        {
          path: "admin/lob",
          name: "admin-lob",
          component: () => import("@/pages/admin/LineOfBusinessPage.vue"),
          meta: { title: "Lines of Business", requiresAdmin: true },
        },
        {
          path: "admin/brokerages",
          name: "admin-brokerages",
          component: () => import("@/pages/admin/BrokeragesPage.vue"),
          meta: { title: "Brokerages", requiresAdmin: true },
        },
        {
          path: "admin/branches",
          name: "admin-branches",
          component: () => import("@/pages/admin/BranchesPage.vue"),
          meta: { title: "Branches", requiresAdmin: true },
        },
        {
          path: "admin/branches/:id",
          name: "admin-branch-detail",
          component: () => import("@/pages/admin/BranchDetailPage.vue"),
          meta: { title: "Branch Detail", requiresAdmin: true },
        },
        {
          path: "admin/users",
          name: "admin-users",
          component: () => import("@/pages/admin/UserManagementPage.vue"),
          meta: { title: "User Management", requiresAdmin: true },
        },
        {
          path: "admin/users/new",
          name: "admin-user-new",
          component: () => import("@/pages/admin/UserFormPage.vue"),
          meta: { title: "Create User", requiresAdmin: true },
        },
        {
          path: "admin/users/:id/edit",
          name: "admin-user-edit",
          component: () => import("@/pages/admin/UserFormPage.vue"),
          meta: { title: "Edit User", requiresAdmin: true },
        },
        {
          path: "admin/system-settings",
          name: "admin-system-settings",
          component: () => import("@/pages/admin/SystemSettingsPage.vue"),
          meta: { title: "System Settings", requiresAdmin: true },
        },
        {
          path: "admin/data-cleanup",
          name: "admin-data-cleanup",
          component: () => import("@/pages/admin/DataCleanupPage.vue"),
          meta: { title: "Data Cleanup", requiresAdmin: true },
        },
        {
          path: "admin/coverage-schemas",
          name: "admin-coverage-schemas",
          component: () => import("@/pages/admin/CoverageSchemaListPage.vue"),
          meta: { title: "Coverage Schemas", requiresAdmin: true },
        },
        {
          path: "admin/coverage-schemas/:id",
          name: "admin-coverage-schema-edit",
          component: () => import("@/pages/admin/CoverageSchemaEditPage.vue"),
          meta: { title: "Coverage Schema", requiresAdmin: true },
        },
        {
          path: "clients/:clientCode/commercial-applications/:id",
          name: "commercial-application-wizard",
          component: () =>
            import("@/pages/commercial-applications/CommercialApplicationWizardPage.vue"),
          meta: { title: "Commercial Application", icon: "pi-briefcase" },
        },
        {
          path: "policies/:policyId/auto-coverage",
          name: "auto-coverage",
          component: () => import("@/pages/policies/AutoCoveragePage.vue"),
          meta: { title: "Auto Coverage", icon: "pi-car" },
        },
        {
          path: "policies/:policyId/home-coverage",
          name: "home-coverage",
          component: () => import("@/pages/policies/HomeCoveragePage.vue"),
          meta: { title: "Home Coverage", icon: "pi-home" },
        },
        {
          path: "policies/:policyId/commercial-coverage",
          name: "commercial-coverage",
          component: () => import("@/pages/policies/CommercialCoveragePage.vue"),
          meta: { title: "Commercial Coverage", icon: "pi-building" },
        },
        {
          path: "policies/:policyId/coverage/:slug",
          name: "dynamic-coverage",
          component: () => import("@/pages/policies/DynamicCoveragePage.vue"),
          meta: { title: "Coverage", icon: "pi-th-large" },
        },
      ],
    },

    // ─── 404 ─────────────────────────────────────────────────────
    {
      path: "/:pathMatch(.*)*",
      name: "not-found",
      component: () => import("@/pages/NotFoundPage.vue"),
    },
  ],
});

// Navigation guard
router.beforeEach(async (to) => {
  const auth = useAuthStore();

  // On the very first navigation, validate the stored token against the backend.
  // init() is cached — subsequent navigations return the same resolved promise.
  await auth.init();

  const isPublic = to.meta.public === true;

  if (!isPublic && !auth.isAuthenticated) {
    return { name: "login", query: { redirect: to.fullPath } };
  }
  if (to.name === "login" && auth.isAuthenticated) {
    return { name: "dashboard" };
  }
  if (to.meta.requiresAdmin && !auth.isAdmin) {
    return { name: "dashboard" };
  }
});

export default router;

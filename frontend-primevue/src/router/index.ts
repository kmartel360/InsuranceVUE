import { createRouter, createWebHistory } from "vue-router";
import { useAuthStore } from "@/stores/auth";
import commercialAppRoutes from "@/modules/commercial-app/router";
import coverageBuilderRewriteRoutes, {
  coverageRewritePreviewRoute,
} from "@/modules/coverage-builder-rewrite/router";
import documentTemplatesRoutes from "@/modules/document-templates/router";
import autoPolicyRoutes from "@/modules/auto-policy/router";
import policyRewriteRoutes from "@/modules/policy-rewrite/router";
import homePolicyRoutes from "@/modules/home-policy/router";
import commercialCoverageV2Routes from "@/modules/commercial-coverage-v2/router";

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
    coverageRewritePreviewRoute,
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
          path: "accounts",
          name: "accounts",
          component: () => import("@/pages/accounts/AccountsPage.vue"),
          meta: { title: "Accounts", icon: "pi-users" },
        },
        {
          path: "prospects",
          name: "prospects",
          component: () => import("@/pages/prospects/ProspectsPage.vue"),
          meta: { title: "Prospects", icon: "pi-user-plus" },
        },
        {
          path: "prospects/import-auto-quote",
          name: "prospect-auto-quote-intake",
          redirect: "/prospects/import-quote",
        },
        {
          path: "prospects/import-quote",
          name: "prospect-quote-intake",
          component: () => import("@/pages/prospects/ProspectAutoQuoteIntakePage.vue"),
          meta: { title: "Import Quote PDF", icon: "pi-file-import" },
        },
        {
          path: "accounts/:id",
          name: "account-detail",
          component: () => import("@/pages/accounts/AccountDetailPage.vue"),
          meta: { title: "Account Detail", icon: "pi-user" },
        },
        {
          path: "accounts/:customerCode/quotes/new/:lineOfBusinessId",
          name: "policy-quote-new",
          redirect: (to) => ({
            name: "account-detail",
            params: { id: to.params.customerCode },
            query: { tab: "quotes" },
          }),
          meta: { title: "New Quote", icon: "pi-file-edit" },
        },
        {
          path: "contacts",
          name: "contacts",
          component: () => import("@/pages/contacts/ContactsPage.vue"),
          meta: { title: "Additional Interests", icon: "pi-address-book" },
        },
        {
          path: "members",
          name: "members",
          component: () => import("@/pages/members/MembersPage.vue"),
          meta: { title: "Members", icon: "pi-id-card" },
        },
        {
          path: "members/:id",
          name: "member-detail",
          component: () => import("@/pages/members/MemberDetailPage.vue"),
          meta: { title: "Member Detail", icon: "pi-id-card" },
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
          path: "renewals",
          name: "renewals",
          redirect: (to) => ({ name: "rewrite-renewals", query: to.query }),
          meta: { title: "Renewals", icon: "pi-calendar" },
        },
        {
          path: "rewrite-renewals",
          name: "rewrite-renewals",
          component: () => import("@/pages/renewals/RewriteRenewalsPage.vue"),
          meta: { title: "Renewals", icon: "pi-calendar" },
        },
        {
          path: "social-content",
          name: "social-content",
          component: () => import("@/pages/social-content/SocialContentPage.vue"),
          meta: { title: "Social Content", icon: "pi-images" },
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
          redirect: (to) => ({ name: "rewrite-earnings", query: to.query }),
          meta: { title: "Earnings", icon: "pi-chart-line" },
        },
        {
          path: "earnings/:month",
          name: "earnings-month-detail",
          redirect: (to) => ({
            name: "rewrite-earnings-month-detail",
            params: { month: to.params.month },
            query: to.query,
          }),
          meta: { title: "Earnings Detail", icon: "pi-chart-line" },
        },
        {
          path: "book-of-business",
          name: "book-of-business",
          redirect: (to) => ({ name: "rewrite-book-of-business", query: to.query }),
          meta: { title: "Book of Business", icon: "pi-book" },
        },
        {
          path: "rewrite-book-of-business",
          name: "rewrite-book-of-business",
          component: () => import("@/pages/analytics/RewriteBookOfBusinessPage.vue"),
          meta: { title: "Book of Business", icon: "pi-briefcase" },
        },
        {
          path: "rewrite-earnings",
          name: "rewrite-earnings",
          component: () => import("@/pages/analytics/RewriteEarningsPage.vue"),
          meta: { title: "Earnings", icon: "pi-chart-line" },
        },
        {
          path: "rewrite-earnings/:month",
          name: "rewrite-earnings-month-detail",
          component: () => import("@/pages/analytics/RewriteEarningsMonthDetailPage.vue"),
          meta: { title: "Earnings Detail", icon: "pi-chart-line" },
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
        ...documentTemplatesRoutes,
        ...commercialAppRoutes.map((route) =>
          route.path.startsWith("admin/step-builder") ||
          route.path === "admin/application-builder" ||
          route.path === "admin/signoff-library"
            ? { path: route.path, name: route.name, redirect: "/admin/coverage-builder-rewrite" }
            : route,
        ),
        ...coverageBuilderRewriteRoutes,
        ...autoPolicyRoutes.map((route) => ({
          path: route.path,
          name: route.name,
          redirect: "/rewrite-book-of-business",
        })),
        ...policyRewriteRoutes,
        ...homePolicyRoutes.map((route) => ({
          path: route.path,
          name: route.name,
          redirect: "/rewrite-book-of-business",
        })),
        ...commercialCoverageV2Routes.map((route) => ({
          path: route.path,
          name: route.name,
          redirect: route.path.startsWith("admin/")
            ? "/admin/coverage-builder-rewrite"
            : "/rewrite-book-of-business",
        })),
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
          path: "admin/member-audit",
          name: "admin-member-audit",
          component: () => import("@/pages/admin/MemberAuditPage.vue"),
          meta: { title: "Member Audit", requiresAdmin: true },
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
          path: "admin/vueform-sandbox",
          name: "admin-vueform-sandbox",
          component: () => import("@/pages/admin/VueformSandboxPage.vue"),
          meta: { title: "Vueform Sandbox", requiresAdmin: true },
        },
        {
          path: "admin/gridstack-sandbox",
          name: "admin-gridstack-sandbox",
          component: () => import("@/pages/admin/GridStackSandboxPage.vue"),
          meta: { title: "GridStack Sandbox", requiresAdmin: true },
        },
        {
          path: "admin/commercial-coverage-gaps",
          name: "admin-commercial-coverage-gaps",
          redirect: "/admin/coverage-builder-rewrite",
          meta: { title: "Commercial Coverage Gaps", requiresAdmin: true },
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

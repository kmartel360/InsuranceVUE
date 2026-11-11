import type { RouteRecordRaw } from "vue-router";

const routes: RouteRecordRaw[] = [
  {
    path: "accounts/:customerCode/policy-rewrite/form-quotes/new",
    name: "policy-rewrite-form-quote-new",
    component: () => import("./pages/PolicyRewriteCoverageFormQuotePage.vue"),
    props: true,
    meta: { title: "New Commercial Quote", icon: "pi-building" },
  },
  {
    path: "accounts/:customerCode/policy-rewrite/form-quotes/:quoteId/edit",
    name: "policy-rewrite-form-quote-edit",
    component: () => import("./pages/PolicyRewriteCoverageFormQuotePage.vue"),
    props: true,
    meta: { title: "Edit Commercial Quote", icon: "pi-building" },
  },
  {
    path: "accounts/:customerCode/policy-rewrite/form-quotes/:quoteId",
    name: "policy-rewrite-form-detail",
    component: () => import("./pages/PolicyRewriteCoverageFormDetailPage.vue"),
    props: true,
    meta: { title: "Commercial Policy", icon: "pi-building" },
  },
  {
    path: "accounts/:customerCode/policy-rewrite/form-quotes/:quoteId/changes",
    name: "policy-rewrite-form-changes",
    component: () => import("./pages/PolicyRewriteChangesPage.vue"),
    props: (route) => ({
      ...route.params,
      newChange: route.query.action === "new",
      changeId: route.query.change ?? undefined,
    }),
    meta: { title: "Commercial Policy Changes", icon: "pi-file-edit" },
  },
  {
    path: "accounts/:customerCode/policy-rewrite/form-quotes/:quoteId/assets",
    name: "policy-rewrite-form-assets",
    component: () => import("./pages/PolicyRewriteCoverageFormAssetsPage.vue"),
    props: true,
    meta: { title: "Correct Policy Assets", icon: "pi-pencil", requiresAdmin: true },
  },
  {
    path: "accounts/:customerCode/policy-rewrite/home-quotes/new",
    name: "policy-rewrite-home-quote-new",
    component: () => import("./pages/PolicyRewriteHomeQuotePage.vue"),
    props: true,
    meta: { title: "New Home Quote", icon: "pi-home" },
  },
  {
    path: "accounts/:customerCode/policy-rewrite/home-quotes/:quoteId/edit",
    name: "policy-rewrite-home-quote-edit",
    component: () => import("./pages/PolicyRewriteHomeQuotePage.vue"),
    props: true,
    meta: { title: "Edit Home Quote", icon: "pi-home" },
  },
  {
    path: "accounts/:customerCode/policy-rewrite/home-quotes/:quoteId",
    name: "policy-rewrite-home-detail",
    component: () => import("./pages/PolicyRewriteHomeDetailPage.vue"),
    props: true,
    meta: { title: "Home Policy", icon: "pi-home" },
  },
  {
    path: "accounts/:customerCode/policy-rewrite/home-quotes/:quoteId/changes",
    name: "policy-rewrite-home-changes",
    component: () => import("./pages/PolicyRewriteChangesPage.vue"),
    props: (route) => ({
      ...route.params,
      newChange: route.query.action === "new",
      changeId: route.query.change ?? undefined,
    }),
    meta: { title: "Home Policy Changes", icon: "pi-home" },
  },
  {
    path: "accounts/:customerCode/policy-rewrite/auto-quotes/:quoteId/changes",
    name: "policy-rewrite-auto-changes",
    component: () => import("./pages/PolicyRewriteChangesPage.vue"),
    props: (route) => ({
      ...route.params,
      newChange: route.query.action === "new",
      changeId: route.query.change ?? undefined,
    }),
    meta: { title: "Auto Policy Changes", icon: "pi-file-edit" },
  },
  {
    path: "accounts/:customerCode/policy-rewrite/auto-quotes/:quoteId",
    name: "policy-rewrite-auto-detail",
    component: () => import("./pages/PolicyRewriteAutoDetailPage.vue"),
    props: (route) => ({
      ...route.params,
      revisionId: route.query.revision ?? undefined,
    }),
    meta: { title: "Auto Contract", icon: "pi-car" },
  },
  {
    path: "accounts/:customerCode/policy-rewrite/auto-quotes/new",
    name: "policy-rewrite-auto-quote-new",
    component: () => import("./pages/PolicyRewriteAutoQuotePage.vue"),
    props: true,
    meta: { title: "New Auto Quote", icon: "pi-car" },
  },
  {
    path: "accounts/:customerCode/policy-rewrite/auto-quotes/:quoteId/edit",
    name: "policy-rewrite-auto-quote-edit",
    component: () => import("./pages/PolicyRewriteAutoQuotePage.vue"),
    props: true,
    meta: { title: "Edit Auto Quote", icon: "pi-car" },
  },
  {
    path: "admin/policy-rewrite/document-templates",
    name: "admin-policy-rewrite-document-templates",
    component: () => import("./pages/PolicyRewriteDocumentTemplatesPage.vue"),
    meta: { title: "Rewrite Document Templates", icon: "pi-file-export", requiresAdmin: true },
  },
  {
    path: "admin/policy-rewrite/document-templates/:templateId",
    name: "admin-policy-rewrite-document-template",
    component: () => import("./pages/PolicyRewriteDocumentTemplatePage.vue"),
    props: (route) => ({
      templateId: route.params.templateId,
      tab: typeof route.query.tab === "string" ? route.query.tab : undefined,
    }),
    meta: { title: "Document Template", icon: "pi-file-export", requiresAdmin: true },
  },
];

export default routes;

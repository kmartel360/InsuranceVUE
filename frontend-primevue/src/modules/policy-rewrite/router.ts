import type { RouteRecordRaw } from "vue-router";

const routes: RouteRecordRaw[] = [
  {
    path: "accounts/:customerCode/policy-rewrite/auto-quotes/:quoteId/changes",
    name: "policy-rewrite-auto-changes",
    component: () => import("./pages/PolicyRewriteAutoChangesPage.vue"),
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
];

export default routes;

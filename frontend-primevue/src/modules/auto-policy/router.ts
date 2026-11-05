import type { RouteRecordRaw } from "vue-router";

const routes: RouteRecordRaw[] = [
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
    path: "auto-policies",
    name: "auto-policies",
    component: () => import("./pages/AutoPolicyListPage.vue"),
    meta: { title: "Auto Policies", icon: "pi-car" },
  },
  {
    path: "auto-policies/new",
    name: "auto-policy-new",
    component: () => import("./pages/AutoPolicyNewBusinessPage.vue"),
    meta: { title: "New Auto Policy" },
  },
  {
    path: "auto-policies/:id",
    name: "auto-policy-detail",
    component: () => import("./pages/AutoPolicyDetailPage.vue"),
    meta: { title: "Auto Policy" },
  },
  {
    path: "auto-policies/:id/change",
    name: "auto-policy-change",
    component: () => import("./pages/AutoPolicyChangePage.vue"),
    meta: { title: "Policy Change" },
  },
  {
    path: "auto-policies/:id/assets",
    name: "auto-policy-assets",
    component: () => import("./pages/AutoPolicyAssetsPage.vue"),
    meta: { title: "Edit Assets" },
  },
];

export default routes;

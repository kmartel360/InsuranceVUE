import type { RouteRecordRaw } from "vue-router";

const routes: RouteRecordRaw[] = [
  {
    path: "home-policy/:id",
    name: "home-policy-detail",
    component: () => import("./pages/HomePolicyDetailPage.vue"),
    meta: { title: "Home Policy" },
  },
  {
    path: "home-policy/:id/coverage",
    name: "home-policy-coverage-edit",
    component: () => import("./pages/HomePolicyCoverageEditPage.vue"),
    meta: { title: "Edit Coverage" },
  },
  {
    path: "home-policy/:id/change",
    name: "home-policy-change",
    component: () => import("./pages/HomePolicyChangePage.vue"),
    meta: { title: "Policy Change" },
  },
];

export default routes;

import type { RouteRecordRaw } from "vue-router";

const routes: RouteRecordRaw[] = [
  {
    path: "home-policies",
    name: "home-policies",
    component: () => import("./pages/HomePolicyListPage.vue"),
    meta: { title: "Home Policies", icon: "pi-home" },
  },
  {
    path: "home-policies/new",
    name: "home-policy-new",
    component: () => import("./pages/HomePolicyNewBusinessPage.vue"),
    meta: { title: "New Home Policy" },
  },
  {
    path: "home-policies/:id",
    name: "home-policy-detail",
    component: () => import("./pages/HomePolicyDetailPage.vue"),
    meta: { title: "Home Policy" },
  },
  {
    path: "home-policies/:id/assets",
    name: "home-policy-assets",
    component: () => import("./pages/HomePolicyAssetsPage.vue"),
    meta: { title: "Edit Assets" },
  },
  {
    path: "home-policies/:id/change",
    name: "home-policy-change",
    component: () => import("./pages/HomePolicyChangePage.vue"),
    meta: { title: "Policy Change" },
  },
];

export default routes;

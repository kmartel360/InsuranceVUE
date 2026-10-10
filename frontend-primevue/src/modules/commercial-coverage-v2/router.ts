import type { RouteRecordRaw } from "vue-router";

// Standalone test routes — not wired into AppSidebar nav yet (see COMMERCIAL_COVERAGE_MODULE_PLAN.md).
const routes: RouteRecordRaw[] = [
  {
    path: "commercial-coverage-v2/new",
    name: "commercial-coverage-v2-new",
    component: () => import("./pages/CommercialCoverageV2Page.vue"),
    meta: { title: "New Commercial Coverage (v2)" },
  },
  {
    path: "commercial-coverage-v2/:id",
    name: "commercial-coverage-v2-detail",
    component: () => import("./pages/CommercialCoverageV2Page.vue"),
    meta: { title: "Commercial Coverage (v2)" },
  },
  {
    path: "commercial-coverage-v2/:id/change",
    name: "commercial-coverage-v2-change",
    component: () => import("./pages/CommercialCoverageV2ChangePage.vue"),
    meta: { title: "Commercial Coverage Change (v2)" },
  },
];

export default routes;

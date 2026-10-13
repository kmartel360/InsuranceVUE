import type { RouteRecordRaw } from "vue-router";

// v2 coverage routes. Reachable directly, and from the policy/quote row actions
// menu via "Commercial Coverage (v2 Preview)" (passes ?policyId= to /new so the
// page can find-or-create the coverage record for that policy).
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
  {
    path: "admin/legacy-coverage-sections",
    name: "admin-legacy-coverage-sections",
    component: () => import("./pages/LegacyCoverageSectionsPreviewPage.vue"),
    meta: { title: "Legacy Coverage Sections", requiresAdmin: true },
  },
];

export default routes;

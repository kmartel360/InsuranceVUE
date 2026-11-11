import type { RouteRecordRaw } from "vue-router";
export const coverageRewritePreviewRoute: RouteRecordRaw = {
  path: "/coverage-builder-rewrite/preview",
  name: "coverage-builder-rewrite-preview",
  component: () => import("./pages/CoverageRewritePreviewPage.vue"),
  meta: { title: "Coverage Rewrite Preview", requiresAdmin: true },
};
export default [
  {
    path: "admin/coverage-builder-rewrite",
    name: "coverage-builder-rewrite",
    component: () => import("./pages/CoverageRewriteLibraryPage.vue"),
    meta: { title: "Coverage Builder Rewrite", requiresAdmin: true },
  },
  {
    path: "admin/coverage-builder-rewrite/pages",
    name: "coverage-builder-rewrite-pages",
    component: () => import("./pages/CoverageRewritePageLibraryPage.vue"),
    meta: { title: "Coverage Builder Rewrite Pages", requiresAdmin: true },
  },
  {
    path: "admin/coverage-builder-rewrite/pages/:id",
    name: "coverage-builder-rewrite-page-editor",
    component: () => import("./pages/CoverageRewritePageEditorPage.vue"),
    meta: { title: "Coverage Builder Rewrite Pages", requiresAdmin: true },
  },
  {
    path: "admin/coverage-builder-rewrite/forms",
    name: "coverage-builder-rewrite-forms",
    component: () => import("./pages/CoverageRewriteFormLibraryPage.vue"),
    meta: { title: "Coverage Builder Rewrite Forms", requiresAdmin: true },
  },
  {
    path: "admin/coverage-builder-rewrite/forms/:id",
    name: "coverage-builder-rewrite-form-editor",
    component: () => import("./pages/CoverageRewriteFormEditorPage.vue"),
    meta: { title: "Coverage Builder Rewrite Forms", requiresAdmin: true },
  },
  {
    path: "admin/coverage-builder-rewrite/:id",
    name: "coverage-builder-rewrite-editor",
    component: () => import("./pages/CoverageRewriteEditorPage.vue"),
    meta: { title: "Coverage Builder Rewrite", requiresAdmin: true },
  },
] satisfies RouteRecordRaw[];

import type { RouteRecordRaw } from "vue-router";

const routes: RouteRecordRaw[] = [
  {
    path: "admin/component-library",
    name: "admin-component-library",
    component: () => import("./pages/ComponentLibraryPage.vue"),
    meta: { title: "Component Library", requiresAdmin: true },
  },
  {
    path: "admin/component-library/new",
    name: "admin-component-library-new",
    component: () => import("./pages/ComponentEditorPage.vue"),
    meta: { title: "New Component", requiresAdmin: true },
  },
  {
    path: "admin/component-library/:componentId",
    name: "admin-component-library-edit",
    component: () => import("./pages/ComponentEditorPage.vue"),
    meta: { title: "Edit Component", requiresAdmin: true },
  },
  {
    path: "admin/step-builder",
    name: "admin-step-builder",
    component: () => import("./pages/StepBuilderPage.vue"),
    meta: { title: "Step Builder", requiresAdmin: true },
  },
  {
    path: "admin/step-builder/:stepId",
    name: "admin-step-builder-step",
    component: () => import("./pages/StepBuilderStepPage.vue"),
    meta: { title: "Step Builder — Step", requiresAdmin: true },
  },
  {
    path: "admin/application-builder",
    name: "admin-application-builder",
    component: () => import("./pages/ApplicationBuilderPage.vue"),
    meta: { title: "Coverage Template Builder", requiresAdmin: true },
  },
  {
    path: "admin/signoff-library",
    name: "admin-signoff-library",
    component: () => import("./pages/SignoffLibraryPage.vue"),
    meta: { title: "Sign-off Library", requiresAdmin: true },
  },
];

export default routes;

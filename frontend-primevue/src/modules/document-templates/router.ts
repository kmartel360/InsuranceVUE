import type { RouteRecordRaw } from "vue-router";

const documentTemplatesRoutes: RouteRecordRaw[] = [
  {
    path: "admin/document-categories",
    name: "admin-document-categories",
    component: () => import("@/pages/admin/DocumentCategoriesPage.vue"),
    meta: { title: "Document Categories", permission: "templates.manage" },
  },
  {
    path: "admin/document-templates",
    name: "admin-document-templates",
    redirect: "/admin/policy-rewrite/document-templates",
    meta: { title: "Document Templates", permission: "templates.manage" },
  },
  {
    path: "admin/document-templates/:id/field-mapping",
    name: "admin-template-field-mapping",
    redirect: "/admin/policy-rewrite/document-templates",
    meta: { title: "Field Mappings", permission: "templates.manage" },
  },
  {
    path: "admin/template-management",
    name: "admin-template-management",
    redirect: "/admin/coverage-builder-rewrite",
    meta: { title: "Template Management", requiresAdmin: true },
  },
];

export default documentTemplatesRoutes;

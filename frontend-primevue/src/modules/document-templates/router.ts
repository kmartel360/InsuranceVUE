import type { RouteRecordRaw } from "vue-router";

const documentTemplatesRoutes: RouteRecordRaw[] = [
  {
    path: "admin/document-templates",
    name: "admin-document-templates",
    component: () => import("./pages/DocumentTemplatesPage.vue"),
    meta: { title: "Document Templates", requiresAdmin: true },
  },
  {
    path: "admin/document-templates/:id/field-mapping",
    name: "admin-template-field-mapping",
    component: () => import("./pages/TemplateFieldMappingPage.vue"),
    meta: { title: "Field Mappings", requiresAdmin: true },
  },
  {
    path: "admin/template-management",
    name: "admin-template-management",
    component: () => import("./pages/TemplateManagementDashboardPage.vue"),
    meta: { title: "Template Management", requiresAdmin: true },
  },
];

export default documentTemplatesRoutes;

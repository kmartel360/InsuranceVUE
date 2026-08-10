import type { RouteRecordRaw } from "vue-router";

const docWizardRoutes: RouteRecordRaw[] = [
  {
    path: "admin/doc-wizard",
    name: "doc-wizard-templates",
    component: () => import("./pages/DocWizardTemplatesPage.vue"),
    meta: { title: "Doc Wizard Templates", requiresAdmin: true },
  },
  {
    path: "admin/doc-wizard/:templateId/edit",
    name: "doc-wizard-editor",
    component: () => import("./pages/DocWizardEditorPage.vue"),
    meta: { title: "Doc Wizard Editor", requiresAdmin: true },
  },
  {
    path: "admin/doc-wizard/:templateId/run",
    name: "doc-wizard-runner",
    component: () => import("./pages/DocWizardRunnerPage.vue"),
    meta: { title: "Generate Document" },
  },
];

export default docWizardRoutes;

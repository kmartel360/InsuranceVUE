import type { RouteRecordRaw } from "vue-router";

// Preserve bookmarks without loading retired workspaces or reusing legacy IDs.
const routes: RouteRecordRaw[] = [
  {
    path: "commercial-coverage-v2/new",
    name: "commercial-coverage-v2-new",
    redirect: "/rewrite-book-of-business",
    meta: { title: "New Commercial Coverage (v2)" },
  },
  {
    path: "commercial-coverage-v2/:id",
    name: "commercial-coverage-v2-detail",
    redirect: "/rewrite-book-of-business",
    meta: { title: "Commercial Coverage (v2)" },
  },
  {
    path: "commercial-coverage-v2/:id/change",
    name: "commercial-coverage-v2-change",
    redirect: "/rewrite-book-of-business",
    meta: { title: "Commercial Coverage Change (v2)" },
  },
  {
    path: "admin/legacy-coverage-sections",
    name: "admin-legacy-coverage-sections",
    redirect: "/admin/coverage-builder-rewrite",
    meta: { title: "Legacy Coverage Sections", requiresAdmin: true },
  },
];

export default routes;

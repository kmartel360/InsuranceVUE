import type { RouteRecordRaw } from "vue-router";

const routes: RouteRecordRaw[] = [
  {
    path: "auto-policies",
    name: "auto-policies",
    redirect: "/rewrite-book-of-business",
    meta: { title: "Auto Policies", icon: "pi-car" },
  },
  {
    path: "auto-policies/new",
    name: "auto-policy-new",
    redirect: "/rewrite-book-of-business",
    meta: { title: "New Auto Policy" },
  },
  {
    path: "auto-policies/:id",
    name: "auto-policy-detail",
    redirect: "/rewrite-book-of-business",
    meta: { title: "Auto Policy" },
  },
  {
    path: "auto-policies/:id/change",
    name: "auto-policy-change",
    redirect: "/rewrite-book-of-business",
    meta: { title: "Policy Change" },
  },
  {
    path: "auto-policies/:id/assets",
    name: "auto-policy-assets",
    redirect: "/rewrite-book-of-business",
    meta: { title: "Edit Assets" },
  },
];

export default routes;

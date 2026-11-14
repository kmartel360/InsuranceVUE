import type { RouteRecordRaw } from "vue-router";

const routes: RouteRecordRaw[] = [
  {
    path: "home-policies",
    name: "home-policies",
    redirect: "/rewrite-book-of-business",
    meta: { title: "Home Policies", icon: "pi-home" },
  },
  {
    path: "home-policies/new",
    name: "home-policy-new",
    redirect: "/rewrite-book-of-business",
    meta: { title: "New Home Policy" },
  },
  {
    path: "home-policies/:id",
    name: "home-policy-detail",
    redirect: "/rewrite-book-of-business",
    meta: { title: "Home Policy" },
  },
  {
    path: "home-policies/:id/assets",
    name: "home-policy-assets",
    redirect: "/rewrite-book-of-business",
    meta: { title: "Edit Assets" },
  },
  {
    path: "home-policies/:id/change",
    name: "home-policy-change",
    redirect: "/rewrite-book-of-business",
    meta: { title: "Policy Change" },
  },
];

export default routes;

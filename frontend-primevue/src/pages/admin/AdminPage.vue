<template>
  <div class="space-y-6">
    <!-- Page header -->
    <div class="flex items-start justify-between">
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">Admin Dashboard</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Administrative controls — restricted to administrators only
        </p>
      </div>
      <div
        class="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-amber-50 border border-amber-200"
      >
        <i class="pi pi-lock text-amber-600 text-xs" />
        <span class="text-xs font-semibold text-amber-700 uppercase tracking-wider"
          >Admin Only</span
        >
      </div>
    </div>

    <!-- Section grid -->
    <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
      <Card
        v-for="section in sections"
        :key="section.title"
        class="!shadow-sm"
        :pt="{ body: { class: 'p-0' }, content: { class: 'p-0' } }"
      >
        <!-- Card header strip -->
        <template #header>
          <div class="flex items-center gap-3 px-4 py-3.5 border-b" :class="section.headerClass">
            <div
              class="w-9 h-9 rounded-lg flex items-center justify-center shrink-0"
              :class="section.iconBgClass"
            >
              <i :class="['pi text-base', section.icon, section.iconClass]" />
            </div>
            <div class="min-w-0">
              <p class="text-sm font-semibold text-surface-900 m-0">{{ section.title }}</p>
              <p class="text-xs text-surface-500 m-0 mt-0.5 truncate">{{ section.description }}</p>
            </div>
          </div>
        </template>

        <!-- Links list -->
        <template #content>
          <ul class="list-none m-0 p-2 space-y-0.5">
            <li v-for="link in section.links" :key="link.to">
              <RouterLink :to="link.to" custom v-slot="{ navigate, isActive }">
                <button
                  @click="navigate"
                  :class="[
                    'w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition-colors border-none cursor-pointer text-left',
                    isActive
                      ? 'bg-surface-100 text-surface-900 font-semibold'
                      : 'bg-transparent text-surface-700 hover:bg-surface-50 hover:text-surface-900',
                  ]"
                >
                  <i
                    :class="[
                      'pi text-sm shrink-0',
                      link.icon ?? 'pi-chevron-right',
                      section.iconClass,
                    ]"
                  />
                  <span class="flex-1">{{ link.label }}</span>
                  <i class="pi pi-chevron-right text-xs text-surface-400 shrink-0" />
                </button>
              </RouterLink>
            </li>
            <li v-if="section.links.length === 0" class="px-3 py-2">
              <span class="text-xs text-surface-400 italic">Coming soon</span>
            </li>
          </ul>
        </template>
      </Card>
    </div>

    <!-- Test account file cleanup -->
    <Card class="!shadow-sm">
      <template #title>
        <div class="flex items-center gap-2">
          <i class="pi pi-trash text-sm text-surface-500" />
          <span class="text-sm font-semibold text-surface-700 uppercase tracking-wider"
            >Test Account File Cleanup</span
          >
        </div>
      </template>
      <template #content>
        <TestAccountCleanupPanel />
      </template>
    </Card>
  </div>
</template>

<script setup lang="ts">
import Card from "primevue/card";
import TestAccountCleanupPanel from "@/components/accounts/TestAccountCleanupPanel.vue";

interface AdminLink {
  label: string;
  to: string;
  icon?: string;
}

interface AdminSection {
  title: string;
  description: string;
  icon: string;
  headerClass: string;
  iconBgClass: string;
  iconClass: string;
  links: AdminLink[];
}

const sections: AdminSection[] = [
  {
    title: "People & Organization",
    description: "Manage users, brokerages, and branches.",
    icon: "pi-users",
    headerClass: "bg-blue-50 border-blue-100",
    iconBgClass: "bg-blue-100",
    iconClass: "text-blue-600",
    links: [
      { label: "Users & Access Control (IAM)", to: "/admin/iam", icon: "pi-shield" },
      { label: "Brokerages", to: "/admin/brokerages", icon: "pi-building" },
      { label: "Branches", to: "/admin/branches", icon: "pi-sitemap" },
      { label: "Lines of Business", to: "/admin/lob", icon: "pi-tags" },
      { label: "Member Cleanup & Merge", to: "/admin/members", icon: "pi-id-card" },
      { label: "Member Audit", to: "/admin/member-audit", icon: "pi-search" },
    ],
  },
  {
    title: "Insurance Companies",
    description: "Manage insurers and configure commission agreements per company.",
    icon: "pi-building",
    headerClass: "bg-amber-50 border-amber-100",
    iconBgClass: "bg-amber-100",
    iconClass: "text-amber-600",
    links: [{ label: "Manage Companies", to: "/admin/insurance-companies", icon: "pi-building" }],
  },
  {
    title: "Commission System",
    description: "Commission structures and saved company agreements.",
    icon: "pi-percentage",
    headerClass: "bg-emerald-50 border-emerald-100",
    iconBgClass: "bg-emerald-100",
    iconClass: "text-emerald-600",
    links: [{ label: "Commission Structures", to: "/commissions", icon: "pi-percentage" }],
  },
  {
    title: "Templates & Documents",
    description: "Manage document templates, categories, and generation settings.",
    icon: "pi-file-edit",
    headerClass: "bg-violet-50 border-violet-100",
    iconBgClass: "bg-violet-100",
    iconClass: "text-violet-600",
    links: [
      {
        label: "General Document Templates",
        to: "/admin/document-templates",
        icon: "pi-file-word",
      },
      {
        label: "Policy Document Templates",
        to: "/admin/policy-rewrite/document-templates",
        icon: "pi-file-export",
      },
      { label: "Document Categories", to: "/admin/document-categories", icon: "pi-folder" },
      { label: "Document Settings", to: "/admin/document-settings", icon: "pi-sliders-h" },
    ],
  },
  {
    title: "Coverage Forms",
    description: "Manage reusable components and rewrite coverage forms.",
    icon: "pi-building-columns",
    headerClass: "bg-orange-50 border-orange-100",
    iconBgClass: "bg-orange-100",
    iconClass: "text-orange-600",
    links: [
      { label: "Component Library", to: "/admin/component-library", icon: "pi-objects-column" },
      {
        label: "Coverage Builder Rewrite",
        to: "/admin/coverage-builder-rewrite",
        icon: "pi-objects-column",
      },
      { label: "GridStack Sandbox", to: "/admin/gridstack-sandbox", icon: "pi-table" },
    ],
  },
  {
    title: "System",
    description: "Application settings and email templates.",
    icon: "pi-cog",
    headerClass: "bg-rose-50 border-rose-100",
    iconBgClass: "bg-rose-100",
    iconClass: "text-rose-600",
    links: [
      { label: "System Settings", to: "/admin/system-settings", icon: "pi-sliders-h" },
      { label: "Email Templates", to: "/admin/email-templates", icon: "pi-envelope" },
    ],
  },
];
</script>

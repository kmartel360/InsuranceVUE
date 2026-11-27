<template>
  <div class="space-y-4">
    <!-- Page header -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">Admin Dashboard</h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          Administrative controls — restricted to administrators only
        </p>
      </div>
      <div
        class="inline-flex items-center gap-1.5 rounded-[2px] border border-amber-200 bg-amber-50 px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wider text-amber-800"
      >
        <span class="h-1.5 w-1.5 shrink-0 bg-amber-500" />
        <span>Admin Only</span>
      </div>
    </header>

    <!-- Section grid -->
    <div class="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
      <section
        v-for="section in sections"
        :key="section.title"
        class="im-panel flex flex-col overflow-hidden"
      >
        <!-- Panel header strip -->
        <div class="im-panel-header">
          <div class="flex min-w-0 items-center gap-2.5">
            <div
              class="flex h-7 w-7 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-0 text-surface-600"
            >
              <i :class="['pi text-xs', section.icon]" />
            </div>
            <div class="min-w-0">
              <h3 class="m-0 truncate text-sm font-semibold text-surface-900">
                {{ section.title }}
              </h3>
              <p class="m-0 truncate text-xs text-surface-500">{{ section.description }}</p>
            </div>
          </div>
        </div>

        <!-- Links list -->
        <ul class="m-0 list-none divide-y divide-surface-100 p-0">
          <li v-for="link in section.links" :key="link.to">
            <RouterLink :to="link.to" custom v-slot="{ navigate, isActive }">
              <button
                type="button"
                @click="navigate"
                :class="[
                  'flex w-full cursor-pointer items-center gap-2.5 border-none px-4 py-2.5 text-left text-sm transition-colors',
                  isActive
                    ? 'bg-surface-100 font-semibold text-surface-900'
                    : 'bg-transparent text-surface-700 hover:bg-surface-50 hover:text-surface-900',
                ]"
              >
                <i
                  :class="[
                    'pi shrink-0 text-xs text-surface-400',
                    link.icon ?? 'pi-chevron-right',
                  ]"
                />
                <span class="flex-1 truncate">{{ link.label }}</span>
                <i class="pi pi-chevron-right shrink-0 text-[11px] text-surface-400" />
              </button>
            </RouterLink>
          </li>
          <li v-if="section.links.length === 0" class="px-4 py-2.5">
            <span class="text-xs italic text-surface-400">Coming soon</span>
          </li>
        </ul>
      </section>
    </div>

    <!-- Test account file cleanup -->
    <section class="im-panel overflow-hidden">
      <div class="im-panel-header">
        <div class="flex items-center gap-2">
          <i class="pi pi-trash text-xs text-surface-500" />
          <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Test Account File Cleanup
          </h3>
        </div>
      </div>
      <div class="p-4">
        <TestAccountCleanupPanel />
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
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
  links: AdminLink[];
}

const sections: AdminSection[] = [
  {
    title: "People & Organization",
    description: "Manage users, brokerages, and branches.",
    icon: "pi-users",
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
    links: [{ label: "Manage Companies", to: "/admin/insurance-companies", icon: "pi-building" }],
  },
  {
    title: "Commission System",
    description: "Commission structures and saved company agreements.",
    icon: "pi-percentage",
    links: [{ label: "Commission Structures", to: "/commissions", icon: "pi-percentage" }],
  },
  {
    title: "Templates & Documents",
    description: "Manage document templates, categories, and generation settings.",
    icon: "pi-file-edit",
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
    description: "Manage rewrite coverage forms and layout templates.",
    icon: "pi-building-columns",
    links: [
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
    links: [
      { label: "System Settings", to: "/admin/system-settings", icon: "pi-sliders-h" },
      { label: "Email Templates", to: "/admin/email-templates", icon: "pi-envelope" },
    ],
  },
];
</script>

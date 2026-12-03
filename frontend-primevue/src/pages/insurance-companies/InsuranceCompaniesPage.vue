<template>
  <div class="space-y-4">
    <!-- Header -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">Insurers</h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          Quick-access carrier phone numbers, emails, and mailing addresses
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <!-- Cards / List view toggle -->
        <div
          class="inline-flex items-center rounded border border-surface-200 bg-surface-100 p-0.5"
          role="group"
          aria-label="Directory view mode"
        >
          <button
            type="button"
            class="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border-none px-2.5 py-1 text-xs font-medium transition-colors"
            :class="
              viewMode === 'cards'
                ? 'bg-surface-0 font-semibold text-surface-900'
                : 'bg-transparent text-surface-500 hover:text-surface-900'
            "
            :aria-pressed="viewMode === 'cards'"
            @click="viewMode = 'cards'"
          >
            <i class="pi pi-th-large text-[11px]" />
            Cards
          </button>
          <button
            type="button"
            class="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border-none px-2.5 py-1 text-xs font-medium transition-colors"
            :class="
              viewMode === 'list'
                ? 'bg-surface-0 font-semibold text-surface-900'
                : 'bg-transparent text-surface-500 hover:text-surface-900'
            "
            :aria-pressed="viewMode === 'list'"
            @click="viewMode = 'list'"
          >
            <i class="pi pi-list text-[11px]" />
            List
          </button>
        </div>

        <Button
          v-if="canManageInsurers"
          label="Manage in Admin"
          icon="pi pi-cog"
          severity="secondary"
          outlined
          size="small"
          @click="router.push('/admin/insurance-companies')"
        />

        <Button
          icon="pi pi-refresh"
          severity="secondary"
          outlined
          size="small"
          aria-label="Refresh insurers"
          :loading="loading"
          @click="load"
        />
      </div>
    </header>

    <!-- Search & Filter Bar -->
    <section
      class="im-panel flex flex-wrap items-center justify-between gap-3 px-4 py-2.5"
    >
      <div class="relative w-full sm:w-80 max-w-full">
        <i
          class="pi pi-search pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-xs text-surface-400"
        />
        <InputText
          v-model="searchText"
          placeholder="Search insurer, city, phone, email, or claims…"
          class="w-full pl-8! text-xs!"
          size="small"
          aria-label="Search insurers"
        />
      </div>

      <div class="flex flex-wrap items-center gap-2 text-xs text-surface-500">
        <span class="tabular-nums font-medium text-surface-700">
          {{ filteredCompanies.length }}
          {{ filteredCompanies.length === 1 ? "insurer" : "insurers" }}
        </span>
        <span v-if="searchText.trim()" class="text-surface-300">·</span>
        <button
          v-if="searchText.trim()"
          type="button"
          class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
          @click="searchText = ''"
        >
          Clear search
        </button>
      </div>
    </section>

    <!-- Loading state -->
    <div
      v-if="loading && companies.length === 0"
      class="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3"
    >
      <Skeleton v-for="i in 6" :key="i" height="11rem" border-radius="2px" />
    </div>

    <!-- Empty state -->
    <div
      v-else-if="filteredCompanies.length === 0"
      class="im-panel flex flex-col items-center justify-center gap-2 py-14 text-center text-surface-400"
    >
      <i class="pi pi-building text-3xl opacity-40" />
      <p class="m-0 text-sm font-medium text-surface-600">No insurers found</p>
      <p v-if="searchText.trim()" class="m-0 text-xs text-surface-400">
        Try searching a different company name, city, phone number, or department.
      </p>
    </div>

    <!-- Cards View (default — quick desk reference) -->
    <section
      v-else-if="viewMode === 'cards'"
      aria-label="Insurer directory cards"
      class="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3"
    >
      <article
        v-for="company in filteredCompanies"
        :key="company.id"
        class="im-panel flex flex-col overflow-hidden transition-colors hover:border-surface-300"
      >
        <!-- Card Header -->
        <div
          class="im-panel-header cursor-pointer transition-colors hover:bg-surface-100/70"
          @click="openCompany(company)"
        >
          <div class="flex min-w-0 items-center gap-2.5">
            <div
              class="flex h-8 w-8 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-0 text-xs font-bold text-surface-700"
            >
              {{ companyInitials(company.name) }}
            </div>
            <div class="min-w-0">
              <h3 class="m-0 truncate text-sm font-semibold text-surface-900">
                {{ company.name }}
              </h3>
              <p class="m-0 truncate text-xs text-surface-500">
                {{ formatCityProvince(company) || "Location not set" }}
              </p>
            </div>
          </div>
          <i class="pi pi-chevron-right shrink-0 text-xs text-surface-400" />
        </div>

        <!-- Card Body: Phones & Emails with direct tel:/mailto: + Copy -->
        <div class="flex-1 space-y-3 px-4 py-3">
          <!-- Phones -->
          <div v-if="allPhones(company).length > 0" class="space-y-1.5">
            <div
              v-for="(ph, idx) in allPhones(company)"
              :key="`ph-${idx}`"
              class="flex items-center justify-between gap-2 text-xs"
            >
              <div class="flex min-w-0 items-center gap-2">
                <span
                  class="w-32 shrink-0 truncate rounded-[2px] border border-surface-200 bg-surface-50 px-2 py-0.5 text-left text-[11px] font-semibold text-surface-600 sm:w-36"
                  :title="formatCategoryLabel(ph.type)"
                  v-tooltip.top="formatCategoryLabel(ph.type)"
                >
                  {{ formatCategoryLabel(ph.type) }}
                </span>
                <a
                  :href="safeTelHref(ph.number)"
                  class="truncate font-medium tabular-nums text-surface-900 no-underline hover:text-primary hover:underline"
                >
                  {{ ph.number }}
                </a>
              </div>
              <button
                type="button"
                class="flex h-6 w-6 shrink-0 cursor-pointer items-center justify-center rounded border-none bg-transparent text-surface-400 transition-colors hover:bg-surface-100 hover:text-surface-700"
                :aria-label="`Copy ${ph.type} phone for ${company.name}`"
                v-tooltip.top="'Copy number'"
                @click="copyText(ph.number, `${company.name} phone`)"
              >
                <i class="pi pi-copy text-[11px]" />
              </button>
            </div>
          </div>

          <!-- Emails -->
          <div v-if="company.emails && company.emails.length > 0" class="space-y-1.5">
            <div
              v-for="(em, idx) in company.emails"
              :key="`em-${idx}`"
              class="flex items-center justify-between gap-2 text-xs"
            >
              <div class="flex min-w-0 items-center gap-2">
                <span
                  class="w-32 shrink-0 truncate rounded-[2px] border border-surface-200 bg-surface-50 px-2 py-0.5 text-left text-[11px] font-semibold text-surface-600 sm:w-36"
                  :title="formatCategoryLabel(em.type)"
                  v-tooltip.top="formatCategoryLabel(em.type)"
                >
                  {{ formatCategoryLabel(em.type) }}
                </span>
                <a
                  :href="safeMailtoHref(em.email)"
                  class="truncate text-surface-700 no-underline hover:text-primary hover:underline"
                  :title="em.email"
                  v-tooltip.top="em.email"
                >
                  {{ em.email }}
                </a>
              </div>
              <button
                type="button"
                class="flex h-6 w-6 shrink-0 cursor-pointer items-center justify-center rounded border-none bg-transparent text-surface-400 transition-colors hover:bg-surface-100 hover:text-surface-700"
                :aria-label="`Copy ${em.type} email for ${company.name}`"
                v-tooltip.top="'Copy email'"
                @click="copyText(em.email, `${company.name} email`)"
              >
                <i class="pi pi-copy text-[11px]" />
              </button>
            </div>
          </div>

          <p
            v-if="allPhones(company).length === 0 && (!company.emails || company.emails.length === 0)"
            class="m-0 text-xs text-surface-400"
          >
            No phone numbers or emails on file.
          </p>
        </div>

        <!-- Card Footer: Mailing Address -->
        <div
          v-if="formatFullAddress(company)"
          class="flex items-center justify-between gap-2 border-t border-surface-100 bg-surface-50/50 px-4 py-2 text-xs text-surface-500"
        >
          <span class="truncate" :title="formatFullAddress(company)">
            <i class="pi pi-map-marker mr-1 text-[10px] text-surface-400" />
            {{ formatFullAddress(company) }}
          </span>
          <button
            type="button"
            class="shrink-0 cursor-pointer border-none bg-transparent p-0 text-[11px] font-medium text-surface-500 hover:text-surface-900 hover:underline"
            :aria-label="`Copy address for ${company.name}`"
            @click="copyText(formatFullAddress(company), `${company.name} address`)"
          >
            Copy
          </button>
        </div>
      </article>
    </section>

    <!-- List View (clean single-click table — no row expander) -->
    <section v-else class="im-panel overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full border-collapse text-sm">
          <thead>
            <tr class="border-b border-surface-200 bg-surface-50">
              <th
                class="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Insurer
              </th>
              <th
                class="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Phones
              </th>
              <th
                class="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Emails
              </th>
              <th
                class="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Address
              </th>
              <th class="w-10 px-3 py-2.5" />
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="company in filteredCompanies"
              :key="company.id"
              class="cursor-pointer border-b border-surface-100 transition-colors last:border-b-0 hover:bg-surface-50"
              @click="openCompany(company)"
            >
              <td class="px-4 py-3">
                <div class="flex items-center gap-2.5">
                  <div
                    class="flex h-7 w-7 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50 text-[11px] font-bold text-surface-700"
                  >
                    {{ companyInitials(company.name) }}
                  </div>
                  <div class="min-w-0">
                    <div class="truncate text-sm font-semibold text-surface-900">
                      {{ company.name }}
                    </div>
                    <div class="truncate text-xs text-surface-500">
                      {{ formatCityProvince(company) || "—" }}
                    </div>
                  </div>
                </div>
              </td>
              <td class="px-4 py-3" @click.stop>
                <div v-if="allPhones(company).length > 0" class="space-y-0.5 text-xs">
                  <div
                    v-for="(ph, idx) in allPhones(company).slice(0, 2)"
                    :key="idx"
                    class="flex items-center gap-1.5"
                  >
                    <span
                      class="max-w-36 shrink-0 truncate text-surface-400"
                      :title="formatCategoryLabel(ph.type)"
                      v-tooltip.top="formatCategoryLabel(ph.type)"
                    >
                      {{ formatCategoryLabel(ph.type) }}:
                    </span>
                    <a
                      :href="safeTelHref(ph.number)"
                      class="font-medium tabular-nums text-surface-800 no-underline hover:underline"
                    >
                      {{ ph.number }}
                    </a>
                  </div>
                </div>
                <span v-else class="text-xs text-surface-300">—</span>
              </td>
              <td class="px-4 py-3" @click.stop>
                <div v-if="company.emails && company.emails.length > 0" class="space-y-0.5 text-xs">
                  <div
                    v-for="(em, idx) in company.emails.slice(0, 2)"
                    :key="idx"
                    class="flex items-center gap-1.5"
                  >
                    <span
                      class="max-w-36 shrink-0 truncate text-surface-400"
                      :title="formatCategoryLabel(em.type)"
                      v-tooltip.top="formatCategoryLabel(em.type)"
                    >
                      {{ formatCategoryLabel(em.type) }}:
                    </span>
                    <a
                      :href="safeMailtoHref(em.email)"
                      class="truncate text-surface-700 no-underline hover:text-primary hover:underline"
                      :title="em.email"
                    >
                      {{ em.email }}
                    </a>
                  </div>
                </div>
                <span v-else class="text-xs text-surface-300">—</span>
              </td>
              <td class="px-4 py-3 text-xs text-surface-500">
                <span class="block max-w-[240px] truncate">
                  {{ formatFullAddress(company) || "—" }}
                </span>
              </td>
              <td class="px-3 py-3 text-right">
                <i class="pi pi-chevron-right text-xs text-surface-400" />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onActivated, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Skeleton from "primevue/skeleton";
import {
  insuranceCompaniesApi,
  type InsuranceCompany,
  type PhoneEntry,
} from "@/services/insuranceCompaniesApi";
import { useAuthStore } from "@/stores/auth";

const router = useRouter();
const toast = useToast();
const authStore = useAuthStore();

const canManageInsurers = computed(
  () =>
    authStore.isAdmin ||
    (typeof authStore.hasPermission === "function"
      ? authStore.hasPermission("insurers.manage")
      : false),
);

const companies = ref<InsuranceCompany[]>([]);
const loading = ref(false);
const searchText = ref("");
const viewMode = ref<"cards" | "list">("cards");
let firstActivation = true;

function formatCategoryLabel(type: string): string {
  return type.trim().replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function safeTelHref(raw: string): string | undefined {
  const trimmed = raw.trim();
  if (!trimmed || /[?&\r\n<>]/.test(trimmed)) return undefined;
  const dialable = trimmed.replace(/\s*(?:ext\.?|x)\s*\d+$/i, "").replace(/[^\d+]/g, "");
  return dialable ? `tel:${dialable}` : undefined;
}

function safeMailtoHref(raw: string): string | undefined {
  const trimmed = raw.trim();
  if (!/^[^\s@?&#<>]+@[^\s@?&#<>]+\.[^\s@?&#<>]+$/.test(trimmed)) return undefined;
  return `mailto:${trimmed}`;
}

function allPhones(c: InsuranceCompany): PhoneEntry[] {
  return c.phones ?? [];
}

function formatCityProvince(c: InsuranceCompany): string {
  return [c.city, c.province].filter(Boolean).join(", ");
}

function formatFullAddress(c: InsuranceCompany): string {
  return [c.address1, c.address2, c.city, c.province, c.postal_code].filter(Boolean).join(", ");
}

function companyInitials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  if (words.length >= 2) return `${words[0]![0]}${words[1]![0]}`.toUpperCase();
  return name.trim().slice(0, 2).toUpperCase() || "IC";
}

const filteredCompanies = computed(() => {
  const q = searchText.value.trim().toLowerCase();
  if (!q) return companies.value;
  return companies.value.filter((c) => {
    const phoneHit = allPhones(c).some(
      (p) => p.number.toLowerCase().includes(q) || p.type.toLowerCase().includes(q),
    );
    const emailHit = (c.emails ?? []).some(
      (e) => e.email.toLowerCase().includes(q) || e.type.toLowerCase().includes(q),
    );
    return (
      c.name.toLowerCase().includes(q) ||
      (c.city?.toLowerCase().includes(q) ?? false) ||
      (c.province?.toLowerCase().includes(q) ?? false) ||
      (c.address1?.toLowerCase().includes(q) ?? false) ||
      phoneHit ||
      emailHit
    );
  });
});

async function load() {
  loading.value = true;
  try {
    companies.value = await insuranceCompaniesApi.list();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load insurers",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
}

function openCompany(company: InsuranceCompany) {
  void router.push(`/insurance-companies/${company.id}`);
}

async function copyText(value: string, label: string) {
  try {
    await navigator.clipboard.writeText(value);
    toast.add({
      severity: "success",
      summary: "Copied",
      detail: `${label} copied to clipboard`,
      life: 2000,
    });
  } catch {
    toast.add({
      severity: "warn",
      summary: "Copy Unavailable",
      detail: value,
      life: 3000,
    });
  }
}

onMounted(load);
onActivated(() => {
  if (firstActivation) {
    firstActivation = false;
    return;
  }
  void load();
});
</script>

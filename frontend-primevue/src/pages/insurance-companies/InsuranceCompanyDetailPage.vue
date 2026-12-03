<template>
  <div class="space-y-4">
    <!-- Loading -->
    <div v-if="loading" class="space-y-4">
      <Skeleton height="4rem" border-radius="2px" />
      <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Skeleton height="10rem" border-radius="2px" />
        <Skeleton height="10rem" border-radius="2px" />
      </div>
    </div>

    <!-- Not found -->
    <div
      v-else-if="!company"
      class="im-panel flex flex-col items-center justify-center gap-3 py-16 text-surface-400"
    >
      <i class="pi pi-building text-3xl opacity-40" />
      <p class="m-0 text-sm">Insurance company not found.</p>
      <Button
        label="Back to Insurers"
        severity="secondary"
        outlined
        size="small"
        @click="router.push('/insurance-companies')"
      />
    </div>

    <template v-else>
      <!-- Header -->
      <header
        class="im-panel flex flex-wrap items-center justify-between gap-3 px-4 py-3.5"
      >
        <div class="flex min-w-0 items-center gap-3">
          <Button
            icon="pi pi-arrow-left"
            text
            size="small"
            severity="secondary"
            class="h-8! w-8!"
            aria-label="Back to insurers"
            @click="router.push('/insurance-companies')"
          />
          <div
            class="flex h-10 w-10 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50 text-sm font-bold text-surface-700"
          >
            {{ companyInitials(company.name) }}
          </div>
          <div class="min-w-0">
            <h2 class="m-0 truncate text-xl font-semibold tracking-tight text-surface-900">
              {{ company.name }}
            </h2>
            <p class="m-0 mt-0.5 text-xs text-surface-500">
              {{ [company.city, company.province].filter(Boolean).join(", ") || "Location not set" }}
            </p>
          </div>
        </div>

        <Button
          v-if="canManageInsurers"
          label="Edit in Admin"
          icon="pi pi-cog"
          severity="secondary"
          outlined
          size="small"
          @click="router.push(`/admin/insurance-companies/${company.id}`)"
        />
      </header>

      <!-- Detail Panels -->
      <div class="grid max-w-4xl grid-cols-1 gap-4 md:grid-cols-2">
        <!-- Phone Numbers -->
        <section class="im-panel overflow-hidden">
          <div class="im-panel-header">
            <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Phone Numbers
            </h3>
          </div>
          <div class="p-4">
            <div v-if="allPhones.length > 0" class="space-y-2">
              <div
                v-for="(ph, idx) in allPhones"
                :key="idx"
                class="flex items-center justify-between gap-2 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2"
              >
                <div class="flex min-w-0 items-center gap-2.5">
                  <span
                    class="w-36 shrink-0 truncate rounded-[2px] border border-surface-200 bg-surface-0 px-2 py-0.5 text-left text-[11px] font-semibold text-surface-600 sm:w-40"
                    :title="formatCategoryLabel(ph.type)"
                    v-tooltip.top="formatCategoryLabel(ph.type)"
                  >
                    {{ formatCategoryLabel(ph.type) }}
                  </span>
                  <a
                    :href="safeTelHref(ph.number)"
                    class="truncate text-sm font-semibold tabular-nums text-surface-900 no-underline hover:text-primary hover:underline"
                  >
                    {{ ph.number }}
                  </a>
                </div>
                <Button
                  icon="pi pi-copy"
                  text
                  size="small"
                  severity="secondary"
                  class="h-7! w-7!"
                  v-tooltip.top="'Copy number'"
                  :aria-label="`Copy ${ph.type} phone`"
                  @click="copyText(ph.number, `${ph.type} phone`)"
                />
              </div>
            </div>
            <p v-else class="m-0 text-sm text-surface-400">No phone numbers on file.</p>
          </div>
        </section>

        <!-- Mailing Address -->
        <section class="im-panel overflow-hidden">
          <div class="im-panel-header">
            <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Mailing Address
            </h3>
            <button
              v-if="fullAddress"
              type="button"
              class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
              @click="copyText(fullAddress, 'Mailing address')"
            >
              Copy
            </button>
          </div>
          <div class="p-4">
            <div v-if="fullAddress" class="space-y-0.5 text-sm text-surface-700">
              <p v-if="company.address1" class="m-0 font-medium text-surface-900">
                {{ company.address1 }}
              </p>
              <p v-if="company.address2" class="m-0">{{ company.address2 }}</p>
              <p v-if="company.city || company.province || company.postal_code" class="m-0 text-surface-600">
                {{ [company.city, company.province, company.postal_code].filter(Boolean).join(", ") }}
              </p>
            </div>
            <p v-else class="m-0 text-sm text-surface-400">No address on file.</p>
          </div>
        </section>

        <!-- Email Addresses -->
        <section class="im-panel overflow-hidden md:col-span-2">
          <div class="im-panel-header">
            <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Email Addresses
            </h3>
          </div>
          <div class="p-4">
            <div v-if="company.emails && company.emails.length > 0" class="grid grid-cols-1 gap-2 sm:grid-cols-2">
              <div
                v-for="(em, idx) in company.emails"
                :key="idx"
                class="flex items-center justify-between gap-2 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2"
              >
                <div class="flex min-w-0 items-center gap-2.5">
                  <span
                    class="w-36 shrink-0 truncate rounded-[2px] border border-surface-200 bg-surface-0 px-2 py-0.5 text-left text-[11px] font-semibold text-surface-600 sm:w-40"
                    :title="formatCategoryLabel(em.type)"
                    v-tooltip.top="formatCategoryLabel(em.type)"
                  >
                    {{ formatCategoryLabel(em.type) }}
                  </span>
                  <a
                    :href="safeMailtoHref(em.email)"
                    class="truncate text-sm font-medium text-surface-900 no-underline hover:text-primary hover:underline"
                    :title="em.email"
                    v-tooltip.top="em.email"
                  >
                    {{ em.email }}
                  </a>
                </div>
                <Button
                  icon="pi pi-copy"
                  text
                  size="small"
                  severity="secondary"
                  class="h-7! w-7!"
                  v-tooltip.top="'Copy email'"
                  :aria-label="`Copy ${em.type} email`"
                  @click="copyText(em.email, `${em.type} email`)"
                />
              </div>
            </div>
            <p v-else class="m-0 text-sm text-surface-400">No email addresses on file.</p>
          </div>
        </section>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Skeleton from "primevue/skeleton";
import {
  insuranceCompaniesApi,
  type InsuranceCompany,
  type PhoneEntry,
} from "@/services/insuranceCompaniesApi";
import { useAuthStore } from "@/stores/auth";
import { usePageTab } from "@/composables/usePageTab";

const router = useRouter();
const route = useRoute();
const toast = useToast();
const authStore = useAuthStore();
const { setTabTitle } = usePageTab();

const canManageInsurers = computed(
  () =>
    authStore.isAdmin ||
    (typeof authStore.hasPermission === "function"
      ? authStore.hasPermission("insurers.manage")
      : false),
);
const company = ref<InsuranceCompany | null>(null);
const loading = ref(false);

const allPhones = computed<PhoneEntry[]>(() => company.value?.phones ?? []);

const fullAddress = computed(() => {
  const c = company.value;
  if (!c) return "";
  return [c.address1, c.address2, c.city, c.province, c.postal_code].filter(Boolean).join(", ");
});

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

function formatCategoryLabel(type: string): string {
  return type.trim().replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function companyInitials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  if (words.length >= 2) return `${words[0]![0]}${words[1]![0]}`.toUpperCase();
  return name.trim().slice(0, 2).toUpperCase() || "IC";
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

onMounted(async () => {
  const id = Number(route.params.id);
  if (!Number.isInteger(id) || id <= 0) return;

  loading.value = true;
  try {
    const data = await insuranceCompaniesApi.get(id);
    company.value = data;
    setTabTitle(data.name);
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load company details",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
});
</script>

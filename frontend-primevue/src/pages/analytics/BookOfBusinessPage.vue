<template>
  <div class="space-y-5">
    <!-- Header -->
    <div class="flex items-center justify-between flex-wrap gap-3">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Book of Business</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Active policies as of today</p>
      </div>
      <div class="flex items-center gap-4">
        <div class="flex items-center gap-2">
          <ToggleSwitch v-model="activeOnly" input-id="active-only" @change="load" />
          <label for="active-only" class="text-sm text-surface-700 cursor-pointer"
            >Active policies only</label
          >
        </div>
        <div class="flex items-center gap-2">
          <ToggleSwitch v-model="includeUnassigned" input-id="include-unassigned" @change="load" />
          <label for="include-unassigned" class="text-sm text-surface-700 cursor-pointer"
            >Include unassigned</label
          >
        </div>
        <Button
          icon="pi pi-refresh"
          severity="secondary"
          size="small"
          :loading="loading"
          @click="load"
        />
      </div>
    </div>

    <!-- Loading / error -->
    <div v-if="loading" class="grid grid-cols-4 gap-4">
      <Skeleton v-for="i in 4" :key="i" height="6rem" class="rounded-xl" />
    </div>
    <div v-else-if="error" class="flex flex-col items-center gap-3 py-16 text-surface-400">
      <i class="pi pi-exclamation-circle text-4xl text-red-400" />
      <p class="m-0 text-sm">{{ error }}</p>
      <Button label="Retry" size="small" severity="secondary" @click="load" />
    </div>

    <template v-else-if="data">
      <!-- ── Summary cards ─────────────────────────────────────── -->
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card>
          <template #content>
            <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Total Policies</p>
            <p class="text-2xl font-bold text-surface-700 m-0">
              {{ data.summary.total_policies?.toLocaleString() }}
            </p>
            <p class="text-xs text-surface-400 m-0 mt-1">active policy records</p>
          </template>
        </Card>
        <Card>
          <template #content>
            <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Total Premium</p>
            <p class="text-2xl font-bold text-emerald-600 m-0">
              {{ fmt(data.summary.total_premium) }}
            </p>
            <p class="text-xs text-surface-400 m-0 mt-1">annualised</p>
          </template>
        </Card>
        <Card>
          <template #content>
            <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">My Commission</p>
            <p class="text-2xl font-bold text-primary m-0">
              {{ fmt(data.summary.total_commission) }}
            </p>
            <p class="text-xs text-surface-400 m-0 mt-1">total commission</p>
          </template>
        </Card>
      </div>

      <!-- ── Split overview: donut + P-lines stats + C-lines stats ── -->
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <!-- Donut: personal vs commercial -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Personal vs Commercial</span
            >
          </template>
          <template #content>
            <div class="flex justify-center">
              <ApexChart type="donut" height="220" :options="donutOptions" :series="donutSeries" />
            </div>
            <div class="grid grid-cols-2 gap-2 mt-3">
              <div class="text-center">
                <span class="text-xs text-surface-400 block">Personal</span>
                <span class="text-sm font-semibold text-primary">{{
                  fmt(data.summary.personal?.premium ?? 0)
                }}</span>
              </div>
              <div class="text-center">
                <span class="text-xs text-surface-400 block">Commercial</span>
                <span class="text-sm font-semibold text-emerald-600">{{
                  fmt(data.summary.commercial?.premium ?? 0)
                }}</span>
              </div>
            </div>
          </template>
        </Card>

        <!-- Personal lines stats -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Personal Lines</span
            >
          </template>
          <template #content>
            <div class="space-y-3">
              <div class="flex items-center justify-between border-b border-surface-100 pb-3">
                <span class="text-sm text-surface-500">Policies</span>
                <div class="text-right">
                  <span class="text-sm font-semibold text-surface-900">{{
                    data.summary.personal?.count ?? 0
                  }}</span>
                  <span class="text-xs text-surface-400 ml-2">
                    {{ pct(data.summary.personal?.count ?? 0, data.summary.total_policies) }}
                  </span>
                </div>
              </div>
              <div class="flex items-center justify-between border-b border-surface-100 pb-3">
                <span class="text-sm text-surface-500">Premium</span>
                <div class="text-right">
                  <span class="text-sm font-semibold text-surface-900">{{
                    fmt(data.summary.personal?.premium ?? 0)
                  }}</span>
                  <span class="text-xs text-surface-400 ml-2">
                    {{ pct(data.summary.personal?.premium ?? 0, data.summary.total_premium) }}
                  </span>
                </div>
              </div>
              <div class="flex items-center justify-between">
                <span class="text-sm text-surface-500">Commission</span>
                <span class="text-sm font-semibold text-primary">{{
                  fmt(data.summary.personal?.commission ?? 0)
                }}</span>
              </div>
            </div>
          </template>
        </Card>

        <!-- Commercial lines stats -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Commercial Lines</span
            >
          </template>
          <template #content>
            <div class="space-y-3">
              <div class="flex items-center justify-between border-b border-surface-100 pb-3">
                <span class="text-sm text-surface-500">Policies</span>
                <div class="text-right">
                  <span class="text-sm font-semibold text-surface-900">{{
                    data.summary.commercial?.count ?? 0
                  }}</span>
                  <span class="text-xs text-surface-400 ml-2">
                    {{ pct(data.summary.commercial?.count ?? 0, data.summary.total_policies) }}
                  </span>
                </div>
              </div>
              <div class="flex items-center justify-between border-b border-surface-100 pb-3">
                <span class="text-sm text-surface-500">Premium</span>
                <div class="text-right">
                  <span class="text-sm font-semibold text-surface-900">{{
                    fmt(data.summary.commercial?.premium ?? 0)
                  }}</span>
                  <span class="text-xs text-surface-400 ml-2">
                    {{ pct(data.summary.commercial?.premium ?? 0, data.summary.total_premium) }}
                  </span>
                </div>
              </div>
              <div class="flex items-center justify-between">
                <span class="text-sm text-surface-500">Commission</span>
                <span class="text-sm font-semibold text-primary">{{
                  fmt(data.summary.commercial?.commission ?? 0)
                }}</span>
              </div>
            </div>
          </template>
        </Card>
      </div>

      <!-- ── Top companies bar chart ────────────────────────────── -->
      <Card>
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Top Companies by Premium</span
          >
        </template>
        <template #content>
          <ApexChart
            type="bar"
            height="280"
            :options="companyChartOptions"
            :series="companySeries"
          />
        </template>
      </Card>

      <!-- ── Companies accordion ───────────────────────────────── -->
      <Card>
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Company Breakdown</span
          >
        </template>
        <template #content>
          <Accordion>
            <AccordionPanel
              v-for="company in sortedCompanies"
              :key="company.id"
              :value="String(company.id)"
            >
              <AccordionHeader>
                <div class="flex items-center justify-between w-full pr-4 gap-4">
                  <div class="flex items-center gap-3 min-w-0">
                    <span class="text-sm font-semibold text-surface-900 truncate">{{
                      company.name
                    }}</span>
                    <Tag
                      :value="`${company.policy_count} policies`"
                      severity="secondary"
                      class="text-xs shrink-0"
                    />
                  </div>
                  <div class="flex items-center gap-6 shrink-0">
                    <span class="text-sm font-semibold text-surface-900">{{
                      fmt(company.total_premium)
                    }}</span>
                    <div class="w-24 bg-surface-200 rounded-full h-1.5">
                      <div
                        class="bg-primary h-1.5 rounded-full"
                        :style="{
                          width: `${pct(company.total_premium, data.summary.total_premium, true)}%`,
                        }"
                      />
                    </div>
                    <span class="text-xs text-surface-400 w-10 text-right">
                      {{ pct(company.total_premium, data.summary.total_premium) }}
                    </span>
                  </div>
                </div>
              </AccordionHeader>
              <AccordionContent>
                <DataTable :value="company.lines_of_business" size="small" class="mt-1">
                  <template #empty>No LOB data.</template>
                  <Column field="name" header="Line of Business">
                    <template #body="{ data: lob }: { data: BookLob }">
                      <span class="text-sm text-surface-700">{{ lob.name }}</span>
                    </template>
                  </Column>
                  <Column field="policy_count" header="Policies" style="width: 100px">
                    <template #body="{ data: lob }: { data: BookLob }">
                      <span class="text-sm text-surface-700">{{ lob.policy_count }}</span>
                    </template>
                  </Column>
                  <Column field="total_premium" header="Premium" style="width: 140px">
                    <template #body="{ data: lob }: { data: BookLob }">
                      <span class="text-sm font-semibold text-surface-900">{{
                        fmt(lob.total_premium)
                      }}</span>
                    </template>
                  </Column>
                  <Column field="total_commission" header="Commission" style="width: 140px">
                    <template #body="{ data: lob }: { data: BookLob }">
                      <span class="text-sm font-semibold text-primary">{{
                        fmt(lob.total_commission)
                      }}</span>
                    </template>
                  </Column>
                  <Column header="% of Company" style="width: 130px">
                    <template #body="{ data: lob }: { data: BookLob }">
                      <div class="flex items-center gap-2">
                        <div class="flex-1 bg-surface-200 rounded-full h-1.5">
                          <div
                            class="bg-primary h-1.5 rounded-full"
                            :style="{
                              width: `${pct(lob.total_premium, company.total_premium, true)}%`,
                            }"
                          />
                        </div>
                        <span class="text-xs text-surface-500 w-10 text-right shrink-0">
                          {{ pct(lob.total_premium, company.total_premium) }}
                        </span>
                      </div>
                    </template>
                  </Column>
                </DataTable>
              </AccordionContent>
            </AccordionPanel>
          </Accordion>
        </template>
      </Card>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import Button from "primevue/button";
import Card from "primevue/card";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import ToggleSwitch from "primevue/toggleswitch";
import Accordion from "primevue/accordion";
import AccordionPanel from "primevue/accordionpanel";
import AccordionHeader from "primevue/accordionheader";
import AccordionContent from "primevue/accordioncontent";
import ApexChart from "vue3-apexcharts";
import type { ApexOptions } from "apexcharts";
import {
  analyticsApi,
  type BookOfBusinessResponse,
  type BookCompany,
  type BookLob,
} from "@/services/analyticsApi";

// ─── Filters ─────────────────────────────────────────────────────────────────

const activeOnly = ref(true);
const includeUnassigned = ref(false);

// ─── Data ────────────────────────────────────────────────────────────────────

const data = ref<BookOfBusinessResponse | null>(null);
const loading = ref(false);
const error = ref<string | null>(null);

async function load() {
  loading.value = true;
  error.value = null;
  try {
    data.value = await analyticsApi.getBookOfBusiness({
      active_only: activeOnly.value,
      include_unassigned: includeUnassigned.value,
    });
  } catch {
    error.value = "Failed to load book of business data.";
  } finally {
    loading.value = false;
  }
}

onMounted(load);

// ─── Sorted companies ─────────────────────────────────────────────────────────

const sortedCompanies = computed<BookCompany[]>(() => {
  if (!data.value?.companies) return [];
  return [...data.value.companies].sort((a, b) => b.total_premium - a.total_premium);
});

// ─── Donut chart ─────────────────────────────────────────────────────────────

const donutSeries = computed(() => {
  const p = data.value?.summary?.personal?.premium ?? 0;
  const c = data.value?.summary?.commercial?.premium ?? 0;
  return [p, c];
});

const donutOptions = computed<ApexOptions>(() => ({
  chart: { type: "donut", fontFamily: "Inter, sans-serif" },
  labels: ["Personal", "Commercial"],
  colors: ["#687A8F", "#10b981"],
  legend: { position: "bottom", fontSize: "12px" },
  plotOptions: {
    pie: {
      donut: {
        size: "65%",
        labels: {
          show: true,
          name: {
            show: true,
            fontSize: "12px",
            fontWeight: 500,
            color: "#6b7280",
            offsetY: -4,
          },
          value: {
            show: true,
            fontSize: "18px",
            fontWeight: 700,
            color: "#152638",
            offsetY: 4,
            formatter: (v: string) => fmtShort(parseFloat(v)),
          },
          total: {
            show: true,
            showAlways: true,
            label: "Total",
            fontSize: "11px",
            fontWeight: 500,
            color: "#9ca3af",
            formatter: () => fmtShort(data.value?.summary?.total_premium ?? 0),
          },
        },
      },
    },
  },
  tooltip: { y: { formatter: (v: number) => fmt(v) } },
  dataLabels: {
    formatter: (val: number) => `${val.toFixed(1)}%`,
  },
}));

// ─── Company bar chart ────────────────────────────────────────────────────────

const companySeries = computed(() => {
  const top = sortedCompanies.value.slice(0, 10);
  return [{ name: "Premium", data: top.map((c) => +c.total_premium.toFixed(2)) }];
});

const companyChartOptions = computed<ApexOptions>(() => {
  const top = sortedCompanies.value.slice(0, 10);
  return {
    chart: { type: "bar", toolbar: { show: false }, fontFamily: "Inter, sans-serif" },
    plotOptions: { bar: { horizontal: true, borderRadius: 3, barHeight: "60%" } },
    colors: ["#687A8F"],
    // xaxis.categories drives the left-side bar labels in a horizontal chart;
    // xaxis.labels.formatter formats the bottom numeric axis (receives number values)
    xaxis: {
      categories: top.map((c) => c.name),
      labels: {
        formatter: (v: string) => `$${(Number(v) / 1000).toFixed(0)}k`,
        style: { fontSize: "11px" },
      },
    },
    yaxis: {
      labels: {
        style: { fontSize: "11px" },
        maxWidth: 180,
      },
    },
    tooltip: { y: { formatter: (v: number) => fmt(v) } },
    grid: { borderColor: "#f0f0f0" },
    dataLabels: { enabled: false },
    legend: { show: false },
  };
});

// ─── Helpers ─────────────────────────────────────────────────────────────────

function fmt(v: number | null | undefined): string {
  if (v == null) return "—";
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    maximumFractionDigits: 0,
  }).format(v);
}

/** Compact format for chart centre label: $1.2M / $850K / $12K */
function fmtShort(v: number | null | undefined): string {
  if (v == null) return "—";
  if (v >= 1_000_000) return `$${(v / 1_000_000).toFixed(1)}M`;
  if (v >= 1_000) return `$${Math.round(v / 1_000)}K`;
  return `$${Math.round(v)}`;
}

function pct(part: number, total: number | null | undefined, raw?: boolean): string | number {
  if (!total) return raw ? 0 : "0%";
  const val = (part / total) * 100;
  return raw ? Math.min(val, 100) : `${val.toFixed(1)}%`;
}
</script>

<template>
  <div class="flex flex-col gap-5">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Marketing</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Overview of campaigns, automations, and audience segments
        </p>
      </div>
      <div class="flex gap-2">
        <Button
          label="New Campaign"
          icon="pi pi-plus"
          @click="$router.push('/marketing/campaigns')"
        />
      </div>
    </div>

    <!-- KPI row -->
    <div v-if="stats" class="grid grid-cols-2 md:grid-cols-5 gap-4">
      <Card>
        <template #content>
          <div class="flex flex-col gap-1">
            <span class="text-xs uppercase tracking-wide text-surface-400">Segments</span>
            <span class="text-2xl font-bold text-primary">{{ stats.total_segments }}</span>
          </div>
        </template>
      </Card>
      <Card>
        <template #content>
          <div class="flex flex-col gap-1">
            <span class="text-xs uppercase tracking-wide text-surface-400">Total Campaigns</span>
            <span class="text-2xl font-bold text-surface-700">{{ stats.total_campaigns }}</span>
            <span class="text-xs text-surface-400">{{ stats.sent_campaigns }} sent</span>
          </div>
        </template>
      </Card>
      <Card
        class="cursor-pointer hover:ring-2 hover:ring-primary/30 transition-all"
        @click="$router.push('/marketing/queue')"
      >
        <template #content>
          <div class="flex flex-col gap-1">
            <span class="text-xs uppercase tracking-wide text-surface-400">Pending Queue</span>
            <span class="text-2xl font-bold text-amber-600">{{ stats.pending_queue }}</span>
            <span class="text-xs text-surface-400">awaiting manual send</span>
          </div>
        </template>
      </Card>
      <Card>
        <template #content>
          <div class="flex flex-col gap-1">
            <span class="text-xs uppercase tracking-wide text-surface-400"
              >Emails (last 30 days)</span
            >
            <span class="text-2xl font-bold text-emerald-600">{{ stats.emails_last_30_days }}</span>
          </div>
        </template>
      </Card>
      <Card>
        <template #content>
          <div class="flex flex-col gap-1">
            <span class="text-xs uppercase tracking-wide text-surface-400">Active Automations</span>
            <span class="text-2xl font-bold text-blue-600">{{ stats.active_automations }}</span>
            <span class="text-xs text-surface-400"
              >{{ stats.renewals_next_7_days }} renewals in 7 days</span
            >
          </div>
        </template>
      </Card>
    </div>
    <div v-else-if="loading" class="grid grid-cols-2 md:grid-cols-5 gap-4">
      <Skeleton v-for="i in 5" :key="i" height="80px" />
    </div>

    <!-- Recent campaigns -->
    <Card>
      <template #title>
        <div class="flex items-center justify-between">
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Recent Sent Campaigns</span
          >
          <Button
            label="View All"
            text
            size="small"
            @click="$router.push('/marketing/campaigns')"
          />
        </div>
      </template>
      <template #content>
        <DataTable :value="stats?.recent_campaigns ?? []" size="small" :loading="loading">
          <template #empty
            ><span class="text-sm text-surface-500">No campaigns sent yet.</span></template
          >
          <Column field="name" header="Name">
            <template #body="{ data }">
              <span class="text-sm font-semibold text-surface-900">{{ data.name }}</span>
            </template>
          </Column>
          <Column field="segment_name" header="Segment">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{ data.segment_name ?? "—" }}</span>
            </template>
          </Column>
          <Column field="total_sent" header="Sent">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{ data.total_sent }}</span>
            </template>
          </Column>
          <Column field="total_failed" header="Failed">
            <template #body="{ data }">
              <span
                class="text-sm"
                :class="data.total_failed > 0 ? 'text-red-600 font-semibold' : 'text-surface-300'"
              >
                {{ data.total_failed > 0 ? data.total_failed : "—" }}
              </span>
            </template>
          </Column>
          <Column field="sent_at" header="Sent At">
            <template #body="{ data }">
              <span class="text-sm text-surface-500">{{
                data.sent_at ? fmtDate(data.sent_at) : "—"
              }}</span>
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>

    <!-- Quick links -->
    <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
      <Card
        class="cursor-pointer hover:ring-2 hover:ring-primary/30 transition-all"
        @click="$router.push('/marketing/segments')"
      >
        <template #content>
          <div class="flex items-center gap-3">
            <i class="pi pi-users text-2xl text-primary" />
            <div>
              <div class="text-sm font-semibold text-surface-900">Audience Segments</div>
              <div class="text-xs text-surface-500">Define and manage audience filters</div>
            </div>
          </div>
        </template>
      </Card>
      <Card
        class="cursor-pointer hover:ring-2 hover:ring-primary/30 transition-all"
        @click="$router.push('/marketing/campaigns')"
      >
        <template #content>
          <div class="flex items-center gap-3">
            <i class="pi pi-send text-2xl text-emerald-600" />
            <div>
              <div class="text-sm font-semibold text-surface-900">Email Campaigns</div>
              <div class="text-xs text-surface-500">Send one-time blasts to segments</div>
            </div>
          </div>
        </template>
      </Card>
      <Card
        class="cursor-pointer hover:ring-2 hover:ring-primary/30 transition-all"
        @click="$router.push('/marketing/automations')"
      >
        <template #content>
          <div class="flex items-center gap-3">
            <i class="pi pi-bolt text-2xl text-blue-600" />
            <div>
              <div class="text-sm font-semibold text-surface-900">Automations</div>
              <div class="text-xs text-surface-500">Renewal reminders &amp; win-back flows</div>
            </div>
          </div>
        </template>
      </Card>
      <Card
        class="cursor-pointer hover:ring-2 hover:ring-primary/30 transition-all"
        @click="$router.push('/marketing/queue')"
      >
        <template #content>
          <div class="flex items-center gap-3">
            <i class="pi pi-inbox text-2xl text-amber-600" />
            <div>
              <div class="text-sm font-semibold text-surface-900">Send Queue</div>
              <div class="text-xs text-surface-500">Copy queued emails into your mail client</div>
            </div>
          </div>
        </template>
      </Card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import Card from "primevue/card";
import Button from "primevue/button";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Skeleton from "primevue/skeleton";
import { marketingDashboardApi, type MarketingDashboard } from "@/services/marketingApi";

const stats = ref<MarketingDashboard | null>(null);
const loading = ref(false);

async function load() {
  loading.value = true;
  try {
    stats.value = await marketingDashboardApi.get();
  } finally {
    loading.value = false;
  }
}

function fmtDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-CA", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

onMounted(load);
</script>

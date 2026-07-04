<template>
  <div class="space-y-5">
    <!-- Header -->
    <div class="flex items-start justify-between gap-4">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">X-Dates</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Upcoming prospect policy renewals — sorted by expiry date
        </p>
      </div>
    </div>

    <!-- Filters -->
    <div class="flex flex-wrap items-center gap-3">
      <Select
        v-model="filterDays"
        :options="dayOptions"
        option-label="label"
        option-value="value"
        class="w-40"
        size="small"
        @change="load"
      />
      <Select
        v-model="filterLob"
        :options="lobOptions"
        option-label="label"
        option-value="value"
        placeholder="All LOBs"
        show-clear
        class="w-44"
        size="small"
        @change="load"
      />
      <span class="text-sm text-surface-500 ml-auto">
        {{ records.length }} result{{ records.length !== 1 ? "s" : "" }}
      </span>
    </div>

    <!-- Table -->
    <div v-if="loading" class="flex justify-center py-12">
      <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
    </div>

    <DataTable
      v-else
      :value="records"
      size="small"
      striped-rows
      :rows="50"
      paginator
      :rows-per-page-options="[25, 50, 100]"
    >
      <template #empty>
        <div class="text-center py-10 text-surface-400">
          <i class="pi pi-calendar text-3xl block mb-3 opacity-30" />
          <p class="text-sm m-0">No X-dates in this window.</p>
        </div>
      </template>

      <!-- Days remaining badge -->
      <Column header="Expires" style="width: 110px">
        <template #body="{ data: r }">
          <span
            class="inline-flex items-center gap-1 text-xs font-semibold px-2 py-0.5 rounded-full"
            :class="urgencyClass(r.days_remaining)"
          >
            {{ r.days_remaining }}d
          </span>
        </template>
      </Column>

      <Column header="X-Date" style="width: 110px">
        <template #body="{ data: r }">
          <span class="text-sm text-surface-700">{{ r.x_date }}</span>
        </template>
      </Column>

      <Column header="Prospect" style="min-width: 160px">
        <template #body="{ data: r }">
          <RouterLink
            :to="`/prospects/${r.prospect.id}/edit`"
            class="text-sm font-semibold text-primary hover:underline"
          >
            {{ r.prospect.display_name }}
          </RouterLink>
          <Tag
            v-if="r.prospect.do_not_solicit"
            value="DNS"
            severity="danger"
            class="!text-[10px] !py-0 ml-1"
            v-tooltip.top="'Do Not Solicit'"
          />
        </template>
      </Column>

      <Column header="LOB" style="width: 90px">
        <template #body="{ data: r }">
          <Tag :value="r.lob.toUpperCase()" severity="secondary" class="!text-[10px] !py-0" />
        </template>
      </Column>

      <Column header="Current Insurer" style="min-width: 140px">
        <template #body="{ data: r }">
          <span class="text-sm text-surface-700">{{ r.current_insurer ?? "—" }}</span>
        </template>
      </Column>

      <Column header="Current" style="width: 110px">
        <template #body="{ data: r }">
          <span class="text-sm text-surface-700">
            {{ r.current_premium != null ? `$${Number(r.current_premium).toFixed(2)}` : "—" }}
          </span>
        </template>
      </Column>

      <Column header="Quoted" style="width: 110px">
        <template #body="{ data: r }">
          <span class="text-sm font-semibold text-primary">
            {{ r.quoted_premium != null ? `$${Number(r.quoted_premium).toFixed(2)}` : "—" }}
          </span>
        </template>
      </Column>

      <Column header="Status" style="width: 100px">
        <template #body="{ data: r }">
          <Tag
            :value="r.status"
            :severity="quoteStatusSeverity(r.status)"
            class="!text-[10px] !py-0 capitalize"
          />
        </template>
      </Column>

      <Column header="" style="width: 100px" body-class="text-right">
        <template #body="{ data: r }">
          <div class="flex items-center justify-end gap-0.5">
            <Button
              icon="pi pi-envelope"
              text
              rounded
              size="small"
              severity="secondary"
              v-tooltip.top="'Send email'"
              :disabled="!firstEmail(r.prospect.emails)"
              @click="sendEmail(r)"
            />
            <Button
              icon="pi pi-arrow-right"
              text
              rounded
              size="small"
              severity="secondary"
              v-tooltip.top="'View prospect'"
              @click="$router.push(`/prospects/${r.prospect.id}/edit`)"
            />
          </div>
        </template>
      </Column>
    </DataTable>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { RouterLink } from "vue-router";
import { useToast } from "primevue/usetoast";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Select from "primevue/select";
import Button from "primevue/button";
import Tag from "primevue/tag";
import { prospectsApi, type XDateRecord } from "@/services/prospectsApi";
import { isTauri, openEmailCompose, blobToBase64 } from "@/utils/tauri";
import { api } from "@/services/api";

const toast = useToast();

const records = ref<XDateRecord[]>([]);
const loading = ref(false);
const filterDays = ref(90);
const filterLob = ref<string | null>(null);

const dayOptions = [
  { label: "Next 30 days", value: 30 },
  { label: "Next 60 days", value: 60 },
  { label: "Next 90 days", value: 90 },
  { label: "Next 180 days", value: 180 },
];

const lobOptions = [
  { label: "Home", value: "home" },
  { label: "Auto", value: "auto" },
  { label: "Commercial", value: "commercial" },
  { label: "Life", value: "life" },
  { label: "Other", value: "other" },
];

async function load() {
  loading.value = true;
  try {
    records.value = await prospectsApi.listXDates({
      days: filterDays.value,
      lob: filterLob.value ?? undefined,
    });
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to load X-dates", life: 3000 });
  } finally {
    loading.value = false;
  }
}

onMounted(load);

function urgencyClass(days: number | null): string {
  if (days === null) return "bg-surface-100 text-surface-500";
  if (days <= 14) return "bg-red-100 text-red-700";
  if (days <= 30) return "bg-orange-100 text-orange-700";
  return "bg-surface-100 text-surface-700";
}

function quoteStatusSeverity(status: string): "success" | "warn" | "danger" | "secondary" {
  if (status === "accepted") return "success";
  if (status === "presented") return "warn";
  if (status === "declined" || status === "expired") return "danger";
  return "secondary";
}

function firstEmail(emails: Array<{ email: string }>): string | null {
  return emails?.[0]?.email ?? null;
}

async function sendEmail(r: XDateRecord) {
  const email = firstEmail(r.prospect.emails);
  if (!email) return;

  const subject = `Your ${r.lob} insurance renewal — ${r.x_date}`;
  const body =
    `Hi ${r.prospect.display_name},\n\n` +
    `Your ${r.lob} policy with ${r.current_insurer ?? "your current insurer"} ` +
    `is due for renewal on ${r.x_date}.\n\n` +
    (r.quoted_premium
      ? `We have a competitive quote for you at $${Number(r.quoted_premium).toFixed(2)}.\n\n`
      : "") +
    `Please don't hesitate to reach out if you have any questions.\n\nKind regards`;

  if (isTauri()) {
    try {
      await openEmailCompose({ to: email, subject, body, fileName: "", fileData: "" });
    } catch {
      // Fall through to mailto
      window.location.href = `mailto:${email}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
    }
  } else {
    window.location.href = `mailto:${email}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
  }
}
</script>

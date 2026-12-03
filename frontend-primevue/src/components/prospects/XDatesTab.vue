<template>
  <div class="space-y-4">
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
      <InputText
        v-model="filterLob"
        placeholder="Filter by LOB…"
        class="w-48"
        size="small"
        @change="load"
      />
      <span class="text-xs text-surface-500 ml-auto tabular-nums">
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
        <template #body="{ data: r }: { data: XDateRecord }">
          <span
            class="inline-flex items-center gap-1 text-[11px] font-semibold px-1.5 py-0.5 rounded-[2px] border tabular-nums"
            :class="urgencyClass(r.days_remaining, r.overdue)"
          >
            <template v-if="r.overdue">Overdue {{ Math.abs(r.days_remaining) }}d</template>
            <template v-else>{{ r.days_remaining }}d</template>
          </span>
        </template>
      </Column>

      <Column
        header="X-Date"
        header-class="hidden md:table-cell"
        body-class="hidden md:table-cell"
        style="width: 110px"
      >
        <template #body="{ data: r }: { data: XDateRecord }">
          <span class="text-sm text-surface-700 tabular-nums">{{ r.x_date || r.start_date }}</span>
        </template>
      </Column>

      <Column header="Prospect">
        <template #body="{ data: r }: { data: XDateRecord }">
          <div>
            <RouterLink
              :to="`/accounts/${r.prospect.id}`"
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
            <div class="md:hidden mt-0.5 text-[11px] text-surface-500 tabular-nums">
              <span>{{ r.x_date || r.start_date }}</span>
              <template v-if="r.line_of_business_name">
                &middot; {{ r.line_of_business_name }}
              </template>
              <template v-if="r.premium != null">
                &middot; <strong class="text-surface-800">${{ Number(r.premium).toFixed(0) }}</strong>
              </template>
            </div>
          </div>
        </template>
      </Column>

      <Column
        header="LOB"
        header-class="hidden md:table-cell"
        body-class="hidden md:table-cell"
        style="width: 120px"
      >
        <template #body="{ data: r }: { data: XDateRecord }">
          <Tag :value="r.line_of_business_name" severity="secondary" class="!text-[10px] !py-0" />
        </template>
      </Column>

      <Column
        header="Insurer"
        header-class="hidden lg:table-cell"
        body-class="hidden lg:table-cell"
        style="min-width: 140px"
      >
        <template #body="{ data: r }: { data: XDateRecord }">
          <span class="text-sm text-surface-700">{{ r.insurance_company_name }}</span>
        </template>
      </Column>

      <Column
        header="Quote / Reference"
        header-class="hidden lg:table-cell"
        body-class="hidden lg:table-cell"
        style="min-width: 120px"
      >
        <template #body="{ data: r }: { data: XDateRecord }">
          <RouterLink
            :to="{
              name: rewritePolicyRoute(r, 'quote-edit'),
              params: { customerCode: r.prospect.id, quoteId: r.id },
              query: { returnTo: '/prospects?tab=x-dates' },
            }"
            class="text-sm font-semibold text-primary hover:underline"
            >{{ r.policy_number || `Draft #${r.id}` }}</RouterLink
          >
        </template>
      </Column>

      <Column
        header="Premium"
        header-class="hidden sm:table-cell text-right"
        body-class="hidden sm:table-cell"
        style="width: 110px"
      >
        <template #body="{ data: r }: { data: XDateRecord }">
          <div class="text-right tabular-nums">
            <span class="text-sm font-semibold text-surface-900">
              {{ r.premium != null ? `$${Number(r.premium).toFixed(2)}` : "—" }}
            </span>
          </div>
        </template>
      </Column>

      <Column header="" style="width: 160px" body-class="text-right">
        <template #body="{ data: r }: { data: XDateRecord }">
          <div class="flex items-center justify-end gap-0.5">
            <Button
              icon="pi pi-calendar-plus"
              text
              size="small"
              severity="secondary"
              class="h-7! w-7!"
              v-tooltip.top="'Set for next year (+1 yr)'"
              :loading="actingId === r.id"
              :disabled="actingId === r.id"
              @click="handleXDateAction(r, 'next_year')"
            />
            <Button
              icon="pi pi-eye-slash"
              text
              size="small"
              severity="secondary"
              class="h-7! w-7!"
              v-tooltip.top="'Ignore X-Date (keep quote)'"
              :disabled="actingId === r.id"
              @click="handleXDateAction(r, 'ignore')"
            />
            <Button
              icon="pi pi-envelope"
              text
              size="small"
              severity="secondary"
              class="h-7! w-7!"
              v-tooltip.top="
                r.prospect.do_not_solicit
                  ? 'Blocked: Do Not Solicit (CASL)'
                  : !firstEmail(r.prospect.emails)
                    ? 'No email on file'
                    : 'Send email'
              "
              :disabled="r.prospect.do_not_solicit || !firstEmail(r.prospect.emails)"
              @click="openEmailDialog(r)"
            />
            <Button
              icon="pi pi-arrow-right"
              text
              size="small"
              severity="secondary"
              class="h-7! w-7!"
              v-tooltip.top="'View prospect'"
              @click="$router.push(`/accounts/${r.prospect.id}`)"
            />
          </div>
        </template>
      </Column>
    </DataTable>
  </div>

  <!-- Email compose dialog -->
  <ProspectEmailDialog
    v-if="emailRecord"
    v-model="showEmailDialog"
    :record="emailRecord"
    @sent="onEmailLogged"
  />
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { RouterLink } from "vue-router";
import { useToast } from "primevue/usetoast";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import Button from "primevue/button";
import Tag from "primevue/tag";
import { prospectsApi, type XDateAction, type XDateRecord } from "@/services/prospectsApi";
import ProspectEmailDialog from "@/components/prospects/ProspectEmailDialog.vue";
import { rewritePolicyRoute } from "@/modules/policy-rewrite/services/navigation";
import { notifyWorkQueueUpdated } from "@/services/workQueueApi";

const toast = useToast();
const emit = defineEmits<{ updated: [] }>();

const records = ref<XDateRecord[]>([]);
const loading = ref(false);
const actingId = ref<number | null>(null);
const filterDays = ref(45);
const filterLob = ref<string>("");
const showEmailDialog = ref(false);
const emailRecord = ref<XDateRecord | null>(null);

function openEmailDialog(r: XDateRecord) {
  emailRecord.value = r;
  showEmailDialog.value = true;
}

function onEmailLogged() {
  void load();
  notifyWorkQueueUpdated();
  emit("updated");
}

async function handleXDateAction(record: XDateRecord, action: XDateAction) {
  actingId.value = record.id;
  try {
    const result = await prospectsApi.actOnXDate(record.id, {
      version: record.version,
      action,
    });
    toast.add({
      severity: "success",
      summary: action === "next_year" ? "Deferred to next year" : "X-Date ignored",
      detail:
        action === "next_year"
          ? `Follow-up moved to ${result.x_date}. Draft quote kept unchanged.`
          : "Removed from X-Dates. Draft quote kept on the prospect.",
      life: 3000,
    });
    await load();
    notifyWorkQueueUpdated();
    emit("updated");
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to update X-Date",
      life: 3000,
    });
  } finally {
    actingId.value = null;
  }
}

const dayOptions = [
  { label: "Next 30 days", value: 30 },
  { label: "Next 45 days", value: 45 },
  { label: "Next 60 days", value: 60 },
  { label: "Next 90 days", value: 90 },
  { label: "Next 180 days", value: 180 },
];

async function load() {
  loading.value = true;
  try {
    records.value = await prospectsApi.listXDates({
      days: filterDays.value,
      ...(filterLob.value.trim() ? { lob: filterLob.value.trim() } : {}),
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load X-dates",
      life: 3000,
    });
  } finally {
    loading.value = false;
  }
}

onMounted(load);
defineExpose({ load });

function urgencyClass(days: number | null, overdue?: boolean): string {
  if (overdue) {
    return "border-red-200 bg-red-50 text-red-700 dark:border-red-800/60 dark:bg-red-950/50 dark:text-red-300";
  }
  if (days === null) return "border-surface-200 bg-surface-50 text-surface-500";
  if (days <= 14) {
    return "border-red-200 bg-red-50 text-red-700 dark:border-red-800/60 dark:bg-red-950/50 dark:text-red-300";
  }
  if (days <= 30) {
    return "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/50 dark:text-amber-300";
  }
  return "border-surface-200 bg-surface-50 text-surface-700";
}

function firstEmail(emails: Array<{ email: string }>): string | null {
  return emails?.[0]?.email ?? null;
}
</script>

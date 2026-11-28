<template>
  <div class="space-y-4">
    <!-- Header -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">Member Audit</h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          Data-quality checks — combine link status with missing-field filters.
        </p>
      </div>
      <Button
        label="Merge Selected"
        icon="pi pi-code-merge"
        size="small"
        :disabled="selected.length !== 2"
        @click="mergeDialogVisible = true"
      />
    </header>

    <!-- Filter bar -->
    <section class="im-panel flex flex-wrap items-end gap-4 px-4 py-3">
      <div>
        <label
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >Google Contact Link Status</label
        >
        <Select
          v-model="linkStatus"
          :options="linkStatusOptions"
          optionLabel="label"
          optionValue="value"
          size="small"
          class="w-48"
        />
      </div>

      <div class="flex flex-wrap items-center gap-x-5 gap-y-2 pb-0.5">
        <div v-for="f in missingFlags" :key="f.key" class="flex items-center gap-2">
          <Checkbox v-model="flags[f.key]" :input-id="f.key" binary />
          <label :for="f.key" class="cursor-pointer text-xs font-medium text-surface-700">{{
            f.label
          }}</label>
        </div>
        <div
          class="flex items-center gap-2 border-l border-surface-200 pl-3"
          v-tooltip.top="
            flags.missing_account
              ? 'Members who only exist as a driver on someone else\'s policy are expected to have no account of their own — hidden by default'
              : 'Only applies when \'Missing Account Link\' is checked'
          "
        >
          <Checkbox
            v-model="includeDriverOnly"
            input-id="include_driver_only"
            binary
            :disabled="!flags.missing_account"
          />
          <label
            for="include_driver_only"
            class="cursor-pointer text-xs font-medium"
            :class="flags.missing_account ? 'text-surface-700' : 'text-surface-400'"
            >Include driver-only members</label
          >
        </div>
      </div>

      <Button
        label="Reset"
        icon="pi pi-refresh"
        text
        size="small"
        severity="secondary"
        class="ml-auto"
        @click="resetFilters"
      />
    </section>

    <!-- Error banner -->
    <Message v-if="loadError" severity="error" :closable="false">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <span>{{ loadError }}</span>
        <Button label="Retry" icon="pi pi-refresh" size="small" text severity="danger" @click="load" />
      </div>
    </Message>

    <!-- Results -->
    <section class="im-panel overflow-hidden">
      <div class="im-panel-header">
        <p class="m-0 text-xs text-surface-500">
          <span class="font-semibold tabular-nums text-surface-900">{{ total ?? 0 }}</span> matching
          member{{ total === 1 ? "" : "s" }}
          <span v-if="selected.length > 0" class="tabular-nums text-surface-400">
            · {{ selected.length }} selected<span v-if="selected.length === 1"
              >, select one more to merge</span
            >
          </span>
        </p>
      </div>
      <DataTable
        v-model:selection="selected"
        :value="rows"
        :loading="loading"
        size="small"
        row-hover
        striped-rows
        data-key="id"
        selection-mode="multiple"
        paginator
        :rows="perPage"
        :total-records="total ?? 0"
        :lazy="true"
        :first="(page - 1) * perPage"
        @page="onPage"
      >
        <Column selection-mode="multiple" style="width: 44px" />

        <Column header="Name">
          <template #body="{ data }: { data: AuditMemberRow }">
            <RouterLink
              :to="`/members/${data.id}`"
              class="text-sm font-semibold text-surface-900 no-underline hover:text-primary hover:underline"
              @click.stop
              >{{ data.name }}</RouterLink
            >
            <Tag v-if="data.is_entity" value="Entity" severity="warn" class="ml-2 text-xs!" />
          </template>
        </Column>
        <Column header="Phone" style="width: 150px">
          <template #body="{ data }: { data: AuditMemberRow }">
            <span v-if="data.has_phone" class="text-sm tabular-nums text-surface-700">{{
              data.phones[0]?.number
            }}</span>
            <Tag v-else value="Missing" severity="secondary" />
          </template>
        </Column>
        <Column header="Email" style="width: 200px">
          <template #body="{ data }: { data: AuditMemberRow }">
            <span v-if="data.has_email" class="text-sm text-surface-700">{{
              data.emails[0]?.email
            }}</span>
            <Tag v-else value="Missing" severity="secondary" />
          </template>
        </Column>
        <Column header="Address" style="width: 110px">
          <template #body="{ data }: { data: AuditMemberRow }">
            <Tag
              :value="data.has_address ? 'On file' : 'Missing'"
              :severity="data.has_address ? 'success' : 'secondary'"
            />
          </template>
        </Column>
        <Column header="DOB" style="width: 100px">
          <template #body="{ data }: { data: AuditMemberRow }">
            <Tag
              :value="data.has_dob ? 'On file' : 'Missing'"
              :severity="data.has_dob ? 'success' : 'secondary'"
            />
          </template>
        </Column>
        <Column header="Google Contact" style="width: 140px">
          <template #body="{ data }: { data: AuditMemberRow }">
            <Tag
              :value="data.has_google_contact ? 'Linked' : 'Not linked'"
              :severity="data.has_google_contact ? 'success' : 'secondary'"
            />
          </template>
        </Column>
        <Column header="Accounts" style="width: 130px">
          <template #body="{ data }: { data: AuditMemberRow }">
            <span class="text-sm tabular-nums text-surface-700">{{ data.account_count }}</span>
            <Tag
              v-if="data.is_driver_only"
              value="Driver only"
              severity="secondary"
              class="ml-1.5 text-xs!"
              v-tooltip.top="'No account link — exists only as a driver on a policy'"
            />
          </template>
        </Column>
        <Column header="Created" style="width: 120px">
          <template #body="{ data }: { data: AuditMemberRow }">
            <span class="text-sm tabular-nums text-surface-500">{{
              formatDate(data.created_at)
            }}</span>
          </template>
        </Column>
        <template #empty>
          <div class="py-10 text-center text-sm text-surface-400">
            {{ loading ? "Loading…" : "No members match these filters." }}
          </div>
        </template>
      </DataTable>
    </section>

    <MergeMemberDialog
      v-if="selected.length === 2"
      v-model:visible="mergeDialogVisible"
      :member-a="toMergeCandidate(selected[0])"
      :member-b="toMergeCandidate(selected[1])"
      @merged="onMerged"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, onMounted } from "vue";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Tag from "primevue/tag";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import Button from "primevue/button";
import Message from "primevue/message";
import MergeMemberDialog from "@/components/members/MergeMemberDialog.vue";
import type { AuditMemberRow, MergeCandidate } from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import { fmtDateShort } from "@/utils/datetime";

type LinkStatus = "any" | "linked" | "unlinked";
type MissingFlagKey =
  | "missing_phone"
  | "missing_email"
  | "missing_address"
  | "missing_dob"
  | "missing_account";

const linkStatusOptions = [
  { label: "Any", value: "any" },
  { label: "Linked", value: "linked" },
  { label: "Not Linked", value: "unlinked" },
];

const missingFlags: { key: MissingFlagKey; label: string }[] = [
  { key: "missing_phone", label: "Missing Phone" },
  { key: "missing_email", label: "Missing Email" },
  { key: "missing_address", label: "Missing Address" },
  { key: "missing_dob", label: "Missing Date of Birth" },
  { key: "missing_account", label: "Missing Account Link" },
];

const linkStatus = ref<LinkStatus>("any");
const flags = reactive<Record<MissingFlagKey, boolean>>({
  missing_phone: false,
  missing_email: false,
  missing_address: false,
  missing_dob: false,
  missing_account: false,
});
const includeDriverOnly = ref(false);

const rows = ref<AuditMemberRow[]>([]);
const loading = ref(false);
const loadError = ref("");
const page = ref(1);
const perPage = 25;
const total = ref<number | null>(null);
const selected = ref<AuditMemberRow[]>([]);
const mergeDialogVisible = ref(false);

watch(selected, (val) => {
  if (val.length > 2) {
    selected.value = val.slice(-2);
  }
});

function resetFilters() {
  linkStatus.value = "any";
  for (const f of missingFlags) flags[f.key] = false;
  includeDriverOnly.value = false;
}

const formatDate = fmtDateShort;

/** Adapts an audit row (which has no per-account role) into the minimal shape MergeMemberDialog needs. */
function toMergeCandidate(m: AuditMemberRow): MergeCandidate {
  return {
    id: m.id,
    member_type: m.is_entity ? "entity" : "insured",
    company_name: m.is_entity ? m.name : null,
    first_name: m.is_entity ? null : m.name,
    last_name: null,
    accounts: Array.from({ length: m.account_count }, () => ({
      customer_code: "",
      name: "",
      member_type: "",
    })),
  };
}

function onMerged() {
  selected.value = [];
  void load();
}

async function load() {
  loading.value = true;
  loadError.value = "";
  try {
    const result = await membersApi.audit({
      link_status: linkStatus.value,
      ...flags,
      include_driver_only: includeDriverOnly.value,
      page: page.value,
      per_page: perPage,
    });
    rows.value = result.members;
    total.value = result.total;
  } catch (e) {
    rows.value = [];
    total.value = null;
    loadError.value =
      e instanceof Error && e.message
        ? e.message
        : "Failed to load member audit results. Please try again.";
  } finally {
    loading.value = false;
  }
}

function onPage(event: { page: number }) {
  page.value = event.page + 1;
  void load();
}

watch([linkStatus, flags, includeDriverOnly], () => {
  page.value = 1;
  void load();
});

onMounted(load);
</script>

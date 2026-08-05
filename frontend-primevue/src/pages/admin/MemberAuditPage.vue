<template>
  <div class="space-y-5">
    <!-- Header -->
    <div>
      <h2 class="text-xl font-semibold text-surface-900 m-0">Member Audit</h2>
      <p class="text-sm text-surface-500 m-0 mt-0.5">
        Data-quality checks — account/Google links and missing contact info.
      </p>
    </div>

    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab v-for="f in filters" :key="f.key" :value="f.key">
          {{ f.label }}
          <span
            v-if="counts[f.key] !== null"
            class="ml-2 px-1.5 py-0.5 rounded-full text-xs font-semibold bg-orange-100 text-orange-700"
            >{{ counts[f.key] }}</span
          >
        </Tab>
      </TabList>

      <TabPanels>
        <TabPanel v-for="f in filters" :key="f.key" :value="f.key">
          <div class="mt-4">
            <p class="text-sm text-surface-500 m-0 mb-3">{{ f.description }}</p>
            <DataTable
              :value="rows"
              :loading="loading"
              size="small"
              row-hover
              striped-rows
              paginator
              :rows="perPage"
              :total-records="counts[f.key] ?? 0"
              :lazy="true"
              :first="(page - 1) * perPage"
              @page="onPage"
            >
              <Column header="Name">
                <template #body="{ data }: { data: AuditMemberRow }">
                  <RouterLink
                    :to="`/members/${data.id}`"
                    class="text-sm font-semibold text-primary hover:underline"
                    >{{ data.name }}</RouterLink
                  >
                  <Tag v-if="data.is_entity" value="Entity" severity="warn" class="text-xs! ml-2" />
                </template>
              </Column>
              <Column header="Phone" style="width: 150px">
                <template #body="{ data }: { data: AuditMemberRow }">
                  <span v-if="data.has_phone" class="text-sm text-surface-700">{{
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
              <Column header="Address" style="width: 120px">
                <template #body="{ data }: { data: AuditMemberRow }">
                  <Tag
                    :value="data.has_address ? 'On file' : 'Missing'"
                    :severity="data.has_address ? 'success' : 'secondary'"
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
              <Column header="Accounts" style="width: 100px">
                <template #body="{ data }: { data: AuditMemberRow }">
                  <span class="text-sm text-surface-700">{{ data.account_count }}</span>
                </template>
              </Column>
              <Column header="Created" style="width: 120px">
                <template #body="{ data }: { data: AuditMemberRow }">
                  <span class="text-sm text-surface-500">{{ formatDate(data.created_at) }}</span>
                </template>
              </Column>
              <template #empty>
                <div class="text-center py-10 text-sm text-surface-400">
                  {{ loading ? "Loading…" : "No members found — everything is linked." }}
                </div>
              </template>
            </DataTable>
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, onMounted } from "vue";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Tag from "primevue/tag";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import { clientsApi, type AuditMemberRow } from "@/services/clientsApi";

type FilterKey = "no_account" | "no_google" | "no_phone" | "no_email" | "no_address";

const filters: { key: FilterKey; label: string; description: string }[] = [
  {
    key: "no_account",
    label: "Missing Account Link",
    description:
      "Global Member records with no currently-active link to any account. These may be leftover records from a merge, an unlinked import, or an accidental removal.",
  },
  {
    key: "no_google",
    label: "Missing Google Contact",
    description:
      "Global Member records not yet linked to a synced Google contact. Link them from the Member Detail page to keep contact info in sync.",
  },
  {
    key: "no_phone",
    label: "Missing Phone",
    description: "Actively-linked members with no phone number on file.",
  },
  {
    key: "no_email",
    label: "Missing Email",
    description: "Actively-linked members with no email address on file.",
  },
  {
    key: "no_address",
    label: "Missing Address",
    description: "Actively-linked members with no mailing address on file.",
  },
];

const activeTab = ref<FilterKey>("no_account");
const rows = ref<AuditMemberRow[]>([]);
const loading = ref(false);
const page = ref(1);
const perPage = 25;
const counts = ref<Record<FilterKey, number | null>>({
  no_account: null,
  no_google: null,
  no_phone: null,
  no_email: null,
  no_address: null,
});

function formatDate(date: string | null): string {
  if (!date) return "—";
  return new Date(date).toLocaleDateString("en-CA");
}

async function load() {
  loading.value = true;
  try {
    const result = await clientsApi.auditMembers({
      filter: activeTab.value,
      page: page.value,
      per_page: perPage,
    });
    rows.value = result.members;
    counts.value[activeTab.value] = result.total;
  } catch {
    rows.value = [];
  } finally {
    loading.value = false;
  }
}

function onPage(event: { page: number }) {
  page.value = event.page + 1;
  void load();
}

watch(activeTab, () => {
  page.value = 1;
  void load();
});

onMounted(load);
</script>

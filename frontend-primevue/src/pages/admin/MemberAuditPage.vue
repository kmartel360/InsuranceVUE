<template>
  <div class="space-y-5">
    <!-- Header -->
    <div>
      <h2 class="text-xl font-semibold text-surface-900 m-0">Member Audit</h2>
      <p class="text-sm text-surface-500 m-0 mt-0.5">
        Data-quality checks — members missing an account link or a Google contact link.
      </p>
    </div>

    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="no_account">
          Missing Account Link
          <span
            v-if="counts.no_account !== null"
            class="ml-2 px-1.5 py-0.5 rounded-full text-xs font-semibold bg-orange-100 text-orange-700"
            >{{ counts.no_account }}</span
          >
        </Tab>
        <Tab value="no_google">
          Missing Google Contact
          <span
            v-if="counts.no_google !== null"
            class="ml-2 px-1.5 py-0.5 rounded-full text-xs font-semibold bg-orange-100 text-orange-700"
            >{{ counts.no_google }}</span
          >
        </Tab>
      </TabList>

      <TabPanels>
        <TabPanel value="no_account">
          <div class="mt-4">
            <p class="text-sm text-surface-500 m-0 mb-3">
              Global Member records with no currently-active link to any account. These may be
              leftover records from a merge, an unlinked import, or an accidental removal.
            </p>
            <DataTable
              :value="rows"
              :loading="loading"
              size="small"
              row-hover
              striped-rows
              paginator
              :rows="perPage"
              :total-records="counts.no_account ?? 0"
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
                  <Tag
                    v-if="data.is_entity"
                    value="Entity"
                    severity="warn"
                    class="text-xs! ml-2"
                  />
                </template>
              </Column>
              <Column header="Phone" style="width: 180px">
                <template #body="{ data }: { data: AuditMemberRow }">
                  <span class="text-sm text-surface-700">{{ data.phones[0]?.number || "—" }}</span>
                </template>
              </Column>
              <Column header="Email" style="width: 220px">
                <template #body="{ data }: { data: AuditMemberRow }">
                  <span class="text-sm text-surface-700">{{ data.emails[0]?.email || "—" }}</span>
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

        <TabPanel value="no_google">
          <div class="mt-4">
            <p class="text-sm text-surface-500 m-0 mb-3">
              Global Member records not yet linked to a synced Google contact. Link them from the
              Member Detail page to keep contact info in sync.
            </p>
            <DataTable
              :value="rows"
              :loading="loading"
              size="small"
              row-hover
              striped-rows
              paginator
              :rows="perPage"
              :total-records="counts.no_google ?? 0"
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
                  <Tag
                    v-if="data.is_entity"
                    value="Entity"
                    severity="warn"
                    class="text-xs! ml-2"
                  />
                </template>
              </Column>
              <Column header="Phone" style="width: 180px">
                <template #body="{ data }: { data: AuditMemberRow }">
                  <span class="text-sm text-surface-700">{{ data.phones[0]?.number || "—" }}</span>
                </template>
              </Column>
              <Column header="Email" style="width: 220px">
                <template #body="{ data }: { data: AuditMemberRow }">
                  <span class="text-sm text-surface-700">{{ data.emails[0]?.email || "—" }}</span>
                </template>
              </Column>
              <Column header="Accounts" style="width: 110px">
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

const activeTab = ref<"no_account" | "no_google">("no_account");
const rows = ref<AuditMemberRow[]>([]);
const loading = ref(false);
const page = ref(1);
const perPage = 25;
const counts = ref<{ no_account: number | null; no_google: number | null }>({
  no_account: null,
  no_google: null,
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

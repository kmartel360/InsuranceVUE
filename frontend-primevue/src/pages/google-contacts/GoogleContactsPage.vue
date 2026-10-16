<template>
  <div class="flex flex-col gap-5">
    <!-- ── Header ─────────────────────────────────────────────────────────── -->
    <div class="flex items-start justify-between gap-3 flex-wrap">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Google Contacts</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Sync contacts from Google and link them to your clients
        </p>
      </div>
      <div class="flex items-center gap-2 flex-wrap">
        <Button
          v-if="!gcalConnected"
          label="Connect Google Account"
          icon="pi pi-google"
          severity="secondary"
          size="small"
          @click="goConnectGoogle"
        />
        <template v-else>
          <span class="text-xs text-surface-500 flex items-center gap-1">
            <i class="pi pi-google text-green-600" />
            {{ gcalEmail }}
          </span>
          <Button
            label="Sync Contacts"
            icon="pi pi-refresh"
            size="small"
            :loading="syncing"
            @click="syncContacts"
          />
        </template>
      </div>
    </div>

    <!-- ── Not connected banner ───────────────────────────────────────────── -->
    <div
      v-if="!gcalConnected"
      class="flex items-center gap-4 p-4 bg-blue-50 rounded-lg border border-blue-200"
    >
      <i class="pi pi-info-circle text-blue-600 text-xl shrink-0" />
      <div class="flex-1">
        <p class="text-sm font-semibold text-blue-900 m-0">Google account not connected</p>
        <p class="text-sm text-blue-700 m-0 mt-0.5">
          Go to Account Settings → Integrations to connect your Google account. Once connected,
          come back here to sync contacts.
        </p>
      </div>
      <Button label="Go to Account Settings" size="small" severity="secondary" @click="goConnectGoogle" />
    </div>

    <!-- ── KPI cards ──────────────────────────────────────────────────────── -->
    <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
      <Card v-for="stat in stats" :key="stat.label" class="shadow-sm!">
        <template #content>
          <div class="text-xs uppercase tracking-wide text-surface-400">{{ stat.label }}</div>
          <div class="text-2xl font-bold mt-1" :class="stat.color">{{ stat.value }}</div>
        </template>
      </Card>
    </div>

    <!-- ── Filters ────────────────────────────────────────────────────────── -->
    <Card class="shadow-sm!">
      <template #content>
        <div class="flex flex-wrap items-center gap-3">
          <div class="flex rounded-lg overflow-hidden border border-surface-200">
            <button
              v-for="tab in statusTabs"
              :key="tab.value"
              class="px-3 py-1.5 text-sm transition-colors"
              :class="
                activeStatus === tab.value
                  ? 'bg-primary text-white font-semibold'
                  : 'bg-white text-surface-600 hover:bg-surface-50'
              "
              @click="setStatus(tab.value)"
            >
              {{ tab.label }}
              <span
                class="ml-1.5 text-xs rounded-full px-1.5 py-0.5"
                :class="
                  activeStatus === tab.value
                    ? 'bg-white/20 text-white'
                    : 'bg-surface-100 text-surface-500'
                "
                >{{ tab.count }}</span
              >
            </button>
          </div>
          <div class="flex-1 min-w-48">
            <InputText
              v-model="searchQuery"
              placeholder="Search name, email, org…"
              class="w-full"
              size="small"
              @input="onSearchInput"
            />
          </div>
        </div>
      </template>
    </Card>

    <!-- ── Main table ─────────────────────────────────────────────────────── -->
    <Card class="shadow-sm!">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
          >Contacts</span
        >
        <span class="text-xs text-surface-400 font-normal ml-2">{{ totalContacts }} total</span>
      </template>
      <template #content>
        <DataTable
          :value="contacts"
          :loading="loading"
          size="small"
          lazy
          paginator
          :rows="PER_PAGE"
          :total-records="totalContacts"
          row-hover
          data-key="id"
          v-model:expanded-rows="expandedRows"
          @page="onPage"
        >
          <template #empty>
            <div class="text-center py-12 text-surface-400">
              <i class="pi pi-address-book text-5xl block mb-3 opacity-25" />
              <p v-if="!gcalConnected" class="text-sm">Connect your Google account first</p>
              <p v-else-if="allCounts.total === 0" class="text-sm">
                No contacts synced yet — click <strong>Sync Contacts</strong>
              </p>
              <p v-else class="text-sm">No contacts match your filters</p>
            </div>
          </template>

          <!-- Expand -->
          <Column expander style="width: 2.5rem" />

          <!-- Avatar + Name -->
          <Column header="Contact" style="min-width: 200px">
            <template #body="{ data }">
              <div class="flex items-center gap-2.5">
                <Avatar v-if="data.photo_url" :image="data.photo_url" shape="circle" />
                <Avatar
                  v-else
                  :label="avatarInitials(data)"
                  shape="circle"
                  class="!bg-primary/10 !text-primary font-bold text-xs shrink-0"
                />
                <div class="min-w-0">
                  <div class="text-sm font-semibold text-surface-900 truncate">
                    {{ data.display_name || "(no name)" }}
                  </div>
                  <div v-if="data.organization" class="text-xs text-surface-500 truncate">
                    {{ data.organization }}
                  </div>
                </div>
              </div>
            </template>
          </Column>

          <!-- Email -->
          <Column header="Email" style="min-width: 180px">
            <template #body="{ data }">
              <div v-if="data.emails.length">
                <div class="text-sm text-surface-700 truncate">{{ data.emails[0].value }}</div>
                <div v-if="data.emails.length > 1" class="text-xs text-surface-400">
                  +{{ data.emails.length - 1 }} more
                </div>
              </div>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>

          <!-- Phone -->
          <Column header="Phone" style="min-width: 130px">
            <template #body="{ data }">
              <span v-if="data.phone_numbers.length" class="text-sm text-surface-700">
                {{ data.phone_numbers[0].value }}
              </span>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>

          <!-- Status -->
          <Column header="Status" style="width: 110px">
            <template #body="{ data }">
              <Tag
                :severity="statusSeverity(data.match_status)"
                :value="statusLabel(data.match_status)"
              />
            </template>
          </Column>

          <!-- Match score — sortable header -->
          <Column style="width: 90px">
            <template #header>
              <button
                class="flex items-center gap-1 text-xs font-semibold text-surface-500 uppercase tracking-wider hover:text-primary transition-colors"
                @click="toggleSort"
              >
                Score
                <i
                  class="pi text-xs"
                  :class="
                    sortField === 'match_score'
                      ? sortOrder === 'desc'
                        ? 'pi-sort-amount-down text-primary'
                        : 'pi-sort-amount-up text-primary'
                      : 'pi-sort-alt text-surface-300'
                  "
                />
              </button>
            </template>
            <template #body="{ data }">
              <span
                v-if="data.match_score !== null"
                class="text-sm font-semibold"
                :class="scoreColor(data.match_score)"
              >
                {{ Math.round(data.match_score * 100) }}%
              </span>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>

          <!-- Linked / potential client -->
          <Column header="Match" style="min-width: 160px">
            <template #body="{ data }">
              <!-- Approved: show linked client as link -->
              <RouterLink
                v-if="data.matched_client_id"
                :to="`/accounts/${data.matched_client_id}`"
                class="text-sm text-primary hover:underline font-semibold"
              >
                {{ data.matched_client_name }}
              </RouterLink>
              <!-- Pending with best candidate name -->
              <span
                v-else-if="data.match_status === 'pending' && data.best_candidate_name"
                class="text-xs text-surface-500 flex items-center gap-1"
              >
                <i class="pi pi-arrow-right text-surface-400" />
                {{ data.best_candidate_name }}
              </span>
              <!-- Pending with score but no candidate name yet -->
              <span v-else-if="data.match_score !== null" class="text-xs text-surface-400">
                Score computed
              </span>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>

          <!-- Actions -->
          <Column header="" style="width: 160px">
            <template #body="{ data }">
              <div class="flex gap-0.5">
                <Button
                  v-if="data.match_status === 'approved'"
                  icon="pi pi-sync"
                  text
                  rounded
                  size="small"
                  severity="success"
                  v-tooltip.top="'Sync / update contact'"
                  @click="openSyncDialog(data)"
                />
                <Button
                  icon="pi pi-link"
                  text
                  rounded
                  size="small"
                  severity="primary"
                  v-tooltip.top="
                    data.match_status === 'approved' ? 'Re-link client' : 'Find matching client'
                  "
                  @click="openLinkDialog(data)"
                />
                <Button
                  v-if="data.match_status !== 'rejected'"
                  icon="pi pi-ban"
                  text
                  rounded
                  size="small"
                  severity="secondary"
                  v-tooltip.top="'No match — skip'"
                  @click="rejectContact(data)"
                />
                <Button
                  v-if="data.match_status !== 'pending'"
                  icon="pi pi-replay"
                  text
                  rounded
                  size="small"
                  severity="secondary"
                  v-tooltip.top="'Reset to pending'"
                  @click="resetContact(data)"
                />
                <Button
                  icon="pi pi-trash"
                  text
                  rounded
                  size="small"
                  severity="danger"
                  v-tooltip.top="'Remove from list'"
                  @click="removeContact(data)"
                />
              </div>
            </template>
          </Column>

          <!-- Expanded detail row -->
          <template #expansion="{ data }">
            <div class="px-6 py-4 bg-surface-50 border-t border-surface-200">
              <div class="grid grid-cols-1 md:grid-cols-3 gap-6 text-xs">
                <div>
                  <p class="font-semibold text-surface-500 uppercase tracking-wider mb-2">
                    All Emails
                  </p>
                  <div
                    v-for="e in data.emails"
                    :key="e.value"
                    class="flex items-center gap-2 mb-1.5"
                  >
                    <span
                      class="bg-surface-200 text-surface-600 px-1.5 py-0.5 rounded capitalize text-xs w-16 text-center shrink-0"
                    >
                      {{ e.type || "other" }}
                    </span>
                    <span class="text-surface-700">{{ e.value }}</span>
                  </div>
                  <p v-if="!data.emails.length" class="text-surface-300 italic">No emails</p>
                </div>
                <div>
                  <p class="font-semibold text-surface-500 uppercase tracking-wider mb-2">
                    All Phones
                  </p>
                  <div
                    v-for="p in data.phone_numbers"
                    :key="p.value"
                    class="flex items-center gap-2 mb-1.5"
                  >
                    <span
                      class="bg-surface-200 text-surface-600 px-1.5 py-0.5 rounded capitalize text-xs w-16 text-center shrink-0"
                    >
                      {{ p.type || "other" }}
                    </span>
                    <span class="text-surface-700">{{ p.value }}</span>
                  </div>
                  <p v-if="!data.phone_numbers.length" class="text-surface-300 italic">No phones</p>
                </div>
                <div>
                  <p class="font-semibold text-surface-500 uppercase tracking-wider mb-2">
                    Details
                  </p>
                  <div v-if="data.organization" class="mb-1.5">
                    <span class="text-surface-400">Company: </span>
                    <span class="text-surface-700">{{ data.organization }}</span>
                  </div>
                  <div class="mb-1.5">
                    <span class="text-surface-400">Synced: </span>
                    <span class="text-surface-700">{{
                      data.synced_at ? formatDate(data.synced_at) : "Never"
                    }}</span>
                  </div>
                  <div v-if="data.match_score !== null">
                    <span class="text-surface-400">Best score: </span>
                    <span class="text-surface-700"
                      >{{ Math.round((data.match_score ?? 0) * 100) }}%</span
                    >
                  </div>
                </div>
              </div>
            </div>
          </template>
        </DataTable>
      </template>
    </Card>

    <!-- ── Sync / Update Dialog ─────────────────────────────────────────────── -->
    <GoogleContactSyncDialog
      v-model="syncDialogVisible"
      :contact="syncDialogContact"
      @synced="onContactSynced"
    />

    <!-- ── Link Dialog (step 1: pick client → step 2: review data) ─────────── -->
    <GoogleContactLinkDialog
      v-model="linkDialogVisible"
      :contact="linkDialogContact"
      @linked="onContactLinked"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Avatar from "primevue/avatar";
import { googleContactsApi, type GoogleContact } from "@/services/googleContactsApi";
import { googleCalendarApi } from "@/services/googleCalendarApi";
import GoogleContactSyncDialog from "@/components/contacts/GoogleContactSyncDialog.vue";
import GoogleContactLinkDialog from "@/components/contacts/GoogleContactLinkDialog.vue";

const toast = useToast();
const confirm = useConfirm();
const router = useRouter();

// ── Google account state ──────────────────────────────────────────────────────
const gcalConnected = ref(false);
const gcalEmail = ref<string | null>(null);

async function checkGcalStatus() {
  try {
    // Use localStorage cache first (same pattern as ActivitiesPage)
    const cached = localStorage.getItem("gcal_state");
    if (cached) {
      const { connected, email } = JSON.parse(cached);
      gcalConnected.value = !!connected;
      gcalEmail.value = email ?? null;
    }
    const r = await googleCalendarApi.getStatus();
    gcalConnected.value = r.data.data.connected;
    gcalEmail.value = r.data.data.email ?? null;
  } catch {
    /* non-critical */
  }
}

function goConnectGoogle() {
  router.push("/account-settings?tab=integrations");
}

// ── Table state ───────────────────────────────────────────────────────────────
const contacts = ref<GoogleContact[]>([]);
const totalContacts = ref(0);
const loading = ref(false);
const syncing = ref(false);
const currentPage = ref(1);
const PER_PAGE = 50;
const expandedRows = ref({});

const activeStatus = ref<"all" | "pending" | "approved" | "rejected">("all");
const searchQuery = ref("");
const sortField = ref<"name" | "match_score">("name");
const sortOrder = ref<"asc" | "desc">("asc");
let searchTimer: ReturnType<typeof setTimeout> | null = null;

function toggleSort() {
  if (sortField.value === "match_score") {
    sortOrder.value = sortOrder.value === "desc" ? "asc" : "desc";
  } else {
    sortField.value = "match_score";
    sortOrder.value = "desc";
  }
  loadContacts(1);
}

function scoreColor(score: number): string {
  if (score >= 0.85) return "text-emerald-600";
  if (score >= 0.65) return "text-amber-600";
  return "text-surface-500";
}

// ── Counts for tab badges ─────────────────────────────────────────────────────
const allCounts = ref({ total: 0, pending: 0, approved: 0, rejected: 0 });

const statusTabs = computed(() => [
  { label: "All", value: "all" as const, count: allCounts.value.total },
  { label: "Pending", value: "pending" as const, count: allCounts.value.pending },
  { label: "Approved", value: "approved" as const, count: allCounts.value.approved },
  { label: "Rejected", value: "rejected" as const, count: allCounts.value.rejected },
]);

const stats = computed(() => [
  { label: "Total Synced", value: allCounts.value.total, color: "text-primary" },
  { label: "Pending", value: allCounts.value.pending, color: "text-surface-700" },
  { label: "Approved", value: allCounts.value.approved, color: "text-emerald-600" },
  { label: "No Match", value: allCounts.value.rejected, color: "text-surface-400" },
]);

async function loadCounts() {
  try {
    // Load all contacts briefly to compute per-status counts
    const full = await googleContactsApi.list({ status: "all", per_page: 1000 });
    const all = full.data.data.contacts;
    allCounts.value = {
      total: all.length,
      pending: all.filter((c) => c.match_status === "pending").length,
      approved: all.filter((c) => c.match_status === "approved").length,
      rejected: all.filter((c) => c.match_status === "rejected").length,
    };
  } catch {
    /* non-critical */
  }
}

// ── Load contacts ─────────────────────────────────────────────────────────────
async function loadContacts(page = 1) {
  loading.value = true;
  currentPage.value = page;
  try {
    const params: Parameters<typeof googleContactsApi.list>[0] = {
      status: activeStatus.value,
      page,
      per_page: PER_PAGE,
      sort: sortField.value,
      order: sortOrder.value,
    };
    if (searchQuery.value) params.search = searchQuery.value;
    const r = await googleContactsApi.list(params);
    contacts.value = r.data.data.contacts;
    totalContacts.value = r.data.data.total;
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load contacts",
      life: 3000,
    });
  } finally {
    loading.value = false;
  }
}

function setStatus(s: typeof activeStatus.value) {
  activeStatus.value = s;
  loadContacts(1);
}

function onPage(event: { page: number }) {
  loadContacts(event.page + 1);
}

function onSearchInput() {
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(() => loadContacts(1), 350);
}

// ── Sync ──────────────────────────────────────────────────────────────────────
async function syncContacts() {
  syncing.value = true;
  try {
    const r = await googleContactsApi.sync();
    const { created, updated, deleted, unlinked_members } = r.data.data;
    const parts = [`${created} new contact${created !== 1 ? "s" : ""}`, `${updated} updated`];
    if (deleted > 0) parts.push(`${deleted} removed (deleted on Google)`);
    if (unlinked_members > 0) {
      parts.push(`${unlinked_members} member${unlinked_members !== 1 ? "s" : ""} unlinked`);
    }
    toast.add({
      severity: unlinked_members > 0 ? "warn" : "success",
      summary: "Synced",
      detail: parts.join(", "),
      life: unlinked_members > 0 ? 7000 : 4000,
    });
    await Promise.all([loadContacts(1), loadCounts()]);
  } catch (err: unknown) {
    const errData = (err as { response?: { data?: { error?: string; message?: string } } })
      ?.response?.data;
    if (errData?.error === "REAUTH_REQUIRED") {
      toast.add({
        severity: "warn",
        summary: "Google Re-authorization Required",
        detail:
          errData?.message ||
          "Please disconnect and reconnect your Google account to grant Contacts access.",
        life: 10000,
      });
    } else {
      toast.add({
        severity: "error",
        summary: "Sync Failed",
        detail: "Could not sync Google Contacts",
        life: 4000,
      });
    }
  } finally {
    syncing.value = false;
  }
}

// ── Sync dialog ───────────────────────────────────────────────────────────────
const syncDialogVisible = ref(false);
const syncDialogContact = ref<GoogleContact | null>(null);

function openSyncDialog(contact: GoogleContact) {
  syncDialogContact.value = contact;
  syncDialogVisible.value = true;
}

async function onContactSynced(updatedContact: GoogleContact) {
  // Refresh the row in place so the list reflects the latest data
  const idx = contacts.value.findIndex((c) => c.id === updatedContact.id);
  if (idx !== -1) contacts.value[idx] = updatedContact;
  await loadCounts();
}

// ── Link dialog ───────────────────────────────────────────────────────────────
const linkDialogVisible = ref(false);
const linkDialogContact = ref<GoogleContact | null>(null);

function openLinkDialog(contact: GoogleContact) {
  linkDialogContact.value = contact;
  linkDialogVisible.value = true;
}

async function onContactLinked(updatedContact: GoogleContact) {
  const idx = contacts.value.findIndex((c) => c.id === updatedContact.id);
  if (idx !== -1) contacts.value[idx] = updatedContact;
  await loadCounts();
}

// ── Status actions ────────────────────────────────────────────────────────────
async function rejectContact(contact: GoogleContact) {
  try {
    await googleContactsApi.reject(contact.id);
    toast.add({
      severity: "info",
      summary: "Skipped",
      detail: "Contact marked as no match",
      life: 3000,
    });
    await Promise.all([loadContacts(currentPage.value), loadCounts()]);
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to update contact",
      life: 3000,
    });
  }
}

async function resetContact(contact: GoogleContact) {
  try {
    await googleContactsApi.reset(contact.id);
    await Promise.all([loadContacts(currentPage.value), loadCounts()]);
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to reset contact",
      life: 3000,
    });
  }
}

async function removeContact(contact: GoogleContact) {
  confirm.require({
    message: `Remove "${contact.display_name || "this contact"}" from the sync list?`,
    header: "Remove Contact",
    icon: "pi pi-exclamation-triangle",
    acceptClass: "p-button-danger",
    accept: async () => {
      try {
        await googleContactsApi.remove(contact.id);
        toast.add({ severity: "info", summary: "Removed", detail: "Contact removed", life: 3000 });
        await Promise.all([loadContacts(currentPage.value), loadCounts()]);
      } catch {
        toast.add({
          severity: "error",
          summary: "Error",
          detail: "Failed to remove contact",
          life: 3000,
        });
      }
    },
  });
}

// ── Helpers ───────────────────────────────────────────────────────────────────
function avatarInitials(c: GoogleContact): string {
  if (c.given_name && c.family_name) return (c.given_name[0] + c.family_name[0]).toUpperCase();
  if (c.display_name) return c.display_name.slice(0, 2).toUpperCase();
  return "?";
}

function statusLabel(s: string) {
  return (
    ({ pending: "Pending", approved: "Approved", rejected: "No Match" } as Record<string, string>)[
      s
    ] ?? s
  );
}

function statusSeverity(s: string): "warn" | "success" | "secondary" {
  return (
    (
      { pending: "warn", approved: "success", rejected: "secondary" } as Record<
        string,
        "warn" | "success" | "secondary"
      >
    )[s] ?? "secondary"
  );
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

// ── Init ──────────────────────────────────────────────────────────────────────
onMounted(async () => {
  await checkGcalStatus();
  await Promise.all([loadContacts(), loadCounts()]);
});
</script>

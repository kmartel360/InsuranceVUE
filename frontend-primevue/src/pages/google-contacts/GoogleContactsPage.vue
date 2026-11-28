<template>
  <div class="space-y-4">
    <!-- ── Header ─────────────────────────────────────────────────────────── -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">Google Contacts</h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          Sync contacts from Google and link them to your clients
        </p>
      </div>
      <div class="flex items-center gap-2 flex-wrap shrink-0">
        <Button
          v-if="!gcalConnected"
          label="Connect Google Account"
          icon="pi pi-google"
          severity="secondary"
          outlined
          size="small"
          @click="goConnectGoogle"
        />
        <template v-else>
          <span
            class="inline-flex items-center gap-1.5 rounded-[2px] border border-emerald-200 bg-emerald-50 px-2 py-1 text-xs font-medium text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300"
          >
            <span class="h-1.5 w-1.5 shrink-0 rounded-none bg-emerald-600" />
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
    </header>

    <!-- ── Not connected banner ───────────────────────────────────────────── -->
    <div v-if="!gcalConnected" class="im-alert-bar">
      <div class="flex items-center gap-2 min-w-0">
        <span class="h-1.5 w-1.5 shrink-0 rounded-none bg-amber-500" />
        <span>
          <strong class="font-semibold">Google account not connected:</strong>
          Go to Account Settings &rarr; Integrations to connect your Google account, then return
          here to sync contacts.
        </span>
      </div>
      <Button
        label="Go to Account Settings"
        size="small"
        severity="secondary"
        outlined
        class="shrink-0"
        @click="goConnectGoogle"
      />
    </div>

    <!-- ── Joined Hairline KPI Strip ──────────────────────────────────────── -->
    <section aria-label="Contact sync summary" class="im-kpi-strip grid-cols-2 md:grid-cols-4">
      <div v-for="stat in stats" :key="stat.label" class="im-kpi-cell">
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            {{ stat.label }}
          </span>
          <span class="h-1.5 w-1.5 shrink-0 rounded-none" :class="stat.dot" />
        </div>
        <div
          class="mt-1 text-2xl font-bold tracking-tight tabular-nums"
          :class="stat.color"
        >
          {{ stat.value }}
        </div>
      </div>
    </section>

    <!-- ── Unified Contacts Ledger Panel (Filters + Table) ────────────────── -->
    <section class="im-panel overflow-hidden">
      <!-- Single-Row Filter Toolbar -->
      <div
        class="flex flex-wrap items-center justify-between gap-3 border-b border-surface-200 bg-surface-50 px-4 py-2.5"
      >
        <div
          class="flex flex-wrap items-center gap-1.5"
          role="group"
          aria-label="Filter contact match status"
        >
          <button
            v-for="tab in statusTabs"
            :key="tab.value"
            type="button"
            class="inline-flex items-center gap-1.5 rounded-[2px] border px-2 py-1 text-xs font-medium transition-colors cursor-pointer"
            :class="
              activeStatus === tab.value
                ? 'border-navy-900 bg-navy-900 text-white font-semibold dark:border-surface-0 dark:bg-surface-0 dark:text-surface-900'
                : 'border-surface-200 bg-surface-0 text-surface-700 hover:bg-surface-100 hover:text-surface-900'
            "
            @click="setStatus(tab.value)"
          >
            <span>{{ tab.label }}</span>
            <span
              class="rounded-[2px] px-1 py-0.5 text-[10px] leading-none font-semibold tabular-nums"
              :class="
                activeStatus === tab.value
                  ? 'bg-white/20 text-white dark:bg-surface-900/20 dark:text-surface-900'
                  : 'border border-surface-200 bg-surface-50 text-surface-600'
              "
            >
              {{ tab.count }}
            </span>
          </button>
        </div>

        <div class="flex items-center gap-3 flex-1 sm:flex-initial justify-end">
          <InputText
            v-model="searchQuery"
            placeholder="Search name, email, org…"
            class="w-full sm:w-64"
            size="small"
            aria-label="Search Google contacts"
            @input="onSearchInput"
          />
          <span class="text-xs text-surface-500 tabular-nums shrink-0">
            {{ totalContacts }} total
          </span>
        </div>
      </div>

      <!-- DataTable -->
      <DataTable
        :value="contacts"
        :loading="loading"
        size="small"
        lazy
        paginator
        :rows="PER_PAGE"
        :total-records="totalContacts"
        row-hover
        striped-rows
        data-key="id"
        v-model:expanded-rows="expandedRows"
        @page="onPage"
      >
        <template #empty>
          <div class="text-center py-12 text-surface-400">
            <i class="pi pi-address-book text-3xl block mb-3 opacity-30" />
            <p v-if="!gcalConnected" class="m-0 text-sm text-surface-500">
              Connect your Google account first
            </p>
            <p v-else-if="allCounts.total === 0" class="m-0 text-sm text-surface-500">
              No contacts synced yet &mdash; click <strong>Sync Contacts</strong>
            </p>
            <p v-else class="m-0 text-sm text-surface-500">No contacts match your filters</p>
          </div>
        </template>

        <!-- Expand -->
        <Column expander style="width: 2.5rem" />

        <!-- Avatar + Name -->
        <Column header="Contact">
          <template #body="{ data }">
            <div class="flex items-center gap-2.5 min-w-0">
              <img
                v-if="data.photo_url"
                :src="data.photo_url"
                :alt="data.display_name || 'Contact avatar'"
                class="h-8 w-8 shrink-0 rounded-[2px] border border-surface-200 object-cover"
              />
              <div
                v-else
                class="flex h-8 w-8 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50 text-xs font-bold text-surface-700"
              >
                {{ avatarInitials(data) }}
              </div>
              <div class="min-w-0">
                <div class="text-sm font-semibold text-surface-900 truncate">
                  {{ data.display_name || "(no name)" }}
                </div>
                <div v-if="data.organization" class="text-xs text-surface-500 truncate">
                  {{ data.organization }}
                </div>
                <div
                  v-if="data.emails.length || data.phone_numbers.length"
                  class="md:hidden text-[11px] text-surface-500 truncate tabular-nums"
                >
                  {{ data.emails[0]?.value || data.phone_numbers[0]?.value }}
                </div>
              </div>
            </div>
          </template>
        </Column>

        <!-- Email -->
        <Column
          header="Email"
          header-class="hidden md:table-cell"
          body-class="hidden md:table-cell"
          style="min-width: 180px"
        >
          <template #body="{ data }">
            <div v-if="data.emails.length">
              <div class="text-sm text-surface-700 truncate">{{ data.emails[0].value }}</div>
              <div v-if="data.emails.length > 1" class="text-xs text-surface-400 tabular-nums">
                +{{ data.emails.length - 1 }} more
              </div>
            </div>
            <span v-else class="text-surface-300">—</span>
          </template>
        </Column>

        <!-- Phone -->
        <Column
          header="Phone"
          header-class="hidden lg:table-cell"
          body-class="hidden lg:table-cell"
          style="min-width: 130px"
        >
          <template #body="{ data }">
            <span v-if="data.phone_numbers.length" class="text-sm text-surface-700 tabular-nums">
              {{ data.phone_numbers[0].value }}
            </span>
            <span v-else class="text-surface-300">—</span>
          </template>
        </Column>

        <!-- Status -->
        <Column header="Status" style="width: 100px">
          <template #body="{ data }">
            <Tag
              :severity="statusSeverity(data.match_status)"
              :value="statusLabel(data.match_status)"
            />
          </template>
        </Column>

        <!-- Match score — sortable header -->
        <Column
          style="width: 95px"
          header-class="hidden lg:table-cell text-right"
          body-class="hidden lg:table-cell"
        >
          <template #header>
            <button
              type="button"
              class="ml-auto flex items-center gap-1 border-none bg-transparent p-0 text-[11px] font-semibold text-surface-500 uppercase tracking-wider hover:text-surface-900 transition-colors cursor-pointer"
              @click="toggleSort"
            >
              Score
              <i
                class="pi text-xs"
                :class="
                  sortField === 'match_score'
                    ? sortOrder === 'desc'
                      ? 'pi-sort-amount-down text-surface-900'
                      : 'pi-sort-amount-up text-surface-900'
                    : 'pi-sort-alt text-surface-300'
                "
              />
            </button>
          </template>
          <template #body="{ data }">
            <div class="text-right tabular-nums">
              <span
                v-if="data.match_score !== null"
                class="text-sm font-semibold"
                :class="scoreColor(data.match_score)"
              >
                {{ Math.round(data.match_score * 100) }}%
              </span>
              <span v-else class="text-surface-300">—</span>
            </div>
          </template>
        </Column>

        <!-- Linked / potential client -->
        <Column
          header="Match"
          header-class="hidden sm:table-cell"
          body-class="hidden sm:table-cell"
          style="min-width: 160px"
        >
          <template #body="{ data }">
            <!-- Approved: show linked client as link -->
            <RouterLink
              v-if="data.matched_client_id"
              :to="`/accounts/${data.matched_client_id}`"
              class="text-sm text-surface-900 hover:text-primary hover:underline font-semibold no-underline"
            >
              {{ data.matched_client_name }}
            </RouterLink>
            <!-- Pending with best candidate name -->
            <span
              v-else-if="data.match_status === 'pending' && data.best_candidate_name"
              class="text-xs text-surface-500 flex items-center gap-1"
            >
              <i class="pi pi-arrow-right text-[10px] text-surface-400" />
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
        <Column header="" style="width: 155px">
          <template #body="{ data }">
            <div class="flex items-center justify-end gap-0.5">
              <Button
                v-if="data.match_status === 'approved'"
                icon="pi pi-sync"
                text
                size="small"
                severity="success"
                class="h-7! w-7!"
                aria-label="Sync or update contact"
                v-tooltip.top="'Sync / update contact'"
                @click="openSyncDialog(data)"
              />
              <Button
                icon="pi pi-link"
                text
                size="small"
                severity="primary"
                class="h-7! w-7!"
                :aria-label="
                  data.match_status === 'approved' ? 'Re-link client' : 'Find matching client'
                "
                v-tooltip.top="
                  data.match_status === 'approved' ? 'Re-link client' : 'Find matching client'
                "
                @click="openLinkDialog(data)"
              />
              <Button
                v-if="data.match_status !== 'rejected'"
                icon="pi pi-ban"
                text
                size="small"
                severity="secondary"
                class="h-7! w-7!"
                aria-label="Skip contact"
                v-tooltip.top="'No match — skip'"
                @click="rejectContact(data)"
              />
              <Button
                v-if="data.match_status !== 'pending'"
                icon="pi pi-replay"
                text
                size="small"
                severity="secondary"
                class="h-7! w-7!"
                aria-label="Reset contact to pending"
                v-tooltip.top="'Reset to pending'"
                @click="resetContact(data)"
              />
              <Button
                icon="pi pi-trash"
                text
                size="small"
                severity="danger"
                class="h-7! w-7!"
                aria-label="Remove contact from list"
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
                <p class="m-0 font-semibold text-[11px] text-surface-500 uppercase tracking-wider mb-2">
                  All Emails
                </p>
                <div
                  v-for="e in data.emails"
                  :key="e.value"
                  class="flex items-center gap-2 mb-1.5"
                >
                  <span
                    class="rounded-[2px] border border-surface-200 bg-surface-0 text-surface-600 px-1.5 py-0.5 capitalize text-[11px] font-medium w-16 text-center shrink-0"
                  >
                    {{ e.type || "other" }}
                  </span>
                  <span class="text-surface-700">{{ e.value }}</span>
                </div>
                <p v-if="!data.emails.length" class="m-0 text-surface-400 italic">No emails</p>
              </div>
              <div>
                <p class="m-0 font-semibold text-[11px] text-surface-500 uppercase tracking-wider mb-2">
                  All Phones
                </p>
                <div
                  v-for="p in data.phone_numbers"
                  :key="p.value"
                  class="flex items-center gap-2 mb-1.5"
                >
                  <span
                    class="rounded-[2px] border border-surface-200 bg-surface-0 text-surface-600 px-1.5 py-0.5 capitalize text-[11px] font-medium w-16 text-center shrink-0"
                  >
                    {{ p.type || "other" }}
                  </span>
                  <span class="text-surface-700 tabular-nums">{{ p.value }}</span>
                </div>
                <p v-if="!data.phone_numbers.length" class="m-0 text-surface-400 italic">
                  No phones
                </p>
              </div>
              <div>
                <p class="m-0 font-semibold text-[11px] text-surface-500 uppercase tracking-wider mb-2">
                  Details
                </p>
                <div v-if="data.organization" class="mb-1.5">
                  <span class="text-surface-400">Company: </span>
                  <span class="text-surface-700">{{ data.organization }}</span>
                </div>
                <div class="mb-1.5 tabular-nums">
                  <span class="text-surface-400">Synced: </span>
                  <span class="text-surface-700">{{
                    data.synced_at ? formatDate(data.synced_at) : "Never"
                  }}</span>
                </div>
                <div v-if="data.match_score !== null" class="tabular-nums">
                  <span class="text-surface-400">Best score: </span>
                  <span class="font-semibold text-surface-700"
                    >{{ Math.round((data.match_score ?? 0) * 100) }}%</span
                  >
                </div>
              </div>
            </div>
          </div>
        </template>
      </DataTable>
    </section>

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
import { googleContactsApi, type GoogleContact } from "@/services/googleContactsApi";
import { googleCalendarApi } from "@/services/googleCalendarApi";
import { isGoogleReauthError } from "@/utils/googleReauth";
import { fmtDate } from "@/utils/datetime";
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
  if (score >= 0.85) return "text-emerald-700 dark:text-emerald-400";
  if (score >= 0.65) return "text-amber-800 dark:text-amber-400";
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
  {
    label: "Total Synced",
    value: allCounts.value.total,
    color: "text-surface-900",
    dot: "bg-navy-600",
  },
  {
    label: "Pending",
    value: allCounts.value.pending,
    color: "text-amber-800 dark:text-amber-400",
    dot: "bg-amber-500",
  },
  {
    label: "Approved",
    value: allCounts.value.approved,
    color: "text-emerald-700 dark:text-emerald-400",
    dot: "bg-emerald-600",
  },
  {
    label: "No Match",
    value: allCounts.value.rejected,
    color: "text-surface-500",
    dot: "bg-surface-400",
  },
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
    if (isGoogleReauthError(err)) return;
    toast.add({
      severity: "error",
      summary: "Sync Failed",
      detail: "Could not sync Google Contacts",
      life: 4000,
    });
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
  return fmtDate(iso);
}

// ── Init ──────────────────────────────────────────────────────────────────────
onMounted(async () => {
  await checkGcalStatus();
  await Promise.all([loadContacts(), loadCounts()]);
});
</script>

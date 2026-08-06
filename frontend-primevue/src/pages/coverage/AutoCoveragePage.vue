<template>
  <div class="space-y-3 p-2.5 sm:space-y-5 sm:p-4 md:p-5">
    <PageLoadState :loading="loading" :error="loadError" :on-retry="loadData">
      <template #loading>
        <div class="space-y-4 sm:space-y-5">
          <div class="flex flex-wrap items-start justify-between gap-4">
            <div class="space-y-2">
              <Skeleton height="2rem" width="14rem" />
              <Skeleton height="1rem" width="18rem" />
            </div>
            <div class="flex flex-col gap-2 sm:flex-row">
              <Skeleton height="2.75rem" width="8.5rem" />
              <Skeleton height="2.75rem" width="8rem" />
            </div>
          </div>
          <Skeleton height="5.5rem" />
          <Skeleton height="32rem" />
        </div>
      </template>

      <div class="space-y-5">
        <!-- Header -->
        <div class="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div class="flex min-w-0 items-start gap-3">
            <Button
              icon="pi pi-arrow-left"
              text
              rounded
              severity="secondary"
              class="h-11 w-11 shrink-0"
              aria-label="Back"
              @click="goBack"
            />
            <div class="min-w-0">
              <h2 class="text-2xl font-bold leading-tight text-balance text-surface-900 m-0">
                Auto Coverage
              </h2>
              <p class="text-sm text-surface-500 m-0 mt-0.5">
                {{ policySubtitle }}
              </p>
            </div>
          </div>
          <div class="flex flex-col gap-2 sm:flex-row lg:shrink-0">
            <Button
              label="Import from PDF"
              icon="pi pi-upload"
              severity="secondary"
              outlined
              class="h-11 w-full justify-center sm:w-auto"
              @click="triggerPdfUpload"
            />
            <input
              ref="pdfFileInput"
              type="file"
              accept=".pdf"
              class="hidden"
              @change="onPdfSelected"
            />
            <Button
              label="Save Changes"
              icon="pi pi-save"
              class="h-11 w-full justify-center sm:w-auto"
              :loading="saving"
              :disabled="!hasChanges"
              @click="save"
            />
          </div>
        </div>

        <Card class="detail-card">
          <template #content>
            <div
              class="-m-3 grid divide-y divide-surface-200 overflow-hidden rounded-lg sm:-m-5 sm:grid-cols-3 sm:divide-x sm:divide-y-0"
            >
              <div class="flex flex-col gap-1 px-3 py-3 sm:px-5 sm:py-4">
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Policy
                </p>
                <p class="text-sm font-semibold text-surface-900 m-0">
                  {{ policy?.policy_number ?? "Not linked yet" }}
                </p>
              </div>
              <div class="flex flex-col gap-1 px-3 py-3 sm:px-5 sm:py-4">
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Vehicles
                </p>
                <p class="text-2xl font-bold text-surface-900 m-0">
                  {{ coverage.vehicles.length }}
                </p>
              </div>
              <div class="flex flex-col gap-1 px-3 py-3 sm:px-5 sm:py-4">
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Drivers
                </p>
                <p class="text-2xl font-bold text-primary m-0">{{ coverage.drivers.length }}</p>
              </div>
            </div>
          </template>
        </Card>

        <Card class="detail-card">
          <template #content>
            <Tabs v-model:value="activeTab" class="coverage-tabs">
              <TabList>
                <Tab value="vehicles">
                  <i class="pi pi-car mr-2" />
                  Vehicles
                  <span
                    v-if="coverage.vehicles.length"
                    class="ml-1.5 rounded-full bg-surface-100 px-2 py-0.5 text-xs text-surface-500"
                    >{{ coverage.vehicles.length }}</span
                  >
                </Tab>
                <Tab value="drivers">
                  <i class="pi pi-id-card mr-2" />
                  Drivers
                  <span
                    v-if="coverage.drivers.length"
                    class="ml-1.5 rounded-full bg-surface-100 px-2 py-0.5 text-xs text-surface-500"
                    >{{ coverage.drivers.length }}</span
                  >
                </Tab>
              </TabList>
              <TabPanels>
                <TabPanel value="vehicles">
                  <VehiclesSection v-model="coverage.vehicles" class="pt-1 sm:pt-2" />
                </TabPanel>
                <TabPanel value="drivers">
                  <DriversSection
                    v-model="coverage.drivers"
                    :account-members="accountMembers"
                    class="pt-1 sm:pt-2"
                  />
                </TabPanel>
              </TabPanels>
            </Tabs>
          </template>
        </Card>
      </div>
    </PageLoadState>

    <!-- Unsaved changes notice -->
    <div
      v-if="hasChanges && !loading"
      class="sticky bottom-3 z-20 mx-auto w-full max-w-3xl px-1 pb-[max(0.25rem,env(safe-area-inset-bottom))] sm:bottom-4 sm:px-0 lg:fixed lg:bottom-6 lg:right-6 lg:mx-0 lg:max-w-none lg:w-auto"
    >
      <div
        class="flex flex-col gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 shadow-sm sm:flex-row sm:items-center sm:justify-between"
      >
        <div class="flex items-start gap-3">
          <i class="pi pi-exclamation-triangle mt-0.5 text-amber-500" />
          <div>
            <p class="text-sm font-semibold text-amber-900 m-0">Unsaved changes</p>
            <p class="text-sm text-amber-700 m-0">Save before leaving this coverage file.</p>
          </div>
        </div>
        <Button
          label="Save"
          size="small"
          class="w-full sm:w-auto"
          :loading="saving"
          @click="save"
        />
      </div>
    </div>

    <!-- PDF parsing indicator -->
    <Dialog
      v-model:visible="importing"
      modal
      :closable="false"
      :style="{ width: 'min(340px, calc(100vw - 2rem))' }"
    >
      <template #header><span class="text-sm font-semibold">Reading PDF…</span></template>
      <div class="flex flex-col items-center gap-4 py-4">
        <ProgressSpinner style="width: 48px; height: 48px" />
        <p class="text-sm text-surface-500 m-0">Extracting vehicles and drivers…</p>
      </div>
    </Dialog>

    <!-- Import preview / merge dialog -->
    <Dialog
      v-model:visible="showImportDialog"
      modal
      header="Import from PDF"
      :style="{ width: 'min(720px, calc(100vw - 2rem))' }"
    >
      <div class="flex flex-col gap-5 pt-2">
        <!-- Summary -->
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div class="rounded-lg border border-surface-200 bg-surface-50 p-4">
            <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
              Vehicles found
            </p>
            <p class="mt-1 text-2xl font-bold text-primary m-0">
              {{ importPreview.vehicles.length }}
            </p>
          </div>
          <div class="rounded-lg border border-surface-200 bg-surface-50 p-4">
            <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
              Drivers found
            </p>
            <p class="mt-1 text-2xl font-bold text-primary m-0">
              {{ importPreview.drivers.length }}
            </p>
          </div>
        </div>

        <!-- Vehicle previews -->
        <div v-if="importPreview.vehicles.length">
          <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 mb-2">
            Vehicles
          </p>
          <div class="flex max-h-56 flex-col gap-2 overflow-y-auto pr-1">
            <div
              v-for="v in importPreview.vehicles"
              :key="v.id"
              class="flex flex-col items-start gap-2 rounded-lg border border-surface-200 bg-white px-3 py-2 text-sm sm:flex-row sm:items-center sm:gap-3"
            >
              <i class="pi pi-car text-surface-400" />
              <span class="font-semibold text-surface-900">{{
                [v.year, v.make, v.model].filter(Boolean).join(" ") || "Unknown Vehicle"
              }}</span>
              <span v-if="v.vin" class="text-xs text-surface-500 sm:ml-auto">{{ v.vin }}</span>
            </div>
          </div>
        </div>

        <!-- Driver previews -->
        <div v-if="importPreview.drivers.length">
          <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 mb-2">
            Drivers
          </p>
          <div class="flex max-h-72 flex-col gap-2 overflow-y-auto pr-1 sm:max-h-[26rem]">
            <div
              v-for="d in importPreview.drivers"
              :key="d.id"
              class="border border-surface-200 rounded-lg bg-white overflow-hidden"
            >
              <!-- Driver header row -->
              <div
                class="flex flex-col items-start gap-2 px-3 py-2 text-sm sm:flex-row sm:items-center sm:gap-3"
              >
                <i class="pi pi-id-card text-surface-400" />
                <span class="font-semibold text-surface-900">{{
                  [d.first_name, d.last_name].filter(Boolean).join(" ") || "Unknown Driver"
                }}</span>
                <span v-if="d.date_of_birth" class="text-xs text-surface-400"
                  >DOB: {{ d.date_of_birth }}</span
                >
                <span v-if="d.claims?.length" class="text-xs text-orange-600 font-semibold"
                  >{{ d.claims.length }} claim(s)</span
                >
                <!-- linked badge -->
                <span
                  v-if="memberSummary.find((m) => m.driver_id === d.id)?.status === 'linked'"
                  class="text-xs font-medium text-emerald-700 sm:ml-auto rounded-full bg-emerald-50 px-2 py-0.5"
                >
                  <i class="pi pi-link mr-1" />linked to existing member
                </span>
              </div>

              <!-- Auto-linked: diff panel (always shown when backend matched the driver) -->
              <div
                v-if="
                  memberSummary.find((m) => m.driver_id === d.id)?.status === 'linked' &&
                  getAutoLinkedMember(d.id)
                "
                class="px-3 pb-3 pt-2 border-t border-surface-100 bg-surface-50/50"
              >
                <DiffPanel
                  :diffs="getFieldDiffs(d, getAutoLinkedMember(d.id)!)"
                  :driver-id="d.id"
                  :choices="memberUpdateFields[d.id] ?? {}"
                  @update:choices="memberUpdateFields[d.id] = $event"
                />
              </div>

              <!-- New-member controls -->
              <div
                v-if="memberSummary.find((m) => m.driver_id === d.id)?.status === 'new'"
                class="px-3 pb-3 pt-0 border-t border-surface-100 bg-surface-50"
              >
                <div class="flex flex-col gap-2.5 pt-2.5">
                  <!-- Radio: link to existing -->
                  <div class="flex items-start gap-2">
                    <RadioButton
                      :inputId="'opt-link-' + d.id"
                      v-model="memberAction[d.id]"
                      value="link"
                    />
                    <div class="flex flex-col gap-1.5 w-full">
                      <label
                        :for="'opt-link-' + d.id"
                        class="text-xs font-semibold text-surface-700 cursor-pointer leading-none"
                      >
                        Link to existing account member
                      </label>
                      <div v-if="memberAction[d.id] === 'link'" class="flex gap-1.5">
                        <Select
                          v-model="memberLinkOverride[d.id]"
                          :options="linkableMembers"
                          option-label="fullName"
                          option-value="id"
                          placeholder="Search account members…"
                          show-clear
                          filter
                          class="w-full"
                          size="small"
                        />
                        <Button
                          icon="pi pi-search"
                          text
                          size="small"
                          severity="secondary"
                          v-tooltip.top="'Search all accounts, not just this one'"
                          @click="openGlobalMemberFinder(d.id)"
                        />
                      </div>
                      <!-- Diff panel: appears once a member is chosen from the dropdown -->
                      <div
                        v-if="memberAction[d.id] === 'link' && getOverrideMember(d.id)"
                        class="mt-1"
                      >
                        <DiffPanel
                          :diffs="getFieldDiffs(d, getOverrideMember(d.id)!)"
                          :driver-id="d.id"
                          :choices="memberUpdateFields[d.id] ?? {}"
                          @update:choices="memberUpdateFields[d.id] = $event"
                        />
                      </div>
                    </div>
                  </div>

                  <!-- Radio: create new -->
                  <div class="flex items-center gap-2">
                    <RadioButton
                      :inputId="'opt-new-' + d.id"
                      v-model="memberAction[d.id]"
                      value="create"
                    />
                    <label
                      :for="'opt-new-' + d.id"
                      class="text-xs font-semibold text-surface-700 cursor-pointer"
                    >
                      Add as new account member
                    </label>
                  </div>

                  <!-- Radio: skip -->
                  <div class="flex items-center gap-2">
                    <RadioButton
                      :inputId="'opt-skip-' + d.id"
                      v-model="memberAction[d.id]"
                      value="skip"
                    />
                    <label
                      :for="'opt-skip-' + d.id"
                      class="text-xs text-surface-500 cursor-pointer"
                    >
                      Skip — do not add to client file
                    </label>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Merge mode -->
        <div class="border-t border-surface-200 pt-3">
          <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 mb-2">
            Import mode
          </p>
          <div class="flex flex-col gap-2">
            <div class="flex items-center gap-2">
              <RadioButton v-model="importMode" value="replace" input-id="mode_replace" />
              <label for="mode_replace" class="text-sm text-surface-700 cursor-pointer">
                <span class="font-semibold">Replace</span> — clear existing data and import
              </label>
            </div>
            <div class="flex items-center gap-2">
              <RadioButton v-model="importMode" value="merge" input-id="mode_merge" />
              <label for="mode_merge" class="text-sm text-surface-700 cursor-pointer">
                <span class="font-semibold">Merge</span> — add to existing vehicles &amp; drivers
              </label>
            </div>
          </div>
        </div>
      </div>
      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          class="w-full sm:w-auto"
          @click="showImportDialog = false"
        />
        <Button
          label="Import"
          icon="pi pi-check"
          class="w-full sm:w-auto"
          :loading="confirmingMembers"
          @click="applyImport"
        />
      </template>
    </Dialog>

    <MemberFinderDialog
      v-model="showMemberFinder"
      title="Find Member (any account)"
      :allow-create="false"
      @select="onGlobalMemberSelect"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import PageLoadState from "@/components/ui/PageLoadState.vue";
import {
  autoCoverageApi,
  type AutoCoverage,
  type OntarioVehicle,
  type OntarioDriver,
} from "@/services/coverageApi";
import { api } from "@/services/api";
import { clientsApi, type AccountMember, type MemberSearchResult } from "@/services/clientsApi";
import MemberFinderDialog from "@/components/members/MemberFinderDialog.vue";

interface MemberSummaryItem {
  driver_id: string;
  full_name: string;
  status: "linked" | "new";
  member_id: number | null;
  first_name?: string;
  last_name?: string;
  dob?: string | null;
  gender?: string | null;
  relationship?: string | null;
}
import DriversSection from "@/components/coverage/DriversSection.vue";
import VehiclesSection from "@/components/coverage/VehiclesSection.vue";
import DiffPanel from "@/components/coverage/DriverMemberDiffPanel.vue";
import type { FieldChoices } from "@/components/coverage/DriverMemberDiffPanel.vue";

interface PolicySummary {
  policy_number?: string | null;
  insurance_company_name?: string | null;
  client_customer_code?: string | null;
}

const route = useRoute();
const router = useRouter();
const toast = useToast();

const policyId = computed(() => Number(route.params.policyId));

// State
const loading = ref(true);
const saving = ref(false);
const loadError = ref<string | null>(null);
const policy = ref<PolicySummary | null>(null);
const accountMembers = ref<AccountMember[]>([]);
const activeTab = ref("vehicles");

// PDF import state
const pdfFileInput = ref<HTMLInputElement | null>(null);
const importing = ref(false);
const confirmingMembers = ref(false);
const showImportDialog = ref(false);
const importMode = ref<"replace" | "merge">("replace");
const importPreview = reactive<{ vehicles: OntarioVehicle[]; drivers: OntarioDriver[] }>({
  vehicles: [],
  drivers: [],
});
const memberSummary = ref<MemberSummaryItem[]>([]);
// memberAction: 'link' | 'create' | 'skip' per driver_id
const memberAction = ref<Record<string, "link" | "create" | "skip">>({});
const memberLinkOverride = ref<Record<string, number | null>>({});
const memberUpdateFields = ref<Record<string, FieldChoices>>({});
const linkableMembers = computed(() =>
  accountMembers.value
    .filter((m) => (m as any).member_type !== "entity" && (m.first_name || m.last_name))
    .map((m) => ({
      ...m,
      fullName: [m.first_name, m.last_name].filter(Boolean).join(" ") || `Member #${m.id}`,
    })),
);

// Members found via the global "search all accounts" dialog (cross-account matches
// that aren't in this account's own member list) — cached so getOverrideMember()
// and getFieldDiffs() can still resolve them by id.
const foundGlobalMembers = ref<Record<number, MemberSearchResult>>({});
const showMemberFinder = ref(false);
const memberFinderDriverId = ref<string | null>(null);

function openGlobalMemberFinder(driverId: string) {
  memberFinderDriverId.value = driverId;
  showMemberFinder.value = true;
}

function onGlobalMemberSelect(m: MemberSearchResult) {
  const driverId = memberFinderDriverId.value;
  showMemberFinder.value = false;
  if (!driverId) return;
  foundGlobalMembers.value[m.id] = m;
  memberAction.value[driverId] = "link";
  memberLinkOverride.value[driverId] = m.id;
}

/** Return the AccountMember that the backend auto-matched this driver to. */
function getAutoLinkedMember(driverId: string): AccountMember | null {
  const s = memberSummary.value.find((m) => m.driver_id === driverId && m.status === "linked");
  if (!s?.member_id) return null;
  return accountMembers.value.find((m) => m.id === s.member_id) ?? null;
}

/** Return the AccountMember manually chosen via the link-override dropdown or global finder. */
function getOverrideMember(driverId: string): AccountMember | null {
  const memberId = memberLinkOverride.value[driverId];
  if (!memberId) return null;
  return (
    accountMembers.value.find((m) => m.id === memberId) ??
    foundGlobalMembers.value[memberId] ??
    null
  );
}

function getFieldDiffs(driver: OntarioDriver, member: AccountMember) {
  const norm = (s: string | null | undefined) => (s || "").trim().toLowerCase();
  return [
    {
      field: "first_name",
      label: "First name",
      pdf: driver.first_name,
      member: member.first_name,
      differs: norm(driver.first_name) !== norm(member.first_name),
    },
    {
      field: "last_name",
      label: "Last name",
      pdf: driver.last_name,
      member: member.last_name,
      differs: norm(driver.last_name) !== norm(member.last_name),
    },
    {
      field: "dob",
      label: "Date of birth",
      pdf: driver.date_of_birth,
      member: member.dob,
      differs: norm(driver.date_of_birth) !== norm(member.dob),
    },
  ];
}

const coverage = reactive<AutoCoverage>({
  drivers: [],
  vehicles: [],
});

let savedSnapshot = "";

const hasChanges = computed(() => JSON.stringify(coverage) !== savedSnapshot);
const policySubtitle = computed(() => {
  if (!policy.value?.policy_number && !policy.value?.insurance_company_name) {
    return "Manage vehicles, drivers, and imported policy details.";
  }

  return [
    policy.value?.policy_number ? `Policy ${policy.value.policy_number}` : null,
    policy.value?.insurance_company_name ?? null,
  ]
    .filter(Boolean)
    .join(" · ");
});

function snapshot() {
  savedSnapshot = JSON.stringify(coverage);
}

async function loadData() {
  loading.value = true;
  loadError.value = null;
  try {
    const res = await autoCoverageApi.getByPolicy(policyId.value);
    const data = res.data;
    coverage.drivers = data.drivers ?? [];
    coverage.vehicles = data.vehicles ?? [];
    if (data.policy_id !== undefined) coverage.policy_id = data.policy_id;
    snapshot();
  } catch (err: any) {
    if (err?.response?.status === 404) {
      // No coverage record yet — start fresh
      coverage.drivers = [];
      coverage.vehicles = [];
      snapshot();
    } else {
      loadError.value = err?.response?.data?.message ?? "Failed to load coverage data.";
    }
  } finally {
    loading.value = false;
  }
}

async function loadPolicy() {
  try {
    const res = await api.get(`/policies/${policyId.value}`);
    policy.value = res.data;
    // Load client members for driver import (non-critical)
    if (res.data?.client_customer_code) {
      try {
        const membersRes = await clientsApi.listMembers(res.data.client_customer_code);
        accountMembers.value = (membersRes as any)?.data ?? (membersRes as any);
      } catch {
        /* non-critical */
      }
    }
  } catch {
    // Non-critical — header info only
  }
}

async function save() {
  saving.value = true;
  try {
    await autoCoverageApi.save(policyId.value, {
      policy_id: policyId.value,
      drivers: coverage.drivers,
      vehicles: coverage.vehicles,
    });
    snapshot();
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: "Auto coverage saved.",
      life: 3000,
    });
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: err?.response?.data?.message ?? "An error occurred.",
      life: 5000,
    });
  } finally {
    saving.value = false;
  }
}

function goBack() {
  const returnTo = route.query.returnTo as string | undefined;
  if (returnTo) router.push(returnTo);
  else router.back();
}

function triggerPdfUpload() {
  pdfFileInput.value?.click();
}

async function onPdfSelected(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (!file) return; // Reset input so the same file can be re-selected
  (event.target as HTMLInputElement).value = "";

  importing.value = true;
  try {
    const formData = new FormData();
    formData.append("file", file);
    if (policy.value?.client_customer_code) {
      formData.append("customer_code", policy.value.client_customer_code);
    }
    const res = await api.post("/auto-coverage/extract-pdf", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    const data = res.data?.data ?? {};
    importPreview.vehicles = data.vehicles ?? [];
    importPreview.drivers = data.drivers ?? [];
    memberSummary.value = res.data?.member_summary ?? [];
    // Initialise per-driver action defaults: unmatched drivers default to 'link' (user picks existing or creates new)
    const actions: Record<string, "link" | "create" | "skip"> = {};
    const linkOverride: Record<string, number | null> = {};
    const updateFields: Record<string, FieldChoices> = {};
    for (const m of memberSummary.value) {
      if (m.status === "new") {
        actions[m.driver_id] = "link";
        linkOverride[m.driver_id] = null;
      }
      updateFields[m.driver_id] = {}; // all fields undecided by default
    }
    memberAction.value = actions;
    memberLinkOverride.value = linkOverride;
    memberUpdateFields.value = updateFields;

    if (!importPreview.vehicles.length && !importPreview.drivers.length) {
      toast.add({
        severity: "warn",
        summary: "Nothing found",
        detail: "Could not extract any vehicles or drivers from this PDF.",
        life: 5000,
      });
      return;
    }

    importMode.value = coverage.vehicles.length || coverage.drivers.length ? "merge" : "replace";
    showImportDialog.value = true;
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Import failed",
      detail: err?.response?.data?.error ?? "Failed to parse the PDF.",
      life: 5000,
    });
  } finally {
    importing.value = false;
  }
}

async function applyImport() {
  const customerCode = policy.value?.client_customer_code;
  const allNewMembers = memberSummary.value.filter((m) => m.status === "new");
  const linkedMembers = memberSummary.value.filter((m) => m.status === "linked");

  // Categorise unmatched drivers by what the user chose
  const createMembers = allNewMembers.filter((m) => memberAction.value[m.driver_id] === "create");
  const linkOverrideMembers = allNewMembers.filter(
    (m) => memberAction.value[m.driver_id] === "link" && !!memberLinkOverride.value[m.driver_id],
  );
  const skippedDriverIds = new Set(
    allNewMembers
      .filter(
        (m) =>
          memberAction.value[m.driver_id] === "skip" ||
          (memberAction.value[m.driver_id] === "link" && !memberLinkOverride.value[m.driver_id]),
      )
      .map((m) => m.driver_id),
  );

  // Build full payloads for members being created
  const newMembersPayload = createMembers.map((m) => {
    const d = importPreview.drivers.find((dr) => dr.id === m.driver_id);
    return {
      driver_id: m.driver_id,
      first_name: m.first_name,
      last_name: m.last_name,
      dob: m.dob,
      gender: m.gender,
      relationship: m.relationship,
      license_number: d?.license_number ?? null,
      license_province: d?.license_province ?? "ON",
      license_class: d?.license_class ?? null,
      g1_date: d?.g1_date ?? null,
      g2_date: d?.g2_date ?? null,
      g_date: d?.g_date ?? null,
      drivers_training: d?.drivers_training ?? false,
      drivers_training_date: d?.drivers_training_date ?? null,
      occupation: d?.occupation ?? null,
      retired: d?.retired ?? false,
      continuously_insured_since: d?.continuously_insured_since ?? null,
      current_carrier: d?.current_carrier ?? null,
      current_company_since: d?.current_company_since ?? null,
      claims: d?.claims ?? [],
      convictions: d?.convictions ?? [],
    };
  });

  // Build the combined linked list (already linked + link-override choices)
  const allLinkedMembers = [
    ...linkedMembers,
    ...linkOverrideMembers.map((m) => ({
      driver_id: m.driver_id,
      member_id: memberLinkOverride.value[m.driver_id]!,
    })),
  ];

  // Build update list: only fields where user explicitly chose 'pdf' value
  function buildFieldUpdates(driverId: string, driverData: OntarioDriver | undefined) {
    const choices = memberUpdateFields.value[driverId] ?? {};
    return {
      first_name: choices.first_name === "pdf" ? (driverData?.first_name ?? null) : undefined,
      last_name: choices.last_name === "pdf" ? (driverData?.last_name ?? null) : undefined,
      dob: choices.dob === "pdf" ? (driverData?.date_of_birth ?? null) : undefined,
    };
  }

  const updateMembersPayload = [
    // Auto-linked
    ...linkedMembers
      .filter((m) => {
        const choices = memberUpdateFields.value[m.driver_id] ?? {};
        return Object.values(choices).some((c) => c === "pdf");
      })
      .map((m) => {
        const d = importPreview.drivers.find((dr) => dr.id === m.driver_id);
        return { member_id: m.member_id!, ...buildFieldUpdates(m.driver_id, d) };
      }),
    // Manual-link override
    ...linkOverrideMembers
      .filter((m) => {
        const choices = memberUpdateFields.value[m.driver_id] ?? {};
        return Object.values(choices).some((c) => c === "pdf");
      })
      .map((m) => {
        const d = importPreview.drivers.find((dr) => dr.id === m.driver_id);
        return {
          member_id: memberLinkOverride.value[m.driver_id]!,
          ...buildFieldUpdates(m.driver_id, d),
        };
      }),
  ];

  let memberMap: Record<string, number> = {};
  if (
    customerCode &&
    (newMembersPayload.length || allLinkedMembers.length || updateMembersPayload.length)
  ) {
    confirmingMembers.value = true;
    try {
      const confirmRes = await api.post("/auto-coverage/confirm-members", {
        customer_code: customerCode,
        new_members: newMembersPayload,
        linked_members: allLinkedMembers,
        update_members: updateMembersPayload,
      });
      memberMap = confirmRes.data?.member_map ?? {};
      const created = confirmRes.data?.created ?? [];
      if (created.length) {
        try {
          const membersRes = await clientsApi.listMembers(customerCode);
          accountMembers.value = (membersRes as any)?.data ?? (membersRes as any);
        } catch {
          /* non-critical */
        }
      }
    } catch (err: any) {
      toast.add({
        severity: "error",
        summary: "Member creation failed",
        detail: err?.response?.data?.error ?? "Could not create member records.",
        life: 5000,
      });
      confirmingMembers.value = false;
      return;
    } finally {
      confirmingMembers.value = false;
    }
  }

  // Apply member_id and filter out skipped drivers
  const driversWithMembers = importPreview.drivers
    .filter((d) => !skippedDriverIds.has(d.id))
    .map((d) => ({ ...d, member_id: memberMap[d.id] ?? d.member_id ?? null }));

  if (importMode.value === "replace") {
    coverage.vehicles = [...importPreview.vehicles];
    coverage.drivers = driversWithMembers;
  } else {
    coverage.vehicles = [...coverage.vehicles, ...importPreview.vehicles];
    coverage.drivers = [...coverage.drivers, ...driversWithMembers];
  }

  showImportDialog.value = false;
  const vCount = importPreview.vehicles.length;
  const dCount = driversWithMembers.length;
  const newCount = createMembers.length;
  const autoLinkedCount = linkedMembers.length;
  const manualLinkedCount = linkOverrideMembers.length;
  const totalLinked = autoLinkedCount + manualLinkedCount;
  let detail = `Added ${vCount} vehicle(s) and ${dCount} driver(s).`;
  if (newCount) detail += ` ${newCount} new member(s) added to client file.`;
  if (totalLinked) detail += ` ${totalLinked} driver(s) linked to existing members.`;
  if (skippedDriverIds.size) detail += ` ${skippedDriverIds.size} driver(s) skipped.`;
  toast.add({ severity: "success", summary: "Imported", detail, life: 6000 });
}

onMounted(() => {
  loadData();
  loadPolicy();
});
</script>

<style scoped>
.detail-card :deep(.p-card) {
  border: 1px solid var(--p-surface-200);
  box-shadow: none;
}

.coverage-tabs :deep(.p-tablist-content) {
  overflow-x: auto;
  scrollbar-width: none;
}

.coverage-tabs :deep(.p-tablist-content::-webkit-scrollbar) {
  display: none;
}

.coverage-tabs :deep(.p-tablist-tab-list) {
  min-width: max-content;
}

.coverage-tabs :deep(.p-tab) {
  min-height: 2.75rem;
  white-space: nowrap;
}
</style>

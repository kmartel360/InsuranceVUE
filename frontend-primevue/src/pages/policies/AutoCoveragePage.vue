<template>
  <div class="p-6">
    <!-- Header -->
    <div class="flex items-center gap-3 mb-6">
      <Button icon="pi pi-arrow-left" text severity="secondary" @click="goBack" />
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">Auto Coverage</h2>
        <p v-if="policy" class="text-sm text-surface-500 m-0 mt-0.5">
          Policy {{ policy.policy_number }}
          <span v-if="policy.insurance_company_name" class="mx-1">·</span>
          <span v-if="policy.insurance_company_name">{{ policy.insurance_company_name }}</span>
        </p>
      </div>
      <div class="ml-auto flex gap-2">
        <Button
          label="Import from PDF"
          icon="pi pi-upload"
          severity="secondary"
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
          :loading="saving"
          :disabled="!hasChanges"
          @click="save"
        />
      </div>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="flex justify-center py-16">
      <ProgressSpinner style="width: 48px; height: 48px" />
    </div>

    <!-- Error -->
    <Message v-else-if="loadError" severity="error" class="mb-4">{{ loadError }}</Message>

    <!-- Content -->
    <div v-else>
      <Tabs v-model:value="activeTab">
        <TabList>
          <Tab value="vehicles">
            <i class="pi pi-car mr-2" />
            Vehicles
            <Badge v-if="coverage.vehicles.length" :value="coverage.vehicles.length" class="ml-2" />
          </Tab>
          <Tab value="drivers">
            <i class="pi pi-id-card mr-2" />
            Drivers
            <Badge v-if="coverage.drivers.length" :value="coverage.drivers.length" class="ml-2" />
          </Tab>
        </TabList>
        <TabPanels>
          <TabPanel value="vehicles">
            <VehiclesSection v-model="coverage.vehicles" class="pt-2" />
          </TabPanel>
          <TabPanel value="drivers">
            <DriversSection
              v-model="coverage.drivers"
              :account-members="accountMembers"
              class="pt-2"
            />
          </TabPanel>
        </TabPanels>
      </Tabs>
    </div>

    <!-- Unsaved changes notice -->
    <div v-if="hasChanges && !loading" class="fixed bottom-6 right-6">
      <div
        class="bg-amber-50 border border-amber-200 rounded-lg px-4 py-2 flex items-center gap-3 shadow-md"
      >
        <i class="pi pi-exclamation-triangle text-amber-500" />
        <span class="text-sm text-amber-700">You have unsaved changes</span>
        <Button label="Save" size="small" :loading="saving" @click="save" />
      </div>
    </div>

    <!-- PDF parsing indicator -->
    <Dialog v-model:visible="importing" modal :closable="false" :style="{ width: '340px' }">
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
      :style="{ width: '640px' }"
    >
      <div class="flex flex-col gap-4 pt-2">
        <!-- Summary -->
        <div class="flex gap-4">
          <div class="flex-1 p-3 border border-surface-200 rounded-lg bg-surface-50">
            <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0 mb-1">
              Vehicles found
            </p>
            <p class="text-2xl font-bold text-primary m-0">{{ importPreview.vehicles.length }}</p>
          </div>
          <div class="flex-1 p-3 border border-surface-200 rounded-lg bg-surface-50">
            <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0 mb-1">
              Drivers found
            </p>
            <p class="text-2xl font-bold text-primary m-0">{{ importPreview.drivers.length }}</p>
          </div>
        </div>

        <!-- Vehicle previews -->
        <div v-if="importPreview.vehicles.length">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Vehicles
          </p>
          <div class="flex flex-col gap-1">
            <div
              v-for="v in importPreview.vehicles"
              :key="v.id"
              class="flex items-center gap-3 px-3 py-2 border border-surface-200 rounded-lg bg-white text-sm"
            >
              <i class="pi pi-car text-surface-400" />
              <span class="font-semibold text-surface-900">{{
                [v.year, v.make, v.model].filter(Boolean).join(" ") || "Unknown Vehicle"
              }}</span>
              <span v-if="v.vin" class="text-xs text-surface-400 ml-auto">{{ v.vin }}</span>
            </div>
          </div>
        </div>

        <!-- Driver previews -->
        <div v-if="importPreview.drivers.length">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Drivers
          </p>
          <div class="flex flex-col gap-2">
            <div
              v-for="d in importPreview.drivers"
              :key="d.id"
              class="border border-surface-200 rounded-lg bg-white overflow-hidden"
            >
              <!-- Driver header row -->
              <div class="flex items-center gap-3 px-3 py-2 text-sm">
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
                  class="ml-auto text-xs text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full font-medium"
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
                      <Select
                        v-if="memberAction[d.id] === 'link'"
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
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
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
        <Button label="Cancel" severity="secondary" text @click="showImportDialog = false" />
        <Button
          label="Import"
          icon="pi pi-check"
          :loading="confirmingMembers"
          @click="applyImport"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import {
  autoCoverageApi,
  type AutoCoverage,
  type OntarioVehicle,
  type OntarioDriver,
} from "@/services/coverageApi";
import { api } from "@/services/api";
import { clientsApi, type AccountMember } from "@/services/clientsApi";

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

const route = useRoute();
const router = useRouter();
const toast = useToast();

const policyId = computed(() => Number(route.params.policyId));

// State
const loading = ref(true);
const saving = ref(false);
const loadError = ref<string | null>(null);
const policy = ref<any>(null);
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

/** Return the AccountMember that the backend auto-matched this driver to. */
function getAutoLinkedMember(driverId: string): AccountMember | null {
  const s = memberSummary.value.find((m) => m.driver_id === driverId && m.status === "linked");
  if (!s?.member_id) return null;
  return accountMembers.value.find((m) => m.id === s.member_id) ?? null;
}

/** Return the AccountMember manually chosen via the link-override dropdown. */
function getOverrideMember(driverId: string): AccountMember | null {
  const memberId = memberLinkOverride.value[driverId];
  if (!memberId) return null;
  return accountMembers.value.find((m) => m.id === memberId) ?? null;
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
  router.back();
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

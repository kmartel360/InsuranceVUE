<template>
  <div v-if="loading" class="flex justify-center py-20"><ProgressSpinner /></div>

  <div v-else-if="!policy" class="text-center py-20 text-surface-400">
    <i class="pi pi-exclamation-circle text-4xl mb-3 block" />
    <p class="text-sm m-0">Policy not found.</p>
    <Button label="Back" size="small" severity="secondary" class="mt-4" @click="router.back()" />
  </div>

  <div v-else>
    <Message
      v-if="policy.policy_status === 'quote' && catalogueError"
      severity="error"
      :closable="false"
      class="mb-4"
    >
      {{ catalogueError }}
      <Button label="Retry catalogue" text size="small" @click="retryCatalogue" />
    </Message>
    <!-- Header -->
    <div class="flex items-start justify-between mb-6">
      <div>
        <div class="flex items-center gap-3">
          <Button
            icon="pi pi-arrow-left"
            text
            rounded
            severity="secondary"
            size="small"
            @click="router.back()"
          />
          <div>
            <h2 class="text-2xl font-bold text-surface-900 m-0">Edit Assets</h2>
            <p class="text-sm text-surface-500 m-0 mt-0.5">
              {{ policy.policy_number }} · {{ policy.insured_name }}
            </p>
          </div>
        </div>
        <p class="text-sm text-surface-400 m-0 mt-2 ml-11">
          Changes here update the policy's vehicles and drivers directly —
          {{
            policy.policy_status === "quote"
              ? "no change log is created (issue the policy when ready)."
              : "no change log or transaction is created."
          }}
        </p>
      </div>
      <div class="flex items-center gap-2">
        <input
          ref="importFileInput"
          type="file"
          accept=".pdf"
          class="hidden"
          @change="onImportFileSelected"
        />
        <Button
          v-if="policy.policy_status === 'quote'"
          label="Import from PDF"
          icon="pi pi-upload"
          severity="secondary"
          outlined
          size="small"
          :loading="importing"
          @click="importFileInput?.click()"
        />
        <Button
          v-if="policy.policy_status === 'quote'"
          label="Issue Policy"
          icon="pi pi-check-circle"
          severity="secondary"
          outlined
          size="small"
          @click="router.push(`/auto-policies/${policyId}`)"
        />
        <Button label="Save" icon="pi pi-check" :loading="saving" @click="save" />
      </div>
    </div>

    <!-- Tabs -->
    <AutoQuoteImportPreview
      v-if="importPreview && policy.policy_status === 'quote'"
      :preview="importPreview"
      :busy="saving || importing"
      assets-only
      @apply="applyPdfImport"
      @discard="importPreview = null"
    />
    <Message
      v-for="notice in importNotices"
      :key="notice"
      severity="warn"
      :closable="false"
      class="mb-3"
      >{{ notice }}</Message
    >
    <AutoPolicyWorkspace
      v-model:active-tab="activeTab"
      v-model:vehicles="vehicles"
      v-model:drivers="drivers"
      :effective-date="policyInfoPanelRef?.draftStartDate ?? policy.start_date"
      :catalogue="policy.policy_status === 'quote' ? catalogue : null"
      :loading-catalogue="policy.policy_status === 'quote' && loadingCatalogue"
      :coverage-ready="policy.policy_status !== 'quote' || !!catalogue"
      @add-vehicle="addVehicle"
      @remove-vehicle="removeVehicle"
      @add-driver="openAddDriverFinder"
      @remove-driver="removeDriver"
    >
      <template #policy-information>
        <PolicyInformationPanel
          ref="policyInfoPanelRef"
          compact
          :policy="mainPolicy"
          :account="account"
          :members="members"
          :line-of-business-id="mainPolicy?.line_of_business_id ?? null"
          @saved="mainPolicy = $event"
        />
      </template>
    </AutoPolicyWorkspace>
  </div>

  <MemberFinderDialog
    v-model="showAddDriverFinder"
    title="Add driver"
    :allow-create="false"
    @select="onAddDriverMemberSelected"
  />
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import Message from "primevue/message";
import { useAutoCoverageCatalogue } from "../composables/useAutoCoverageCatalogue";
import {
  copyRecordedCoverages,
  newCatalogueCoverages,
  catalogueCoverageErrors,
} from "@/services/autoCoverageCompatibility";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import ProgressSpinner from "primevue/progressspinner";
import AutoPolicyWorkspace from "../components/AutoPolicyWorkspace.vue";
import { removeVehicleAssignments } from "@/services/autoDriverAssignments";
import AutoQuoteImportPreview from "../components/AutoQuoteImportPreview.vue";
import {
  importedAutoVehicles,
  importedAutoDrivers,
  type AutoQuoteImportMode,
} from "@/services/autoQuoteImport";
import PolicyInformationPanel from "@/components/policies/PolicyInformationPanel.vue";
import MemberFinderDialog from "@/components/members/MemberFinderDialog.vue";
import { useAddDriverViaMemberFinder } from "../composables/useAddDriverViaMemberFinder";
import {
  autoApi,
  newVehicle,
  normalizeCoverages,
  type AutoPolicy,
  type AutoVehicle,
  type AutoDriver,
  type AppliedQuoteResult,
} from "@/services/autoPolicyApi";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { policiesApi, type Policy } from "@/services/policiesApi";
import { membersApi } from "@/services/membersApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const policyId = Number(route.params.id);
const policy = ref<AutoPolicy | null>(null);
const mainPolicy = ref<Policy | null>(null);
const account = ref<Account | null>(null);
const members = ref<AccountMember[]>([]);
const loading = ref(true);
const saving = ref(false);
const activeTab = ref("policy-information");
const policyInfoPanelRef = ref<InstanceType<typeof PolicyInformationPanel> | null>(null);
const {
  catalogue,
  loading: loadingCatalogue,
  error: catalogueError,
  retry: retryCatalogue,
} = useAutoCoverageCatalogue(() =>
  policy.value?.policy_status === "quote"
    ? (policyInfoPanelRef.value?.draftStartDate ??
      mainPolicy.value?.start_date ??
      policy.value.start_date)
    : "",
);

const vehicles = ref<AutoVehicle[]>([]);
const drivers = ref<AutoDriver[]>([]);

function addVehicle() {
  if (policy.value?.policy_status === "quote" && !catalogue.value) {
    toast.add({
      severity: "error",
      summary: "Load the coverage catalogue before adding vehicles",
      life: 4000,
    });
    return;
  }
  const vehicle = newVehicle();
  if (catalogue.value)
    vehicle.coverages = newCatalogueCoverages(catalogue.value, vehicle.ownership);
  vehicles.value.push(vehicle);
}
function removeVehicle(i: number) {
  const key = vehicles.value[i]?.vehicle_uuid;
  if (key) drivers.value = removeVehicleAssignments(drivers.value, vehicles.value, key);
  vehicles.value.splice(i, 1);
}
const {
  showFinder: showAddDriverFinder,
  openFinder: openAddDriverFinder,
  onMemberSelected: onAddDriverMemberSelected,
} = useAddDriverViaMemberFinder((d) => drivers.value.push(d));
function removeDriver(i: number) {
  drivers.value.splice(i, 1);
}

const importing = ref(false);
const importPreview = ref<AppliedQuoteResult | null>(null);
const importNotices = ref<string[]>([]);
const importFileInput = ref<HTMLInputElement | null>(null);

function onImportFileSelected(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  void importFromPdf(file);
  if (importFileInput.value) importFileInput.value.value = "";
}

async function importFromPdf(file: File) {
  if (policy.value?.policy_status !== "quote") {
    toast.add({
      severity: "error",
      summary: "PDF import is available only on unissued quotes",
      life: 4000,
    });
    return;
  }
  importing.value = true;
  try {
    importPreview.value = await autoApi.parseQuote(file);
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response
      ?.data;
    toast.add({
      severity: "error",
      summary: "Import failed",
      detail: resp?.error ?? resp?.message ?? "Unable to import PDF.",
      life: 5000,
    });
  } finally {
    importing.value = false;
  }
}
function applyPdfImport(mode: AutoQuoteImportMode) {
  if (!importPreview.value || policy.value?.policy_status !== "quote") return;
  try {
    const importedVehicles = importedAutoVehicles(importPreview.value);
    const importedDrivers = importedAutoDrivers(importPreview.value, importedVehicles);
    importNotices.value = [
      ...new Set([...importNotices.value, ...(importPreview.value.warnings ?? [])]),
    ];
    vehicles.value =
      mode === "append" ? [...vehicles.value, ...importedVehicles] : importedVehicles;
    drivers.value = mode === "append" ? [...drivers.value, ...importedDrivers] : importedDrivers;
    importPreview.value = null;
    toast.add({
      severity: "info",
      summary: "Draft assets updated",
      detail:
        "Review drivers and link each imported person to an account member before saving. Existing policy information and premium are unchanged.",
      life: 6000,
    });
  } catch (error: unknown) {
    toast.add({
      severity: "error",
      summary: "Import was not applied",
      detail: error instanceof Error ? error.message : "The imported assets are invalid.",
      life: 5000,
    });
  }
}

async function save() {
  if (policy.value?.policy_status === "quote") {
    if (!catalogue.value) {
      toast.add({
        severity: "error",
        summary: "Load the coverage catalogue before saving",
        life: 4000,
      });
      return;
    }
    const errors = vehicles.value.flatMap((vehicle) =>
      catalogueCoverageErrors(vehicle.coverages, catalogue.value!, vehicle.ownership),
    );
    if (errors.length) {
      toast.add({
        severity: "error",
        summary: "Review coverage selections",
        detail: errors.join(" "),
        life: 6000,
      });
      return;
    }
  }
  saving.value = true;
  try {
    // Named insureds / policy info live on a separate save button — persist them too
    await policyInfoPanelRef.value?.save();
    const updated = await autoApi.updateAssets(policyId, vehicles.value, drivers.value);
    policy.value = updated;
    vehicles.value =
      updated.vehicles?.map((v) => ({
        ...v,
        coverages:
          updated.policy_status === "quote"
            ? copyRecordedCoverages(v.coverages)
            : normalizeCoverages(v.coverages, v.ownership),
      })) ?? [];
    drivers.value = updated.drivers ?? [];
    toast.add({ severity: "success", summary: "Assets saved", life: 3000 });
    router.push(`/auto-policies/${policyId}`);
  } catch (err: unknown) {
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Failed to save.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    saving.value = false;
  }
}

onMounted(async () => {
  try {
    const p = await autoApi.getPolicy(policyId);
    policy.value = p;
    vehicles.value =
      p.vehicles?.map((v) => ({
        ...v,
        coverages:
          p.policy_status === "quote"
            ? copyRecordedCoverages(v.coverages)
            : normalizeCoverages(v.coverages, v.ownership),
      })) ?? [];
    drivers.value = p.drivers ?? [];
  } catch {
    toast.add({ severity: "error", summary: "Policy not found", life: 3000 });
  } finally {
    loading.value = false;
  }

  if (policy.value?.linked_policy_id) {
    try {
      mainPolicy.value = await policiesApi.get(policy.value.linked_policy_id);
    } catch {
      /* non-fatal */
    }
  }
  if (policy.value?.client_customer_code) {
    try {
      account.value = await accountsApi.get(policy.value.client_customer_code);
    } catch {
      /* non-fatal */
    }
    try {
      members.value = await membersApi.listForAccount(policy.value.client_customer_code);
    } catch {
      /* non-fatal */
    }
  }
});
</script>

<template>
  <div v-if="loading" class="flex justify-center py-20">
    <ProgressSpinner />
  </div>

  <div v-else-if="!policy" class="text-center py-20 text-surface-400">
    <i class="pi pi-exclamation-circle text-4xl mb-3 block" />
    <p class="text-sm m-0">Policy not found.</p>
    <Button label="Back" size="small" severity="secondary" class="mt-4" @click="router.back()" />
  </div>

  <div v-else>
    <!-- Header -->
    <div class="flex items-start justify-between mb-6">
      <div class="flex items-center gap-3">
        <Button
          icon="pi pi-arrow-left"
          text
          rounded
          severity="secondary"
          size="small"
          @click="router.push(`/auto-policies/${policy.id}`)"
        />
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">
            {{ editLogId ? "Edit Draft Change" : "Make a Change" }}
          </h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            {{ policy.policy_number }} — {{ policy.insured_name }}
          </p>
        </div>
      </div>
    </div>

    <!-- Tabs: Policy Information / Vehicles / Drivers / Coverages -->
    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="policy-information"> <i class="pi pi-file mr-2" />Policy Information </Tab>
        <Tab value="vehicles">
          <i class="pi pi-car mr-2" />Vehicles &amp; Coverages
          <span class="ml-1 text-xs text-surface-400">({{ vehicles.length }})</span>
        </Tab>
        <Tab value="drivers">
          <i class="pi pi-user mr-2" />Drivers
          <span class="ml-1 text-xs text-surface-400">({{ drivers.length }})</span>
        </Tab>
      </TabList>

      <TabPanels>
        <!-- Policy Information -->
        <TabPanel value="policy-information" class="pt-4">
          <PolicyInformationPanel
            ref="policyInfoPanelRef"
            compact
            :policy="mainPolicy"
            :account="account"
            :members="members"
            :line-of-business-id="mainPolicy?.line_of_business_id ?? null"
            @saved="mainPolicy = $event"
          />
        </TabPanel>

        <!-- Vehicles -->
        <TabPanel value="vehicles" class="pt-4">
          <p v-if="vehicles.length === 0" class="py-6 text-center text-sm text-surface-500">
            No vehicles on this policy.
          </p>
          <div class="space-y-4">
            <VehicleCard
              v-for="(v, i) in vehicles"
              :key="v.vehicle_uuid ?? i"
              :model-value="v"
              :index="i"
              compact
              @update:model-value="vehicles[i] = $event"
              @remove="removeVehicle(i)"
              @substitute="openSubstitute(i)"
            >
              <template #coverages>
                <VehicleCoverageGrid
                  embedded
                  :model-value="v.coverages"
                  :vehicle="v"
                  :vehicle-idx="i"
                  :drivers="drivers"
                  @update:model-value="vehicles[i] = { ...vehicles[i], coverages: $event }"
                  @update:vehicle="vehicles[i] = $event"
                />
              </template>
            </VehicleCard>
            <Button
              icon="pi pi-plus"
              label="Add Vehicle"
              severity="secondary"
              outlined
              size="small"
              @click="addVehicle"
            />
          </div>
        </TabPanel>

        <!-- Drivers -->
        <TabPanel value="drivers" class="pt-4">
          <div class="space-y-4">
            <DriverCard
              v-for="(d, i) in drivers"
              :key="d.id ?? i"
              :model-value="d"
              :index="i"
              :vehicles="vehicles"
              :effective-date="policy?.start_date ?? null"
              compact
              @update:model-value="drivers[i] = $event"
              @remove="removeDriver(i)"
            />
            <Button
              icon="pi pi-plus"
              label="Add Driver"
              severity="secondary"
              outlined
              size="small"
              @click="openAddDriverFinder"
            />
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>

    <!-- Footer -->
    <div class="flex items-center justify-between gap-3 pt-4 mt-4 border-t border-surface-200">
      <Button
        label="Cancel"
        severity="secondary"
        outlined
        size="small"
        :disabled="committing"
        @click="router.push(`/auto-policies/${policy.id}`)"
      />
      <div class="flex items-center gap-2">
        <Button
          label="Save as Draft"
          severity="secondary"
          size="small"
          :loading="committing"
          v-tooltip="'Save coverage changes without creating a financial record'"
          @click="showDraftDialog = true"
        />
        <Button
          label="Bind Changes"
          icon="pi pi-dollar"
          icon-pos="right"
          size="small"
          :loading="committing"
          v-tooltip="'Save changes and record a financial transaction'"
          @click="showBindDialog = true"
        />
      </div>
    </div>
  </div>

  <!-- Substitute vehicle dialog -->
  <SubstituteVehicleDialog
    v-model="showSubstituteDialog"
    :old-vehicle="substituteTarget"
    @substitute="applySubstitution"
  />

  <!-- Save as Draft dialog -->
  <Dialog
    v-model:visible="showDraftDialog"
    header="Save as Draft"
    :style="{ width: '420px' }"
    modal
    @hide="resetDraft"
  >
    <div class="space-y-4 pt-1">
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Effective Date *</label
        >
        <DatePicker
          v-model="effectiveDate"
          date-format="yy-mm-dd"
          placeholder="YYYY-MM-DD"
          class="w-full"
        />
      </div>
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Change Notes</label
        >
        <InputText v-model="notes" placeholder="Describe the change…" class="w-full" />
      </div>
    </div>
    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="showDraftDialog = false" />
      <Button
        label="Save Draft"
        icon="pi pi-check"
        :loading="committing"
        :disabled="!effectiveDate"
        @click="commitStructural"
      />
    </template>
  </Dialog>

  <!-- Bind Changes dialog — collects financial details then commits both structural + financial -->
  <Dialog
    v-model:visible="showBindDialog"
    header="Bind Changes"
    :style="{ width: '540px' }"
    modal
    @hide="resetBind"
  >
    <div class="space-y-4 pt-1">
      <p v-if="!policy?.linked_policy_id" class="text-sm text-orange-600 m-0">
        <i class="pi pi-exclamation-triangle mr-1" />
        No linked policy found. Structural changes will be saved but no financial transaction will
        be recorded.
      </p>

      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Effective Date *</label
        >
        <DatePicker
          v-model="effectiveDate"
          date-format="yy-mm-dd"
          placeholder="YYYY-MM-DD"
          class="w-full"
        />
      </div>

      <div class="flex gap-4">
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >New Total Premium</label
          >
          <InputNumber
            v-model="bindPremium"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min-fraction-digits="2"
            placeholder="Leave blank if not yet known"
            class="w-full"
          />
        </div>
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Statement Month *</label
          >
          <DatePicker
            v-model="bindStatementMonth"
            view="month"
            date-format="yy-mm"
            placeholder="YYYY-MM"
            class="w-full"
          />
        </div>
      </div>

      <p v-if="bindPremium == null" class="text-sm text-surface-500 m-0">
        Premium pending — the change will be bound now; confirm the amount later by editing the
        transaction once the insurer statement arrives.
      </p>

      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
        <InputText
          v-model="bindNotes"
          placeholder="e.g. added vehicle, Pembridge conf. #8821"
          class="w-full"
        />
      </div>
    </div>
    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="showBindDialog = false" />
      <Button
        label="Bind"
        icon="pi pi-check"
        :loading="committing"
        :disabled="!effectiveDate"
        @click="commitWithBind"
      />
    </template>
  </Dialog>

  <MemberFinderDialog
    v-model="showAddDriverFinder"
    title="Add driver"
    :allow-create="false"
    @select="onAddDriverMemberSelected"
  />
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import DatePicker from "primevue/datepicker";
import Dialog from "primevue/dialog";
import ProgressSpinner from "primevue/progressspinner";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import VehicleCard from "../components/VehicleCard.vue";
import DriverCard from "../components/DriverCard.vue";
import { removeVehicleAssignments } from "@/services/autoDriverAssignments";
import VehicleCoverageGrid from "../components/VehicleCoverageGrid.vue";
import SubstituteVehicleDialog from "../components/SubstituteVehicleDialog.vue";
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
  type AutoChangeLog,
} from "@/services/autoPolicyApi";
import { policiesApi, type Policy } from "@/services/policiesApi";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const policyId = Number(route.params.id);
// Present when resuming an existing unbound draft ("Continue Editing") so saving
// replaces that draft in place instead of creating a second AutoChangeLog entry.
const editLogId = route.query.editLogId ? Number(route.query.editLogId) : null;

const policy = ref<AutoPolicy | null>(null);
const mainPolicy = ref<Policy | null>(null);
const account = ref<Account | null>(null);
const members = ref<AccountMember[]>([]);
const loading = ref(true);
const committing = ref(false);
const activeTab = ref("vehicles");
const policyInfoPanelRef = ref<InstanceType<typeof PolicyInformationPanel> | null>(null);

const effectiveDate = ref<Date | null>(null);
const notes = ref("");

const vehicles = ref<AutoVehicle[]>([]);
const drivers = ref<AutoDriver[]>([]);

// Bind dialog state
const showDraftDialog = ref(false);
const showBindDialog = ref(false);
const bindPremium = ref<number | null>(null);
const bindStatementMonth = ref<Date | null>(null);

const bindNotes = ref("");

function toIso(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function addVehicle() {
  vehicles.value.push(newVehicle());
}
function removeVehicle(i: number) {
  const key = vehicles.value[i]?.vehicle_uuid;
  if (key) drivers.value = removeVehicleAssignments(drivers.value, vehicles.value, key);
  vehicles.value.splice(i, 1);
}

const showSubstituteDialog = ref(false);
const substituteTarget = ref<AutoVehicle | null>(null);

function openSubstitute(i: number) {
  substituteTarget.value = vehicles.value[i];
  showSubstituteDialog.value = true;
}

function applySubstitution(newV: AutoVehicle) {
  const idx = vehicles.value.findIndex(
    (v) => v.vehicle_uuid === substituteTarget.value?.vehicle_uuid,
  );
  if (idx !== -1) {
    const key = vehicles.value[idx]?.vehicle_uuid;
    if (key) drivers.value = removeVehicleAssignments(drivers.value, vehicles.value, key);
    vehicles.value.splice(idx, 1, newV);
    toast.add({
      severity: "info",
      summary: "Review replacement vehicle assignments",
      detail:
        "Assignments to the outgoing vehicle were cleared. Assign roles on the replacement vehicle before saving.",
      life: 6000,
    });
  }
  substituteTarget.value = null;
}
function removeDriver(i: number) {
  drivers.value.splice(i, 1);
}
const {
  showFinder: showAddDriverFinder,
  openFinder: openAddDriverFinder,
  onMemberSelected: onAddDriverMemberSelected,
} = useAddDriverViaMemberFinder((d) => drivers.value.push(d));

function resetBind() {
  bindPremium.value = null;
  bindNotes.value = "";
  bindStatementMonth.value = null;
}

function resetDraft() {
  effectiveDate.value = null;
  notes.value = "";
}

async function _doStructuralCommit(): Promise<AutoChangeLog | false> {
  if (!effectiveDate.value) {
    toast.add({ severity: "warn", summary: "Effective date is required", life: 3000 });
    return false;
  }
  // Named insureds / policy info live on a separate save button — persist them too
  await policyInfoPanelRef.value?.save();
  const payload = {
    after_state: { vehicles: vehicles.value, drivers: drivers.value },
    effective_date: toIso(effectiveDate.value),
    generate_document: true,
    ...(notes.value ? { notes: notes.value } : {}),
  };
  const changeLog = editLogId
    ? await autoApi.updateChange(policyId, editLogId, payload)
    : await autoApi.commitChange(policyId, payload);
  if (changeLog.document_generation_error) {
    toast.add({
      severity: "warn",
      summary: "Changes saved, but the change letter failed to generate",
      detail: changeLog.document_generation_error,
      life: 6000,
    });
  }
  return changeLog;
}

/** Save structural changes only, no financial transaction. */
async function commitStructural() {
  committing.value = true;
  try {
    const changeLog = await _doStructuralCommit();
    if (changeLog === false) return;
    showDraftDialog.value = false;
    toast.add({ severity: "success", summary: "Changes saved", life: 3000 });
    router.push(`/auto-policies/${policyId}`);
  } catch (err: unknown) {
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Failed to save changes.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    committing.value = false;
  }
}

/** Save structural changes AND record a PolicyEvent on the linked policy. */
async function commitWithBind() {
  if (!effectiveDate.value) {
    toast.add({ severity: "warn", summary: "Effective date is required", life: 3000 });
    return;
  }
  committing.value = true;
  try {
    const changeLog = await _doStructuralCommit();
    if (changeLog === false) return;
    const logId = changeLog.id;

    const linkedId = policy.value?.linked_policy_id;
    if (linkedId) {
      const policyVersion = mainPolicy.value?.version;
      if (policyVersion == null) {
        toast.add({
          severity: "error",
          summary: "Reload the policy before binding this change.",
          life: 4000,
        });
        return;
      }
      const statementMonth = bindStatementMonth.value
        ? toIso(bindStatementMonth.value).slice(0, 7)
        : toIso(effectiveDate.value!).slice(0, 7);
      const result = await policiesApi.action(linkedId, {
        action: "policy_change",
        version: policyVersion,
        start_date: toIso(effectiveDate.value!),
        premium: bindPremium.value,
        statement_month: statementMonth,
        notes: bindNotes.value || notes.value || undefined,
      });
      // link so deleting the event also reverts structural changes
      if (result.event?.id) {
        await autoApi.patchChangeFinancials(policyId, logId, {
          linked_policy_event_id: result.event.id,
        });
      }
      toast.add({
        severity: "success",
        summary: bindPremium.value == null ? "Change bound — premium pending" : "Changes bound",
        life: 3000,
      });
    } else {
      toast.add({ severity: "success", summary: "Changes saved", life: 3000 });
    }

    showBindDialog.value = false;
    router.push(`/auto-policies/${policyId}`);
  } catch (err: unknown) {
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Failed to bind changes.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    committing.value = false;
  }
}

onMounted(async () => {
  try {
    const [p, snapshot] = await Promise.all([
      autoApi.getPolicy(policyId),
      autoApi.startChange(policyId),
    ]);
    policy.value = p;
    vehicles.value = snapshot.vehicles.map((v) => ({
      ...v,
      coverages: normalizeCoverages(v.coverages, v.ownership),
    }));
    drivers.value = snapshot.drivers;

    if (p.linked_policy_id) {
      try {
        mainPolicy.value = await policiesApi.get(p.linked_policy_id);
      } catch {
        /* non-fatal */
      }
    }
    if (p.client_customer_code) {
      try {
        account.value = await accountsApi.get(p.client_customer_code);
      } catch {
        /* non-fatal */
      }
      try {
        members.value = await membersApi.listForAccount(p.client_customer_code);
      } catch {
        /* non-fatal */
      }
    }

    if (editLogId) {
      const existing = await autoApi.getChange(policyId, editLogId);
      effectiveDate.value = existing.effective_date
        ? new Date(existing.effective_date + "T00:00:00")
        : null;
      notes.value = existing.notes ?? "";
    }
  } catch {
    toast.add({ severity: "error", summary: "Failed to load policy", life: 3000 });
  } finally {
    loading.value = false;
  }
});
</script>

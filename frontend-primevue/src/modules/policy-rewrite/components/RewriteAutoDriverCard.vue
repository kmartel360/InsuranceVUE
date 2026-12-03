<template>
  <Card :class="{ 'driver-card-compact': compact }">
    <template #title>
      <div
        class="flex items-center justify-between cursor-pointer select-none"
        @click="collapsed = !collapsed"
      >
        <span
          class="text-sm font-semibold text-surface-500 uppercase tracking-wider flex items-center gap-2"
        >
          <i
            :class="collapsed ? 'pi pi-chevron-right' : 'pi pi-chevron-down'"
            class="text-xs text-surface-400"
          />
          <template v-if="compact && driver.first_name"
            >{{ driver.first_name }} {{ driver.last_name }}</template
          >
          <template v-else>Driver {{ index + 1 }}</template>
          <span v-if="!compact && driver.first_name" class="text-xs text-surface-400 font-normal">
            {{ driver.first_name }} {{ driver.last_name }}
          </span>
          <span
            v-if="driver.member_id"
            class="inline-flex items-center rounded-[2px] border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[11px] font-semibold text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300"
          >
            <i class="pi pi-link mr-1" />linked
          </span>
        </span>
        <div class="flex items-center gap-1" @click.stop>
          <Button
            v-if="allowMemberLookup !== false"
            icon="pi pi-search"
            text
            size="small"
            class="h-7! w-7!"
            aria-label="Link existing driver"
            v-tooltip="'Link existing driver'"
            @click="showMemberFinder = true"
          />
          <Button
            icon="pi pi-trash"
            text
            severity="danger"
            size="small"
            class="h-7! w-7!"
            aria-label="Remove driver"
            v-tooltip="'Remove driver'"
            @click="emit('remove')"
          />
        </div>
      </div>
    </template>
    <template #content>
      <div
        v-show="!collapsed"
        :class="{ 'driver-edit-columns': compact, 'bg-surface-50': compact }"
      >
        <section class="driver-details-pane min-w-0">
          <h4 v-if="compact" class="m-0 mb-3 text-xs font-semibold uppercase text-surface-500">
            Driver Details
          </h4>
          <div class="driver-details-fields">
            <!-- Identity -->
            <slot name="member" />
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-4 mb-4">
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >First Name *</label
                >
                <InputText
                  :model-value="driver.first_name"
                  :readonly="readonlyIdentity"
                  placeholder="Jane"
                  fluid
                  @update:model-value="update('first_name', $event as string)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Last Name *</label
                >
                <InputText
                  :model-value="driver.last_name"
                  :readonly="readonlyIdentity"
                  placeholder="Doe"
                  fluid
                  @update:model-value="update('last_name', $event as string)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Date of Birth</label
                >
                <InputText
                  :model-value="driver.date_of_birth ?? ''"
                  type="date"
                  fluid
                  @update:model-value="update('date_of_birth', $event || null)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Gender</label
                >
                <Select
                  :model-value="driver.gender"
                  :options="genders ?? GENDERS"
                  placeholder="Select"
                  show-clear
                  fluid
                  @update:model-value="update('gender', $event)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Marital Status</label
                >
                <Select
                  :model-value="driver.marital_status"
                  :options="MARITAL_STATUSES"
                  placeholder="Select"
                  show-clear
                  fluid
                  @update:model-value="update('marital_status', $event)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Relationship</label
                >
                <Select
                  :model-value="driver.relationship"
                  :options="RELATIONSHIPS"
                  placeholder="Select"
                  show-clear
                  fluid
                  @update:model-value="update('relationship', $event)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Occupation</label
                >
                <InputText
                  :model-value="driver.occupation ?? ''"
                  placeholder="e.g. Teacher"
                  fluid
                  @update:model-value="update('occupation', $event || null)"
                />
              </div>
              <div class="flex items-center gap-2 pt-5">
                <Checkbox
                  :input-id="`retired-${uid}`"
                  :model-value="driver.retired ?? false"
                  binary
                  @update:model-value="update('retired', $event)"
                />
                <label :for="`retired-${uid}`" class="text-sm text-surface-700 cursor-pointer"
                  >Retired</label
                >
              </div>
            </div>

            <!-- Licence -->
            <div class="grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-4 mb-4">
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Licence #</label
                >
                <InputText
                  :model-value="driver.licence_number ?? ''"
                  placeholder="A1234-56789-01234"
                  fluid
                  @update:model-value="update('licence_number', $event || null)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Province</label
                >
                <Select
                  :model-value="driver.licence_province"
                  :options="PROVINCES"
                  placeholder="ON"
                  fluid
                  @update:model-value="update('licence_province', $event)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Licence Class</label
                >
                <Select
                  :model-value="driver.licence_class"
                  :options="licenceClasses ?? LICENCE_CLASSES"
                  placeholder="G"
                  fluid
                  @update:model-value="update('licence_class', $event)"
                />
              </div>
              <div
                v-if="driver.vehicle_assignments == null && driver.role"
                class="flex flex-col gap-1"
              >
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Legacy policy role</label
                >
                <span class="text-sm text-surface-700"
                  >{{ driver.role }} — vehicle roles below are recorded separately.</span
                >
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >G1 Date</label
                >
                <InputText
                  :model-value="driver.g1_date ?? ''"
                  type="date"
                  fluid
                  @update:model-value="update('g1_date', $event || null)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >G2 Date</label
                >
                <InputText
                  :model-value="driver.g2_date ?? ''"
                  type="date"
                  fluid
                  @update:model-value="update('g2_date', $event || null)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >G Date</label
                >
                <InputText
                  :model-value="driver.g_date ?? ''"
                  type="date"
                  fluid
                  @update:model-value="update('g_date', $event || null)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Years Licensed</label
                >
                <InputNumber
                  :model-value="driver.years_licensed"
                  :min="0"
                  placeholder="10"
                  fluid
                  @update:model-value="update('years_licensed', $event)"
                />
              </div>
              <div class="flex items-center gap-2 pt-5">
                <Checkbox
                  :input-id="`dt-${uid}`"
                  :model-value="driver.drivers_training ?? false"
                  binary
                  @update:model-value="update('drivers_training', $event)"
                />
                <label :for="`dt-${uid}`" class="text-sm text-surface-700 cursor-pointer"
                  >Driver Training</label
                >
              </div>
            </div>
            <slot name="assignment" />
            <section class="mb-4 space-y-2" aria-label="Vehicle assignments">
              <h4 class="text-sm font-semibold text-surface-900 m-0">Vehicle assignments</h4>
              <p class="text-sm text-surface-700 m-0">
                One role per vehicle. Blank means not recorded.
              </p>
              <p v-if="suggestedRole" class="text-sm text-surface-700 m-0">
                Age at policy effective date suggests {{ suggestedRole }} for a non-principal
                driver. Select a role to confirm.
              </p>
              <div
                v-for="(vehicle, vehicleIndex) in vehicles ?? []"
                :key="vehicle.vehicle_uuid ?? vehicleIndex"
                class="flex flex-col sm:flex-row sm:items-center gap-2"
              >
                <label
                  :for="`assignment-${uid}-${vehicleIndex}`"
                  class="text-sm text-surface-700 flex-1"
                >
                  {{ vehicle.year }} {{ vehicle.make }} {{ vehicle.model }}
                </label>
                <Select
                  :input-id="`assignment-${uid}-${vehicleIndex}`"
                  :model-value="
                    assignments.find((entry) => entry.vehicle_key === vehicle.vehicle_uuid)?.role ??
                    null
                  "
                  :options="DRIVER_ROLE_OPTIONS"
                  option-label="label"
                  option-value="value"
                  show-clear
                  placeholder="Not recorded"
                  class="w-full sm:w-64"
                  :disabled="!vehicle.vehicle_uuid"
                  :aria-label="`Role for vehicle ${vehicleIndex + 1}`"
                  @update:model-value="assignVehicle(vehicle.vehicle_uuid, $event)"
                />
              </div>
              <p
                v-if="assignments.some((entry) => entry.role === 'excluded')"
                class="text-sm text-surface-700 m-0"
              >
                OPCF 28A: excluded on the selected automobiles. Form scope also addresses temporary
                substitutes and newly acquired automobiles.
              </p>
            </section>

            <!-- Insurance history -->
            <div class="grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-3 mb-4">
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Continuously Insured Since</label
                >
                <InputText
                  :model-value="driver.continuously_insured_since ?? ''"
                  type="date"
                  fluid
                  @update:model-value="update('continuously_insured_since', $event || null)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Current Carrier</label
                >
                <InputText
                  :model-value="driver.current_carrier ?? ''"
                  placeholder="Intact"
                  fluid
                  @update:model-value="update('current_carrier', $event || null)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >With Current Company Since</label
                >
                <InputText
                  :model-value="driver.current_company_since ?? ''"
                  type="date"
                  fluid
                  @update:model-value="update('current_company_since', $event || null)"
                />
              </div>
            </div>
          </div>
        </section>
        <section class="driver-history-pane min-w-0">
          <!-- Convictions -->
          <div class="mb-4">
            <div class="flex items-center justify-between mb-2">
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
                Convictions
              </p>
              <Button
                icon="pi pi-plus"
                label="Add"
                size="small"
                severity="secondary"
                text
                @click="addConviction"
              />
            </div>
            <DataTable
              v-if="(driver.convictions ?? []).length"
              :value="driver.convictions ?? []"
              size="small"
              class="text-xs"
            >
              <Column header="Type" class="min-w-36">
                <template #body="{ index: i }">
                  <InputText
                    :model-value="driver.convictions![i].conviction_type ?? ''"
                    placeholder="Speeding"
                    fluid
                    class="text-xs"
                    @update:model-value="updateConviction(i, 'conviction_type', $event || null)"
                  />
                </template>
              </Column>
              <Column header="Date" style="width: 140px">
                <template #body="{ index: i }">
                  <InputText
                    :model-value="driver.convictions![i].date ?? ''"
                    type="date"
                    fluid
                    class="text-xs"
                    @update:model-value="updateConviction(i, 'date', $event || null)"
                  />
                </template>
              </Column>
              <Column header="Severity" style="width: 130px">
                <template #body="{ index: i }">
                  <Select
                    :model-value="driver.convictions![i].severity"
                    :options="SEVERITIES"
                    placeholder="Select"
                    fluid
                    @update:model-value="updateConviction(i, 'severity', $event)"
                  />
                </template>
              </Column>
              <Column header="km/h (source)" style="width: 100px">
                <template #body="{ index: i }">
                  <InputNumber
                    :model-value="driver.convictions![i].speed_kmh ?? null"
                    :min="0"
                    fluid
                    :use-grouping="false"
                    @update:model-value="updateConviction(i, 'speed_kmh', $event)"
                  />
                </template>
              </Column>
              <Column style="width: 48px">
                <template #body="{ index: i }">
                  <Button
                    icon="pi pi-times"
                    text
                    severity="danger"
                    size="small"
                    class="h-7! w-7!"
                    aria-label="Remove conviction"
                    @click="removeConviction(i)"
                  />
                </template>
              </Column>
            </DataTable>
            <p v-else class="text-xs text-surface-400 m-0">None</p>
          </div>

          <!-- Claims -->
          <div class="mb-4">
            <div class="flex items-center justify-between mb-2">
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
                Claims
              </p>
              <Button
                icon="pi pi-plus"
                label="Add"
                size="small"
                severity="secondary"
                text
                @click="addClaim"
              />
            </div>
            <DataTable
              v-if="(driver.claims ?? []).length"
              :value="driver.claims ?? []"
              size="small"
              class="text-xs"
            >
              <Column header="Description" class="min-w-40">
                <template #body="{ index: i }">
                  <InputText
                    :model-value="driver.claims![i].description ?? ''"
                    placeholder="Rear-end collision"
                    fluid
                    class="text-xs"
                    @update:model-value="updateClaim(i, 'description', $event || null)"
                  />
                </template>
              </Column>
              <Column header="Date" style="width: 140px">
                <template #body="{ index: i }">
                  <InputText
                    :model-value="driver.claims![i].date ?? ''"
                    type="date"
                    fluid
                    class="text-xs"
                    @update:model-value="updateClaim(i, 'date', $event || null)"
                  />
                </template>
              </Column>
              <Column header="Vehicle involved" class="min-w-36">
                <template #body="{ index: i }">
                  <InputText
                    :model-value="driver.claims![i].vehicle_involved ?? ''"
                    fluid
                    class="text-xs"
                    @update:model-value="updateClaim(i, 'vehicle_involved', $event || null)"
                  />
                </template>
              </Column>
              <Column header="Payments" class="min-w-36">
                <template #body="{ index: i }">
                  <div
                    v-for="(payment, kind) in driver.claims![i].payments ?? {}"
                    :key="kind"
                    class="text-surface-700"
                  >
                    {{ kind }}:
                    {{ payment == null ? "Not recorded" : `$${payment.toLocaleString("en-CA")}` }}
                  </div>
                  <span v-if="!driver.claims![i].payments" class="text-surface-500"
                    >Not recorded</span
                  >
                </template>
              </Column>
              <Column header="Fault" style="width: 180px">
                <template #body="{ index: i }">
                  <Select
                    :model-value="driver.claims![i].at_fault"
                    aria-label="Claim fault"
                    :options="faultOptions"
                    option-label="label"
                    option-value="value"
                    placeholder="Not recorded"
                    @update:model-value="updateClaim(i, 'at_fault', $event)"
                  />
                </template>
              </Column>
              <Column style="width: 48px">
                <template #body="{ index: i }">
                  <Button
                    icon="pi pi-times"
                    text
                    severity="danger"
                    size="small"
                    class="h-7! w-7!"
                    aria-label="Remove claim"
                    @click="removeClaim(i)"
                  />
                </template>
              </Column>
            </DataTable>
            <p v-else class="text-xs text-surface-400 m-0">None</p>
          </div>

          <section class="mb-4" aria-label="Licence suspensions">
            <div class="flex items-center justify-between mb-2">
              <h4 class="text-sm font-semibold text-surface-900 m-0">Licence suspensions</h4>
              <Button
                icon="pi pi-plus"
                label="Add suspension"
                size="small"
                severity="secondary"
                text
                @click="addSuspension"
              />
            </div>
            <DataTable
              v-if="driver.suspensions?.length"
              :value="driver.suspensions"
              size="small"
              class="text-xs"
            >
              <Column header="Reason"
                ><template #body="{ index: i }">
                  <InputText
                    :model-value="driver.suspensions![i].description ?? ''"
                    fluid
                    aria-label="Suspension reason"
                    @update:model-value="updateSuspension(i, 'description', $event || null)"
                  /> </template
              ></Column>
              <Column header="Start date"
                ><template #body="{ index: i }">
                  <InputText
                    type="date"
                    :model-value="driver.suspensions![i].date ?? ''"
                    fluid
                    aria-label="Suspension start date"
                    @update:model-value="updateSuspension(i, 'date', $event || null)"
                  /> </template
              ></Column>
              <Column header="Months"
                ><template #body="{ index: i }">
                  <InputNumber
                    :model-value="driver.suspensions![i].duration_months ?? null"
                    :min="0"
                    :use-grouping="false"
                    fluid
                    aria-label="Suspension months"
                    @update:model-value="updateSuspension(i, 'duration_months', $event)"
                  /> </template
              ></Column>
              <Column header="Reinstatement"
                ><template #body="{ index: i }">
                  <InputText
                    type="date"
                    :model-value="driver.suspensions![i].reinstate_date ?? ''"
                    fluid
                    aria-label="Suspension reinstatement"
                    @update:model-value="updateSuspension(i, 'reinstate_date', $event || null)"
                  /> </template
              ></Column>
              <Column
                ><template #body="{ index: i }">
                  <Button
                    icon="pi pi-times"
                    text
                    severity="danger"
                    size="small"
                    class="h-7! w-7!"
                    aria-label="Remove suspension"
                    @click="
                      update(
                        'suspensions',
                        driver.suspensions!.filter((_, index) => index !== i),
                      )
                    "
                  /> </template
              ></Column>
            </DataTable>
            <p v-else class="text-sm text-surface-700 m-0">No licence suspensions recorded.</p>
          </section>
          <!-- Lapses -->
          <div>
            <div class="flex items-center justify-between mb-2">
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
                Coverage Lapses
              </p>
              <Button
                icon="pi pi-plus"
                label="Add"
                size="small"
                severity="secondary"
                text
                @click="addLapse"
              />
            </div>
            <DataTable
              v-if="(driver.lapses ?? []).length"
              :value="driver.lapses ?? []"
              size="small"
              class="text-xs"
            >
              <Column header="Reason" class="min-w-36">
                <template #body="{ index: i }">
                  <InputText
                    :model-value="driver.lapses![i].description ?? ''"
                    placeholder="Non-payment"
                    fluid
                    class="text-xs"
                    @update:model-value="updateLapse(i, 'description', $event || null)"
                  />
                </template>
              </Column>
              <Column header="Date" style="width: 140px">
                <template #body="{ index: i }">
                  <InputText
                    :model-value="driver.lapses![i].date ?? ''"
                    type="date"
                    fluid
                    class="text-xs"
                    @update:model-value="updateLapse(i, 'date', $event || null)"
                  />
                </template>
              </Column>
              <Column header="Months" style="width: 90px">
                <template #body="{ index: i }">
                  <InputNumber
                    :model-value="driver.lapses![i].duration_months ?? null"
                    :min="1"
                    :use-grouping="false"
                    fluid
                    @update:model-value="updateLapse(i, 'duration_months', $event)"
                  />
                </template>
              </Column>
              <Column header="Reinstate" style="width: 140px">
                <template #body="{ index: i }">
                  <InputText
                    :model-value="driver.lapses![i].reinstate_date ?? ''"
                    type="date"
                    fluid
                    class="text-xs"
                    @update:model-value="updateLapse(i, 'reinstate_date', $event || null)"
                  />
                </template>
              </Column>
              <Column style="width: 48px">
                <template #body="{ index: i }">
                  <Button
                    icon="pi pi-times"
                    text
                    severity="danger"
                    size="small"
                    class="h-7! w-7!"
                    aria-label="Remove lapse"
                    @click="removeLapse(i)"
                  />
                </template>
              </Column>
            </DataTable>
            <p v-else class="text-xs text-surface-400 m-0">None</p>
          </div>
        </section>
      </div>
    </template>
  </Card>

  <MemberFinderDialog
    v-model="showMemberFinder"
    title="Link existing driver"
    :allow-create="Boolean(createMember)"
    @select="onMemberSelected"
    @create-new="onCreateNewMember"
  />

  <Dialog
    v-model:visible="showCandidateChooser"
    header="Multiple driving histories found"
    modal
    :style="{ width: '640px', maxWidth: '95vw' }"
    @hide="dismissCandidateChooser"
  >
    <p class="text-sm text-surface-500 mb-3">
      This person has driver records on file that don't agree with each other. Pick the one to pull
      history from — or close this to link with no pre-fill.
    </p>
    <div class="flex flex-col gap-2">
      <div
        v-for="c in pendingCandidates"
        :key="c.id"
        class="border border-surface-200 rounded-[2px] p-3 cursor-pointer hover:bg-surface-50"
        @click="chooseCandidate(c)"
      >
        <div class="text-sm font-semibold tabular-nums text-surface-900">
          Policy #{{ c.auto_policy_id ?? "—" }} — updated
          {{ c.added_date ?? "unknown date" }}
        </div>
        <div class="text-xs tabular-nums text-surface-500">
          Licence: {{ c.licence_number ?? "—" }} ({{ c.licence_province ?? "—" }}) · DOB:
          {{ c.date_of_birth ?? "—" }}
        </div>
      </div>
    </div>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed } from "vue";
import Card from "primevue/card";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import { useToast } from "primevue/usetoast";
import MemberFinderDialog from "@/components/members/MemberFinderDialog.vue";
import type { MemberSearchResult } from "@/services/accountsApi";
import { autoReferenceApi } from "../services/autoReferenceApi";
import {
  type AutoDriver,
  type AutoDriverRole,
  type AutoDriverSuspension,
  type AutoVehicle,
} from "@/modules/policy-rewrite/services/autoEditor";
import {
  DRIVER_ROLE_OPTIONS,
  driverAssignments,
  suggestedDriverRole,
} from "@/modules/policy-rewrite/services/autoDriverAssignments";

const props = withDefaults(
  defineProps<{
    modelValue: AutoDriver;
    effectiveDate?: string | null;
    index: number;
    vehicles?: AutoVehicle[];
    allowMemberLookup?: boolean;
    readonlyIdentity?: boolean;
    licenceClasses?: string[];
    genders?: string[];
    selectMember?: (member: MemberSearchResult) => Promise<void>;
    createMember?: (seed: { first_name: string; last_name: string; dob: string | null }) => void;
    compact?: boolean;
  }>(),
  { allowMemberLookup: true, compact: false },
);
const emit = defineEmits<{
  "update:modelValue": [d: AutoDriver];
  remove: [];
}>();

const uid = Math.random().toString(36).slice(2, 8);
const driver = computed(() => props.modelValue);
const toast = useToast();
const showMemberFinder = ref(false);
// Collapse drivers that already have a name by default — keep brand-new,
// still-blank entries expanded so the agent can fill them in right away.
const collapsed = ref(
  !props.compact && !!(props.modelValue.first_name && props.modelValue.last_name),
);

const GENDERS = ["Male", "Female", "Non-binary", "Prefer not to say"];
const MARITAL_STATUSES = ["Single", "Married", "Common-law", "Divorced", "Widowed", "Separated"];
const RELATIONSHIPS = ["Self", "Spouse", "Child", "Parent", "Sibling", "Other"];
const LICENCE_CLASSES = ["G", "G2", "G1", "M", "M2", "M1", "A", "AZ", "B", "C", "D", "DZ", "E", "F"];
const PROVINCES = ["ON", "AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "PE", "QC", "SK", "YT"];
const assignments = computed(() => driverAssignments(driver.value, props.vehicles ?? []));
const suggestedRole = computed(() =>
  suggestedDriverRole(driver.value.date_of_birth, props.effectiveDate),
);
function assignVehicle(key: string | undefined, role: AutoDriverRole | null) {
  if (!key) return;
  const updated = assignments.value.filter((entry) => entry.vehicle_key !== key);
  if (role) updated.push({ vehicle_key: key, role });
  const roles = new Set(updated.map((entry) => entry.role));
  const principal = updated.filter((entry) => entry.role === "principal");
  emit("update:modelValue", {
    ...driver.value,
    vehicle_assignments: updated,
    role: roles.size === 1 ? updated[0]!.role : null,
    principal_vehicle_id:
      principal.length === 1
        ? (props.vehicles?.find((vehicle) => vehicle.vehicle_uuid === principal[0]!.vehicle_key)
            ?.id ?? null)
        : null,
  });
}
function addSuspension() {
  update("suspensions", [
    ...(driver.value.suspensions ?? []),
    { date: null, description: null, duration_months: null, reinstate_date: null },
  ]);
}
function updateSuspension<K extends keyof AutoDriverSuspension>(
  index: number,
  field: K,
  value: AutoDriverSuspension[K],
) {
  update(
    "suspensions",
    (driver.value.suspensions ?? []).map((entry, i) =>
      i === index ? { ...entry, [field]: value } : entry,
    ),
  );
}
const SEVERITIES = ["Minor", "Major", "Criminal"];
const faultOptions = [
  { label: "Not recorded", value: null },
  { label: "At fault", value: true },
  { label: "Not at fault", value: false },
];

function update<K extends keyof AutoDriver>(key: K, val: AutoDriver[K]) {
  emit("update:modelValue", { ...props.modelValue, [key]: val });
}

function onCreateNewMember(seed: { first_name: string; last_name: string; dob: string | null }) {
  showMemberFinder.value = false;
  props.createMember?.(seed);
}

/** Link this card to an existing AccountMember and pull their most recent
 * driving history (license, G-dates, claims, convictions, etc.) forward from
 * whatever other policy they were last a driver on, if any. */
async function onMemberSelected(member: MemberSearchResult) {
  showMemberFinder.value = false;
  if (props.selectMember) {
    await props.selectMember(member);
    return;
  }

  try {
    const { data: latest, candidates } = await autoReferenceApi.getLatestDriverForMember(
      member.id,
      props.modelValue.id,
    );
    const merged: AutoDriver = {
      ...props.modelValue,
      member_id: member.id,
      first_name: member.first_name || props.modelValue.first_name,
      last_name: member.last_name || props.modelValue.last_name,
      date_of_birth: member.dob ?? props.modelValue.date_of_birth ?? null,
    };
    if (candidates && candidates.length) {
      pendingCandidates.value = candidates;
      driverPendingUpdate.value = merged;
      showCandidateChooser.value = true;
      return;
    }
    if (latest) {
      applyHistory(merged, latest);
      toast.add({
        severity: "success",
        summary: "Driver linked",
        detail: "Pre-filled from their most recent policy.",
        life: 4000,
      });
    } else {
      toast.add({
        severity: "success",
        summary: "Driver linked",
        detail: "No prior driving history found for this person yet.",
        life: 4000,
      });
    }
    emit("update:modelValue", merged);
    return;
  } catch {
    toast.add({
      severity: "warn",
      summary: "Linked, but history lookup failed",
      detail: "Driver linked; could not fetch prior history.",
      life: 4000,
    });
  }

  emit("update:modelValue", {
    ...props.modelValue,
    member_id: member.id,
    first_name: member.first_name || props.modelValue.first_name,
    last_name: member.last_name || props.modelValue.last_name,
    date_of_birth: member.dob ?? props.modelValue.date_of_birth ?? null,
  });
}

function applyHistory(target: AutoDriver, source: AutoDriver) {
  const {
    id,
    auto_policy_id,
    added_date,
    removed_date,
    first_name,
    last_name,
    date_of_birth,
    member_id,
    vehicle_assignments: _otherAssignments,
    principal_vehicle_id: _otherPrincipal,
    role: _otherRole,
    ...history
  } = source;
  Object.assign(target, history);
}

const showCandidateChooser = ref(false);
const pendingCandidates = ref<AutoDriver[]>([]);
const driverPendingUpdate = ref<AutoDriver | null>(null);

function chooseCandidate(candidate: AutoDriver) {
  const pending = driverPendingUpdate.value;
  driverPendingUpdate.value = null;
  pendingCandidates.value = [];
  showCandidateChooser.value = false;
  if (pending) {
    applyHistory(pending, candidate);
    emit("update:modelValue", pending);
  }
}

function dismissCandidateChooser() {
  const pending = driverPendingUpdate.value;
  driverPendingUpdate.value = null;
  pendingCandidates.value = [];
  if (pending) {
    emit("update:modelValue", pending);
  }
}

function addConviction() {
  update("convictions", [
    ...(props.modelValue.convictions ?? []),
    { id: crypto.randomUUID(), date: null, conviction_type: null, severity: null },
  ]);
}
function removeConviction(i: number) {
  update(
    "convictions",
    (props.modelValue.convictions ?? []).filter((_, idx) => idx !== i),
  );
}
function updateConviction(i: number, field: string, val: unknown) {
  update(
    "convictions",
    (props.modelValue.convictions ?? []).map((c, idx) => (idx === i ? { ...c, [field]: val } : c)),
  );
}

function addClaim() {
  update("claims", [
    ...(props.modelValue.claims ?? []),
    { id: crypto.randomUUID(), date: null, at_fault: null, description: null },
  ]);
}
function removeClaim(i: number) {
  update(
    "claims",
    (props.modelValue.claims ?? []).filter((_, idx) => idx !== i),
  );
}
function updateClaim(i: number, field: string, val: unknown) {
  update(
    "claims",
    (props.modelValue.claims ?? []).map((c, idx) => {
      if (idx !== i) return c;
      return {
        ...c,
        [field]: val,
        ...(field === "at_fault" && c.source_charge !== undefined
          ? {
              source_charge:
                val === true ? ("Yes" as const) : val === false ? ("No" as const) : null,
            }
          : {}),
      };
    }),
  );
}

function addLapse() {
  update("lapses", [
    ...(props.modelValue.lapses ?? []),
    {
      id: crypto.randomUUID(),
      date: null,
      duration_months: null,
      description: null,
      reinstate_date: null,
    },
  ]);
}
function removeLapse(i: number) {
  update(
    "lapses",
    (props.modelValue.lapses ?? []).filter((_, idx) => idx !== i),
  );
}
function updateLapse(i: number, field: string, val: unknown) {
  update(
    "lapses",
    (props.modelValue.lapses ?? []).map((l, idx) => (idx === i ? { ...l, [field]: val } : l)),
  );
}
</script>

<style scoped>
.driver-card-compact :deep(.p-card-body) {
  padding: 0;
  gap: 0;
}
.driver-card-compact :deep(.p-card-title) {
  padding: 0.65rem 0.85rem;
}
.driver-card-compact :deep(.p-card-title > div) {
  gap: 0.75rem;
  flex-wrap: wrap;
}
.driver-card-compact :deep(.p-card-title > div > span) {
  text-transform: none;
  letter-spacing: 0;
  color: var(--p-text-color);
}
.driver-edit-columns {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 1.5rem;
  padding: 1rem;
}
.driver-card-compact .driver-details-fields {
  border: 1px solid var(--p-content-border-color);
  border-radius: 2px;
  background: var(--p-content-background);
}
.driver-card-compact .driver-details-fields > .grid {
  display: flex;
  flex-direction: column;
  gap: 0;
  margin-bottom: 0;
}
.driver-card-compact .driver-details-fields > .grid > div {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.4rem 0.65rem;
  min-height: 38px;
  border-bottom: 1px solid var(--p-content-border-color);
}
.driver-card-compact .driver-details-fields > .grid:last-child > div:last-child {
  border-bottom: 0;
}
.driver-card-compact .driver-details-fields > .grid > div > label {
  flex: 1;
  font-size: 0.8rem;
  text-transform: none;
  letter-spacing: 0;
  font-weight: 400;
  color: var(--p-text-color);
}
.driver-card-compact .driver-details-fields > .grid > div > :not(label) {
  flex: 0 1 58%;
  min-width: 0;
}
.driver-card-compact .driver-details-fields > .grid > div:has(> .p-checkbox) {
  flex-direction: row-reverse;
}
.driver-card-compact .driver-details-fields > .grid > div > .p-checkbox {
  flex: 0 0 auto;
}
.driver-card-compact .driver-details-fields > section {
  padding: 0.65rem;
  margin-bottom: 0;
  border-bottom: 1px solid var(--p-content-border-color);
}
.driver-card-compact :deep(.p-inputtext),
.driver-card-compact :deep(.p-select-label) {
  min-width: 0;
  padding: 0.3rem 0.45rem;
  font-size: 0.8rem;
}
.driver-card-compact :deep(.p-select-dropdown) {
  width: 1.8rem;
}
.driver-card-compact .driver-history-pane > div,
.driver-card-compact .driver-history-pane > section {
  border: 1px solid var(--p-content-border-color);
  border-radius: 2px;
  padding: 0.65rem;
  background: var(--p-content-background);
}
.driver-card-compact .driver-history-pane :deep(.p-datatable-table-container) {
  overflow-x: auto;
}
.driver-card-compact .driver-history-pane :deep(.p-datatable-table) {
  min-width: 36rem;
}
.driver-card-compact .driver-history-pane :deep(.p-datatable-thead > tr > th),
.driver-card-compact .driver-history-pane :deep(.p-datatable-tbody > tr > td) {
  padding: 0.4rem;
}
@media (min-width: 1280px) {
  .driver-edit-columns {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  }
}
</style>

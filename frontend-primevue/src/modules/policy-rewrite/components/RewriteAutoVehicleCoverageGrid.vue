<template>
  <div :class="embedded ? 'coverage-grid-embedded' : 'im-panel overflow-hidden'">
    <div
      v-if="!embedded || importFile"
      class="flex flex-wrap gap-2 items-center justify-between px-3 py-2.5 bg-surface-50"
      :class="{ 'cursor-pointer select-none': !embedded }"
      @click="!embedded && (collapsed = !collapsed)"
    >
      <h3 class="text-sm font-semibold text-surface-900 m-0 flex items-center gap-2">
        <template v-if="!embedded">
          <i
            :class="collapsed ? 'pi pi-chevron-right' : 'pi pi-chevron-down'"
            class="text-xs text-surface-400"
          />
          <i class="pi pi-car text-sm text-surface-500" />
          {{ vehicleLabel }}
          <span v-if="collapsed" class="text-xs text-surface-400 font-normal">{{
            activeCoverageSummary
          }}</span>
        </template>
        <template v-else>Coverages</template>
      </h3>
      <label v-if="importFile" :for="`pdf-import-${vehicleIdx}`" class="cursor-pointer" @click.stop>
        <Button
          label="Import from Applied PDF"
          icon="pi pi-upload"
          size="small"
          severity="secondary"
          text
          as="span"
        />
        <input
          :id="`pdf-import-${vehicleIdx}`"
          type="file"
          accept=".pdf"
          class="hidden"
          @change="onImportFile"
        />
      </label>
    </div>

    <div v-show="embedded || !collapsed" :class="embedded ? 'min-w-0' : 'p-3 overflow-x-auto'">
      <h4
        v-if="embedded && !importFile"
        class="m-0 mb-3 text-xs font-semibold uppercase text-surface-500"
      >
        Coverages
      </h4>
      <p v-if="excludedDrivers.length" class="text-sm text-surface-700 m-0 mb-3">
        OPCF 28A — excluded from this vehicle: {{ excludedDrivers.join(", ") }}. Managed through
        driver assignments.
      </p>
      <Message
        v-if="
          catalogue &&
          modelValue.some(
            (row) => row.coverage_code === 'dcpd' && row.is_waived && !row.is_unrecorded,
          )
        "
        severity="info"
        :closable="false"
        class="mb-3"
      >
        DCPD declined (OPCF 49): Collision, All Perils and OPCF 20 are unavailable. Recorded
        deductibles are retained.
      </Message>
      <Message
        v-for="error in catalogueErrors"
        :key="error"
        severity="warn"
        :closable="false"
        class="mb-3"
      >
        {{ error }} Existing selections are preserved; review before saving.
      </Message>
      <Message v-if="unknownRows.length" severity="warn" :closable="false" class="mb-3">
        Unrecognized recorded coverages are preserved, not reinterpreted:
        <ul class="m-0 mt-1 pl-4">
          <li v-for="row in unknownRows" :key="row.coverage_code">
            {{ row.coverage_code }} — {{ row.is_waived ? "declined / unrecorded" : "included" }};
            limit {{ row.limit_amount ?? "not recorded" }}, deductible
            {{ row.deductible ?? "not recorded" }}.
          </li>
        </ul>
      </Message>
      <!-- Applied quote bar -->
      <div
        v-if="vehicle.class_rating || vehicle.liability_star || vehicle.quoted_premium != null"
        class="flex flex-wrap items-center gap-4 mb-3 px-3 py-1.5 bg-surface-50 rounded-[2px] border border-surface-200 text-xs tabular-nums text-surface-700"
      >
        <template v-if="vehicle.class_rating || vehicle.liability_star">
          <i class="pi pi-star-fill text-amber-500 text-xs" />
          <span
            >Class <strong class="text-surface-900">{{ vehicle.class_rating ?? "—" }}</strong></span
          >
          <span class="text-surface-300">|</span>
          <span
            >Liability ★
            <strong class="text-surface-900">{{ vehicle.liability_star ?? "—" }}</strong></span
          >
          <span class="text-surface-300">|</span>
          <span
            >Collision ★
            <strong class="text-surface-900">{{ vehicle.collision_star ?? "—" }}</strong></span
          >
          <span class="text-surface-300">|</span>
        </template>
        <span class="flex items-center gap-1.5">
          <i class="pi pi-dollar text-surface-400 text-xs" />
          <span>Vehicle total</span>
          <InputNumber
            :model-value="vehicle.quoted_premium ?? null"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min="0"
            input-class="text-right w-28 text-xs font-semibold text-primary h-6 px-1.5"
            placeholder="—"
            @update:model-value="
              emit('update:vehicle', { ...vehicle, quoted_premium: $event ?? null })
            "
          />
        </span>
      </div>

      <!-- Main coverages -->
      <div class="overflow-x-auto mb-4">
        <div
          class="coverage-main-table border border-surface-200 rounded-[2px] overflow-hidden min-w-[620px]"
        >
        <div
          class="grid grid-cols-[200px_1fr_1fr_80px] gap-0 bg-surface-50 border-b border-surface-200 px-3 py-2"
        >
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Coverage</span
          >
          <span
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider text-right pr-3"
            >Limit</span
          >
          <span
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider text-right pr-3"
            >Deductible</span
          >
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider text-center"
            >Active</span
          >
        </div>

        <template
          v-for="(row, idx) in embedded
            ? mainRows.filter((item) => item.coverage_code !== 'accident_benefits')
            : mainRows"
          :key="row.coverage_code"
        >
          <!-- Accident Benefits: full-width editor -->
          <div v-if="row.coverage_code === 'accident_benefits'" class="border-b border-surface-100">
            <div class="flex items-center gap-3 px-3 py-2">
              <span class="text-sm text-surface-700 w-[200px] shrink-0">{{ row.meta.label }}</span>
              <span class="text-xs text-surface-400"
                >Mandatory — base benefits always included</span
              >
            </div>
            <div class="px-3 pb-4">
              <Message v-if="abNotesError" severity="error" :closable="false" class="mb-3">
                {{ abNotesError }} The original settings are preserved.
                <Button
                  label="Use standard benefits"
                  severity="secondary"
                  size="small"
                  class="ml-2"
                  @click="resetAbOptions"
                />
              </Message>
              <Message v-else-if="catalogue && !abNotes" severity="info" :closable="false">
                Detailed benefits have not been recorded. No broker defaults have been applied.
                <Button label="Configure benefits" text size="small" @click="resetAbOptions" />
              </Message>
              <AccidentBenefitsEditor
                v-else
                :model-value="abOptions"
                :catalogue="catalogue"
                :legacy-opcf48="legacyOpcf48"
                :standalone-opcf48="modelValue.some((row) => row.coverage_code === 'opcf48')"
                :recorded-fields="
                  catalogue && abNotes && !abNotesError
                    ? Object.keys(JSON.parse(abNotes))
                    : undefined
                "
                @update:model-value="updateAbOptions"
                @patch="patchAbOptions"
              />
            </div>
          </div>

          <div
            v-else
            :class="[
              'grid grid-cols-[200px_1fr_1fr_80px] gap-0 px-3 py-2 items-start border-b border-surface-100 last:border-b-0',
              row.is_waived ? 'opacity-50' : '',
            ]"
          >
            <div class="flex flex-col justify-center min-h-[32px]">
              <span
                :class="[
                  'text-sm',
                  row.is_waived ? 'text-surface-400 line-through' : 'text-surface-700',
                ]"
                >{{ row.meta.label }}</span
              >
              <span v-if="catalogue && row.is_unrecorded" class="text-xs text-surface-500"
                >Not recorded — review</span
              >
              <span v-else-if="row.meta.mandatory" class="text-xs text-surface-400">Mandatory</span>
              <span
                v-else-if="isDisabledByAllPerils(row.coverage_code)"
                class="text-xs text-surface-400"
                >Included in All Perils</span
              >
            </div>

            <!-- Limit -->
            <div class="flex justify-end pr-3">
              <Select
                v-if="row.meta.limitOptions"
                :model-value="row.limit_amount"
                :options="amountOptions(row.meta.limitOptions, row.limit_amount)"
                option-label="label"
                option-value="value"
                input-class="text-right text-sm w-36"
                @update:model-value="updateRow(row.coverage_code, 'limit_amount', $event)"
              />
              <InputNumber
                v-else-if="row.meta.hasLimit"
                :model-value="row.limit_amount"
                mode="currency"
                currency="CAD"
                locale="en-CA"
                :min="0"
                input-class="text-right w-32 text-sm"
                @update:model-value="updateRow(row.coverage_code, 'limit_amount', $event)"
              />
              <span v-else class="text-surface-300 text-sm self-center">—</span>
            </div>

            <!-- Deductible -->
            <div class="flex justify-end pr-3">
              <Select
                v-if="row.meta.deductibleOptions && !(catalogue && row.is_waived)"
                :model-value="row.deductible"
                :options="
                  amounts(row.meta.deductibleOptions, row.deductible).map((v) => ({
                    label: v === 0 ? '$0' : '$' + v.toLocaleString(),
                    value: v,
                  }))
                "
                option-label="label"
                option-value="value"
                input-class="text-right text-sm w-28"
                @update:model-value="updateRow(row.coverage_code, 'deductible', $event)"
              />
              <InputNumber
                v-else-if="row.meta.hasDeductible && !(catalogue && row.is_waived)"
                :model-value="row.deductible"
                mode="currency"
                currency="CAD"
                locale="en-CA"
                :min="0"
                input-class="text-right w-28 text-sm"
                @update:model-value="updateRow(row.coverage_code, 'deductible', $event)"
              />
              <span v-else class="text-surface-300 text-sm self-center">—</span>
            </div>

            <!-- Active toggle -->
            <div class="flex justify-center items-start pt-1.5">
              <Checkbox
                :input-id="`active-${vehicleIdx}-${idx}`"
                :model-value="!row.is_waived"
                :indeterminate="catalogue != null && row.is_unrecorded"
                :binary="true"
                :aria-label="row.meta.label"
                :disabled="!!disabledReason(row.coverage_code)"
                v-tooltip="disabledReason(row.coverage_code)"
                @update:model-value="onToggleCoverage(row.coverage_code, !($event as boolean))"
              />
            </div>
          </div>
        </template>
      </div>
      </div>

      <!-- Endorsements -->
      <div
        class="coverage-endorsements-table border border-surface-200 rounded-[2px] overflow-hidden"
      >
        <div class="bg-surface-50 border-b border-surface-200 px-3 py-2">
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Endorsements</span
          >
        </div>
        <div
          v-for="row in endorsementRows"
          :key="row.coverage_code"
          class="flex flex-wrap items-center gap-3 px-3 py-2 border-b border-surface-100 last:border-b-0"
        >
          <Checkbox
            :input-id="`end-${vehicleIdx}-${row.coverage_code}`"
            :model-value="
              row.coverage_code === 'opcf_28a' && drivers
                ? excludedDrivers.length > 0
                : !row.is_waived
            "
            :indeterminate="catalogue != null && row.is_unrecorded"
            :binary="true"
            :aria-label="row.meta.label"
            :disabled="row.coverage_code === 'opcf_28a' || !!disabledReason(row.coverage_code)"
            v-tooltip="disabledReason(row.coverage_code)"
            @update:model-value="onToggleCoverage(row.coverage_code, !($event as boolean))"
          />
          <label
            :for="`end-${vehicleIdx}-${row.coverage_code}`"
            class="text-sm text-surface-700 cursor-pointer flex-1 flex flex-wrap items-center gap-2"
          >
            <span>{{ row.meta.label }}</span>
            <span
              v-if="
                !row.is_waived &&
                packageForCoverage(vehicle.endorsement_packages, row.coverage_code)
              "
              class="inline-flex items-center px-1.5 py-0.5 rounded-[2px] text-[11px] font-semibold bg-surface-100 text-surface-600 border border-surface-200"
            >
              Bundled in
              {{ packageForCoverage(vehicle.endorsement_packages, row.coverage_code)!.code }}
            </span>
          </label>
          <!-- OPCF 43 months -->
          <Select
            v-if="!row.is_waived && row.meta.monthsOptions"
            :model-value="row.notes ? parseInt(row.notes) || null : null"
            :options="row.meta.monthsOptions.map((m) => ({ label: m + ' months', value: m }))"
            option-label="label"
            option-value="value"
            placeholder="Select months"
            class="w-36"
            @update:model-value="
              updateRow(row.coverage_code, 'notes', $event ? String($event) : null)
            "
          />
          <!-- OPCF 20 / 27 / 27B limit presets -->
          <Select
            v-else-if="!row.is_waived && row.meta.limitOptions"
            :model-value="row.limit_amount"
            :options="amountOptions(row.meta.limitOptions, row.limit_amount)"
            option-label="label"
            option-value="value"
            class="w-36"
            @update:model-value="updateRow(row.coverage_code, 'limit_amount', $event)"
          />
          <!-- OPCF 19 / 19A stated / agreed limit amount -->
          <InputNumber
            v-else-if="!row.is_waived && row.meta.hasLimit"
            :model-value="row.limit_amount"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min="0"
            placeholder="Stated amount"
            input-class="text-right w-36 text-sm"
            @update:model-value="updateRow(row.coverage_code, 'limit_amount', $event)"
          />
          <!-- OPCF 40 fire & theft deductible -->
          <Select
            v-else-if="!row.is_waived && row.meta.deductibleOptions"
            :model-value="row.deductible"
            :options="
              amounts(row.meta.deductibleOptions, row.deductible).map((v) => ({
                label: v === 0 ? '$0' : '$' + v.toLocaleString(),
                value: v,
              }))
            "
            option-label="label"
            option-value="value"
            placeholder="Deductible"
            class="w-36"
            @update:model-value="updateRow(row.coverage_code, 'deductible', $event)"
          />
        </div>
      </div>

      <!-- Endorsement Packages (PAK) -->
      <div
        class="coverage-packages-table border border-surface-200 rounded-[2px] overflow-hidden mt-4"
        aria-label="Endorsement packages"
      >
        <div
          class="bg-surface-50 border-b border-surface-200 px-3 py-2 flex flex-wrap items-center justify-between gap-2"
        >
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Endorsement Packages (PAK)</span
          >
          <Select
            v-if="availablePakOptions.length"
            :model-value="null"
            :options="availablePakOptions"
            option-label="label"
            option-value="code"
            placeholder="+ Add PAK"
            aria-label="Add endorsement package"
            class="w-full sm:w-56"
            @update:model-value="onAddPackage"
          />
        </div>
        <div
          v-if="!endorsementPackages.length"
          class="px-3 py-2 text-xs text-surface-500 bg-surface-0"
        >
          No endorsement packages recorded.
        </div>
        <div
          v-for="pack in endorsementPackages"
          :key="pack.code"
          class="flex flex-wrap items-center justify-between gap-3 px-3 py-2 border-b border-surface-100 last:border-b-0 bg-surface-0"
        >
          <div class="min-w-0 flex-1">
            <div class="text-sm font-medium text-surface-800">{{ formatPakTitle(pack) }}</div>
            <div v-if="pack.items.length" class="text-xs text-surface-500">
              Includes: {{ formatPakItems(pack.items) }}
            </div>
          </div>
          <div class="flex items-center gap-2 shrink-0">
            <InputNumber
              :model-value="pack.quoted_premium ?? null"
              mode="currency"
              currency="CAD"
              locale="en-CA"
              :min="0"
              :aria-label="`${pack.code} quoted premium`"
              input-class="text-right w-28 text-xs font-semibold text-primary h-7 px-1.5"
              placeholder="Cost"
              @update:model-value="updatePackagePremium(pack.code, $event ?? null)"
            />
            <Button
              icon="pi pi-times"
              severity="secondary"
              text
              size="small"
              class="h-7! w-7!"
              :aria-label="`Remove ${pack.code}`"
              @click="removePackage(pack.code)"
            />
          </div>
        </div>
      </div>
      <section
        v-if="embedded && mainRows.some((row) => row.coverage_code === 'accident_benefits')"
        class="mt-5"
      >
        <h4 class="m-0 mb-3 text-xs font-semibold uppercase text-surface-500">Accident Benefits</h4>
        <Message v-if="abNotesError" severity="error" :closable="false" class="mb-3">
          {{ abNotesError }} The original settings are preserved.
          <Button
            label="Use standard benefits"
            severity="secondary"
            size="small"
            class="ml-2"
            @click="resetAbOptions"
          />
        </Message>
        <Message v-else-if="catalogue && !abNotes" severity="info" :closable="false">
          Detailed benefits have not been recorded. No broker defaults have been applied.
          <Button label="Configure benefits" text size="small" @click="resetAbOptions" />
        </Message>
        <AccidentBenefitsEditor
          v-else
          compact
          :model-value="abOptions"
          :catalogue="catalogue"
          :legacy-opcf48="legacyOpcf48"
          :standalone-opcf48="modelValue.some((row) => row.coverage_code === 'opcf48')"
          :recorded-fields="
            catalogue && abNotes && !abNotesError ? Object.keys(JSON.parse(abNotes)) : undefined
          "
          @update:model-value="updateAbOptions"
          @patch="patchAbOptions"
        />
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from "vue";
import Button from "primevue/button";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import Message from "primevue/message";
import AccidentBenefitsEditor from "./RewriteAutoAccidentBenefitsEditor.vue";
import {
  COVERAGE_META,
  defaultAccidentBenefits,
  isCatalogueDcpdDecline,
  type AutoVehicleCoverage,
  type AutoVehicle,
  type AccidentBenefitsOptions,
  type CoverageMeta,
} from "@/modules/policy-rewrite/services/autoEditor";
import { useToast } from "primevue/usetoast";
import type { AutoCoverageCatalogue } from "@/modules/policy-rewrite/services/autoCoverageCatalogueApi";
import {
  catalogueMetadata,
  catalogueCoverageErrors,
  coverageDisabledReason,
  toggleCatalogueCoverage,
  newCatalogueCoverages,
  catalogueBenefitDefaults,
  familyProtectionFollowsLiability,
  familyProtectionNotes,
  type CoverageToggleMemory,
} from "@/modules/policy-rewrite/services/autoCoverageCompatibility";
import { driverAssignments } from "@/modules/policy-rewrite/services/autoDriverAssignments";
import {
  PAK_OPTIONS,
  formatPakItems,
  formatPakTitle,
  packageForCoverage,
  type AutoEndorsementPackage,
} from "@/modules/policy-rewrite/services/autoEndorsementPackages";
import type { AutoDriver } from "@/modules/policy-rewrite/services/autoEditor";

const props = defineProps<{
  modelValue: AutoVehicleCoverage[];
  vehicle: AutoVehicle;
  vehicleIdx: number;
  drivers?: AutoDriver[];
  importFile?: (file: File) => Promise<void>;
  catalogue?: AutoCoverageCatalogue | null | undefined;
  embedded?: boolean;
}>();

const emit = defineEmits<{
  "update:modelValue": [coverages: AutoVehicleCoverage[]];
  "update:vehicle": [vehicle: AutoVehicle];
}>();

const toast = useToast();
const excludedDrivers = computed(() =>
  (props.drivers ?? [])
    .filter((driver) =>
      driverAssignments(driver, [props.vehicle]).some(
        (assignment) =>
          assignment.vehicle_key === props.vehicle.vehicle_uuid && assignment.role === "excluded",
      ),
    )
    .map((driver) => `${driver.first_name} ${driver.last_name}`.trim()),
);

const vehicleLabel = computed(() =>
  props.vehicle.year && props.vehicle.make
    ? `${props.vehicle.year} ${props.vehicle.make} ${props.vehicle.model ?? ""}`.trim()
    : `Vehicle ${props.vehicleIdx + 1}`,
);

// Collapse vehicles that already have an identity by default — keep brand-new,
// still-blank entries expanded so the agent can fill coverages in right away.
const collapsed = ref(!!(props.vehicle.year && props.vehicle.make && props.vehicle.model));
const activeCoverageSummary = computed(() => {
  const activeMain = mainRows.value.filter((r) => !r.is_waived).length;
  const activeEndorsements = endorsementRows.value.filter((r) => !r.is_waived).length;
  return `${activeMain} coverage${activeMain === 1 ? "" : "s"}, ${activeEndorsements} endorsement${activeEndorsements === 1 ? "" : "s"}`;
});

type RowData = AutoVehicleCoverage & { meta: (typeof COVERAGE_META)[number] };
const toggleMemory: CoverageToggleMemory = {};
const catalogueErrors = computed(() =>
  props.catalogue
    ? catalogueCoverageErrors(props.modelValue, props.catalogue, props.vehicle.ownership)
    : [],
);
const metadata = computed<CoverageMeta[]>(() => {
  if (props.catalogue)
    return catalogueMetadata(props.catalogue).filter(
      (row) => row.code !== "opcf48" || !legacyOpcf48.value,
    );
  const known = COVERAGE_META.map((meta) =>
    meta.code === "dcpd" && props.modelValue.some(isCatalogueDcpdDecline)
      ? { ...meta, mandatory: false }
      : meta,
  );
  return [
    ...known,
    ...props.modelValue
      .filter((row) => !known.some((meta) => meta.code === row.coverage_code))
      .map((row) => ({
        code: row.coverage_code,
        label:
          row.coverage_code === "opcf48" ? "OPCF 48 - Offset Tort Deductibles" : row.coverage_code,
        hasLimit: false,
        hasDeductible: false,
        mandatory: false,
        endorsement: true,
      })),
  ];
});
const unknownRows = computed(() =>
  props.catalogue
    ? props.modelValue.filter(
        (row) =>
          !props.catalogue!.coverages.some((definition) => definition.code === row.coverage_code),
      )
    : [],
);

const rows = computed<RowData[]>(() =>
  metadata.value.map((meta) => {
    const isAutoRequired =
      !!meta.autoRequiredWhen && meta.autoRequiredWhen === props.vehicle.ownership;
    const existing = props.modelValue.find((c) => c.coverage_code === meta.code);
    if (props.catalogue) {
      return {
        ...(existing ?? {
          coverage_code: meta.code,
          limit_amount: null,
          deductible: null,
          is_waived: true,
          is_unrecorded: true,
          endorsements: [],
          notes: null,
        }),
        meta,
      };
    }
    if (existing) {
      const deductible =
        meta.code === "dcpd" && existing.deductible == null ? 0 : existing.deductible;
      const limit_amount =
        meta.code === "tpl" && existing.limit_amount == null ? 1_000_000 : existing.limit_amount;
      // Mandatory coverages can never legally be waived — guard against stale/legacy
      // data that left is_waived=true with no limit/deductible set. Ownership-required
      // endorsements (OPCF 5A leased, OPCF 23A financed) are likewise forced active.
      const is_waived = meta.mandatory || isAutoRequired ? false : existing.is_waived;
      return { ...existing, deductible, limit_amount, is_waived, meta };
    }
    return {
      coverage_code: meta.code,
      limit_amount: meta.code === "tpl" ? 1_000_000 : null,
      deductible: meta.code === "dcpd" ? 0 : null,
      is_waived: !meta.mandatory && !isAutoRequired,
      endorsements: [],
      notes: null,
      meta,
    };
  }),
);

const mainRows = computed(() => rows.value.filter((r) => !r.meta.endorsement));
const endorsementRows = computed(() => rows.value.filter((r) => r.meta.endorsement));
const endorsementPackages = computed<AutoEndorsementPackage[]>(
  () => props.vehicle.endorsement_packages ?? [],
);
const availablePakOptions = computed(() => {
  const existing = new Set(endorsementPackages.value.map((pack) => pack.code));
  return PAK_OPTIONS.filter((option) => !existing.has(option.code));
});

function onAddPackage(code: string | null) {
  if (!code) return;
  const option = PAK_OPTIONS.find((item) => item.code === code);
  if (!option || endorsementPackages.value.some((pack) => pack.code === code)) return;
  const nextPackages: AutoEndorsementPackage[] = [
    ...endorsementPackages.value,
    {
      code: option.code,
      label: null,
      items: [...option.defaultItems],
      coverage_codes: [...option.coverageCodes],
      quoted_premium: null,
    },
  ];
  emit("update:vehicle", { ...props.vehicle, endorsement_packages: nextPackages });
  if (option.coverageCodes.length) {
    if (props.catalogue) {
      let updated = props.modelValue;
      for (const covCode of option.coverageCodes) {
        const current = updated.find((row) => row.coverage_code === covCode);
        if ((!current || current.is_waived) && !coverageDisabledReason(updated, covCode, props.catalogue, props.vehicle.ownership)) {
          updated = toggleCatalogueCoverage(
            updated,
            covCode,
            true,
            props.catalogue,
            props.vehicle.ownership,
            toggleMemory,
          );
        }
      }
      if (updated !== props.modelValue) emit("update:modelValue", updated);
    } else {
      const toEnable = new Set(
        option.coverageCodes.filter((covCode) => !disabledReason(covCode)),
      );
      if (toEnable.size) {
        const updated = rows.value.map(({ meta: _meta, ...row }) =>
          toEnable.has(row.coverage_code) ? { ...row, is_waived: false } : row,
        );
        emit("update:modelValue", updated);
      }
    }
  }
}

function updatePackagePremium(code: string, premium: number | null) {
  emit("update:vehicle", {
    ...props.vehicle,
    endorsement_packages: endorsementPackages.value.map((pack) =>
      pack.code === code ? { ...pack, quoted_premium: premium } : pack,
    ),
  });
}

function removePackage(code: string) {
  emit("update:vehicle", {
    ...props.vehicle,
    endorsement_packages: endorsementPackages.value.filter((pack) => pack.code !== code),
  });
}

const allPerilsActive = computed(() => {
  const ap = rows.value.find((r) => r.coverage_code === "all_perils");
  return ap ? !ap.is_waived : false;
});

function isDisabledByAllPerils(code: string) {
  return allPerilsActive.value && ["collision", "comprehensive", "specified_perils"].includes(code);
}
function disabledReason(code: string) {
  if (props.catalogue)
    return coverageDisabledReason(props.modelValue, code, props.catalogue, props.vehicle.ownership);
  if (
    props.modelValue.some(isCatalogueDcpdDecline) &&
    ["dcpd", "collision", "all_perils", "loss_of_use"].includes(code)
  )
    return "Recorded OPCF 49 selection; catalogue quote restrictions retained";
  if (!COVERAGE_META.some((meta) => meta.code === code))
    return "Recorded coverage retained; editing is not available in this workflow";
  const meta = COVERAGE_META.find((entry) => entry.code === code);
  if (meta?.mandatory) return "Mandatory";
  if (meta?.autoRequiredWhen && meta.autoRequiredWhen === props.vehicle.ownership)
    return `Required for ${meta.autoRequiredWhen} vehicles`;
  return "";
}

function fmtLimit(v: number) {
  return v >= 1_000_000
    ? `$${v / 1_000_000}M`
    : v >= 1000
      ? `$${(v / 1000).toLocaleString()}k`
      : `$${v}`;
}
function amounts(values: number[], current: number | null) {
  return [...new Set([...values, ...(current == null ? [] : [current])])].sort((a, b) => a - b);
}
function amountOptions(values: number[], current: number | null) {
  return amounts(values, current).map((value) => ({ label: fmtLimit(value), value }));
}

const abNotesError = computed(() => {
  const notes = props.modelValue.find((row) => row.coverage_code === "accident_benefits")?.notes;
  if (!notes) return "";
  try {
    const parsed: unknown = JSON.parse(notes);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) return "";
  } catch {
    return "Accident Benefits settings are not valid JSON.";
  }
  return "Accident Benefits settings must be an object.";
});
const abNotes = computed(
  () => props.modelValue.find((row) => row.coverage_code === "accident_benefits")?.notes,
);
const legacyOpcf48 = computed(() => {
  if (!props.catalogue || !abNotes.value || abNotesError.value) return false;
  return (
    !props.modelValue.some((row) => row.coverage_code === "opcf48") &&
    Object.hasOwn(JSON.parse(abNotes.value), "opcf48")
  );
});
const abOptions = computed<AccidentBenefitsOptions>(() => {
  const abRow = props.modelValue.find((c) => c.coverage_code === "accident_benefits");
  if (abRow?.notes && !abNotesError.value) {
    return { ...defaultAccidentBenefits(), ...JSON.parse(abRow.notes) };
  }
  return defaultAccidentBenefits();
});

function updateAbOptions(opts: AccidentBenefitsOptions) {
  if (props.catalogue) {
    const recorded: Record<string, unknown> =
      abNotes.value && !abNotesError.value ? JSON.parse(abNotes.value) : {};
    for (const key of Object.keys(opts) as Array<keyof AccidentBenefitsOptions>) {
      if (opts[key] !== abOptions.value[key]) recorded[key] = opts[key];
    }
    updateRow("accident_benefits", "notes", JSON.stringify(recorded));
    return;
  }
  const updated = props.modelValue.map((c) =>
    c.coverage_code === "accident_benefits" ? { ...c, notes: JSON.stringify(opts) } : c,
  );
  emit("update:modelValue", updated);
}
function patchAbOptions(patch: Partial<AccidentBenefitsOptions>) {
  if (!props.catalogue) return;
  const recorded: Record<string, unknown> =
    abNotes.value && !abNotesError.value ? JSON.parse(abNotes.value) : {};
  updateRow("accident_benefits", "notes", JSON.stringify({ ...recorded, ...patch }));
}
function resetAbOptions() {
  const defaults = props.catalogue
    ? catalogueBenefitDefaults(props.catalogue)
    : defaultAccidentBenefits();
  const { opcf48: _legacy, ...benefits } = defaults;
  const notes = JSON.stringify(props.catalogue && !legacyOpcf48.value ? benefits : defaults);
  if (props.catalogue) {
    const updated = props.modelValue.map((row) => ({ ...row }));
    let target = updated.find((row) => row.coverage_code === "accident_benefits");
    if (!target) {
      target = newCatalogueCoverages(props.catalogue).find(
        (row) => row.coverage_code === "accident_benefits",
      )!;
      updated.push(target);
    }
    target.notes = notes;
    target.is_waived = false;
    target.is_unrecorded = false;
    emit("update:modelValue", updated);
  } else updateRow("accident_benefits", "notes", notes);
}

function updateRow(code: string, field: keyof AutoVehicleCoverage, value: unknown) {
  if (props.catalogue) {
    let updated = props.modelValue.map((row) => ({ ...row }));
    if (!updated.some((row) => row.coverage_code === code)) {
      const missing = newCatalogueCoverages(props.catalogue, props.vehicle.ownership).find(
        (row) => row.coverage_code === code,
      );
      if (missing) updated.push({ ...missing, is_waived: true, is_unrecorded: true });
    }
    updated = updated.map((row) => (row.coverage_code === code ? { ...row, [field]: value } : row));
    if (field === "limit_amount") {
      updated = updated.map((row) => {
        if (row.coverage_code !== "opcf_44") return row;
        if (code === "opcf_44") return { ...row, notes: familyProtectionNotes(row.notes, false) };
        if (code === "tpl" && familyProtectionFollowsLiability(row))
          return { ...row, limit_amount: typeof value === "number" ? value : null };
        return row;
      });
    }
    emit("update:modelValue", updated);
    return;
  }
  const updated = rows.value.map((row) => {
    if (row.coverage_code === code) return { ...row, [field]: value };
    if (
      code === "tpl" &&
      field === "limit_amount" &&
      row.coverage_code === "opcf_44" &&
      familyProtectionFollowsLiability(row)
    )
      return { ...row, limit_amount: typeof value === "number" ? value : null };
    return row;
  });
  emit(
    "update:modelValue",
    updated.map(({ meta: _meta, ...c }) => c),
  );
}
function onToggleCoverage(code: string, waivedValue: boolean) {
  if (props.catalogue) {
    emit(
      "update:modelValue",
      toggleCatalogueCoverage(
        props.modelValue,
        code,
        !waivedValue,
        props.catalogue,
        props.vehicle.ownership,
        toggleMemory,
      ),
    );
    return;
  }
  if (disabledReason(code)) return;
  let updated = rows.value.map((r) => ({ ...r }));

  if (code === "all_perils" && !waivedValue) {
    // activating all_perils → waive collision/comprehensive/specified
    updated = updated.map((r) => {
      if (["collision", "comprehensive", "specified_perils"].includes(r.coverage_code)) {
        return { ...r, is_waived: true };
      }
      return r;
    });
  }

  if (["collision", "comprehensive", "specified_perils"].includes(code) && !waivedValue) {
    // activating collision/comprehensive/specified while All Perils is on → waive All Perils
    // so the user can elect just one of these instead (e.g. comprehensive-only coverage).
    updated = updated.map((r) =>
      r.coverage_code === "all_perils" ? { ...r, is_waived: true } : r,
    );
  }
  if (!waivedValue && (code === "comprehensive" || code === "specified_perils")) {
    const other = code === "comprehensive" ? "specified_perils" : "comprehensive";
    updated = updated.map((row) =>
      row.coverage_code === other ? { ...row, is_waived: true } : row,
    );
  }

  updated = updated.map((r) => (r.coverage_code === code ? { ...r, is_waived: waivedValue } : r));
  emit(
    "update:modelValue",
    updated.map(({ meta: _meta, ...c }) => c),
  );
}

const MAX_IMPORT_PDF_BYTES = 25 * 1024 * 1024;

async function onImportFile(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file || !props.importFile) return;
  try {
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      toast.add({
        severity: "error",
        summary: "Invalid file",
        detail: "Please select an Applied Systems quote PDF (.pdf).",
        life: 4000,
      });
      return;
    }
    if (file.size === 0 || file.size > MAX_IMPORT_PDF_BYTES) {
      toast.add({
        severity: "error",
        summary: "Invalid file size",
        detail: "PDF must be non-empty and 25 MB or smaller.",
        life: 4000,
      });
      return;
    }
    await props.importFile(file);
  } catch (err: unknown) {
    const response = err as { response?: { data?: { message?: string } } };
    const detail =
      response.response?.data?.message ??
      (err instanceof Error ? err.message : "Could not import coverages from the PDF.");
    toast.add({ severity: "error", summary: "Import failed", detail, life: 4500 });
  } finally {
    input.value = "";
  }
}
</script>

<style scoped>
.coverage-grid-embedded .coverage-main-table,
.coverage-grid-embedded .coverage-endorsements-table,
.coverage-grid-embedded .coverage-packages-table {
  min-width: 0;
  background: var(--p-content-background);
}
.coverage-grid-embedded .coverage-main-table > .grid {
  grid-template-columns: minmax(110px, 1fr) minmax(75px, 110px) minmax(75px, 105px) 40px;
  padding: 0.4rem 0.6rem;
  align-items: center;
}
.coverage-grid-embedded .coverage-main-table > .grid > div {
  min-width: 0;
  padding-right: 0.35rem;
}
.coverage-grid-embedded .coverage-endorsements-table > .flex {
  flex-wrap: wrap;
  gap: 0.5rem;
  padding: 0.45rem 0.6rem;
}
.coverage-grid-embedded :deep(.p-select),
.coverage-grid-embedded :deep(.p-inputnumber) {
  min-width: 0;
  max-width: 100%;
}
.coverage-grid-embedded :deep(.p-select-label),
.coverage-grid-embedded :deep(.p-inputtext) {
  min-width: 0;
  width: 100%;
  padding: 0.3rem 0.4rem;
  font-size: 0.8rem;
}
.coverage-grid-embedded :deep(.p-select-dropdown) {
  width: 1.6rem;
}
.coverage-grid-embedded :deep(.text-sm) {
  font-size: 0.8rem;
}
.coverage-grid-embedded .opacity-50 {
  opacity: 1;
}
.coverage-grid-embedded .line-through {
  color: var(--p-surface-500);
  text-decoration: none;
}
@media (max-width: 480px) {
  .coverage-grid-embedded .coverage-main-table > .grid {
    grid-template-columns: minmax(90px, 1fr) minmax(65px, 85px) minmax(65px, 85px) 32px;
    padding-inline: 0.35rem;
  }
}
</style>

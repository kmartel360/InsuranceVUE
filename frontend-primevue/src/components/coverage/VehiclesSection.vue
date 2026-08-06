<template>
  <div class="flex flex-col gap-4">
    <div class="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
      <div class="space-y-1">
        <div class="flex flex-wrap items-center gap-2">
          <h3 class="text-base font-semibold text-surface-900 m-0">Vehicles</h3>
          <Tag
            severity="secondary"
            :value="`${vehicles.length} vehicle${vehicles.length === 1 ? '' : 's'}`"
            class="text-xs"
          />
          <Tag
            v-if="vehiclesWithAdditionalInterest"
            severity="info"
            :value="`${vehiclesWithAdditionalInterest} additional interest${vehiclesWithAdditionalInterest === 1 ? '' : 's'}`"
            class="text-xs"
          />
        </div>
        <p class="max-w-[68ch] text-sm text-surface-500 m-0">
          Track each insured vehicle, its ownership details, and the coverage package attached to
          it.
        </p>
      </div>
      <Button
        label="Add Vehicle"
        icon="pi pi-plus"
        size="small"
        class="w-full justify-center sm:w-auto"
        @click="openAdd"
      />
    </div>

    <!-- Empty state -->
    <div
      v-if="vehicles.length === 0 && !showPane"
      class="rounded-xl border border-dashed border-surface-300 bg-surface-50/70 px-4 py-8 text-center sm:px-6 sm:py-10"
    >
      <div
        class="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-surface-0 text-primary shadow-sm"
      >
        <i class="pi pi-car text-lg" />
      </div>
      <p class="text-sm font-semibold text-surface-900 m-0">No vehicles added yet</p>
      <p class="mx-auto mt-2 max-w-[34rem] text-sm text-surface-500">
        Add each vehicle that needs to be rated so ownership, deductibles, and endorsements are
        captured in one place.
      </p>
      <div class="mt-4 flex justify-center">
        <Button label="Add Vehicle" icon="pi pi-plus" @click="openAdd" />
      </div>
    </div>

    <div v-if="vehicles.length > 0" class="space-y-3 md:hidden">
      <div
        v-for="(vehicle, index) in vehicles"
        :key="vehicle.id"
        class="rounded-lg border border-surface-200 bg-surface-0 p-3 sm:rounded-xl sm:p-4"
      >
        <div
          class="flex flex-col gap-2 min-[380px]:flex-row min-[380px]:items-start min-[380px]:justify-between"
        >
          <div class="min-w-0 space-y-1">
            <p class="text-sm font-semibold text-surface-900 m-0 break-words">
              {{ vehicleTitle(vehicle) || "Unnamed Vehicle" }}
            </p>
            <p class="text-sm text-surface-500 m-0">{{ vehicle.vin || "VIN not recorded" }}</p>
          </div>
          <Tag
            v-if="vehicle.ownership"
            :value="capitalize(vehicle.ownership)"
            :severity="
              vehicle.ownership === 'leased'
                ? 'warn'
                : vehicle.ownership === 'financed'
                  ? 'info'
                  : 'secondary'
            "
            class="self-start text-xs shrink-0"
          />
        </div>

        <div class="mt-4 grid grid-cols-2 gap-x-4 gap-y-3">
          <div>
            <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
              Liability
            </p>
            <p class="mt-1 text-sm font-semibold text-surface-900 m-0">
              {{ vehicle.liability_limit ? formatMillion(vehicle.liability_limit) : "—" }}
            </p>
          </div>
          <div>
            <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
              DCPD
            </p>
            <p class="mt-1 text-sm text-surface-700 m-0">
              {{
                vehicle.dcpd_deductible === "none"
                  ? "Declined"
                  : vehicle.dcpd_deductible != null
                    ? `$${vehicle.dcpd_deductible.toLocaleString()}`
                    : "—"
              }}
            </p>
          </div>
          <div class="col-span-2">
            <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
              Loss & Damage
            </p>
            <p class="mt-1 text-sm text-surface-700 m-0">{{ mobileCoverageSummary(vehicle) }}</p>
          </div>
        </div>

        <details class="mt-4 overflow-hidden rounded-lg border border-surface-200 bg-surface-50">
          <summary
            class="flex cursor-pointer list-none items-center justify-between gap-3 px-3 py-2 text-sm font-semibold text-surface-900"
          >
            <span>More details</span>
            <span class="text-xs font-medium text-surface-500">Coverage notes</span>
          </summary>
          <div class="border-t border-surface-200 px-3 py-3">
            <div class="grid grid-cols-2 gap-x-4 gap-y-3">
              <div>
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Purchase Date
                </p>
                <p class="mt-1 text-sm text-surface-700 m-0">{{ vehicle.purchase_date || "—" }}</p>
              </div>
              <div>
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Purchased As
                </p>
                <p class="mt-1 text-sm text-surface-700 m-0">
                  {{ vehicle.purchase_condition ? capitalize(vehicle.purchase_condition) : "—" }}
                </p>
              </div>
              <div>
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  KM at Purchase
                </p>
                <p class="mt-1 text-sm text-surface-700 m-0">
                  {{
                    vehicle.km_at_purchase != null
                      ? `${vehicle.km_at_purchase.toLocaleString()} km`
                      : "—"
                  }}
                </p>
              </div>
              <div>
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Additional Interest
                </p>
                <p class="mt-1 text-sm text-surface-700 m-0">
                  {{ vehicle.lienholder_name || "None recorded" }}
                </p>
              </div>
            </div>

            <div class="mt-4">
              <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                Endorsements
              </p>
              <p class="mt-1 text-sm text-surface-700 m-0">
                {{ mobileEndorsementSummary(vehicle) }}
              </p>
            </div>

            <div class="mt-4">
              <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                Accident Benefits
              </p>
              <p class="mt-1 text-sm text-surface-700 m-0">
                {{ mobileAccidentBenefitsSummary(vehicle) }}
              </p>
            </div>
          </div>
        </details>

        <div class="mt-4 flex flex-col gap-2 min-[380px]:flex-row">
          <Button
            label="Edit"
            icon="pi pi-pencil"
            severity="secondary"
            outlined
            class="h-11 w-full flex-1"
            @click="openEdit(index)"
          />
          <Button
            label="Remove"
            icon="pi pi-trash"
            severity="danger"
            outlined
            class="h-11 w-full min-[380px]:w-auto min-[380px]:shrink-0"
            @click="removeVehicle(index)"
          />
        </div>
      </div>
    </div>

    <!-- Vehicles table -->
    <DataTable
      v-if="vehicles.length > 0"
      v-model:expandedRows="expandedRows"
      :value="vehicles"
      dataKey="id"
      size="small"
      :row-class="rowClass"
      class="hidden overflow-hidden rounded-lg border border-surface-200 md:block"
    >
      <Column expander style="width: 3rem" />
      <Column header="Vehicle" style="min-width: 180px">
        <template #body="{ data }">
          <div class="text-sm font-semibold text-surface-900">
            {{ vehicleTitle(data) || "Unnamed Vehicle" }}
          </div>
          <div class="text-xs text-surface-500">{{ data.vin || "—" }}</div>
        </template>
      </Column>
      <Column header="Ownership" style="width: 110px">
        <template #body="{ data }">
          <Tag
            v-if="data.ownership"
            :value="capitalize(data.ownership)"
            :severity="
              data.ownership === 'leased'
                ? 'warn'
                : data.ownership === 'financed'
                  ? 'info'
                  : 'secondary'
            "
            class="text-xs"
          />
          <span v-else class="text-surface-300 text-sm">—</span>
        </template>
      </Column>
      <Column header="Liability" style="width: 110px">
        <template #body="{ data }">
          <span v-if="data.liability_limit" class="text-sm font-semibold text-surface-900">{{
            formatMillion(data.liability_limit)
          }}</span>
          <span v-else class="text-surface-300 text-sm">—</span>
        </template>
      </Column>
      <Column header="DCPD" style="width: 90px">
        <template #body="{ data }">
          <span v-if="data.dcpd_deductible === 'none'" class="text-xs text-surface-400 italic"
            >Declined</span
          >
          <span v-else-if="data.dcpd_deductible != null" class="text-sm text-surface-700"
            >${{ data.dcpd_deductible.toLocaleString() }}</span
          >
          <span v-else class="text-surface-300 text-sm">—</span>
        </template>
      </Column>
      <Column header="Loss &amp; Damage" style="min-width: 160px">
        <template #body="{ data }">
          <div class="flex flex-wrap gap-1">
            <span
              v-if="data.collision_all_perils_type && data.collision_all_perils_type !== 'none'"
              class="text-xs bg-blue-50 text-blue-700 px-1.5 py-0.5 rounded"
            >
              {{ data.collision_all_perils_type === "all_perils" ? "All Perils" : "Collision" }}
              {{ formatDed(data.collision_all_perils_deductible) }}
            </span>
            <template v-if="data.collision_all_perils_type === 'all_perils'">
              <span class="text-xs bg-emerald-50 text-emerald-700 px-1.5 py-0.5 rounded"
                >Comp (incl.)</span
              >
            </template>
            <span
              v-else-if="data.comp_specified_type && data.comp_specified_type !== 'none'"
              class="text-xs bg-emerald-50 text-emerald-700 px-1.5 py-0.5 rounded"
            >
              {{ data.comp_specified_type === "comprehensive" ? "Comp" : "Specified" }}
              {{ formatDed(data.comp_specified_deductible) }}
            </span>
            <span
              v-if="
                !data.collision_all_perils_type &&
                !data.comp_specified_type &&
                data.collision_all_perils_type !== 'none' &&
                data.comp_specified_type !== 'none'
              "
              class="text-sm text-surface-500"
              >None configured</span
            >
          </div>
        </template>
      </Column>
      <Column style="width: 80px">
        <template #body="{ index }">
          <div class="flex gap-1 justify-end">
            <Button
              icon="pi pi-pencil"
              text
              rounded
              size="small"
              severity="secondary"
              v-tooltip.top="'Edit'"
              @click="openEdit(index)"
            />
            <Button
              icon="pi pi-trash"
              text
              rounded
              size="small"
              severity="danger"
              v-tooltip.top="'Remove'"
              @click="removeVehicle(index)"
            />
          </div>
        </template>
      </Column>
      <template #expansion="{ data }">
        <div class="bg-surface-50 px-4 py-4 sm:px-6 sm:py-5">
          <div class="grid gap-6 xl:grid-cols-2">
            <!-- LEFT: Vehicle Details + Additional Interest -->
            <div class="flex flex-col gap-5">
              <!-- Vehicle Details -->
              <div>
                <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                  Vehicle Details
                </p>
                <div
                  class="divide-y divide-surface-100 rounded-lg border border-surface-200 overflow-hidden"
                >
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700">Year / Make / Model</span>
                    <span class="text-sm font-semibold text-surface-900">{{
                      vehicleTitle(data) || "—"
                    }}</span>
                  </div>
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700">VIN</span>
                    <span class="text-sm font-semibold text-surface-900">{{
                      data.vin || "—"
                    }}</span>
                  </div>
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700">Ownership</span>
                    <span class="text-sm text-surface-700">{{
                      data.ownership ? capitalize(data.ownership) : "—"
                    }}</span>
                  </div>
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700">Purchase Date</span>
                    <span class="text-sm text-surface-700">{{ data.purchase_date || "—" }}</span>
                  </div>
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700">Purchased As</span>
                    <span class="text-sm text-surface-700">{{
                      data.purchase_condition ? capitalize(data.purchase_condition) : "—"
                    }}</span>
                  </div>
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700">KM at Purchase</span>
                    <span class="text-sm text-surface-700">{{
                      data.km_at_purchase != null
                        ? data.km_at_purchase.toLocaleString() + " km"
                        : "—"
                    }}</span>
                  </div>
                </div>
              </div>

              <!-- Additional Interest (always shown in left column, empty state if none) -->
              <div>
                <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                  {{ data.ownership === "leased" ? "Lessor" : "Additional Interest / Lienholder" }}
                </p>
                <div
                  v-if="data.lienholder_name"
                  class="rounded-lg border border-surface-200 bg-white p-4 flex flex-col gap-0.5"
                >
                  <p class="text-sm font-semibold text-surface-900 m-0">
                    {{ data.lienholder_name }}
                  </p>
                  <template v-if="data.lienholder_address1 || data.lienholder_city">
                    <p v-if="data.lienholder_address1" class="text-sm text-surface-700 m-0">
                      {{ data.lienholder_address1 }}
                    </p>
                    <p v-if="data.lienholder_address2" class="text-sm text-surface-700 m-0">
                      {{ data.lienholder_address2 }}
                    </p>
                    <p
                      v-if="
                        data.lienholder_city ||
                        data.lienholder_province ||
                        data.lienholder_postal_code
                      "
                      class="text-sm text-surface-700 m-0"
                    >
                      {{
                        [
                          data.lienholder_city,
                          data.lienholder_province,
                          data.lienholder_postal_code,
                        ]
                          .filter(Boolean)
                          .join(", ")
                      }}
                    </p>
                  </template>
                  <p v-else class="text-xs text-surface-400 italic m-0 mt-1">No address on file</p>
                </div>
                <div v-else class="rounded-lg border border-dashed border-surface-200 px-4 py-3">
                  <span class="text-xs text-surface-300 italic">None</span>
                </div>
              </div>
            </div>

            <!-- RIGHT: Coverages + Endorsements -->
            <div class="flex flex-col gap-5">
              <!-- Coverages -->
              <div>
                <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                  Coverages
                </p>
                <div
                  class="divide-y divide-surface-100 rounded-lg border border-surface-200 overflow-hidden"
                >
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700">Third-Party Liability</span>
                    <span v-if="data.liability_limit" class="text-sm font-semibold text-surface-900"
                      >{{ formatMillion(data.liability_limit) }} limit</span
                    >
                    <span v-else class="text-xs text-surface-300 italic">Not set</span>
                  </div>
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700">DCPD</span>
                    <span
                      v-if="data.dcpd_deductible === 'none'"
                      class="text-xs text-red-500 font-semibold italic"
                      >Declined</span
                    >
                    <span
                      v-else-if="data.dcpd_deductible != null"
                      class="text-sm font-semibold text-surface-900"
                      >${{ data.dcpd_deductible.toLocaleString() }} deductible</span
                    >
                    <span v-else class="text-xs text-surface-300 italic">Not set</span>
                  </div>
                  <div
                    v-if="
                      data.collision_all_perils_type && data.collision_all_perils_type !== 'none'
                    "
                    class="flex items-center justify-between px-4 py-2.5 bg-white"
                  >
                    <span class="text-sm text-surface-700">{{
                      data.collision_all_perils_type === "all_perils" ? "All Perils" : "Collision"
                    }}</span>
                    <span class="text-sm font-semibold text-surface-900"
                      >{{ formatDed(data.collision_all_perils_deductible) }} deductible</span
                    >
                  </div>
                  <div v-else class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700">Collision</span>
                    <span class="text-xs text-red-500 font-semibold italic">Declined</span>
                  </div>
                  <template v-if="data.collision_all_perils_type === 'all_perils'">
                    <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                      <span class="text-sm text-surface-700">Comprehensive</span>
                      <span class="text-xs text-emerald-600 font-semibold"
                        >Included with All Perils</span
                      >
                    </div>
                  </template>
                  <template v-else>
                    <div
                      v-if="data.comp_specified_type && data.comp_specified_type !== 'none'"
                      class="flex items-center justify-between px-4 py-2.5 bg-white"
                    >
                      <span class="text-sm text-surface-700">{{
                        data.comp_specified_type === "comprehensive"
                          ? "Comprehensive"
                          : "Specified Perils"
                      }}</span>
                      <span class="text-sm font-semibold text-surface-900"
                        >{{ formatDed(data.comp_specified_deductible) }} deductible</span
                      >
                    </div>
                    <div v-else class="flex items-center justify-between px-4 py-2.5 bg-white">
                      <span class="text-sm text-surface-700">Comprehensive / Specified</span>
                      <span class="text-xs text-red-500 font-semibold italic">Declined</span>
                    </div>
                  </template>
                </div>
              </div>

              <!-- Endorsements -->
              <div>
                <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider mb-2">
                  Endorsements
                </p>
                <div
                  class="divide-y divide-surface-100 rounded-lg border border-surface-200 overflow-hidden"
                >
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700"
                      >OPCF 5A – Permission to Rent or Lease</span
                    >
                    <span
                      :class="
                        data.opcf_5a ? 'text-emerald-600 font-semibold' : 'text-surface-300 italic'
                      "
                      class="text-xs"
                      >{{ data.opcf_5a ? "Included" : "Not included" }}</span
                    >
                  </div>
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700">OPCF 20 – Loss of Use</span>
                    <span v-if="data.opcf_20" class="text-xs text-emerald-600 font-semibold"
                      >Included{{
                        data.opcf_20_limit ? " · $" + data.opcf_20_limit.toLocaleString() : ""
                      }}</span
                    >
                    <span v-else class="text-xs text-surface-300 italic">Not included</span>
                  </div>
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700">OPCF 23A</span>
                    <span
                      :class="
                        data.opcf_23a ? 'text-emerald-600 font-semibold' : 'text-surface-300 italic'
                      "
                      class="text-xs"
                      >{{ data.opcf_23a ? "Included" : "Not included" }}</span
                    >
                  </div>
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700"
                      >OPCF 43 – Limited Waiver of Depreciation</span
                    >
                    <span v-if="data.opcf_43" class="text-xs text-emerald-600 font-semibold"
                      >Included{{
                        data.opcf_43_months ? " · " + data.opcf_43_months + " months" : ""
                      }}</span
                    >
                    <span v-else class="text-xs text-surface-300 italic">Not included</span>
                  </div>
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700">OPCF 44 – Family Protection</span>
                    <span
                      :class="
                        data.opcf_44 ? 'text-emerald-600 font-semibold' : 'text-surface-300 italic'
                      "
                      class="text-xs"
                      >{{ data.opcf_44 ? "Included" : "Not included" }}</span
                    >
                  </div>
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700">Accident Waiver</span>
                    <span
                      :class="
                        data.accident_waiver
                          ? 'text-emerald-600 font-semibold'
                          : 'text-surface-300 italic'
                      "
                      class="text-xs"
                      >{{ data.accident_waiver ? "Included" : "Not included" }}</span
                    >
                  </div>
                  <div class="flex items-center justify-between px-4 py-2.5 bg-white">
                    <span class="text-sm text-surface-700">Minor Conviction Protection</span>
                    <span
                      :class="
                        data.minor_conviction_protection
                          ? 'text-emerald-600 font-semibold'
                          : 'text-surface-300 italic'
                      "
                      class="text-xs"
                      >{{ data.minor_conviction_protection ? "Included" : "Not included" }}</span
                    >
                  </div>
                </div>
              </div>

              <!-- Accident Benefits -->
              <div>
                <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                  Accident Benefits
                  <span class="text-surface-400 font-normal normal-case tracking-normal ml-1"
                    >(Standard Medical/Rehab &amp; Attendant Care always applies)</span
                  >
                </p>
                <div
                  v-if="accidentBenefitsSummaryRows(data.accident_benefits).length"
                  class="divide-y divide-surface-100 rounded-lg border border-surface-200 overflow-hidden"
                >
                  <div
                    v-for="row in accidentBenefitsSummaryRows(data.accident_benefits)"
                    :key="row.label"
                    class="flex items-center justify-between px-4 py-2.5 bg-white"
                  >
                    <span class="text-sm text-surface-700">{{ row.label }}</span>
                    <span class="text-sm font-semibold text-surface-900">{{ row.value }}</span>
                  </div>
                </div>
                <div v-else class="rounded-lg border border-dashed border-surface-200 px-4 py-3">
                  <span class="text-xs text-surface-300 italic"
                    >No optional accident benefits selected</span
                  >
                </div>
              </div>
            </div>
          </div>
        </div>
      </template>
    </DataTable>

    <!-- ── Inline Detail Pane ────────────────────────────────────────────── -->
    <div v-if="showPane" class="detail-pane mt-4 overflow-hidden rounded-xl bg-surface-0">
      <!-- Pane header -->
      <div
        class="flex flex-col gap-3 border-b border-surface-200 px-4 py-4 md:flex-row md:items-start md:justify-between"
      >
        <div class="space-y-1">
          <div class="flex items-center gap-2">
            <i class="pi pi-car text-primary text-sm" />
            <span class="text-sm font-semibold text-surface-900">{{ paneTitle }}</span>
          </div>
          <p class="text-sm text-surface-500 m-0">
            {{ paneSubtitle }}
          </p>
        </div>
        <Button
          icon="pi pi-times"
          text
          rounded
          size="small"
          severity="secondary"
          @click="closePane"
        />
      </div>

      <!-- Pane content via tabs -->
      <div class="p-4">
        <Tabs v-model:value="detailTab" class="detail-pane-tabs">
          <TabList>
            <Tab value="details">Vehicle Details</Tab>
            <Tab value="coverages">Coverages</Tab>
            <Tab value="endorsements">Endorsements</Tab>
            <Tab value="accident_benefits">Accident Benefits</Tab>
          </TabList>
          <TabPanels>
            <!-- ── Vehicle Details ──────────────────────────────────────── -->
            <TabPanel value="details">
              <div class="flex flex-col gap-4 pt-3">
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                    Auto Details
                  </p>
                  <div class="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                        >Year</label
                      >
                      <InputNumber
                        v-model="form.year"
                        :min="1900"
                        :max="2100"
                        :use-grouping="false"
                        class="w-full"
                        placeholder="2024"
                      />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                        >Make</label
                      >
                      <InputText v-model="form.make" placeholder="Toyota" class="w-full" />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                        >Model</label
                      >
                      <InputText v-model="form.model" placeholder="Camry" class="w-full" />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                        >VIN</label
                      >
                      <InputText
                        v-model="form.vin"
                        placeholder="17-char VIN"
                        class="w-full"
                        maxlength="17"
                        style="text-transform: uppercase"
                      />
                    </div>
                  </div>
                </div>
                <Divider class="my-0" />
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                    Purchase Details
                  </p>
                  <div class="grid gap-3 md:grid-cols-3">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                        >Purchase Date</label
                      >
                      <InputText
                        v-model="form.purchase_date"
                        placeholder="YYYY-MM-DD"
                        class="w-full"
                      />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                        >Purchased As</label
                      >
                      <Select
                        v-model="form.purchase_condition"
                        :options="[
                          { label: 'New', value: 'new' },
                          { label: 'Used', value: 'used' },
                          { label: 'Demo', value: 'demo' },
                        ]"
                        option-label="label"
                        option-value="value"
                        placeholder="Select…"
                        show-clear
                        class="w-full"
                      />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                        >KM at Purchase</label
                      >
                      <InputNumber
                        v-model="form.km_at_purchase"
                        :min="0"
                        suffix=" km"
                        class="w-full"
                      />
                    </div>
                  </div>
                </div>
                <Divider class="my-0" />
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                    Ownership
                  </p>
                  <div class="grid gap-3 md:grid-cols-2">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                        >Leased / Financed?</label
                      >
                      <Select
                        v-model="form.ownership"
                        :options="[
                          { label: 'Owned', value: 'owned' },
                          { label: 'Leased', value: 'leased' },
                          { label: 'Financed', value: 'financed' },
                        ]"
                        option-label="label"
                        option-value="value"
                        placeholder="Select…"
                        show-clear
                        class="w-full"
                      />
                    </div>
                    <div
                      v-if="form.ownership === 'leased' || form.ownership === 'financed'"
                      class="flex flex-col gap-1"
                    >
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >
                        {{ form.ownership === "leased" ? "Lessor" : "Lienholder" }}
                        <span class="text-surface-400 font-normal normal-case tracking-normal ml-1"
                          >(Additional Interest)</span
                        >
                      </label>
                      <ContactSelector
                        v-model="lienholderContact"
                        :placeholder="`Search ${form.ownership === 'leased' ? 'lessor' : 'lienholder'}…`"
                      />
                      <p
                        v-if="form.lienholder_name"
                        class="text-xs text-surface-500 mt-1 mb-0 leading-snug"
                      >
                        <i class="pi pi-check-circle text-emerald-500 mr-1" />{{
                          form.lienholder_name
                        }}
                        <template v-if="lienholderAddressLine"
                          >— {{ lienholderAddressLine }}</template
                        >
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            </TabPanel>

            <!-- ── Coverages ────────────────────────────────────────────── -->
            <TabPanel value="coverages">
              <div class="flex flex-col gap-4 pt-3">
                <fieldset class="border border-surface-200 rounded-lg p-4">
                  <legend
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider px-1"
                  >
                    Third-Party Liability
                  </legend>
                  <div class="mt-1 grid gap-4 md:grid-cols-3">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                        >Limit</label
                      >
                      <Select
                        v-model="form.liability_limit"
                        :options="LIABILITY_OPTIONS"
                        option-label="label"
                        option-value="value"
                        placeholder="Select limit…"
                        show-clear
                        class="w-full"
                      />
                    </div>
                  </div>
                </fieldset>
                <fieldset class="border border-surface-200 rounded-lg p-4">
                  <legend
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider px-1"
                  >
                    Direct Compensation – Property Damage (DCPD)
                  </legend>
                  <div class="mt-1 grid gap-4 md:grid-cols-3">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                        >Deductible</label
                      >
                      <Select
                        v-model="form.dcpd_deductible"
                        :options="DCPD_OPTIONS"
                        option-label="label"
                        option-value="value"
                        placeholder="Select…"
                        class="w-full"
                      />
                    </div>
                  </div>
                </fieldset>
                <fieldset class="border border-surface-200 rounded-lg p-4">
                  <legend
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider px-1"
                  >
                    Loss or Damage
                  </legend>
                  <div class="flex flex-col gap-4 mt-2">
                    <div>
                      <p class="text-xs font-semibold text-surface-500 mb-2">
                        Collision or All Perils
                      </p>
                      <div class="grid gap-3 md:grid-cols-2">
                        <div class="flex flex-col gap-1">
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                            >Coverage Type</label
                          >
                          <Select
                            v-model="form.collision_all_perils_type"
                            :options="COLLISION_TYPE_OPTIONS"
                            option-label="label"
                            option-value="value"
                            class="w-full"
                          />
                        </div>
                        <div
                          v-if="
                            form.collision_all_perils_type &&
                            form.collision_all_perils_type !== 'none'
                          "
                          class="flex flex-col gap-1"
                        >
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                            >Deductible</label
                          >
                          <Select
                            v-model="form.collision_all_perils_deductible"
                            :options="DEDUCTIBLE_500_5000"
                            option-label="label"
                            option-value="value"
                            class="w-full"
                          />
                        </div>
                      </div>
                    </div>
                    <div>
                      <p class="text-xs font-semibold text-surface-500 mb-2">
                        Comprehensive or Specified Perils
                        <span
                          v-if="form.collision_all_perils_type === 'all_perils'"
                          class="text-emerald-600 font-normal normal-case tracking-normal ml-2"
                        >
                          <i class="pi pi-check-circle mr-1" />Included with All Perils
                        </span>
                      </p>
                      <div
                        class="grid gap-3 md:grid-cols-2"
                        :class="{
                          'opacity-40 pointer-events-none':
                            form.collision_all_perils_type === 'all_perils',
                        }"
                      >
                        <div class="flex flex-col gap-1">
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                            >Coverage Type</label
                          >
                          <Select
                            v-model="form.comp_specified_type"
                            :options="COMP_TYPE_OPTIONS"
                            option-label="label"
                            option-value="value"
                            class="w-full"
                          />
                        </div>
                        <div
                          v-if="form.comp_specified_type && form.comp_specified_type !== 'none'"
                          class="flex flex-col gap-1"
                        >
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                            >Deductible</label
                          >
                          <Select
                            v-model="form.comp_specified_deductible"
                            :options="DEDUCTIBLE_500_5000"
                            option-label="label"
                            option-value="value"
                            class="w-full"
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                </fieldset>
              </div>
            </TabPanel>

            <!-- ── Endorsements ─────────────────────────────────────────── -->
            <TabPanel value="endorsements">
              <div class="flex flex-col gap-2 pt-3">
                <template v-if="form.ownership === 'leased'">
                  <div
                    class="flex items-start gap-3 p-3 border border-emerald-200 bg-emerald-50 rounded-lg"
                  >
                    <i class="pi pi-lock text-emerald-600 mt-0.5"></i>
                    <div>
                      <span class="text-sm font-semibold text-surface-900"
                        >5A – Permission to Rent or Lease</span
                      >
                      <p class="text-xs text-emerald-600 m-0 mt-0.5">
                        Automatically included for leased vehicles
                      </p>
                    </div>
                  </div>
                </template>
                <template v-else>
                  <div class="flex items-start gap-3 p-3 border border-surface-200 rounded-lg">
                    <Checkbox
                      v-model="form.opcf_5a"
                      :binary="true"
                      input-id="opcf_5a"
                      class="mt-0.5"
                    />
                    <label
                      for="opcf_5a"
                      class="text-sm font-semibold text-surface-900 cursor-pointer"
                      >5A – Permission to Rent or Lease</label
                    >
                  </div>
                </template>
                <div class="p-3 border border-surface-200 rounded-lg">
                  <div class="flex items-center gap-3">
                    <Checkbox v-model="form.opcf_20" :binary="true" input-id="opcf_20" />
                    <label
                      for="opcf_20"
                      class="text-sm font-semibold text-surface-900 cursor-pointer"
                      >OPCF 20 – Loss of Use</label
                    >
                  </div>
                  <div v-if="form.opcf_20" class="pl-7 mt-2 max-w-[200px]">
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                      >Limit</label
                    >
                    <Select
                      v-model="form.opcf_20_limit"
                      :options="OPCF20_OPTIONS"
                      option-label="label"
                      option-value="value"
                      class="w-full"
                    />
                  </div>
                </div>
                <template v-if="form.ownership === 'financed'">
                  <div
                    class="flex items-start gap-3 p-3 border border-emerald-200 bg-emerald-50 rounded-lg"
                  >
                    <i class="pi pi-lock text-emerald-600 mt-0.5"></i>
                    <div>
                      <span class="text-sm font-semibold text-surface-900">OPCF 23A</span>
                      <p class="text-xs text-emerald-600 m-0 mt-0.5">
                        Automatically included for financed vehicles
                      </p>
                    </div>
                  </div>
                </template>
                <template v-else>
                  <div class="flex items-start gap-3 p-3 border border-surface-200 rounded-lg">
                    <Checkbox
                      v-model="form.opcf_23a"
                      :binary="true"
                      input-id="opcf_23a"
                      class="mt-0.5"
                    />
                    <label
                      for="opcf_23a"
                      class="text-sm font-semibold text-surface-900 cursor-pointer"
                      >OPCF 23A</label
                    >
                  </div>
                </template>
                <div class="p-3 border border-surface-200 rounded-lg">
                  <div class="flex items-center gap-3">
                    <Checkbox v-model="form.opcf_43" :binary="true" input-id="opcf_43" />
                    <label
                      for="opcf_43"
                      class="text-sm font-semibold text-surface-900 cursor-pointer"
                      >OPCF 43 – Limited Waiver of Depreciation</label
                    >
                  </div>
                  <div v-if="form.opcf_43" class="pl-7 mt-2 max-w-[200px]">
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                      >Duration</label
                    >
                    <Select
                      v-model="form.opcf_43_months"
                      :options="OPCF43_OPTIONS"
                      option-label="label"
                      option-value="value"
                      class="w-full"
                    />
                  </div>
                </div>
                <div class="flex items-center gap-3 p-3 border border-surface-200 rounded-lg">
                  <Checkbox v-model="form.opcf_44" :binary="true" input-id="opcf_44" />
                  <label for="opcf_44" class="text-sm font-semibold text-surface-900 cursor-pointer"
                    >OPCF 44 – Family Protection</label
                  >
                </div>
                <div class="flex items-center gap-3 p-3 border border-surface-200 rounded-lg">
                  <Checkbox
                    v-model="form.accident_waiver"
                    :binary="true"
                    input-id="accident_waiver"
                  />
                  <label
                    for="accident_waiver"
                    class="text-sm font-semibold text-surface-900 cursor-pointer"
                    >Accident Waiver</label
                  >
                </div>
                <div class="flex items-center gap-3 p-3 border border-surface-200 rounded-lg">
                  <Checkbox
                    v-model="form.minor_conviction_protection"
                    :binary="true"
                    input-id="minor_conviction"
                  />
                  <label
                    for="minor_conviction"
                    class="text-sm font-semibold text-surface-900 cursor-pointer"
                    >Minor Conviction Protection</label
                  >
                </div>
              </div>
            </TabPanel>

            <!-- ── Accident Benefits ────────────────────────────────────── -->
            <TabPanel value="accident_benefits">
              <div class="flex flex-col gap-4 pt-3">
                <fieldset class="border border-surface-200 rounded-lg p-4">
                  <legend
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider px-1"
                  >
                    Medical, Rehabilitation &amp; Attendant Care
                  </legend>
                  <p class="text-xs text-surface-500 mt-1 mb-3">
                    The standard $65,000 benefit always applies. Select an optional top-up tier if
                    purchased.
                  </p>
                  <div class="grid gap-4 md:grid-cols-2">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                        >Optional Top-Up</label
                      >
                      <Select
                        v-model="form.accident_benefits.medical_rehab_optional_tier"
                        :options="MEDICAL_REHAB_TIER_OPTIONS"
                        option-label="label"
                        option-value="value"
                        placeholder="Standard only"
                        show-clear
                        class="w-full"
                      />
                    </div>
                    <div class="flex items-end">
                      <div
                        class="flex items-center gap-3 p-3 border border-surface-200 rounded-lg w-full"
                      >
                        <Checkbox
                          v-model="form.accident_benefits.catastrophic_impairment_benefit"
                          :binary="true"
                          input-id="catastrophic_impairment"
                        />
                        <label
                          for="catastrophic_impairment"
                          class="text-sm font-semibold text-surface-900 cursor-pointer"
                          >Catastrophic Impairment Benefit (+$1,000,000)</label
                        >
                      </div>
                    </div>
                  </div>
                </fieldset>

                <fieldset class="border border-surface-200 rounded-lg p-4">
                  <legend
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider px-1"
                  >
                    Income Replacement, Non-Earner &amp; Caregiver
                  </legend>
                  <div class="flex flex-col gap-3 mt-1">
                    <div class="p-3 border border-surface-200 rounded-lg">
                      <div class="flex items-center gap-3">
                        <Checkbox
                          v-model="form.accident_benefits.income_replacement_benefit"
                          :binary="true"
                          input-id="income_replacement"
                        />
                        <label
                          for="income_replacement"
                          class="text-sm font-semibold text-surface-900 cursor-pointer"
                          >Income Replacement Benefit</label
                        >
                      </div>
                      <div
                        v-if="form.accident_benefits.income_replacement_benefit"
                        class="pl-7 mt-2 max-w-[220px]"
                      >
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                          >Weekly Amount</label
                        >
                        <Select
                          v-model="form.accident_benefits.income_replacement_weekly_amount"
                          :options="INCOME_REPLACEMENT_WEEKLY_OPTIONS"
                          option-label="label"
                          option-value="value"
                          class="w-full"
                        />
                      </div>
                    </div>
                    <div class="p-3 border border-surface-200 rounded-lg">
                      <div class="flex items-center gap-3">
                        <Checkbox
                          v-model="form.accident_benefits.non_earner_benefit"
                          :binary="true"
                          input-id="non_earner"
                        />
                        <label
                          for="non_earner"
                          class="text-sm font-semibold text-surface-900 cursor-pointer"
                          >Non-Earner Benefit</label
                        >
                      </div>
                      <div
                        v-if="form.accident_benefits.non_earner_benefit"
                        class="pl-7 mt-2 max-w-[220px]"
                      >
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                          >Weekly Amount</label
                        >
                        <Select
                          v-model="form.accident_benefits.non_earner_benefit_weekly_amount"
                          :options="NON_EARNER_WEEKLY_OPTIONS"
                          option-label="label"
                          option-value="value"
                          class="w-full"
                        />
                      </div>
                    </div>
                    <div class="p-3 border border-surface-200 rounded-lg">
                      <div class="flex items-center gap-3">
                        <Checkbox
                          v-model="form.accident_benefits.caregiver_benefit"
                          :binary="true"
                          input-id="caregiver"
                        />
                        <label
                          for="caregiver"
                          class="text-sm font-semibold text-surface-900 cursor-pointer"
                          >Caregiver Benefit</label
                        >
                      </div>
                      <div
                        v-if="form.accident_benefits.caregiver_benefit"
                        class="pl-7 mt-2 max-w-[220px]"
                      >
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                          >Weekly Amount</label
                        >
                        <Select
                          v-model="form.accident_benefits.caregiver_benefit_weekly_amount"
                          :options="CAREGIVER_WEEKLY_OPTIONS"
                          option-label="label"
                          option-value="value"
                          class="w-full"
                        />
                      </div>
                    </div>
                    <div class="p-3 border border-surface-200 rounded-lg">
                      <div class="flex items-center gap-3">
                        <Checkbox
                          v-model="form.accident_benefits.dependant_care_benefit"
                          :binary="true"
                          input-id="dependant_care"
                        />
                        <label
                          for="dependant_care"
                          class="text-sm font-semibold text-surface-900 cursor-pointer"
                          >Dependant Care Benefit</label
                        >
                      </div>
                      <div
                        v-if="form.accident_benefits.dependant_care_benefit"
                        class="pl-7 mt-2 max-w-[220px]"
                      >
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                          >Weekly Amount</label
                        >
                        <Select
                          v-model="form.accident_benefits.dependant_care_benefit_weekly_amount"
                          :options="DEPENDANT_CARE_WEEKLY_OPTIONS"
                          option-label="label"
                          option-value="value"
                          class="w-full"
                        />
                      </div>
                    </div>
                  </div>
                </fieldset>

                <fieldset class="border border-surface-200 rounded-lg p-4">
                  <legend
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider px-1"
                  >
                    Death &amp; Funeral Benefits
                  </legend>
                  <div class="flex flex-col gap-3 mt-1">
                    <div class="p-3 border border-surface-200 rounded-lg">
                      <div class="flex items-center gap-3">
                        <Checkbox
                          v-model="form.accident_benefits.death_benefit"
                          :binary="true"
                          input-id="death_benefit"
                        />
                        <label
                          for="death_benefit"
                          class="text-sm font-semibold text-surface-900 cursor-pointer"
                          >Death Benefit</label
                        >
                      </div>
                      <div
                        v-if="form.accident_benefits.death_benefit"
                        class="pl-7 mt-2 max-w-[220px]"
                      >
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                          >Amount</label
                        >
                        <Select
                          v-model="form.accident_benefits.death_benefit_amount"
                          :options="DEATH_BENEFIT_OPTIONS"
                          option-label="label"
                          option-value="value"
                          class="w-full"
                        />
                      </div>
                    </div>
                    <div class="p-3 border border-surface-200 rounded-lg">
                      <div class="flex items-center gap-3">
                        <Checkbox
                          v-model="form.accident_benefits.funeral_benefit"
                          :binary="true"
                          input-id="funeral_benefit"
                        />
                        <label
                          for="funeral_benefit"
                          class="text-sm font-semibold text-surface-900 cursor-pointer"
                          >Funeral Benefit</label
                        >
                      </div>
                      <div
                        v-if="form.accident_benefits.funeral_benefit"
                        class="pl-7 mt-2 max-w-[220px]"
                      >
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                          >Amount</label
                        >
                        <Select
                          v-model="form.accident_benefits.funeral_benefit_amount"
                          :options="FUNERAL_BENEFIT_OPTIONS"
                          option-label="label"
                          option-value="value"
                          class="w-full"
                        />
                      </div>
                    </div>
                  </div>
                </fieldset>

                <fieldset class="border border-surface-200 rounded-lg p-4">
                  <legend
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider px-1"
                  >
                    Other Optional Benefits
                  </legend>
                  <div class="flex flex-col gap-3 mt-1">
                    <div class="p-3 border border-surface-200 rounded-lg">
                      <div class="flex items-center gap-3">
                        <Checkbox
                          v-model="form.accident_benefits.lost_educational_expenses_benefit"
                          :binary="true"
                          input-id="lost_educational_expenses"
                        />
                        <label
                          for="lost_educational_expenses"
                          class="text-sm font-semibold text-surface-900 cursor-pointer"
                          >Lost Educational Expenses</label
                        >
                      </div>
                      <div
                        v-if="form.accident_benefits.lost_educational_expenses_benefit"
                        class="pl-7 mt-2 max-w-[220px]"
                      >
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                          >Amount</label
                        >
                        <Select
                          v-model="form.accident_benefits.lost_educational_expenses_amount"
                          :options="LOST_EDUCATIONAL_EXPENSES_OPTIONS"
                          option-label="label"
                          option-value="value"
                          class="w-full"
                        />
                      </div>
                    </div>
                    <div class="flex items-center gap-3 p-3 border border-surface-200 rounded-lg">
                      <Checkbox
                        v-model="form.accident_benefits.visitor_expenses_benefit"
                        :binary="true"
                        input-id="visitor_expenses"
                      />
                      <label
                        for="visitor_expenses"
                        class="text-sm font-semibold text-surface-900 cursor-pointer"
                        >Expenses of Visitors</label
                      >
                    </div>
                    <div class="p-3 border border-surface-200 rounded-lg">
                      <div class="flex items-center gap-3">
                        <Checkbox
                          v-model="form.accident_benefits.housekeeping_home_maintenance_benefit"
                          :binary="true"
                          input-id="housekeeping"
                        />
                        <label
                          for="housekeeping"
                          class="text-sm font-semibold text-surface-900 cursor-pointer"
                          >Housekeeping &amp; Home Maintenance</label
                        >
                      </div>
                      <div
                        v-if="form.accident_benefits.housekeeping_home_maintenance_benefit"
                        class="pl-7 mt-2 max-w-[220px]"
                      >
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                          >Weekly Amount</label
                        >
                        <Select
                          v-model="
                            form.accident_benefits.housekeeping_home_maintenance_weekly_amount
                          "
                          :options="HOUSEKEEPING_WEEKLY_OPTIONS"
                          option-label="label"
                          option-value="value"
                          class="w-full"
                        />
                      </div>
                    </div>
                    <div class="flex items-center gap-3 p-3 border border-surface-200 rounded-lg">
                      <Checkbox
                        v-model="form.accident_benefits.damage_to_clothing_benefit"
                        :binary="true"
                        input-id="damage_to_clothing"
                      />
                      <label
                        for="damage_to_clothing"
                        class="text-sm font-semibold text-surface-900 cursor-pointer"
                        >Damage to Clothing, Glasses &amp; Hearing Aids</label
                      >
                    </div>
                    <div class="flex items-center gap-3 p-3 border border-surface-200 rounded-lg">
                      <Checkbox
                        v-model="form.accident_benefits.indexation_benefit"
                        :binary="true"
                        input-id="indexation"
                      />
                      <label
                        for="indexation"
                        class="text-sm font-semibold text-surface-900 cursor-pointer"
                        >Indexation Benefit</label
                      >
                    </div>
                  </div>
                </fieldset>
              </div>
            </TabPanel>
          </TabPanels>
        </Tabs>
      </div>

      <!-- Pane footer -->
      <div
        class="flex flex-col-reverse gap-2 border-t border-surface-200 bg-surface-50 px-4 py-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:flex-row sm:justify-end"
      >
        <Button label="Cancel" severity="secondary" class="w-full sm:w-auto" @click="closePane" />
        <Button
          label="Save Vehicle"
          icon="pi pi-check"
          class="w-full sm:w-auto"
          @click="saveVehicle"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch } from "vue";
import { useToast } from "primevue/usetoast";
import ContactSelector from "@/components/contacts/ContactSelector.vue";
import type { OntarioVehicle, OntarioAccidentBenefits } from "@/services/coverageApi";
import type { AdditionalInterest } from "@/services/contactsApi";

const props = defineProps<{ modelValue: OntarioVehicle[] }>();
const emit = defineEmits<{ (e: "update:modelValue", v: OntarioVehicle[]): void }>();

const vehicles = computed(() => props.modelValue ?? []);
const toast = useToast();
const vehiclesWithAdditionalInterest = computed(
  () => vehicles.value.filter((vehicle) => !!vehicle.lienholder_name).length,
);

const showPane = ref(false);
const detailTab = ref<"details" | "coverages" | "endorsements" | "accident_benefits">("details");
const editingIndex = ref<number | null>(null);
const expandedRows = ref<Record<string, boolean>>({});

function emptyVehicle(): OntarioVehicle {
  return {
    id: `v-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    year: null,
    make: "",
    model: "",
    vin: "",
    purchase_date: null,
    purchase_condition: null,
    km_at_purchase: null,
    ownership: null,
    lienholder_id: null,
    lienholder_name: null,
    lienholder_address1: null,
    lienholder_address2: null,
    lienholder_city: null,
    lienholder_province: null,
    lienholder_postal_code: null,
    liability_limit: null,
    dcpd_deductible: null,
    collision_all_perils_type: null,
    collision_all_perils_deductible: null,
    comp_specified_type: null,
    comp_specified_deductible: null,
    opcf_5a: false,
    opcf_20: false,
    opcf_20_limit: null,
    opcf_23a: false,
    opcf_43: false,
    opcf_43_months: null,
    opcf_44: false,
    accident_waiver: false,
    minor_conviction_protection: false,
    accident_benefits: emptyAccidentBenefits(),
  };
}

function emptyAccidentBenefits(): OntarioAccidentBenefits {
  return {
    medical_rehab_optional_tier: null,
    catastrophic_impairment_benefit: false,
    income_replacement_benefit: false,
    income_replacement_weekly_amount: null,
    non_earner_benefit: false,
    non_earner_benefit_weekly_amount: null,
    caregiver_benefit: false,
    caregiver_benefit_weekly_amount: null,
    dependant_care_benefit: false,
    dependant_care_benefit_weekly_amount: null,
    death_benefit: false,
    death_benefit_amount: null,
    funeral_benefit: false,
    funeral_benefit_amount: null,
    lost_educational_expenses_benefit: false,
    lost_educational_expenses_amount: null,
    visitor_expenses_benefit: false,
    housekeeping_home_maintenance_benefit: false,
    housekeeping_home_maintenance_weekly_amount: null,
    damage_to_clothing_benefit: false,
    indexation_benefit: false,
  };
}

const form = reactive<OntarioVehicle>(emptyVehicle());

// Auto-apply required endorsements based on ownership
watch(
  () => form.ownership,
  (val) => {
    if (val === "leased") form.opcf_5a = true;
    if (val === "financed") form.opcf_23a = true;
  },
);

function rowClass(data: OntarioVehicle) {
  const idx = vehicles.value.indexOf(data);
  return idx === editingIndex.value ? "bg-primary/5" : "";
}
const paneTitle = computed(() =>
  editingIndex.value === null ? "New Vehicle" : vehicleTitle(form) || "Edit Vehicle",
);
const paneSubtitle = computed(() => {
  if (form.ownership === "leased") {
    return "Capture lease and coverage details together so required endorsements stay in sync.";
  }
  if (form.ownership === "financed") {
    return "Keep lienholder and endorsement details together while you update the vehicle record.";
  }

  return editingIndex.value === null
    ? "Add vehicle details, ownership, and coverage selections before this risk is rated."
    : "Review ownership, deductibles, and endorsements without leaving the coverage workflow.";
});

function openAdd() {
  Object.assign(form, emptyVehicle());
  editingIndex.value = null;
  detailTab.value = "details";
  showPane.value = true;
}

function openEdit(index: number) {
  const v = vehicles.value[index];
  Object.assign(form, JSON.parse(JSON.stringify(v)));
  if (!form.accident_benefits) form.accident_benefits = emptyAccidentBenefits();
  // Enforce auto-endorsements based on ownership
  if (form.ownership === "leased") form.opcf_5a = true;
  if (form.ownership === "financed") form.opcf_23a = true;
  editingIndex.value = index;
  detailTab.value = "details";
  expandedRows.value = {};
  showPane.value = true;
}

function closePane() {
  showPane.value = false;
  editingIndex.value = null;
}

function saveVehicle() {
  if (!form.make.trim() && !form.year) {
    toast.add({
      severity: "warn",
      summary: "Incomplete",
      detail: "Please enter at least Year and Make.",
      life: 3000,
    });
    return;
  }
  const snapshot = JSON.parse(JSON.stringify(form)) as OntarioVehicle;
  if (snapshot.collision_all_perils_type === "all_perils") {
    snapshot.comp_specified_type = null;
    snapshot.comp_specified_deductible = null;
  }
  const list = [...vehicles.value];
  if (editingIndex.value !== null) list[editingIndex.value] = snapshot;
  else list.push(snapshot);
  emit("update:modelValue", list);
  closePane();
}

function removeVehicle(index: number) {
  if (editingIndex.value === index) closePane();
  const list = [...vehicles.value];
  list.splice(index, 1);
  emit("update:modelValue", list);
}

// Lienholder / lessor selection — bridges the flat form fields to the
// ContactSelector's AdditionalInterest object (which may have multiple
// addresses per name, e.g. a bank with several servicing addresses).
const lienholderContact = computed<AdditionalInterest | null>({
  get: () =>
    form.lienholder_id
      ? {
          id: form.lienholder_id,
          name: form.lienholder_name ?? "",
          address1: form.lienholder_address1,
          address2: form.lienholder_address2,
          city: form.lienholder_city,
          province: form.lienholder_province,
          postal_code: form.lienholder_postal_code,
          created_at: null,
        }
      : null,
  set: (val) => {
    form.lienholder_id = val?.id ?? null;
    form.lienholder_name = val?.name ?? null;
    form.lienholder_address1 = val?.address1 ?? null;
    form.lienholder_address2 = val?.address2 ?? null;
    form.lienholder_city = val?.city ?? null;
    form.lienholder_province = val?.province ?? null;
    form.lienholder_postal_code = val?.postal_code ?? null;
  },
});

const lienholderAddressLine = computed(() =>
  [form.lienholder_address1, form.lienholder_city, form.lienholder_province]
    .filter(Boolean)
    .join(", "),
);

// Option constants
const LIABILITY_OPTIONS = [
  { label: "$1,000,000", value: 1_000_000 },
  { label: "$2,000,000", value: 2_000_000 },
  { label: "$3,000,000", value: 3_000_000 },
  { label: "$4,000,000", value: 4_000_000 },
  { label: "$5,000,000", value: 5_000_000 },
];
const DCPD_OPTIONS = [
  { label: "None (Declined)", value: "none" },
  { label: "$0", value: 0 },
  { label: "$500", value: 500 },
  { label: "$1,000", value: 1_000 },
];
const COLLISION_TYPE_OPTIONS = [
  { label: "None (Declined)", value: "none" },
  { label: "Collision", value: "collision" },
  { label: "All Perils", value: "all_perils" },
];
const COMP_TYPE_OPTIONS = [
  { label: "None (Declined)", value: "none" },
  { label: "Comprehensive", value: "comprehensive" },
  { label: "Specified Perils", value: "specified_perils" },
];
const DEDUCTIBLE_500_5000 = Array.from({ length: 10 }, (_, i) => {
  const v = 500 + i * 500;
  return { label: `$${v.toLocaleString()}`, value: v };
});
const OPCF20_OPTIONS = Array.from({ length: 9 }, (_, i) => {
  const v = 1_000 + i * 500;
  return { label: `$${v.toLocaleString()}`, value: v };
});
const OPCF43_OPTIONS = [
  { label: "24 months", value: 24 },
  { label: "36 months", value: 36 },
  { label: "48 months", value: 48 },
  { label: "60 months", value: 60 },
];
const MEDICAL_REHAB_TIER_OPTIONS = [
  { label: "$130,000 (Option 1)", value: "130k" },
  {
    label: "$1,000,000 / $2,000,000 if catastrophic, unlimited duration (Option 2)",
    value: "1m_2m",
  },
];
const INCOME_REPLACEMENT_WEEKLY_OPTIONS = [185, 300, 400, 500, 600, 800, 1000, 1500, 2000].map(
  (v) => ({ label: `$${v.toLocaleString()}/week`, value: v }),
);
const CAREGIVER_WEEKLY_OPTIONS = [185, 250, 300, 400, 500].map((v) => ({
  label: `$${v.toLocaleString()}/week`,
  value: v,
}));
const NON_EARNER_WEEKLY_OPTIONS = [185, 250, 300, 400].map((v) => ({
  label: `$${v.toLocaleString()}/week`,
  value: v,
}));
const LOST_EDUCATIONAL_EXPENSES_OPTIONS = [15_000, 20_000, 25_000].map((v) => ({
  label: `$${v.toLocaleString()}`,
  value: v,
}));
const DEPENDANT_CARE_WEEKLY_OPTIONS = [50, 75, 100, 150, 200].map((v) => ({
  label: `$${v.toLocaleString()}/week`,
  value: v,
}));
const DEATH_BENEFIT_OPTIONS = [25_000, 50_000, 100_000, 150_000, 200_000].map((v) => ({
  label: `$${v.toLocaleString()}`,
  value: v,
}));
const FUNERAL_BENEFIT_OPTIONS = [6_000, 8_000, 10_000, 15_000].map((v) => ({
  label: `$${v.toLocaleString()}`,
  value: v,
}));
const HOUSEKEEPING_WEEKLY_OPTIONS = [100, 150, 200, 300].map((v) => ({
  label: `$${v.toLocaleString()}/week`,
  value: v,
}));

function vehicleTitle(v: Partial<OntarioVehicle>): string {
  return [v.year, v.make, v.model].filter(Boolean).join(" ");
}
function capitalize(s: string): string {
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : s;
}
function formatMillion(n: number): string {
  return `$${(n / 1_000_000).toFixed(0)}M`;
}
function formatDed(n: number | null | undefined): string {
  return n != null ? `$${n.toLocaleString()}` : "";
}
function mobileCoverageSummary(vehicle: Partial<OntarioVehicle>): string {
  const coverageBits: string[] = [];

  if (vehicle.collision_all_perils_type === "all_perils") {
    coverageBits.push(`All Perils ${formatDed(vehicle.collision_all_perils_deductible)}`.trim());
    coverageBits.push("Comprehensive included");
  } else {
    if (vehicle.collision_all_perils_type === "collision") {
      coverageBits.push(`Collision ${formatDed(vehicle.collision_all_perils_deductible)}`.trim());
    } else if (vehicle.collision_all_perils_type === "none") {
      coverageBits.push("Collision declined");
    }

    if (vehicle.comp_specified_type === "comprehensive") {
      coverageBits.push(`Comprehensive ${formatDed(vehicle.comp_specified_deductible)}`.trim());
    } else if (vehicle.comp_specified_type === "specified_perils") {
      coverageBits.push(`Specified ${formatDed(vehicle.comp_specified_deductible)}`.trim());
    } else if (vehicle.comp_specified_type === "none") {
      coverageBits.push("Comprehensive declined");
    }
  }

  return coverageBits.length ? coverageBits.join(" · ") : "No loss or damage selections yet";
}
function mobileEndorsementSummary(vehicle: Partial<OntarioVehicle>): string {
  const items: string[] = [];
  if (vehicle.opcf_5a) items.push("OPCF 5A");
  if (vehicle.opcf_20) items.push("OPCF 20");
  if (vehicle.opcf_23a) items.push("OPCF 23A");
  if (vehicle.opcf_43) items.push("OPCF 43");
  if (vehicle.opcf_44) items.push("OPCF 44");
  if (vehicle.accident_waiver) items.push("Accident Waiver");
  if (vehicle.minor_conviction_protection) items.push("Minor Conviction Protection");
  return items.length ? items.join(" · ") : "No endorsements selected";
}
function mobileAccidentBenefitsSummary(vehicle: Partial<OntarioVehicle>): string {
  const rows = accidentBenefitsSummaryRows(vehicle.accident_benefits);
  return rows.length
    ? rows.map((r) => r.label).join(" · ")
    : "No optional accident benefits selected";
}
function accidentBenefitsSummaryRows(
  ab: OntarioAccidentBenefits | null | undefined,
): { label: string; value: string }[] {
  if (!ab) return [];
  const rows: { label: string; value: string }[] = [];
  const tierLabel = MEDICAL_REHAB_TIER_OPTIONS.find(
    (o) => o.value === ab.medical_rehab_optional_tier,
  )?.label;
  if (tierLabel) rows.push({ label: "Medical/Rehab Top-Up", value: tierLabel });
  if (ab.catastrophic_impairment_benefit)
    rows.push({ label: "Catastrophic Impairment Benefit", value: "+$1,000,000" });
  if (ab.income_replacement_benefit)
    rows.push({
      label: "Income Replacement Benefit",
      value: ab.income_replacement_weekly_amount
        ? `$${ab.income_replacement_weekly_amount.toLocaleString()}/week`
        : "Included",
    });
  if (ab.non_earner_benefit)
    rows.push({
      label: "Non-Earner Benefit",
      value: ab.non_earner_benefit_weekly_amount
        ? `$${ab.non_earner_benefit_weekly_amount.toLocaleString()}/week`
        : "Included",
    });
  if (ab.caregiver_benefit)
    rows.push({
      label: "Caregiver Benefit",
      value: ab.caregiver_benefit_weekly_amount
        ? `$${ab.caregiver_benefit_weekly_amount.toLocaleString()}/week`
        : "Included",
    });
  if (ab.dependant_care_benefit)
    rows.push({
      label: "Dependant Care Benefit",
      value: ab.dependant_care_benefit_weekly_amount
        ? `$${ab.dependant_care_benefit_weekly_amount.toLocaleString()}/week`
        : "Included",
    });
  if (ab.death_benefit)
    rows.push({
      label: "Death Benefit",
      value: ab.death_benefit_amount ? `$${ab.death_benefit_amount.toLocaleString()}` : "Included",
    });
  if (ab.funeral_benefit)
    rows.push({
      label: "Funeral Benefit",
      value: ab.funeral_benefit_amount
        ? `$${ab.funeral_benefit_amount.toLocaleString()}`
        : "Included",
    });
  if (ab.lost_educational_expenses_benefit)
    rows.push({
      label: "Lost Educational Expenses",
      value: ab.lost_educational_expenses_amount
        ? `$${ab.lost_educational_expenses_amount.toLocaleString()}`
        : "Included",
    });
  if (ab.visitor_expenses_benefit) rows.push({ label: "Expenses of Visitors", value: "Included" });
  if (ab.housekeeping_home_maintenance_benefit)
    rows.push({
      label: "Housekeeping & Home Maintenance",
      value: ab.housekeeping_home_maintenance_weekly_amount
        ? `$${ab.housekeeping_home_maintenance_weekly_amount.toLocaleString()}/week`
        : "Included",
    });
  if (ab.damage_to_clothing_benefit)
    rows.push({ label: "Damage to Clothing/Glasses/Hearing Aids", value: "Included" });
  if (ab.indexation_benefit) rows.push({ label: "Indexation Benefit", value: "Included" });
  return rows;
}
</script>

<style scoped>
.detail-pane {
  border: 1px solid var(--p-surface-200);
  box-shadow: none;
}

.detail-pane-tabs :deep(.p-tablist-content) {
  overflow-x: auto;
  scrollbar-width: none;
}

.detail-pane-tabs :deep(.p-tablist-content::-webkit-scrollbar) {
  display: none;
}

.detail-pane-tabs :deep(.p-tablist-tab-list) {
  min-width: max-content;
}

.detail-pane-tabs :deep(.p-tab) {
  min-height: 2.75rem;
  white-space: nowrap;
}
</style>

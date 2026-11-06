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
          @click="router.back()"
        />
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">{{ policy.policy_number }}</h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            {{ policy.insured_name }}
            <span v-if="mainPolicy?.insurance_company"> · {{ mainPolicy.insurance_company }}</span>
          </p>
        </div>
        <Tag
          :severity="statusSeverity(policy.policy_status)"
          :value="policy.policy_status"
          class="ml-2"
        />
      </div>
      <div class="flex items-center gap-2">
        <Button
          icon="pi pi-file-export"
          label="Generate Document"
          size="small"
          severity="secondary"
          outlined
          :disabled="!mainPolicy || !policy.client_customer_code"
          v-tooltip.top="
            !mainPolicy || !policy.client_customer_code ? 'No linked policy record yet' : ''
          "
          @click="showGenerateDialog = true"
        />
        <Button
          icon="pi pi-database"
          label="Edit Assets"
          size="small"
          severity="secondary"
          @click="router.push(`/auto-policies/${policy.id}/assets`)"
        />
        <Button
          v-if="policy.policy_status === 'quote'"
          icon="pi pi-check-circle"
          label="Issue Policy"
          size="small"
          @click="showIssueDialog = true"
        />
        <template v-else>
          <Button
            icon="pi pi-undo"
            label="Revert to Quote"
            size="small"
            severity="secondary"
            outlined
            :loading="reverting"
            @click="confirmRevertToQuote"
          />
          <Button
            icon="pi pi-pencil"
            label="Make a Change"
            size="small"
            @click="router.push(`/auto-policies/${policy.id}/change`)"
          />
        </template>
      </div>
    </div>

    <!-- KPI strip: prefer main Policy data when available -->
    <div class="grid grid-cols-2 gap-4 mb-6 md:grid-cols-4">
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Insurer</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">
            {{ mainPolicy?.insurance_company ?? policy.insurer_name ?? "—" }}
          </p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Effective</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">
            {{ mainPolicy?.start_date ?? policy.start_date }}
          </p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Expiry</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">
            {{ mainPolicy?.expiry_date ?? policy.expiry_date ?? "—" }}
          </p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Annual Premium</p>
          <p class="text-2xl font-bold text-primary m-0 mt-1">
            {{ premiumDisplay }}
          </p>
        </template>
      </Card>
    </div>

    <!-- Policy Information | Drivers | Vehicles | Coverages -->
    <Tabs v-model:value="activeTab" class="mb-4">
      <TabList>
        <Tab value="policy-information">Policy Information</Tab>
        <Tab value="drivers">
          Drivers
          <span class="ml-1 text-xs text-surface-400">({{ policy.drivers?.length ?? 0 }})</span>
        </Tab>
        <Tab value="vehicles">
          Vehicles
          <span class="ml-1 text-xs text-surface-400">({{ policy.vehicles?.length ?? 0 }})</span>
        </Tab>
        <Tab v-if="!locked && policy.policy_status !== 'quote'" value="coverages">Coverages</Tab>
      </TabList>

      <TabPanels>
        <!-- Policy Information -->
        <TabPanel value="policy-information" class="pt-4">
          <PolicyInformationPanel
            compact
            :policy="mainPolicy"
            :account="account"
            :members="members"
            :line-of-business-id="mainPolicy?.line_of_business_id ?? null"
            readonly
            @saved="mainPolicy = $event"
          />
        </TabPanel>

        <!-- Drivers -->
        <TabPanel value="drivers" class="pt-4">
          <DataTable
            :value="policy.drivers ?? []"
            size="small"
            class="text-xs"
            v-model:expanded-rows="expandedDrivers"
            data-key="id"
          >
            <template #empty
              ><span class="text-surface-400"
                >No drivers on record. Use Make a Change to add drivers.</span
              ></template
            >
            <Column expander style="width: 40px" />
            <Column header="Name">
              <template #body="{ data }">
                <span class="font-semibold text-surface-900"
                  >{{ data.first_name }} {{ data.last_name }}</span
                >
              </template>
            </Column>
            <Column header="DOB">
              <template #body="{ data }"
                ><span class="text-surface-700">{{ data.date_of_birth ?? "—" }}</span></template
              >
            </Column>
            <Column header="Licence">
              <template #body="{ data }">
                <span class="text-surface-700">{{
                  [data.licence_class, data.licence_province].filter(Boolean).join(" · ") || "—"
                }}</span>
              </template>
            </Column>
            <Column header="Licence #">
              <template #body="{ data }"
                ><span class="text-surface-700">{{ data.licence_number ?? "—" }}</span></template
              >
            </Column>
            <Column header="Role">
              <template #body="{ data }">
                <Tag
                  :severity="
                    data.role === 'principal'
                      ? 'info'
                      : data.role === 'excluded'
                        ? 'danger'
                        : 'secondary'
                  "
                  :value="data.role ?? '—'"
                />
              </template>
            </Column>
            <template #expansion="{ data }">
              <div class="driver-read-columns px-4 py-3 bg-surface-50">
                <section class="driver-read-details min-w-0 space-y-4">
                  <!-- Identity & background -->
                  <div>
                    <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider mb-2">
                      Identity
                    </p>
                    <div class="grid grid-cols-2 gap-x-6 gap-y-1 md:grid-cols-4">
                      <div v-if="data.gender">
                        <span class="text-surface-400">Gender</span><br /><span
                          class="text-surface-700 capitalize"
                          >{{ data.gender }}</span
                        >
                      </div>
                      <div v-if="data.marital_status">
                        <span class="text-surface-400">Marital Status</span><br /><span
                          class="text-surface-700 capitalize"
                          >{{ data.marital_status }}</span
                        >
                      </div>
                      <div v-if="data.relationship">
                        <span class="text-surface-400">Relationship</span><br /><span
                          class="text-surface-700"
                          >{{ data.relationship }}</span
                        >
                      </div>
                      <div v-if="data.occupation">
                        <span class="text-surface-400">Occupation</span><br /><span
                          class="text-surface-700"
                          >{{ data.occupation }}</span
                        >
                      </div>
                      <div v-if="data.retired">
                        <span class="text-surface-400">Status</span><br /><Tag
                          value="Retired"
                          severity="secondary"
                        />
                      </div>
                    </div>
                  </div>
                  <!-- Licence history -->
                  <div>
                    <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider mb-2">
                      Licence
                    </p>
                    <div class="grid grid-cols-2 gap-x-6 gap-y-1 md:grid-cols-4">
                      <div v-if="data.g1_date">
                        <span class="text-surface-400">G1 Date</span><br /><span
                          class="text-surface-700"
                          >{{ data.g1_date }}</span
                        >
                      </div>
                      <div v-if="data.g2_date">
                        <span class="text-surface-400">G2 Date</span><br /><span
                          class="text-surface-700"
                          >{{ data.g2_date }}</span
                        >
                      </div>
                      <div v-if="data.g_date">
                        <span class="text-surface-400">G Date</span><br /><span
                          class="text-surface-700"
                          >{{ data.g_date }}</span
                        >
                      </div>
                      <div v-if="data.years_licensed">
                        <span class="text-surface-400">Years Licensed</span><br /><span
                          class="text-surface-700"
                          >{{ data.years_licensed }}</span
                        >
                      </div>
                      <div v-if="data.drivers_training">
                        <span class="text-surface-400">Training</span><br /><Tag
                          value="Completed"
                          severity="success"
                        />
                      </div>
                    </div>
                  </div>
                  <section v-if="data.vehicle_assignments?.length">
                    <h4 class="text-sm font-semibold text-surface-900 m-0 mb-2">
                      Vehicle assignments
                    </h4>
                    <p
                      v-for="assignment in data.vehicle_assignments"
                      :key="assignment.vehicle_key"
                      class="text-surface-700 m-0"
                    >
                      {{ assignmentVehicleLabel(assignment.vehicle_key) }} — {{ assignment.role }}
                      <span v-if="assignment.role === 'excluded'"> (OPCF 28A)</span>
                    </p>
                  </section>
                  <!-- Insurance history -->
                  <div
                    v-if="
                      data.current_carrier ||
                      data.continuously_insured_since ||
                      data.current_company_since
                    "
                  >
                    <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider mb-2">
                      Insurance History
                    </p>
                    <div class="grid grid-cols-2 gap-x-6 gap-y-1 md:grid-cols-3">
                      <div v-if="data.current_carrier">
                        <span class="text-surface-400">Current Carrier</span><br /><span
                          class="text-surface-700"
                          >{{ data.current_carrier }}</span
                        >
                      </div>
                      <div v-if="data.continuously_insured_since">
                        <span class="text-surface-400">Insured Since</span><br /><span
                          class="text-surface-700"
                          >{{ data.continuously_insured_since }}</span
                        >
                      </div>
                      <div v-if="data.current_company_since">
                        <span class="text-surface-400">With Current Co. Since</span><br /><span
                          class="text-surface-700"
                          >{{ data.current_company_since }}</span
                        >
                      </div>
                    </div>
                  </div>
                </section>
                <section class="driver-read-history min-w-0 space-y-4">
                  <!-- Convictions -->
                  <div>
                    <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider mb-2">
                      Convictions
                    </p>
                    <DataTable
                      v-if="data.convictions?.length"
                      :value="data.convictions"
                      size="small"
                      class="text-xs"
                    >
                      <Column header="Date"
                        ><template #body="{ data: r }"
                          ><span class="text-surface-700">{{ r.date ?? "—" }}</span></template
                        ></Column
                      >
                      <Column header="Type"
                        ><template #body="{ data: r }"
                          ><span class="text-surface-700">{{
                            r.conviction_type ?? "—"
                          }}</span></template
                        ></Column
                      >
                      <Column header="Severity"
                        ><template #body="{ data: r }"
                          ><span class="text-surface-500">{{ r.severity ?? "—" }}</span></template
                        ></Column
                      >
                    </DataTable>
                    <p v-if="!data.convictions?.length" class="m-0 text-surface-500">
                      No convictions recorded.
                    </p>
                  </div>
                  <!-- Claims -->
                  <div>
                    <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider mb-2">
                      Claims
                    </p>
                    <DataTable
                      v-if="data.claims?.length"
                      :value="data.claims"
                      size="small"
                      class="text-xs"
                    >
                      <Column header="Date"
                        ><template #body="{ data: r }"
                          ><span class="text-surface-700">{{ r.date ?? "—" }}</span></template
                        ></Column
                      >
                      <Column header="At Fault"
                        ><template #body="{ data: r }"
                          ><Tag
                            :value="r.at_fault ? 'Yes' : 'No'"
                            :severity="r.at_fault ? 'danger' : 'secondary'" /></template
                      ></Column>
                      <Column header="Description"
                        ><template #body="{ data: r }"
                          ><span class="text-surface-500">{{
                            r.description ?? "—"
                          }}</span></template
                        ></Column
                      >
                    </DataTable>
                    <p v-if="!data.claims?.length" class="m-0 text-surface-500">
                      No claims recorded.
                    </p>
                  </div>
                  <section>
                    <h4
                      class="text-xs font-semibold text-surface-400 uppercase tracking-wider mb-2"
                    >
                      Licence suspensions
                    </h4>
                    <DataTable
                      v-if="data.suspensions?.length"
                      :value="data.suspensions"
                      size="small"
                      class="text-xs"
                    >
                      <Column header="Reason"
                        ><template #body="{ data: row }"
                          ><span class="text-surface-700">{{
                            row.description ?? "—"
                          }}</span></template
                        ></Column
                      >
                      <Column header="Start"
                        ><template #body="{ data: row }"
                          ><span class="text-surface-700">{{ row.date ?? "—" }}</span></template
                        ></Column
                      >
                      <Column header="Months"
                        ><template #body="{ data: row }"
                          ><span class="text-surface-700">{{
                            row.duration_months ?? "—"
                          }}</span></template
                        ></Column
                      >
                      <Column header="Reinstatement"
                        ><template #body="{ data: row }"
                          ><span class="text-surface-700">{{
                            row.reinstate_date ?? "—"
                          }}</span></template
                        ></Column
                      >
                    </DataTable>
                    <p v-else class="m-0 text-surface-500">No licence suspensions recorded.</p>
                  </section>
                  <!-- Lapses -->
                  <div>
                    <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider mb-2">
                      Coverage Lapses
                    </p>
                    <DataTable
                      v-if="data.lapses?.length"
                      :value="data.lapses"
                      size="small"
                      class="text-xs"
                    >
                      <Column header="Date"
                        ><template #body="{ data: r }"
                          ><span class="text-surface-700">{{ r.date ?? "—" }}</span></template
                        ></Column
                      >
                      <Column header="Duration (months)"
                        ><template #body="{ data: r }"
                          ><span class="text-surface-700">{{
                            r.duration_months ?? "—"
                          }}</span></template
                        ></Column
                      >
                      <Column header="Reinstated"
                        ><template #body="{ data: r }"
                          ><span class="text-surface-500">{{
                            r.reinstate_date ?? "—"
                          }}</span></template
                        ></Column
                      >
                    </DataTable>
                    <p v-else class="m-0 text-surface-500">No coverage lapses recorded.</p>
                  </div>
                </section>
              </div>
            </template>
          </DataTable>
        </TabPanel>

        <!-- Vehicles -->
        <TabPanel value="vehicles" class="pt-4">
          <DataTable
            :value="policy.vehicles ?? []"
            size="small"
            class="text-xs"
            v-model:expanded-rows="expandedVehicles"
            data-key="vehicle_uuid"
          >
            <template #empty
              ><span class="text-surface-400"
                >No vehicles on record. Use Make a Change to add vehicles.</span
              ></template
            >
            <Column expander style="width: 40px" />
            <Column header="Vehicle">
              <template #body="{ data }">
                <span class="font-semibold text-surface-900"
                  >{{ data.year }} {{ data.make }} {{ data.model }}</span
                >
              </template>
            </Column>
            <Column header="VIN">
              <template #body="{ data }"
                ><span class="text-surface-700">{{ data.vin ?? "—" }}</span></template
              >
            </Column>
            <Column header="Use">
              <template #body="{ data }"
                ><span class="text-surface-500 capitalize">{{
                  data.use_code ?? "—"
                }}</span></template
              >
            </Column>
            <Column header="Ownership">
              <template #body="{ data }"
                ><span class="text-surface-500 capitalize">{{
                  data.ownership ?? "—"
                }}</span></template
              >
            </Column>

            <template #expansion="{ data }">
              <!-- Issued policies and quotes use the same combined vehicle + coverage view. -->
              <div
                v-if="locked || policy.policy_status === 'quote'"
                class="px-4 py-4 bg-surface-50 sm:px-6 sm:py-5"
              >
                <div class="grid gap-6 xl:grid-cols-2">
                  <!-- LEFT: Vehicle Details + Commercial Details + Lienholder -->
                  <div class="flex flex-col gap-5">
                    <div>
                      <p class="font-semibold text-surface-500 uppercase tracking-wider mb-2">
                        Vehicle Details
                      </p>
                      <div
                        class="divide-y divide-surface-100 rounded-lg border border-surface-200 overflow-hidden"
                      >
                        <div class="flex items-center justify-between px-4 py-2 bg-white">
                          <span class="text-surface-700">Year / Make / Model</span>
                          <span class="font-semibold text-surface-900"
                            >{{ data.year }} {{ data.make }} {{ data.model }}</span
                          >
                        </div>
                        <div class="flex items-center justify-between px-4 py-2 bg-white">
                          <span class="text-surface-700">VIN</span>
                          <span class="font-semibold text-surface-900">{{ data.vin ?? "—" }}</span>
                        </div>
                        <div class="flex items-center justify-between px-4 py-2 bg-white">
                          <span class="text-surface-700">Vehicle Use</span>
                          <span class="text-surface-700 capitalize">{{
                            data.use_code ?? "—"
                          }}</span>
                        </div>
                        <div class="flex items-center justify-between px-4 py-2 bg-white">
                          <span class="text-surface-700">Annual KM</span>
                          <span class="text-surface-700">{{
                            data.annual_km != null ? data.annual_km.toLocaleString() + " km" : "—"
                          }}</span>
                        </div>
                        <div class="flex items-center justify-between px-4 py-2 bg-white">
                          <span class="text-surface-700">Business KM (Annual)</span>
                          <span class="text-surface-700">{{
                            (data.business_km ?? 0).toLocaleString() + " km"
                          }}</span>
                        </div>
                        <div class="flex items-center justify-between px-4 py-2 bg-white">
                          <span class="text-surface-700">Ownership</span>
                          <span class="text-surface-700 capitalize">{{
                            data.ownership ?? "—"
                          }}</span>
                        </div>
                        <div class="flex items-center justify-between px-4 py-2 bg-white">
                          <span class="text-surface-700">Purchase Date</span>
                          <span class="text-surface-700">{{ data.purchase_date ?? "—" }}</span>
                        </div>
                        <div class="flex items-center justify-between px-4 py-2 bg-white">
                          <span class="text-surface-700">Purchased As</span>
                          <span class="text-surface-700 capitalize">{{
                            data.purchase_condition ?? "—"
                          }}</span>
                        </div>
                        <div class="flex items-center justify-between px-4 py-2 bg-white">
                          <span class="text-surface-700">Purchase Price</span>
                          <span class="text-surface-700">{{
                            data.purchase_price != null ? fmtCurrency(data.purchase_price) : "—"
                          }}</span>
                        </div>
                        <div class="flex items-center justify-between px-4 py-2 bg-white">
                          <span class="text-surface-700">KM at Purchase</span>
                          <span class="text-surface-700">{{
                            data.km_at_purchase != null
                              ? data.km_at_purchase.toLocaleString() + " km"
                              : "—"
                          }}</span>
                        </div>
                      </div>
                    </div>

                    <div v-if="data.is_commercial">
                      <p class="font-semibold text-surface-500 uppercase tracking-wider mb-2">
                        Commercial Details
                      </p>
                      <div
                        class="divide-y divide-surface-100 rounded-lg border border-surface-200 overflow-hidden"
                      >
                        <div
                          v-if="data.use_class"
                          class="flex items-center justify-between px-4 py-2 bg-white"
                        >
                          <span class="text-surface-700">Use Class</span>
                          <span class="font-semibold text-surface-900"
                            >Class {{ data.use_class }}</span
                          >
                        </div>
                        <div
                          v-if="data.pleasure_pct != null"
                          class="flex items-center justify-between px-4 py-2 bg-white"
                        >
                          <span class="text-surface-700">Pleasure Use</span>
                          <span class="text-surface-700">{{ data.pleasure_pct }}%</span>
                        </div>
                        <div
                          v-if="data.business_pct != null"
                          class="flex items-center justify-between px-4 py-2 bg-white"
                        >
                          <span class="text-surface-700">Business Use</span>
                          <span class="text-surface-700">{{ data.business_pct }}%</span>
                        </div>
                        <div
                          v-if="data.normal_radius"
                          class="flex items-center justify-between px-4 py-2 bg-white"
                        >
                          <span class="text-surface-700">Normal Radius</span>
                          <span class="text-surface-700">{{ data.normal_radius }} km</span>
                        </div>
                        <div
                          v-if="data.max_radius"
                          class="flex items-center justify-between px-4 py-2 bg-white"
                        >
                          <span class="text-surface-700">Max Radius</span>
                          <span class="text-surface-700">{{ data.max_radius }} km</span>
                        </div>
                        <div
                          v-if="data.gvw"
                          class="flex items-center justify-between px-4 py-2 bg-white"
                        >
                          <span class="text-surface-700">GVW</span>
                          <span class="text-surface-700">{{ data.gvw.toLocaleString() }} kg</span>
                        </div>
                      </div>
                    </div>

                    <div>
                      <p class="font-semibold text-surface-500 uppercase tracking-wider mb-2">
                        {{
                          data.ownership === "leased"
                            ? "Lessor"
                            : "Additional Interest / Lienholder"
                        }}
                      </p>
                      <div
                        v-if="data.lienholder_name"
                        class="rounded-lg border border-surface-200 bg-white px-4 py-3 flex flex-col gap-0.5"
                      >
                        <p class="font-semibold text-surface-900 m-0">{{ data.lienholder_name }}</p>
                        <p v-if="data.lienholder_address" class="text-surface-700 m-0">
                          {{ data.lienholder_address }}
                        </p>
                        <p
                          v-if="
                            data.lienholder_city ||
                            data.lienholder_province ||
                            data.lienholder_postal
                          "
                          class="text-surface-700 m-0"
                        >
                          {{
                            [data.lienholder_city, data.lienholder_province, data.lienholder_postal]
                              .filter(Boolean)
                              .join(", ")
                          }}
                        </p>
                      </div>
                      <div
                        v-else
                        class="rounded-lg border border-dashed border-surface-200 px-4 py-3"
                      >
                        <span class="text-surface-300 italic">None</span>
                      </div>
                    </div>
                  </div>

                  <!-- RIGHT: Coverages + Endorsements + Accident Benefits -->
                  <div class="flex flex-col gap-5">
                    <div>
                      <p class="font-semibold text-surface-500 uppercase tracking-wider mb-2">
                        Coverages
                      </p>
                      <div
                        class="divide-y divide-surface-100 rounded-lg border border-surface-200 overflow-hidden"
                      >
                        <div class="flex items-center justify-between px-4 py-2 bg-white">
                          <span class="text-surface-700">Third-Party Liability</span>
                          <span
                            v-if="coverageFor(data, 'tpl')?.limit_amount"
                            class="font-semibold text-surface-900"
                            >{{ fmtCurrency(coverageFor(data, "tpl")!.limit_amount!) }} limit</span
                          >
                          <span v-else class="text-surface-300 italic">Not set</span>
                        </div>
                        <div class="flex items-center justify-between px-4 py-2 bg-white">
                          <span class="text-surface-700">DCPD</span>
                          <span
                            v-if="!isIncluded(data, 'dcpd')"
                            class="text-red-500 font-semibold italic"
                            >Declined</span
                          >
                          <span
                            v-else-if="coverageFor(data, 'dcpd')?.deductible != null"
                            class="font-semibold text-surface-900"
                            >{{
                              fmtCurrency(coverageFor(data, "dcpd")!.deductible!)
                            }}
                            deductible</span
                          >
                          <span v-else class="text-surface-300 italic">Not set</span>
                        </div>
                        <div
                          v-if="isIncluded(data, 'all_perils') || isIncluded(data, 'collision')"
                          class="flex items-center justify-between px-4 py-2 bg-white"
                        >
                          <span class="text-surface-700">{{
                            isIncluded(data, "all_perils") ? "All Perils" : "Collision"
                          }}</span>
                          <span class="font-semibold text-surface-900"
                            >{{
                              fmtCurrency(
                                (coverageFor(data, "all_perils") ?? coverageFor(data, "collision"))
                                  ?.deductible ?? 0,
                              )
                            }}
                            deductible</span
                          >
                        </div>
                        <div v-else class="flex items-center justify-between px-4 py-2 bg-white">
                          <span class="text-surface-700">Collision</span>
                          <span class="text-red-500 font-semibold italic">Declined</span>
                        </div>
                        <div
                          v-if="isIncluded(data, 'all_perils')"
                          class="flex items-center justify-between px-4 py-2 bg-white"
                        >
                          <span class="text-surface-700">Comprehensive</span>
                          <span class="text-emerald-600 font-semibold"
                            >Included with All Perils</span
                          >
                        </div>
                        <template v-else>
                          <div
                            v-if="
                              isIncluded(data, 'comprehensive') ||
                              isIncluded(data, 'specified_perils')
                            "
                            class="flex items-center justify-between px-4 py-2 bg-white"
                          >
                            <span class="text-surface-700">{{
                              isIncluded(data, "comprehensive")
                                ? "Comprehensive"
                                : "Specified Perils"
                            }}</span>
                            <span class="font-semibold text-surface-900"
                              >{{
                                fmtCurrency(
                                  (
                                    coverageFor(data, "comprehensive") ??
                                    coverageFor(data, "specified_perils")
                                  )?.deductible ?? 0,
                                )
                              }}
                              deductible</span
                            >
                          </div>
                          <div v-else class="flex items-center justify-between px-4 py-2 bg-white">
                            <span class="text-surface-700">Comprehensive / Specified</span>
                            <span class="text-red-500 font-semibold italic">Declined</span>
                          </div>
                        </template>
                      </div>
                    </div>

                    <div>
                      <p class="font-semibold text-surface-400 uppercase tracking-wider mb-2">
                        Endorsements
                      </p>
                      <div
                        class="divide-y divide-surface-100 rounded-lg border border-surface-200 overflow-hidden"
                      >
                        <div
                          v-for="code in ENDORSEMENT_CODES"
                          :key="code"
                          class="flex items-center justify-between px-4 py-2 bg-white"
                        >
                          <span class="text-surface-700">{{ COVERAGE_LABELS[code] ?? code }}</span>
                          <span
                            v-if="isIncluded(data, code)"
                            class="text-emerald-600 font-semibold"
                          >
                            Included<template
                              v-if="code === 'loss_of_use' && coverageFor(data, code)?.limit_amount"
                            >
                              · {{ fmtCurrency(coverageFor(data, code)!.limit_amount!) }}</template
                            ><template
                              v-if="code === 'opcf_43' && coverageFor(data, code)?.limit_amount"
                            >
                              · {{ coverageFor(data, code)!.limit_amount }} months</template
                            >
                          </span>
                          <span v-else class="text-surface-300 italic">Not included</span>
                        </div>
                      </div>
                    </div>

                    <div>
                      <p class="font-semibold text-surface-500 uppercase tracking-wider mb-2">
                        Accident Benefits
                        <span class="text-surface-400 font-normal normal-case tracking-normal ml-1"
                          >(Standard Medical/Rehab &amp; Attendant Care always applies)</span
                        >
                      </p>
                      <div
                        v-if="
                          accidentBenefitLines(
                            coverageFor(data, 'accident_benefits') ?? {
                              coverage_code: 'accident_benefits',
                              limit_amount: null,
                              deductible: null,
                              is_waived: false,
                              endorsements: [],
                            },
                          ).length
                        "
                        class="divide-y divide-surface-100 rounded-lg border border-surface-200 overflow-hidden"
                      >
                        <div
                          v-for="line in accidentBenefitLines(
                            coverageFor(data, 'accident_benefits')!,
                          )"
                          :key="line"
                          class="px-4 py-2 bg-white text-surface-700"
                        >
                          {{ line }}
                        </div>
                      </div>
                      <div
                        v-else
                        class="rounded-lg border border-dashed border-surface-200 px-4 py-3"
                      >
                        <span class="text-surface-300 italic"
                          >No optional accident benefits selected</span
                        >
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <!-- Other unlocked legacy states retain the vehicle-only fallback. -->
              <div v-else class="px-4 py-4 bg-surface-50 sm:px-6 sm:py-5">
                <div class="flex flex-col gap-5">
                  <div>
                    <p class="font-semibold text-surface-500 uppercase tracking-wider mb-2">
                      Vehicle Details
                    </p>
                    <div
                      class="divide-y divide-surface-100 rounded-lg border border-surface-200 overflow-hidden"
                    >
                      <div class="flex items-center justify-between px-4 py-2 bg-white">
                        <span class="text-surface-700">Year / Make / Model</span>
                        <span class="font-semibold text-surface-900"
                          >{{ data.year }} {{ data.make }} {{ data.model }}</span
                        >
                      </div>
                      <div class="flex items-center justify-between px-4 py-2 bg-white">
                        <span class="text-surface-700">VIN</span>
                        <span class="font-semibold text-surface-900">{{ data.vin ?? "—" }}</span>
                      </div>
                      <div class="flex items-center justify-between px-4 py-2 bg-white">
                        <span class="text-surface-700">Vehicle Use</span>
                        <span class="text-surface-700 capitalize">{{ data.use_code ?? "—" }}</span>
                      </div>
                      <div class="flex items-center justify-between px-4 py-2 bg-white">
                        <span class="text-surface-700">Annual KM</span>
                        <span class="text-surface-700">{{
                          data.annual_km != null ? data.annual_km.toLocaleString() + " km" : "—"
                        }}</span>
                      </div>
                      <div class="flex items-center justify-between px-4 py-2 bg-white">
                        <span class="text-surface-700">Business KM (Annual)</span>
                        <span class="text-surface-700">{{
                          (data.business_km ?? 0).toLocaleString() + " km"
                        }}</span>
                      </div>
                      <div class="flex items-center justify-between px-4 py-2 bg-white">
                        <span class="text-surface-700">Ownership</span>
                        <span class="text-surface-700 capitalize">{{ data.ownership ?? "—" }}</span>
                      </div>
                      <div class="flex items-center justify-between px-4 py-2 bg-white">
                        <span class="text-surface-700">Purchase Date</span>
                        <span class="text-surface-700">{{ data.purchase_date ?? "—" }}</span>
                      </div>
                      <div class="flex items-center justify-between px-4 py-2 bg-white">
                        <span class="text-surface-700">Purchased As</span>
                        <span class="text-surface-700 capitalize">{{
                          data.purchase_condition ?? "—"
                        }}</span>
                      </div>
                      <div class="flex items-center justify-between px-4 py-2 bg-white">
                        <span class="text-surface-700">Purchase Price</span>
                        <span class="text-surface-700">{{
                          data.purchase_price != null ? fmtCurrency(data.purchase_price) : "—"
                        }}</span>
                      </div>
                      <div class="flex items-center justify-between px-4 py-2 bg-white">
                        <span class="text-surface-700">KM at Purchase</span>
                        <span class="text-surface-700">{{
                          data.km_at_purchase != null
                            ? data.km_at_purchase.toLocaleString() + " km"
                            : "—"
                        }}</span>
                      </div>
                    </div>
                  </div>

                  <div v-if="data.is_commercial">
                    <p class="font-semibold text-surface-500 uppercase tracking-wider mb-2">
                      Commercial Details
                    </p>
                    <div
                      class="divide-y divide-surface-100 rounded-lg border border-surface-200 overflow-hidden"
                    >
                      <div
                        v-if="data.use_class"
                        class="flex items-center justify-between px-4 py-2 bg-white"
                      >
                        <span class="text-surface-700">Use Class</span>
                        <span class="font-semibold text-surface-900"
                          >Class {{ data.use_class }}</span
                        >
                      </div>
                      <div
                        v-if="data.pleasure_pct != null"
                        class="flex items-center justify-between px-4 py-2 bg-white"
                      >
                        <span class="text-surface-700">Pleasure Use</span>
                        <span class="text-surface-700">{{ data.pleasure_pct }}%</span>
                      </div>
                      <div
                        v-if="data.business_pct != null"
                        class="flex items-center justify-between px-4 py-2 bg-white"
                      >
                        <span class="text-surface-700">Business Use</span>
                        <span class="text-surface-700">{{ data.business_pct }}%</span>
                      </div>
                      <div
                        v-if="data.normal_radius"
                        class="flex items-center justify-between px-4 py-2 bg-white"
                      >
                        <span class="text-surface-700">Normal Radius</span>
                        <span class="text-surface-700">{{ data.normal_radius }} km</span>
                      </div>
                      <div
                        v-if="data.max_radius"
                        class="flex items-center justify-between px-4 py-2 bg-white"
                      >
                        <span class="text-surface-700">Max Radius</span>
                        <span class="text-surface-700">{{ data.max_radius }} km</span>
                      </div>
                      <div
                        v-if="data.gvw"
                        class="flex items-center justify-between px-4 py-2 bg-white"
                      >
                        <span class="text-surface-700">GVW</span>
                        <span class="text-surface-700">{{ data.gvw.toLocaleString() }} kg</span>
                      </div>
                    </div>
                  </div>

                  <div>
                    <p class="font-semibold text-surface-500 uppercase tracking-wider mb-2">
                      {{
                        data.ownership === "leased" ? "Lessor" : "Additional Interest / Lienholder"
                      }}
                    </p>
                    <div
                      v-if="data.lienholder_name"
                      class="rounded-lg border border-surface-200 bg-white px-4 py-3 flex flex-col gap-0.5"
                    >
                      <p class="font-semibold text-surface-900 m-0">{{ data.lienholder_name }}</p>
                      <p v-if="data.lienholder_address" class="text-surface-700 m-0">
                        {{ data.lienholder_address }}
                      </p>
                      <p
                        v-if="
                          data.lienholder_city || data.lienholder_province || data.lienholder_postal
                        "
                        class="text-surface-700 m-0"
                      >
                        {{
                          [data.lienholder_city, data.lienholder_province, data.lienholder_postal]
                            .filter(Boolean)
                            .join(", ")
                        }}
                      </p>
                    </div>
                    <div
                      v-else
                      class="rounded-lg border border-dashed border-surface-200 px-4 py-3"
                    >
                      <span class="text-surface-300 italic">None</span>
                    </div>
                  </div>
                </div>
              </div>
            </template>
          </DataTable>
        </TabPanel>

        <!-- Legacy coverage summary for unlocked non-quote states. -->
        <TabPanel v-if="!locked && policy.policy_status !== 'quote'" value="coverages" class="pt-4">
          <div v-if="!policy.vehicles?.length" class="text-center py-10 text-surface-400 text-sm">
            No vehicles on this policy.
          </div>
          <div v-else class="flex flex-col gap-6">
            <div
              v-for="v in policy.vehicles"
              :key="v.vehicle_uuid"
              class="rounded-lg border border-surface-200 overflow-hidden"
            >
              <div class="px-4 py-2 bg-surface-100 text-sm font-semibold text-surface-900">
                {{ v.year }} {{ v.make }} {{ v.model }}
                <span class="text-surface-400 font-normal">· {{ v.vin ?? "—" }}</span>
              </div>
              <div class="p-4 grid gap-6 xl:grid-cols-2">
                <div>
                  <p class="font-semibold text-surface-500 uppercase tracking-wider mb-2">
                    Coverages
                  </p>
                  <div
                    class="divide-y divide-surface-100 rounded-lg border border-surface-200 overflow-hidden"
                  >
                    <div class="flex items-center justify-between px-4 py-2 bg-white">
                      <span class="text-surface-700">Third-Party Liability</span>
                      <span
                        v-if="coverageFor(v, 'tpl')?.limit_amount"
                        class="font-semibold text-surface-900"
                        >{{ fmtCurrency(coverageFor(v, "tpl")!.limit_amount!) }} limit</span
                      >
                      <span v-else class="text-surface-300 italic">Not set</span>
                    </div>
                    <div class="flex items-center justify-between px-4 py-2 bg-white">
                      <span class="text-surface-700">DCPD</span>
                      <span v-if="!isIncluded(v, 'dcpd')" class="text-red-500 font-semibold italic"
                        >Declined</span
                      >
                      <span
                        v-else-if="coverageFor(v, 'dcpd')?.deductible != null"
                        class="font-semibold text-surface-900"
                        >{{ fmtCurrency(coverageFor(v, "dcpd")!.deductible!) }} deductible</span
                      >
                      <span v-else class="text-surface-300 italic">Not set</span>
                    </div>
                    <div
                      v-if="isIncluded(v, 'all_perils') || isIncluded(v, 'collision')"
                      class="flex items-center justify-between px-4 py-2 bg-white"
                    >
                      <span class="text-surface-700">{{
                        isIncluded(v, "all_perils") ? "All Perils" : "Collision"
                      }}</span>
                      <span class="font-semibold text-surface-900"
                        >{{
                          fmtCurrency(
                            (coverageFor(v, "all_perils") ?? coverageFor(v, "collision"))
                              ?.deductible ?? 0,
                          )
                        }}
                        deductible</span
                      >
                    </div>
                    <div v-else class="flex items-center justify-between px-4 py-2 bg-white">
                      <span class="text-surface-700">Collision</span>
                      <span class="text-red-500 font-semibold italic">Declined</span>
                    </div>
                    <div
                      v-if="isIncluded(v, 'all_perils')"
                      class="flex items-center justify-between px-4 py-2 bg-white"
                    >
                      <span class="text-surface-700">Comprehensive</span>
                      <span class="text-emerald-600 font-semibold">Included with All Perils</span>
                    </div>
                    <template v-else>
                      <div
                        v-if="isIncluded(v, 'comprehensive') || isIncluded(v, 'specified_perils')"
                        class="flex items-center justify-between px-4 py-2 bg-white"
                      >
                        <span class="text-surface-700">{{
                          isIncluded(v, "comprehensive") ? "Comprehensive" : "Specified Perils"
                        }}</span>
                        <span class="font-semibold text-surface-900"
                          >{{
                            fmtCurrency(
                              (
                                coverageFor(v, "comprehensive") ??
                                coverageFor(v, "specified_perils")
                              )?.deductible ?? 0,
                            )
                          }}
                          deductible</span
                        >
                      </div>
                      <div v-else class="flex items-center justify-between px-4 py-2 bg-white">
                        <span class="text-surface-700">Comprehensive / Specified</span>
                        <span class="text-red-500 font-semibold italic">Declined</span>
                      </div>
                    </template>
                  </div>
                </div>

                <div class="flex flex-col gap-5">
                  <div>
                    <p class="font-semibold text-surface-400 uppercase tracking-wider mb-2">
                      Endorsements
                    </p>
                    <div
                      class="divide-y divide-surface-100 rounded-lg border border-surface-200 overflow-hidden"
                    >
                      <div
                        v-for="code in ENDORSEMENT_CODES"
                        :key="code"
                        class="flex items-center justify-between px-4 py-2 bg-white"
                      >
                        <span class="text-surface-700">{{ COVERAGE_LABELS[code] ?? code }}</span>
                        <span v-if="isIncluded(v, code)" class="text-emerald-600 font-semibold">
                          Included<template
                            v-if="code === 'loss_of_use' && coverageFor(v, code)?.limit_amount"
                          >
                            · {{ fmtCurrency(coverageFor(v, code)!.limit_amount!) }}</template
                          ><template
                            v-if="code === 'opcf_43' && coverageFor(v, code)?.limit_amount"
                          >
                            · {{ coverageFor(v, code)!.limit_amount }} months</template
                          >
                        </span>
                        <span v-else class="text-surface-300 italic">Not included</span>
                      </div>
                    </div>
                  </div>

                  <div>
                    <p class="font-semibold text-surface-500 uppercase tracking-wider mb-2">
                      Accident Benefits
                      <span class="text-surface-400 font-normal normal-case tracking-normal ml-1"
                        >(Standard Medical/Rehab &amp; Attendant Care always applies)</span
                      >
                    </p>
                    <div
                      v-if="
                        accidentBenefitLines(
                          coverageFor(v, 'accident_benefits') ?? {
                            coverage_code: 'accident_benefits',
                            limit_amount: null,
                            deductible: null,
                            is_waived: false,
                            endorsements: [],
                          },
                        ).length
                      "
                      class="divide-y divide-surface-100 rounded-lg border border-surface-200 overflow-hidden"
                    >
                      <div
                        v-for="line in accidentBenefitLines(coverageFor(v, 'accident_benefits')!)"
                        :key="line"
                        class="px-4 py-2 bg-white text-surface-700"
                      >
                        {{ line }}
                      </div>
                    </div>
                    <div
                      v-else
                      class="rounded-lg border border-dashed border-surface-200 px-4 py-3"
                    >
                      <span class="text-surface-300 italic"
                        >No optional accident benefits selected</span
                      >
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>

    <!-- Transaction History (from main policy) -->
    <Card>
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
          >Transaction History</span
        >
      </template>
      <template #content>
        <div v-if="eventsLoading" class="py-6 text-center text-surface-400 text-sm">Loading…</div>
        <div v-else-if="events.length === 0" class="py-6 text-center text-surface-400 text-sm">
          No transactions yet.
        </div>
        <DataTable v-else :value="events" size="small">
          <Column field="statement_month" header="Month" style="width: 110px">
            <template #body="{ data }"
              ><span class="text-sm text-surface-700">{{
                data.statement_month ?? "—"
              }}</span></template
            >
          </Column>
          <Column field="transaction_type" header="Type" style="width: 90px">
            <template #body="{ data }"
              ><span class="text-sm text-surface-700">{{ data.transaction_type }}</span></template
            >
          </Column>
          <Column field="premium" header="Premium" style="width: 130px">
            <template #body="{ data }">
              <span v-if="data.premium != null" class="text-sm font-semibold text-surface-900">{{
                fmtCurrency(data.premium)
              }}</span>
              <Tag v-else value="Premium pending" severity="warn" class="text-xs" />
            </template>
          </Column>
          <Column field="actual_commission" header="Commission" style="width: 130px">
            <template #body="{ data }">
              <span
                v-if="data.actual_commission != null"
                class="text-sm font-semibold text-primary"
                >{{ fmtCurrency(data.actual_commission) }}</span
              >
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>
          <Column field="transaction_date" header="Date" style="width: 110px">
            <template #body="{ data }"
              ><span class="text-sm text-surface-500">{{
                data.transaction_date ?? "—"
              }}</span></template
            >
          </Column>
          <Column header="" style="width: 80px">
            <template #body="{ data }">
              <div v-if="boundChangeLogByEventId.has(data.id)" class="flex gap-1 justify-end">
                <Button
                  v-if="boundChangeLogByEventId.get(data.id)!.change_document_id"
                  icon="pi pi-file-pdf"
                  severity="secondary"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'View change letter'"
                  @click="openDocument(boundChangeLogByEventId.get(data.id)!.change_document_id!)"
                />
                <Button
                  icon="pi pi-refresh"
                  severity="secondary"
                  text
                  rounded
                  size="small"
                  :loading="regeneratingLetter === boundChangeLogByEventId.get(data.id)!.id"
                  v-tooltip.top="
                    boundChangeLogByEventId.get(data.id)!.change_document_id
                      ? 'Regenerate change letter'
                      : 'Generate change letter'
                  "
                  @click="regenerateLetter(boundChangeLogByEventId.get(data.id)!)"
                />
              </div>
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>

    <!-- Pending Drafts -->
    <Card v-if="pendingChanges.length" class="mt-4">
      <template #title>
        <span
          class="text-sm font-semibold text-surface-500 uppercase tracking-wider flex items-center gap-2"
        >
          <i class="pi pi-clock text-orange-500" />
          Pending Changes
          <span class="text-xs text-surface-400 font-normal ml-1"
            >{{ pendingChanges.length }} unbound</span
          >
        </span>
      </template>
      <template #content>
        <DataTable :value="pendingChanges" size="small">
          <Column field="effective_date" header="Effective" style="width: 120px">
            <template #body="{ data }"
              ><span class="text-sm text-surface-700">{{ data.effective_date }}</span></template
            >
          </Column>
          <Column header="Changes">
            <template #body="{ data }">
              <div class="flex flex-wrap gap-1">
                <Tag
                  v-for="t in data.change_types ?? []"
                  :key="t"
                  :value="t.replace(/_/g, ' ')"
                  severity="warn"
                  class="text-xs"
                />
                <span v-if="!data.change_types?.length" class="text-sm text-surface-400">—</span>
              </div>
            </template>
          </Column>
          <Column header="Notes" class="min-w-40">
            <template #body="{ data }"
              ><span class="text-sm text-surface-500">{{ data.notes ?? "—" }}</span></template
            >
          </Column>
          <Column field="created_at" header="Saved" style="width: 160px">
            <template #body="{ data }"
              ><span class="text-sm text-surface-500">{{
                fmtDateTime(data.created_at)
              }}</span></template
            >
          </Column>
          <Column style="width: 290px">
            <template #body="{ data }">
              <div class="flex gap-2 justify-end flex-wrap">
                <Button
                  label="Continue Editing"
                  icon="pi pi-pencil"
                  severity="secondary"
                  size="small"
                  outlined
                  @click="router.push(`/auto-policies/${policy!.id}/change?editLogId=${data.id}`)"
                />
                <Button label="Bind" icon="pi pi-check" size="small" @click="openBindDraft(data)" />
                <Button
                  v-if="data.change_document_id"
                  icon="pi pi-file-pdf"
                  severity="secondary"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'View change letter'"
                  @click="openDocument(data.change_document_id)"
                />
                <Button
                  icon="pi pi-refresh"
                  severity="secondary"
                  text
                  rounded
                  size="small"
                  :loading="regeneratingLetter === data.id"
                  v-tooltip.top="
                    data.change_document_id ? 'Regenerate change letter' : 'Generate change letter'
                  "
                  @click="regenerateLetter(data)"
                />
                <Button
                  icon="pi pi-trash"
                  severity="danger"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="
                    canDiscard(data) ? 'Discard draft' : 'Undo newer changes on this policy first'
                  "
                  :disabled="!canDiscard(data)"
                  :loading="deletingDraft === data.id"
                  @click="discardDraft(data)"
                />
              </div>
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>
  </div>

  <!-- Bind draft dialog -->
  <Dialog
    v-model:visible="showBindDialog"
    header="Bind Change"
    :style="{ width: '480px' }"
    modal
    @hide="resetBindDraft"
  >
    <div class="space-y-4 pt-1">
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Effective Date *</label
        >
        <DatePicker
          v-model="draftBindEffective"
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
            v-model="draftBindPremium"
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
            v-model="draftBindMonth"
            view="month"
            date-format="yy-mm"
            placeholder="YYYY-MM"
            class="w-full"
          />
        </div>
      </div>

      <p v-if="draftBindPremium == null" class="text-sm text-surface-500 m-0">
        Premium pending — the change will be bound now; confirm the amount later by editing the
        transaction once the insurer statement arrives.
      </p>

      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
        <InputText
          v-model="draftBindNotes"
          placeholder="e.g. added vehicle, conf. #8821"
          class="w-full"
        />
      </div>
    </div>
    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="showBindDialog = false" />
      <Button
        label="Bind"
        icon="pi pi-check"
        :loading="binding"
        :disabled="!draftBindEffective"
        @click="bindDraft"
      />
    </template>
  </Dialog>

  <!-- Issue Quote dialog (only shown for policy_status='quote') -->
  <Dialog
    v-model:visible="showIssueDialog"
    header="Issue Policy"
    :style="{ width: '520px' }"
    modal
    @hide="resetIssueDraft"
  >
    <div class="space-y-4 pt-1">
      <div class="flex gap-4">
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Insurer *</label
          >
          <Select
            v-model="issueInsurerId"
            :options="issueInsurers"
            option-label="name"
            option-value="id"
            placeholder="Select insurer"
            class="w-full"
          />
        </div>
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Line of Business *</label
          >
          <Select
            v-model="issueLobId"
            :options="issueLobs"
            option-label="name"
            option-value="id"
            placeholder="Select LOB"
            class="w-full"
          />
        </div>
      </div>

      <div class="flex gap-4">
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Effective Date</label
          >
          <DatePicker
            v-model="issueEffective"
            date-format="yy-mm-dd"
            placeholder="YYYY-MM-DD"
            class="w-full"
          />
        </div>
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Expiry Date</label
          >
          <DatePicker
            v-model="issueExpiry"
            date-format="yy-mm-dd"
            placeholder="YYYY-MM-DD"
            class="w-full"
          />
        </div>
      </div>

      <div class="flex gap-4">
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Annual Premium</label
          >
          <InputNumber
            v-model="issuePremium"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min-fraction-digits="2"
            class="w-full"
          />
        </div>
      </div>

      <div class="flex gap-4">
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Transaction Date</label
          >
          <DatePicker
            v-model="issueTxnDate"
            date-format="yy-mm-dd"
            placeholder="YYYY-MM-DD"
            class="w-full"
          />
        </div>
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Statement Month</label
          >
          <DatePicker
            v-model="issueStmtMonth"
            view="month"
            date-format="yy-mm"
            placeholder="YYYY-MM"
            class="w-full"
          />
        </div>
      </div>

      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
        <InputText v-model="issueNotes" placeholder="Optional notes" class="w-full" />
      </div>
    </div>
    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="showIssueDialog = false" />
      <Button
        label="Issue Policy"
        icon="pi pi-check"
        :loading="issuing"
        :disabled="!issueInsurerId || !issueLobId"
        @click="issueQuote"
      />
    </template>
  </Dialog>

  <GenerateDocumentDialog
    v-if="mainPolicy && policy?.client_customer_code"
    v-model="showGenerateDialog"
    :client-code="policy.client_customer_code"
    :policies="[mainPolicy]"
    :preselected-policy-id="mainPolicy.id"
  />
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onActivated } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Button from "primevue/button";
import Card from "primevue/card";
import Tag from "primevue/tag";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import ProgressSpinner from "primevue/progressspinner";
import Dialog from "primevue/dialog";
import DatePicker from "primevue/datepicker";
import Select from "primevue/select";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import {
  autoApi,
  COVERAGE_META,
  defaultAccidentBenefits,
  formatAccidentBenefits,
  type AutoPolicy,
  type AutoVehicle,
  type AutoVehicleCoverage,
  type AutoChangeLog,
  type BindQuotePayload,
} from "@/services/autoPolicyApi";
import { policiesApi, type PolicyEvent, type Policy } from "@/services/policiesApi";
import { insuranceCompaniesApi } from "@/services/insuranceCompaniesApi";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import { api } from "@/services/api";
import { fmtDateTime } from "@/utils/datetime";
import GenerateDocumentDialog from "@/components/documents/GenerateDocumentDialog.vue";
import PolicyInformationPanel from "@/components/policies/PolicyInformationPanel.vue";

const route = useRoute();
const router = useRouter();
const toast = useToast();
const confirm = useConfirm();

const policyId = Number(route.params.id);

const policy = ref<AutoPolicy | null>(null);
function assignmentVehicleLabel(key: string) {
  const vehicle = policy.value?.vehicles?.find((row) => row.vehicle_uuid === key);
  return vehicle ? `${vehicle.year} ${vehicle.make} ${vehicle.model}` : `Recorded vehicle ${key}`;
}
const mainPolicy = ref<Policy | null>(null);
const account = ref<Account | null>(null);
const members = ref<AccountMember[]>([]);
const loading = ref(true);
const eventsLoading = ref(true);
const events = ref<PolicyEvent[]>([]);
const changeLogs = ref<AutoChangeLog[]>([]);
const expandedVehicles = ref<Record<string, boolean>>({});
const expandedDrivers = ref<Record<string, boolean>>({});
const showGenerateDialog = ref(false);
const activeTab = ref("policy-information");

// ── Bind-draft dialog state ────────────────────────────────────────────────
const showBindDialog = ref(false);
const binding = ref(false);
const bindingLog = ref<AutoChangeLog | null>(null);
const draftBindEffective = ref<Date | null>(null);
const draftBindPremium = ref<number | null>(null);
const draftBindMonth = ref<Date | null>(null);
const draftBindNotes = ref("");
const deletingDraft = ref<number | null>(null);
const regeneratingLetter = ref<number | null>(null);

// ── Issue-quote dialog state ──────────────────────────────────────────────────
const showIssueDialog = ref(false);
const issuing = ref(false);
const reverting = ref(false);
const issueInsurerId = ref<number | null>(null);
const issueLobId = ref<number | null>(null);
const issueEffective = ref<Date | null>(null);
const issueExpiry = ref<Date | null>(null);
const issuePremium = ref<number | null>(null);
const issueTxnDate = ref<Date | null>(null);
const issueStmtMonth = ref<Date | null>(null);
const issueNotes = ref("");

interface LookupItem {
  id: number;
  name: string;
}
const issueInsurers = ref<LookupItem[]>([]);
const issueLobs = ref<LookupItem[]>([]);

const pendingChanges = computed(() =>
  changeLogs.value.filter((l) => l.linked_policy_event_id == null),
);

// Only the single most recent change log (by id, across ALL logs — bound or not) can be
// undone/discarded — mirrors the backend guard in AutoPolicyStateService.is_latest_change_log.
const latestChangeLogId = computed(() =>
  changeLogs.value.length ? Math.max(...changeLogs.value.map((l) => l.id)) : null,
);
function canDiscard(log: AutoChangeLog) {
  return log.id === latestChangeLogId.value;
}

// event_id → bound change log (for reprint buttons in Transaction History)
const boundChangeLogByEventId = computed(() => {
  const map = new Map<number, AutoChangeLog>();
  for (const l of changeLogs.value) {
    if (l.linked_policy_event_id != null) map.set(l.linked_policy_event_id, l);
  }
  return map;
});

// Single source of truth for coverage labels/order is COVERAGE_META (autoPolicyApi.ts) — avoid a
// second hand-maintained copy drifting out of sync with it.
const COVERAGE_LABELS: Record<string, string> = Object.fromEntries([
  ...COVERAGE_META.map((m) => [m.code, m.label]),
  ["opcf48", "OPCF 48 - Offset Tort Deductibles"],
]);

const premiumDisplay = computed(() => {
  const p = mainPolicy.value?.latest_premium ?? mainPolicy.value?.premium ?? policy.value?.premium;
  return p != null ? fmtCurrency(Number(p)) : "—";
});

// Issued policies lock Policy Information fields and merge Coverages into the Vehicles tab.
const locked = computed(() => !!mainPolicy.value?.issued_at);

function statusSeverity(s: string) {
  if (s === "active") return "success";
  if (s === "cancelled") return "danger";
  if (s === "quote") return "warn";
  return "secondary";
}

function accidentBenefitLines(coverage: AutoVehicleCoverage): string[] {
  let opts = defaultAccidentBenefits();
  if (coverage.notes) {
    try {
      opts = { ...opts, ...JSON.parse(coverage.notes) };
    } catch {
      /* fall back to defaults */
    }
  }
  return formatAccidentBenefits(opts);
}

function coverageFor(vehicle: AutoVehicle, code: string): AutoVehicleCoverage | undefined {
  return (vehicle.coverages ?? []).find((c) => c.coverage_code === code);
}

function isIncluded(vehicle: AutoVehicle, code: string): boolean {
  const c = coverageFor(vehicle, code);
  return !!c && !c.is_waived;
}

// Endorsement display order for the read-only vehicle summary (mirrors the legacy
// AutoCoveragePage layout brokers are used to).
const ENDORSEMENT_CODES = [
  "opcf_5a",
  "loss_of_use",
  "opcf_23a",
  "opcf_43",
  "opcf_44",
  "opcf27",
  "opcf_28a",
  "accident_forgiveness",
  "conviction_protection",
  "opcf48",
];

function fmtCurrency(n: number) {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    maximumFractionDigits: 0,
  }).format(n);
}

function toIso(d: Date) {
  return d.toISOString().slice(0, 10);
}

function openBindDraft(log: AutoChangeLog) {
  bindingLog.value = log;
  draftBindEffective.value = log.effective_date ? new Date(log.effective_date + "T00:00:00") : null;
  draftBindNotes.value = log.notes ?? "";
  draftBindPremium.value = null;
  draftBindMonth.value = null;
  showBindDialog.value = true;
}

function resetBindDraft() {
  bindingLog.value = null;
  draftBindEffective.value = null;
  draftBindPremium.value = null;
  draftBindMonth.value = null;
  draftBindNotes.value = "";
}

async function bindDraft() {
  if (!draftBindEffective.value || !bindingLog.value) return;
  const linkedId = mainPolicy.value?.id ?? policy.value?.linked_policy_id;
  binding.value = true;
  try {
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
      const statementMonth = draftBindMonth.value
        ? toIso(draftBindMonth.value).slice(0, 7)
        : toIso(draftBindEffective.value).slice(0, 7);
      const result = await policiesApi.action(linkedId, {
        action: "policy_change",
        version: policyVersion,
        start_date: toIso(draftBindEffective.value),
        transaction_date: toIso(draftBindEffective.value),
        premium: draftBindPremium.value,
        statement_month: statementMonth,
        notes: draftBindNotes.value || undefined,
      });
      if (result.event?.id) {
        await autoApi.patchChangeFinancials(policy.value!.id, bindingLog.value.id, {
          linked_policy_event_id: result.event.id,
        });
      }
    }
    showBindDialog.value = false;
    toast.add({
      severity: "success",
      summary: draftBindPremium.value == null ? "Change bound — premium pending" : "Change bound",
      life: 3000,
    });
    // refresh lists
    changeLogs.value = await autoApi.listChanges(policy.value!.id);
    if (linkedId)
      events.value = await policiesApi.listEvents({ policy_id: linkedId, per_page: 50 });
  } catch (err: unknown) {
    console.error("[AutoPolicyDetailPage] bindDraft failed", err);
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Failed to bind.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    binding.value = false;
  }
}

function openDocument(documentId: number) {
  window.open(`/api/documents/${documentId}/download`, "_blank");
}

async function regenerateLetter(log: AutoChangeLog) {
  if (!policy.value) return;
  regeneratingLetter.value = log.id;
  try {
    const result = await autoApi.regenerateLetter(policy.value.id, log.id);
    const idx = changeLogs.value.findIndex((l) => l.id === log.id);
    if (idx !== -1) {
      changeLogs.value[idx] = {
        ...changeLogs.value[idx],
        change_document_id: result.change_document_id,
      };
    }
    toast.add({ severity: "success", summary: "Change letter generated", life: 3000 });
  } catch (err: unknown) {
    console.error("[AutoPolicyDetailPage] regenerateLetter failed", err);
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Letter generation failed.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    regeneratingLetter.value = null;
  }
}

function discardDraft(log: AutoChangeLog) {
  if (!canDiscard(log)) {
    toast.add({ severity: "warn", summary: "Undo newer changes on this policy first", life: 4000 });
    return;
  }
  confirm.require({
    message: `Discard the draft change from ${log.effective_date}? This will restore the policy to its previous state.`,
    header: "Discard Draft",
    icon: "pi pi-exclamation-triangle",
    rejectProps: { label: "Cancel", severity: "secondary", outlined: true },
    acceptProps: { label: "Discard", severity: "danger" },
    accept: async () => {
      deletingDraft.value = log.id;
      try {
        await autoApi.deleteChange(policy.value!.id, log.id);
        changeLogs.value = await autoApi.listChanges(policy.value!.id);
        toast.add({ severity: "success", summary: "Draft discarded", life: 3000 });
      } catch (err: unknown) {
        const msg =
          (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
          "Failed to discard.";
        toast.add({ severity: "error", summary: msg, life: 5000 });
      } finally {
        deletingDraft.value = null;
      }
    },
  });
}

function resetIssueDraft() {
  issueInsurerId.value = null;
  issueLobId.value = null;
  issueEffective.value = null;
  issueExpiry.value = null;
  issuePremium.value = null;
  issueTxnDate.value = null;
  issueStmtMonth.value = null;
  issueNotes.value = "";
}

async function issueQuote() {
  if (!policy.value || !issueInsurerId.value || !issueLobId.value) return;
  const version = policy.value.linked_policy_id ? mainPolicy.value?.version : policy.value.version;
  if (version == null) {
    toast.add({
      severity: "error",
      summary: "Reload the policy before issuing it.",
      life: 5000,
    });
    return;
  }
  issuing.value = true;
  try {
    const payload: BindQuotePayload = {
      version,
      insurance_company_id: issueInsurerId.value,
      line_of_business_id: issueLobId.value,
      premium: issuePremium.value ?? undefined,
      start_date: issueEffective.value ? toIso(issueEffective.value) : policy.value.start_date,
      expiry_date: issueExpiry.value
        ? toIso(issueExpiry.value)
        : (policy.value.expiry_date ?? undefined),
      transaction_date: issueTxnDate.value ? toIso(issueTxnDate.value) : undefined,
      statement_month: issueStmtMonth.value ? toIso(issueStmtMonth.value).slice(0, 7) : undefined,
      notes: issueNotes.value || undefined,
    };
    const updated = await autoApi.bindQuote(policy.value.id, payload);
    policy.value = updated;
    // reload main policy record now that it exists
    if (updated.linked_policy_id) {
      try {
        mainPolicy.value = await policiesApi.get(updated.linked_policy_id);
      } catch {
        /**/
      }
      try {
        events.value = await policiesApi.listEvents({
          policy_id: updated.linked_policy_id,
          per_page: 50,
        });
      } catch {
        /**/
      }
    }
    showIssueDialog.value = false;
    toast.add({ severity: "success", summary: "Policy issued successfully", life: 3000 });
  } catch (err: unknown) {
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Failed to issue policy.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    issuing.value = false;
  }
}

function confirmRevertToQuote() {
  const linkedId = mainPolicy.value?.id ?? policy.value?.linked_policy_id;
  if (!linkedId) return;
  confirm.require({
    header: "Revert to Quote?",
    message:
      "This un-issues the policy and clears its commission calculation and billing ledger entries. " +
      "The quote data (vehicles, drivers, coverages) is kept. This cannot be undone if the transaction " +
      "has already been reconciled against a statement.",
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Revert to Quote",
    acceptProps: { severity: "danger" },
    rejectProps: { severity: "secondary", outlined: true },
    accept: async () => {
      reverting.value = true;
      try {
        const policyVersion = mainPolicy.value?.version;
        if (policyVersion == null) throw new Error("Policy version unavailable.");
        await policiesApi.revertToQuote(linkedId, policyVersion);
        mainPolicy.value = await policiesApi.get(linkedId);
        policy.value = await autoApi.getPolicy(policyId);
        events.value = await policiesApi.listEvents({ policy_id: linkedId, per_page: 50 });
        toast.add({ severity: "success", summary: "Policy reverted to quote", life: 3000 });
      } catch (err: unknown) {
        const msg =
          (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
          "Failed to revert to quote.";
        toast.add({ severity: "error", summary: msg, life: 5000 });
      } finally {
        reverting.value = false;
      }
    },
  });
}

onMounted(async () => {
  // Load lookup lists needed by the Issue Quote dialog
  try {
    const [ins, lobRes] = await Promise.all([
      insuranceCompaniesApi.list(),
      api.get("/policy-types"),
    ]);
    issueInsurers.value = ins;
    issueLobs.value = lobRes.data.data ?? lobRes.data;
  } catch {
    /* non-fatal */
  }

  await loadPolicyData();
});

// The main layout's <router-view> wraps pages in <keep-alive>, so navigating back
// here from the Change/Assets pages reactivates the cached instance instead of
// remounting it — refetch so bound/saved changes made elsewhere are reflected.
onActivated(() => {
  loadPolicyData();
});

async function loadPolicyData() {
  try {
    policy.value = await autoApi.getPolicy(policyId);
  } catch {
    toast.add({ severity: "error", summary: "Policy not found", life: 3000 });
    return;
  } finally {
    loading.value = false;
  }

  // Pre-fill issue dialog with existing AutoPolicy values
  if (policy.value) {
    issueInsurerId.value = policy.value.insurance_company_id ?? null;
    issuePremium.value = policy.value.premium ?? null;
    if (policy.value.start_date) issueEffective.value = new Date(policy.value.start_date);
    if (policy.value.expiry_date) issueExpiry.value = new Date(policy.value.expiry_date);
  }

  // Load main Policy for financial data, insureds, transactions
  const linkedId = policy.value?.linked_policy_id;
  if (linkedId) {
    try {
      mainPolicy.value = await policiesApi.get(linkedId);
    } catch {
      /* non-fatal — show AutoPolicy data instead */
    }

    try {
      events.value = await policiesApi.listEvents({ policy_id: linkedId, per_page: 50 });
    } catch {
      /* non-fatal */
    } finally {
      eventsLoading.value = false;
    }
  } else {
    eventsLoading.value = false;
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

  try {
    changeLogs.value = await autoApi.listChanges(policyId);
  } catch {
    /* non-fatal */
  }
}
</script>

<style scoped>
.driver-read-columns {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 1.5rem;
}
.driver-read-details .grid {
  grid-template-columns: minmax(0, 1fr);
}
.driver-read-details .grid > div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 1rem;
  padding-block: 0.4rem;
  border-bottom: 1px solid var(--p-surface-200);
  overflow-wrap: anywhere;
}
.driver-read-details .grid > div > br {
  display: none;
}
.driver-read-details .grid > div > :first-child {
  flex-shrink: 0;
}
.driver-read-history :deep(.p-datatable-table-container) {
  overflow-x: auto;
}
.driver-read-history :deep(.p-datatable-table) {
  min-width: 24rem;
}
@media (min-width: 1280px) {
  .driver-read-columns {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  }
}
</style>

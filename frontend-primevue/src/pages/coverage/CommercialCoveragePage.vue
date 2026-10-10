<template>
  <div class="space-y-4 p-3 sm:space-y-5 sm:p-4 md:p-5">
    <PageLoadState :loading="loading" :error="loadError" :on-retry="loadData">
      <template #loading>
        <div class="space-y-5">
          <div class="flex flex-wrap items-start justify-between gap-4">
            <div class="space-y-2">
              <Skeleton height="2rem" width="16rem" />
              <Skeleton height="1rem" width="20rem" />
            </div>
            <Skeleton height="2.75rem" width="8.5rem" />
          </div>
          <Skeleton height="5.5rem" />
          <Skeleton height="11rem" />
          <Skeleton height="20rem" />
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
              <h2 class="text-2xl font-bold text-surface-900 m-0">Commercial Coverage</h2>
              <p class="text-sm text-surface-500 m-0 mt-0.5">
                {{ policySubtitle }}
              </p>
            </div>
          </div>
          <div class="flex flex-col gap-2 sm:flex-row lg:shrink-0">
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
              class="-m-4 grid overflow-hidden rounded-lg divide-y divide-surface-200 sm:-m-5 md:grid-cols-3 md:divide-x md:divide-y-0"
            >
              <div class="flex flex-col gap-1 px-4 py-3 sm:px-5 sm:py-4">
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Policy
                </p>
                <p class="text-sm font-semibold text-surface-900 m-0">
                  {{ policy?.policy_number ?? "Not linked yet" }}
                </p>
              </div>
              <div class="flex flex-col gap-1 px-4 py-3 sm:px-5 sm:py-4">
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Insurer
                </p>
                <p class="text-sm font-semibold text-surface-900 m-0">
                  {{ policyInsurer }}
                </p>
              </div>
              <div class="flex flex-col gap-1 px-4 py-3 sm:px-5 sm:py-4">
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Term
                </p>
                <p class="text-sm font-semibold text-surface-900 m-0">
                  {{ policyTerm }}
                </p>
              </div>
            </div>
          </template>
        </Card>

        <!-- Form -->
        <div class="flex flex-col gap-6">
          <!-- Description of Operations -->
          <Card class="detail-card">
            <template #title>
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                >Description of Operations</span
              >
            </template>
            <template #content>
              <p class="max-w-[70ch] text-sm text-surface-500 m-0 mb-4">
                Capture the insured's core operations so the liability, property, and auto schedules
                below stay anchored to the actual risk.
              </p>
              <Textarea
                v-model="form.description_of_operations"
                class="w-full"
                rows="4"
                placeholder="Describe the operations covered under this policy..."
                autoResize
              />
            </template>
          </Card>

          <Tabs v-model:value="activeTab" class="coverage-tabs">
            <TabList>
              <Tab value="property"><i class="pi pi-building mr-2" />Property</Tab>
              <Tab value="location"><i class="pi pi-map-marker mr-2" />Location &amp; Premises</Tab>
              <Tab value="liability"><i class="pi pi-shield mr-2" />Liability</Tab>
              <Tab value="multi_peril"><i class="pi pi-th-large mr-2" />Multi-Peril</Tab>
              <Tab value="business_interruption"><i class="pi pi-chart-line mr-2" />Business Interruption</Tab>
              <Tab value="equipment_breakdown"><i class="pi pi-cog mr-2" />Equipment Breakdown</Tab>
              <Tab value="crime"><i class="pi pi-lock mr-2" />Crime</Tab>
              <Tab value="cyber"><i class="pi pi-desktop mr-2" />Cyber</Tab>
              <Tab value="legal"><i class="pi pi-book mr-2" />Legal</Tab>
              <Tab value="floaters"><i class="pi pi-box mr-2" />Floaters</Tab>
            </TabList>
            <TabPanels>
              <TabPanel value="liability" class="flex flex-col gap-6 pt-1 sm:pt-2">
          <!-- Liability Coverage -->
          <Card class="detail-card">
            <template #title>
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                >Liability Coverage</span
              >
            </template>
            <template #content>
              <!-- Claims Made / Occurrence toggle -->
              <div
                class="mb-4 flex flex-col gap-3 rounded-lg border border-surface-200 bg-surface-50 px-4 py-3 sm:flex-row sm:flex-wrap"
              >
                <div class="flex items-center gap-2">
                  <Checkbox
                    v-model="form.additional_coverages.checkboxes.chk_claims_made"
                    :binary="true"
                    inputId="chk_claims_made"
                    @change="onClaimsMadeChange"
                  />
                  <label for="chk_claims_made" class="text-sm text-surface-700 cursor-pointer"
                    >Claims Made</label
                  >
                </div>
                <div class="flex items-center gap-2">
                  <Checkbox
                    v-model="form.additional_coverages.checkboxes.chk_occurrence"
                    :binary="true"
                    inputId="chk_occurrence"
                    @change="onOccurrenceChange"
                  />
                  <label for="chk_occurrence" class="text-sm text-surface-700 cursor-pointer"
                    >Occurrence</label
                  >
                </div>
              </div>

              <!-- Coverage table: checkbox | coverage name | deductible | limit -->
              <div class="space-y-3 md:hidden">
                <div class="rounded-lg border border-surface-200 bg-surface-50 p-4">
                  <p class="text-sm font-semibold text-surface-900 m-0">General Aggregate</p>
                  <div class="mt-3 grid grid-cols-1 gap-3">
                    <div class="flex flex-col gap-1">
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                        >Deductible</label
                      >
                      <InputText
                        v-model="form.additional_coverages.deductibles.each_occurrence_deductible"
                        placeholder="e.g. $5,000"
                        class="w-full"
                        size="small"
                      />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                        >Limit / Amount</label
                      >
                      <InputText
                        v-model="form.liability_data.general_aggregate"
                        placeholder="e.g. $2,000,000"
                        class="w-full"
                        size="small"
                      />
                    </div>
                  </div>
                </div>

                <div class="rounded-lg border border-surface-200 bg-surface-50 p-4">
                  <p class="text-sm font-semibold text-surface-900 m-0">Each Occurrence</p>
                  <div class="mt-3 flex flex-col gap-1">
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                      >Limit / Amount</label
                    >
                    <InputText
                      v-model="form.liability_data.each_occurrence"
                      placeholder="e.g. $2,000,000"
                      class="w-full"
                      size="small"
                    />
                  </div>
                </div>

                <div class="rounded-lg border border-surface-200 bg-surface-50 p-4">
                  <div class="flex items-start gap-3">
                    <Checkbox
                      v-model="
                        form.additional_coverages.checkboxes
                          .chk_products_and_completed_operations_aggregate
                      "
                      :binary="true"
                    />
                    <div class="flex-1">
                      <p class="text-sm font-semibold text-surface-900 m-0">
                        Products &amp; Completed Operations Aggregate
                      </p>
                      <div class="mt-3 grid grid-cols-1 gap-3">
                        <div class="flex flex-col gap-1">
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                            >Deductible</label
                          >
                          <InputText
                            v-model="
                              form.additional_coverages.deductibles
                                .products_and_completed_operations_aggregate_deductible
                            "
                            placeholder="e.g. $5,000"
                            class="w-full"
                            size="small"
                          />
                        </div>
                        <div class="flex flex-col gap-1">
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                            >Limit / Amount</label
                          >
                          <InputText
                            v-model="
                              form.liability_data.products_and_completed_operations_aggregate
                            "
                            placeholder="e.g. $2,000,000"
                            class="w-full"
                            size="small"
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                <div class="rounded-lg border border-surface-200 bg-surface-50 p-4">
                  <div class="flex items-start gap-3">
                    <Checkbox
                      v-model="
                        form.additional_coverages.checkboxes
                          .chk_personal_and_advertising_injury_liability
                      "
                      :binary="true"
                    />
                    <div class="flex-1">
                      <p class="text-sm font-semibold text-surface-900 m-0">
                        Personal &amp; Advertising Injury Liability
                      </p>
                      <div class="mt-3 grid grid-cols-1 gap-3">
                        <div class="flex flex-col gap-1">
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                            >Deductible</label
                          >
                          <InputText
                            v-model="
                              form.additional_coverages.deductibles
                                .personal_and_advertising_injury_liability_deductible
                            "
                            placeholder="e.g. $5,000"
                            class="w-full"
                            size="small"
                          />
                        </div>
                        <div class="flex flex-col gap-1">
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                            >Limit / Amount</label
                          >
                          <InputText
                            v-model="form.liability_data.personal_and_advertising_injury_liability"
                            placeholder="e.g. $2,000,000"
                            class="w-full"
                            size="small"
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                <div class="rounded-lg border border-surface-200 bg-surface-50 p-4">
                  <div class="flex items-start gap-3">
                    <Checkbox
                      v-model="form.additional_coverages.checkboxes.chk_medical_payments"
                      :binary="true"
                    />
                    <div class="flex-1">
                      <p class="text-sm font-semibold text-surface-900 m-0">Medical Payments</p>
                      <div class="mt-3 flex flex-col gap-1">
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                          >Limit / Amount</label
                        >
                        <InputText
                          v-model="form.liability_data.medical_payments"
                          placeholder="e.g. $50,000"
                          class="w-full"
                          size="small"
                        />
                      </div>
                    </div>
                  </div>
                </div>

                <div class="rounded-lg border border-surface-200 bg-surface-50 p-4">
                  <div class="flex items-start gap-3">
                    <Checkbox
                      v-model="form.additional_coverages.checkboxes.chk_tenants_legal_liability"
                      :binary="true"
                    />
                    <div class="flex-1">
                      <p class="text-sm font-semibold text-surface-900 m-0">
                        Tenants Legal Liability
                      </p>
                      <div class="mt-3 grid grid-cols-1 gap-3">
                        <div class="flex flex-col gap-1">
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                            >Deductible</label
                          >
                          <InputText
                            v-model="
                              form.additional_coverages.deductibles
                                .tenants_legal_liability_deductible
                            "
                            placeholder="e.g. $1,000"
                            class="w-full"
                            size="small"
                          />
                        </div>
                        <div class="flex flex-col gap-1">
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                            >Limit / Amount</label
                          >
                          <InputText
                            v-model="form.liability_data.tenants_legal_liability"
                            placeholder="e.g. $1,000,000"
                            class="w-full"
                            size="small"
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                <div class="rounded-lg border border-surface-200 bg-surface-50 p-4">
                  <div class="flex items-start gap-3">
                    <Checkbox
                      v-model="form.additional_coverages.checkboxes.chk_non_owned_automobiles"
                      :binary="true"
                    />
                    <div class="flex-1">
                      <p class="text-sm font-semibold text-surface-900 m-0">
                        Non-Owned Automobiles
                      </p>
                      <div class="mt-3 grid grid-cols-1 gap-3">
                        <div class="flex flex-col gap-1">
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                            >Deductible</label
                          >
                          <InputText
                            v-model="
                              form.additional_coverages.deductibles.non_owned_automobiles_deductible
                            "
                            placeholder="e.g. $1,000"
                            class="w-full"
                            size="small"
                          />
                        </div>
                        <div class="flex flex-col gap-1">
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                            >Limit / Amount</label
                          >
                          <InputText
                            v-model="form.liability_data.non_owned_automobiles"
                            placeholder="e.g. $2,000,000"
                            class="w-full"
                            size="small"
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                <div class="rounded-lg border border-surface-200 bg-surface-50 p-4">
                  <div class="flex items-start gap-3">
                    <Checkbox
                      v-model="form.additional_coverages.checkboxes.chk_hired_automobiles"
                      :binary="true"
                    />
                    <div class="flex-1">
                      <p class="text-sm font-semibold text-surface-900 m-0">Hired Automobiles</p>
                      <div class="mt-3 grid grid-cols-1 gap-3">
                        <div class="flex flex-col gap-1">
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                            >Deductible</label
                          >
                          <InputText
                            v-model="
                              form.additional_coverages.deductibles.hired_automobiles_deductible
                            "
                            placeholder="e.g. $1,000"
                            class="w-full"
                            size="small"
                          />
                        </div>
                        <div class="flex flex-col gap-1">
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                            >Limit / Amount</label
                          >
                          <InputText
                            v-model="form.liability_data.hired_automobiles"
                            placeholder="e.g. $50,000"
                            class="w-full"
                            size="small"
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                <div class="rounded-lg border border-surface-200 bg-surface-50 p-4">
                  <div class="flex items-start gap-3">
                    <Checkbox
                      v-model="form.additional_coverages.checkboxes.chk_pollution_liability"
                      :binary="true"
                    />
                    <div class="flex-1">
                      <p class="text-sm font-semibold text-surface-900 m-0">
                        Pollution Liability Extension
                      </p>
                      <div class="mt-3 grid grid-cols-1 gap-3">
                        <div class="flex flex-col gap-1">
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                            >Deductible</label
                          >
                          <InputText
                            v-model="
                              form.additional_coverages.deductibles.pollution_liability_deductible
                            "
                            placeholder="e.g. $5,000"
                            class="w-full"
                            size="small"
                          />
                        </div>
                        <div class="flex flex-col gap-1">
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                            >Limit / Amount</label
                          >
                          <InputText
                            v-model="form.liability_data.pollution_liability"
                            placeholder="e.g. $1,000,000"
                            class="w-full"
                            size="small"
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div class="hidden overflow-x-auto md:block">
                <table class="coverage-table min-w-[44rem] w-full text-sm border-collapse">
                  <thead>
                    <tr class="border-b border-surface-200">
                      <th class="pb-2 w-8"></th>
                      <th
                        class="pb-2 text-left text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >
                        Coverage
                      </th>
                      <th
                        class="pb-2 pl-2 text-left text-xs font-semibold text-surface-500 uppercase tracking-wider w-44"
                      >
                        Deductible
                      </th>
                      <th
                        class="pb-2 pl-2 text-left text-xs font-semibold text-surface-500 uppercase tracking-wider w-44"
                      >
                        Limit / Amount
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    <!-- General Aggregate — no per-row checkbox -->
                    <tr class="border-b border-surface-100">
                      <td class="py-2"></td>
                      <td class="py-2 text-surface-700 font-semibold">General Aggregate</td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="form.additional_coverages.deductibles.each_occurrence_deductible"
                          placeholder="e.g. $5,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="form.liability_data.general_aggregate"
                          placeholder="e.g. $2,000,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                    </tr>
                    <!-- Each Occurrence -->
                    <tr class="border-b border-surface-100">
                      <td class="py-2"></td>
                      <td class="py-2 text-surface-700">Each Occurrence</td>
                      <td class="py-2 pl-2 text-surface-300 text-sm">—</td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="form.liability_data.each_occurrence"
                          placeholder="e.g. $2,000,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                    </tr>
                    <!-- Products & Completed Operations Aggregate -->
                    <tr class="border-b border-surface-100">
                      <td class="py-2 text-center">
                        <Checkbox
                          v-model="
                            form.additional_coverages.checkboxes
                              .chk_products_and_completed_operations_aggregate
                          "
                          :binary="true"
                        />
                      </td>
                      <td class="py-2 text-surface-700">
                        Products & Completed Operations Aggregate
                      </td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="
                            form.additional_coverages.deductibles
                              .products_and_completed_operations_aggregate_deductible
                          "
                          placeholder="e.g. $5,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="form.liability_data.products_and_completed_operations_aggregate"
                          placeholder="e.g. $2,000,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                    </tr>
                    <!-- Personal & Advertising Injury Liability -->
                    <tr class="border-b border-surface-100">
                      <td class="py-2 text-center">
                        <Checkbox
                          v-model="
                            form.additional_coverages.checkboxes
                              .chk_personal_and_advertising_injury_liability
                          "
                          :binary="true"
                        />
                      </td>
                      <td class="py-2 text-surface-700">Personal & Advertising Injury Liability</td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="
                            form.additional_coverages.deductibles
                              .personal_and_advertising_injury_liability_deductible
                          "
                          placeholder="e.g. $5,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="form.liability_data.personal_and_advertising_injury_liability"
                          placeholder="e.g. $2,000,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                    </tr>
                    <!-- Medical Payments — no deductible -->
                    <tr class="border-b border-surface-100">
                      <td class="py-2 text-center">
                        <Checkbox
                          v-model="form.additional_coverages.checkboxes.chk_medical_payments"
                          :binary="true"
                        />
                      </td>
                      <td class="py-2 text-surface-700">Medical Payments</td>
                      <td class="py-2 pl-2 text-surface-300 text-sm">—</td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="form.liability_data.medical_payments"
                          placeholder="e.g. $50,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                    </tr>
                    <!-- Tenants Legal Liability -->
                    <tr class="border-b border-surface-100">
                      <td class="py-2 text-center">
                        <Checkbox
                          v-model="form.additional_coverages.checkboxes.chk_tenants_legal_liability"
                          :binary="true"
                        />
                      </td>
                      <td class="py-2 text-surface-700">Tenants Legal Liability</td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="
                            form.additional_coverages.deductibles.tenants_legal_liability_deductible
                          "
                          placeholder="e.g. $1,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="form.liability_data.tenants_legal_liability"
                          placeholder="e.g. $1,000,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                    </tr>
                    <!-- Non-Owned Automobiles -->
                    <tr class="border-b border-surface-100">
                      <td class="py-2 text-center">
                        <Checkbox
                          v-model="form.additional_coverages.checkboxes.chk_non_owned_automobiles"
                          :binary="true"
                        />
                      </td>
                      <td class="py-2 text-surface-700">Non-Owned Automobiles</td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="
                            form.additional_coverages.deductibles.non_owned_automobiles_deductible
                          "
                          placeholder="e.g. $1,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="form.liability_data.non_owned_automobiles"
                          placeholder="e.g. $2,000,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                    </tr>
                    <!-- Hired Automobiles -->
                    <tr class="border-b border-surface-100">
                      <td class="py-2 text-center">
                        <Checkbox
                          v-model="form.additional_coverages.checkboxes.chk_hired_automobiles"
                          :binary="true"
                        />
                      </td>
                      <td class="py-2 text-surface-700">Hired Automobiles</td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="
                            form.additional_coverages.deductibles.hired_automobiles_deductible
                          "
                          placeholder="e.g. $1,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="form.liability_data.hired_automobiles"
                          placeholder="e.g. $50,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                    </tr>
                    <!-- Pollution Liability Extension -->
                    <tr>
                      <td class="py-2 text-center">
                        <Checkbox
                          v-model="form.additional_coverages.checkboxes.chk_pollution_liability"
                          :binary="true"
                        />
                      </td>
                      <td class="py-2 text-surface-700">Pollution Liability Extension</td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="
                            form.additional_coverages.deductibles.pollution_liability_deductible
                          "
                          placeholder="e.g. $5,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="form.liability_data.pollution_liability"
                          placeholder="e.g. $1,000,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <!-- Liability Checkboxes -->
              <div
                class="mt-4 grid gap-3 border-t border-surface-100 pt-4 md:grid-cols-2 xl:grid-cols-3"
              >
                <div class="flex items-center gap-2">
                  <Checkbox
                    v-model="form.additional_coverages.checkboxes.chk_employers_liability"
                    :binary="true"
                    inputId="chk_emp_liability"
                  />
                  <label for="chk_emp_liability" class="text-sm text-surface-700 cursor-pointer"
                    >Employers' Liability</label
                  >
                </div>
                <div class="flex items-center gap-2">
                  <Checkbox
                    v-model="form.additional_coverages.checkboxes.chk_cross_liability"
                    :binary="true"
                    inputId="chk_cross"
                  />
                  <label for="chk_cross" class="text-sm text-surface-700 cursor-pointer"
                    >Cross Liability</label
                  >
                </div>
                <div class="flex items-center gap-2">
                  <Checkbox
                    v-model="form.additional_coverages.checkboxes.chk_waiver_of_subrogation"
                    :binary="true"
                    inputId="chk_waiver"
                  />
                  <label for="chk_waiver" class="text-sm text-surface-700 cursor-pointer"
                    >Waiver of Subrogation</label
                  >
                </div>
              </div>
            </template>
          </Card>

          <!-- Additional Coverage Options -->
          <Card class="detail-card">
            <template #title>
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                >Additional Coverage Options</span
              >
            </template>
            <template #content>
              <div class="grid gap-3 md:grid-cols-2">
                <div class="flex items-center gap-2">
                  <Checkbox
                    v-model="
                      form.additional_coverages.checkboxes.chk_productions_and_completed_operations
                    "
                    :binary="true"
                    inputId="chk_pco"
                  />
                  <label for="chk_pco" class="text-sm text-surface-700 cursor-pointer"
                    >Productions & Completed Operations</label
                  >
                </div>
                <div class="flex items-center gap-2">
                  <Checkbox
                    v-model="form.additional_coverages.checkboxes.chk_excess_liability"
                    :binary="true"
                    inputId="chk_excess"
                  />
                  <label for="chk_excess" class="text-sm text-surface-700 cursor-pointer"
                    >Excess Liability</label
                  >
                </div>
              </div>

              <!-- Excess Liability Details -->
              <div
                v-if="form.additional_coverages.checkboxes.chk_excess_liability"
                class="mt-4 rounded-lg border border-surface-200 bg-surface-50 p-4"
              >
                <h4 class="text-sm font-semibold text-surface-900 mb-3">
                  Excess Liability Details
                </h4>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Amount</label
                    >
                    <InputText
                      v-model="form.additional_coverages.excess_liability!.amount"
                      placeholder="e.g. $3,000,000"
                      class="w-full"
                    />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Policy Number</label
                    >
                    <InputText
                      v-model="form.additional_coverages.excess_liability!.policy_number"
                      placeholder="e.g. XS-123456"
                      class="w-full"
                    />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Insurance Company</label
                    >
                    <InputText
                      v-model="form.additional_coverages.excess_liability!.insurance_company"
                      placeholder="e.g. Totten"
                      class="w-full"
                    />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Effective Date</label
                    >
                    <InputText
                      v-model="form.additional_coverages.excess_liability!.start_date"
                      placeholder="YYYY-MM-DD"
                      class="w-full"
                    />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Expiry Date</label
                    >
                    <InputText
                      v-model="form.additional_coverages.excess_liability!.end_date"
                      placeholder="YYYY-MM-DD"
                      class="w-full"
                    />
                  </div>
                </div>
              </div>
            </template>
          </Card>

          <!-- Automobile Liability -->
          <Card class="detail-card">
            <template #title>
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                >Automobile Liability</span
              >
            </template>
            <template #content>
              <!-- Vehicle type checkboxes -->
              <div class="mb-5 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                <div class="flex items-center gap-2">
                  <Checkbox
                    v-model="form.automobile_liability_data.chk_described_automobiles"
                    :binary="true"
                    inputId="chk_described_autos"
                  />
                  <label for="chk_described_autos" class="text-sm text-surface-700 cursor-pointer"
                    >Described Automobiles</label
                  >
                </div>
                <div class="flex items-center gap-2">
                  <Checkbox
                    v-model="form.automobile_liability_data.chk_all_owned_automobiles"
                    :binary="true"
                    inputId="chk_all_owned_autos"
                  />
                  <label for="chk_all_owned_autos" class="text-sm text-surface-700 cursor-pointer"
                    >All Owned Automobiles</label
                  >
                </div>
                <div class="flex items-center gap-2">
                  <Checkbox
                    v-model="form.automobile_liability_data.chk_leased_automobiles"
                    :binary="true"
                    inputId="chk_leased_autos"
                  />
                  <label for="chk_leased_autos" class="text-sm text-surface-700 cursor-pointer"
                    >Leased Automobiles</label
                  >
                </div>
              </div>

              <!-- Auto insurer details -->
              <div class="mb-5 grid grid-cols-1 gap-4 md:grid-cols-2">
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Insurance Company</label
                  >
                  <InputText
                    v-model="form.automobile_liability_data.insurance_company"
                    placeholder="e.g. Intact"
                    class="w-full"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Policy Number</label
                  >
                  <InputText
                    v-model="form.automobile_liability_data.policy_number"
                    placeholder="e.g. AUTO-123456"
                    class="w-full"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Effective Date</label
                  >
                  <InputText
                    v-model="form.automobile_liability_data.effective_date"
                    placeholder="YYYY-MM-DD"
                    class="w-full"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Expiry Date</label
                  >
                  <InputText
                    v-model="form.automobile_liability_data.expiry_date"
                    placeholder="YYYY-MM-DD"
                    class="w-full"
                  />
                </div>
              </div>

              <!-- BI & PD Combined table -->
              <div class="rounded-lg border border-surface-200 bg-surface-50 p-4 md:hidden">
                <p class="text-sm font-semibold text-surface-900 m-0">
                  Bodily Injury &amp; Property Damage Combined
                </p>
                <div class="mt-3 grid grid-cols-1 gap-3">
                  <div class="flex flex-col gap-1">
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                      >Deductible</label
                    >
                    <InputText
                      v-model="form.automobile_liability_data.bi_pd_deductible"
                      placeholder="e.g. $500"
                      class="w-full"
                      size="small"
                    />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em]"
                      >Limit / Amount</label
                    >
                    <InputText
                      v-model="form.automobile_liability_data.bi_pd_limit"
                      placeholder="e.g. $2,000,000"
                      class="w-full"
                      size="small"
                    />
                  </div>
                </div>
              </div>

              <div class="hidden overflow-x-auto md:block">
                <table class="coverage-table min-w-[36rem] w-full text-sm border-collapse">
                  <thead>
                    <tr class="border-b border-surface-200">
                      <th
                        class="pb-2 text-left text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >
                        Coverage
                      </th>
                      <th
                        class="pb-2 pl-2 text-left text-xs font-semibold text-surface-500 uppercase tracking-wider w-44"
                      >
                        Deductible
                      </th>
                      <th
                        class="pb-2 pl-2 text-left text-xs font-semibold text-surface-500 uppercase tracking-wider w-44"
                      >
                        Limit / Amount
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td class="py-2 text-surface-700 font-semibold">
                        Bodily Injury &amp; Property Damage Combined
                      </td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="form.automobile_liability_data.bi_pd_deductible"
                          placeholder="e.g. $500"
                          class="w-full"
                          size="small"
                        />
                      </td>
                      <td class="py-2 pl-2">
                        <InputText
                          v-model="form.automobile_liability_data.bi_pd_limit"
                          placeholder="e.g. $2,000,000"
                          class="w-full"
                          size="small"
                        />
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </template>
          </Card>
              </TabPanel>
              <TabPanel value="property" class="flex flex-col gap-6 pt-1 sm:pt-2">
          <!-- Property Coverage -->
          <Card class="detail-card">
            <template #title>
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                >Property Coverage</span
              >
            </template>
            <template #content>
              <p class="max-w-[70ch] text-sm text-surface-500 m-0 mb-4">
                Building, contents, condo, electronic data processing, and sign floater coverage
                for the commercial package.
              </p>
              <PropertyCoverageFields v-model="form.property_data" />
            </template>
          </Card>
              </TabPanel>

              <TabPanel value="location" class="flex flex-col gap-6 pt-1 sm:pt-2">
          <!-- Location & Premises -->
          <Card class="detail-card">
            <template #title>
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                >Location &amp; Premises</span
              >
            </template>
            <template #content>
              <p class="max-w-[70ch] text-sm text-surface-500 m-0 mb-4">
                Construction, protection, occupancy, and renovation details for the insured
                premises.
              </p>
              <LocationPremisesFields v-model="form.location_data" />
            </template>
          </Card>
              </TabPanel>

              <TabPanel value="multi_peril" class="flex flex-col gap-6 pt-1 sm:pt-2">
                <MultiPerilSection v-model="form.multi_peril_data" />
              </TabPanel>

              <TabPanel value="business_interruption" class="flex flex-col gap-6 pt-1 sm:pt-2">
                <BusinessInterruptionSection v-model="form.business_interruption_data" />
              </TabPanel>

              <TabPanel value="equipment_breakdown" class="flex flex-col gap-6 pt-1 sm:pt-2">
                <EquipmentBreakdownSection v-model="form.equipment_breakdown_data" />
              </TabPanel>

              <TabPanel value="crime" class="flex flex-col gap-6 pt-1 sm:pt-2">
                <CrimeSection v-model="form.crime_data" />
              </TabPanel>

              <TabPanel value="cyber" class="flex flex-col gap-6 pt-1 sm:pt-2">
                <CyberSection v-model="form.cyber_data" />
              </TabPanel>

              <TabPanel value="legal" class="flex flex-col gap-6 pt-1 sm:pt-2">
                <LegalSection v-model="form.legal_data" />
              </TabPanel>

              <TabPanel value="floaters" class="flex flex-col gap-6 pt-1 sm:pt-2">
          <!-- Floaters & Scheduled Items -->
          <Card class="detail-card">
            <template #title>
              <div
                class="flex w-full flex-col gap-2 sm:flex-row sm:items-center sm:justify-between"
              >
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                  >Floaters &amp; Scheduled Items</span
                >
                <Button
                  label="Add Coverage"
                  icon="pi pi-plus"
                  size="small"
                  text
                  class="w-full justify-center sm:w-auto"
                  @click="addCustomCoverage"
                />
              </div>
            </template>
            <template #content>
              <p class="max-w-[70ch] text-sm text-surface-500 m-0 mb-4">
                Schedule equipment, tools, installations, or any other miscellaneous/manuscript
                coverage that doesn't fit the standard sections above.
              </p>
              <div class="mb-4 flex flex-wrap gap-2">
                <Button
                  label="+ Contractor's Equipment Floater"
                  size="small"
                  outlined
                  @click="addFloaterPreset(&quot;Contractor's Equipment Floater (CEF)&quot;)"
                />
                <Button
                  label="+ Tool Floater"
                  size="small"
                  outlined
                  @click="addFloaterPreset('Tool Floater')"
                />
                <Button
                  label="+ Installation Floater"
                  size="small"
                  outlined
                  @click="addFloaterPreset('Installation Floater')"
                />
              </div>
              <div
                v-if="customCoverages.length === 0"
                class="rounded-lg border border-dashed border-surface-300 bg-surface-50 px-4 py-6 text-center"
              >
                <p class="text-sm font-semibold text-surface-900 m-0">
                  No floaters or scheduled items added
                </p>
                <p class="text-sm text-surface-500 m-0 mt-1">
                  Use a quick-add preset above, or add a custom coverage for anything the standard
                  sections don't capture.
                </p>
              </div>
              <div v-else class="flex flex-col gap-3">
                <div
                  v-for="(cc, idx) in customCoverages"
                  :key="idx"
                  class="rounded-lg border border-surface-200 p-4"
                >
                  <div class="flex flex-col gap-4 sm:flex-row sm:items-start">
                    <div class="flex items-center gap-2 sm:pt-1">
                      <Checkbox v-model="cc.checked" :binary="true" :inputId="`cc_active_${idx}`" />
                      <label
                        :for="`cc_active_${idx}`"
                        class="text-sm font-semibold text-surface-900 cursor-pointer sm:hidden"
                        >Active</label
                      >
                    </div>
                    <div class="grid flex-1 grid-cols-1 gap-3 md:grid-cols-3">
                      <div class="flex flex-col gap-1">
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                          >Coverage Name</label
                        >
                        <InputText
                          v-model="cc.name"
                          placeholder="e.g. Cyber Liability"
                          class="w-full"
                        />
                      </div>
                      <div class="flex flex-col gap-1">
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                          >Limit</label
                        >
                        <InputText v-model="cc.limit" placeholder="e.g. $500,000" class="w-full" />
                      </div>
                      <div class="flex flex-col gap-1">
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                          >Deductible</label
                        >
                        <InputText
                          v-model="cc.deductible"
                          placeholder="e.g. $1,000"
                          class="w-full"
                        />
                      </div>
                    </div>
                    <Button
                      icon="pi pi-trash"
                      text
                      severity="danger"
                      size="small"
                      class="self-end sm:mt-1 sm:shrink-0"
                      aria-label="Remove custom coverage"
                      @click="removeCustomCoverage(idx)"
                    />
                  </div>
                </div>
              </div>
            </template>
          </Card>
              </TabPanel>
            </TabPanels>
          </Tabs>
        </div>
      </div>
    </PageLoadState>

    <!-- Unsaved changes notice -->
    <div
      v-if="hasChanges && !loading"
      class="sticky bottom-3 z-20 mx-auto w-full max-w-3xl px-1 sm:bottom-4 sm:px-0 lg:fixed lg:bottom-6 lg:right-6 lg:mx-0 lg:max-w-none lg:w-auto"
    >
      <div
        class="flex flex-col gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 shadow-sm sm:flex-row sm:items-center sm:justify-between"
      >
        <div class="flex items-start gap-3">
          <i class="pi pi-exclamation-triangle mt-0.5 text-amber-500" />
          <div>
            <p class="text-sm font-semibold text-amber-900 m-0">Unsaved changes</p>
            <p class="text-sm text-amber-700 m-0">
              Save before leaving this commercial coverage file.
            </p>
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
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import PageLoadState from "@/components/ui/PageLoadState.vue";
import PropertyCoverageFields from "./components/PropertyCoverageFields.vue";
import LocationPremisesFields from "./components/LocationPremisesFields.vue";
import MultiPerilSection from "@/modules/commercial-coverage-v2/components/MultiPerilSection.vue";
import BusinessInterruptionSection from "@/modules/commercial-coverage-v2/components/BusinessInterruptionSection.vue";
import EquipmentBreakdownSection from "@/modules/commercial-coverage-v2/components/EquipmentBreakdownSection.vue";
import CrimeSection from "@/modules/commercial-coverage-v2/components/CrimeSection.vue";
import CyberSection from "@/modules/commercial-coverage-v2/components/CyberSection.vue";
import LegalSection from "@/modules/commercial-coverage-v2/components/LegalSection.vue";
import {
  commercialCoverageApi,
  type CommercialCoverage,
  type CustomCoverage,
  type AdditionalCoverages,
  type LiabilityData,
  type PropertyData,
  type LocationData,
  type ExcessLiability,
  type AutomobileLiabilityData,
} from "@/services/coverageApi";
import { api } from "@/services/api";

interface PolicySummary {
  policy_number?: string | null;
  insurance_company_name?: string | null;
  insurance_company?: string | null;
  start_date?: string | null;
  effective_date?: string | null;
  expiry_date?: string | null;
  end_date?: string | null;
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
const activeTab = ref("property");

function emptyAdditionalCoverages(): AdditionalCoverages {
  return {
    deductibles: {
      each_occurrence_deductible: "",
      products_and_completed_operations_aggregate_deductible: "",
      personal_and_advertising_injury_liability_deductible: "",
      tenants_legal_liability_deductible: "",
      non_owned_automobiles_deductible: "",
      hired_automobiles_deductible: "",
      pollution_liability_deductible: "",
    },
    checkboxes: {
      chk_claims_made: false,
      chk_occurrence: true,
      chk_products_and_completed_operations_aggregate: false,
      chk_personal_and_advertising_injury_liability: false,
      chk_medical_payments: false,
      chk_tenants_legal_liability: false,
      chk_non_owned_automobiles: false,
      chk_hired_automobiles: false,
      chk_productions_and_completed_operations: false,
      chk_employers_liability: false,
      chk_cross_liability: false,
      chk_waiver_of_subrogation: false,
      chk_excess_liability: false,
      chk_pollution_liability: false,
    },
    checkbox_only_fields: {
      claims_made: "",
      occurrence: "",
      employers_liability: "",
      cross_liability: "",
      waiver_of_subrogation: "",
    },
    excess_liability: {
      amount: "",
      policy_number: "",
      insurance_company: "",
      start_date: "",
      end_date: "",
    } as ExcessLiability,
  };
}

const form = reactive<{
  description_of_operations: string;
  liability_data: LiabilityData;
  additional_coverages: AdditionalCoverages;
  property_data: PropertyData;
  automobile_liability_data: AutomobileLiabilityData;
  location_data: LocationData;
  multi_peril_data: Record<string, any>;
  business_interruption_data: Record<string, any>;
  equipment_breakdown_data: Record<string, any>;
  crime_data: Record<string, any>;
  cyber_data: Record<string, any>;
  legal_data: Record<string, any>;
}>({
  description_of_operations: "",
  liability_data: {
    general_aggregate: "",
    each_occurrence: "",
    products_and_completed_operations_aggregate: "",
    personal_and_advertising_injury_liability: "",
    medical_payments: "",
    tenants_legal_liability: "",
    non_owned_automobiles: "",
    hired_automobiles: "",
  },
  additional_coverages: emptyAdditionalCoverages(),
  property_data: {
    building_limit: "",
    business_personal_property: "",
    building_deductible: "",
    bpp_deductible: "",
  },
  automobile_liability_data: {
    chk_described_automobiles: false,
    chk_all_owned_automobiles: false,
    chk_leased_automobiles: false,
    insurance_company: "",
    policy_number: "",
    effective_date: "",
    expiry_date: "",
    bi_pd_deductible: "",
    bi_pd_limit: "",
  },
  location_data: {},
  multi_peril_data: {},
  business_interruption_data: {},
  equipment_breakdown_data: {},
  crime_data: {},
  cyber_data: {},
  legal_data: {},
});

const customCoverages = ref<CustomCoverage[]>([]);

let savedSnapshot = "";
const hasChanges = computed(() => {
  const current = JSON.stringify({ form, customCoverages: customCoverages.value });
  return current !== savedSnapshot;
});
const policyInsurer = computed(
  () => policy.value?.insurance_company_name || policy.value?.insurance_company || "Not recorded",
);
const policyTerm = computed(() => {
  const start = policy.value?.start_date || policy.value?.effective_date;
  const end = policy.value?.expiry_date || policy.value?.end_date;

  if (!start && !end) return "Not recorded";
  if (!start) return `Until ${end}`;
  if (!end) return `From ${start}`;
  return `${start} - ${end}`;
});
const policySubtitle = computed(() => {
  const insurer = policy.value?.insurance_company_name || policy.value?.insurance_company;

  if (!policy.value?.policy_number && !insurer) {
    return "Manage commercial liability, property, and auto schedules in one coverage file.";
  }

  return [
    policy.value?.policy_number ? `Policy ${policy.value.policy_number}` : null,
    insurer ?? null,
  ]
    .filter(Boolean)
    .join(" · ");
});

function snapshot() {
  savedSnapshot = JSON.stringify({ form, customCoverages: customCoverages.value });
}

function getErrorMessage(err: unknown, fallback: string): string {
  const maybeResponse = err as { response?: { status?: number; data?: { message?: string } } };
  return maybeResponse.response?.data?.message ?? fallback;
}

function onClaimsMadeChange() {
  if (form.additional_coverages.checkboxes.chk_claims_made) {
    form.additional_coverages.checkboxes.chk_occurrence = false;
  }
}

function onOccurrenceChange() {
  if (form.additional_coverages.checkboxes.chk_occurrence) {
    form.additional_coverages.checkboxes.chk_claims_made = false;
  }
}

function addCustomCoverage() {
  customCoverages.value.push({ name: "", limit: "", deductible: "", checked: true });
}

function addFloaterPreset(name: string) {
  customCoverages.value.push({ name, limit: "", deductible: "", checked: true });
}

function removeCustomCoverage(idx: number) {
  customCoverages.value.splice(idx, 1);
}

function applyServerData(data: CommercialCoverage) {
  form.description_of_operations = data.description_of_operations ?? "";
  form.liability_data = { ...data.liability_data };
  if (data.additional_coverages) {
    const merged = emptyAdditionalCoverages();
    merged.checkboxes = { ...merged.checkboxes, ...data.additional_coverages.checkboxes };
    merged.deductibles = { ...merged.deductibles, ...data.additional_coverages.deductibles };
    merged.checkbox_only_fields = { ...data.additional_coverages.checkbox_only_fields };
    merged.excess_liability = {
      ...merged.excess_liability,
      ...data.additional_coverages.excess_liability,
    };
    Object.assign(form.additional_coverages, merged);
  }
  form.property_data = { ...data.property_data };
  form.location_data = { ...data.location_data };
  form.multi_peril_data = { ...data.multi_peril_data };
  form.business_interruption_data = { ...data.business_interruption_data };
  form.equipment_breakdown_data = { ...data.equipment_breakdown_data };
  form.crime_data = { ...data.crime_data };
  form.cyber_data = { ...data.cyber_data };
  form.legal_data = { ...data.legal_data };
  form.automobile_liability_data = {
    chk_described_automobiles: false,
    chk_all_owned_automobiles: false,
    chk_leased_automobiles: false,
    insurance_company: "",
    policy_number: "",
    effective_date: "",
    expiry_date: "",
    bi_pd_deductible: "",
    bi_pd_limit: "",
    ...data.automobile_liability_data,
  };
  customCoverages.value = data.custom_coverages?.coverages
    ? JSON.parse(JSON.stringify(data.custom_coverages.coverages))
    : [];
}

async function loadData() {
  loading.value = true;
  loadError.value = null;
  try {
    const res = await commercialCoverageApi.getByPolicy(policyId.value);
    applyServerData(res.data);
    snapshot();
  } catch (err: unknown) {
    const status = (err as { response?: { status?: number } })?.response?.status;
    if (status === 404) {
      snapshot();
    } else {
      loadError.value = getErrorMessage(err, "Failed to load coverage data.");
    }
  } finally {
    loading.value = false;
  }
}

async function save() {
  saving.value = true;
  try {
    const payload: Partial<CommercialCoverage> = {
      policy_id: policyId.value,
      description_of_operations: form.description_of_operations,
      liability_data: form.liability_data,
      additional_coverages: form.additional_coverages,
      property_data: form.property_data,
      automobile_liability_data: form.automobile_liability_data,
      location_data: form.location_data,
      multi_peril_data: form.multi_peril_data,
      business_interruption_data: form.business_interruption_data,
      equipment_breakdown_data: form.equipment_breakdown_data,
      crime_data: form.crime_data,
      cyber_data: form.cyber_data,
      legal_data: form.legal_data,
      custom_coverages: { coverages: customCoverages.value },
    };
    await commercialCoverageApi.save(policyId.value, payload);
    snapshot();
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: "Commercial coverage saved.",
      life: 3000,
    });
  } catch (err: unknown) {
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: getErrorMessage(err, "An error occurred."),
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

async function loadPolicy() {
  try {
    const res = await api.get(`/policies/${policyId.value}`);
    const data = res.data?.data ?? res.data;
    policy.value = {
      policy_number: data?.policy_number ?? null,
      insurance_company_name: data?.insurance_company_name ?? null,
      insurance_company: data?.insurance_company ?? null,
      start_date: data?.start_date ?? null,
      effective_date: data?.effective_date ?? null,
      expiry_date: data?.expiry_date ?? null,
      end_date: data?.end_date ?? null,
    };
  } catch {
    // Non-critical — header info only
  }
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

.coverage-table td,
.coverage-table th {
  vertical-align: top;
}
</style>

<template>
  <div class="flex flex-col gap-4">
    <div class="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
      <div class="space-y-1">
        <div class="flex flex-wrap items-center gap-2">
          <h3 class="text-base font-semibold text-surface-900 m-0">Drivers</h3>
          <Tag
            severity="secondary"
            :value="`${drivers.length} driver${drivers.length === 1 ? '' : 's'}`"
            class="text-xs"
          />
          <Tag
            v-if="totalClaims"
            severity="warn"
            :value="`${totalClaims} claim${totalClaims === 1 ? '' : 's'}`"
            class="text-xs"
          />
          <Tag
            v-if="totalConvictions"
            severity="danger"
            :value="`${totalConvictions} conviction${totalConvictions === 1 ? '' : 's'}`"
            class="text-xs"
          />
        </div>
        <p class="max-w-[68ch] text-sm text-surface-500 m-0">
          Keep driver identity, licensing, and incident history aligned with the client record.
        </p>
      </div>
      <div class="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
        <Button
          v-if="accountMembers.length > 0"
          label="Import from Client"
          icon="pi pi-user-plus"
          size="small"
          severity="secondary"
          class="w-full justify-center sm:w-auto"
          @click="showImportDialog = true"
        />
        <Button
          label="Add Driver"
          icon="pi pi-plus"
          size="small"
          class="w-full justify-center sm:w-auto"
          @click="openAdd"
        />
      </div>
    </div>

    <!-- Empty state -->
    <div
      v-if="drivers.length === 0 && !showPane"
      class="rounded-xl border border-dashed border-surface-300 bg-surface-50/70 px-4 py-8 text-center sm:px-6 sm:py-10"
    >
      <div
        class="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-surface-0 text-primary shadow-sm"
      >
        <i class="pi pi-id-card text-lg" />
      </div>
      <p class="text-sm font-semibold text-surface-900 m-0">No drivers on this policy yet</p>
      <p class="mx-auto mt-2 max-w-[34rem] text-sm text-surface-500">
        Add the principal and occasional drivers here so underwriting and coverage changes stay tied
        to the right people.
      </p>
      <div class="mt-4 flex flex-wrap justify-center gap-2">
        <Button label="Add Driver" icon="pi pi-plus" @click="openAdd" />
        <Button
          v-if="accountMembers.length > 0"
          label="Import from Client"
          icon="pi pi-user-plus"
          severity="secondary"
          @click="showImportDialog = true"
        />
      </div>
    </div>

    <div v-if="drivers.length > 0" class="space-y-3 md:hidden">
      <div
        v-for="(driver, index) in drivers"
        :key="driver.id"
        class="rounded-lg border border-surface-200 bg-surface-0 p-3 sm:rounded-xl sm:p-4"
      >
        <div
          class="flex flex-col gap-2 min-[380px]:flex-row min-[380px]:items-start min-[380px]:justify-between"
        >
          <div class="min-w-0 space-y-1">
            <p class="text-sm font-semibold text-surface-900 m-0 break-words">
              {{ fullName(driver) || "Unnamed Driver" }}
            </p>
            <p class="text-sm text-surface-500 m-0">
              {{ [roleLabel(driver.role), driver.relationship].filter(Boolean).join(" · ") || "—" }}
            </p>
          </div>
          <div class="flex flex-wrap justify-end gap-1.5">
            <Tag severity="secondary" :value="driver.date_of_birth || 'DOB —'" class="text-xs" />
          </div>
        </div>

        <div class="mt-4 grid grid-cols-2 gap-x-4 gap-y-3">
          <div>
            <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
              License
            </p>
            <p class="mt-1 text-sm text-surface-700 m-0">{{ driver.license_number || "—" }}</p>
          </div>
          <div>
            <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
              G Date
            </p>
            <p class="mt-1 text-sm text-surface-700 m-0">{{ driver.g_date || "—" }}</p>
          </div>
          <div>
            <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
              Claims
            </p>
            <p class="mt-1 text-sm text-surface-700 m-0">{{ driver.claims?.length ?? 0 }}</p>
          </div>
          <div>
            <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
              Convictions
            </p>
            <p class="mt-1 text-sm text-surface-700 m-0">{{ driver.convictions?.length ?? 0 }}</p>
          </div>
        </div>

        <details class="mt-4 overflow-hidden rounded-lg border border-surface-200 bg-surface-50">
          <summary
            class="flex cursor-pointer list-none items-center justify-between gap-3 px-3 py-2 text-sm font-semibold text-surface-900"
          >
            <span>More details</span>
            <span class="text-xs font-medium text-surface-500">History & incidents</span>
          </summary>
          <div class="border-t border-surface-200 px-3 py-3">
            <div class="grid grid-cols-2 gap-x-4 gap-y-3">
              <div>
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Training
                </p>
                <p class="mt-1 text-sm text-surface-700 m-0">
                  {{ driver.drivers_training ? driver.drivers_training_date || "Completed" : "No" }}
                </p>
              </div>
              <div>
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Current Carrier
                </p>
                <p class="mt-1 text-sm text-surface-700 m-0">{{ driver.current_carrier || "—" }}</p>
              </div>
              <div class="col-span-2">
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Insurance History
                </p>
                <p class="mt-1 text-sm text-surface-700 m-0">
                  {{ driver.continuously_insured_since || "—" }}
                  <span v-if="driver.current_company_since">
                    · Current co. since {{ driver.current_company_since }}</span
                  >
                </p>
              </div>
            </div>

            <div class="mt-4 space-y-3">
              <div>
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Claims
                </p>
                <div v-if="driver.claims?.length" class="mt-2 space-y-2">
                  <div
                    v-for="claim in driver.claims"
                    :key="claim.id"
                    class="rounded-lg border border-surface-200 bg-surface-0 px-3 py-2"
                  >
                    <p class="text-sm font-semibold text-surface-900 m-0">
                      {{ claim.date || "—" }}
                    </p>
                    <p class="mt-1 text-sm text-surface-500 m-0">
                      {{ claim.at_fault ? "At-Fault" : "Not At-Fault" }}
                      <span v-if="claim.description"> · {{ claim.description }}</span>
                    </p>
                  </div>
                </div>
                <p v-else class="mt-2 text-sm text-surface-500 m-0">No claims recorded.</p>
              </div>

              <div>
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Convictions
                </p>
                <div v-if="driver.convictions?.length" class="mt-2 space-y-2">
                  <div
                    v-for="conviction in driver.convictions"
                    :key="conviction.id"
                    class="rounded-lg border border-surface-200 bg-surface-0 px-3 py-2"
                  >
                    <p class="text-sm font-semibold text-surface-900 m-0">
                      {{ conviction.conviction_type || "Unspecified conviction" }}
                    </p>
                    <p class="mt-1 text-sm text-surface-500 m-0">
                      {{ conviction.date || "—" }} · {{ conviction.severity || "MINOR" }}
                    </p>
                  </div>
                </div>
                <p v-else class="mt-2 text-sm text-surface-500 m-0">No convictions recorded.</p>
              </div>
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
            @click="removeDriver(index)"
          />
        </div>
      </div>
    </div>

    <!-- Drivers table -->
    <DataTable
      v-if="drivers.length > 0"
      v-model:expandedRows="expandedRows"
      :value="drivers"
      dataKey="id"
      size="small"
      :row-class="rowClass"
      class="hidden overflow-hidden rounded-lg border border-surface-200 md:block"
    >
      <Column expander style="width: 3rem" />
      <Column header="Driver" style="min-width: 180px">
        <template #body="{ data }">
          <div class="text-sm font-semibold text-surface-900">
            {{ fullName(data) || "Unnamed Driver" }}
          </div>
          <div class="text-sm text-surface-500">
            {{ [roleLabel(data.role), data.relationship].filter(Boolean).join(" · ") || "—" }}
          </div>
        </template>
      </Column>
      <Column header="DOB" style="width: 110px">
        <template #body="{ data }">
          <span class="text-sm text-surface-700">{{ data.date_of_birth || "—" }}</span>
        </template>
      </Column>
      <Column header="License #" style="width: 150px">
        <template #body="{ data }">
          <span class="text-sm text-surface-700">{{ data.license_number || "—" }}</span>
        </template>
      </Column>
      <Column header="G Date" style="width: 110px">
        <template #body="{ data }">
          <span class="text-sm text-surface-700">{{ data.g_date || "—" }}</span>
        </template>
      </Column>
      <Column header="Claims / Convictions" style="width: 140px">
        <template #body="{ data }">
          <div class="flex flex-wrap gap-1.5">
            <span
              class="rounded-full px-2 py-0.5 text-xs font-semibold"
              :class="
                data.claims?.length
                  ? 'bg-orange-50 text-orange-700'
                  : 'bg-surface-100 text-surface-500'
              "
            >
              {{ data.claims?.length ?? 0 }} claim{{ (data.claims?.length ?? 0) !== 1 ? "s" : "" }}
            </span>
            <span
              class="rounded-full px-2 py-0.5 text-xs font-semibold"
              :class="
                data.convictions?.length
                  ? 'bg-red-50 text-red-700'
                  : 'bg-surface-100 text-surface-500'
              "
            >
              {{ data.convictions?.length ?? 0 }} conv.
            </span>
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
              @click="removeDriver(index)"
            />
          </div>
        </template>
      </Column>
      <template #expansion="{ data }">
        <div class="bg-surface-50 px-4 py-4 sm:px-6 sm:py-5">
          <div class="grid gap-6 xl:grid-cols-2">
            <!-- LEFT: Driver Info -->
            <div class="flex flex-col gap-4">
              <div class="grid gap-3 sm:grid-cols-2">
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-0.5">
                    Date of Birth
                  </p>
                  <p class="text-sm text-surface-700 m-0">{{ data.date_of_birth || "—" }}</p>
                </div>
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-0.5">
                    Gender
                  </p>
                  <p class="text-sm text-surface-700 m-0">{{ data.gender || "—" }}</p>
                </div>
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-0.5">
                    Marital Status
                  </p>
                  <p class="text-sm text-surface-700 m-0">{{ data.marital_status || "—" }}</p>
                </div>
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-0.5">
                    Retired
                  </p>
                  <p class="text-sm text-surface-700 m-0">{{ data.retired ? "Yes" : "No" }}</p>
                </div>
              </div>
              <div class="grid gap-3 sm:grid-cols-3">
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-0.5">
                    G1 Date
                  </p>
                  <p class="text-sm text-surface-700 m-0">{{ data.g1_date || "—" }}</p>
                </div>
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-0.5">
                    G2 Date
                  </p>
                  <p class="text-sm text-surface-700 m-0">{{ data.g2_date || "—" }}</p>
                </div>
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-0.5">
                    G Date
                  </p>
                  <p class="text-sm text-surface-700 m-0">{{ data.g_date || "—" }}</p>
                </div>
              </div>
              <div class="grid gap-3 sm:grid-cols-2">
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-0.5">
                    Driver Training
                  </p>
                  <p class="text-sm text-surface-700 m-0">
                    {{ data.drivers_training ? data.drivers_training_date || "Yes" : "No" }}
                  </p>
                </div>
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-0.5">
                    Continuously Insured
                  </p>
                  <p class="text-sm text-surface-700 m-0">
                    {{ data.continuously_insured_since || "—" }}
                  </p>
                </div>
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-0.5">
                    Current Co. Since
                  </p>
                  <p class="text-sm text-surface-700 m-0">
                    {{ data.current_company_since || "—" }}
                  </p>
                </div>
              </div>
            </div>

            <!-- RIGHT: Claims & Convictions -->
            <div class="flex flex-col gap-4">
              <!-- Claims -->
              <div>
                <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
                  Claims ({{ data.claims?.length ?? 0 }})
                </p>
                <div v-if="!data.claims?.length" class="text-sm text-surface-500">
                  No claims recorded.
                </div>
                <div v-else class="flex flex-col gap-1">
                  <div
                    v-for="c in data.claims"
                    :key="c.id"
                    class="flex gap-2 items-start text-xs border border-surface-200 rounded px-2 py-1.5 bg-white"
                  >
                    <span class="font-semibold text-surface-900 whitespace-nowrap">{{
                      c.date || "—"
                    }}</span>
                    <Tag
                      :severity="c.at_fault ? 'danger' : 'secondary'"
                      :value="c.at_fault ? 'At-Fault' : 'Not At-Fault'"
                      class="text-xs"
                    />
                    <span v-if="c.description" class="text-surface-500">{{ c.description }}</span>
                  </div>
                </div>
              </div>
              <!-- Convictions -->
              <div>
                <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
                  Convictions ({{ data.convictions?.length ?? 0 }})
                </p>
                <div v-if="!data.convictions?.length" class="text-sm text-surface-500">
                  No convictions recorded.
                </div>
                <div v-else class="flex flex-col gap-1">
                  <div
                    v-for="c in data.convictions"
                    :key="c.id"
                    class="flex gap-2 items-start text-xs border border-surface-200 rounded px-2 py-1.5 bg-white"
                  >
                    <span class="font-semibold text-surface-900 whitespace-nowrap">{{
                      c.date || "—"
                    }}</span>
                    <Tag
                      :severity="
                        c.severity === 'CRIMINAL'
                          ? 'danger'
                          : c.severity === 'MAJOR'
                            ? 'warn'
                            : 'secondary'
                      "
                      :value="c.severity || 'MINOR'"
                      class="text-xs"
                    />
                    <span class="text-surface-700">{{ c.conviction_type }}</span>
                  </div>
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
            <i class="pi pi-id-card text-primary text-sm" />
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

      <!-- Member link banner -->
      <div class="border-b border-surface-200 px-4 py-3">
        <!-- Linked to existing member -->
        <div
          v-if="form.member_id"
          class="flex flex-wrap items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700"
        >
          <i class="pi pi-link" />
          <span class="font-semibold">Linked to client member:</span>
          <span>{{ linkedMemberName || `Member #${form.member_id}` }}</span>
          <Button
            icon="pi pi-times"
            text
            rounded
            size="small"
            class="ml-auto !p-0.5 !text-emerald-700"
            severity="secondary"
            v-tooltip.top="'Unlink — will create a new member on save'"
            @click="unlinkMember"
          />
        </div>
        <!-- Not linked — will create new -->
        <div
          v-else
          class="flex flex-col items-start gap-2 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-blue-700 sm:flex-row sm:items-center sm:justify-between"
        >
          <div class="flex items-center gap-2">
            <i class="pi pi-user-plus" />
            <span
              >This person will be <strong>added to the client file</strong> as an account member
              when saved.</span
            >
          </div>
          <Button
            v-if="importableMembers.length"
            label="Link to existing"
            icon="pi pi-users"
            size="small"
            text
            severity="secondary"
            class="shrink-0 text-blue-700"
            @click="showMemberPickerInPane = true"
          />
        </div>
      </div>

      <div class="p-4">
        <Tabs v-model:value="detailTab" class="detail-pane-tabs">
          <TabList>
            <Tab value="profile">Profile</Tab>
            <Tab value="licensing">Licensing</Tab>
            <Tab value="history">Insurance History</Tab>
            <Tab value="claims">Claims &amp; Convictions</Tab>
          </TabList>
          <TabPanels>
            <!-- Profile -->
            <TabPanel value="profile">
              <div class="flex flex-col gap-4 pt-3">
                <div class="grid gap-3 md:grid-cols-2">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >First Name <span class="text-red-500">*</span></label
                    >
                    <InputText v-model="form.first_name" placeholder="First name" class="w-full" />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Last Name</label
                    >
                    <InputText v-model="form.last_name" placeholder="Last name" class="w-full" />
                  </div>
                </div>
                <div class="grid gap-3 md:grid-cols-2">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Date of Birth</label
                    >
                    <InputText
                      v-model="form.date_of_birth"
                      placeholder="YYYY-MM-DD"
                      class="w-full"
                    />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Gender</label
                    >
                    <Select
                      v-model="form.gender"
                      :options="GENDER_OPTIONS"
                      option-label="label"
                      option-value="value"
                      placeholder="Select…"
                      show-clear
                      class="w-full"
                    />
                  </div>
                </div>
                <div class="grid gap-3 md:grid-cols-2">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Marital Status</label
                    >
                    <Select
                      v-model="form.marital_status"
                      :options="MARITAL_OPTIONS"
                      option-label="label"
                      option-value="value"
                      placeholder="Select…"
                      show-clear
                      class="w-full"
                    />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Relation to Policyholder</label
                    >
                    <Select
                      v-model="form.relationship"
                      :options="RELATIONSHIP_OPTIONS"
                      option-label="label"
                      option-value="value"
                      placeholder="Select…"
                      show-clear
                      class="w-full"
                    />
                  </div>
                </div>
                <div class="grid gap-3 md:grid-cols-2">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Role on Policy</label
                    >
                    <Select
                      v-model="form.role"
                      :options="ROLE_OPTIONS"
                      option-label="label"
                      option-value="value"
                      class="w-full"
                    />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Occupation</label
                    >
                    <InputText
                      v-model="form.occupation"
                      placeholder="e.g. Teacher"
                      class="w-full"
                    />
                  </div>
                </div>
                <div class="grid gap-3 md:grid-cols-2">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >License Number</label
                    >
                    <InputMask
                      v-model="form.license_number"
                      mask="a9999-99999-99999"
                      placeholder="M0000-00000-00000"
                      :class="['w-full', licenseError ? 'p-invalid' : '']"
                      @blur="validateLicense"
                    />
                    <span v-if="licenseError" class="text-xs text-red-500">{{ licenseError }}</span>
                    <span v-else class="text-xs text-surface-400">Format: A####-#####-#####</span>
                  </div>
                  <div class="flex items-center gap-2 pt-5">
                    <Checkbox v-model="form.retired" :binary="true" input-id="retired" />
                    <label for="retired" class="text-sm text-surface-700 cursor-pointer"
                      >Retired</label
                    >
                  </div>
                </div>
              </div>
            </TabPanel>

            <!-- Licensing -->
            <TabPanel value="licensing">
              <div class="flex flex-col gap-4 pt-3">
                <div class="grid grid-cols-2 gap-3">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >License Class</label
                    >
                    <Select
                      v-model="form.license_class"
                      :options="LICENSE_CLASS_OPTIONS"
                      option-label="label"
                      option-value="value"
                      placeholder="Select…"
                      show-clear
                      class="w-full"
                    />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >License Province</label
                    >
                    <InputText v-model="form.license_province" placeholder="ON" class="w-full" />
                  </div>
                </div>
                <div class="grid gap-3 md:grid-cols-3">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >G1 License Date</label
                    >
                    <InputText v-model="form.g1_date" placeholder="YYYY-MM-DD" class="w-full" />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >G2 License Date</label
                    >
                    <InputText v-model="form.g2_date" placeholder="YYYY-MM-DD" class="w-full" />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >G License Date</label
                    >
                    <InputText v-model="form.g_date" placeholder="YYYY-MM-DD" class="w-full" />
                  </div>
                </div>
                <div class="border border-surface-200 rounded-lg p-4">
                  <div class="flex items-center gap-3 mb-3">
                    <Checkbox
                      v-model="form.drivers_training"
                      :binary="true"
                      input-id="drivers_training"
                    />
                    <label
                      for="drivers_training"
                      class="text-sm font-semibold text-surface-900 cursor-pointer"
                      >Driver Training Completed</label
                    >
                  </div>
                  <div v-if="form.drivers_training" class="max-w-[220px]">
                    <label
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                      >Completion Date</label
                    >
                    <InputText
                      v-model="form.drivers_training_date"
                      placeholder="YYYY-MM-DD"
                      class="w-full"
                    />
                  </div>
                </div>
              </div>
            </TabPanel>

            <!-- Insurance History -->
            <TabPanel value="history">
              <div class="flex flex-col gap-4 pt-3">
                <div class="grid gap-3 md:grid-cols-2">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Current Carrier</label
                    >
                    <InputText
                      v-model="form.current_carrier"
                      placeholder="e.g. Intact"
                      class="w-full"
                    />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Continuously Insured Since</label
                    >
                    <InputText
                      v-model="form.continuously_insured_since"
                      placeholder="YYYY-MM-DD"
                      class="w-full"
                    />
                  </div>
                </div>
                <div class="grid gap-3 md:grid-cols-2">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                      >Current Company Insured Since</label
                    >
                    <InputText
                      v-model="form.current_company_since"
                      placeholder="YYYY-MM-DD"
                      class="w-full"
                    />
                  </div>
                </div>
              </div>
            </TabPanel>

            <!-- Claims & Convictions -->
            <TabPanel value="claims">
              <div class="flex flex-col gap-5 pt-3">
                <div>
                  <div class="flex items-center justify-between mb-2">
                    <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
                      Claims
                    </p>
                    <Button
                      label="Add Claim"
                      icon="pi pi-plus"
                      size="small"
                      severity="secondary"
                      @click="addClaim"
                    />
                  </div>
                  <div v-if="!form.claims?.length" class="text-sm text-surface-400 italic py-2">
                    No claims recorded.
                  </div>
                  <div v-else class="flex flex-col gap-2">
                    <div
                      v-for="(claim, ci) in form.claims"
                      :key="claim.id"
                      class="grid grid-cols-1 items-start gap-3 rounded-lg border border-surface-200 p-3 md:grid-cols-12 md:gap-2"
                    >
                      <div class="flex flex-col gap-1 md:col-span-3">
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                          >Date</label
                        >
                        <InputText v-model="claim.date" placeholder="YYYY-MM-DD" class="w-full" />
                      </div>
                      <div class="flex items-center gap-2 md:col-span-2 md:pt-5">
                        <Checkbox
                          v-model="claim.at_fault"
                          :binary="true"
                          :input-id="`at_fault_${ci}`"
                        />
                        <label
                          :for="`at_fault_${ci}`"
                          class="text-xs text-surface-700 cursor-pointer whitespace-nowrap"
                          >At-Fault</label
                        >
                      </div>
                      <div class="flex flex-col gap-1 md:col-span-6">
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                          >Description</label
                        >
                        <InputText
                          v-model="claim.description"
                          placeholder="Brief description"
                          class="w-full"
                        />
                      </div>
                      <div class="flex justify-end md:col-span-1 md:pt-5">
                        <Button
                          icon="pi pi-trash"
                          text
                          rounded
                          size="small"
                          severity="danger"
                          @click="removeClaim(ci)"
                        />
                      </div>
                    </div>
                  </div>
                </div>
                <Divider class="my-0" />
                <div>
                  <div class="flex items-center justify-between mb-2">
                    <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
                      Convictions
                    </p>
                    <Button
                      label="Add Conviction"
                      icon="pi pi-plus"
                      size="small"
                      severity="secondary"
                      @click="addConviction"
                    />
                  </div>
                  <div
                    v-if="!form.convictions?.length"
                    class="text-sm text-surface-400 italic py-2"
                  >
                    No convictions recorded.
                  </div>
                  <div v-else class="flex flex-col gap-2">
                    <div
                      v-for="(conv, ci) in form.convictions"
                      :key="conv.id"
                      class="grid grid-cols-1 items-start gap-3 rounded-lg border border-surface-200 p-3 md:grid-cols-12 md:gap-2"
                    >
                      <div class="flex flex-col gap-1 md:col-span-2">
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                          >Date</label
                        >
                        <InputText v-model="conv.date" placeholder="YYYY-MM-DD" class="w-full" />
                      </div>
                      <div class="flex flex-col gap-1 md:col-span-3">
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                          >Severity</label
                        >
                        <Select
                          v-model="conv.severity"
                          :options="SEVERITY_OPTIONS"
                          option-label="label"
                          option-value="value"
                          placeholder="Select…"
                          class="w-full"
                        />
                      </div>
                      <div class="flex flex-col gap-1 md:col-span-4">
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                          >Type of Conviction</label
                        >
                        <InputText
                          v-model="conv.conviction_type"
                          placeholder="e.g. Speeding, Stop sign"
                          class="w-full"
                        />
                      </div>
                      <div class="flex justify-end md:col-span-1 md:pt-5">
                        <Button
                          icon="pi pi-trash"
                          text
                          rounded
                          size="small"
                          severity="danger"
                          @click="removeConviction(ci)"
                        />
                      </div>
                    </div>
                  </div>
                </div>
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
          label="Save Driver"
          icon="pi pi-check"
          class="w-full sm:w-auto"
          :disabled="!form.first_name?.trim()"
          @click="saveDriver"
        />
      </div>
    </div>

    <!-- Import from Client Dialog -->
    <Dialog
      v-model:visible="showImportDialog"
      modal
      header="Add Driver from Client Members"
      :style="{ width: 'min(32rem, calc(100vw - 2rem))' }"
    >
      <div class="flex flex-col gap-2 pt-2">
        <p class="text-sm text-surface-500 m-0 mb-2">
          Select a client member to add as a driver. Their existing profile will be pre-filled.
        </p>
        <div
          v-if="!importableMembers.length"
          class="text-sm text-surface-400 italic text-center py-4"
        >
          No eligible members found on this client account.
        </div>
        <div
          v-for="member in importableMembers"
          :key="member.id"
          class="flex cursor-pointer items-center justify-between rounded-xl border border-surface-200 p-3 transition-colors hover:border-primary/40 hover:bg-primary/5"
          @click="importMember(member)"
        >
          <div>
            <div class="text-sm font-semibold text-surface-900">
              {{ [member.first_name, member.last_name].filter(Boolean).join(" ") || "(No name)" }}
            </div>
            <div class="text-xs text-surface-500">
              <span v-if="member.dob">DOB: {{ member.dob }}</span>
              <span v-if="member.relationship" :class="member.dob ? 'ml-2' : ''">{{
                member.relationship
              }}</span>
            </div>
          </div>
          <i class="pi pi-arrow-right text-surface-400" />
        </div>
      </div>
      <template #footer>
        <Button
          label="Cancel"
          text
          severity="secondary"
          class="w-full sm:w-auto"
          @click="showImportDialog = false"
        />
      </template>
    </Dialog>

    <!-- Link-to-existing member picker (shown inside the Add/Edit pane) -->
    <Dialog
      v-model:visible="showMemberPickerInPane"
      modal
      header="Link to Existing Client Member"
      :style="{ width: 'min(30rem, calc(100vw - 2rem))' }"
    >
      <div class="flex flex-col gap-2 pt-2">
        <p class="text-sm text-surface-500 m-0 mb-1">
          Select the existing client member this driver corresponds to.
        </p>
        <div
          v-if="!importableMembers.length"
          class="text-sm text-surface-400 italic text-center py-4"
        >
          No eligible members found on this client account.
        </div>
        <div
          v-for="member in importableMembers"
          :key="member.id"
          class="flex cursor-pointer items-center justify-between rounded-xl border border-surface-200 p-3 transition-colors hover:border-primary/40 hover:bg-primary/5"
          @click="linkMemberFromPicker(member)"
        >
          <div>
            <div class="text-sm font-semibold text-surface-900">
              {{ [member.first_name, member.last_name].filter(Boolean).join(" ") || "(No name)" }}
            </div>
            <div class="text-xs text-surface-500">
              <span v-if="member.dob">DOB: {{ member.dob }}</span>
              <span v-if="member.relationship" :class="member.dob ? 'ml-2' : ''">{{
                member.relationship
              }}</span>
            </div>
          </div>
          <i class="pi pi-link text-surface-400" />
        </div>
      </div>
      <template #footer>
        <Button
          label="Cancel"
          text
          severity="secondary"
          class="w-full sm:w-auto"
          @click="showMemberPickerInPane = false"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed } from "vue";
import InputMask from "primevue/inputmask";
import { useToast } from "primevue/usetoast";
import type {
  OntarioDriver,
  OntarioDriverClaim,
  OntarioDriverConviction,
} from "@/services/coverageApi";
import type { AccountMember } from "@/services/clientsApi";

const props = defineProps<{
  modelValue: OntarioDriver[];
  accountMembers?: AccountMember[];
}>();
const emit = defineEmits<{ (e: "update:modelValue", v: OntarioDriver[]): void }>();

const drivers = computed(() => props.modelValue ?? []);
const accountMembers = computed(() => props.accountMembers ?? []);
const toast = useToast();

const showPane = ref(false);
const detailTab = ref<"profile" | "licensing" | "history" | "claims">("profile");
const editingIndex = ref<number | null>(null);
const showImportDialog = ref(false);
const showMemberPickerInPane = ref(false);
const expandedRows = ref<Record<string, boolean>>({});

const importableMembers = computed(() =>
  accountMembers.value.filter((m) => m.member_type !== "entity" && (m.first_name || m.last_name)),
);
const totalClaims = computed(() =>
  drivers.value.reduce((sum, driver) => sum + (driver.claims?.length ?? 0), 0),
);
const totalConvictions = computed(() =>
  drivers.value.reduce((sum, driver) => sum + (driver.convictions?.length ?? 0), 0),
);

const linkedMemberName = computed(() => {
  if (!form.member_id) return null;
  const m = accountMembers.value.find((m) => m.id === form.member_id);
  if (m)
    return [m.first_name, m.last_name].filter(Boolean).join(" ") || `Member #${form.member_id}`;
  // member_id set but not in our list (e.g. freshly created) — use form name
  return [form.first_name, form.last_name].filter(Boolean).join(" ") || `Member #${form.member_id}`;
});
const paneTitle = computed(() =>
  editingIndex.value === null ? "New Driver" : fullName(form) || "Edit Driver",
);
const paneSubtitle = computed(() => {
  if (form.member_id) {
    return `Linked to ${linkedMemberName.value || "an existing client member"} so driver details stay synchronized.`;
  }

  return editingIndex.value === null
    ? "Capture profile, licensing, and history details before this driver is rated."
    : "Update licensing, claims, and conviction details without leaving the coverage workflow.";
});

function emptyDriver(): OntarioDriver {
  return {
    id: `d-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    policy_driver_id: null,
    member_id: null,
    role: "principal",
    principal_vehicle_id: null,
    first_name: "",
    last_name: "",
    date_of_birth: null,
    relationship: null,
    license_number: null,
    license_province: "ON",
    license_class: null,
    g1_date: null,
    g2_date: null,
    g_date: null,
    drivers_training: false,
    drivers_training_date: null,
    gender: null,
    marital_status: null,
    occupation: null,
    retired: false,
    continuously_insured_since: null,
    current_carrier: null,
    current_company_since: null,
    claims: [],
    convictions: [],
  };
}

const form = reactive<OntarioDriver>(emptyDriver());
const licenseError = ref<string | null>(null);

function validateLicense() {
  const val = form.license_number;
  if (!val) {
    licenseError.value = null;
    return;
  }
  const clean = val.replace(/_/g, "");
  if (clean.length > 0 && !/^[A-Za-z]\d{4}-\d{5}-\d{5}$/.test(clean)) {
    licenseError.value = "Must be in format A####-#####-#####";
  } else {
    licenseError.value = null;
  }
}

function fullName(d: Partial<OntarioDriver>): string {
  return [d.first_name, d.last_name].filter(Boolean).join(" ");
}
function roleLabel(role: string | null | undefined): string {
  if (role === "principal") return "Principal";
  if (role === "occasional") return "Occasional";
  if (role === "excluded") return "Excluded";
  return "";
}

function rowClass(data: OntarioDriver) {
  const idx = drivers.value.indexOf(data);
  return idx === editingIndex.value ? "bg-primary/5" : "";
}

function openAdd() {
  Object.assign(form, emptyDriver());
  editingIndex.value = null;
  detailTab.value = "profile";
  showPane.value = true;
}

function openEdit(index: number) {
  Object.assign(form, JSON.parse(JSON.stringify(drivers.value[index])));
  licenseError.value = null;
  editingIndex.value = index;
  detailTab.value = "profile";
  expandedRows.value = {};
  showPane.value = true;
}

function closePane() {
  showPane.value = false;
  editingIndex.value = null;
}

function saveDriver() {
  if (!form.first_name?.trim()) {
    toast.add({
      severity: "warn",
      summary: "Incomplete",
      detail: "First name is required.",
      life: 3000,
    });
    return;
  }
  const snapshot = JSON.parse(JSON.stringify(form)) as OntarioDriver;
  const list = [...drivers.value];
  if (editingIndex.value !== null) list[editingIndex.value] = snapshot;
  else list.push(snapshot);
  emit("update:modelValue", list);
  closePane();
}

function removeDriver(index: number) {
  if (editingIndex.value === index) closePane();
  const list = [...drivers.value];
  list.splice(index, 1);
  emit("update:modelValue", list);
}

function importMember(member: AccountMember) {
  Object.assign(form, emptyDriver());
  form.member_id = member.id;
  form.first_name = member.first_name ?? "";
  form.last_name = member.last_name ?? "";
  form.date_of_birth = member.dob ?? null;
  form.relationship = member.relationship ?? null;
  form.gender = (member as any).gender ?? null;
  editingIndex.value = null;
  showImportDialog.value = false;
  detailTab.value = "profile";
  showPane.value = true;
}

function linkMemberFromPicker(member: AccountMember) {
  form.member_id = member.id;
  // Pre-fill identity fields only if they're currently blank
  if (!form.first_name) form.first_name = member.first_name ?? "";
  if (!form.last_name) form.last_name = member.last_name ?? "";
  if (!form.date_of_birth) form.date_of_birth = member.dob ?? null;
  if (!form.relationship) form.relationship = member.relationship ?? null;
  showMemberPickerInPane.value = false;
}

function unlinkMember() {
  form.member_id = null;
  form.policy_driver_id = null;
}

function addClaim() {
  if (!form.claims) form.claims = [];
  form.claims.push({
    id: `c-${Date.now()}`,
    date: "",
    at_fault: false,
    description: "",
  } as OntarioDriverClaim);
}
function removeClaim(index: number) {
  form.claims.splice(index, 1);
}

function addConviction() {
  if (!form.convictions) form.convictions = [];
  form.convictions.push({
    id: `cv-${Date.now()}`,
    date: "",
    conviction_type: "",
    severity: null,
  } as OntarioDriverConviction);
}
function removeConviction(index: number) {
  form.convictions.splice(index, 1);
}

const SEVERITY_OPTIONS = [
  { label: "Minor", value: "MINOR" },
  { label: "Major", value: "MAJOR" },
  { label: "Criminal", value: "CRIMINAL" },
];

const GENDER_OPTIONS = [
  { label: "Male", value: "Male" },
  { label: "Female", value: "Female" },
  { label: "Non-binary", value: "Non-binary" },
  { label: "Prefer not to say", value: "Prefer not to say" },
];
const MARITAL_OPTIONS = [
  { label: "Single", value: "Single" },
  { label: "Married", value: "Married" },
  { label: "Common-law", value: "Common-law" },
  { label: "Divorced", value: "Divorced" },
  { label: "Widowed", value: "Widowed" },
];
const RELATIONSHIP_OPTIONS = [
  { label: "Self", value: "Self" },
  { label: "Spouse", value: "Spouse" },
  { label: "Child", value: "Child" },
  { label: "Parent", value: "Parent" },
  { label: "Sibling", value: "Sibling" },
  { label: "Other", value: "Other" },
];
const ROLE_OPTIONS = [
  { label: "Principal", value: "principal" },
  { label: "Occasional", value: "occasional" },
  { label: "Excluded", value: "excluded" },
];
const LICENSE_CLASS_OPTIONS = [
  { label: "G1", value: "G1" },
  { label: "G2", value: "G2" },
  { label: "G", value: "G" },
  { label: "M1", value: "M1" },
  { label: "M2", value: "M2" },
  { label: "M", value: "M" },
  { label: "A", value: "A" },
  { label: "B", value: "B" },
  { label: "C", value: "C" },
  { label: "D", value: "D" },
  { label: "E", value: "E" },
  { label: "F", value: "F" },
];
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

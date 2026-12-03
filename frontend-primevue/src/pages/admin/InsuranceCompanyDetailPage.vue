<template>
  <div class="space-y-4">
    <!-- Loading skeleton ----------------------------------------------------->
    <div v-if="loading" class="flex items-center justify-center py-24">
      <i class="pi pi-spin pi-spinner text-3xl text-surface-400" />
    </div>

    <template v-else-if="company">
      <!-- Header ------------------------------------------------------------->
      <header class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex min-w-0 items-center gap-2.5">
          <Button
            icon="pi pi-arrow-left"
            severity="secondary"
            outlined
            size="small"
            aria-label="Back to insurance companies"
            @click="router.push('/admin/insurance-companies')"
          />
          <div class="min-w-0">
            <h2 class="m-0 truncate text-xl font-semibold tracking-tight text-surface-900">
              {{ company.name }}
            </h2>
            <p class="m-0 mt-0.5 text-sm text-surface-500">
              {{ [company.city, company.province].filter(Boolean).join(", ") || "No location set" }}
            </p>
          </div>
        </div>
        <Button
          v-if="canManageInsurers"
          label="Delete Company"
          icon="pi pi-trash"
          severity="danger"
          outlined
          size="small"
          @click="confirmDeleteCompany"
        />
      </header>

      <!-- Tabs -------------------------------------------------------------->
      <Tabs v-model:value="activeTab">
        <TabList>
          <Tab value="contact"> <i class="pi pi-id-card mr-2" />Contact Information </Tab>
          <Tab v-if="canManageCommissions || canManageInsurers" value="agreements">
            <i class="pi pi-file mr-2" />Commission Agreements
            <span
              v-if="activeAgreementsCount > 0"
              class="ml-2 rounded-[2px] border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/35 dark:text-emerald-300"
              >{{ activeAgreementsCount }}</span
            >
          </Tab>
          <Tab v-if="canManageInsurers" value="short-rate">
            <i class="pi pi-table mr-2" />Short Rate Tables
            <span
              v-if="(company.short_rate_tables_count ?? 0) > 0"
              class="ml-2 rounded-[2px] border border-surface-200 bg-surface-100 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-700"
              >{{ company.short_rate_tables_count }}</span
            >
          </Tab>
          <Tab v-if="canManageInsurers" value="auto-offerings">
            <i class="pi pi-car mr-2" />Auto Offerings
            <span
              v-if="company.auto_offerings_configured"
              class="ml-2 rounded-[2px] border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[11px] font-semibold text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/35 dark:text-emerald-300"
              >Configured</span
            >
          </Tab>
        </TabList>

        <TabPanels>
          <!-- ─── Contact Tab ─────────────────────────────────────────────── -->
          <TabPanel value="contact">
            <section class="im-panel mt-2 max-w-3xl overflow-hidden">
              <div class="im-panel-header">
                <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  Company Profile &amp; Contact Information
                </h3>
                <span class="text-xs tabular-nums text-surface-400">
                  <i class="pi pi-calendar mr-1 text-[10px]" />Created: {{ company.created_at || "—" }}
                </span>
              </div>

              <div class="flex flex-col gap-4 p-4">
                <!-- Company name ------------------------------------------->
                <div>
                  <label
                    class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Company Name <span class="text-red-600">*</span>
                  </label>
                  <InputText
                    v-model="editForm.name"
                    class="w-full"
                    size="small"
                    :invalid="formErrors.name"
                    maxlength="200"
                    :disabled="!canManageInsurers"
                  />
                  <small v-if="formErrors.name" class="text-xs text-red-600"
                    >Company name is required</small
                  >
                </div>

                <!-- Address ------------------------------------------------->
                <div class="flex flex-col gap-3">
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >Address Line 1</label
                    >
                    <InputText
                      v-model="editForm.address1"
                      class="w-full"
                      size="small"
                      :disabled="!canManageInsurers"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >Address Line 2</label
                    >
                    <InputText
                      v-model="editForm.address2"
                      class="w-full"
                      size="small"
                      :disabled="!canManageInsurers"
                    />
                  </div>
                </div>

                <!-- City / Province / Postal -------------------------------->
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >City</label
                    >
                    <InputText
                      v-model="editForm.city"
                      class="w-full"
                      size="small"
                      :disabled="!canManageInsurers"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >Province</label
                    >
                    <InputText
                      v-model="editForm.province"
                      class="w-full"
                      size="small"
                      maxlength="2"
                      :disabled="!canManageInsurers"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >Postal Code</label
                    >
                    <InputText
                      v-model="editForm.postal_code"
                      class="w-full tabular-nums"
                      size="small"
                      :disabled="!canManageInsurers"
                    />
                  </div>
                </div>

                <!-- Phones & Emails ---------------------------------------->
                <div class="rounded-[2px] border border-surface-200 p-4">
                  <PhoneEmailEditor
                    v-model:phones="editForm.phones"
                    v-model:emails="editForm.emails"
                    :disabled="!canManageInsurers"
                  />
                </div>

                <!-- Google Contact ------------------------------------------>
                <div class="rounded-[2px] border border-surface-200 p-4">
                  <p
                    class="m-0 mb-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Google Contact
                  </p>
                  <div v-if="loadingGoogle" class="flex justify-center py-4">
                    <ProgressSpinner style="width: 28px; height: 28px" />
                  </div>
                  <div v-else-if="!gcalConnected" class="text-sm">
                    <p class="m-0 mb-2 text-surface-500">
                      Connect your Google account to sync contacts.
                    </p>
                    <Button
                      label="Connect Google Account"
                      icon="pi pi-google"
                      size="small"
                      severity="secondary"
                      outlined
                      @click="router.push('/account-settings?tab=integrations')"
                    />
                  </div>
                  <div v-else-if="linkedContact" class="flex flex-col gap-3">
                    <div class="flex items-center gap-2.5">
                      <Avatar
                        :image="linkedContact.photo_url || undefined"
                        :label="
                          linkedContact.photo_url ? undefined : gcAvatarInitials(linkedContact)
                        "
                        class="shrink-0 rounded-[2px]! border border-surface-200 bg-surface-50! font-bold text-surface-700!"
                      />
                      <div class="min-w-0">
                        <div class="truncate text-sm font-semibold text-surface-900">
                          {{ linkedContact.display_name || "(no name)" }}
                        </div>
                        <div
                          v-if="linkedContact.organization"
                          class="truncate text-xs text-surface-500"
                        >
                          {{ linkedContact.organization }}
                        </div>
                      </div>
                    </div>
                    <div
                      v-if="linkedContact.emails.length"
                      class="truncate text-sm text-surface-700"
                    >
                      {{ linkedContact.emails[0]!.value }}
                    </div>
                    <div
                      v-if="linkedContact.phone_numbers.length"
                      class="text-sm tabular-nums text-surface-700"
                    >
                      {{ linkedContact.phone_numbers[0]!.value }}
                    </div>
                    <div v-if="canManageInsurers">
                      <Button
                        label="Unlink"
                        icon="pi pi-times"
                        size="small"
                        severity="secondary"
                        text
                        @click="unlinkGoogleContact"
                      />
                    </div>
                  </div>
                  <div v-else class="flex flex-col gap-2">
                    <p class="m-0 text-sm text-surface-400">Not linked to a Google contact.</p>
                    <div v-if="canManageInsurers" class="flex flex-wrap gap-2">
                      <Button
                        label="Find & Link"
                        icon="pi pi-search"
                        size="small"
                        outlined
                        @click="primeGoogleSearch"
                      />
                      <Button
                        label="Create in Google"
                        icon="pi pi-plus"
                        size="small"
                        :loading="gcCreateLoading"
                        @click="createGoogleContact"
                      />
                    </div>
                  </div>
                </div>
              </div>

              <!-- Admin action row ---------------------------------------->
              <div
                v-if="canManageInsurers"
                class="flex justify-end gap-2 border-t border-surface-200 bg-surface-50 px-4 py-3"
              >
                <Button label="Reset" text size="small" @click="resetForm" />
                <Button
                  label="Save Changes"
                  icon="pi pi-save"
                  size="small"
                  :loading="saving"
                  @click="saveCompany"
                />
              </div>
            </section>
          </TabPanel>

          <!-- ─── Agreements Tab ──────────────────────────────────────────── -->
          <TabPanel v-if="canManageCommissions || canManageInsurers" value="agreements">
            <section class="im-panel mt-2 overflow-hidden">
              <!-- Toolbar --------------------------------------------------->
              <div class="im-panel-header">
                <Select
                  v-model="activeFilter"
                  :options="filterOptions"
                  option-label="label"
                  option-value="value"
                  class="w-36"
                  size="small"
                />
                <Button
                  v-if="canManageCommissions"
                  label="New Agreement"
                  icon="pi pi-plus"
                  size="small"
                  @click="openCreateAgreement"
                />
              </div>

              <!-- Table ----------------------------------------------------->
              <DataTable
                :value="filteredAgreements"
                :loading="loadingAgreements"
                size="small"
                row-hover
                striped-rows
              >
                <Column header="Policy Type" sortable sort-field="line_of_business_id">
                  <template #body="{ data }: { data: CompanyAgreement }">
                    <span class="text-sm font-semibold text-surface-900">
                      {{ getLobName(data.line_of_business_id) }}
                    </span>
                    <span v-if="data.label" class="ml-1 text-xs text-surface-500"
                      >({{ data.label }})</span
                    >
                  </template>
                </Column>

                <Column header="Rate" sortable sort-field="commission_rate">
                  <template #body="{ data }: { data: CompanyAgreement }">
                    <span class="text-sm font-semibold tabular-nums text-emerald-700">{{
                      formatRate(data.commission_rate)
                    }}</span>
                  </template>
                </Column>

                <Column header="Effective Date" sortable sort-field="effective_date">
                  <template #body="{ data }: { data: CompanyAgreement }">
                    <span class="text-sm tabular-nums text-surface-700">{{
                      formatDate(data.effective_date)
                    }}</span>
                  </template>
                </Column>

                <Column header="End Date">
                  <template #body="{ data }: { data: CompanyAgreement }">
                    <span class="text-sm tabular-nums text-surface-700">{{
                      data.end_date ? formatDate(data.end_date) : "—"
                    }}</span>
                  </template>
                </Column>

                <Column header="Transaction Types">
                  <template #body="{ data }: { data: CompanyAgreement }">
                    <span class="text-sm text-surface-500">{{
                      data.transaction_types || "All"
                    }}</span>
                  </template>
                </Column>

                <Column header="Notes" style="max-width: 200px">
                  <template #body="{ data }: { data: CompanyAgreement }">
                    <span
                      class="block max-w-[200px] overflow-hidden text-ellipsis whitespace-nowrap text-sm text-surface-500"
                      :title="data.notes ?? undefined"
                      >{{ data.notes || "—" }}</span
                    >
                  </template>
                </Column>

                <Column header="Status">
                  <template #body="{ data }: { data: CompanyAgreement }">
                    <Tag
                      :value="agreementStatusMeta(data).label"
                      :severity="agreementStatusMeta(data).severity"
                    />
                  </template>
                </Column>

                <Column v-if="canManageCommissions" header="Actions" style="width: 7rem">
                  <template #body="{ data }: { data: CompanyAgreement }">
                    <div class="flex gap-1">
                      <Button
                        icon="pi pi-pencil"
                        text
                        size="small"
                        severity="secondary"
                        aria-label="Edit commission agreement"
                        v-tooltip.top="'Edit'"
                        @click="openEditAgreement(data)"
                      />
                      <Button
                        icon="pi pi-trash"
                        text
                        size="small"
                        severity="danger"
                        aria-label="Delete commission agreement"
                        v-tooltip.top="'Delete'"
                        @click="confirmDeleteAgreement(data)"
                      />
                    </div>
                  </template>
                </Column>

                <template #empty>
                  <div class="py-10 text-center text-sm text-surface-400">
                    {{ loadingAgreements ? "Loading…" : "No agreements found" }}
                  </div>
                </template>
              </DataTable>
            </section>
          </TabPanel>

          <!-- ─── Short Rate Tables Tab ───────────────────────────────────── -->
          <TabPanel v-if="canManageInsurers" value="short-rate">
            <div class="mt-2">
              <ShortRateTablesPanel
                :insuranceCompanyId="company.id"
                :lobOptions="lobOptions"
                @changed="refreshCompanySummary"
              />
            </div>
          </TabPanel>

          <!-- ─── Auto Offerings Tab ──────────────────────────────────────── -->
          <TabPanel v-if="canManageInsurers" value="auto-offerings">
            <div class="mt-2">
              <AutoCarrierOfferingMatrixPanel
                :company-id="company.id"
                @saved="onAutoOfferingsSaved"
              />
            </div>
          </TabPanel>
        </TabPanels>
      </Tabs>
    </template>

    <!-- ─── Not found ──────────────────────────────────────────────────────── -->
    <div v-else class="im-panel py-24 text-center text-sm text-surface-400">Company not found.</div>

    <!-- ─── Company Delete Confirm ─────────────────────────────────────────── -->
    <ConfirmDialog group="company-delete" />

    <!-- ─── Find & Link Google Contact dialog ──────────────────────────────── -->
    <Dialog
      v-model:visible="gcFindVisible"
      header="Find Google Contact"
      modal
      :style="{ width: '480px', maxWidth: '95vw' }"
    >
      <div class="flex flex-col gap-3">
        <div class="flex gap-2">
          <InputText
            v-model="gcFindQuery"
            placeholder="Search Google contacts…"
            size="small"
            class="flex-1"
            @keyup.enter="searchGoogleContacts"
          />
          <Button
            icon="pi pi-search"
            size="small"
            aria-label="Search Google contacts"
            :loading="gcFindLoading"
            @click="searchGoogleContacts"
          />
        </div>
        <div v-if="gcFindLoading" class="flex justify-center py-6">
          <ProgressSpinner style="width: 28px; height: 28px" />
        </div>
        <div
          v-else-if="gcFindSearched && !gcFindResults.length"
          class="py-4 text-center text-sm text-surface-400"
        >
          No matches found
        </div>
        <div v-else class="flex max-h-72 flex-col gap-1 overflow-y-auto">
          <button
            v-for="c in gcFindResults"
            :key="c.id"
            type="button"
            class="flex cursor-pointer items-center gap-2.5 rounded-[2px] border bg-surface-0 p-2 text-left transition-colors"
            :class="
              gcFindSelected?.id === c.id
                ? 'border-primary bg-surface-50'
                : 'border-surface-200 hover:border-surface-300'
            "
            @click="gcFindSelected = c"
          >
            <Avatar
              :image="c.photo_url || undefined"
              :label="c.photo_url ? undefined : gcAvatarInitials(c)"
              class="shrink-0 rounded-[2px]! border border-surface-200 bg-surface-50! text-xs font-bold text-surface-700!"
            />
            <div class="min-w-0">
              <div class="truncate text-sm font-semibold text-surface-900">
                {{ c.display_name || "(no name)" }}
              </div>
              <div class="truncate text-xs text-surface-500">
                {{ c.emails[0]?.value || c.phone_numbers[0]?.value || "" }}
              </div>
            </div>
          </button>
        </div>
      </div>
      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          size="small"
          @click="gcFindVisible = false"
        />
        <Button
          label="Link"
          size="small"
          :disabled="!gcFindSelected"
          :loading="gcLinkLoading"
          @click="confirmGoogleLink"
        />
      </template>
    </Dialog>

    <!-- ─── Agreement Create / Edit Dialog ─────────────────────────────────── -->
    <Dialog
      v-model:visible="agreementDialogVisible"
      :header="editingAgreement?.id ? 'Edit Agreement' : 'New Agreement'"
      modal
      :style="{ width: '38rem' }"
      :draggable="false"
    >
      <div v-if="editingAgreement" class="mt-1 flex flex-col gap-4">
        <Message
          v-if="agreementError"
          severity="error"
          :closable="true"
          @close="agreementError = ''"
        >
          {{ agreementError }}
        </Message>

        <!-- LOB -->
        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Line of Business <span class="text-red-600">*</span>
          </label>
          <Select
            v-model="editingAgreement.line_of_business_id"
            :options="linesOfBusiness"
            option-label="name"
            option-value="id"
            placeholder="Select a line of business"
            size="small"
            class="w-full"
            :invalid="!editingAgreement.line_of_business_id && agreementTouched"
          />
        </div>

        <!-- Label -->
        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Label</label
          >
          <InputText
            v-model="editingAgreement.label"
            size="small"
            class="w-full"
            placeholder="e.g. Standard, Fleet-5+"
          />
          <small class="text-xs text-surface-400"
            >Recommended when you have multiple rates for the same LOB</small
          >
        </div>

        <!-- Commission Rate -->
        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Commission Rate (%) <span class="text-red-600">*</span>
          </label>
          <div class="relative">
            <InputText
              v-model="editingAgreement.commission_rate_display"
              type="number"
              step="0.01"
              min="0"
              max="100"
              size="small"
              class="w-full pr-8 tabular-nums"
              :invalid="agreementTouched && !editingAgreement.commission_rate_display"
            />
            <span
              class="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-sm text-surface-400"
              >%</span
            >
          </div>
        </div>

        <!-- Dates -->
        <div class="grid grid-cols-2 gap-3">
          <div>
            <label
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Effective Date <span class="text-red-600">*</span>
            </label>
            <InputText
              v-model="editingAgreement.effective_date"
              type="date"
              size="small"
              class="w-full"
              :invalid="agreementTouched && !editingAgreement.effective_date"
            />
          </div>
          <div>
            <label
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >End Date</label
            >
            <InputText v-model="editingAgreement.end_date" type="date" size="small" class="w-full" />
          </div>
        </div>

        <!-- Transaction Types -->
        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Transaction Types</label
          >
          <InputText
            v-model="editingAgreement.transaction_types"
            size="small"
            class="w-full"
            placeholder="NBS, RWL, or NBS,RWL"
          />
          <small class="text-xs text-surface-400">Leave empty for all transaction types</small>
        </div>

        <!-- Notes -->
        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Notes</label
          >
          <Textarea v-model="editingAgreement.notes" class="w-full" rows="3" auto-resize />
        </div>
      </div>

      <template #footer>
        <Button label="Cancel" text size="small" @click="closeAgreementDialog" />
        <Button
          :label="editingAgreement?.id ? 'Save Changes' : 'Save Agreement'"
          size="small"
          :loading="savingAgreement"
          @click="() => saveAgreement()"
        />
      </template>
    </Dialog>

    <!-- ─── Conflict Info Dialog ────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="conflictDialogVisible"
      header="Other Agreements for This Line of Business"
      modal
      :style="{ width: '44rem' }"
      :draggable="false"
    >
      <div class="mt-1 flex flex-col gap-3">
        <Message severity="info" :closable="false">
          The following agreements already cover the same date range and line of business. Multiple
          rates are intentional — each policy is assigned its own agreement at creation, so
          different clients can have different negotiated rates.
        </Message>

        <div
          v-for="conflict in conflictResults"
          :key="conflict.id"
          class="flex items-start justify-between rounded-[2px] border border-surface-200 bg-surface-0 p-3.5"
        >
          <div>
            <p class="m-0 text-sm font-semibold text-surface-900">
              {{ getLobName(conflict.line_of_business_id) }}
              <span v-if="conflict.label" class="font-normal text-surface-500"
                >({{ conflict.label }})</span
              >
            </p>
            <p class="m-0 text-sm tabular-nums text-surface-700">
              Rate: {{ formatRate(conflict.commission_rate) }}
            </p>
            <p class="m-0 text-xs tabular-nums text-surface-400">
              {{ formatDate(conflict.effective_date) }} →
              {{ conflict.end_date ? formatDate(conflict.end_date) : "Ongoing" }}
            </p>
          </div>
          <Tag value="Existing" severity="info" />
        </div>
      </div>

      <template #footer>
        <Button
          label="Cancel"
          text
          size="small"
          :disabled="savingAgreement"
          @click="conflictDialogVisible = false"
        />
        <Button
          label="Save Anyway"
          size="small"
          :loading="savingAgreement"
          :disabled="savingAgreement"
          @click="saveAgreement(true)"
        />
      </template>
    </Dialog>

    <!-- ─── Agreement Delete Confirm ────────────────────────────────────────── -->
    <ConfirmDialog group="agreement-delete" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import Button from "primevue/button";
import Tag from "primevue/tag";
import Message from "primevue/message";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import ConfirmDialog from "primevue/confirmdialog";
import Avatar from "primevue/avatar";
import ProgressSpinner from "primevue/progressspinner";

import {
  insuranceCompaniesApi,
  type InsuranceCompany,
  type PhoneEntry,
  type EmailEntry,
} from "@/services/insuranceCompaniesApi";
import {
  commissionsApi,
  type CompanyAgreement,
  type LineOfBusiness,
} from "@/services/commissionsApi";
import PhoneEmailEditor from "@/components/ui/PhoneEmailEditor.vue";
import { useAuthStore } from "@/stores/auth";
import ShortRateTablesPanel from "@/components/insurance/ShortRateTablesPanel.vue";
import AutoCarrierOfferingMatrixPanel from "./AutoCarrierOfferingMatrixPanel.vue";
import { googleContactsApi, type GoogleContact } from "@/services/googleContactsApi";
import { googleCalendarApi } from "@/services/googleCalendarApi";
import { fmtDateShort, todayAppDateIso } from "@/utils/datetime";

import { usePageTab } from "@/composables/usePageTab";

// ─── Setup ────────────────────────────────────────────────────────────────────

const route = useRoute();
const router = useRouter();
const toast = useToast();
const confirm = useConfirm();
const authStore = useAuthStore();
const { setTabTitle } = usePageTab();

const canManageInsurers = computed(
  () =>
    authStore.isAdmin ||
    (typeof authStore.hasPermission === "function"
      ? authStore.hasPermission("insurers.manage")
      : false),
);
const canManageCommissions = computed(
  () =>
    authStore.isAdmin ||
    (typeof authStore.hasPermission === "function"
      ? authStore.hasPermission("commissions.manage")
      : false),
);
const companyId = computed(() => Number(route.params.id));
const hasValidCompanyId = computed(() => Number.isInteger(companyId.value) && companyId.value > 0);

// ─── Company state ────────────────────────────────────────────────────────────

const company = ref<InsuranceCompany | null>(null);
const loading = ref(false);
const saving = ref(false);
const VALID_DETAIL_TABS = new Set(["contact", "agreements", "short-rate", "auto-offerings"]);
const initialTabParam = typeof route.query.tab === "string" ? route.query.tab : "";
const activeTab = ref(VALID_DETAIL_TABS.has(initialTabParam) ? initialTabParam : "contact");

watch(
  () => route.query.tab,
  (tab) => {
    if (typeof tab === "string" && VALID_DETAIL_TABS.has(tab)) {
      activeTab.value = tab;
    }
  },
);

const editForm = ref<{
  name: string;
  address1: string;
  address2: string;
  city: string;
  province: string;
  postal_code: string;
  phones: PhoneEntry[];
  emails: EmailEntry[];
}>({
  name: "",
  address1: "",
  address2: "",
  city: "",
  province: "",
  postal_code: "",
  phones: [],
  emails: [],
});

const formErrors = ref({ name: false });

// ─── Agreement state ──────────────────────────────────────────────────────────

const agreements = ref<CompanyAgreement[]>([]);
const linesOfBusiness = ref<LineOfBusiness[]>([]);
const loadingAgreements = ref(false);
const activeFilter = ref<"active" | "scheduled" | "all" | "expired">("active");

const filterOptions = [
  { label: "Active", value: "active" },
  { label: "Scheduled", value: "scheduled" },
  { label: "Expired", value: "expired" },
  { label: "All", value: "all" },
];

const agreementDialogVisible = ref(false);
const savingAgreement = ref(false);
const agreementError = ref("");
const agreementTouched = ref(false);
const conflictDialogVisible = ref(false);
const conflictResults = ref<CompanyAgreement[]>([]);

// editingAgreement stores the display-form version (commission_rate in %)
const editingAgreement = ref<{
  id?: number;
  insurance_company_id: number;
  line_of_business_id: number | null;
  label: string;
  commission_rate_display: string;
  effective_date: string;
  end_date: string;
  transaction_types: string;
  notes: string;
} | null>(null);

// ─── Computed ─────────────────────────────────────────────────────────────────

function getAgreementStatus(
  agreement: CompanyAgreement,
  today = todayAppDateIso(),
): "active" | "scheduled" | "expired" {
  if (agreement.effective_date > today) return "scheduled";
  if (agreement.end_date && agreement.end_date < today) return "expired";
  return "active";
}

function agreementStatusMeta(agreement: CompanyAgreement): {
  label: string;
  severity: "success" | "info" | "secondary";
} {
  const status = getAgreementStatus(agreement);
  if (status === "active") return { label: "Active", severity: "success" };
  if (status === "scheduled") return { label: "Scheduled", severity: "info" };
  return { label: "Expired", severity: "secondary" };
}

const filteredAgreements = computed(() => {
  const today = todayAppDateIso();
  if (activeFilter.value === "all") return agreements.value;
  return agreements.value.filter((a) => getAgreementStatus(a, today) === activeFilter.value);
});

const activeAgreementsCount = computed(() => {
  const today = todayAppDateIso();
  return agreements.value.filter((a) => getAgreementStatus(a, today) === "active").length;
});

const lobOptions = computed(() =>
  linesOfBusiness.value.map((l) => ({ label: l.name, value: l.id })),
);

// ─── Load ─────────────────────────────────────────────────────────────────────

async function load() {
  if (!hasValidCompanyId.value) {
    company.value = null;
    return;
  }
  loading.value = true;
  try {
    const data = await insuranceCompaniesApi.get(companyId.value);
    company.value = data;
    setTabTitle(data.name);
    setEditForm(data);
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load company",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
}

async function refreshCompanySummary() {
  if (!hasValidCompanyId.value) return;
  try {
    company.value = await insuranceCompaniesApi.get(companyId.value);
  } catch {
    /* non-critical summary refresh */
  }
}

function onAutoOfferingsSaved(isConfigured: boolean) {
  if (company.value) {
    company.value = { ...company.value, auto_offerings_configured: isConfigured };
  }
}

async function loadAgreements() {
  if (!hasValidCompanyId.value) return;
  loadingAgreements.value = true;
  try {
    agreements.value = await commissionsApi.getAgreements({
      insurance_company_id: companyId.value,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load agreements",
      life: 4000,
    });
    agreements.value = [];
  } finally {
    loadingAgreements.value = false;
  }
}

onMounted(async () => {
  if (!hasValidCompanyId.value) return;
  await load();
  if (!company.value) return;
  await Promise.all([
    canManageCommissions.value || canManageInsurers.value ? loadAgreements() : Promise.resolve(),
    commissionsApi
      .getLinesOfBusiness()
      .then((v) => {
        linesOfBusiness.value = v;
      })
      .catch(() => {
        linesOfBusiness.value = [];
      }),
    checkGcalStatus().then(loadLinkedContact),
  ]);
});

// ─── Google Contact sync ──────────────────────────────────────────────────────
const gcalConnected = ref(false);
const linkedContact = ref<GoogleContact | null>(null);
const loadingGoogle = ref(false);
const gcFindVisible = ref(false);
const gcFindQuery = ref("");
const gcFindLoading = ref(false);
const gcFindResults = ref<GoogleContact[]>([]);
const gcFindSelected = ref<GoogleContact | null>(null);
const gcFindSearched = ref(false);
const gcLinkLoading = ref(false);
const gcCreateLoading = ref(false);

function gcAvatarInitials(c: GoogleContact | null): string {
  const name = (c?.display_name || `${c?.given_name ?? ""} ${c?.family_name ?? ""}`).trim();
  return (
    name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((p) => p[0]!.toUpperCase())
      .join("") || "?"
  );
}

async function checkGcalStatus() {
  try {
    const cached = localStorage.getItem("gcal_state");
    if (cached) {
      const { connected } = JSON.parse(cached);
      gcalConnected.value = !!connected;
    }
    const r = await googleCalendarApi.getStatus();
    gcalConnected.value = r.data.data.connected;
  } catch {
    /* non-critical */
  }
}

async function loadLinkedContact() {
  if (!gcalConnected.value) {
    linkedContact.value = null;
    return;
  }
  loadingGoogle.value = true;
  try {
    const r = await googleContactsApi.byCompany(companyId.value);
    linkedContact.value = r.data.data;
  } catch {
    linkedContact.value = null;
  } finally {
    loadingGoogle.value = false;
  }
}

function primeGoogleSearch() {
  gcFindQuery.value = company.value?.name ?? "";
  gcFindResults.value = [];
  gcFindSelected.value = null;
  gcFindSearched.value = false;
  gcFindVisible.value = true;
  if (gcFindQuery.value) void searchGoogleContacts();
}

async function searchGoogleContacts() {
  gcFindLoading.value = true;
  gcFindSearched.value = false;
  try {
    const r = await googleContactsApi.list({ search: gcFindQuery.value, per_page: 20 });
    gcFindResults.value = r.data?.data?.contacts ?? [];
    gcFindSearched.value = true;
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to search Google Contacts",
      life: 3000,
    });
  } finally {
    gcFindLoading.value = false;
  }
}

async function confirmGoogleLink() {
  if (!gcFindSelected.value) return;
  gcLinkLoading.value = true;
  try {
    await googleContactsApi.linkCompany(gcFindSelected.value.id, companyId.value);
    gcFindVisible.value = false;
    await loadLinkedContact();
    toast.add({
      severity: "success",
      summary: "Linked",
      detail: "Google contact linked",
      life: 2500,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to link Google contact",
      life: 3000,
    });
  } finally {
    gcLinkLoading.value = false;
  }
}

async function unlinkGoogleContact() {
  if (!linkedContact.value) return;
  try {
    await googleContactsApi.unlink(linkedContact.value.id);
    linkedContact.value = null;
    toast.add({
      severity: "success",
      summary: "Unlinked",
      detail: "Google contact unlinked",
      life: 2500,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to unlink Google contact",
      life: 3000,
    });
  }
}

async function createGoogleContact() {
  if (!company.value) return;
  gcCreateLoading.value = true;
  try {
    await googleContactsApi.createAndLinkCompany({
      company_id: company.value.id,
      phones: (company.value.phones ?? [])
        .filter((p) => p.number.trim())
        .map((p) => ({ value: p.number, type: p.type })),
      emails: (company.value.emails ?? [])
        .filter((e) => e.email.trim())
        .map((e) => ({ value: e.email, type: e.type })),
    });
    await loadLinkedContact();
    toast.add({
      severity: "success",
      summary: "Created",
      detail: "Google contact created and linked",
      life: 3000,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to create Google contact",
      life: 4000,
    });
  } finally {
    gcCreateLoading.value = false;
  }
}

// ─── Company save / delete ────────────────────────────────────────────────────

function setEditForm(data: InsuranceCompany) {
  editForm.value = {
    name: data.name,
    address1: data.address1 ?? "",
    address2: data.address2 ?? "",
    city: data.city ?? "",
    province: data.province ?? "",
    postal_code: data.postal_code ?? "",
    phones: (data.phones ?? []).map((p) => ({ ...p })),
    emails: (data.emails ?? []).map((e) => ({ ...e })),
  };
  formErrors.value.name = false;
}

function resetForm() {
  if (company.value) setEditForm(company.value);
}

function extractApiError(err: unknown, fallback: string): string {
  const data = (
    err as {
      response?: {
        data?: { error?: string; message?: string; detail?: string | Array<{ msg?: string }> };
      };
    }
  )?.response?.data;
  if (data?.error) return data.error;
  if (data?.message) return data.message;
  if (Array.isArray(data?.detail)) {
    const joined = data.detail
      .map((item) => item?.msg)
      .filter(Boolean)
      .join("; ");
    if (joined) return joined;
  } else if (typeof data?.detail === "string" && data.detail) {
    return data.detail;
  }
  return fallback;
}

async function saveCompany() {
  formErrors.value.name = !editForm.value.name.trim();
  if (formErrors.value.name) return;
  const pv = editForm.value.province.trim().toUpperCase();
  if (pv.length > 2) {
    toast.add({
      severity: "error",
      summary: "Validation Error",
      detail: "Province must be at most 2 characters",
      life: 4000,
    });
    return;
  }
  saving.value = true;
  try {
    const a1 = editForm.value.address1.trim();
    const a2 = editForm.value.address2.trim();
    const ct = editForm.value.city.trim();
    const pc = editForm.value.postal_code.trim();
    const updated = await insuranceCompaniesApi.update(companyId.value, {
      name: editForm.value.name.trim(),
      address1: a1 || null,
      address2: a2 || null,
      city: ct || null,
      province: pv || null,
      postal_code: pc || null,
      phones: editForm.value.phones.filter((p) => p.number.trim()),
      emails: editForm.value.emails.filter((e) => e.email.trim()),
    });
    company.value = updated;
    setTabTitle(updated.name);
    setEditForm(updated);
    toast.add({ severity: "success", summary: "Saved", detail: "Company updated", life: 3000 });
  } catch (err: unknown) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: extractApiError(err, "Failed to save"),
      life: 4000,
    });
  } finally {
    saving.value = false;
  }
}

function confirmDeleteCompany() {
  confirm.require({
    group: "company-delete",
    header: "Delete Company",
    message: `Are you sure you want to delete "${company.value?.name}"? This cannot be undone.`,
    icon: "pi pi-exclamation-triangle",
    rejectLabel: "Cancel",
    acceptLabel: "Delete",
    acceptClass: "p-button-danger",
    accept: deleteCompany,
  });
}

async function deleteCompany() {
  try {
    await insuranceCompaniesApi.delete(companyId.value);
    toast.add({ severity: "success", summary: "Deleted", detail: "Company deleted", life: 3000 });
    router.push("/admin/insurance-companies");
  } catch (err: unknown) {
    const msg = extractApiError(err, "Cannot delete this company");
    toast.add({ severity: "error", summary: "Cannot Delete", detail: msg, life: 5000 });
  }
}

// ─── Agreement CRUD ───────────────────────────────────────────────────────────

function openCreateAgreement() {
  editingAgreement.value = {
    insurance_company_id: companyId.value,
    line_of_business_id: null,
    label: "",
    commission_rate_display: "12.5",
    effective_date: todayAppDateIso(),
    end_date: "",
    transaction_types: "",
    notes: "",
  };
  agreementError.value = "";
  agreementTouched.value = false;
  conflictResults.value = [];
  agreementDialogVisible.value = true;
}

function openEditAgreement(agreement: CompanyAgreement) {
  editingAgreement.value = {
    id: agreement.id,
    insurance_company_id: agreement.insurance_company_id,
    line_of_business_id: agreement.line_of_business_id,
    label: agreement.label ?? "",
    commission_rate_display: (agreement.commission_rate * 100).toFixed(2),
    effective_date: agreement.effective_date ?? "",
    end_date: agreement.end_date ?? "",
    transaction_types: agreement.transaction_types ?? "",
    notes: agreement.notes ?? "",
  };
  agreementError.value = "";
  agreementTouched.value = false;
  conflictResults.value = [];
  agreementDialogVisible.value = true;
}

function closeAgreementDialog() {
  agreementDialogVisible.value = false;
  editingAgreement.value = null;
  conflictResults.value = [];
  agreementError.value = "";
}

function validateAgreementForm(): boolean {
  agreementTouched.value = true;
  if (!editingAgreement.value) return false;
  if (!editingAgreement.value.line_of_business_id) {
    agreementError.value = "Line of Business is required";
    return false;
  }
  const rawRate = editingAgreement.value.commission_rate_display.trim();
  const parsedRate = Number(rawRate);
  if (!rawRate || !Number.isFinite(parsedRate) || parsedRate < 0 || parsedRate > 100) {
    agreementError.value = "Commission Rate must be between 0 and 100%";
    return false;
  }
  if (!editingAgreement.value.effective_date) {
    agreementError.value = "Effective Date is required";
    return false;
  }
  if (
    editingAgreement.value.end_date &&
    editingAgreement.value.end_date < editingAgreement.value.effective_date
  ) {
    agreementError.value = "End Date cannot be earlier than Effective Date";
    return false;
  }
  agreementError.value = "";
  return true;
}

async function saveAgreement(ignoreConflicts = false) {
  if (savingAgreement.value) return;
  if (!validateAgreementForm() || !editingAgreement.value) return;

  savingAgreement.value = true;
  try {
    // Check for conflicts first (unless already confirmed)
    if (!ignoreConflicts) {
      const _ed = editingAgreement.value.end_date;
      const _tt = editingAgreement.value.transaction_types;
      const _xid = editingAgreement.value.id;
      const conflictRes = await commissionsApi.checkConflicts({
        insurance_company_id: editingAgreement.value.insurance_company_id,
        line_of_business_id: editingAgreement.value.line_of_business_id!,
        effective_date: editingAgreement.value.effective_date,
        ...(_ed ? { end_date: _ed } : {}),
        ...(_tt ? { transaction_types: _tt } : {}),
        ...(_xid !== undefined ? { exclude_agreement_id: _xid } : {}),
      });
      if (conflictRes.conflicts && conflictRes.conflicts.length > 0) {
        conflictResults.value = conflictRes.conflicts;
        conflictDialogVisible.value = true;
        return;
      }
    }

    conflictDialogVisible.value = false;

    if (editingAgreement.value.id) {
      await commissionsApi.updateAgreement(editingAgreement.value.id, {
        insurance_company_id: editingAgreement.value.insurance_company_id,
        line_of_business_id: editingAgreement.value.line_of_business_id!,
        label: editingAgreement.value.label.trim() || null,
        commission_rate: Number(editingAgreement.value.commission_rate_display.trim()) / 100,
        effective_date: editingAgreement.value.effective_date,
        end_date: editingAgreement.value.end_date || null,
        transaction_types: editingAgreement.value.transaction_types.trim() || null,
        notes: editingAgreement.value.notes.trim() || null,
        check_conflicts: false,
      });
      toast.add({ severity: "success", summary: "Saved", detail: "Agreement updated", life: 3000 });
    } else {
      await commissionsApi.createAgreement({
        insurance_company_id: editingAgreement.value.insurance_company_id,
        line_of_business_id: editingAgreement.value.line_of_business_id!,
        label: editingAgreement.value.label.trim() || null,
        commission_rate: Number(editingAgreement.value.commission_rate_display.trim()) / 100,
        effective_date: editingAgreement.value.effective_date,
        end_date: editingAgreement.value.end_date || null,
        transaction_types: editingAgreement.value.transaction_types.trim() || null,
        notes: editingAgreement.value.notes.trim() || null,
        priority: 1,
        check_conflicts: false,
        auto_close_previous: false,
      });
      toast.add({
        severity: "success",
        summary: "Created",
        detail: "Agreement created",
        life: 3000,
      });
    }
    closeAgreementDialog();
    void loadAgreements();
  } catch (err: unknown) {
    agreementError.value = extractApiError(err, "Failed to save agreement");
  } finally {
    savingAgreement.value = false;
  }
}

function confirmDeleteAgreement(agreement: CompanyAgreement) {
  const name = agreement.label
    ? `${getLobName(agreement.line_of_business_id)} (${agreement.label})`
    : getLobName(agreement.line_of_business_id);
  confirm.require({
    group: "agreement-delete",
    header: "Delete Agreement",
    message: `Delete the "${name}" agreement? This cannot be undone.`,
    icon: "pi pi-exclamation-triangle",
    rejectLabel: "Cancel",
    acceptLabel: "Delete",
    acceptClass: "p-button-danger",
    accept: () => deleteAgreement(agreement),
  });
}

async function deleteAgreement(agreement: CompanyAgreement) {
  try {
    await commissionsApi.deleteAgreement(agreement.id);
    agreements.value = agreements.value.filter((a) => a.id !== agreement.id);
    toast.add({ severity: "success", summary: "Deleted", detail: "Agreement deleted", life: 3000 });
  } catch (err: unknown) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: extractApiError(err, "Failed to delete agreement"),
      life: 4000,
    });
  }
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function getLobName(lobId: number): string {
  return linesOfBusiness.value.find((l) => l.id === lobId)?.name ?? "Unknown";
}

function formatRate(rate: number): string {
  return `${(rate * 100).toFixed(2)}%`;
}

const formatDate = fmtDateShort;
</script>

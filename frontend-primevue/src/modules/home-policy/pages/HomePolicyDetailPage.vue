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
            {{ policyTypeLabel }}
            <span v-if="mainPolicy?.insurance_company"> · {{ mainPolicy.insurance_company }}</span>
            <span v-else-if="policy.insurer_name"> · {{ policy.insurer_name }}</span>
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
          @click="router.push(`/home-policies/${policy.id}/assets`)"
        />
        <Button
          v-if="policy.policy_status === 'quote'"
          icon="pi pi-check"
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
            icon="pi pi-list-check"
            label="Make a Change"
            size="small"
            @click="router.push(`/home-policies/${policy.id}/change`)"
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
            {{ mainPolicy?.start_date ?? policy.start_date ?? "—" }}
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
          <p class="text-2xl font-bold text-primary m-0 mt-1">{{ premiumDisplay }}</p>
        </template>
      </Card>
    </div>

    <!-- Policy Information | Property | Coverage -->
    <Tabs v-model:value="activeTab" class="mb-4">
      <TabList>
        <Tab value="policy-information">Policy Information</Tab>
        <Tab value="property">Property</Tab>
        <Tab value="coverage">Coverage</Tab>
      </TabList>

      <TabPanels>
        <!-- Policy Information -->
        <TabPanel value="policy-information" class="pt-4">
          <PolicyInformationPanel
            :policy="mainPolicy"
            :account="account"
            :members="members"
            :line-of-business-id="mainPolicy?.line_of_business_id ?? null"
            readonly
            @saved="mainPolicy = $event"
          />
        </TabPanel>

        <!-- Property -->
        <TabPanel value="property" class="pt-4">
          <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
            <!-- Risk location -->
            <Card>
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                  >Risk Location</span
                >
              </template>
              <template #content>
                <div
                  v-if="!detail?.risk_address && !detail?.year_built"
                  class="text-sm text-surface-400 py-2"
                >
                  No property details yet.
                </div>
                <div v-else class="space-y-2 text-sm">
                  <div v-if="detail?.risk_address" class="text-surface-900 font-semibold">
                    {{ detail.risk_address
                    }}<span v-if="detail.risk_city">, {{ detail.risk_city }}</span>
                    <span v-if="detail.risk_province"> {{ detail.risk_province }}</span>
                    <span v-if="detail.risk_postal_code"> {{ detail.risk_postal_code }}</span>
                  </div>
                  <div class="grid grid-cols-2 gap-x-4 gap-y-1 mt-2">
                    <template v-if="detail?.year_built">
                      <span class="text-surface-500">Year Built</span>
                      <span class="text-surface-700">{{ detail.year_built }}</span>
                    </template>
                    <template v-if="detail?.construction_type">
                      <span class="text-surface-500">Construction</span>
                      <span class="text-surface-700 capitalize">{{
                        detail.construction_type
                      }}</span>
                    </template>
                    <template v-if="detail?.roof_type">
                      <span class="text-surface-500">Roof</span>
                      <span class="text-surface-700">{{
                        detail.roof_type.replace(/_/g, " ")
                      }}</span>
                    </template>
                    <template v-if="detail?.roof_year">
                      <span class="text-surface-500">Roof Updated</span>
                      <span class="text-surface-700">{{ detail.roof_year }}</span>
                    </template>
                    <template v-if="detail?.square_footage">
                      <span class="text-surface-500">Square Footage</span>
                      <span class="text-surface-700"
                        >{{ detail.square_footage.toLocaleString() }} sq ft</span
                      >
                    </template>
                  </div>
                </div>
              </template>
            </Card>

            <!-- Mortgagee -->
            <Card v-if="detail?.mortgagee_name">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                  >Mortgagee / Loss Payee</span
                >
              </template>
              <template #content>
                <p class="text-sm font-semibold text-surface-900 m-0">
                  {{ detail.mortgagee_name }}
                </p>
                <p v-if="detail.mortgagee_address" class="text-sm text-surface-500 m-0 mt-0.5">
                  {{ detail.mortgagee_address }}
                </p>
              </template>
            </Card>
          </div>
        </TabPanel>

        <!-- Coverage -->
        <TabPanel value="coverage" class="pt-4">
          <Card class="mb-4">
            <template #title>
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                >Coverage</span
              >
            </template>
            <template #content>
              <div v-if="!detail" class="text-sm text-surface-400 py-2">
                No coverage data yet.
                <Button
                  label="Add Coverage"
                  size="small"
                  text
                  class="ml-2"
                  @click="router.push(`/home-policies/${policy.id}/change`)"
                />
              </div>
              <div v-else class="space-y-2">
                <div v-if="detail.dwelling_limit != null" class="flex justify-between text-sm">
                  <span class="text-surface-500">Dwelling</span>
                  <span class="font-semibold text-surface-900">{{
                    fmtCurrency(detail.dwelling_limit)
                  }}</span>
                </div>
                <div v-if="detail.improvements_limit != null" class="flex justify-between text-sm">
                  <span class="text-surface-500">Improvements &amp; Betterments</span>
                  <span class="font-semibold text-surface-900">{{
                    fmtCurrency(detail.improvements_limit)
                  }}</span>
                </div>
                <div v-if="detail.contents_limit != null" class="flex justify-between text-sm">
                  <span class="text-surface-500">Contents</span>
                  <span class="font-semibold text-surface-900">{{
                    fmtCurrency(detail.contents_limit)
                  }}</span>
                </div>
                <div v-if="detail.liability_limit != null" class="flex justify-between text-sm">
                  <span class="text-surface-500">Liability</span>
                  <span class="font-semibold text-surface-900">{{
                    fmtCurrency(detail.liability_limit)
                  }}</span>
                </div>
                <div v-if="detail.additional_living != null" class="flex justify-between text-sm">
                  <span class="text-surface-500">Additional Living Expense</span>
                  <span class="font-semibold text-surface-900">{{
                    fmtCurrency(detail.additional_living)
                  }}</span>
                </div>
                <div
                  v-if="detail.all_peril_deductible != null"
                  class="flex justify-between text-sm border-t border-surface-100 pt-2 mt-2"
                >
                  <span class="text-surface-500">All-Peril Deductible</span>
                  <span class="text-surface-700">{{
                    fmtCurrency(detail.all_peril_deductible)
                  }}</span>
                </div>
                <div class="flex justify-between text-sm">
                  <span class="text-surface-500">Contents Coverage</span>
                  <span class="text-surface-700">{{
                    detail.all_risk_contents ? "All Risk" : "Named Perils"
                  }}</span>
                </div>
              </div>
            </template>
          </Card>

          <!-- Endorsements -->
          <Card v-if="detail?.endorsements?.length">
            <template #title>
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                >Endorsements</span
              >
            </template>
            <template #content>
              <div class="flex flex-wrap gap-2">
                <div
                  v-for="e in detail.endorsements"
                  :key="e.code"
                  class="flex flex-col items-start rounded-lg border border-surface-200 px-3 py-2 text-xs"
                >
                  <span class="font-semibold text-surface-900">{{ e.label }}</span>
                  <span v-if="e.limit != null" class="text-surface-500"
                    >Limit: {{ fmtCurrency(e.limit) }}</span
                  >
                  <span v-if="e.deductible != null" class="text-surface-500"
                    >Ded: {{ fmtCurrency(e.deductible) }}</span
                  >
                </div>
              </div>
            </template>
          </Card>
        </TabPanel>
      </TabPanels>
    </Tabs>

    <!-- Transaction history -->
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

    <!-- Pending Changes -->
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
          <Column header="Summary">
            <template #body="{ data }">
              <ul
                v-if="data.change_summary?.length"
                class="text-xs text-surface-700 m-0 pl-4 space-y-0.5"
              >
                <li v-for="(c, i) in data.change_summary" :key="i">
                  <span class="font-semibold">{{ c.field }}:</span> {{ c.before }} → {{ c.after }}
                </li>
              </ul>
              <span v-else class="text-sm text-surface-400">—</span>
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
                  @click="router.push(`/home-policies/${policy!.id}/change?editLogId=${data.id}`)"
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

      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Notes</label
        >
        <InputText v-model="draftBindNotes" placeholder="Optional notes" class="w-full" />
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

  <!-- Issue Policy dialog -->
  <Dialog
    v-model:visible="showIssueDialog"
    header="Issue Policy"
    :style="{ width: '520px' }"
    modal
    @hide="resetIssue"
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
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Billing Type</label
          >
          <Select
            v-model="issueBillingType"
            :options="[
              { label: 'Direct Bill', value: 'company_bill' },
              { label: 'Agency Bill', value: 'agency_bill' },
            ]"
            option-label="label"
            option-value="value"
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
import Dialog from "primevue/dialog";
import Select from "primevue/select";
import DatePicker from "primevue/datepicker";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import ProgressSpinner from "primevue/progressspinner";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import {
  homeApi,
  POLICY_TYPES,
  type HomePolicy,
  type HomePolicyDetail,
  type BindQuotePayload,
  type HomePolicyChangeLog,
} from "@/services/homePolicyApi";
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

const policy = ref<HomePolicy | null>(null);
const mainPolicy = ref<Policy | null>(null);
const account = ref<Account | null>(null);
const members = ref<AccountMember[]>([]);
const loading = ref(true);
const eventsLoading = ref(true);
const events = ref<PolicyEvent[]>([]);
const changeLogs = ref<HomePolicyChangeLog[]>([]);
const showGenerateDialog = ref(false);
const activeTab = ref("policy-information");

// ── Bind-draft dialog state ────────────────────────────────────────────────
const showBindDialog = ref(false);
const binding = ref(false);
const bindingLog = ref<HomePolicyChangeLog | null>(null);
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
const issueBillingType = ref("company_bill");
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
// undone/discarded — mirrors the backend guard in HomePolicyStateService.is_latest_change_log.
const latestChangeLogId = computed(() =>
  changeLogs.value.length ? Math.max(...changeLogs.value.map((l) => l.id)) : null,
);
function canDiscard(log: HomePolicyChangeLog) {
  return log.id === latestChangeLogId.value;
}

// event_id → bound change log (for reprint buttons in Transaction History)
const boundChangeLogByEventId = computed(() => {
  const map = new Map<number, HomePolicyChangeLog>();
  for (const l of changeLogs.value) {
    if (l.linked_policy_event_id != null) map.set(l.linked_policy_event_id, l);
  }
  return map;
});

const detail = computed<HomePolicyDetail | null>(() => policy.value?.detail ?? null);

const policyTypeLabel = computed(() => {
  const t = detail.value?.policy_type;
  return POLICY_TYPES.find((p) => p.value === t)?.label ?? "Home Policy";
});

const premiumDisplay = computed(() => {
  const p = mainPolicy.value?.latest_premium ?? mainPolicy.value?.premium ?? policy.value?.premium;
  return p != null ? fmtCurrency(Number(p)) : "—";
});

function fmtCurrency(v: number): string {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(v);
}

function statusSeverity(s: string): "success" | "danger" | "warn" | "secondary" {
  if (s === "active") return "success";
  if (s === "cancelled") return "danger";
  if (s === "quote") return "warn";
  return "secondary";
}

function toIso(d: Date) {
  return d.toISOString().slice(0, 10);
}

function openBindDraft(log: HomePolicyChangeLog) {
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
        toast.add({ severity: "error", summary: "Reload the policy before binding this change.", life: 4000 });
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
        await homeApi.patchChangeFinancials(policy.value!.id, bindingLog.value.id, {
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
    changeLogs.value = await homeApi.listChanges(policy.value!.id);
    if (linkedId)
      events.value = await policiesApi.listEvents({ policy_id: linkedId, per_page: 50 });
  } catch (err: unknown) {
    console.error("[HomePolicyDetailPage] bindDraft failed", err);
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

async function regenerateLetter(log: HomePolicyChangeLog) {
  if (!policy.value) return;
  regeneratingLetter.value = log.id;
  try {
    const result = await homeApi.regenerateLetter(policy.value.id, log.id);
    const idx = changeLogs.value.findIndex((l) => l.id === log.id);
    if (idx !== -1) {
      changeLogs.value[idx] = {
        ...changeLogs.value[idx],
        change_document_id: result.change_document_id,
      };
    }
    toast.add({ severity: "success", summary: "Change letter generated", life: 3000 });
  } catch (err: unknown) {
    console.error("[HomePolicyDetailPage] regenerateLetter failed", err);
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Letter generation failed.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    regeneratingLetter.value = null;
  }
}

function discardDraft(log: HomePolicyChangeLog) {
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
        await homeApi.deleteChange(policy.value!.id, log.id);
        changeLogs.value = await homeApi.listChanges(policy.value!.id);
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

function resetIssue() {
  issueInsurerId.value = null;
  issueLobId.value = null;
  issueEffective.value = null;
  issueExpiry.value = null;
  issuePremium.value = null;
  issueBillingType.value = "company_bill";
  issueTxnDate.value = null;
  issueStmtMonth.value = null;
  issueNotes.value = "";
}

async function issueQuote() {
  if (!policy.value || !issueInsurerId.value || !issueLobId.value) return;
  const version = policy.value.linked_policy_id
    ? mainPolicy.value?.version
    : policy.value.version;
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
      billing_type: issueBillingType.value,
      premium: issuePremium.value ?? undefined,
      start_date: issueEffective.value ? toIso(issueEffective.value) : policy.value.start_date,
      expiry_date: issueExpiry.value
        ? toIso(issueExpiry.value)
        : (policy.value.expiry_date ?? undefined),
      transaction_date: issueTxnDate.value ? toIso(issueTxnDate.value) : undefined,
      statement_month: issueStmtMonth.value ? toIso(issueStmtMonth.value).slice(0, 7) : undefined,
      notes: issueNotes.value || undefined,
    };
    const updated = await homeApi.bindQuote(policy.value.id, payload);
    policy.value = updated;
    if (updated.linked_policy_id) {
      try {
        mainPolicy.value = await policiesApi.get(updated.linked_policy_id);
      } catch {
        /* non-fatal */
      }
      try {
        events.value = await policiesApi.listEvents({
          policy_id: updated.linked_policy_id,
          per_page: 50,
        });
      } catch {
        /* non-fatal */
      }
    }
    showIssueDialog.value = false;
    toast.add({ severity: "success", summary: "Policy issued successfully", life: 3000 });
  } catch (err: unknown) {
    console.error("[HomePolicyDetailPage] issueQuote failed", err);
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
      "The quote data (coverage details) is kept. This cannot be undone if the transaction has " +
      "already been reconciled against a statement.",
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
        policy.value = await homeApi.getPolicy(policyId);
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
    policy.value = await homeApi.getPolicy(policyId);
  } catch {
    toast.add({ severity: "error", summary: "Policy not found", life: 3000 });
    return;
  } finally {
    loading.value = false;
  }

  // Pre-fill issue dialog with existing HomePolicy values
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
      /* non-fatal — show HomePolicy data instead */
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
    changeLogs.value = await homeApi.listChanges(policyId);
  } catch {
    /* non-fatal */
  }
}
</script>

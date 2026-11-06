<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import {
  policyRewriteApi,
  REWRITE_AUTO_COVERAGES,
  type PolicyRewriteRevisionDetail,
  type RewriteAutoVehicle,
  type RewriteAutoDriver,
} from "@/services/policyRewriteApi";
import { useTabStore } from "@/stores/tabs";
import { formatCurrency, formatDate } from "@/utils/formatters";
import RewriteSnapshotFields from "../components/RewriteSnapshotFields.vue";

const props = defineProps<{ customerCode: string; quoteId: string }>();
const router = useRouter();
const tabs = useTabStore();
const detail = ref<PolicyRewriteRevisionDetail | null>(null);
const selectedId = ref<number | null>(null);
const loading = ref(true);
const error = ref("");
const statementMonth = ref("");
const finalizing = ref(false);
const financialError = ref("");
const financialSuccess = ref("");
const financialConflict = ref(false);
const financialSection = ref<HTMLElement | null>(null);
const revision = computed(() => detail.value?.revisions.find((row) => row.id === selectedId.value));
const snapshot = computed(() => revision.value?.contract_snapshot);
const issuedRevisionMissing = computed(
  () =>
    detail.value?.status === "issued" &&
    !detail.value.revisions.some((row) => row.revision_type === "issue"),
);
const options = computed(
  () =>
    detail.value?.revisions.map((row) => ({
      value: row.id,
      label: `${row.revision_type === "issue" ? "Issued" : "Reviewed"} · version ${row.quote_version} · ${timestamp(row.created_at)}`,
    })) ?? [],
);
const coverageLabels = new Map<string, string>(REWRITE_AUTO_COVERAGES);
const addresses = computed(() => Object.entries(snapshot.value?.resolved_addresses ?? {}));
const staleReview = computed(
  () => detail.value?.status === "quote" && revision.value?.quote_version !== detail.value.version,
);
function timestamp(value: string) {
  // Rewrite timestamps are stored as naive UTC, not browser-local wall time.
  return new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(value) ? value : `${value}Z`).toLocaleString("en-CA");
}
function name(value: {
  company_name?: string | null;
  first_name?: string | null;
  last_name?: string | null;
}) {
  return (
    value.company_name ||
    [value.first_name, value.last_name].filter(Boolean).join(" ") ||
    "Name not recorded"
  );
}
function vehicleDetails(vehicle: RewriteAutoVehicle) {
  const { coverages: _coverages, ...fields } = vehicle;
  return { ...fields, business_km: vehicle.business_km ?? 0 };
}
function driverIdentity(driver: RewriteAutoDriver) {
  return {
    first_name: driver.first_name?.trim() || driver.member_snapshot?.first_name || null,
    last_name: driver.last_name?.trim() || driver.member_snapshot?.last_name || null,
    date_of_birth: driver.date_of_birth || driver.member_snapshot?.date_of_birth || null,
  };
}
function driverDetails(driver: RewriteAutoDriver) {
  const { vehicle_assignments, principal_vehicle_key, ...fields } = driver;
  const vehicleName = (key: string) => {
    const vehicle = snapshot.value?.auto_contract.vehicles.find((item) => item.vehicle_key === key);
    return vehicle ? `${vehicle.year} ${vehicle.make} ${vehicle.model} (${key})` : key;
  };
  return {
    ...fields,
    ...driverIdentity(driver),
    principal_vehicle: principal_vehicle_key ? vehicleName(principal_vehicle_key) : null,
    vehicle_assignments:
      vehicle_assignments?.map((row) => ({
        vehicle: vehicleName(row.vehicle_key),
        role: row.role,
      })) ?? [],
  };
}
function coverageNotes(value: string | null | undefined): Record<string, unknown> | null {
  if (!value?.trim().startsWith("{")) return null;
  try {
    const parsed: unknown = JSON.parse(value);
    return typeof parsed === "object" && parsed !== null && !Array.isArray(parsed)
      ? Object.fromEntries(Object.entries(parsed))
      : null;
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error;
    // Free-text notes remain visible verbatim if they are not structured benefits.
    return null;
  }
}
async function load() {
  loading.value = true;
  error.value = "";
  detail.value = null;
  selectedId.value = null;
  statementMonth.value = "";
  financialError.value = "";
  financialSuccess.value = "";
  financialConflict.value = false;
  try {
    const id = Number(props.quoteId);
    if (!Number.isSafeInteger(id) || id < 1) throw new Error("This policy link is invalid.");
    const loaded = await policyRewriteApi.getAutoRevisions(props.customerCode, id);
    detail.value = loaded;
    selectedId.value =
      (loaded.revisions.find((row) => row.revision_type === "issue") ?? loaded.revisions[0])?.id ??
      null;
    const number = loaded.revisions.find((row) => row.id === selectedId.value)?.contract_snapshot
      .policy_number;
    tabs.setTitle(router.currentRoute.value.fullPath, `${number || `Auto quote ${id}`} · Contract`);
  } catch (cause: unknown) {
    const response = cause as { response?: { data?: { message?: string } } };
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not load the saved Auto contract.");
  } finally {
    loading.value = false;
  }
}
async function finalizeFinancials() {
  if (!detail.value || finalizing.value || financialConflict.value) return;
  financialError.value = "";
  financialSuccess.value = "";
  if (!/^[0-9]{4}-(0[1-9]|1[0-2])$/.test(statementMonth.value)) {
    financialError.value = "Enter a statement month in YYYY-MM format.";
    return;
  }
  finalizing.value = true;
  try {
    const result = await policyRewriteApi.finalizeAutoFinancials(
      props.customerCode,
      detail.value.quote_id,
      { version: detail.value.version, statement_month: statementMonth.value },
    );
    detail.value = { ...detail.value, version: result.version, transaction: result.transaction };
    financialSuccess.value = "Financials finalized. The issued contract is unchanged.";
  } catch (cause: unknown) {
    const response = cause as { response?: { status?: number; data?: { message?: string } } };
    financialConflict.value = response.response?.status === 409;
    financialError.value =
      response.response?.data?.message ??
      "Could not finalize financials. Your entered month is retained.";
  } finally {
    finalizing.value = false;
  }
}
function back() {
  return router.push(`/accounts/${encodeURIComponent(props.customerCode)}?tab=quotes`);
}
onMounted(load);
</script>

<template>
  <div class="space-y-5">
    <header class="flex flex-wrap items-start justify-between gap-3">
      <div class="flex min-w-0 items-start gap-3">
        <Button
          icon="pi pi-arrow-left"
          aria-label="Back to account quotes"
          text
          rounded
          severity="secondary"
          @click="back"
        />
        <div class="min-w-0">
          <h2 class="text-2xl font-bold text-surface-900 m-0 break-words">
            {{ snapshot?.policy_number || "Auto contract" }}
          </h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            Policy rewrite · Saved contract snapshots · Account {{ customerCode }}
          </p>
        </div>
      </div>
      <div v-if="detail" class="flex flex-wrap items-center gap-2">
        <Tag
          :value="detail.status === 'issued' ? 'Issued' : 'Quote'"
          :severity="detail.status === 'issued' ? 'success' : 'info'"
        />
        <Tag
          v-if="detail.status === 'issued' && detail.transaction?.status === 'pending'"
          value="Finance pending"
          severity="warn"
        />
        <Button
          v-if="detail.status === 'issued' && snapshot"
          label="View financials"
          icon="pi pi-calculator"
          severity="secondary"
          outlined
          @click="financialSection?.focus()"
        />
      </div>
    </header>
    <div v-if="loading" class="space-y-4" role="status" aria-label="Loading saved contract">
      <Skeleton height="4rem" /><Skeleton height="22rem" />
    </div>
    <div v-else-if="error" class="space-y-3">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <Button label="Retry" icon="pi pi-refresh" severity="secondary" @click="load" />
    </div>
    <template v-else-if="detail">
      <Message v-if="issuedRevisionMissing" severity="error" :closable="false">
        The issued snapshot is missing. This policy cannot be reconstructed from current quote or
        Member data.
      </Message>
      <Message
        v-if="!detail.revisions.length && !issuedRevisionMissing"
        severity="info"
        :closable="false"
      >
        No saved review yet. Return to account quotes and review the current quote to create a
        snapshot.
      </Message>
      <template v-if="snapshot && revision">
        <section class="space-y-3 rounded-xl border border-surface-200 bg-white p-4 md:p-6">
          <div class="flex flex-wrap items-end justify-between gap-3">
            <div class="min-w-0 w-full sm:max-w-xl">
              <label
                for="rewrite-revision"
                class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
                >Saved revision</label
              >
              <Select
                id="rewrite-revision"
                v-model="selectedId"
                :options="options"
                option-label="label"
                option-value="value"
                class="w-full"
              />
            </div>
            <span class="text-sm text-surface-700"
              >Saved {{ timestamp(revision.created_at) }} · Operator
              {{ revision.created_by_user_id ?? "not recorded" }}</span
            >
          </div>
          <p class="m-0 text-sm text-surface-700">
            {{ revision.revision_type === "issue" ? "Issued contract" : "Reviewed contract" }} ·
            Quote version {{ revision.quote_version }}. Read-only: names, addresses, coverages and
            rates are the saved values, not today's shared profiles.
          </p>
          <Message v-if="staleReview" severity="warn" :closable="false"
            >Historical review: the quote has changed since this revision. Review the current
            version before issue.</Message
          >
          <Message
            v-else-if="detail.status === 'issued' && revision.revision_type === 'review'"
            severity="info"
            :closable="false"
            >You are viewing a review, not the issued revision. Select the issued revision above to
            view the bound contract.</Message
          >
        </section>

        <section class="rounded-xl border border-surface-200 bg-white p-4 md:p-6">
          <h3 class="m-0 mb-4 text-base font-semibold text-surface-900">Policy information</h3>
          <dl class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <dt class="text-sm text-surface-500">Insurer</dt>
              <dd class="m-0 text-sm text-surface-700">
                {{ snapshot.commission_basis.company.name }}
              </dd>
            </div>
            <div>
              <dt class="text-sm text-surface-500">Line of business</dt>
              <dd class="m-0 text-sm text-surface-700">
                {{ snapshot.commission_basis.line_of_business.name }}
              </dd>
            </div>
            <div>
              <dt class="text-sm text-surface-500">Term</dt>
              <dd class="m-0 text-sm text-surface-700">
                {{ formatDate(snapshot.start_date) }} – {{ formatDate(snapshot.expiry_date) }}
              </dd>
            </div>
            <div>
              <dt class="text-sm text-surface-500">Term premium</dt>
              <dd class="m-0 text-sm font-semibold text-surface-900">
                {{ snapshot.premium === null ? "Unknown" : formatCurrency(snapshot.premium) }}
              </dd>
            </div>
            <div>
              <dt class="text-sm text-surface-500">Statement month at review</dt>
              <dd class="m-0 text-sm text-surface-700">
                {{ snapshot.statement_month ?? "Not recorded" }}
              </dd>
            </div>
          </dl>
          <h4 class="mb-2 mt-5 text-sm font-semibold text-surface-900">Named insureds</h4>
          <ul class="m-0 space-y-1 pl-5 text-sm text-surface-700">
            <li v-for="insured in snapshot.named_insureds" :key="insured.member_id">
              {{ name(insured)
              }}<span v-if="insured.date_of_birth">
                · DOB {{ formatDate(insured.date_of_birth) }}</span
              >
            </li>
          </ul>
          <div v-if="addresses.length" class="mt-5 grid gap-4 sm:grid-cols-2">
            <div v-for="[kind, address] in addresses" :key="kind">
              <h4 class="m-0 mb-1 text-sm font-semibold text-surface-900">
                {{ kind === "mailing" ? "Mailing address" : "Risk address" }}
              </h4>
              <p class="m-0 whitespace-pre-line break-words text-sm text-surface-700">
                {{ Object.values(address).filter(Boolean).join("\n") || "Not recorded" }}
              </p>
            </div>
          </div>
          <Message v-else severity="warn" :closable="false" class="mt-4"
            >Resolved addresses were not captured in this revision. Current Account addresses are
            not substituted.</Message
          >
        </section>

        <section class="rounded-xl border border-surface-200 bg-white p-4 md:p-6">
          <h3 class="m-0 mb-4 text-base font-semibold text-surface-900">
            Vehicles &amp; coverages
          </h3>
          <article
            v-for="vehicle in snapshot.auto_contract.vehicles"
            :key="vehicle.vehicle_key"
            class="border-t border-surface-200 py-5 first:border-t-0 first:pt-0"
          >
            <h4 class="m-0 mb-4 text-base font-semibold text-surface-900">
              {{ vehicle.year }} {{ vehicle.make }} {{ vehicle.model }}
            </h4>
            <RewriteSnapshotFields :value="vehicleDetails(vehicle)" />
            <div class="mt-5 overflow-x-auto">
              <table class="w-full border-collapse text-left text-sm">
                <caption class="pb-2 text-left font-semibold text-surface-900">
                  Recorded coverages
                </caption>
                <thead>
                  <tr class="border-b border-surface-200 text-surface-700">
                    <th class="p-2">Coverage</th>
                    <th class="p-2">Selection</th>
                    <th class="p-2">Limit</th>
                    <th class="p-2">Deductible</th>
                  </tr>
                </thead>
                <tbody>
                  <template v-for="coverage in vehicle.coverages" :key="coverage.coverage_code">
                    <tr class="border-b border-surface-200">
                      <th scope="row" class="p-2 font-semibold text-surface-900">
                        {{ coverageLabels.get(coverage.coverage_code) ?? coverage.coverage_code }}
                      </th>
                      <td class="p-2 text-surface-700">
                        {{
                          coverage.state === "included"
                            ? "Selected"
                            : coverage.state === "excluded"
                              ? "Not selected"
                              : "Not recorded"
                        }}
                      </td>
                      <td class="p-2 font-semibold text-surface-900">
                        {{ formatCurrency(coverage.limit_amount) }}
                      </td>
                      <td class="p-2 font-semibold text-surface-900">
                        {{ formatCurrency(coverage.deductible) }}
                      </td>
                    </tr>
                    <tr
                      v-if="coverage.notes || coverage.endorsements?.length"
                      class="border-b border-surface-200"
                    >
                      <td colspan="4" class="p-3 text-surface-700">
                        <RewriteSnapshotFields
                          v-if="coverageNotes(coverage.notes)"
                          :value="coverageNotes(coverage.notes)!"
                          context="benefits"
                        />
                        <p v-else-if="coverage.notes" class="m-0 whitespace-pre-wrap break-words">
                          {{ coverage.notes }}
                        </p>
                        <RewriteSnapshotFields
                          v-if="coverage.endorsements?.length"
                          :value="{ endorsements: coverage.endorsements }"
                          class="mt-2"
                        />
                      </td>
                    </tr>
                  </template>
                </tbody>
              </table>
            </div>
            <p v-if="!vehicle.coverages.length" class="text-sm text-surface-700">
              No coverages recorded in this snapshot.
            </p>
          </article>
          <p v-if="!snapshot.auto_contract.vehicles.length" class="text-sm text-surface-700">
            No vehicles recorded.
          </p>
        </section>

        <section class="rounded-xl border border-surface-200 bg-white p-4 md:p-6">
          <h3 class="m-0 mb-4 text-base font-semibold text-surface-900">
            Drivers &amp; assignments
          </h3>
          <article
            v-for="(driver, index) in snapshot.auto_contract.drivers"
            :key="index"
            class="border-t border-surface-200 py-5 first:border-t-0 first:pt-0"
          >
            <h4 class="m-0 mb-4 text-base font-semibold text-surface-900">
              {{ name(driverIdentity(driver)) }} · Driver {{ index + 1 }}
            </h4>
            <RewriteSnapshotFields :value="driverDetails(driver)" />
          </article>
          <p v-if="!snapshot.auto_contract.drivers.length" class="text-sm text-surface-700">
            No drivers recorded.
          </p>
        </section>

        <section class="rounded-xl border border-surface-200 bg-white p-4 md:p-6">
          <h3 class="m-0 mb-4 text-base font-semibold text-surface-900">
            Commission basis at review
          </h3>
          <RewriteSnapshotFields :value="{ ...snapshot.commission_basis }" />
        </section>
        <section
          v-if="detail.status === 'issued'"
          ref="financialSection"
          tabindex="-1"
          aria-label="Issued new-business financials"
          class="rounded-xl border border-surface-200 bg-white p-4 md:p-6"
        >
          <h3 class="m-0 mb-2 text-base font-semibold text-surface-900">
            Issued new-business transaction
          </h3>
          <p class="text-sm text-surface-700">
            Issued {{ detail.issued_at ? timestamp(detail.issued_at) : "date not recorded" }}.
            Financial status is separate from coverage dates.
          </p>
          <template v-if="detail.transaction">
            <Message
              v-if="detail.transaction.status === 'pending'"
              severity="warn"
              :closable="false"
              class="mb-4"
              >Finance pending: no statement month is recorded. Commission amounts are unknown, not
              zero.</Message
            >
            <RewriteSnapshotFields :value="{ ...detail.transaction }" />
            <Message
              v-if="financialSuccess"
              severity="success"
              :closable="false"
              class="mt-4"
              role="status"
              >{{ financialSuccess }}</Message
            >
            <Message
              v-if="financialError"
              severity="error"
              :closable="false"
              class="mt-4"
              role="alert"
              >{{ financialError }}</Message
            >
            <form
              v-if="detail.transaction.status === 'pending' && !issuedRevisionMissing"
              class="mt-5 space-y-3 border-t border-surface-200 pt-4"
              @submit.prevent="finalizeFinancials"
            >
              <h4 class="m-0 text-base font-semibold text-surface-900">Finalize financials</h4>
              <p id="financial-finalization-help" class="m-0 max-w-prose text-sm text-surface-700">
                Use the insurer's statement month for this issued NBS transaction. Commissions use
                its issued premium and saved agreements, not today's rates. The contract stays
                unchanged, and finalized financials are read-only.
              </p>
              <div class="flex flex-wrap items-end gap-3">
                <div>
                  <label
                    for="rewrite-statement-month"
                    class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
                    >Statement month</label
                  >
                  <InputText
                    id="rewrite-statement-month"
                    v-model="statementMonth"
                    type="month"
                    required
                    aria-describedby="financial-finalization-help"
                    :disabled="finalizing || financialConflict"
                  />
                </div>
                <Button
                  type="submit"
                  label="Finalize financials"
                  icon="pi pi-check"
                  :loading="finalizing"
                  :disabled="!statementMonth || finalizing || financialConflict"
                />
              </div>
              <template v-if="financialConflict">
                <p class="m-0 text-sm text-surface-700">
                  Reload and review the current record before another attempt. Reloading discards
                  the entered month; nothing will be retried automatically.
                </p>
                <Button
                  label="Reload and review"
                  severity="secondary"
                  icon="pi pi-refresh"
                  @click="load"
                />
              </template>
            </form>
            <p
              v-else-if="detail.transaction.status === 'confirmed'"
              class="mb-0 mt-4 text-sm text-surface-700"
            >
              Financials finalized. Statement month and commission amounts are read-only.
            </p>
          </template>
          <Message v-else severity="error" :closable="false"
            >The issued financial transaction is missing.</Message
          >
        </section>
      </template>
    </template>
  </div>
</template>

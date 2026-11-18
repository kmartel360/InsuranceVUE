<script setup lang="ts">
import { computed } from "vue";
import Message from "primevue/message";
import type { RewriteContractSnapshot } from "@/services/policyRewriteApi";
import { formatCurrency, formatDate } from "@/utils/formatters";

type PolicyInformationSnapshot = Omit<
  Pick<
    RewriteContractSnapshot<unknown>,
    | "policy_number"
    | "start_date"
    | "expiry_date"
    | "premium"
    | "statement_month"
    | "named_insureds"
    | "resolved_addresses"
    | "commission_basis"
  >,
  "premium"
> & { premium: number | string | null };

const props = defineProps<{
  snapshot: PolicyInformationSnapshot;
  showMissingAddressWarning?: boolean;
  currentPolicyNumber?: string | null | undefined;
}>();

const addresses = computed(() => Object.entries(props.snapshot.resolved_addresses ?? {}));
</script>

<template>
  <section class="snapshot-policy-information space-y-4 bg-surface-50 p-4">
    <h3 class="m-0 text-base font-semibold text-surface-900">Policy information</h3>
    <div class="snapshot-policy-columns grid grid-cols-1 items-start gap-6 xl:grid-cols-2">
      <section class="snapshot-policy-details min-w-0">
        <h4 class="m-0 mb-3 text-xs font-semibold uppercase tracking-wider text-surface-500">
          Policy details
        </h4>
        <dl class="m-0 divide-y divide-surface-200 rounded-md border border-surface-200 bg-white">
          <div class="grid grid-cols-[minmax(0,40%)_minmax(0,1fr)] gap-3 px-3 py-2">
            <dt class="text-sm text-surface-500">Policy number</dt>
            <dd class="m-0 break-words text-sm text-surface-700">
              {{ currentPolicyNumber ?? snapshot.policy_number ?? "Not recorded" }}
              <span
                v-if="currentPolicyNumber && currentPolicyNumber !== snapshot.policy_number"
                class="mt-1 block text-sm text-surface-500"
                >Recorded in this snapshot: {{ snapshot.policy_number || "Not recorded" }}</span
              >
            </dd>
          </div>
          <div class="grid grid-cols-[minmax(0,40%)_minmax(0,1fr)] gap-3 px-3 py-2">
            <dt class="text-sm text-surface-500">Insurer</dt>
            <dd class="m-0 break-words text-sm text-surface-700">
              {{ snapshot.commission_basis.company.name }}
            </dd>
          </div>
          <div class="grid grid-cols-[minmax(0,40%)_minmax(0,1fr)] gap-3 px-3 py-2">
            <dt class="text-sm text-surface-500">Line of business</dt>
            <dd class="m-0 break-words text-sm text-surface-700">
              {{ snapshot.commission_basis.line_of_business.name }}
            </dd>
          </div>
          <div class="grid grid-cols-[minmax(0,40%)_minmax(0,1fr)] gap-3 px-3 py-2">
            <dt class="text-sm text-surface-500">Term</dt>
            <dd class="m-0 break-words text-sm text-surface-700">
              {{ formatDate(snapshot.start_date) }} - {{ formatDate(snapshot.expiry_date) }}
            </dd>
          </div>
          <div class="grid grid-cols-[minmax(0,40%)_minmax(0,1fr)] gap-3 px-3 py-2">
            <dt class="text-sm text-surface-500">Opening premium</dt>
            <dd class="m-0 break-words text-sm font-semibold text-surface-900">
              {{ snapshot.premium === null ? "Unknown" : formatCurrency(snapshot.premium) }}
            </dd>
          </div>
          <div class="grid grid-cols-[minmax(0,40%)_minmax(0,1fr)] gap-3 px-3 py-2">
            <dt class="text-sm text-surface-500">Statement month at review</dt>
            <dd class="m-0 break-words text-sm text-surface-700">
              {{ snapshot.statement_month ?? "Not recorded" }}
            </dd>
          </div>
        </dl>
      </section>

      <div class="grid min-w-0 grid-cols-1 gap-6">
        <section class="snapshot-policy-people min-w-0">
          <h4 class="m-0 mb-3 text-xs font-semibold uppercase tracking-wider text-surface-500">
            Named insureds
          </h4>
          <ul
            class="m-0 space-y-2 rounded-md border border-surface-200 bg-white py-3 pl-8 pr-3 text-sm text-surface-700"
          >
            <li v-for="insured in snapshot.named_insureds" :key="insured.member_id">
              {{
                insured.company_name ||
                [insured.first_name, insured.last_name].filter(Boolean).join(" ") ||
                "Name not recorded"
              }}<span v-if="insured.date_of_birth">
                · DOB {{ formatDate(insured.date_of_birth) }}</span
              >
            </li>
            <li v-if="!snapshot.named_insureds.length">No named insureds recorded.</li>
          </ul>
        </section>

        <section class="snapshot-policy-addresses min-w-0">
          <h4 class="m-0 mb-3 text-xs font-semibold uppercase tracking-wider text-surface-500">
            Addresses
          </h4>
          <div
            v-if="addresses.length"
            class="space-y-4 rounded-md border border-surface-200 bg-white p-3"
          >
            <div v-for="[kind, address] in addresses" :key="kind">
              <h5 class="m-0 mb-1 text-sm font-semibold text-surface-900">
                {{ kind === "mailing" ? "Mailing address" : "Risk address" }}
              </h5>
              <p class="m-0 whitespace-pre-line break-words text-sm text-surface-700">
                {{ Object.values(address).filter(Boolean).join("\n") || "Not recorded" }}
              </p>
            </div>
          </div>
          <Message
            v-else-if="showMissingAddressWarning"
            severity="warn"
            :closable="false"
            class="mt-4"
          >
            Resolved addresses were not captured in this revision. Current Account addresses are not
            substituted.
          </Message>
          <p
            v-else
            class="m-0 rounded-md border border-surface-200 bg-white p-3 text-sm text-surface-500"
          >
            Not recorded
          </p>
        </section>
      </div>
    </div>
  </section>
</template>

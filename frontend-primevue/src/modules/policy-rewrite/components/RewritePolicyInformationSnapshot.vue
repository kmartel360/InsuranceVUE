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
  "premium" | "resolved_addresses"
> & {
  premium: number | string | null;
  resolved_addresses?: RewriteContractSnapshot["resolved_addresses"] | undefined;
};

const props = defineProps<{
  snapshot: PolicyInformationSnapshot;
  showMissingAddressWarning?: boolean;
  currentPolicyNumber?: string | null | undefined;
}>();

const addresses = computed(() => Object.entries(props.snapshot.resolved_addresses ?? {}));
</script>

<template>
  <section class="snapshot-policy-information im-panel overflow-hidden">
    <div class="im-panel-header">
      <h3 class="m-0 text-sm font-semibold text-surface-900">Policy information</h3>
    </div>
    <div class="bg-surface-50 p-4">
      <div class="snapshot-policy-columns grid grid-cols-1 items-start gap-6 xl:grid-cols-2">
        <section class="snapshot-policy-details min-w-0">
          <h4 class="m-0 mb-2.5 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Policy details
          </h4>
          <dl
            class="m-0 divide-y divide-surface-200 rounded-[2px] border border-surface-200 bg-surface-0"
          >
            <div class="grid grid-cols-[minmax(0,40%)_minmax(0,1fr)] gap-3 px-3 py-2">
              <dt class="text-sm text-surface-500">Policy number</dt>
              <dd class="m-0 break-words text-sm tabular-nums text-surface-700">
                {{ currentPolicyNumber ?? snapshot.policy_number ?? "Not recorded" }}
                <span
                  v-if="currentPolicyNumber && currentPolicyNumber !== snapshot.policy_number"
                  class="mt-1 block text-xs text-surface-500"
                  >Recorded in this snapshot: {{ snapshot.policy_number || "Not recorded" }}</span
                >
              </dd>
            </div>
            <div class="grid grid-cols-[minmax(0,40%)_minmax(0,1fr)] gap-3 px-3 py-2">
              <dt class="text-sm text-surface-500">Insurer</dt>
              <dd class="m-0 break-words text-sm text-surface-700">
                {{ snapshot.commission_basis?.company?.name ?? "—" }}
              </dd>
            </div>
            <div class="grid grid-cols-[minmax(0,40%)_minmax(0,1fr)] gap-3 px-3 py-2">
              <dt class="text-sm text-surface-500">Line of business</dt>
              <dd class="m-0 break-words text-sm text-surface-700">
                {{ snapshot.commission_basis?.line_of_business?.name ?? "—" }}
              </dd>
            </div>
            <div class="grid grid-cols-[minmax(0,40%)_minmax(0,1fr)] gap-3 px-3 py-2">
              <dt class="text-sm text-surface-500">Term</dt>
              <dd class="m-0 break-words text-sm tabular-nums text-surface-700">
                {{ formatDate(snapshot.start_date) }} - {{ formatDate(snapshot.expiry_date) }}
              </dd>
            </div>
            <div class="grid grid-cols-[minmax(0,40%)_minmax(0,1fr)] gap-3 px-3 py-2">
              <dt class="text-sm text-surface-500">Opening premium</dt>
              <dd class="m-0 break-words text-sm font-semibold tabular-nums text-surface-900">
                {{
                  snapshot.premium === null || snapshot.premium === ""
                    ? "Unknown"
                    : formatCurrency(snapshot.premium)
                }}
              </dd>
            </div>
            <div class="grid grid-cols-[minmax(0,40%)_minmax(0,1fr)] gap-3 px-3 py-2">
              <dt class="text-sm text-surface-500">Statement month at review</dt>
              <dd class="m-0 break-words text-sm tabular-nums text-surface-700">
                {{ snapshot.statement_month ?? "Not recorded" }}
              </dd>
            </div>
          </dl>
        </section>

        <div class="grid min-w-0 grid-cols-1 gap-6">
          <section class="snapshot-policy-people min-w-0">
            <h4
              class="m-0 mb-2.5 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Named insureds
            </h4>
            <ul
              class="m-0 space-y-2 rounded-[2px] border border-surface-200 bg-surface-0 py-3 pl-8 pr-3 text-sm text-surface-700"
            >
              <li v-for="insured in snapshot.named_insureds" :key="insured.member_id">
                {{
                  insured.company_name ||
                  [insured.first_name, insured.last_name].filter(Boolean).join(" ") ||
                  "Name not recorded"
                }}<span v-if="insured.date_of_birth" class="tabular-nums">
                  · DOB {{ formatDate(insured.date_of_birth) }}</span
                >
              </li>
              <li v-if="!snapshot.named_insureds.length">No named insureds recorded.</li>
            </ul>
          </section>

          <section class="snapshot-policy-addresses min-w-0">
            <h4
              class="m-0 mb-2.5 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Addresses
            </h4>
            <slot name="addresses">
              <div
                v-if="addresses.length"
                class="space-y-4 rounded-[2px] border border-surface-200 bg-surface-0 p-3"
              >
                <div v-for="[kind, address] in addresses" :key="kind">
                  <h5 class="m-0 mb-1 text-sm font-semibold text-surface-900">
                    {{ kind === "mailing" ? "Mailing address" : "Risk address" }}
                  </h5>
                  <p class="m-0 whitespace-pre-line break-words text-sm text-surface-700">
                    {{ Object.values(address ?? {}).filter(Boolean).join("\n") || "Not recorded" }}
                  </p>
                </div>
              </div>
              <Message
                v-else-if="showMissingAddressWarning"
                severity="warn"
                :closable="false"
                class="mt-4"
              >
                Resolved addresses were not captured in this revision. Current Account addresses are
                not substituted.
              </Message>
              <p
                v-else
                class="m-0 rounded-[2px] border border-surface-200 bg-surface-0 p-3 text-sm text-surface-500"
              >
                Not recorded
              </p>
            </slot>
          </section>
        </div>
      </div>
    </div>
  </section>
</template>

<template>
  <div class="relative w-full">
    <AutoComplete
      ref="acRef"
      v-model="query"
      :suggestions="groupedResults"
      option-label="label"
      option-group-label="label"
      option-group-children="items"
      placeholder="Search clients, members, policies…"
      :loading="loading"
      :min-length="0"
      force-selection
      class="w-full"
      style="width: 100%"
      :pt="{
        root: { class: 'w-full', style: 'width: 100%' },
        input: {
          class: 'w-full px-4 text-sm h-11 rounded-lg',
          style: 'width: 100%',
          autocomplete: 'off',
        },
      }"
      @complete="onSearch"
      @item-select="onSelect"
      @focus="onFocus"
      @keydown.escape="clear"
    >
      <!-- Group header -->
      <template #optiongroup="{ option }">
        <div class="flex items-center gap-2 px-1 pt-1 pb-0.5">
          <i :class="option.icon" class="text-xs text-surface-400" />
          <span class="text-xs font-semibold text-surface-400 uppercase tracking-wider">{{
            option.label
          }}</span>
        </div>
      </template>

      <!-- Individual result -->
      <template #option="{ option }">
        <!-- Client result -->
        <div
          v-if="option._type === 'client'"
          class="flex items-center justify-between gap-4 w-full py-0.5 min-w-0"
        >
          <div class="min-w-0 flex-1">
            <p class="font-semibold text-surface-900 m-0 truncate text-sm">{{ option.name }}</p>
            <p class="text-xs text-surface-400 m-0 mt-0.5 truncate">
              {{ option.customer_code }}
              <template v-if="option.city"
                >· {{ option.city
                }}<template v-if="option.province">, {{ option.province }}</template></template
              >
              <template v-if="option.phone">· {{ option.phone }}</template>
            </p>
          </div>
          <i class="pi pi-arrow-right text-xs text-surface-300 shrink-0" />
        </div>

        <!-- Policy result -->
        <div
          v-else-if="option._type === 'policy'"
          class="flex items-center justify-between gap-4 w-full py-0.5 min-w-0"
        >
          <div class="min-w-0 flex-1">
            <p class="font-semibold text-surface-900 m-0 truncate text-sm">
              {{ option.policy_number }}
            </p>
            <p class="text-xs text-surface-400 m-0 mt-0.5 truncate">
              <span v-if="option.client_name" class="text-surface-600">{{
                option.client_name
              }}</span>
              <template v-if="option.line_of_business">· {{ option.line_of_business }}</template>
              <template v-if="option.insurance_company">· {{ option.insurance_company }}</template>
            </p>
          </div>
          <Tag v-if="!option.is_active" severity="secondary" value="Inactive" class="text-xs" />
          <i v-else class="pi pi-arrow-right text-xs text-surface-300 shrink-0" />
        </div>

        <!-- Member result -->
        <div
          v-else-if="option._type === 'member'"
          class="flex items-center justify-between gap-4 w-full py-0.5 min-w-0"
        >
          <div class="min-w-0 flex-1">
            <p class="font-semibold text-surface-900 m-0 truncate text-sm">{{ option.name }}</p>
            <p class="text-xs text-surface-400 m-0 mt-0.5 truncate">
              <span v-if="option.account_names.length" class="text-surface-600">{{
                option.account_names.join(", ")
              }}</span>
              <span v-else>Unlinked</span>
              <template v-if="option.phone"> · {{ option.phone }}</template>
              <template v-else-if="option.email"> · {{ option.email }}</template>
            </p>
          </div>
          <div class="flex items-center gap-2 shrink-0">
            <Tag
              :value="
                option.member_type === 'entity'
                  ? 'Entity'
                  : option.member_type === 'insured'
                    ? 'Insured'
                    : 'Contact'
              "
              :severity="
                option.member_type === 'entity'
                  ? 'warn'
                  : option.member_type === 'insured'
                    ? 'info'
                    : 'secondary'
              "
              class="text-xs"
            />
            <i class="pi pi-arrow-right text-xs text-surface-300" />
          </div>
        </div>

        <!-- Recent client (pre-search) -->
        <div
          v-else-if="option._type === 'recent'"
          class="flex items-center justify-between gap-4 w-full py-0.5 min-w-0"
        >
          <div class="min-w-0 flex-1">
            <p class="font-semibold text-surface-900 m-0 truncate text-sm">{{ option.name }}</p>
            <p class="text-xs text-surface-400 m-0 mt-0.5 truncate">
              {{ option.customer_code }}
              <template v-if="option.city"
                >· {{ option.city
                }}<template v-if="option.province">, {{ option.province }}</template></template
              >
            </p>
          </div>
          <i class="pi pi-history text-xs text-surface-300 shrink-0" />
        </div>
      </template>

      <!-- Empty state -->
      <template #empty>
        <div class="text-sm text-surface-400 px-3 py-2">
          {{ (query?.length ?? 0) >= 2 ? "No results found" : "Type to search…" }}
        </div>
      </template>
    </AutoComplete>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from "vue";
import { useRouter } from "vue-router";
import AutoComplete from "primevue/autocomplete";
import Tag from "primevue/tag";
import { useDebounceFn } from "@vueuse/core";
import { api } from "@/services/api";
import { getRecentClients } from "@/utils/recentClients";

// ── Types ──────────────────────────────────────────────────────────────────

interface ClientResult {
  _type: "client";
  label: string;
  customer_code: string;
  name: string;
  phone: string | null;
  city: string | null;
  province: string | null;
}

interface PolicyResult {
  _type: "policy";
  label: string;
  id: number;
  policy_number: string;
  customer_code: string;
  client_name: string | null;
  line_of_business: string | null;
  insurance_company: string | null;
  is_active: boolean;
}

interface MemberResult {
  _type: "member";
  label: string;
  id: number;
  name: string;
  member_type: "insured" | "contact" | "entity";
  phone: string | null;
  email: string | null;
  account_names: string[];
}

interface RecentClient {
  _type: "recent";
  label: string;
  customer_code: string;
  name: string;
  city?: string | null;
  province?: string | null;
}

type AnyResult = ClientResult | MemberResult | PolicyResult | RecentClient;

interface ResultGroup {
  label: string;
  icon: string;
  items: AnyResult[];
}

interface SearchResponse {
  clients: Omit<ClientResult, "_type" | "label">[];
  members?: Omit<MemberResult, "_type" | "label">[];
  policies: Omit<PolicyResult, "_type" | "label">[];
}

// ── Component state ────────────────────────────────────────────────────────

const router = useRouter();
const query = ref<string | null>("");
const groupedResults = ref<ResultGroup[]>([]);
const loading = ref(false);
const acRef = ref<InstanceType<typeof AutoComplete> | null>(null);

function focusInput() {
  const inputEl = (acRef.value as any)?.$el?.querySelector("input") as HTMLElement | undefined;
  inputEl?.focus();
}

function clear() {
  query.value = "";
  groupedResults.value = [];
}

// ── Show recent clients when focused with empty query ──────────────────────

function onFocus() {
  if ((query.value?.length ?? 0) >= 2) return;
  const recent = getRecentClients();
  if (!recent.length) {
    groupedResults.value = [];
    return;
  }
  groupedResults.value = [
    {
      label: "Recent",
      icon: "pi pi-history",
      items: recent.map((r) => ({
        _type: "recent" as const,
        label: r.name,
        ...r,
      })),
    },
  ];
}

// ── Live search ────────────────────────────────────────────────────────────

const fetchResults = useDebounceFn(async (q: string) => {
  loading.value = true;
  try {
    const { data } = await api.get<SearchResponse>("/search", { params: { q } });
    const groups: ResultGroup[] = [];

    if (data.clients.length) {
      groups.push({
        label: "Clients",
        icon: "pi pi-users",
        items: data.clients.map((c) => ({
          _type: "client" as const,
          label: c.name,
          ...c,
        })),
      });
    }

    if (data.members?.length) {
      groups.push({
        label: "Members",
        icon: "pi pi-id-card",
        items: data.members.map((m) => ({
          _type: "member" as const,
          label: m.name,
          ...m,
        })),
      });
    }

    if (data.policies.length) {
      groups.push({
        label: "Policies",
        icon: "pi pi-file-edit",
        items: data.policies.map((p) => ({
          _type: "policy" as const,
          label: p.policy_number,
          ...p,
        })),
      });
    }

    groupedResults.value = groups;
  } catch {
    groupedResults.value = [];
  } finally {
    loading.value = false;
  }
}, 220);

async function onSearch(event: { query: string }) {
  const q = event.query.trim();
  if (q.length < 2) {
    onFocus();
    return;
  }
  await fetchResults(q);
}

// ── Navigation on selection ────────────────────────────────────────────────

function onSelect(event: { value: AnyResult }) {
  const item = event.value;
  clear();

  if (item._type === "client" || item._type === "recent") {
    void router.push(`/accounts/${item.customer_code}`);
  } else if (item._type === "member") {
    void router.push(`/members/${item.id}`);
  } else if (item._type === "policy") {
    void router.push(`/accounts/${item.customer_code}?tab=policies`);
  }
}

// ── Global Ctrl+K / Cmd+K ─────────────────────────────────────────────────

function onGlobalKey(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.key === "k") {
    e.preventDefault();
    focusInput();
  }
}

onMounted(() => document.addEventListener("keydown", onGlobalKey));
onUnmounted(() => document.removeEventListener("keydown", onGlobalKey));
</script>

<style scoped>
:deep(.p-autocomplete) {
  display: block;
  width: 100%;
}
:deep(.p-autocomplete-input) {
  width: 100%;
}
</style>

<template>
  <div role="search" class="relative w-full">
    <i
      class="pi pi-search pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 z-10 text-xs text-surface-400"
      aria-hidden="true"
    />
    <AutoComplete
      ref="acRef"
      v-model="query"
      input-id="global-workspace-search"
      name="global-workspace-search"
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
        pcInputText: {
          root: {
            class:
              'w-full h-9 pl-8 pr-8 sm:pr-14 text-[13px] rounded bg-surface-50 focus:bg-surface-0 border-surface-200 hover:border-surface-300 transition-colors',
            style: 'width: 100%',
            type: 'search',
            name: 'global-workspace-search',
            autocomplete: 'off',
            autocorrect: 'off',
            autocapitalize: 'off',
            spellcheck: 'false',
            'data-1p-ignore': 'true',
            'data-lpignore': 'true',
            'data-bwignore': 'true',
            'data-protonpass-ignore': 'true',
            'data-form-type': 'other',
            'aria-label': 'Global search for clients, members, and policies',
          },
        },
        input: {
          class:
            'w-full h-9 pl-8 pr-8 sm:pr-14 text-[13px] rounded bg-surface-50 focus:bg-surface-0 border-surface-200 hover:border-surface-300 transition-colors',
          style: 'width: 100%',
          type: 'search',
          name: 'global-workspace-search',
          autocomplete: 'off',
          'data-1p-ignore': 'true',
          'data-lpignore': 'true',
          'data-bwignore': 'true',
          'data-protonpass-ignore': 'true',
          'data-form-type': 'other',
        },
        overlay: {
          class:
            'rounded border border-surface-200 bg-surface-0 shadow-[0_4px_12px_rgba(0,0,0,0.08)] mt-1',
        },
        optionGroup: {
          class: 'bg-surface-50 border-y border-surface-100 first:border-t-0 py-1 px-2.5',
        },
      }"
      @complete="onSearch"
      @item-select="onSelect"
      @focus="onFocus"
      @keydown.escape="clear"
    >
      <!-- Group header -->
      <template #optiongroup="{ option }">
        <div class="flex items-center gap-1.5">
          <i :class="option.icon" class="text-[11px] text-surface-500" aria-hidden="true" />
          <span class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider">{{
            option.label
          }}</span>
        </div>
      </template>

      <!-- Individual result -->
      <template #option="{ option }">
        <!-- Client result -->
        <div
          v-if="option._type === 'client'"
          class="flex items-center justify-between gap-3 w-full py-0.5 min-w-0"
        >
          <div class="min-w-0 flex-1">
            <p class="font-semibold text-surface-900 m-0 truncate text-[13px] leading-snug">
              {{ option.name }}
            </p>
            <p class="text-xs text-surface-500 m-0 mt-0.5 truncate tabular-nums">
              {{ option.customer_code }}
              <template v-if="option.city"
                >&middot; {{ option.city
                }}<template v-if="option.province">, {{ option.province }}</template></template
              >
              <template v-if="option.phone">&middot; {{ option.phone }}</template>
            </p>
          </div>
          <i class="pi pi-arrow-right text-[11px] text-surface-400 shrink-0" aria-hidden="true" />
        </div>

        <!-- Policy result -->
        <div
          v-else-if="option._type === 'policy'"
          class="flex items-center justify-between gap-3 w-full py-0.5 min-w-0"
        >
          <div class="min-w-0 flex-1">
            <p
              class="font-semibold text-surface-900 m-0 truncate text-[13px] leading-snug tabular-nums"
            >
              {{ option.policy_number }}
            </p>
            <p class="text-xs text-surface-500 m-0 mt-0.5 truncate">
              <span v-if="option.client_name" class="text-surface-700 font-medium">{{
                option.client_name
              }}</span>
              <template v-if="option.line_of_business"> &middot; {{ option.line_of_business }}</template>
              <template v-if="option.insurance_company">
                &middot; {{ option.insurance_company }}</template
              >
            </p>
          </div>
          <Tag
            v-if="!option.is_active"
            severity="secondary"
            value="Inactive"
            class="text-[11px]! rounded-[2px]! border border-surface-200"
          />
          <i
            v-else
            class="pi pi-arrow-right text-[11px] text-surface-400 shrink-0"
            aria-hidden="true"
          />
        </div>

        <!-- Member result -->
        <div
          v-else-if="option._type === 'member'"
          class="flex items-center justify-between gap-3 w-full py-0.5 min-w-0"
        >
          <div class="min-w-0 flex-1">
            <p class="font-semibold text-surface-900 m-0 truncate text-[13px] leading-snug">
              {{ option.name }}
            </p>
            <p class="text-xs text-surface-500 m-0 mt-0.5 truncate tabular-nums">
              <span v-if="option.account_names.length" class="text-surface-700 font-medium">{{
                option.account_names.join(", ")
              }}</span>
              <span v-else>Unlinked</span>
              <template v-if="option.phone"> &middot; {{ option.phone }}</template>
              <template v-else-if="option.email"> &middot; {{ option.email }}</template>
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
              class="text-[11px]! rounded-[2px]!"
            />
            <i class="pi pi-arrow-right text-[11px] text-surface-400" aria-hidden="true" />
          </div>
        </div>

        <!-- Recent client (pre-search) -->
        <div
          v-else-if="option._type === 'recent'"
          class="flex items-center justify-between gap-3 w-full py-0.5 min-w-0"
        >
          <div class="min-w-0 flex-1">
            <p class="font-semibold text-surface-900 m-0 truncate text-[13px] leading-snug">
              {{ option.name }}
            </p>
            <p class="text-xs text-surface-500 m-0 mt-0.5 truncate tabular-nums">
              {{ option.customer_code }}
              <template v-if="option.city"
                >&middot; {{ option.city
                }}<template v-if="option.province">, {{ option.province }}</template></template
              >
            </p>
          </div>
          <i class="pi pi-history text-[11px] text-surface-400 shrink-0" aria-hidden="true" />
        </div>
      </template>

      <!-- Empty state -->
      <template #empty>
        <div class="text-xs text-surface-500 px-3 py-2.5">
          {{ (query?.length ?? 0) >= 2 ? "No results found" : "Type to search…" }}
        </div>
      </template>
    </AutoComplete>

    <!-- Trailing clear button or Ctrl+K / ⌘K shortcut badge -->
    <button
      v-if="hasQuery && !loading"
      type="button"
      aria-label="Clear search"
      class="absolute right-2 top-1/2 -translate-y-1/2 z-10 flex h-5 w-5 items-center justify-center rounded-[2px] border-none bg-transparent text-surface-400 hover:bg-surface-200 dark:hover:bg-surface-700 hover:text-surface-900 dark:hover:text-surface-0 cursor-pointer transition-colors"
      @click="clear"
    >
      <i class="pi pi-times text-[10px]" aria-hidden="true" />
    </button>
    <kbd
      v-else-if="!loading"
      class="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 z-10 hidden sm:inline-flex items-center rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[10px] font-semibold font-sans text-surface-400 select-none"
      aria-hidden="true"
    >
      {{ shortcutLabel }}
    </kbd>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted } from "vue";
import { useRouter } from "vue-router";
import AutoComplete from "primevue/autocomplete";
import Tag from "primevue/tag";
import { useDebounceFn } from "@vueuse/core";
import { api } from "@/services/api";
import { useTabStore, NEW_TAB_PATH } from "@/stores/tabs";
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

const hasQuery = computed(() => typeof query.value === "string" && query.value.length > 0);
const shortcutLabel = computed(() =>
  typeof navigator !== "undefined" && /Mac|iPhone|iPad/i.test(navigator.platform ?? "")
    ? "⌘K"
    : "Ctrl K",
);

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

function resolveResultPath(item: AnyResult): string | null {
  if (item._type === "client" || item._type === "recent") {
    return `/accounts/${item.customer_code}`;
  }
  if (item._type === "member") {
    return `/members/${item.id}`;
  }
  if (item._type === "policy") {
    return `/accounts/${item.customer_code}?tab=policies`;
  }
  return null;
}

function onSelect(event: { value: AnyResult; originalEvent?: Event }) {
  const item = event.value;
  const orig = event.originalEvent as MouseEvent | KeyboardEvent | undefined;
  const wantsNewTab = Boolean(orig && ("ctrlKey" in orig ? orig.ctrlKey || orig.metaKey : false));
  clear();

  const target = resolveResultPath(item);
  if (!target) return;
  if (wantsNewTab) {
    try {
      useTabStore().pendingNewTab = true;
    } catch {
      // Pinia unavailable in isolated unit tests
    }
    void router.push(target);
    return;
  }
  if (router.currentRoute?.value?.path === NEW_TAB_PATH) {
    void router.replace(target);
    return;
  }
  void router.push(target);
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
:deep(.p-autocomplete-input::-webkit-search-cancel-button) {
  -webkit-appearance: none;
  appearance: none;
}
</style>

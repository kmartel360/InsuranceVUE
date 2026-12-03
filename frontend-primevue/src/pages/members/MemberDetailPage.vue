<template>
  <div class="space-y-4">
    <PageLoadState
      v-if="loading || loadError"
      :loading="loading"
      :error="loadError"
      :on-retry="load"
    />

    <template v-else-if="member">
      <!-- Header -->
      <header class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex min-w-0 items-center gap-2.5">
          <Button
            icon="pi pi-arrow-left"
            severity="secondary"
            outlined
            size="small"
            aria-label="Back"
            @click="goBack"
          />
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              <h2 class="m-0 truncate text-xl font-semibold tracking-tight text-surface-900">
                {{ displayName }}
              </h2>
              <Tag
                :value="
                  member.member_type === 'entity'
                    ? 'Entity'
                    : member.member_type === 'insured'
                      ? 'Insured'
                      : 'Contact'
                "
                :severity="
                  member.member_type === 'entity'
                    ? 'warn'
                    : member.member_type === 'insured'
                      ? 'info'
                      : 'secondary'
                "
              />
            </div>
            <p class="m-0 mt-0.5 text-sm text-surface-500">
              Global member profile — independent of any single account
            </p>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <Button
            v-if="canWriteMember"
            label="Edit"
            icon="pi pi-pencil"
            severity="secondary"
            outlined
            size="small"
            @click="editVisible = true"
          />
          <Button
            v-if="canDeleteMember"
            label="Delete Member"
            icon="pi pi-trash"
            severity="danger"
            outlined
            size="small"
            :loading="deleting"
            @click="confirmDeleteMember"
          />
        </div>
      </header>

      <div class="grid grid-cols-1 items-start gap-4 lg:grid-cols-3">
        <!-- Profile -->
        <section class="im-panel overflow-hidden lg:col-span-2">
          <div class="im-panel-header">
            <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Profile
            </h3>
          </div>
          <div class="grid grid-cols-1 gap-4 p-4 sm:grid-cols-2">
            <div v-if="member.member_type !== 'entity'">
              <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                Date of Birth
              </p>
              <p class="m-0 mt-0.5 text-sm tabular-nums text-surface-900">
                {{ formatDate(member.dob) }}
              </p>
            </div>
            <div>
              <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                Phones
              </p>
              <p v-if="!member.phones?.length" class="m-0 mt-0.5 text-sm text-surface-300">—</p>
              <p
                v-for="(p, i) in member.phones"
                :key="i"
                class="m-0 mt-0.5 text-sm tabular-nums text-surface-900"
              >
                <a
                  :href="'tel:' + p.number"
                  class="text-surface-900 no-underline hover:text-primary hover:underline"
                  >{{ p.number }}</a
                >
                <span class="ml-1 capitalize text-surface-400">({{ p.type }})</span>
              </p>
            </div>
            <div>
              <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                Emails
              </p>
              <p v-if="!member.emails?.length" class="m-0 mt-0.5 text-sm text-surface-300">—</p>
              <p
                v-for="(e, i) in member.emails"
                :key="i"
                class="m-0 mt-0.5 text-sm text-surface-900"
              >
                <button
                  type="button"
                  class="border-none bg-transparent p-0 text-left text-sm text-surface-900 hover:text-primary hover:underline cursor-pointer"
                  title="Compose email"
                  @click="openMemberEmail(e.email)"
                >
                  {{ e.email }}
                </button>
                <span class="ml-1 capitalize text-surface-400">({{ e.type }})</span>
              </p>
            </div>
            <div class="sm:col-span-2">
              <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                Addresses
              </p>
              <p v-if="!member.addresses?.length" class="m-0 mt-0.5 text-sm text-surface-300">—</p>
              <p
                v-for="(a, i) in member.addresses"
                :key="i"
                class="m-0 mt-0.5 text-sm text-surface-900"
              >
                {{
                  [a.address1, a.address2, a.city, a.province, a.postal_code]
                    .filter(Boolean)
                    .join(", ")
                }}
                <Tag v-if="a.is_primary" value="Primary" severity="info" class="ml-1 text-xs!" />
              </p>
            </div>
            <div v-if="member.notes" class="sm:col-span-2">
              <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                Notes
              </p>
              <p class="m-0 mt-0.5 whitespace-pre-wrap text-sm text-surface-700">
                {{ member.notes }}
              </p>
            </div>
          </div>
        </section>

        <div class="flex flex-col gap-4">
          <!-- Accounts -->
          <section class="im-panel overflow-hidden">
            <div class="im-panel-header">
              <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                Accounts
                <span class="ml-1 font-normal tabular-nums text-surface-400"
                  >({{ member.accounts.length }})</span
                >
              </h3>
            </div>
            <div class="p-3">
              <div v-if="!member.accounts.length" class="py-2 text-sm text-surface-400">
                Not linked to any account.
              </div>
              <div v-else class="flex flex-col gap-2">
                <RouterLink
                  v-for="a in member.accounts"
                  :key="a.link_id"
                  :to="`/accounts/${a.customer_code}`"
                  class="rounded-[2px] border border-surface-200 bg-surface-0 px-3 py-2 no-underline transition-colors hover:border-surface-300 hover:bg-surface-50"
                  :class="a.end_date ? 'opacity-60' : ''"
                >
                  <div class="flex items-center justify-between gap-2">
                    <span class="truncate text-sm font-semibold text-surface-900">{{
                      a.name
                    }}</span>
                    <Tag
                      :value="
                        a.member_type === 'entity'
                          ? 'Entity'
                          : a.member_type === 'insured'
                            ? 'Insured'
                            : 'Contact'
                      "
                      :severity="
                        a.member_type === 'entity'
                          ? 'warn'
                          : a.member_type === 'insured'
                            ? 'info'
                            : 'secondary'
                      "
                      class="text-xs!"
                    />
                  </div>
                  <p class="m-0 mt-0.5 text-xs text-surface-500">
                    {{ a.customer_type === "commercial" ? "Commercial" : "Personal" }}
                    <span v-if="a.relationship" class="ml-1">· {{ a.relationship }}</span>
                    <span v-if="a.is_primary" class="ml-1">· Primary</span>
                    <span v-if="a.end_date" class="ml-1 tabular-nums text-amber-700"
                      >· ended {{ a.end_date }}</span
                    >
                    <span v-else-if="!a.active" class="ml-1 text-amber-700"
                      >· inactive account</span
                    >
                  </p>
                </RouterLink>
              </div>
            </div>
          </section>

          <!-- Google Contact -->
          <section class="im-panel overflow-hidden">
            <div class="im-panel-header">
              <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                Google Contact
              </h3>
            </div>
            <div class="p-4">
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
                  @click="router.push('/activities')"
                />
              </div>
              <div v-else-if="linkedContact" class="flex flex-col gap-3">
                <div class="flex items-center gap-2.5">
                  <Avatar
                    :image="linkedContact.photo_url || undefined"
                    :label="linkedContact.photo_url ? undefined : gcAvatarInitials(linkedContact)"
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
                <div v-if="linkedContact.emails.length" class="truncate text-sm text-surface-700">
                  {{ linkedContact.emails[0]!.value }}
                </div>
                <div
                  v-if="linkedContact.phone_numbers.length"
                  class="text-sm tabular-nums text-surface-700"
                >
                  {{ linkedContact.phone_numbers[0]!.value }}
                </div>
                <div class="flex gap-2">
                  <Button
                    label="Sync"
                    icon="pi pi-sync"
                    size="small"
                    outlined
                    @click="gcSyncVisible = true"
                  />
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
                <div v-if="member.member_type !== 'entity'" class="flex flex-wrap gap-2">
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
          </section>
        </div>
      </div>

      <MemberProfileEditDialog
        v-model:visible="editVisible"
        :member="member"
        @saved="onMemberSaved"
      />

      <!-- Google Contact sync (canonical bidirectional field-by-field tool) -->
      <GoogleContactSyncDialog
        v-model="gcSyncVisible"
        :contact="linkedContact"
        @synced="onGcSynced"
      />

      <!-- Find & Link Google Contact dialog -->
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

      <!-- Policy roles -->
      <section class="im-panel overflow-hidden">
        <div class="im-panel-header">
          <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Policy Roles
            <span class="ml-1 font-normal tabular-nums text-surface-400"
              >({{ member.policy_roles.length }})</span
            >
          </h3>
        </div>
        <div v-if="!member.policy_roles.length" class="px-4 py-6 text-sm text-surface-400">
          Not named as an insured or driver on any policy.
        </div>
        <DataTable v-else :value="member.policy_roles" size="small" striped-rows>
          <Column header="Policy #" style="width: 140px">
            <template #body="{ data }: { data: MemberPolicyRole }">
              <RouterLink
                v-if="data.customer_code"
                :to="`/accounts/${data.customer_code}`"
                class="text-sm font-semibold tabular-nums text-surface-900 no-underline hover:text-primary hover:underline"
                >{{ data.policy_number }}</RouterLink
              >
              <span v-else class="text-sm font-semibold tabular-nums text-surface-900">{{
                data.policy_number
              }}</span>
            </template>
          </Column>
          <Column header="Client" style="min-width: 160px">
            <template #body="{ data }: { data: MemberPolicyRole }">
              <RouterLink
                v-if="data.customer_code"
                :to="`/accounts/${data.customer_code}`"
                class="text-sm text-surface-700 no-underline hover:text-primary hover:underline"
              >
                {{ data.client_name ?? data.customer_code }}
              </RouterLink>
              <span v-else class="text-sm text-surface-500">No linked account</span>
            </template>
          </Column>
          <Column header="Line of Business" style="min-width: 140px">
            <template #body="{ data }: { data: MemberPolicyRole }">
              <span class="text-sm text-surface-700">{{ data.line_of_business ?? "—" }}</span>
            </template>
          </Column>
          <Column header="Role" style="width: 120px">
            <template #body="{ data }: { data: MemberPolicyRole }">
              <Tag
                :value="data.role_type === 'driver' ? 'Driver' : 'Insured'"
                :severity="data.role_type === 'driver' ? 'secondary' : 'info'"
                class="text-xs!"
              />
            </template>
          </Column>
          <Column header="Detail" style="width: 140px">
            <template #body="{ data }: { data: MemberPolicyRole }">
              <span class="text-sm capitalize text-surface-500">{{
                data.role.replace("_", " ")
              }}</span>
            </template>
          </Column>
          <Column header="Status" style="width: 100px">
            <template #body="{ data }: { data: MemberPolicyRole }">
              <Tag
                :value="data.removed_date ? 'Removed' : data.is_active ? 'Active' : 'Inactive'"
                :severity="data.is_active ? 'success' : 'secondary'"
                class="text-xs!"
              />
            </template>
          </Column>
        </DataTable>
      </section>

      <EmailComposerDialog
        v-if="showMemberEmailDialog"
        v-model:visible="showMemberEmailDialog"
        :customer-code="memberPrimaryCustomerCode"
        :client-name="displayName"
        :initial-to="memberEmailTarget"
        :recipient-suggestions="memberEmailSuggestions"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onActivated } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Tag from "primevue/tag";
import Button from "primevue/button";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Dialog from "primevue/dialog";
import EmailComposerDialog from "@/components/email/EmailComposerDialog.vue";
import Avatar from "primevue/avatar";
import InputText from "primevue/inputtext";
import ProgressSpinner from "primevue/progressspinner";
import PageLoadState from "@/components/ui/PageLoadState.vue";
import { formatDate } from "@/utils/formatters";
import MemberProfileEditDialog from "@/components/members/MemberProfileEditDialog.vue";
import GoogleContactSyncDialog from "@/components/contacts/GoogleContactSyncDialog.vue";
import {
  membersApi,
  type AccountMember,
  type MemberDetail,
  type MemberPolicyRole,
} from "@/services/membersApi";
import { googleContactsApi, type GoogleContact } from "@/services/googleContactsApi";
import { googleCalendarApi } from "@/services/googleCalendarApi";
import { useAuthStore } from "@/stores/auth";
import { usePageTab } from "@/composables/usePageTab";
import { goBackOr } from "@/utils/navigation";

const route = useRoute();
const router = useRouter();
const toast = useToast();
const confirm = useConfirm();
const auth = useAuthStore();
const canWriteMember = computed(() =>
  auth.isAdmin || (typeof auth.hasPermission === "function" ? auth.hasPermission("clients.write") : true),
);
const canDeleteMember = computed(() =>
  auth.isAdmin || (typeof auth.hasPermission === "function" ? auth.hasPermission("clients.delete") : false),
);
const { setTabTitle } = usePageTab();

const member = ref<MemberDetail | null>(null);
const loading = ref(false);
const loadError = ref<string | null>(null);
const deleting = ref(false);
const editVisible = ref(false);

function onMemberSaved(updated: AccountMember) {
  if (!member.value) return;
  Object.assign(member.value, updated);
}

const memberId = computed(() => Number(route.params.id));

const displayName = computed(() => {
  if (!member.value) return "";
  if (member.value.member_type === "entity") return member.value.company_name ?? "(entity)";
  const parts = [member.value.first_name, member.value.last_name].filter(Boolean);
  return parts.join(" ") || "(unnamed)";
});

watch(displayName, (name) => {
  if (name) setTabTitle(name);
});

const showMemberEmailDialog = ref(false);
const memberEmailTarget = ref("");

const memberPrimaryCustomerCode = computed(() => {
  const activeAccounts = (member.value?.accounts ?? []).filter((a) => !a.end_date);
  return activeAccounts[0]?.customer_code ?? member.value?.accounts?.[0]?.customer_code ?? null;
});

function goBack() {
  const fallback = memberPrimaryCustomerCode.value
    ? `/accounts/${memberPrimaryCustomerCode.value}`
    : "/dashboard";
  goBackOr(router, fallback);
}

const memberEmailSuggestions = computed(() =>
  (member.value?.emails ?? [])
    .filter((e) => Boolean(e.email))
    .map((e) => ({ label: displayName.value || e.type || "Email", email: e.email })),
);

function openMemberEmail(email: string) {
  memberEmailTarget.value = email;
  showMemberEmailDialog.value = true;
}

function confirmDeleteMember() {
  if (!member.value) return;
  const accountCount = member.value.accounts.filter((a) => !a.end_date).length;
  const roleCount = member.value.policy_roles.length;
  const details = [
    accountCount ? `${accountCount} active account link${accountCount !== 1 ? "s" : ""}` : null,
    roleCount ? `${roleCount} policy role${roleCount !== 1 ? "s" : ""}` : null,
  ].filter(Boolean);
  confirm.require({
    header: "Delete Member",
    message:
      `Permanently delete "${displayName.value}"? This cannot be undone.` +
      (details.length ? ` This will also remove: ${details.join(", ")}.` : ""),
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Delete",
    acceptProps: { severity: "danger" },
    rejectLabel: "Cancel",
    rejectProps: { severity: "secondary", text: true },
    accept: deleteMember,
  });
}

async function deleteMember() {
  if (!member.value) return;
  deleting.value = true;
  try {
    await membersApi.delete(member.value.id, member.value.version);
    toast.add({ severity: "success", summary: "Member deleted", life: 3000 });
    router.push(auth.isAdmin ? "/admin/members" : "/dashboard");
  } catch (err: unknown) {
    const resp = (
      err as {
        response?: {
          status?: number;
          data?: {
            message?: string;
            account_link_count?: number;
            policy_insured_count?: number;
            driver_count?: number;
          };
        };
      }
    )?.response;
    if (resp?.status === 400 && resp.data?.message) {
      const d = resp.data;
      const reasons = [
        d.account_link_count ? `${d.account_link_count} account link(s)` : null,
        d.policy_insured_count ? `${d.policy_insured_count} policy insured record(s)` : null,
        d.driver_count ? `${d.driver_count} driver record(s)` : null,
      ].filter(Boolean);
      toast.add({
        severity: "error",
        summary: "Cannot delete member",
        detail: reasons.length ? `${d.message} (${reasons.join(", ")})` : d.message,
        life: 7000,
      });
    } else {
      toast.add({ severity: "error", summary: "Failed to delete member", life: 4000 });
    }
  } finally {
    deleting.value = false;
  }
}

// ── Google Contact sync ────────────────────────────────────────────────────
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
const gcSyncVisible = ref(false);

function onGcSynced(updated: GoogleContact) {
  linkedContact.value = updated;
}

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
    const r = await googleContactsApi.byMember(memberId.value);
    linkedContact.value = r.data.data;
  } catch {
    linkedContact.value = null;
  } finally {
    loadingGoogle.value = false;
  }
}

function primeGoogleSearch() {
  gcFindQuery.value = displayName.value;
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
  if (!gcFindSelected.value || !member.value) return;
  gcLinkLoading.value = true;
  try {
    await googleContactsApi.linkMember(gcFindSelected.value.id, member.value.id);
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
  if (!member.value) return;
  gcCreateLoading.value = true;
  try {
    await googleContactsApi.createAndLink({
      member_id: member.value.id,
      given_name: member.value.first_name ?? null,
      family_name: member.value.last_name ?? null,
      phones: (member.value.phones ?? [])
        .filter((p) => p.number.trim())
        .map((p) => ({ value: p.number, type: p.type })),
      emails: (member.value.emails ?? [])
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

async function load() {
  loading.value = true;
  loadError.value = null;
  try {
    member.value = await membersApi.get(memberId.value);
  } catch {
    loadError.value = "Could not load member profile.";
  } finally {
    loading.value = false;
  }
}

let firstActivation = true;

onMounted(async () => {
  await Promise.all([load(), checkGcalStatus()]);
  await loadLinkedContact();
});

onActivated(async () => {
  if (firstActivation) {
    firstActivation = false;
    return;
  }
  await Promise.all([load(), checkGcalStatus()]);
  await loadLinkedContact();
});
</script>

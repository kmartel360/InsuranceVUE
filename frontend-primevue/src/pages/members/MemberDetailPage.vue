<template>
  <div>
    <PageLoadState
      v-if="loading || loadError"
      :loading="loading"
      :error="loadError"
      :on-retry="load"
    />

    <template v-else-if="member">
      <!-- Header -->
      <div class="flex items-center justify-between mb-6">
        <div class="flex items-center gap-3">
          <Button
            icon="pi pi-arrow-left"
            text
            rounded
            severity="secondary"
            @click="router.back()"
          />
          <div>
            <div class="flex items-center gap-2">
              <h2 class="text-2xl font-bold text-surface-900 m-0">{{ displayName }}</h2>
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
            <p class="text-sm text-surface-500 m-0 mt-0.5">
              Global member profile — independent of any single account
            </p>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <Button
            label="Edit"
            icon="pi pi-pencil"
            severity="secondary"
            text
            @click="editVisible = true"
          />
          <Button
            v-if="auth.isAdmin"
            label="Delete Member"
            icon="pi pi-trash"
            severity="danger"
            text
            :loading="deleting"
            @click="confirmDeleteMember"
          />
        </div>
      </div>

      <div class="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <!-- Profile -->
        <Card class="detail-card lg:col-span-2">
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Profile</span
            >
          </template>
          <template #content>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div v-if="member.member_type !== 'entity'">
                <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">
                  Date of Birth
                </p>
                <p class="text-sm text-surface-900 m-0 mt-0.5">{{ formatDate(member.dob) }}</p>
              </div>
              <div>
                <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">
                  Phones
                </p>
                <p v-if="!member.phones?.length" class="text-sm text-surface-300 m-0 mt-0.5">—</p>
                <p
                  v-for="(p, i) in member.phones"
                  :key="i"
                  class="text-sm text-surface-900 m-0 mt-0.5"
                >
                  <a :href="'tel:' + p.number" class="text-primary hover:underline">{{
                    p.number
                  }}</a>
                  <span class="text-surface-400 ml-1 capitalize">({{ p.type }})</span>
                </p>
              </div>
              <div>
                <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">
                  Emails
                </p>
                <p v-if="!member.emails?.length" class="text-sm text-surface-300 m-0 mt-0.5">—</p>
                <p
                  v-for="(e, i) in member.emails"
                  :key="i"
                  class="text-sm text-surface-900 m-0 mt-0.5"
                >
                  <a :href="'mailto:' + e.email" class="text-primary hover:underline">{{
                    e.email
                  }}</a>
                  <span class="text-surface-400 ml-1 capitalize">({{ e.type }})</span>
                </p>
              </div>
              <div class="sm:col-span-2">
                <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">
                  Addresses
                </p>
                <p v-if="!member.addresses?.length" class="text-sm text-surface-300 m-0 mt-0.5">
                  —
                </p>
                <p
                  v-for="(a, i) in member.addresses"
                  :key="i"
                  class="text-sm text-surface-900 m-0 mt-0.5"
                >
                  {{
                    [a.address1, a.address2, a.city, a.province, a.postal_code]
                      .filter(Boolean)
                      .join(", ")
                  }}
                  <Tag v-if="a.is_primary" value="Primary" severity="info" class="text-xs! ml-1" />
                </p>
              </div>
              <div v-if="member.notes" class="sm:col-span-2">
                <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">
                  Notes
                </p>
                <p class="text-sm text-surface-700 m-0 mt-0.5 whitespace-pre-wrap">
                  {{ member.notes }}
                </p>
              </div>
            </div>
          </template>
        </Card>

        <div class="flex flex-col gap-4">
          <!-- Accounts -->
          <Card class="detail-card">
            <template #title>
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
                Accounts
                <span class="text-xs text-surface-400 font-normal ml-1"
                  >({{ member.accounts.length }})</span
                >
              </span>
            </template>
            <template #content>
              <div v-if="!member.accounts.length" class="text-sm text-surface-400 py-2">
                Not linked to any account.
              </div>
              <div v-else class="flex flex-col gap-2">
                <RouterLink
                  v-for="a in member.accounts"
                  :key="a.link_id"
                  :to="`/accounts/${a.customer_code}`"
                  class="rounded-lg border border-surface-200 hover:border-surface-300 px-3 py-2 no-underline transition-colors"
                  :class="a.end_date ? 'opacity-60' : ''"
                >
                  <div class="flex items-center justify-between gap-2">
                    <span class="text-sm font-semibold text-surface-900 truncate">{{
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
                  <p class="text-xs text-surface-400 m-0 mt-0.5">
                    {{ a.customer_type === "commercial" ? "Commercial" : "Personal" }}
                    <span v-if="a.relationship" class="ml-1">· {{ a.relationship }}</span>
                    <span v-if="a.is_primary" class="ml-1">· Primary</span>
                    <span v-if="a.end_date" class="ml-1 text-orange-500"
                      >· ended {{ a.end_date }}</span
                    >
                    <span v-else-if="!a.active" class="ml-1 text-orange-500"
                      >· inactive account</span
                    >
                  </p>
                </RouterLink>
              </div>
            </template>
          </Card>

          <!-- Google Contact -->
          <Card class="detail-card">
            <template #title>
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                >Google Contact</span
              >
            </template>
            <template #content>
              <div v-if="loadingGoogle" class="flex justify-center py-4">
                <ProgressSpinner style="width: 28px; height: 28px" />
              </div>
              <div v-else-if="!gcalConnected" class="text-sm">
                <p class="text-surface-500 m-0 mb-2">
                  Connect your Google account to sync contacts.
                </p>
                <Button
                  label="Connect Google Account"
                  icon="pi pi-google"
                  size="small"
                  severity="secondary"
                  @click="router.push('/activities')"
                />
              </div>
              <div v-else-if="linkedContact" class="flex flex-col gap-3">
                <div class="flex items-center gap-2.5">
                  <Avatar
                    :image="linkedContact.photo_url || undefined"
                    :label="linkedContact.photo_url ? undefined : gcAvatarInitials(linkedContact)"
                    shape="circle"
                    class="bg-primary/10! text-primary! font-bold shrink-0"
                  />
                  <div class="min-w-0">
                    <div class="text-sm font-semibold text-surface-900 truncate">
                      {{ linkedContact.display_name || "(no name)" }}
                    </div>
                    <div
                      v-if="linkedContact.organization"
                      class="text-xs text-surface-500 truncate"
                    >
                      {{ linkedContact.organization }}
                    </div>
                  </div>
                </div>
                <div v-if="linkedContact.emails.length" class="text-sm text-surface-700 truncate">
                  {{ linkedContact.emails[0]!.value }}
                </div>
                <div v-if="linkedContact.phone_numbers.length" class="text-sm text-surface-700">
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
                <p class="text-sm text-surface-400 m-0">Not linked to a Google contact.</p>
                <div v-if="member.member_type !== 'entity'" class="flex gap-2 flex-wrap">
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
            </template>
          </Card>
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
        :style="{ width: '480px' }"
      >
        <div class="flex flex-col gap-3">
          <div class="flex gap-2">
            <InputText
              v-model="gcFindQuery"
              placeholder="Search Google contacts…"
              class="flex-1"
              @keyup.enter="searchGoogleContacts"
            />
            <Button icon="pi pi-search" :loading="gcFindLoading" @click="searchGoogleContacts" />
          </div>
          <div v-if="gcFindLoading" class="flex justify-center py-6">
            <ProgressSpinner style="width: 28px; height: 28px" />
          </div>
          <div
            v-else-if="gcFindSearched && !gcFindResults.length"
            class="text-sm text-surface-400 text-center py-4"
          >
            No matches found
          </div>
          <div v-else class="flex flex-col gap-1 max-h-72 overflow-y-auto">
            <button
              v-for="c in gcFindResults"
              :key="c.id"
              type="button"
              class="flex items-center gap-2.5 p-2 rounded-lg border text-left transition-colors"
              :class="
                gcFindSelected?.id === c.id
                  ? 'border-primary bg-primary/5'
                  : 'border-surface-200 hover:border-surface-300'
              "
              @click="gcFindSelected = c"
            >
              <Avatar
                :image="c.photo_url || undefined"
                :label="c.photo_url ? undefined : gcAvatarInitials(c)"
                shape="circle"
                class="bg-primary/10! text-primary! font-bold text-xs shrink-0"
              />
              <div class="min-w-0">
                <div class="text-sm font-semibold text-surface-900 truncate">
                  {{ c.display_name || "(no name)" }}
                </div>
                <div class="text-xs text-surface-500 truncate">
                  {{ c.emails[0]?.value || c.phone_numbers[0]?.value || "" }}
                </div>
              </div>
            </button>
          </div>
        </div>
        <template #footer>
          <Button label="Cancel" severity="secondary" text @click="gcFindVisible = false" />
          <Button
            label="Link"
            :disabled="!gcFindSelected"
            :loading="gcLinkLoading"
            @click="confirmGoogleLink"
          />
        </template>
      </Dialog>

      <!-- Policy roles -->
      <Card class="detail-card mt-4">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
            Policy Roles
            <span class="text-xs text-surface-400 font-normal ml-1"
              >({{ member.policy_roles.length }})</span
            >
          </span>
        </template>
        <template #content>
          <div v-if="!member.policy_roles.length" class="text-sm text-surface-400 py-2">
            Not named as an insured or driver on any policy.
          </div>
          <DataTable v-else :value="member.policy_roles" size="small" striped-rows>
            <Column header="Policy #" style="width: 140px">
              <template #body="{ data }: { data: MemberPolicyRole }">
                <RouterLink
                  v-if="data.auto_policy_id"
                  :to="`/auto-policies/${data.auto_policy_id}`"
                  class="text-sm font-semibold text-primary hover:underline"
                  >{{ data.policy_number }}</RouterLink
                >
                <span v-else class="text-sm font-semibold text-surface-900">{{
                  data.policy_number
                }}</span>
              </template>
            </Column>
            <Column header="Client" style="min-width: 160px">
              <template #body="{ data }: { data: MemberPolicyRole }">
                <RouterLink
                  v-if="data.customer_code"
                  :to="`/accounts/${data.customer_code}`"
                  class="text-sm text-primary hover:underline"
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
                <span class="text-sm text-surface-500 capitalize">{{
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
        </template>
      </Card>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Card from "primevue/card";
import Tag from "primevue/tag";
import Button from "primevue/button";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Dialog from "primevue/dialog";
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

const route = useRoute();
const router = useRouter();
const toast = useToast();
const confirm = useConfirm();
const auth = useAuthStore();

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

onMounted(async () => {
  await Promise.all([load(), checkGcalStatus()]);
  await loadLinkedContact();
});
</script>

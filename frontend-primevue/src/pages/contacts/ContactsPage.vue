<template>
  <div class="space-y-4">
    <!-- Page header -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
          Additional Interests
        </h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          Mortgagees, lienholders, and additional insured contacts
        </p>
      </div>
      <Button label="New Additional Interest" icon="pi pi-plus" size="small" @click="openNew" />
    </header>

    <!-- Search toolbar -->
    <section class="im-panel flex flex-wrap items-center justify-between gap-3 px-4 py-2.5">
      <IconField class="w-full sm:w-80">
        <InputIcon class="pi pi-search" />
        <InputText
          v-model="search"
          placeholder="Search by name, city or province…"
          size="small"
          class="w-full"
        />
      </IconField>
      <span class="text-xs font-medium tabular-nums text-surface-500">
        {{ filteredContacts.length }}
        {{ filteredContacts.length === 1 ? "contact" : "contacts" }}
      </span>
    </section>

    <!-- Table -->
    <section class="im-panel overflow-hidden">
      <DataTable
        :value="filteredContacts"
        :loading="loading"
        paginator
        :rows="15"
        :rows-per-page-options="[15, 30, 50]"
        size="small"
        striped-rows
        sort-field="name"
        :sort-order="1"
      >
        <template #empty>
          <span v-if="search">No contacts match "{{ search }}"</span>
          <span v-else>No contacts found.</span>
        </template>
        <template #loading>Loading contacts…</template>

        <Column field="name" header="Name" sortable>
          <template #body="{ data: row }: { data: AdditionalInterest }">
            <div class="min-w-0">
              <span class="block text-sm font-semibold text-surface-900">{{ row.name }}</span>
              <div class="md:hidden mt-0.5 text-xs text-surface-500 truncate tabular-nums">
                {{ [formatAddress(row), row.city, row.province, row.postal_code].filter((v) => v && v !== "—").join(", ") || "No address on file" }}
              </div>
            </div>
          </template>
        </Column>

        <Column
          header="Address"
          header-class="hidden md:table-cell"
          body-class="hidden md:table-cell"
          style="min-width: 200px"
        >
          <template #body="{ data: row }: { data: AdditionalInterest }">
            <span class="text-sm text-surface-700">{{ formatAddress(row) }}</span>
          </template>
        </Column>

        <Column
          field="city"
          header="City"
          sortable
          header-class="hidden sm:table-cell"
          body-class="hidden sm:table-cell"
          style="min-width: 120px"
        >
          <template #body="{ data: row }: { data: AdditionalInterest }">
            <span class="text-sm text-surface-700">{{ row.city ?? "—" }}</span>
          </template>
        </Column>

        <Column
          field="province"
          header="Prov."
          sortable
          header-class="hidden md:table-cell"
          body-class="hidden md:table-cell"
          style="width: 80px"
        >
          <template #body="{ data: row }: { data: AdditionalInterest }">
            <span class="text-sm text-surface-500">{{ row.province ?? "—" }}</span>
          </template>
        </Column>

        <Column
          field="postal_code"
          header="Postal"
          header-class="hidden lg:table-cell"
          body-class="hidden lg:table-cell"
          style="width: 100px"
        >
          <template #body="{ data: row }: { data: AdditionalInterest }">
            <span class="text-sm tabular-nums text-surface-700">{{
              row.postal_code ?? "—"
            }}</span>
          </template>
        </Column>

        <Column
          header="Created"
          header-class="hidden lg:table-cell"
          body-class="hidden lg:table-cell"
          style="width: 110px"
        >
          <template #body="{ data: row }: { data: AdditionalInterest }">
            <span class="text-sm tabular-nums text-surface-700">{{
              row.created_at ? formatDate(row.created_at) : "—"
            }}</span>
          </template>
        </Column>

        <!-- Actions -->
        <Column header="" style="width: 90px">
          <template #body="{ data: row }: { data: AdditionalInterest }">
            <div class="flex gap-1">
              <Button
                icon="pi pi-pencil"
                size="small"
                severity="secondary"
                text
                aria-label="Edit contact"
                v-tooltip.top="'Edit'"
                @click="openEdit(row)"
              />
              <Button
                icon="pi pi-trash"
                size="small"
                severity="danger"
                text
                aria-label="Delete contact"
                v-tooltip.top="'Delete'"
                @click="confirmDelete(row)"
              />
            </div>
          </template>
        </Column>
      </DataTable>

      <div
        v-if="totalOverflow"
        class="border-t border-surface-200 bg-surface-50 px-4 py-2 text-xs text-surface-500"
      >
        Showing first 100 contacts. Use search to narrow results.
      </div>
    </section>

    <!-- Add / Edit dialog -->
    <ContactFormDialog
      :visible="dialogVisible"
      :editing-contact="editingContact"
      @update:visible="dialogVisible = $event"
      @saved="onContactSaved"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onActivated } from "vue";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Button from "primevue/button";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import InputText from "primevue/inputtext";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import { additionalInterestsApi, type AdditionalInterest } from "@/services/contactsApi";
import { fmtDate } from "@/utils/datetime";
import ContactFormDialog from "@/components/contacts/ContactFormDialog.vue";

// ─── State ───────────────────────────────────────────────────────────────────

const toast = useToast();
const confirm = useConfirm();

const contacts = ref<AdditionalInterest[]>([]);
const loading = ref(false);
const totalOverflow = ref(false);

const search = ref("");

// ─── Derived ─────────────────────────────────────────────────────────────────

const filteredContacts = computed(() => {
  const q = search.value.trim().toLowerCase();
  if (!q) return contacts.value;
  return contacts.value.filter(
    (c) =>
      c.name.toLowerCase().includes(q) ||
      c.city?.toLowerCase().includes(q) ||
      c.province?.toLowerCase().includes(q) ||
      c.postal_code?.toLowerCase().includes(q),
  );
});

// ─── Load ─────────────────────────────────────────────────────────────────────

async function loadContacts() {
  loading.value = true;
  try {
    const result = await additionalInterestsApi.list({ page: 1, per_page: 100 });
    contacts.value = result.data;
    totalOverflow.value = result.pagination.total > 100;
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load contacts.",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
}

onMounted(loadContacts);
onActivated(loadContacts);

// ─── Dialog / form ───────────────────────────────────────────────────────────

const dialogVisible = ref(false);
const editingContact = ref<AdditionalInterest | null>(null);

function openNew() {
  editingContact.value = null;
  dialogVisible.value = true;
}

function openEdit(contact: AdditionalInterest) {
  editingContact.value = contact;
  dialogVisible.value = true;
}

function onContactSaved(contact: AdditionalInterest) {
  const idx = contacts.value.findIndex((c) => c.id === contact.id);
  if (idx !== -1) {
    contacts.value[idx] = contact;
  } else {
    contacts.value.push(contact);
  }
}

// ─── Delete ───────────────────────────────────────────────────────────────────

function confirmDelete(contact: AdditionalInterest) {
  confirm.require({
    message: `Delete "${contact.name}"? This cannot be undone.`,
    header: "Delete Additional Interest",
    icon: "pi pi-exclamation-triangle",
    acceptProps: { severity: "danger" },
    acceptLabel: "Delete",
    rejectLabel: "Cancel",
    accept: () => deleteContact(contact),
  });
}

async function deleteContact(contact: AdditionalInterest) {
  try {
    await additionalInterestsApi.delete(contact.id);
    contacts.value = contacts.value.filter((c) => c.id !== contact.id);
    toast.add({
      severity: "success",
      summary: "Deleted",
      detail: `"${contact.name}" removed.`,
      life: 3000,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to delete contact.",
      life: 4000,
    });
  }
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function formatAddress(c: AdditionalInterest): string {
  const parts = [c.address1, c.address2].filter(Boolean);
  return parts.join(", ") || "—";
}

function formatDate(dateStr: string): string {
  return fmtDate(dateStr);
}
</script>

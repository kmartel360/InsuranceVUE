<template>
  <div>
    <!-- Page header -->
    <div class="flex items-center justify-between mb-6">
      <h2 class="text-xl font-semibold text-surface-900 m-0">Additional Interests</h2>
      <Button label="New Additional Interest" icon="pi pi-plus" size="small" @click="openNew" />
    </div>

    <Card>
      <template #content>
        <!-- Search -->
        <div class="mb-4">
          <IconField>
            <InputIcon class="pi pi-search" />
            <InputText
              v-model="search"
              placeholder="Search by name, city or province…"
              class="w-full"
            />
          </IconField>
        </div>

        <!-- Table -->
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

          <Column field="name" header="Name" sortable style="min-width: 180px">
            <template #body="{ data: row }: { data: AdditionalInterest }">
              <span class="text-sm font-semibold text-surface-900">{{ row.name }}</span>
            </template>
          </Column>

          <Column header="Address" style="min-width: 200px">
            <template #body="{ data: row }: { data: AdditionalInterest }">
              <span class="text-sm text-surface-700">{{ formatAddress(row) }}</span>
            </template>
          </Column>

          <Column field="city" header="City" sortable style="min-width: 120px">
            <template #body="{ data: row }: { data: AdditionalInterest }">
              <span class="text-sm text-surface-700">{{ row.city ?? "—" }}</span>
            </template>
          </Column>

          <Column field="province" header="Prov." sortable style="width: 80px">
            <template #body="{ data: row }: { data: AdditionalInterest }">
              <span class="text-sm text-surface-500">{{ row.province ?? "—" }}</span>
            </template>
          </Column>

          <Column field="postal_code" header="Postal" style="width: 100px">
            <template #body="{ data: row }: { data: AdditionalInterest }">
              <span class="text-sm text-surface-700">{{ row.postal_code ?? "—" }}</span>
            </template>
          </Column>

          <Column header="Created" style="width: 110px">
            <template #body="{ data: row }: { data: AdditionalInterest }">
              <span class="text-sm text-surface-700">{{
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
                  rounded
                  v-tooltip.top="'Edit'"
                  @click="openEdit(row)"
                />
                <Button
                  icon="pi pi-trash"
                  size="small"
                  severity="danger"
                  text
                  rounded
                  v-tooltip.top="'Delete'"
                  @click="confirmDelete(row)"
                />
              </div>
            </template>
          </Column>
        </DataTable>

        <p v-if="totalOverflow" class="text-xs text-surface-400 mt-2 m-0">
          Showing first 100 contacts. Use search to narrow results.
        </p>
      </template>
    </Card>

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
import Card from "primevue/card";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import InputText from "primevue/inputtext";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import { additionalInterestsApi, type AdditionalInterest } from "@/services/contactsApi";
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
  try {
    const d = dateStr.includes("T") ? new Date(dateStr) : new Date(dateStr + "T00:00:00");
    return d.toLocaleDateString("en-CA", {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  } catch {
    return dateStr;
  }
}
</script>

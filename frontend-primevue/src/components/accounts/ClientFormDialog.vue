<template>
  <Dialog
    v-model:visible="visible"
    :header="stepHeader"
    :style="{ width: 'min(96vw, 680px)' }"
    :modal="true"
    @hide="onHide"
  >
    <!-- Step indicator -->
    <div class="flex items-center gap-2 mb-5">
      <template v-for="(label, i) in ['Type', 'Member', 'Account']" :key="i">
        <div class="flex items-center gap-1.5">
          <div
            class="w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold transition-colors"
            :class="
              step > i + 1
                ? 'bg-primary text-white'
                : step === i + 1
                  ? 'bg-primary text-white'
                  : 'bg-surface-100 text-surface-400'
            "
          >
            <i v-if="step > i + 1" class="pi pi-check text-xs" />
            <span v-else>{{ i + 1 }}</span>
          </div>
          <span
            class="text-xs font-medium"
            :class="step === i + 1 ? 'text-surface-900' : 'text-surface-400'"
            >{{ label }}</span
          >
        </div>
        <div v-if="i < 2" class="flex-1 h-px bg-surface-200" />
      </template>
    </div>

    <!-- STEP 1 - Account type -->
    <div v-if="step === 1" class="space-y-4">
      <p class="text-sm text-surface-500 m-0">What type of account is this?</p>
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div
          v-for="t in ['personal', 'commercial'] as const"
          :key="t"
          class="border rounded-[2px] p-5 cursor-pointer transition-all"
          :class="
            form.customer_type === t
              ? 'border-primary bg-primary/5 shadow-sm'
              : 'border-surface-200 hover:border-surface-300'
          "
          @click="form.customer_type = t"
        >
          <i
            :class="[
              'pi text-2xl block mb-2',
              t === 'personal' ? 'pi-user' : 'pi-building',
              form.customer_type === t ? 'text-primary' : 'text-surface-400',
            ]"
          />
          <p
            class="text-sm font-semibold m-0 capitalize"
            :class="form.customer_type === t ? 'text-primary' : 'text-surface-700'"
          >
            {{ t }}
          </p>
          <p class="text-xs text-surface-400 m-0 mt-0.5">
            <template v-if="t === 'personal'">Individual / family</template>
            <template v-else>Business / corporation</template>
          </p>
        </div>
      </div>

      <!-- Prospect vs client -->
      <div
        class="flex items-center justify-between gap-3 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2.5"
      >
        <div>
          <p class="text-sm font-semibold text-surface-900 m-0">Prospect</p>
          <p class="text-xs text-surface-500 m-0">
            Not yet a client — track them in the sales pipeline. Convert to a client anytime.
          </p>
        </div>
        <ToggleSwitch v-model="form.is_prospect" input-id="client-form-is-prospect" />
      </div>
      <div v-if="form.is_prospect" class="space-y-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Source</label
        >
        <Select
          v-model="form.source"
          :options="sourceOptions"
          option-label="label"
          option-value="value"
          placeholder="Select source"
          show-clear
          class="w-full"
        />
      </div>
    </div>

    <!-- STEP 2 - Member -->
    <div v-else-if="step === 2" class="space-y-4">
      <!-- Commercial entity name -->
      <div v-if="form.customer_type === 'commercial'" class="space-y-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
          Company / Entity Name <span class="text-red-500">*</span>
        </label>
        <InputText
          v-model="entityName"
          class="w-full"
          placeholder="ABC Corp Ltd."
          maxlength="128"
        />
      </div>

      <!-- Search vs create toggle -->
      <div
        v-if="form.customer_type !== 'commercial'"
        class="flex items-center gap-2 rounded-[2px] border border-surface-200 p-1"
      >
        <button
          v-for="m in ['search', 'new'] as const"
          :key="m"
          class="flex-1 py-2 rounded-md text-sm font-medium transition-colors"
          :class="
            memberMode === m
              ? 'bg-primary text-white shadow-sm'
              : 'text-surface-500 hover:text-surface-700'
          "
          @click="memberMode = m"
        >
          <i :class="['pi mr-1.5', m === 'search' ? 'pi-search' : 'pi-user-plus']" />
          {{ m === "search" ? "Find existing member" : "Create new member" }}
        </button>
      </div>

      <!-- SEARCH panel -->
      <div v-if="memberMode === 'search' && form.customer_type !== 'commercial'" class="space-y-3">
        <div class="flex gap-2">
          <InputText
            v-model="searchQuery"
            placeholder="Search by name, phone or email..."
            class="flex-1"
            @keyup.enter="runSearch"
          />
          <Button icon="pi pi-search" :loading="searchLoading" @click="runSearch" />
        </div>

        <div v-if="searchResults.length" class="space-y-1 max-h-64 overflow-y-auto pr-1">
          <div
            v-for="m in searchResults"
            :key="m.id"
            class="flex items-center justify-between rounded-[2px] border px-3 py-2.5 cursor-pointer transition-colors"
            :class="
              selectedExistingMember?.id === m.id
                ? 'border-primary bg-primary/5'
                : 'border-surface-200 hover:border-surface-300'
            "
            @click="selectExistingMember(m)"
          >
            <div class="min-w-0">
              <p class="text-sm font-semibold text-surface-900 m-0">
                {{ memberDisplayName(m) }}
              </p>
              <p class="text-xs text-surface-400 m-0 mt-0.5">
                {{ repAccount(m)?.name ?? "" }}
                <span class="ml-1 capitalize">({{ repAccount(m)?.customer_type ?? "" }})</span>
                <span v-if="repAccount(m) && !repAccount(m)?.active" class="ml-1 text-amber-700"
                  >inactive account</span
                >
              </p>
            </div>
            <div class="flex items-center gap-2 ml-3 shrink-0">
              <Tag
                :value="m.member_type === 'insured' ? 'Insured' : 'Contact'"
                :severity="m.member_type === 'insured' ? 'info' : 'secondary'"
                class="text-xs!"
              />
              <i
                v-if="selectedExistingMember?.id === m.id"
                class="pi pi-check-circle text-primary"
              />
            </div>
          </div>
        </div>
        <p
          v-else-if="searchDone && !searchResults.length"
          class="text-sm text-surface-400 m-0 text-center py-3"
        >
          No members found. Switch to "Create new member" to add them.
        </p>

        <div
          v-if="selectedExistingMember"
          class="rounded-[2px] bg-primary/5 border border-primary/20 px-3 py-2.5"
        >
          <p class="text-xs font-semibold text-primary uppercase tracking-wider m-0">Selected</p>
          <p class="text-sm text-surface-900 m-0 mt-0.5">
            {{ memberDisplayName(selectedExistingMember) }}
            <span v-if="repAccount(selectedExistingMember)" class="text-xs text-surface-400 ml-1"
              >· already on {{ repAccount(selectedExistingMember)?.name }}</span
            >
          </p>
          <p class="text-xs text-surface-400 m-0 mt-1">
            This existing member will be linked to the new account (not duplicated).
          </p>
        </div>
      </div>

      <!-- CREATE NEW panel -->
      <div
        v-if="memberMode === 'new' || form.customer_type === 'commercial'"
        class="space-y-4 overflow-y-auto max-h-[60vh] pr-1"
      >
        <!-- Name + DOB + relationship -->
        <div v-if="form.customer_type !== 'commercial'" class="space-y-3">
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div class="space-y-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                First Name <span class="text-red-500">*</span>
              </label>
              <InputText v-model="newMember.first_name" class="w-full" maxlength="64" />
            </div>
            <div class="space-y-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Last Name</label
              >
              <InputText v-model="newMember.last_name" class="w-full" maxlength="64" />
            </div>
          </div>
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div class="space-y-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Date of Birth</label
              >
              <DatePicker
                v-model="newMember.dob"
                dateFormat="yy-mm-dd"
                class="w-full"
                showButtonBar
              />
            </div>
            <div class="space-y-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Relationship</label
              >
              <Select
                v-model="newMember.relationship"
                :options="primaryRelationships"
                optionLabel="label"
                optionValue="value"
                placeholder="Select..."
                class="w-full"
                showClear
              />
            </div>
          </div>
        </div>

        <!-- Address -->
        <div class="space-y-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Address</label
          >
          <AddressAutocomplete v-model="newMember.address1" @address-selected="fillMemberAddress" />
          <InputText
            v-model="newMember.address2"
            placeholder="Apt / Suite (optional)"
            class="w-full mt-2"
          />
          <div class="grid grid-cols-1 gap-2 sm:grid-cols-3 mt-2">
            <InputText v-model="newMember.city" placeholder="City" class="w-full" />
            <Select
              v-model="newMember.province"
              :options="provinces"
              placeholder="Province"
              class="w-full"
            />
            <InputText v-model="newMember.postal_code" placeholder="Postal Code" class="w-full" />
          </div>
        </div>

        <!-- Phones -->
        <div class="space-y-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Phone Numbers</label
          >
          <div v-for="(p, i) in newMember.phones" :key="i" class="flex gap-2 mb-2">
            <Select v-model="p.type" :options="phoneTypes" class="w-28" />
            <InputText v-model="p.number" placeholder="Number" class="flex-1" maxlength="64" />
            <Button
              icon="pi pi-times"
              text
              severity="danger"
              size="small"
              @click="newMember.phones.splice(i, 1)"
            />
          </div>
          <Button
            icon="pi pi-plus"
            label="Add phone"
            text
            size="small"
            severity="secondary"
            @click="newMember.phones.push({ type: 'mobile', number: '' })"
          />
        </div>

        <!-- Emails -->
        <div class="space-y-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Email Addresses</label
          >
          <div v-for="(e, i) in newMember.emails" :key="i" class="flex gap-2 mb-2">
            <Select v-model="e.type" :options="emailTypes" class="w-28" />
            <InputText
              v-model="e.email"
              placeholder="Email"
              type="email"
              class="flex-1"
              maxlength="254"
            />
            <Button
              icon="pi pi-times"
              text
              severity="danger"
              size="small"
              @click="newMember.emails.splice(i, 1)"
            />
          </div>
          <Button
            icon="pi pi-plus"
            label="Add email"
            text
            size="small"
            severity="secondary"
            @click="newMember.emails.push({ type: 'personal', email: '' })"
          />
        </div>

        <!-- Additional members -->
        <template v-if="form.customer_type !== 'commercial'">
          <!-- Staged additional members list -->
          <div v-if="additionalMembers.length" class="space-y-2">
            <div
              v-for="(am, idx) in additionalMembers"
              :key="idx"
              class="flex items-center justify-between rounded-[2px] border border-surface-200 px-3 py-2"
            >
              <div class="min-w-0">
                <p class="text-sm font-semibold text-surface-900 m-0 truncate">
                  {{
                    am.mode === "search" && am.selected
                      ? memberDisplayName(am.selected)
                      : [am.first_name, am.last_name].filter(Boolean).join(" ") || "(unnamed)"
                  }}
                </p>
                <p class="text-xs text-surface-400 m-0">
                  {{ am.relationship || "additional member" }}
                  <span v-if="am.mode === 'search' && am.selected" class="ml-1"
                    >· already on {{ repAccount(am.selected)?.name }}</span
                  >
                </p>
              </div>
              <Button
                icon="pi pi-times"
                text
                rounded
                size="small"
                severity="secondary"
                @click="additionalMembers.splice(idx, 1)"
              />
            </div>
          </div>

          <!-- Add another member panel -->
          <div v-if="!showAddMember" class="pt-1">
            <Button
              label="Add another person"
              icon="pi pi-plus"
              text
              size="small"
              severity="secondary"
              @click="showAddMember = true"
            />
          </div>
          <div v-else class="rounded-[2px] border border-surface-200 p-3 space-y-3">
            <div class="flex items-center justify-between">
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
                Additional Person
              </p>
              <Button
                icon="pi pi-times"
                text
                rounded
                size="small"
                severity="secondary"
                @click="
                  showAddMember = false;
                  resetAddMember();
                "
              />
            </div>

            <!-- Search vs create toggle -->
            <div class="flex items-center gap-2 rounded-[2px] border border-surface-200 p-1">
              <button
                v-for="m in ['search', 'new'] as const"
                :key="m"
                class="flex-1 py-1.5 rounded-md text-xs font-medium transition-colors"
                :class="
                  addMemberMode === m
                    ? 'bg-primary text-white shadow-sm'
                    : 'text-surface-500 hover:text-surface-700'
                "
                @click="addMemberMode = m"
              >
                <i :class="['pi mr-1', m === 'search' ? 'pi-search' : 'pi-user-plus']" />
                {{ m === "search" ? "Find existing" : "Create new" }}
              </button>
            </div>

            <!-- Search panel -->
            <div v-if="addMemberMode === 'search'" class="space-y-2">
              <div class="flex gap-2">
                <InputText
                  v-model="addMemberSearchQuery"
                  placeholder="Name, phone or email..."
                  class="flex-1"
                  size="small"
                  @keyup.enter="runAddMemberSearch"
                />
                <Button
                  icon="pi pi-search"
                  size="small"
                  :loading="addMemberSearchLoading"
                  @click="runAddMemberSearch"
                />
              </div>
              <div v-if="addMemberSearchResults.length" class="space-y-1 max-h-40 overflow-y-auto">
                <div
                  v-for="r in addMemberSearchResults"
                  :key="r.id"
                  class="flex items-center justify-between rounded border px-2 py-1.5 cursor-pointer transition-colors text-sm"
                  :class="
                    addMemberSelected?.id === r.id
                      ? 'border-primary bg-primary/5'
                      : 'border-surface-200 hover:border-surface-300'
                  "
                  @click="addMemberSelected = addMemberSelected?.id === r.id ? null : r"
                >
                  <div class="min-w-0">
                    <span class="font-semibold text-surface-900">{{ memberDisplayName(r) }}</span>
                    <span v-if="repAccount(r)" class="text-xs text-surface-400 ml-1.5"
                      >· {{ repAccount(r)?.name }}</span
                    >
                  </div>
                  <i
                    v-if="addMemberSelected?.id === r.id"
                    class="pi pi-check-circle text-primary shrink-0"
                  />
                </div>
              </div>
              <p
                v-else-if="addMemberSearchDone"
                class="text-xs text-surface-400 m-0 text-center py-2"
              >
                No members found.
              </p>
            </div>

            <!-- Create panel -->
            <div v-else class="space-y-3">
              <div class="grid grid-cols-2 gap-2">
                <div class="space-y-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >First Name</label
                  >
                  <InputText
                    v-model="addMemberDraft.first_name"
                    class="w-full"
                    size="small"
                    maxlength="64"
                  />
                </div>
                <div class="space-y-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Last Name</label
                  >
                  <InputText
                    v-model="addMemberDraft.last_name"
                    class="w-full"
                    size="small"
                    maxlength="64"
                  />
                </div>
              </div>
              <div class="grid grid-cols-2 gap-2">
                <div class="space-y-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Date of Birth</label
                  >
                  <DatePicker
                    v-model="addMemberDraft.dob"
                    dateFormat="yy-mm-dd"
                    class="w-full"
                    showButtonBar
                  />
                </div>
                <div class="space-y-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                    >Relationship</label
                  >
                  <Select
                    v-model="addMemberDraft.relationship"
                    :options="secondPersonRelationships"
                    optionLabel="label"
                    optionValue="value"
                    class="w-full"
                  />
                </div>
              </div>
              <!-- Copy address from primary -->
              <Button
                v-if="newMember.address1"
                label="Copy address from primary member"
                icon="pi pi-clone"
                text
                size="small"
                severity="secondary"
                @click="copyPrimaryAddress"
              />
              <!-- Address -->
              <div class="space-y-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Address</label
                >
                <AddressAutocomplete
                  v-model="addMemberDraft.address1"
                  @address-selected="
                    (d) => {
                      addMemberDraft.address1 = d.street;
                      addMemberDraft.city = d.city;
                      addMemberDraft.province = d.province;
                      addMemberDraft.postal_code = d.postalCode;
                    }
                  "
                />
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 mt-1">
                  <InputText
                    v-model="addMemberDraft.city"
                    placeholder="City"
                    class="w-full"
                    size="small"
                  />
                  <Select
                    v-model="addMemberDraft.province"
                    :options="provinces"
                    placeholder="Prov"
                    class="w-full"
                  />
                  <InputText
                    v-model="addMemberDraft.postal_code"
                    placeholder="Postal"
                    class="w-full"
                    size="small"
                  />
                </div>
              </div>
              <!-- Phones -->
              <div class="space-y-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Phones</label
                >
                <div v-for="(p, i) in addMemberDraft.phones" :key="i" class="flex gap-2 mb-1">
                  <Select v-model="p.type" :options="phoneTypes" class="w-24" />
                  <InputText
                    v-model="p.number"
                    placeholder="Number"
                    class="flex-1"
                    size="small"
                    maxlength="64"
                  />
                  <Button
                    icon="pi pi-times"
                    text
                    severity="danger"
                    size="small"
                    @click="addMemberDraft.phones.splice(i, 1)"
                  />
                </div>
                <Button
                  icon="pi pi-plus"
                  label="Add phone"
                  text
                  size="small"
                  severity="secondary"
                  @click="addMemberDraft.phones.push({ type: 'mobile', number: '' })"
                />
              </div>
              <!-- Emails -->
              <div class="space-y-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Emails</label
                >
                <div v-for="(e, i) in addMemberDraft.emails" :key="i" class="flex gap-2 mb-1">
                  <Select v-model="e.type" :options="emailTypes" class="w-24" />
                  <InputText
                    v-model="e.email"
                    placeholder="Email"
                    type="email"
                    class="flex-1"
                    size="small"
                    maxlength="254"
                  />
                  <Button
                    icon="pi pi-times"
                    text
                    severity="danger"
                    size="small"
                    @click="addMemberDraft.emails.splice(i, 1)"
                  />
                </div>
                <Button
                  icon="pi pi-plus"
                  label="Add email"
                  text
                  size="small"
                  severity="secondary"
                  @click="addMemberDraft.emails.push({ type: 'personal', email: '' })"
                />
              </div>
            </div>

            <!-- Confirm staging -->
            <div class="flex justify-end pt-1 border-t border-surface-100">
              <Button
                label="Add to account"
                icon="pi pi-check"
                size="small"
                :disabled="
                  addMemberMode === 'search'
                    ? !addMemberSelected
                    : !addMemberDraft.first_name.trim()
                "
                @click="stageAdditionalMember"
              />
            </div>
          </div>
        </template>
      </div>
    </div>

    <!-- STEP 3 - Account details -->
    <div v-else-if="step === 3" class="space-y-4">
      <div v-if="!auth.user?.branch_id" class="space-y-1">
        <label
          for="new-account-branch"
          class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
        >
          Owning Branch
        </label>
        <Select
          v-model="form.branch_id"
          inputId="new-account-branch"
          :options="ownershipBranches"
          optionLabel="name"
          optionValue="id"
          :loading="branchesLoading"
          placeholder="Select a branch"
          class="w-full"
          filter
        />
        <p class="text-sm text-surface-500 m-0">
          Your profile has no default branch. Select the branch that will own this account.
        </p>
        <div v-if="branchesError" role="alert" class="flex items-center gap-2">
          <span class="text-sm text-red-600">{{ branchesError }}</span>
          <Button
            label="Retry"
            severity="secondary"
            text
            size="small"
            @click="loadOwnershipBranches"
          />
        </div>
      </div>
      <!-- Code -->
      <div class="space-y-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Customer Code</label
        >
        <div class="flex gap-2">
          <InputText
            v-model="form.customer_code"
            placeholder="123456"
            class="flex-1 tabular-nums"
            maxlength="6"
          />
          <Button
            icon="pi pi-refresh"
            severity="secondary"
            :loading="codeLoading"
            v-tooltip.top="'Generate a new code'"
            @click="fetchCode"
          />
        </div>
        <p v-if="codeError" class="text-xs text-red-500 mt-1 m-0">{{ codeError }}</p>
      </div>

      <!-- Summary of what will be created -->
      <div class="rounded-[2px] bg-surface-50 border border-surface-200 px-3 py-3 space-y-1.5">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
          Account will be created with
        </p>
        <div class="flex items-center gap-2">
          <i class="pi pi-user text-primary text-xs" />
          <span class="text-sm text-surface-700">
            <template v-if="form.customer_type === 'commercial'">{{ entityName }}</template>
            <template v-else-if="memberMode === 'search' && selectedExistingMember"
              >{{ memberDisplayName(selectedExistingMember) }} (existing member)</template
            >
            <template v-else>{{
              [newMember.first_name, newMember.last_name].filter(Boolean).join(" ") || "(unnamed)"
            }}</template>
          </span>
        </div>
        <div
          v-if="newMember.phones.length || (selectedExistingMember?.phones ?? []).length"
          class="flex items-center gap-2"
        >
          <i class="pi pi-phone text-surface-400 text-xs" />
          <span class="text-sm text-surface-500">
            {{
              (memberMode === "search" && selectedExistingMember
                ? (selectedExistingMember.phones ?? [])
                : newMember.phones
              ).length
            }}
            phone(s)
          </span>
        </div>
        <div
          v-if="newMember.emails.length || (selectedExistingMember?.emails ?? []).length"
          class="flex items-center gap-2"
        >
          <i class="pi pi-envelope text-surface-400 text-xs" />
          <span class="text-sm text-surface-500">
            {{
              (memberMode === "search" && selectedExistingMember
                ? (selectedExistingMember.emails ?? [])
                : newMember.emails
              ).length
            }}
            email(s)
          </span>
        </div>
        <div v-if="newMember.address1" class="flex items-center gap-2">
          <i class="pi pi-map-marker text-surface-400 text-xs" />
          <span class="text-sm text-surface-500"
            >{{ newMember.address1 }}, {{ newMember.city }}</span
          >
        </div>
        <p class="text-xs text-surface-400 m-0 mt-1">
          Address, phones and emails are stored on the member record and synced to the account
          automatically.
        </p>
      </div>

      <!-- Notes -->
      <div class="space-y-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Account Notes</label
        >
        <Textarea
          v-model="form.notes"
          rows="3"
          class="w-full"
          placeholder="Internal account notes..."
        />
      </div>

      <div class="flex items-center gap-3">
        <ToggleSwitch v-model="form.active" input-id="client-form-active" />
        <label for="client-form-active" class="text-sm text-surface-700 cursor-pointer"
          >Client is active</label
        >
      </div>
    </div>

    <!-- Footer -->
    <template #footer>
      <Button
        v-if="step > 1"
        label="Back"
        icon="pi pi-arrow-left"
        severity="secondary"
        size="small"
        :disabled="saving"
        @click="step--"
      />
      <Button
        v-if="step < 3"
        label="Next"
        icon="pi pi-arrow-right"
        icon-pos="right"
        size="small"
        :disabled="!canAdvance"
        @click="advance"
      />
      <Button
        v-else
        label="Create Account"
        icon="pi pi-check"
        size="small"
        :loading="saving"
        @click="submit"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import DatePicker from "primevue/datepicker";
import ToggleSwitch from "primevue/toggleswitch";
import Tag from "primevue/tag";
import { useToast } from "primevue/usetoast";
import {
  accountsApi,
  type Client,
  type AccountMember,
  type AccountMemberCreateCommand,
  type MemberSearchResult,
  type PhoneEntry,
  type EmailEntry,
} from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import AddressAutocomplete from "@/components/ui/AddressAutocomplete.vue";
import { buildCommercialMemberPayload } from "./clientFormPayload";
import { useAuthStore } from "@/stores/auth";
import { branchesApi, type Branch } from "@/services/organizationsApi";

const props = defineProps<{
  modelValue: boolean;
  initialData?: Client | null;
  /** Pre-set the Prospect toggle when the dialog opens (e.g. from the Prospects page). */
  defaultIsProspect?: boolean;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", val: boolean): void;
  (e: "saved", client: Client): void;
}>();

const toast = useToast();
const auth = useAuthStore();
const ownershipBranches = ref<Branch[]>([]);
const branchesLoading = ref(false);
const branchesError = ref("");

async function loadOwnershipBranches() {
  branchesLoading.value = true;
  branchesError.value = "";
  try {
    ownershipBranches.value = (await branchesApi.list({ is_active: true })).branches;
    if (!ownershipBranches.value.length) {
      branchesError.value =
        "No active branches are available. Ask an administrator to configure one.";
    }
  } catch {
    branchesError.value = "Could not load branches. Retry before creating the account.";
  } finally {
    branchesLoading.value = false;
  }
}
const saving = ref(false);
const step = ref(1);
const codeError = ref("");
const codeLoading = ref(false);

// Step 1 - form
interface FormData {
  branch_id: number | null;
  customer_code: string;
  customer_type: "personal" | "commercial";
  active: boolean;
  notes: string;
  is_prospect: boolean;
  source: "referral" | "cold_call" | "web" | "walk_in" | "other" | null;
}
function blankForm(): FormData {
  return {
    branch_id: auth.user?.branch_id ?? null,
    customer_code: "",
    customer_type: "personal",
    active: true,
    notes: "",
    is_prospect: props.defaultIsProspect ?? false,
    source: null,
  };
}
const form = ref<FormData>(blankForm());
const entityName = ref("");

const sourceOptions = [
  { label: "Referral", value: "referral" },
  { label: "Cold call", value: "cold_call" },
  { label: "Web", value: "web" },
  { label: "Walk-in", value: "walk_in" },
  { label: "Other", value: "other" },
];

// Step 2 - member
type MemberMode = "search" | "new";
const memberMode = ref<MemberMode>("search");

/** A search result's representative account (primary link, or first active one) for display purposes. */
function repAccount(m: MemberSearchResult) {
  return m.accounts.find((a) => a.is_primary) ?? m.accounts[0] ?? null;
}

const searchQuery = ref("");
const searchLoading = ref(false);
const searchResults = ref<MemberSearchResult[]>([]);
const searchDone = ref(false);
const selectedExistingMember = ref<MemberSearchResult | null>(null);

interface MemberDraft {
  first_name: string;
  last_name: string;
  dob: Date | null;
  relationship: string | null;
  // contact fields
  phones: PhoneEntry[];
  emails: EmailEntry[];
  address1: string;
  address2: string;
  city: string;
  province: string;
  postal_code: string;
}
function blankDraft(): MemberDraft {
  return {
    first_name: "",
    last_name: "",
    dob: null,
    relationship: null,
    phones: [],
    emails: [],
    address1: "",
    address2: "",
    city: "",
    province: "ON",
    postal_code: "",
  };
}
const newMember = ref<MemberDraft>(blankDraft());
// Additional members (repeatable search-or-create)
interface AdditionalMemberDraft {
  mode: "search" | "new";
  selected: MemberSearchResult | null; // search mode
  first_name: string; // new mode
  last_name: string;
  dob: Date | null;
  relationship: string | null;
  phones: PhoneEntry[];
  emails: EmailEntry[];
  address1: string;
  address2: string;
  city: string;
  province: string;
  postal_code: string;
}

const additionalMembers = ref<AdditionalMemberDraft[]>([]);

// Add-member panel state
const showAddMember = ref(false);
const addMemberMode = ref<"search" | "new">("search");
const addMemberSearchQuery = ref("");
const addMemberSearchLoading = ref(false);
const addMemberSearchResults = ref<MemberSearchResult[]>([]);
const addMemberSearchDone = ref(false);
const addMemberSelected = ref<MemberSearchResult | null>(null);

function blankAddDraft(): Omit<AdditionalMemberDraft, "mode" | "selected"> {
  return {
    first_name: "",
    last_name: "",
    dob: null,
    relationship: "spouse",
    phones: [],
    emails: [],
    address1: "",
    address2: "",
    city: "",
    province: "ON",
    postal_code: "",
  };
}
const addMemberDraft = ref(blankAddDraft());

async function runAddMemberSearch() {
  if (addMemberSearchQuery.value.trim().length < 2) return;
  addMemberSearchLoading.value = true;
  addMemberSearchDone.value = false;
  try {
    addMemberSearchResults.value = await membersApi.search({
      q: addMemberSearchQuery.value.trim(),
      type: "insured",
      limit: 20,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Search failed",
      detail: "Could not search members.",
      life: 3000,
    });
  } finally {
    addMemberSearchLoading.value = false;
    addMemberSearchDone.value = true;
  }
}

function copyPrimaryAddress() {
  addMemberDraft.value.address1 = newMember.value.address1;
  addMemberDraft.value.address2 = newMember.value.address2;
  addMemberDraft.value.city = newMember.value.city;
  addMemberDraft.value.province = newMember.value.province;
  addMemberDraft.value.postal_code = newMember.value.postal_code;
}

function stageAdditionalMember() {
  if (addMemberMode.value === "search" && addMemberSelected.value) {
    additionalMembers.value.push({
      mode: "search",
      selected: addMemberSelected.value,
      ...blankAddDraft(),
    });
  } else {
    additionalMembers.value.push({
      mode: "new",
      selected: null,
      ...addMemberDraft.value,
    });
  }
  resetAddMember();
  showAddMember.value = false;
}

function resetAddMember() {
  addMemberMode.value = "search";
  addMemberSearchQuery.value = "";
  addMemberSearchResults.value = [];
  addMemberSearchDone.value = false;
  addMemberSelected.value = null;
  addMemberDraft.value = blankAddDraft();
}

const primaryRelationships = [
  { label: "Self", value: "self" },
  { label: "Primary Insured", value: "primary" },
];
const secondPersonRelationships = [
  { label: "Spouse / Partner", value: "spouse" },
  { label: "Dependent", value: "dependent" },
  { label: "Other", value: "other" },
];
const phoneTypes = ["mobile", "home", "work", "fax", "primary", "other"];
const emailTypes = ["personal", "work", "primary", "other"];
const provinces = ["AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"];

// Computed
const stepHeader = computed(() => {
  if (step.value === 1) return "New Account — Account Type";
  if (step.value === 2) return "New Account — Primary Member";
  return "New Account — Account Details";
});

const canAdvance = computed(() => {
  if (step.value === 1) return true;
  if (step.value === 2) {
    if (form.value.customer_type === "commercial") return entityName.value.trim().length > 0;
    if (memberMode.value === "search") return selectedExistingMember.value !== null;
    return newMember.value.first_name.trim().length > 0;
  }
  return true;
});

// Helpers
function memberDisplayName(m: AccountMember): string {
  if (m.member_type === "entity") return m.company_name ?? "(entity)";
  const parts = [m.first_name, m.last_name].filter(Boolean);
  return parts.join(" ") || "(unnamed)";
}

async function runSearch() {
  if (searchQuery.value.trim().length < 2) return;
  searchLoading.value = true;
  searchDone.value = false;
  try {
    searchResults.value = await membersApi.search({
      q: searchQuery.value.trim(),
      type: "insured",
      limit: 20,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Search failed",
      detail: "Could not search members.",
      life: 3000,
    });
  } finally {
    searchLoading.value = false;
    searchDone.value = true;
  }
}

function selectExistingMember(m: MemberSearchResult) {
  selectedExistingMember.value = selectedExistingMember.value?.id === m.id ? null : m;
}

async function advance() {
  if (step.value === 1 && form.value.customer_type !== "personal") {
    memberMode.value = "new";
  }
  step.value++;
  if (step.value === 3 && !form.value.customer_code) {
    await fetchCode();
  }
}

async function fetchCode() {
  codeLoading.value = true;
  codeError.value = "";
  try {
    form.value.customer_code = await accountsApi.generateCode();
  } catch {
    toast.add({
      severity: "warn",
      summary: "Code",
      detail: "Could not auto-generate code. Enter one manually.",
      life: 3000,
    });
  } finally {
    codeLoading.value = false;
  }
}

function fillMemberAddress(d: {
  street: string;
  city: string;
  province: string;
  postalCode: string;
}) {
  newMember.value.address1 = d.street;
  newMember.value.city = d.city;
  newMember.value.province = d.province;
  newMember.value.postal_code = d.postalCode;
}

// v-model passthrough
const visible = ref(props.modelValue);
watch(
  () => props.modelValue,
  (v) => {
    visible.value = v;
  },
);
watch(visible, (v) => {
  emit("update:modelValue", v);
});
watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      step.value = 1;
      codeError.value = "";
      form.value = blankForm();
      if (!auth.user?.branch_id) void loadOwnershipBranches();
      form.value.is_prospect = props.defaultIsProspect ?? false;
      entityName.value = "";
      memberMode.value = "search";
      searchQuery.value = "";
      searchResults.value = [];
      searchDone.value = false;
      selectedExistingMember.value = null;
      newMember.value = blankDraft();
      additionalMembers.value = [];
      showAddMember.value = false;
      resetAddMember();
    }
  },
);

function onHide() {
  emit("update:modelValue", false);
}

// Submit
async function submit() {
  codeError.value = "";
  const f = form.value;

  if (!/^\d{6}$/.test(f.customer_code)) {
    codeError.value = "Customer code must be exactly 6 digits.";
    return;
  }
  if (!f.branch_id) {
    codeError.value = "Select an owning branch before creating the account.";
    return;
  }

  saving.value = true;
  try {
    // Build display name
    let displayName: string;
    if (f.customer_type === "commercial") {
      displayName = entityName.value.trim();
    } else if (memberMode.value === "search" && selectedExistingMember.value) {
      displayName = memberDisplayName(selectedExistingMember.value);
    } else {
      const ln = newMember.value.last_name.trim();
      const fn = newMember.value.first_name.trim();
      displayName = ln ? `${ln}, ${fn}` : fn;
    }

    if (displayName.length > 128) {
      toast.add({
        severity: "error",
        summary: "Account name is too long",
        detail: "Account names must be 128 characters or fewer.",
        life: 5000,
      });
      return;
    }

    const normalizePhones = (phones: PhoneEntry[]) =>
      phones
        .filter((phone) => phone.number.trim())
        .map((phone) => ({
          ...phone,
          type: phone.type.trim(),
          number: phone.number.trim(),
        }));
    const normalizeEmails = (emails: EmailEntry[]) =>
      emails
        .filter((email) => email.email.trim())
        .map((email) => ({
          ...email,
          type: email.type.trim(),
          email: email.email.trim(),
        }));

    const members: AccountMemberCreateCommand[] = [];
    if (f.customer_type === "commercial") {
      members.push(
        buildCommercialMemberPayload({
          companyName: entityName.value,
          phones: normalizePhones(newMember.value.phones),
          emails: normalizeEmails(newMember.value.emails),
          address1: newMember.value.address1,
          address2: newMember.value.address2,
          city: newMember.value.city,
          province: newMember.value.province,
          postal_code: newMember.value.postal_code,
          isPrimary: true,
          notes: f.notes,
        }),
      );
    } else if (memberMode.value === "search" && selectedExistingMember.value) {
      const src = selectedExistingMember.value;
      members.push({
        member_id: src.id,
        member_type: "insured",
        relationship: repAccount(src)?.relationship ?? null,
        is_primary: true,
      });
    } else {
      // New primary insured — use contact data from step 2 member form
      const memberAddressEntry = newMember.value.address1.trim()
        ? [
            {
              type: "mailing" as const,
              is_primary: true,
              address1: newMember.value.address1.trim(),
              address2: newMember.value.address2.trim() || null,
              city: newMember.value.city.trim(),
              province: newMember.value.province,
              postal_code: newMember.value.postal_code.trim(),
            },
          ]
        : [];

      members.push({
        member_type: "insured",
        company_name: null,
        relationship: newMember.value.relationship ?? "primary",
        first_name: newMember.value.first_name.trim() || null,
        last_name: newMember.value.last_name.trim() || null,
        dob: newMember.value.dob ? (newMember.value.dob as Date).toISOString().slice(0, 10) : null,
        phones: normalizePhones(newMember.value.phones),
        emails: normalizeEmails(newMember.value.emails),
        addresses: memberAddressEntry,
        is_primary: true,
        notes: f.notes.trim() || null,
      });

      // Additional members
      for (const am of additionalMembers.value) {
        if (am.mode === "search" && am.selected) {
          const src = am.selected;
          members.push({
            member_id: src.id,
            member_type: "insured",
            relationship: am.relationship ?? "spouse",
            is_primary: false,
          });
        } else if (am.mode === "new" && am.first_name.trim()) {
          const amAddr = am.address1.trim()
            ? [
                {
                  type: "mailing" as const,
                  is_primary: true,
                  address1: am.address1.trim(),
                  address2: am.address2.trim() || null,
                  city: am.city.trim(),
                  province: am.province,
                  postal_code: am.postal_code.trim(),
                },
              ]
            : [];
          members.push({
            member_type: "insured",
            company_name: null,
            relationship: am.relationship ?? "spouse",
            first_name: am.first_name.trim() || null,
            last_name: am.last_name.trim() || null,
            dob: am.dob ? (am.dob as Date).toISOString().slice(0, 10) : null,
            phones: normalizePhones(am.phones),
            emails: normalizeEmails(am.emails),
            addresses: amAddr,
            is_primary: false,
            notes: null,
          });
        }
      }
    }

    const saved = await accountsApi.create({
      customer_code: f.customer_code,
      branch_id: f.branch_id,
      customer_type: f.customer_type,
      name: displayName || f.customer_code,
      notes: f.notes || null,
      active: f.active,
      is_prospect: f.is_prospect,
      lifecycle_status: f.is_prospect ? "new" : "client",
      source: f.is_prospect ? f.source : null,
      members,
    });

    visible.value = false;
    toast.add({
      severity: "success",
      summary: f.is_prospect ? "Prospect Created" : "Account Created",
      detail: `${saved.customer_code} - ${saved.name}`,
      life: 3000,
    });
    emit("saved", saved);
  } catch (err: unknown) {
    const detail = (err as { response?: { data?: { error?: string; message?: string } } })?.response
      ?.data;
    const msg = detail?.error ?? "Failed to create account.";
    const sub = detail?.message;
    toast.add({
      severity: "error",
      summary: "Error",
      detail: sub ? `${msg}: ${sub}` : msg,
      life: 5000,
    });
  } finally {
    saving.value = false;
  }
}
</script>

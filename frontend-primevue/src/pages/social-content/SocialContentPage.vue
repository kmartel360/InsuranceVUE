<template>
  <div class="flex flex-col gap-4">
    <!-- Compact Architectural Header (max 3 controls per DESIGN.md) -->
    <header class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">Social Content</h2>
        <p class="m-0 mt-0.5 text-xs text-surface-500">
          Create Facebook &amp; Instagram campaigns with Google Gemini, queue safely in Buffer, and
          review your live Buffer schedule.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <Button
          label="Integrations"
          icon="pi pi-sliders-h"
          severity="secondary"
          outlined
          size="small"
          @click="openIntegrationsSettings"
        />
        <Button label="New Post" icon="pi pi-plus" size="small" @click="openNewInStudio" />
      </div>
    </header>

    <!-- Conditional Full-Width Setup Banner -->
    <div
      v-if="showIntegrationBanner"
      class="flex flex-wrap items-center justify-between gap-2.5 rounded-[2px] border border-amber-200 border-l-[3px] border-l-amber-500 bg-amber-50 px-3.5 py-2 text-xs text-amber-800 dark:border-amber-800/70 dark:border-l-amber-400 dark:bg-amber-950/35 dark:text-amber-300"
    >
      <div class="flex min-w-0 items-center gap-2">
        <span class="h-1.5 w-1.5 shrink-0 bg-amber-500" />
        <span class="truncate">
          <strong class="font-semibold">Setup needed:</strong> {{ integrationBannerMessage }}
        </span>
      </div>
      <button
        type="button"
        class="shrink-0 cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-amber-800 hover:underline dark:text-amber-300"
        @click="openIntegrationsSettings"
      >
        Configure in Integrations &rarr;
      </button>
    </div>

    <!-- Joined 4-Column Hairline KPI Strip -->
    <section
      class="grid grid-cols-2 gap-px overflow-hidden rounded-[2px] border border-surface-200 bg-surface-200 lg:grid-cols-4"
    >
      <div class="bg-surface-0 px-4 py-3">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Local Drafts
        </div>
        <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
          {{ kpiCounts.draft + kpiCounts.ready }}
        </div>
        <div class="mt-0.5 text-xs tabular-nums text-surface-500">
          {{ kpiCounts.draft }} draft · {{ kpiCounts.ready }} ready · {{ assets.length }} assets
        </div>
      </div>

      <div class="bg-surface-0 px-4 py-3">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Buffer Schedule
        </div>
        <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
          {{ bufferUpcomingCount }}
        </div>
        <div class="mt-0.5 text-xs tabular-nums text-surface-500">
          {{ bufferDraftCount }} Buffer drafts · {{ bufferSentCount }} sent
        </div>
      </div>

      <div class="bg-surface-0 px-4 py-3">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Google Gemini
        </div>
        <div class="mt-1.5 flex items-center gap-1.5">
          <span
            class="h-1.5 w-1.5 shrink-0"
            :class="geminiMeta.connected ? 'bg-emerald-600' : 'bg-amber-500'"
          />
          <span class="text-sm font-semibold text-surface-900">
            {{ geminiMeta.connected ? "Connected" : "Not connected" }}
          </span>
        </div>
        <div class="mt-0.5 truncate text-xs text-surface-500">
          {{ geminiMeta.text_model }} · {{ geminiMeta.image_model }}
        </div>
      </div>

      <div class="bg-surface-0 px-4 py-3">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Buffer Channels
        </div>
        <div class="mt-1.5 flex items-center gap-1.5">
          <span
            class="h-1.5 w-1.5 shrink-0"
            :class="bufferMeta.connected ? 'bg-emerald-600' : 'bg-amber-500'"
          />
          <span class="text-sm font-semibold tabular-nums text-surface-900">
            {{
              bufferMeta.connected
                ? `${bufferMeta.channels.length} channel${bufferMeta.channels.length === 1 ? "" : "s"}`
                : "Not connected"
            }}
          </span>
        </div>
        <div class="mt-0.5 truncate text-xs text-surface-500">
          {{
            bufferMeta.connected
              ? bufferMeta.publish_now_enabled
                ? "Publish Now enabled"
                : "Safe mode (Publish Now off)"
              : "Facebook & Instagram"
          }}
        </div>
      </div>
    </section>

    <!-- Interactive 4-Step Workflow Strip (makes how the module works immediately clear) -->
    <nav
      aria-label="Social content workflow steps"
      class="grid grid-cols-1 gap-px overflow-hidden rounded-[2px] border border-surface-200 bg-surface-200 sm:grid-cols-2 lg:grid-cols-4"
    >
      <button
        v-for="step in workflowSteps"
        :key="step.key"
        type="button"
        class="flex cursor-pointer items-start gap-2.5 border-none px-3.5 py-2.5 text-left transition-colors"
        :class="
          activeTab === step.tab
            ? 'bg-surface-50 text-surface-900'
            : 'bg-surface-0 text-surface-700 hover:bg-surface-50'
        "
        @click="selectWorkflowStep(step.tab)"
      >
        <span
          class="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-[2px] border text-[11px] font-semibold tabular-nums"
          :class="
            activeTab === step.tab
              ? 'border-surface-900 bg-surface-900 text-surface-0'
              : 'border-surface-300 bg-surface-50 text-surface-600'
          "
        >
          {{ step.num }}
        </span>
        <span class="min-w-0">
          <span class="block text-xs font-semibold text-surface-900">{{ step.title }}</span>
          <span class="block text-[11px] leading-snug text-surface-500">{{ step.hint }}</span>
        </span>
      </button>
    </nav>

    <Message v-if="pageError" severity="error" :closable="false">{{ pageError }}</Message>

    <!-- 5-Tab Workspace -->
    <Tabs v-model:value="activeTab" @update:value="onTabChange">
      <TabList>
        <Tab value="drafts"><i class="pi pi-list mr-2" />Post Queue</Tab>
        <Tab value="schedule">
          <i class="pi pi-calendar mr-2" />Buffer Schedule
          <span
            v-if="bufferUpcomingCount > 0"
            class="ml-1.5 rounded-[2px] border border-surface-200 bg-surface-100 px-1.5 py-0.5 text-[10px] font-semibold tabular-nums text-surface-700"
          >
            {{ bufferUpcomingCount }}
          </span>
        </Tab>
        <Tab value="studio"><i class="pi pi-sparkles mr-2" />Gemini Studio</Tab>
        <Tab value="assets"><i class="pi pi-images mr-2" />Asset Library</Tab>
        <Tab value="branding"><i class="pi pi-palette mr-2" />Brand Identity</Tab>
      </TabList>

      <TabPanels>
        <!-- TAB 1: POST QUEUE (LOCAL DRAFTS & BUFFER HANDOFF) -->
        <TabPanel value="drafts">
          <div class="flex flex-col gap-3 pt-3">
            <!-- Single-Row Filter Bar -->
            <section
              class="flex flex-wrap items-center justify-between gap-2.5 rounded-[2px] border border-surface-200 bg-surface-0 px-3.5 py-2.5"
            >
              <div class="flex flex-1 flex-wrap items-center gap-2.5">
                <InputText
                  v-model="searchQuery"
                  placeholder="Filter posts by title or caption..."
                  aria-label="Filter posts by title or caption"
                  class="w-full sm:w-72"
                  size="small"
                />
                <Select
                  v-model="statusFilter"
                  :options="statusOptions"
                  option-label="label"
                  option-value="value"
                  aria-label="Filter post drafts by status"
                  class="w-full sm:w-48"
                  size="small"
                  @change="loadDrafts"
                />
                <button
                  v-if="searchQuery || statusFilter !== 'all'"
                  type="button"
                  class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-600 hover:text-surface-900 hover:underline"
                  @click="clearFilters"
                >
                  Clear
                </button>
              </div>
              <span class="text-xs tabular-nums text-surface-500">
                {{ filteredDrafts.length }} of {{ drafts.length }} posts
              </span>
            </section>

            <!-- Flat Hairline Ledger Table -->
            <section class="overflow-hidden rounded-[2px] border border-surface-200 bg-surface-0">
              <DataTable
                :value="filteredDrafts"
                data-key="id"
                size="small"
                :loading="draftsLoading"
                striped-rows
              >
                <template #empty>
                  <div class="py-10 text-center">
                    <i class="pi pi-sparkles mb-2.5 block text-2xl text-surface-300" />
                    <p class="m-0 text-sm font-semibold text-surface-700">No posts in this view</p>
                    <p class="m-0 mt-1 text-xs text-surface-500">
                      Start in Gemini Studio to draft a post, or upload artwork in the Asset
                      Library.
                    </p>
                    <Button
                      class="mt-3"
                      label="Open Gemini Studio"
                      icon="pi pi-sparkles"
                      size="small"
                      @click="openNewInStudio"
                    />
                  </div>
                </template>

                <Column header="Creative" style="width: 84px">
                  <template #body="{ data }">
                    <button
                      v-if="data.asset"
                      type="button"
                      class="group relative block cursor-zoom-in overflow-hidden rounded-[2px] border border-surface-200 bg-surface-50 p-0"
                      :aria-label="`Preview ${data.asset.original_filename}`"
                      title="Click to view full size"
                      @click="openAssetLightbox(data.asset)"
                    >
                      <img
                        :src="socialAssetUrl(data.asset)"
                        :alt="data.asset.alt_text || data.asset.original_filename"
                        class="block h-14 w-11 object-cover"
                      />
                      <span
                        class="pointer-events-none absolute inset-0 flex items-center justify-center bg-surface-900/40 text-white opacity-0 transition-opacity group-hover:opacity-100"
                      >
                        <i class="pi pi-search-plus text-xs" />
                      </span>
                    </button>
                    <div
                      v-else
                      class="flex h-14 w-11 items-center justify-center rounded-[2px] border border-dashed border-surface-200 bg-surface-50 text-[10px] text-surface-400"
                    >
                      Text
                    </div>
                  </template>
                </Column>

                <Column field="title" header="Campaign Post">
                  <template #body="{ data }">
                    <p class="m-0 text-sm font-semibold text-surface-900">{{ data.title }}</p>
                    <p class="m-0 mt-0.5 line-clamp-2 text-xs text-surface-600">
                      {{ data.caption || "No caption yet" }}
                    </p>
                    <div
                      v-if="data.buffer_deliveries && data.buffer_deliveries.length"
                      class="mt-1.5 flex flex-wrap items-center gap-1.5"
                    >
                      <span
                        v-for="delivery in data.buffer_deliveries"
                        :key="delivery.id"
                        class="inline-flex items-center gap-1.5 rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold"
                        :class="deliveryBadgeClass(delivery.status)"
                        :title="delivery.error_message || undefined"
                      >
                        <span
                          class="h-1.5 w-1.5 shrink-0"
                          :class="deliveryDotClass(delivery.status)"
                        />
                        {{ deliveryLabel(delivery) }}
                        <a
                          v-if="delivery.external_link"
                          :href="delivery.external_link"
                          target="_blank"
                          rel="noopener noreferrer"
                          class="ml-0.5 text-current hover:opacity-80"
                          aria-label="Open published post"
                        >
                          <i class="pi pi-external-link text-[10px]" />
                        </a>
                      </span>
                    </div>
                  </template>
                </Column>

                <Column header="Platforms" style="width: 145px">
                  <template #body="{ data }">
                    <div class="flex flex-wrap gap-1">
                      <span
                        v-for="platform in data.platforms"
                        :key="platform"
                        class="inline-flex items-center rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[11px] font-semibold text-surface-700"
                      >
                        {{ platformLabel(platform) }}
                      </span>
                    </div>
                  </template>
                </Column>

                <Column field="status" header="Status" style="width: 120px">
                  <template #body="{ data }">
                    <span
                      class="inline-flex items-center gap-1.5 rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold"
                      :class="statusBadgeClass(data.status)"
                    >
                      <span class="h-1.5 w-1.5 shrink-0" :class="statusDotClass(data.status)" />
                      {{ statusLabel(data.status) }}
                    </span>
                  </template>
                </Column>

                <Column field="updated_at" header="Updated" style="width: 110px">
                  <template #body="{ data }">
                    <span class="text-xs tabular-nums text-surface-500">
                      {{ formatDate(data.updated_at) }}
                    </span>
                  </template>
                </Column>

                <Column header="Actions" style="width: 280px">
                  <template #body="{ data }">
                    <div class="flex flex-wrap items-center justify-end gap-1">
                      <Button
                        v-if="data.status !== 'published'"
                        label="Buffer"
                        icon="pi pi-send"
                        severity="secondary"
                        outlined
                        size="small"
                        title="Send this draft to Buffer"
                        aria-label="Send to Buffer"
                        @click="openBufferDialog(data)"
                      />
                      <Button
                        v-if="data.status !== 'published'"
                        label="Edit"
                        icon="pi pi-pencil"
                        severity="secondary"
                        text
                        size="small"
                        title="Edit in Gemini Studio"
                        aria-label="Edit draft"
                        @click="openEditInStudio(data)"
                      />
                      <Button
                        v-if="hasTrackedBufferPost(data)"
                        icon="pi pi-refresh"
                        text
                        size="small"
                        :loading="syncingDraftId === data.id"
                        title="Sync status from Buffer"
                        aria-label="Sync Buffer status"
                        @click="syncDraftBufferStatus(data)"
                      />
                      <Button
                        v-if="data.status === 'ready' || data.status === 'scheduled'"
                        icon="pi pi-check"
                        text
                        size="small"
                        title="Record as published manually"
                        aria-label="Record as published"
                        @click="openPublish(data)"
                      />
                      <Button
                        v-if="data.status !== 'published'"
                        icon="pi pi-trash"
                        text
                        size="small"
                        severity="danger"
                        title="Delete draft"
                        aria-label="Delete draft"
                        @click="confirmDeleteDraft(data)"
                      />
                    </div>
                  </template>
                </Column>
              </DataTable>
            </section>
          </div>
        </TabPanel>

        <!-- TAB 2: LIVE BUFFER POST SCHEDULE -->
        <TabPanel value="schedule">
          <div class="flex flex-col gap-3 pt-3">
            <!-- Schedule Filter & Refresh Bar -->
            <section
              class="flex flex-wrap items-center justify-between gap-2.5 rounded-[2px] border border-surface-200 bg-surface-0 px-3.5 py-2.5"
            >
              <div class="flex flex-wrap items-center gap-2.5">
                <Select
                  v-model="scheduleStatusFilter"
                  :options="scheduleStatusOptions"
                  option-label="label"
                  option-value="value"
                  aria-label="Filter Buffer schedule by status"
                  class="w-48"
                  size="small"
                  @change="loadBufferSchedule"
                />
                <Select
                  v-model="scheduleChannelFilter"
                  :options="scheduleChannelOptions"
                  option-label="label"
                  option-value="value"
                  aria-label="Filter Buffer schedule by channel"
                  class="w-56"
                  size="small"
                  @change="loadBufferSchedule"
                />
              </div>

              <div class="flex flex-wrap items-center gap-2.5">
                <span v-if="bufferSchedule.fetched_at" class="text-xs tabular-nums text-surface-500">
                  Synced {{ formatTime(bufferSchedule.fetched_at) }}
                </span>
                <Button
                  label="Refresh from Buffer"
                  icon="pi pi-refresh"
                  severity="secondary"
                  outlined
                  size="small"
                  :loading="bufferScheduleLoading"
                  @click="loadBufferSchedule"
                />
              </div>
            </section>

            <Message v-if="bufferScheduleError" severity="error" :closable="false">
              {{ bufferScheduleError }}
            </Message>

            <!-- Disconnected State -->
            <section
              v-if="!bufferSchedule.connected && !bufferScheduleLoading"
              class="rounded-[2px] border border-surface-200 bg-surface-0 px-6 py-10 text-center"
            >
              <i class="pi pi-calendar mb-2.5 block text-2xl text-surface-300" />
              <p class="m-0 text-sm font-semibold text-surface-800">
                Connect Buffer to view your live posting schedule
              </p>
              <p class="m-0 mx-auto mt-1 max-w-md text-xs text-surface-500">
                Once your personal Buffer API key is connected in Account Settings, upcoming
                scheduled posts, Buffer drafts, and recently published posts appear here
                automatically.
              </p>
              <Button
                class="mt-3"
                label="Connect Buffer in Integrations"
                icon="pi pi-link"
                size="small"
                @click="openIntegrationsSettings"
              />
            </section>

            <!-- Loading State -->
            <section
              v-else-if="bufferScheduleLoading && bufferSchedule.posts.length === 0"
              class="rounded-[2px] border border-surface-200 bg-surface-0 px-6 py-10 text-center text-xs text-surface-500"
            >
              <i class="pi pi-spin pi-spinner mb-2 block text-xl text-surface-400" />
              Loading scheduled posts from Buffer...
            </section>

            <!-- Empty Schedule State -->
            <section
              v-else-if="scheduleGroups.length === 0"
              class="rounded-[2px] border border-surface-200 bg-surface-0 px-6 py-10 text-center"
            >
              <i class="pi pi-calendar-times mb-2.5 block text-2xl text-surface-300" />
              <p class="m-0 text-sm font-semibold text-surface-800">
                No Buffer posts match this filter
              </p>
              <p class="m-0 mt-1 text-xs text-surface-500">
                Create a post in Gemini Studio and send it to Buffer as a draft, queue item, or
                scheduled post.
              </p>
              <Button
                class="mt-3"
                label="Create Post in Gemini Studio"
                icon="pi pi-sparkles"
                size="small"
                @click="openNewInStudio"
              />
            </section>

            <!-- Date-Grouped Schedule Timeline -->
            <div v-else class="flex flex-col gap-3">
              <section
                v-for="group in scheduleGroups"
                :key="group.key"
                class="overflow-hidden rounded-[2px] border border-surface-200 bg-surface-0"
              >
                <div
                  class="flex items-center justify-between border-b border-surface-200 bg-surface-50 px-4 py-2"
                >
                  <h3
                    class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-600"
                  >
                    {{ group.label }}
                  </h3>
                  <span class="text-[11px] font-semibold tabular-nums text-surface-500">
                    {{ group.posts.length }} post{{ group.posts.length === 1 ? "" : "s" }}
                  </span>
                </div>

                <div class="divide-y divide-surface-100">
                  <article
                    v-for="post in group.posts"
                    :key="post.id"
                    class="flex flex-col gap-3 p-3.5 transition-colors hover:bg-surface-50 sm:flex-row sm:items-start"
                  >
                    <!-- Left Time & Channel Column -->
                    <div class="flex shrink-0 flex-row items-center gap-2 sm:w-44 sm:flex-col sm:items-start">
                      <div class="text-xs font-semibold tabular-nums text-surface-900">
                        {{ formatScheduleSlot(post) }}
                      </div>
                      <div class="flex flex-wrap items-center gap-1.5">
                        <span
                          class="inline-flex items-center gap-1.5 rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold"
                          :class="deliveryBadgeClass(post.status)"
                        >
                          <span
                            class="h-1.5 w-1.5 shrink-0"
                            :class="deliveryDotClass(post.status)"
                          />
                          {{ bufferStatusText(post.status) }}
                        </span>
                      </div>
                      <div class="text-[11px] text-surface-500">
                        {{ post.service === "instagram" ? "Instagram" : "Facebook" }} ·
                        <span class="font-medium text-surface-700">{{ post.channel_name }}</span>
                      </div>
                    </div>

                    <!-- Center Content + Clickable Images -->
                    <div class="min-w-0 flex-1">
                      <p
                        class="m-0 whitespace-pre-line text-sm leading-relaxed text-surface-800"
                      >
                        {{ post.text || "No caption text" }}
                      </p>

                      <!-- Click-to-Pop Media Thumbnails -->
                      <div v-if="post.assets.length" class="mt-2.5 flex flex-wrap gap-2">
                        <button
                          v-for="(asset, idx) in post.assets"
                          :key="`${post.id}-asset-${idx}`"
                          type="button"
                          class="group relative block cursor-zoom-in overflow-hidden rounded-[2px] border border-surface-200 bg-surface-50 p-0"
                          :aria-label="`Expand Buffer post image ${idx + 1}`"
                          title="Click to view full size"
                          @click="openBufferAssetLightbox(asset, post)"
                        >
                          <img
                            :src="asset.thumbnail_url"
                            :alt="asset.alt_text || `${post.channel_name} post image`"
                            class="block h-24 w-24 object-cover"
                          />
                          <span
                            class="pointer-events-none absolute inset-0 flex items-center justify-center bg-surface-900/45 text-white opacity-0 transition-opacity group-hover:opacity-100"
                          >
                            <i class="pi pi-search-plus text-sm" />
                          </span>
                        </button>
                      </div>

                      <!-- Metadata Links -->
                      <div class="mt-2 flex flex-wrap items-center gap-3 text-xs">
                        <button
                          v-if="post.local_draft_id"
                          type="button"
                          class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
                          @click="openDraftById(post.local_draft_id)"
                        >
                          <i class="pi pi-file-edit mr-1 text-[11px]" />
                          Linked draft: {{ post.local_draft_title }}
                        </button>
                        <a
                          v-if="post.external_link"
                          :href="post.external_link"
                          target="_blank"
                          rel="noopener noreferrer"
                          class="inline-flex items-center gap-1 font-semibold text-emerald-700 no-underline hover:underline"
                        >
                          View live post <i class="pi pi-external-link text-[10px]" />
                        </a>
                      </div>
                    </div>
                  </article>
                </div>
              </section>
            </div>
          </div>
        </TabPanel>

        <!-- TAB 3: GEMINI STUDIO (UNIFIED 2-COLUMN CAMPAIGN WORKBENCH) -->
        <TabPanel value="studio">
          <div class="grid items-start gap-4 pt-3 xl:grid-cols-[minmax(0,1fr)_360px]">
            <!-- Left Column: Copy Assistant + Editor + Artwork -->
            <div class="flex min-w-0 flex-col gap-4">
              <!-- Panel 1: Gemini Copy Assistant -->
              <section class="rounded-[2px] border border-surface-200 bg-surface-0">
                <div
                  class="flex flex-wrap items-center justify-between gap-2 border-b border-surface-200 bg-surface-50 px-4 py-2.5"
                >
                  <div class="flex items-center gap-2">
                    <h3
                      class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      1. Draft Copy with Google Gemini
                    </h3>
                    <span
                      v-if="editingId"
                      class="rounded-[2px] border border-surface-200 bg-surface-100 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-700"
                    >
                      Editing #{{ editingId }}
                    </span>
                  </div>
                  <button
                    v-if="editingId"
                    type="button"
                    class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-600 hover:text-surface-900 hover:underline"
                    @click="resetForm"
                  >
                    Start fresh post
                  </button>
                </div>

                <div class="flex flex-col gap-3 p-4">
                  <div>
                    <label
                      for="gemini-campaign-brief"
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      What should this post cover?
                    </label>
                    <Textarea
                      id="gemini-campaign-brief"
                      v-model="geminiBrief"
                      class="w-full"
                      rows="3"
                      maxlength="500"
                      placeholder="e.g. Remind Ontario homeowners to check sump pumps and roof drainage before spring thaw"
                    />
                    <p class="m-0 mt-1 text-xs text-surface-500">
                      Never include customer names or private policy details.
                    </p>
                  </div>

                  <div class="grid gap-3 sm:grid-cols-3">
                    <div>
                      <label
                        for="gemini-campaign-audience"
                        class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Audience
                      </label>
                      <Select
                        id="gemini-campaign-audience"
                        v-model="geminiAudience"
                        :options="geminiAudienceOptions"
                        option-label="label"
                        option-value="value"
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label
                        for="gemini-campaign-tone"
                        class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Tone
                      </label>
                      <Select
                        id="gemini-campaign-tone"
                        v-model="geminiTone"
                        :options="geminiToneOptions"
                        option-label="label"
                        option-value="value"
                        class="w-full"
                      />
                    </div>
                    <fieldset class="m-0 border-0 p-0">
                      <legend
                        class="mb-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Target platforms
                      </legend>
                      <div class="flex flex-wrap gap-x-4 gap-y-2 pt-1">
                        <label class="flex items-center gap-2 text-sm text-surface-700">
                          <Checkbox
                            v-model="form.platforms"
                            input-id="platform-facebook"
                            value="facebook"
                          />
                          Facebook
                        </label>
                        <label class="flex items-center gap-2 text-sm text-surface-700">
                          <Checkbox
                            v-model="form.platforms"
                            input-id="platform-instagram"
                            value="instagram"
                          />
                          Instagram
                        </label>
                      </div>
                    </fieldset>
                  </div>

                  <Message v-if="geminiError" severity="error" :closable="false">
                    {{ geminiError }}
                  </Message>

                  <div class="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <span class="text-xs text-surface-500">
                      Fills title &amp; caption below for your review—nothing saves or posts
                      automatically.
                    </span>
                    <Button
                      label="Generate Draft"
                      icon="pi pi-sparkles"
                      size="small"
                      :loading="geminiGenerating"
                      :disabled="geminiBrief.trim().length < 4 || form.platforms.length === 0"
                      @click="generateWithGemini"
                    />
                  </div>
                </div>
              </section>

              <!-- Panel 2: Post Copy & Workflow -->
              <section class="rounded-[2px] border border-surface-200 bg-surface-0">
                <div
                  class="flex items-center justify-between border-b border-surface-200 bg-surface-50 px-4 py-2.5"
                >
                  <h3
                    class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    2. Review &amp; Refine Copy
                  </h3>
                  <span class="text-xs tabular-nums text-surface-500">
                    {{ form.caption.length }} / 5000 chars
                  </span>
                </div>
                <div class="flex flex-col gap-3.5 p-4">
                  <div class="grid gap-3 sm:grid-cols-[minmax(0,1fr)_180px]">
                    <div>
                      <label
                        for="social-post-title"
                        class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Internal title
                      </label>
                      <InputText
                        id="social-post-title"
                        v-model="form.title"
                        class="w-full"
                        maxlength="180"
                        placeholder="e.g. Spring water-damage checklist"
                      />
                    </div>
                    <div>
                      <label
                        for="social-post-status"
                        class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Workflow status
                      </label>
                      <Select
                        id="social-post-status"
                        v-model="form.status"
                        :options="workflowOptions"
                        option-label="label"
                        option-value="value"
                        class="w-full"
                      />
                    </div>
                  </div>
                  <div>
                    <label
                      for="social-post-caption"
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Post caption
                    </label>
                    <Textarea
                      id="social-post-caption"
                      v-model="form.caption"
                      class="w-full"
                      rows="6"
                      maxlength="5000"
                      auto-resize
                      placeholder="Write or refine your Facebook / Instagram caption..."
                    />
                  </div>
                </div>
              </section>

              <!-- Panel 3: Artwork Selector + Inline Gemini Image Generator -->
              <section class="rounded-[2px] border border-surface-200 bg-surface-0">
                <div
                  class="flex flex-wrap items-center justify-between gap-2 border-b border-surface-200 bg-surface-50 px-4 py-2.5"
                >
                  <h3
                    class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    3. Campaign Artwork
                  </h3>
                  <button
                    type="button"
                    class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
                    @click="inlineImageOpen = !inlineImageOpen"
                  >
                    {{
                      inlineImageOpen
                        ? "Hide Gemini image generator"
                        : "+ Generate image with Gemini"
                    }}
                  </button>
                </div>

                <div class="flex flex-col gap-3.5 p-4">
                  <div class="grid items-end gap-3 sm:grid-cols-[minmax(0,1fr)_auto]">
                    <div>
                      <label
                        for="social-post-asset"
                        class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Select from Asset Library
                      </label>
                      <Select
                        id="social-post-asset"
                        v-model="form.asset_id"
                        :options="assets"
                        option-label="original_filename"
                        option-value="id"
                        class="w-full"
                        placeholder="Choose an approved image"
                        show-clear
                      />
                    </div>
                    <Button
                      label="Browse Library"
                      icon="pi pi-images"
                      severity="secondary"
                      outlined
                      size="small"
                      @click="activeTab = 'assets'"
                    />
                  </div>

                  <!-- Compact Recent Asset Picker Strip (click to select, corner zoom to pop full size) -->
                  <div v-if="recentAssets.length" class="flex flex-wrap gap-2">
                    <div
                      v-for="asset in recentAssets"
                      :key="asset.id"
                      class="group relative h-20 w-16 overflow-hidden rounded-[2px] border bg-surface-50 transition-colors"
                      :class="
                        form.asset_id === asset.id
                          ? 'border-surface-900 ring-1 ring-surface-900'
                          : 'border-surface-200 hover:border-surface-400'
                      "
                    >
                      <button
                        type="button"
                        class="block h-full w-full cursor-pointer border-0 bg-transparent p-0"
                        :title="`Select ${asset.original_filename}`"
                        :aria-label="`Attach ${asset.original_filename}`"
                        @click="selectAsset(asset.id)"
                      >
                        <img
                          :src="socialAssetUrl(asset)"
                          :alt="asset.alt_text || asset.original_filename"
                          class="h-full w-full object-cover"
                        />
                      </button>
                      <button
                        type="button"
                        class="absolute right-0.5 bottom-0.5 flex h-5 w-5 cursor-pointer items-center justify-center rounded-[2px] border-0 bg-surface-900/75 text-white opacity-85 transition-opacity hover:opacity-100"
                        :aria-label="`Expand ${asset.original_filename} full size`"
                        title="View full size"
                        @click.stop="openAssetLightbox(asset)"
                      >
                        <i class="pi pi-search-plus text-[10px]" />
                      </button>
                    </div>
                  </div>

                  <!-- Inline Gemini Image Generator -->
                  <div
                    v-if="inlineImageOpen"
                    class="flex flex-col gap-3 rounded-[2px] border border-surface-200 bg-surface-50 p-3.5"
                  >
                    <div class="flex items-center justify-between">
                      <span
                        class="text-[11px] font-semibold uppercase tracking-wider text-surface-600"
                      >
                        Generate new artwork with Gemini
                      </span>
                      <span class="text-xs text-surface-500">
                        {{ geminiMeta.image_model }}
                      </span>
                    </div>
                    <div>
                      <label
                        for="studio-image-prompt"
                        class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Image brief
                      </label>
                      <Textarea
                        id="studio-image-prompt"
                        v-model="inlineImagePrompt"
                        rows="2"
                        maxlength="1500"
                        class="w-full"
                        placeholder="Describe the scene (e.g. Clean Ontario suburban home in crisp autumn light, realistic photo, no text)"
                      />
                    </div>
                    <div class="flex flex-wrap items-center justify-between gap-3">
                      <div class="flex flex-wrap items-center gap-3">
                        <Select
                          v-model="inlineImageFormat"
                          :options="inlineImageFormatOptions"
                          option-label="label"
                          option-value="value"
                          aria-label="Generated image format"
                          size="small"
                        />
                        <label class="flex items-center gap-2 text-xs text-surface-700">
                          <Checkbox v-model="inlineApplyBranding" binary input-id="studio-branding" />
                          Apply saved brand footer
                        </label>
                      </div>
                      <Button
                        label="Generate Image"
                        icon="pi pi-sparkles"
                        size="small"
                        :loading="inlineImageGenerating"
                        :disabled="inlineImagePrompt.trim().length < 10"
                        @click="generateInlineImage"
                      />
                    </div>
                    <Message v-if="inlineImageError" severity="error" :closable="false">
                      {{ inlineImageError }}
                    </Message>
                    <div
                      v-if="inlineGeneratedImage"
                      class="flex flex-wrap items-center justify-between gap-3 rounded-[2px] border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800 dark:border-emerald-800/70 dark:bg-emerald-950/35 dark:text-emerald-300"
                    >
                      <button
                        type="button"
                        class="cursor-zoom-in border-none bg-transparent p-0 text-left text-xs font-semibold text-emerald-800 hover:underline dark:text-emerald-300"
                        @click="popLivePreviewImage"
                      >
                        <i class="pi pi-search-plus mr-1 text-[11px]" />
                        Preview ready ({{ inlineGeneratedImage.width }} ×
                        {{ inlineGeneratedImage.height }} px) — click to view full size
                      </button>
                      <Button
                        label="Save & Attach Image"
                        icon="pi pi-check"
                        size="small"
                        :loading="inlineImageSaving"
                        @click="saveAndAttachInlineImage"
                      />
                    </div>
                  </div>
                </div>
              </section>

              <!-- Studio Action Footer -->
              <section
                class="flex flex-wrap items-center justify-between gap-3 rounded-[2px] border border-surface-200 bg-surface-0 px-4 py-3"
              >
                <Button
                  label="Reset Form"
                  severity="secondary"
                  text
                  size="small"
                  @click="resetForm"
                />
                <div class="flex flex-wrap items-center gap-2">
                  <Button
                    :label="editingId ? 'Save Changes' : 'Save Draft'"
                    icon="pi pi-check"
                    severity="secondary"
                    outlined
                    size="small"
                    :loading="saving"
                    :disabled="!form.title.trim() || form.platforms.length === 0"
                    @click="saveDraft(false)"
                  />
                  <Button
                    label="Save & Send to Buffer"
                    icon="pi pi-send"
                    size="small"
                    :loading="saving"
                    :disabled="!form.title.trim() || form.platforms.length === 0"
                    @click="saveDraft(true)"
                  />
                </div>
              </section>
            </div>

            <!-- Right Column: Sticky Live Social Post Preview -->
            <aside class="flex flex-col gap-3 xl:sticky xl:top-4">
              <section class="overflow-hidden rounded-[2px] border border-surface-200 bg-surface-0">
                <div
                  class="flex items-center justify-between border-b border-surface-200 bg-surface-50 px-3.5 py-2.5"
                >
                  <h3
                    class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Live Preview
                  </h3>
                  <div class="flex rounded border border-surface-200 bg-surface-100 p-0.5">
                    <button
                      type="button"
                      class="cursor-pointer rounded-[2px] border-none px-2 py-0.5 text-[11px] font-semibold transition-colors"
                      :class="
                        previewPlatform === 'facebook'
                          ? 'bg-surface-0 text-surface-900'
                          : 'bg-transparent text-surface-500'
                      "
                      @click="previewPlatform = 'facebook'"
                    >
                      Facebook
                    </button>
                    <button
                      type="button"
                      class="cursor-pointer rounded-[2px] border-none px-2 py-0.5 text-[11px] font-semibold transition-colors"
                      :class="
                        previewPlatform === 'instagram'
                          ? 'bg-surface-0 text-surface-900'
                          : 'bg-transparent text-surface-500'
                      "
                      @click="previewPlatform = 'instagram'"
                    >
                      Instagram
                    </button>
                  </div>
                </div>

                <!-- Mock Social Card -->
                <div class="p-3.5">
                  <div class="flex items-center gap-2.5 pb-3">
                    <div
                      class="flex h-8 w-8 shrink-0 items-center justify-center rounded-[2px] text-xs font-bold text-white"
                      :style="{ backgroundColor: brandProfile.primary_color || '#152638' }"
                    >
                      {{ brandInitials }}
                    </div>
                    <div class="min-w-0">
                      <p class="m-0 truncate text-xs font-semibold text-surface-900">
                        {{
                          brandProfile.business_name || brandProfile.broker_name || "Your Brokerage"
                        }}
                      </p>
                      <p class="m-0 text-[11px] text-surface-400">
                        {{ previewPlatform === "instagram" ? "Instagram Feed" : "Facebook Page" }} ·
                        Draft preview
                      </p>
                    </div>
                  </div>

                  <p
                    v-if="previewPlatform === 'facebook'"
                    class="m-0 mb-3 whitespace-pre-line text-xs leading-relaxed text-surface-800"
                  >
                    {{
                      form.caption ||
                      "Your post caption will appear here as you write or generate with Gemini."
                    }}
                  </p>

                  <div
                    class="overflow-hidden rounded-[2px] border border-surface-200 bg-surface-50"
                  >
                    <button
                      v-if="livePreviewImageSrc"
                      type="button"
                      class="group relative block w-full cursor-zoom-in border-0 bg-transparent p-0"
                      aria-label="Expand live preview artwork full size"
                      title="Click to view full size"
                      @click="popLivePreviewImage"
                    >
                      <img
                        :src="livePreviewImageSrc"
                        :alt="
                          selectedAsset?.alt_text ||
                          selectedAsset?.original_filename ||
                          'Campaign artwork preview'
                        "
                        class="block max-h-80 w-full object-contain"
                      />
                      <span
                        class="pointer-events-none absolute right-2 bottom-2 inline-flex items-center gap-1 rounded-[2px] bg-surface-900/75 px-2 py-0.5 text-[11px] font-medium text-white opacity-90 transition-opacity group-hover:opacity-100"
                      >
                        <i class="pi pi-search-plus text-[10px]" /> Full size
                      </span>
                    </button>
                    <div
                      v-else
                      class="flex aspect-[4/3] flex-col items-center justify-center gap-1.5 p-4 text-center text-surface-400"
                    >
                      <i class="pi pi-image text-2xl" />
                      <span class="text-xs">No artwork selected</span>
                    </div>
                  </div>

                  <p
                    v-if="previewPlatform === 'instagram'"
                    class="m-0 mt-3 whitespace-pre-line text-xs leading-relaxed text-surface-800"
                  >
                    <strong class="font-semibold text-surface-900">
                      {{ brandProfile.business_name || brandProfile.broker_name || "brokerage" }}
                    </strong>
                    {{ form.caption || "Your Instagram caption will appear here." }}
                  </p>
                </div>

                <!-- Pre-flight Readiness Checklist -->
                <div class="border-t border-surface-200 bg-surface-50 px-3.5 py-2.5">
                  <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                    Buffer Readiness
                  </div>
                  <ul class="m-0 mt-1.5 flex list-none flex-col gap-1 p-0 text-xs">
                    <li class="flex items-center gap-1.5 text-surface-700">
                      <span
                        class="h-1.5 w-1.5 shrink-0"
                        :class="form.title.trim() ? 'bg-emerald-600' : 'bg-surface-300'"
                      />
                      Internal title {{ form.title.trim() ? "set" : "required" }}
                    </li>
                    <li class="flex items-center gap-1.5 text-surface-700">
                      <span
                        class="h-1.5 w-1.5 shrink-0"
                        :class="form.caption.trim() ? 'bg-emerald-600' : 'bg-surface-300'"
                      />
                      Caption {{ form.caption.trim() ? "ready" : "empty" }}
                    </li>
                    <li class="flex items-center gap-1.5 text-surface-700">
                      <span
                        class="h-1.5 w-1.5 shrink-0"
                        :class="
                          form.asset_id
                            ? 'bg-emerald-600'
                            : form.platforms.includes('instagram')
                              ? 'bg-amber-500'
                              : 'bg-surface-300'
                        "
                      />
                      {{
                        form.asset_id
                          ? "Artwork attached"
                          : form.platforms.includes("instagram")
                            ? "Image required for Instagram"
                            : "Artwork optional for Facebook"
                      }}
                    </li>
                  </ul>
                </div>
              </section>
            </aside>
          </div>
        </TabPanel>

        <!-- TAB 4: ASSET LIBRARY -->
        <TabPanel value="assets">
          <div class="flex flex-col gap-3 pt-3">
            <section
              class="flex flex-wrap items-end justify-between gap-3 rounded-[2px] border border-surface-200 bg-surface-0 p-3.5"
            >
              <div class="min-w-60 flex-1">
                <label
                  for="social-asset-alt"
                  class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >
                  Image description
                  <span class="font-normal normal-case text-surface-400">
                    (optional, applied on upload)
                  </span>
                </label>
                <InputText
                  id="social-asset-alt"
                  v-model="uploadAltText"
                  class="w-full max-w-xl"
                  size="small"
                  maxlength="500"
                  placeholder="Briefly describe the image for alt text"
                />
              </div>
              <div class="flex flex-wrap gap-2">
                <Button
                  label="Import Attempt 5"
                  icon="pi pi-download"
                  severity="secondary"
                  outlined
                  size="small"
                  :loading="importing"
                  @click="importStarterPack"
                />
                <input
                  ref="fileInput"
                  class="hidden"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  @change="onFileSelected"
                />
                <Button
                  label="Upload Image"
                  icon="pi pi-upload"
                  size="small"
                  :loading="uploading"
                  @click="fileInput?.click()"
                />
              </div>
            </section>

            <Message v-if="assetError" severity="error" :closable="false">{{ assetError }}</Message>

            <section class="overflow-hidden rounded-[2px] border border-surface-200 bg-surface-0">
              <DataTable
                :value="assets"
                data-key="id"
                size="small"
                :loading="assetsLoading"
                striped-rows
              >
                <template #empty>
                  <div class="py-10 text-center">
                    <i class="pi pi-images mb-2.5 block text-2xl text-surface-300" />
                    <p class="m-0 text-sm font-semibold text-surface-700">
                      Your asset library is empty
                    </p>
                    <p class="m-0 mt-1 text-xs text-surface-500">
                      Import the approved Attempt 5 set, upload an image, or generate one in Gemini
                      Studio.
                    </p>
                  </div>
                </template>
                <Column header="Preview" style="width: 96px">
                  <template #body="{ data }">
                    <button
                      type="button"
                      class="group relative block cursor-zoom-in overflow-hidden rounded-[2px] border border-surface-200 bg-surface-50 p-0"
                      :aria-label="`Expand ${data.original_filename}`"
                      title="Click to view full size"
                      @click="openAssetLightbox(data)"
                    >
                      <img
                        :src="socialAssetUrl(data)"
                        :alt="data.alt_text || data.original_filename"
                        class="block h-20 w-16 object-contain"
                      />
                      <span
                        class="pointer-events-none absolute inset-0 flex items-center justify-center bg-surface-900/40 text-white opacity-0 transition-opacity group-hover:opacity-100"
                      >
                        <i class="pi pi-search-plus text-xs" />
                      </span>
                    </button>
                  </template>
                </Column>
                <Column field="original_filename" header="Asset">
                  <template #body="{ data }">
                    <p class="m-0 text-sm font-semibold text-surface-900">
                      {{ data.original_filename }}
                    </p>
                    <p class="m-0 mt-0.5 text-xs tabular-nums text-surface-500">
                      {{ data.width }} × {{ data.height }} px · {{ formatBytes(data.size_bytes) }}
                    </p>
                  </template>
                </Column>
                <Column field="alt_text" header="Description">
                  <template #body="{ data }">
                    <span class="text-xs text-surface-700">{{ data.alt_text || "—" }}</span>
                  </template>
                </Column>
                <Column field="created_at" header="Added" style="width: 120px">
                  <template #body="{ data }">
                    <span class="text-xs tabular-nums text-surface-500">
                      {{ formatDate(data.created_at) }}
                    </span>
                  </template>
                </Column>
                <Column header="" style="width: 160px">
                  <template #body="{ data }">
                    <div class="flex justify-end gap-1">
                      <Button
                        label="Use in Studio"
                        icon="pi pi-arrow-right"
                        severity="secondary"
                        text
                        size="small"
                        title="Attach in Gemini Studio"
                        @click="useAssetInStudio(data)"
                      />
                      <Button
                        icon="pi pi-trash"
                        text
                        size="small"
                        severity="danger"
                        title="Remove asset"
                        aria-label="Remove asset"
                        @click="confirmDeleteAsset(data)"
                      />
                    </div>
                  </template>
                </Column>
              </DataTable>
            </section>
          </div>
        </TabPanel>

        <!-- TAB 5: BRAND IDENTITY & STANDALONE GENERATOR -->
        <TabPanel value="branding">
          <SocialCreativeStudio :assets="assets" @saved="onStudioSaved" />
        </TabPanel>
      </TabPanels>
    </Tabs>

    <!-- Universal Full-Size Image Lightbox -->
    <SocialImageLightbox v-model:visible="lightboxVisible" :image="lightboxImage" />

    <!-- Send Draft to Buffer Dialog -->
    <Dialog
      v-model:visible="bufferVisible"
      header="Send Draft to Buffer"
      :style="{ width: 'min(96vw, 560px)' }"
      modal
    >
      <div class="flex flex-col gap-4 pt-1">
        <!-- Draft Context Strip (clickable thumbnail pops full size) -->
        <div
          v-if="bufferTargetDraft"
          class="flex items-start gap-3 rounded-[2px] border border-surface-200 bg-surface-50 p-2.5"
        >
          <button
            v-if="bufferTargetDraft.asset"
            type="button"
            class="group relative block shrink-0 cursor-zoom-in overflow-hidden rounded-[2px] border border-surface-200 bg-surface-0 p-0"
            :aria-label="`Expand ${bufferTargetDraft.asset.original_filename}`"
            title="Click to view full size"
            @click="openAssetLightbox(bufferTargetDraft.asset)"
          >
            <img
              :src="socialAssetUrl(bufferTargetDraft.asset)"
              :alt="bufferTargetDraft.asset.alt_text || bufferTargetDraft.asset.original_filename"
              class="block h-14 w-11 object-cover"
            />
            <span
              class="pointer-events-none absolute inset-0 flex items-center justify-center bg-surface-900/40 text-white opacity-0 transition-opacity group-hover:opacity-100"
            >
              <i class="pi pi-search-plus text-[10px]" />
            </span>
          </button>
          <div class="min-w-0">
            <p class="m-0 text-sm font-semibold text-surface-900">{{ bufferTargetDraft.title }}</p>
            <p class="m-0 mt-0.5 line-clamp-2 text-xs text-surface-600">
              {{ bufferTargetDraft.caption || "No caption" }}
            </p>
          </div>
        </div>

        <Message severity="info" :closable="false">
          Immediate publishing (Publish Now) is disabled for safety while testing. Send posts to
          your Buffer Drafts, Queue, or a scheduled date &amp; time.
        </Message>

        <Message v-if="bufferDialogError" severity="error" :closable="false">
          {{ bufferDialogError }}
        </Message>

        <div v-if="bufferChannelsLoading" class="py-4 text-center text-xs text-surface-500">
          Loading your Buffer channels...
        </div>

        <template v-else-if="!bufferMeta.connected">
          <p class="m-0 text-sm text-surface-700">
            Connect your personal Buffer API key in Account Settings → Integrations before sending
            drafts.
          </p>
          <div>
            <Button
              label="Open Integrations Settings"
              icon="pi pi-external-link"
              size="small"
              @click="openIntegrationsSettings"
            />
          </div>
        </template>

        <template v-else-if="bufferMeta.channels.length === 0">
          <Message severity="warn" :closable="false">
            No Facebook or Instagram channels were found in your connected Buffer account. Connect a
            Facebook Page or Instagram account in Buffer first.
          </Message>
        </template>

        <template v-else>
          <fieldset class="m-0 border-0 p-0">
            <legend
              class="mb-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Buffer channels (Facebook &amp; Instagram)
            </legend>
            <div class="flex flex-col gap-2">
              <label
                v-for="channel in bufferMeta.channels"
                :key="channel.id"
                class="flex items-center justify-between gap-2 rounded-[2px] border border-surface-200 bg-surface-0 px-3 py-2 text-sm text-surface-800"
              >
                <span class="flex items-center gap-2">
                  <Checkbox
                    v-model="bufferSelectedChannels"
                    :input-id="`buffer-ch-${channel.id}`"
                    :value="channel.id"
                  />
                  <span class="font-medium">{{ channel.name }}</span>
                </span>
                <span
                  class="rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[11px] font-semibold text-surface-600"
                >
                  {{ channel.service === "instagram" ? "Instagram" : "Facebook" }}
                </span>
              </label>
            </div>
          </fieldset>

          <Message v-if="instagramMissingImage" severity="warn" :closable="false">
            Instagram requires an image. Attach an image from your Asset Library in Gemini Studio
            before sending to an Instagram channel.
          </Message>

          <div>
            <label
              for="buffer-delivery-mode"
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Delivery mode
            </label>
            <Select
              id="buffer-delivery-mode"
              v-model="bufferMode"
              :options="bufferModeOptions"
              option-label="label"
              option-value="value"
              class="w-full"
            />
          </div>

          <div v-if="bufferMode === 'custom_scheduled'">
            <label
              for="buffer-schedule-at"
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Scheduled date &amp; time (local)
            </label>
            <input
              id="buffer-schedule-at"
              v-model="bufferScheduleAt"
              type="datetime-local"
              class="w-full rounded border border-surface-300 bg-surface-0 px-3 py-2 text-sm tabular-nums text-surface-900"
            />
          </div>
        </template>
      </div>
      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          size="small"
          @click="bufferVisible = false"
        />
        <Button
          v-if="bufferMeta.connected && bufferMeta.channels.length > 0"
          label="Send to Buffer"
          icon="pi pi-send"
          size="small"
          :loading="bufferSending"
          :disabled="
            bufferSelectedChannels.length === 0 ||
            instagramMissingImage ||
            (bufferMode === 'custom_scheduled' && !bufferScheduleAt)
          "
          @click="submitSendToBuffer"
        />
      </template>
    </Dialog>

    <!-- Record Manual Publishing Dialog -->
    <Dialog
      v-model:visible="publishVisible"
      header="Record Manual Publishing"
      :style="{ width: 'min(96vw, 500px)' }"
      modal
    >
      <div class="flex flex-col gap-3.5 pt-1">
        <Message severity="info" :closable="false">
          Record a post published manually outside Buffer, or save its live URL.
        </Message>
        <div>
          <label
            for="published-url"
            class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >
            Published post link (optional)
          </label>
          <InputText
            id="published-url"
            v-model="publishedUrl"
            class="w-full"
            placeholder="https://..."
          />
        </div>
      </div>
      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          size="small"
          @click="publishVisible = false"
        />
        <Button
          label="Record Published"
          icon="pi pi-check"
          size="small"
          :loading="saving"
          @click="recordPublished"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { useConfirm } from "primevue/useconfirm";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Tab from "primevue/tab";
import TabList from "primevue/tablist";
import TabPanel from "primevue/tabpanel";
import TabPanels from "primevue/tabpanels";
import Tabs from "primevue/tabs";
import Textarea from "primevue/textarea";
import SocialCreativeStudio from "./SocialCreativeStudio.vue";
import SocialImageLightbox, { type LightboxImage } from "./SocialImageLightbox.vue";
import {
  socialContentApi,
  socialAssetUrl,
  type BufferDeliveryMode,
  type GeneratedSocialImage,
  type SocialBrandProfile,
  type SocialBufferChannelsData,
  type SocialBufferDelivery,
  type SocialBufferPostAsset,
  type SocialBufferScheduleData,
  type SocialBufferSchedulePost,
  type SocialContentAsset,
  type SocialPlatform,
  type SocialPostDraft,
  type SocialPostStatus,
} from "@/services/socialContentApi";
import {
  socialIntegrationsApi,
  type GeminiIntegrationStatus,
} from "@/services/socialIntegrationsApi";

const router = useRouter();
const toast = useToast();
const confirm = useConfirm();

const activeTab = ref("drafts");
const statusFilter = ref<SocialPostStatus | "all">("all");
const searchQuery = ref("");
const drafts = ref<SocialPostDraft[]>([]);
const assets = ref<SocialContentAsset[]>([]);
const draftsLoading = ref(false);
const assetsLoading = ref(false);
const importing = ref(false);
const uploading = ref(false);
const saving = ref(false);
const pageError = ref("");
const assetError = ref("");
const fileInput = ref<HTMLInputElement | null>(null);
const uploadAltText = ref("");
const publishVisible = ref(false);
const editingId = ref<number | null>(null);
const publishingDraft = ref<SocialPostDraft | null>(null);
const publishedUrl = ref("");

// Universal full-size image lightbox state
const lightboxVisible = ref(false);
const lightboxImage = ref<LightboxImage | null>(null);

// Integration metadata for KPI strip & setup banner
const integrationsLoaded = ref(false);
const geminiMeta = ref<GeminiIntegrationStatus>({
  configured: false,
  connected: false,
  source: "none",
  connected_at: null,
  text_model: "gemini-3.8-flash",
  image_model: "gemini-nano-banana-2.1",
});
const bufferMeta = ref<SocialBufferChannelsData>({
  connected: false,
  organization_name: null,
  publish_now_enabled: false,
  channels: [],
});
const brandProfile = reactive<SocialBrandProfile>({
  business_name: "",
  broker_name: "",
  tagline: "",
  email: "",
  phone: "",
  website: "",
  primary_color: "#152638",
  secondary_color: "#009ddc",
  guidelines: "",
  logo_asset_id: null,
});

// Live Buffer Schedule state
const bufferSchedule = ref<SocialBufferScheduleData>({
  connected: false,
  organization_name: null,
  publish_now_enabled: false,
  channels: [],
  posts: [],
  fetched_at: null,
});
const bufferScheduleLoading = ref(false);
const bufferScheduleError = ref("");
const scheduleStatusFilter = ref<"all" | "upcoming" | "draft" | "sent">("all");
const scheduleChannelFilter = ref<string>("all");

// Buffer dialog state
const bufferChannelsLoading = ref(false);
const bufferVisible = ref(false);
const bufferTargetDraft = ref<SocialPostDraft | null>(null);
const bufferSelectedChannels = ref<string[]>([]);
const bufferMode = ref<BufferDeliveryMode>("draft");
const bufferScheduleAt = ref("");
const bufferSending = ref(false);
const bufferDialogError = ref("");
const syncingDraftId = ref<number | null>(null);

// Studio Composer state
const previewPlatform = ref<SocialPlatform>("facebook");
const form = reactive<{
  title: string;
  caption: string;
  platforms: SocialPlatform[];
  asset_id: number | null;
  status: "draft" | "ready";
}>({
  title: "",
  caption: "",
  platforms: ["facebook"],
  asset_id: null,
  status: "draft",
});

// Gemini copy brief
const geminiBrief = ref("");
const geminiAudience = ref<"home" | "auto" | "commercial" | "general">("home");
const geminiTone = ref<"professional" | "friendly" | "educational">("professional");
const geminiGenerating = ref(false);
const geminiError = ref("");

// Inline Gemini image generation inside Studio
const inlineImageOpen = ref(false);
const inlineImagePrompt = ref("");
const inlineImageFormat = ref<"square" | "portrait">("portrait");
const inlineApplyBranding = ref(true);
const inlineImageGenerating = ref(false);
const inlineImageSaving = ref(false);
const inlineImageError = ref("");
const inlineGeneratedImage = ref<GeneratedSocialImage | null>(null);

const workflowSteps = [
  {
    key: "create",
    num: "1",
    tab: "studio",
    title: "Draft with Gemini",
    hint: "Generate & edit copy and branded artwork",
  },
  {
    key: "assets",
    num: "2",
    tab: "assets",
    title: "Manage Artwork",
    hint: "Upload, preview full size, or pick saved assets",
  },
  {
    key: "queue",
    num: "3",
    tab: "drafts",
    title: "Send to Buffer",
    hint: "Queue safely as Buffer draft or scheduled post",
  },
  {
    key: "schedule",
    num: "4",
    tab: "schedule",
    title: "Buffer Schedule",
    hint: "View live upcoming, draft, and sent Buffer posts",
  },
] as const;

const statusOptions = [
  { label: "All statuses", value: "all" },
  { label: "Draft", value: "draft" },
  { label: "Ready to post", value: "ready" },
  { label: "Scheduled / Queued", value: "scheduled" },
  { label: "Published", value: "published" },
];
const scheduleStatusOptions = [
  { label: "All Buffer posts", value: "all" },
  { label: "Upcoming (Queued / Scheduled)", value: "upcoming" },
  { label: "Buffer Drafts", value: "draft" },
  { label: "Recently Published", value: "sent" },
];
const workflowOptions = [
  { label: "Draft", value: "draft" },
  { label: "Ready to post", value: "ready" },
];
const bufferModeOptions = [
  { label: "Save to Buffer Draft (safest for testing)", value: "draft" },
  { label: "Add to Buffer Queue", value: "add_to_queue" },
  { label: "Schedule Date & Time", value: "custom_scheduled" },
];
const geminiAudienceOptions = [
  { label: "Home insurance", value: "home" },
  { label: "Auto insurance", value: "auto" },
  { label: "Commercial insurance", value: "commercial" },
  { label: "General", value: "general" },
];
const geminiToneOptions = [
  { label: "Professional", value: "professional" },
  { label: "Friendly", value: "friendly" },
  { label: "Educational", value: "educational" },
];
const inlineImageFormatOptions = [
  { label: "Portrait (4:5)", value: "portrait" },
  { label: "Square (1:1)", value: "square" },
];

const scheduleChannelOptions = computed(() => [
  { label: "All channels", value: "all" },
  ...bufferMeta.value.channels.map((ch) => ({
    label: `${ch.service === "instagram" ? "Instagram" : "Facebook"}: ${ch.name}`,
    value: ch.id,
  })),
]);

const filteredDrafts = computed(() => {
  const q = searchQuery.value.trim().toLowerCase();
  if (!q) return drafts.value;
  return drafts.value.filter(
    (item) =>
      item.title.toLowerCase().includes(q) || (item.caption || "").toLowerCase().includes(q),
  );
});

const kpiCounts = computed(() => {
  const counts = { draft: 0, ready: 0, scheduled: 0, published: 0 };
  for (const item of drafts.value) {
    if (item.status in counts) counts[item.status as keyof typeof counts] += 1;
  }
  return counts;
});

const bufferUpcomingCount = computed(
  () =>
    bufferSchedule.value.posts.filter(
      (p) => p.status === "scheduled" || p.status === "queued",
    ).length,
);
const bufferDraftCount = computed(
  () => bufferSchedule.value.posts.filter((p) => p.status === "draft").length,
);
const bufferSentCount = computed(
  () => bufferSchedule.value.posts.filter((p) => p.status === "sent").length,
);

const scheduleGroups = computed(() => {
  const groups = new Map<string, { key: string; label: string; posts: SocialBufferSchedulePost[] }>();
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const tomorrow = new Date(today);
  tomorrow.setDate(tomorrow.getDate() + 1);

  for (const post of bufferSchedule.value.posts) {
    let key: string;
    let label: string;
    if (post.status === "draft") {
      key = "drafts";
      label = "Buffer Drafts (Unscheduled)";
    } else if (post.status === "sent") {
      key = "sent";
      label = "Recently Published";
    } else if (post.due_at) {
      const dt = new Date(post.due_at);
      const dayStart = new Date(dt.getFullYear(), dt.getMonth(), dt.getDate());
      key = `day-${dayStart.toISOString().slice(0, 10)}`;
      if (dayStart.getTime() === today.getTime()) {
        label = `Today · ${dt.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })}`;
      } else if (dayStart.getTime() === tomorrow.getTime()) {
        label = `Tomorrow · ${dt.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })}`;
      } else {
        label = dt.toLocaleDateString(undefined, {
          weekday: "short",
          month: "short",
          day: "numeric",
          year: dt.getFullYear() !== today.getFullYear() ? "numeric" : undefined,
        });
      }
    } else {
      key = "queued-unassigned";
      label = "Buffer Queue (Next Available Slot)";
    }

    const existing = groups.get(key);
    if (existing) existing.posts.push(post);
    else groups.set(key, { key, label, posts: [post] });
  }
  return Array.from(groups.values());
});

const showIntegrationBanner = computed(
  () => integrationsLoaded.value && (!geminiMeta.value.connected || !bufferMeta.value.connected),
);

const integrationBannerMessage = computed(() => {
  if (!geminiMeta.value.connected && !bufferMeta.value.connected) {
    return "Connect your Google Gemini API key and Buffer API key to generate campaigns and queue posts.";
  }
  if (!geminiMeta.value.connected) {
    return "Connect your Google Gemini API key to generate campaign captions and artwork.";
  }
  return "Connect your Buffer Personal API key to send Facebook & Instagram drafts to Buffer.";
});

const selectedAsset = computed(
  () => assets.value.find((asset) => asset.id === form.asset_id) ?? null,
);

const recentAssets = computed(() => assets.value.slice(0, 8));

const livePreviewImageSrc = computed(() => {
  if (inlineGeneratedImage.value) {
    return `data:image/png;base64,${inlineGeneratedImage.value.image_base64}`;
  }
  return selectedAsset.value ? socialAssetUrl(selectedAsset.value) : "";
});

const brandInitials = computed(() => {
  const name = (brandProfile.business_name || brandProfile.broker_name || "IM").trim();
  const parts = name.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0]?.[0] ?? ""}${parts[1]?.[0] ?? ""}`.toUpperCase();
  }
  return name.slice(0, 2).toUpperCase();
});

const instagramMissingImage = computed(() => {
  if (!bufferTargetDraft.value || bufferTargetDraft.value.asset) return false;
  return bufferSelectedChannels.value.some((id) => {
    const channel = bufferMeta.value.channels.find((ch) => ch.id === id);
    return channel?.service === "instagram";
  });
});

function apiMessage(error: unknown, fallback: string): string {
  const response = error as { response?: { data?: { error?: string; message?: string } } };
  return response.response?.data?.message ?? response.response?.data?.error ?? fallback;
}
function platformLabel(platform: SocialPlatform): string {
  return platform === "facebook" ? "Facebook" : "Instagram";
}
function statusLabel(status: SocialPostStatus): string {
  return (
    {
      draft: "Draft",
      ready: "Ready",
      scheduled: "Scheduled",
      published: "Published",
    }[status] ?? status
  );
}
function bufferStatusText(status: string): string {
  return (
    {
      draft: "Buffer Draft",
      queued: "Queued",
      scheduled: "Scheduled",
      sent: "Published",
      error: "Error",
    }[status] ?? status
  );
}
function statusBadgeClass(status: SocialPostStatus): string {
  return (
    {
      draft: "border-surface-200 bg-surface-50 text-surface-700",
      ready: "border-surface-300 bg-surface-100 text-surface-900",
      scheduled:
        "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/35 dark:text-amber-300",
      published:
        "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/35 dark:text-emerald-300",
    }[status] ?? "border-surface-200 bg-surface-50 text-surface-700"
  );
}
function statusDotClass(status: SocialPostStatus): string {
  return (
    {
      draft: "bg-surface-400",
      ready: "bg-surface-700",
      scheduled: "bg-amber-500",
      published: "bg-emerald-600",
    }[status] ?? "bg-surface-400"
  );
}
function deliveryLabel(delivery: SocialBufferDelivery): string {
  const platform = delivery.service === "instagram" ? "IG" : "FB";
  return `${platform} · ${bufferStatusText(delivery.status)}`;
}
function deliveryBadgeClass(status: string): string {
  return (
    {
      draft: "border-surface-200 bg-surface-50 text-surface-700",
      queued: "border-surface-300 bg-surface-100 text-surface-800",
      scheduled:
        "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/35 dark:text-amber-300",
      sent: "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/35 dark:text-emerald-300",
      error:
        "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/35 dark:text-red-300",
    }[status] ?? "border-surface-200 bg-surface-50 text-surface-700"
  );
}
function deliveryDotClass(status: string): string {
  return (
    {
      draft: "bg-surface-400",
      queued: "bg-surface-600",
      scheduled: "bg-amber-500",
      sent: "bg-emerald-600",
      error: "bg-red-600",
    }[status] ?? "bg-surface-400"
  );
}
function hasTrackedBufferPost(draft: SocialPostDraft): boolean {
  return Boolean(draft.buffer_deliveries?.some((d) => Boolean(d.buffer_post_id)));
}
function formatDate(value: string | null) {
  return value ? new Date(value).toLocaleDateString() : "—";
}
function formatTime(value: string | null) {
  return value
    ? new Date(value).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })
    : "";
}
function formatScheduleSlot(post: SocialBufferSchedulePost): string {
  const ts = post.status === "sent" ? post.sent_at || post.due_at : post.due_at;
  if (!ts) return post.status === "draft" ? "Not scheduled" : "Next queue slot";
  const dt = new Date(ts);
  if (post.status === "sent") {
    return dt.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  }
  return dt.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
}
function formatBytes(bytes: number) {
  return bytes >= 1024 * 1024
    ? `${(bytes / (1024 * 1024)).toFixed(1)} MB`
    : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

// Universal Lightbox helpers
function openLightbox(image: LightboxImage) {
  lightboxImage.value = image;
  lightboxVisible.value = true;
}
function openAssetLightbox(asset: SocialContentAsset) {
  openLightbox({
    src: socialAssetUrl(asset),
    title: asset.original_filename,
    alt: asset.alt_text || asset.original_filename,
    width: asset.width,
    height: asset.height,
    sizeBytes: asset.size_bytes,
    subtitle: asset.alt_text || "No image description",
    downloadName: asset.original_filename,
  });
}
function openBufferAssetLightbox(asset: SocialBufferPostAsset, post: SocialBufferSchedulePost) {
  openLightbox({
    src: asset.full_url || asset.thumbnail_url,
    title: `${post.channel_name} · ${bufferStatusText(post.status)}`,
    alt: asset.alt_text || post.text.slice(0, 120) || "Buffer post artwork",
    width: asset.width,
    height: asset.height,
    subtitle: asset.alt_text || post.text.slice(0, 140),
  });
}
function popLivePreviewImage() {
  if (inlineGeneratedImage.value) {
    openLightbox({
      src: `data:image/png;base64,${inlineGeneratedImage.value.image_base64}`,
      title: "Gemini Generated Preview",
      alt: inlineImagePrompt.value.trim() || "Generated campaign preview",
      width: inlineGeneratedImage.value.width,
      height: inlineGeneratedImage.value.height,
      subtitle: inlineImagePrompt.value.trim() || "Unsaved preview",
      downloadName: "gemini-preview.png",
    });
    return;
  }
  if (selectedAsset.value) {
    openAssetLightbox(selectedAsset.value);
  }
}

function clearFilters() {
  searchQuery.value = "";
  if (statusFilter.value !== "all") {
    statusFilter.value = "all";
    void loadDrafts();
  }
}
function openIntegrationsSettings() {
  bufferVisible.value = false;
  void router?.push({ path: "/account-settings", query: { tab: "integrations" } });
}
function selectWorkflowStep(tab: string) {
  activeTab.value = tab;
  if (tab === "schedule" && bufferMeta.value.connected && !bufferSchedule.value.fetched_at) {
    void loadBufferSchedule();
  }
}
function onTabChange(value: string | number) {
  if (value === "schedule" && bufferMeta.value.connected && !bufferSchedule.value.fetched_at) {
    void loadBufferSchedule();
  }
}
function selectAsset(assetId: number) {
  inlineGeneratedImage.value = null;
  form.asset_id = form.asset_id === assetId ? null : assetId;
}

async function loadDrafts() {
  draftsLoading.value = true;
  pageError.value = "";
  try {
    drafts.value = (
      await socialContentApi.listDrafts(
        statusFilter.value === "all" ? undefined : statusFilter.value,
      )
    ).data;
  } catch (error) {
    pageError.value = apiMessage(error, "Could not load post drafts.");
  } finally {
    draftsLoading.value = false;
  }
}
async function loadAssets() {
  assetsLoading.value = true;
  assetError.value = "";
  try {
    assets.value = (await socialContentApi.listAssets()).data;
  } catch (error) {
    assetError.value = apiMessage(error, "Could not load the asset library.");
  } finally {
    assetsLoading.value = false;
  }
}
async function loadBufferChannels() {
  bufferChannelsLoading.value = true;
  try {
    bufferMeta.value = await socialContentApi.listBufferChannels();
  } catch {
    // non-fatal
  } finally {
    bufferChannelsLoading.value = false;
  }
}
async function loadBufferSchedule() {
  bufferScheduleLoading.value = true;
  bufferScheduleError.value = "";
  try {
    const data = await socialContentApi.getBufferSchedule({
      status: scheduleStatusFilter.value,
      channel_id: scheduleChannelFilter.value === "all" ? null : scheduleChannelFilter.value,
    });
    bufferSchedule.value = data;
    if (data.connected) {
      bufferMeta.value = {
        connected: data.connected,
        organization_name: data.organization_name,
        publish_now_enabled: data.publish_now_enabled,
        channels: data.channels,
      };
    }
  } catch (error) {
    bufferScheduleError.value = apiMessage(error, "Could not load your Buffer post schedule.");
  } finally {
    bufferScheduleLoading.value = false;
  }
}
async function loadGeminiStatus() {
  try {
    const { data } = await socialIntegrationsApi.getGeminiStatus();
    geminiMeta.value = data;
  } catch {
    // non-fatal
  }
}
async function loadBrandingSummary() {
  try {
    Object.assign(brandProfile, await socialContentApi.getBranding());
  } catch {
    // non-fatal
  }
}

function resetForm() {
  editingId.value = null;
  Object.assign(form, {
    title: "",
    caption: "",
    platforms: ["facebook"],
    asset_id: null,
    status: "draft",
  });
  geminiBrief.value = "";
  geminiError.value = "";
  inlineGeneratedImage.value = null;
  inlineImageError.value = "";
}

function openNewInStudio() {
  resetForm();
  activeTab.value = "studio";
}

function openEditInStudio(draft: SocialPostDraft) {
  editingId.value = draft.id;
  Object.assign(form, {
    title: draft.title,
    caption: draft.caption,
    platforms: [...draft.platforms],
    asset_id: draft.asset?.id ?? null,
    status: draft.status === "draft" || draft.status === "ready" ? draft.status : "ready",
  });
  previewPlatform.value = draft.platforms[0] ?? "facebook";
  inlineGeneratedImage.value = null;
  activeTab.value = "studio";
}

function openDraftById(draftId: number) {
  const found = drafts.value.find((item) => item.id === draftId);
  if (found) {
    openEditInStudio(found);
  } else {
    activeTab.value = "drafts";
  }
}

function useAssetInStudio(asset: SocialContentAsset) {
  form.asset_id = asset.id;
  inlineGeneratedImage.value = null;
  activeTab.value = "studio";
}

async function generateWithGemini() {
  geminiGenerating.value = true;
  geminiError.value = "";
  try {
    const generated = await socialContentApi.generateCampaignCopy({
      brief: geminiBrief.value.trim(),
      audience: geminiAudience.value,
      platforms: [...form.platforms],
      tone: geminiTone.value,
    });
    form.title = generated.title;
    form.caption = generated.caption;
    toast.add({
      severity: "success",
      summary: "Draft generated with Gemini",
      detail: "Review the copy before saving or sending to Buffer.",
      life: 3500,
    });
  } catch (error) {
    geminiError.value = apiMessage(
      error,
      "Could not generate copy. Check your Google Gemini API key in Account Settings → Integrations.",
    );
  } finally {
    geminiGenerating.value = false;
  }
}

async function generateInlineImage() {
  inlineImageGenerating.value = true;
  inlineImageError.value = "";
  try {
    inlineGeneratedImage.value = await socialContentApi.generateImage({
      prompt: inlineImagePrompt.value.trim(),
      format: inlineImageFormat.value,
      apply_branding: inlineApplyBranding.value,
    });
  } catch (error) {
    inlineImageError.value = apiMessage(
      error,
      "Could not generate an image with Gemini. Check your Gemini API key and billing credits.",
    );
  } finally {
    inlineImageGenerating.value = false;
  }
}

async function saveAndAttachInlineImage() {
  if (!inlineGeneratedImage.value) return;
  inlineImageSaving.value = true;
  inlineImageError.value = "";
  try {
    const bytes = Uint8Array.from(atob(inlineGeneratedImage.value.image_base64), (ch) =>
      ch.charCodeAt(0),
    );
    const saved = await socialContentApi.uploadAsset(
      new File([bytes], `gemini-${Date.now()}.png`, { type: "image/png" }),
      inlineImagePrompt.value.trim().slice(0, 500),
    );
    await loadAssets();
    form.asset_id = saved.id;
    inlineGeneratedImage.value = null;
    inlineImageOpen.value = false;
    toast.add({
      severity: "success",
      summary: "Artwork saved & attached",
      life: 3000,
    });
  } catch (error) {
    inlineImageError.value = apiMessage(error, "Could not save generated image.");
  } finally {
    inlineImageSaving.value = false;
  }
}

async function saveDraft(openBufferAfter = false) {
  saving.value = true;
  pageError.value = "";
  try {
    const payload = {
      title: form.title.trim(),
      caption: form.caption,
      platforms: form.platforms,
      asset_id: form.asset_id,
      status: form.status,
    };
    const saved = editingId.value
      ? await socialContentApi.updateDraft(editingId.value, payload)
      : await socialContentApi.createDraft(payload);
    editingId.value = saved.id;
    toast.add({ severity: "success", summary: "Post draft saved", life: 3000 });
    await loadDrafts();
    if (openBufferAfter) {
      await openBufferDialog(saved);
    } else {
      activeTab.value = "drafts";
    }
  } catch (error) {
    pageError.value = apiMessage(error, "Could not save this post draft.");
  } finally {
    saving.value = false;
  }
}

function confirmDeleteDraft(draft: SocialPostDraft) {
  confirm.require({
    message: `Delete “${draft.title}”?`,
    header: "Delete Post Draft",
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Delete",
    rejectLabel: "Cancel",
    acceptClass: "p-button-danger",
    accept: async () => {
      try {
        await socialContentApi.deleteDraft(draft.id);
        if (editingId.value === draft.id) resetForm();
        await loadDrafts();
        toast.add({ severity: "success", summary: "Draft deleted", life: 2500 });
      } catch (error) {
        pageError.value = apiMessage(error, "Could not delete the draft.");
      }
    },
  });
}

function confirmDeleteAsset(asset: SocialContentAsset) {
  confirm.require({
    message: `Remove “${asset.original_filename}”? Drafts using it will keep their captions but lose the image.`,
    header: "Remove Asset",
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Remove",
    rejectLabel: "Cancel",
    acceptClass: "p-button-danger",
    accept: async () => {
      try {
        await socialContentApi.deleteAsset(asset.id);
        if (form.asset_id === asset.id) form.asset_id = null;
        await Promise.all([loadAssets(), loadDrafts()]);
        toast.add({ severity: "success", summary: "Asset removed", life: 2500 });
      } catch (error) {
        assetError.value = apiMessage(error, "Could not remove the image.");
      }
    },
  });
}

async function openBufferDialog(draft: SocialPostDraft) {
  bufferTargetDraft.value = draft;
  bufferMode.value = "draft";
  bufferScheduleAt.value = "";
  bufferDialogError.value = "";
  bufferVisible.value = true;
  if (!bufferMeta.value.connected || bufferMeta.value.channels.length === 0) {
    await loadBufferChannels();
  }
  bufferSelectedChannels.value = bufferMeta.value.channels
    .filter((ch) => draft.platforms.includes(ch.service as SocialPlatform))
    .map((ch) => ch.id);
}

async function submitSendToBuffer() {
  if (!bufferTargetDraft.value) return;
  bufferSending.value = true;
  bufferDialogError.value = "";
  try {
    const dueAtIso =
      bufferMode.value === "custom_scheduled" && bufferScheduleAt.value
        ? new Date(bufferScheduleAt.value).toISOString()
        : null;
    const result = await socialContentApi.sendToBuffer(bufferTargetDraft.value.id, {
      channel_ids: [...bufferSelectedChannels.value],
      mode: bufferMode.value,
      due_at: dueAtIso,
    });
    bufferVisible.value = false;
    toast.add({
      severity: result.errors.length ? "warn" : "success",
      summary: "Sent to Buffer",
      detail: result.errors.length
        ? `Sent with warnings: ${result.errors.join("; ")}`
        : "Your post has been sent to Buffer and added to your schedule.",
      life: 4500,
    });
    await Promise.all([loadDrafts(), loadBufferSchedule()]);
    activeTab.value = "schedule";
  } catch (error) {
    bufferDialogError.value = apiMessage(error, "Could not send this post to Buffer.");
  } finally {
    bufferSending.value = false;
  }
}

async function syncDraftBufferStatus(draft: SocialPostDraft) {
  syncingDraftId.value = draft.id;
  pageError.value = "";
  try {
    await socialContentApi.syncBufferStatus(draft.id);
    await Promise.all([loadDrafts(), loadBufferSchedule()]);
    toast.add({
      severity: "success",
      summary: "Buffer status synced",
      life: 2500,
    });
  } catch (error) {
    pageError.value = apiMessage(error, "Could not sync Buffer status.");
  } finally {
    syncingDraftId.value = null;
  }
}

function openPublish(draft: SocialPostDraft) {
  publishingDraft.value = draft;
  publishedUrl.value = "";
  publishVisible.value = true;
}

async function recordPublished() {
  if (!publishingDraft.value) return;
  saving.value = true;
  try {
    await socialContentApi.markPublished(
      publishingDraft.value.id,
      publishedUrl.value.trim() || null,
    );
    publishVisible.value = false;
    toast.add({ severity: "success", summary: "Publishing recorded", life: 3000 });
    await loadDrafts();
  } catch (error) {
    pageError.value = apiMessage(error, "Could not record this post.");
  } finally {
    saving.value = false;
  }
}

async function importStarterPack() {
  importing.value = true;
  assetError.value = "";
  try {
    const result = await socialContentApi.importStarterPack();
    await loadAssets();
    toast.add({
      severity: "success",
      summary: "Attempt 5 assets imported",
      detail: `${result.imported} added, ${result.skipped} already present.`,
      life: 4000,
    });
  } catch (error) {
    assetError.value = apiMessage(error, "Could not import the Attempt 5 assets.");
  } finally {
    importing.value = false;
  }
}

async function onFileSelected(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = "";
  if (!file) return;
  uploading.value = true;
  assetError.value = "";
  try {
    await socialContentApi.uploadAsset(file, uploadAltText.value);
    uploadAltText.value = "";
    await loadAssets();
    toast.add({ severity: "success", summary: "Image uploaded", life: 2500 });
  } catch (error) {
    assetError.value = apiMessage(error, "Could not upload this image.");
  } finally {
    uploading.value = false;
  }
}

async function onStudioSaved() {
  await Promise.all([loadAssets(), loadBrandingSummary()]);
}

onMounted(async () => {
  await Promise.all([
    loadDrafts(),
    loadAssets(),
    loadBufferChannels(),
    loadGeminiStatus(),
    loadBrandingSummary(),
  ]);
  integrationsLoaded.value = true;
  if (bufferMeta.value.connected) {
    void loadBufferSchedule();
  }
});
</script>

<template>
  <div class="flex flex-col items-center justify-center h-full text-center py-16">
    <section
      class="w-full max-w-sm rounded-[2px] border border-surface-200 bg-surface-0 px-6 py-8 flex flex-col items-center gap-3"
    >
      <div
        class="w-11 h-11 rounded-[2px] border border-surface-200 bg-surface-50 flex items-center justify-center"
      >
        <i class="pi pi-compass text-lg text-surface-500" aria-hidden="true" />
      </div>
      <div class="space-y-1">
        <h2 class="text-base font-semibold tracking-tight text-surface-900 m-0">New Tab</h2>
        <p class="text-xs text-surface-500 m-0 leading-relaxed">
          Select a workspace from the sidebar, or press
          <kbd
            class="inline-flex items-center rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[10px] font-semibold font-sans text-surface-700"
            >Ctrl K</kbd
          >
          to search clients, members, and policies.
        </p>
      </div>
    </section>
  </div>
</template>

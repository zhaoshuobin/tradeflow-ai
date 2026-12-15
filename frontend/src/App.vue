<script setup lang="ts">
import { onMounted } from "vue";

import AppSidebar from "@/components/AppSidebar.vue";
import { useAppStore } from "@/stores/app";

const appStore = useAppStore();

onMounted(() => {
  void appStore.checkBackendHealth();
});
</script>

<template>
  <div class="min-h-screen flex bg-slate-50 text-slate-900">
    <AppSidebar />
    <main class="flex-1 min-w-0 overflow-y-auto">
      <RouterView />
    </main>
  </div>
</template>

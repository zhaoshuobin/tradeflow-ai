<script setup lang="ts">
import { computed, onMounted } from "vue";
import { useRoute } from "vue-router";

import AppSidebar from "@/components/AppSidebar.vue";
import { useAppStore } from "@/stores/app";
import { useAuthStore } from "@/stores/auth";

const route = useRoute();
const appStore = useAppStore();
const authStore = useAuthStore();

const showSidebar = computed(() => route.meta.public !== true);

onMounted(() => {
  void appStore.checkBackendHealth();
  void authStore.hydrate();
});
</script>

<template>
  <div v-if="showSidebar" class="min-h-screen flex bg-[#F8F9FA] text-slate-900">
    <AppSidebar />
    <main class="flex-1 min-w-0 overflow-y-auto">
      <RouterView />
    </main>
  </div>
  <RouterView v-else />
</template>

<template>
  <!-- Main Content -->
  <div class="flex-grow container mx-auto px-4 sm:px-6 lg:px-8 py-8">
    <div class="mb-8">
      <h1 class="text-3xl font-bold text-slate-50">Services</h1>
      <p class="mt-1 text-slate-400">Monitor your services and their logs</p>
    </div>

    <div v-if="loading" class="text-center text-slate-400">
      <p>Loading services...</p>
    </div>

    <div v-if="error" class="text-center text-red-400">
      <p>Failed to load services. Please try again later.</p>
    </div>

    <div v-if="!loading && !error">
      <!-- Sections for each category -->
      <section v-for="(services, category) in servicesByCategory" :key="category" class="mb-12">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-semibold text-slate-100">{{ category }}</h2>
          <button @click="toggleSection(category)" class="flex items-center space-x-2 text-sm text-sky-400 hover:text-sky-300 font-medium">
            <span>{{ isSectionOpen(category) ? 'Collapse' : 'Expand' }}</span>
            <svg class="w-4 h-4 transition-transform" :class="{'rotate-180': !isSectionOpen(category)}" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <polyline points="18 15 12 9 6 15"></polyline>
            </svg>
          </button>
        </div>
        <div v-if="isSectionOpen(category)" class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-6">
          <!-- Service Cards -->
          <NuxtLink v-for="service in services" :key="service.id" :to="`/service/${service.id}`" class="bg-[#1e293b] p-6 rounded-lg flex flex-col items-center justify-center text-center aspect-square hover:bg-slate-700/50 hover:-translate-y-1 transition-all duration-300 cursor-pointer">
              <div class="bg-slate-700/50 p-4 rounded-lg mb-4">
                  <svg class="w-8 h-8 text-sky-400" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="21" r="1"></circle><circle cx="20" cy="21" r="1"></circle><path d="M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6"></path></svg>
              </div>
              <h3 class="font-semibold text-slate-50 mb-2">{{ service.service_name || service.name }}</h3>
              <div class="flex items-center gap-2 text-xs">
                <span class="px-2 py-1 bg-sky-500/20 text-sky-300 rounded-full">{{ service.branch || 'main' }}</span>
                <span class="px-2 py-1 bg-slate-700 text-slate-300 rounded-full">{{ service.profile || service.env || 'prod' }}</span>
              </div>
          </NuxtLink>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue';
import { useServiceStore } from '@/stores/serviceStore';

const serviceStore = useServiceStore();

const loading = computed(() => serviceStore.loading);
const error = computed(() => serviceStore.error);
const servicesByCategory = computed(() => serviceStore.servicesByCategory);

// 섹션별 열림/닫힘 상태를 관리하는 객체
const openSections = ref({});

// 섹션의 열림/닫힘 상태를 토글하는 함수
const toggleSection = (category) => {
  openSections.value[category] = !openSections.value[category];
};

// 섹션이 열려 있는지 확인하는 함수
const isSectionOpen = (category) => {
  return openSections.value[category] !== false;
};

onMounted(() => {
  serviceStore.fetchServices().then(() => {
    // 기본적으로 모든 섹션을 열린 상태로 설정
    for (const category in servicesByCategory.value) {
      openSections.value[category] = true;
    }
  });
});

// 페이지별 head 정보 설정
useHead({
  title: '서비스 대시보드 | LogLens',
});
</script>


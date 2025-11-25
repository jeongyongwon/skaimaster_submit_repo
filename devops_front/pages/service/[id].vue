<template>
  <div v-if="loading" class="container mx-auto px-4 sm:px-6 lg:px-8 py-8">
    <div class="text-center">
      <p class="text-slate-400">Loading service details...</p>
    </div>
  </div>
  <div v-else-if="error" class="container mx-auto px-4 sm:px-6 lg:px-8 py-8">
    <div class="text-center">
      <p class="text-red-400">{{ error }}</p>
    </div>
  </div>
  <div v-else-if="service" class="container mx-auto px-4 sm:px-6 lg:px-8 py-8">
    <!-- Breadcrumbs and Header -->
    <div class="flex flex-col sm:flex-row justify-between sm:items-center gap-4 mb-8">
      <div>
        <!-- Breadcrumbs -->
        <nav class="text-sm font-medium text-slate-400 mb-2">
          <NuxtLink to="/service/dashboard" class="hover:text-slate-200">Services</NuxtLink>
          <span class="mx-2">/</span>
          <span class="text-slate-200">{{ service.service_name }}</span>
        </nav>
        <h1 class="text-3xl font-bold text-slate-50">{{ service.service_name }}</h1>
        <p class="mt-1 text-slate-400">
          Service running on <span class="text-sky-400 font-medium">{{ service.profile }}</span>
        </p>
      </div>
      <!-- <button class="flex-shrink-0 bg-blue-600 hover:bg-blue-700 text-white font-semibold py-2 px-4 rounded-lg flex items-center justify-center space-x-2 transition-colors w-full sm:w-auto">
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line><polyline points="10 9 9 9 8 9"></polyline>
        </svg>
        <span>View Logs</span>
      </button> -->
    </div>

    <!-- Top Details Grid -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
      <!-- Node Details Card -->
      <div class="bg-[#1e293b] p-6 rounded-lg">
        <h3 class="text-lg font-semibold text-slate-100 mb-4">Service Instances</h3>
        <div class="space-y-3 text-sm">
          <div v-if="instances.length === 0" class="text-slate-400">
            No instances found
          </div>
          <div v-for="instance in instances" :key="instance.id" class="flex justify-between items-center border-b border-slate-700 pb-2 last:border-b-0">
            <span class="text-slate-400">{{ instance.instance_name }}</span>
            <span class="font-medium text-slate-200">{{ instance.ip_address }}</span>
          </div>
        </div>
      </div>

      <!-- Git Repository Card -->
      <div class="bg-[#1e293b] p-6 rounded-lg">
        <h3 class="text-lg font-semibold text-slate-100 mb-4">Git Repository</h3>
        <div class="space-y-3 text-sm">
          <div class="flex justify-between items-center">
            <span class="text-slate-400">Repository</span>
            <a :href="service.repo_url" target="_blank" class="font-medium text-blue-400 hover:underline break-all">{{ service.repo_url }}</a>
          </div>
          <div class="flex justify-between items-center">
            <span class="text-slate-400">Branch</span>
            <span class="font-medium text-slate-200 bg-blue-500/20 text-blue-300 px-2 py-1 rounded-full flex items-center space-x-1">
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="6" y1="3" x2="6" y2="15"></line><circle cx="18" cy="6" r="3"></circle><circle cx="6" cy="18" r="3"></circle><path d="M18 9a9 9 0 0 1-9 9"></path></svg>
              <span>{{ service.branch }}</span>
            </span>
          </div>
        </div>
      </div>
    </div>

    <!-- Bottom Details Cards -->
    <div class="space-y-6">
      <!-- CI/CD Details Card -->
      <div class="bg-[#1e293b] p-6 rounded-lg flex flex-col md:flex-row items-center gap-6">
        <div class="flex-grow">
          <h3 class="text-lg font-semibold text-slate-100">CI/CD Details</h3>
          <p class="text-slate-400 mt-2 mb-4 text-sm">Explore continuous integration and deployment pipelines, history, and status.</p>
          <NuxtLink :to="`/service/cicd/${serviceId}`" class="font-semibold text-blue-400 hover:text-blue-300 flex items-center space-x-2 text-sm">
            <span>View Details</span>
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"></line><polyline points="12 5 19 12 12 19"></polyline></svg>
          </NuxtLink>
        </div>
        <div class="flex-shrink-0 w-full md:w-auto">
          <img src="https://placehold.co/200x120/0f172a/64748b?text=CI/CD+Pipeline" alt="CI/CD Status" class="rounded-lg object-cover w-full h-auto md:w-[200px] md:h-[120px]">
        </div>
      </div>

      <!-- Application Monitoring Card -->
      <div class="bg-[#1e293b] p-6 rounded-lg flex flex-col md:flex-row items-center gap-6">
        <div class="flex-grow">
          <h3 class="text-lg font-semibold text-slate-100">Application Monitoring</h3>
          <p class="text-slate-400 mt-2 mb-4 text-sm">Access detailed performance metrics, error rates, and AI-powered error analysis.</p>
          <NuxtLink :to="`/service/application/${serviceId}`" class="font-semibold text-blue-400 hover:text-blue-300 flex items-center space-x-2 text-sm">
            <span>View Application Logs</span>
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"></line><polyline points="12 5 19 12 12 19"></polyline></svg>
          </NuxtLink>
        </div>
        <div class="flex-shrink-0 w-full md:w-auto">
          <img src="https://placehold.co/200x120/e2e8f0/64748b?text=Monitoring+Dashboard" alt="Application Monitoring Dashboard" class="rounded-lg object-cover w-full h-auto md:w-[200px] md:h-[120px]">
        </div>
      </div>
    </div>
  </div>
  <div v-else class="text-center py-12">
    <p class="text-slate-400">Service not found.</p>
  </div>
</template>

<script setup>
import { useRoute } from 'vue-router';
import { ref, onMounted } from 'vue';

const route = useRoute();
const serviceId = parseInt(route.params.id, 10);

const service = ref(null);
const instances = ref([]);
const loading = ref(true);
const error = ref(null);

const { $axios } = useNuxtApp();

const fetchServiceDetails = async () => {
  try {
    loading.value = true;
    const response = await $axios.get(`/service/${serviceId}`);
    service.value = response.data.service;
    instances.value = response.data.instances;
  } catch (err) {
    console.error('Failed to fetch service details:', err);
    error.value = 'Failed to load service details';
  } finally {
    loading.value = false;
  }
};

onMounted(() => {
  fetchServiceDetails();
});

useHead(() => ({
  title: service.value ? `${service.value.service_name} | LogLens` : 'Service Details | LogLens',
}));
</script>

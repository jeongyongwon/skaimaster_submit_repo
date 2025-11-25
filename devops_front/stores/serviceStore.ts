import { defineStore } from 'pinia';

export const useServiceStore = defineStore('service', {
  state: () => ({
    services: [],
    loading: false,
    error: null,
  }),
  getters: {
    // 카테고리별로 서비스를 그룹화하는 getter (profile 기준)
    servicesByCategory: (state) => {
      return state.services.reduce((acc, service) => {
        const category = service.profile || service.category || 'Production';
        if (!acc[category]) {
          acc[category] = [];
        }
        acc[category].push(service);
        return acc;
      }, {});
    },
  },
  actions: {
    async fetchServices() {
      this.loading = true;
      this.error = null;
      const { $axios } = useNuxtApp();
      try {
        const response = await $axios.get('/services');
        this.services = response.data;
      } catch (error) {
        this.error = error;
        console.error("Failed to fetch services:", error);
      } finally {
        this.loading = false;
      }
    },
  },
});

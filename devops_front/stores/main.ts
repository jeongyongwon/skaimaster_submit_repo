
import { defineStore } from 'pinia';

export const useMainStore = defineStore('main', {
  state: () => ({
    users: [],
    user: null,
  }),
  actions: {
    async fetchUsers() {
      const { $axios } = useNuxtApp();
      try {
        const response = await $axios.get('/users');
        this.users = response.data;
      } catch (error) {
        console.error('Error fetching users:', error);
      }
    },
    async fetchUser(id) {
      const { $axios } = useNuxtApp();
      try {
        const response = await $axios.get(`/users/${id}`);
        this.user = response.data;
      } catch (error) {
        console.error(`Error fetching user with id ${id}:`, error);
      }
    },
  },
});

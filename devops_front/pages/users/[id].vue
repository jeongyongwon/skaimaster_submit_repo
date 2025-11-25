
<template>
  <div>
    <div v-if="mainStore.user">
      <h1>{{ mainStore.user.name }}</h1>
      <p>Email: {{ mainStore.user.email }}</p>
      <p>Phone: {{ mainStore.user.phone }}</p>
      <p>Website: {{ mainStore.user.website }}</p>
    </div>
    <div v-else>
      <p>Loading user...</p>
    </div>
    <NuxtLink to="/users">Back to Users</NuxtLink>
  </div>
</template>

<script setup>
import { useMainStore } from '~/stores/main';
import { useRoute } from 'vue-router';

const mainStore = useMainStore();
const route = useRoute();

// Fetch user on component mount
await mainStore.fetchUser(route.params.id);
</script>

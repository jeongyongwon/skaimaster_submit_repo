
<template>
  <div>
    <h1>Users</h1>
    <ul>
      <li v-for="user in mainStore.users" :key="user.id">
        <NuxtLink :to="`/users/${user.id}`">{{ user.name }}</NuxtLink>
      </li>
    </ul>
  </div>
</template>

<script setup>
import { useMainStore } from '~/stores/main';

const mainStore = useMainStore();

// Fetch users on component mount
await mainStore.fetchUsers();
</script>

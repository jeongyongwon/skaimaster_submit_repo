<template>
  <div class="bg-[#0f172a] text-slate-200 min-h-screen flex flex-col">
    <!-- Header -->
    <header class="bg-[#0f172a] border-b border-slate-800 sticky top-0 z-50">
      <div class="container mx-auto px-4 sm:px-6 lg:px-8">
        <div class="flex items-center justify-between h-16">
          <!-- 왼쪽 섹션: 로고 및 네비게이션 -->
          <div class="flex items-center space-x-8">
            <NuxtLink to="/service/dashboard" class="flex items-center space-x-2">
              <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-sky-400">
                <path d="M12 12h.01"></path>
                <path d="M16 6h.01"></path>
                <path d="M12 6h.01"></path>
                <path d="M16 12h.01"></path>
                <path d="M12 18h.01"></path>
                <path d="M7 12h.01"></path>
                <path d="M7 6h.01"></path>
                <path d="M7 18h.01"></path>
                <path d="M16 18h.01"></path>
              </svg>
              <span class="text-xl font-bold text-slate-50">LogLens</span>
            </NuxtLink>
            <nav class="hidden md:flex items-center space-x-6">
              <!-- <NuxtLink to="/overview" class="text-sm font-medium text-slate-300 hover:text-white transition-colors">Overview</NuxtLink>
              <NuxtLink to="/dashboard" class="text-sm font-medium text-slate-300 hover:text-white transition-colors" active-class="text-white bg-slate-800 px-3 py-1 rounded-md">Services</NuxtLink>
              <NuxtLink to="/alerts" class="text-sm font-medium text-slate-300 hover:text-white transition-colors">Alerts</NuxtLink>
              <NuxtLink to="/playbooks" class="text-sm font-medium text-slate-300 hover:text-white transition-colors">Playbooks</NuxtLink>
              <NuxtLink to="/docs" class="text-sm font-medium text-slate-300 hover:text-white transition-colors">Docs</NuxtLink> -->
            </nav>
          </div>

          <!-- 오른쪽 섹션: 검색 및 아이콘 -->
          <div class="flex items-center space-x-4">
            <div class="relative hidden sm:block">
              <span class="absolute inset-y-0 left-0 flex items-center pl-3">
                <svg class="w-5 h-5 text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <circle cx="11" cy="11" r="8"></circle>
                  <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
                </svg>
              </span>
              <input type="text" placeholder="Search" class="w-48 lg:w-64 bg-slate-800 border border-slate-700 rounded-md py-2 pl-10 pr-4 text-slate-300 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:border-sky-500 transition-all">
            </div>
            <button class="p-2 rounded-full hover:bg-slate-800 transition-colors">
              <svg class="w-6 h-6 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6 6 0 00-5-5.917V5a1 1 0 10-2 0v.083A6 6 0 006 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"></path>
              </svg>
            </button>
            <button class="w-8 h-8 rounded-full bg-emerald-500 flex items-center justify-center text-sm font-bold text-white hover:opacity-90 transition-opacity"></button>
          </div>
        </div>
      </div>
    </header>

    <!-- Page Content Slot -->
    <main class="flex-grow">
      <slot />
    </main>

    <!-- Floating Action Button -->
    <button class="fixed bottom-8 right-8 bg-sky-500 hover:bg-sky-600 text-white w-14 h-14 rounded-full flex items-center justify-center shadow-lg transition-transform hover:scale-110">
      <svg class="w-8 h-8" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <line x1="12" y1="5" x2="12" y2="19"></line>
        <line x1="5" y1="12" x2="19" y2="12"></line>
      </svg>
    </button>
  </div>
</template>

<script setup>
useHead({
  htmlAttrs: {
    lang: 'ko'
  },
  bodyAttrs: {
    class: 'bg-[#0f172a]'
  },
  link: [
    { rel: 'preconnect', href: 'https://fonts.googleapis.com' },
    { rel: 'preconnect', href: 'https://fonts.gstatic.com', crossorigin: '' },
    { href: 'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap', rel: 'stylesheet' }
  ]
});
</script>

<style>
/* 전역 스타일 */
body {
  font-family: 'Inter', sans-serif;
}
/* 다크모드 스크롤바 스타일 */
::-webkit-scrollbar {
  width: 8px;
}
::-webkit-scrollbar-track {
  background: #1e293b;
}
::-webkit-scrollbar-thumb {
  background: #475569;
  border-radius: 4px;
}
::-webkit-scrollbar-thumb:hover {
  background: #64748b;
}
</style>


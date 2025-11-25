<template>
  <div v-if="loading" class="container mx-auto px-4 sm:px-6 lg:px-8 py-8">
    <div class="text-center">
      <p class="text-slate-400">Loading CI/CD logs...</p>
    </div>
  </div>
  <div v-else-if="error" class="container mx-auto px-4 sm:px-6 lg:px-8 py-8">
    <div class="text-center">
      <p class="text-red-400">{{ error }}</p>
    </div>
  </div>
  <div v-else class="container mx-auto px-4 sm:px-6 lg:px-8 py-8">
    <!-- Header -->
    <div class="mb-8 flex justify-between items-start">
      <div>
        <h1 v-if="service" class="text-3xl font-bold text-slate-50">{{ service.service_name }} - CI/CD Logs</h1>
        <p v-if="service" class="mt-1 text-slate-400">An overview of the most recent CI/CD pipeline errors for {{ service.service_name }}.</p>
      </div>
      <button
        @click="refreshLogs"
        :disabled="refreshing"
        class="flex items-center gap-2 px-4 py-2 bg-slate-700 hover:bg-slate-600 disabled:bg-slate-800 disabled:cursor-not-allowed text-slate-200 rounded-lg transition-colors"
        title="새로고침"
      >
        <svg
          class="w-5 h-5"
          :class="{'animate-spin': refreshing}"
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
        >
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
        </svg>
        <span class="hidden sm:inline">{{ refreshing ? '새로고침 중...' : '새로고침' }}</span>
      </button>
    </div>

    <!-- Filters -->
    <div class="mb-6">
      <div class="relative inline-block w-48">
        <select class="w-full bg-slate-800 border border-slate-700 rounded-md py-2 px-3 text-slate-300 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:border-sky-500 appearance-none">
          <option>Severity: All</option>
          <option>Critical</option>
          <option>High</option>
          <option>Medium</option>
          <option>Low</option>
        </select>
        <div class="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2 text-slate-400">
          <svg class="fill-current h-4 w-4" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><path d="M9.293 12.95l.707.707L15.657 8l-1.414-1.414L10 10.828 5.757 6.586 4.343 8z"/></svg>
        </div>
      </div>
    </div>

    <!-- Logs List -->
    <div v-if="logs.length === 0 && !loading" class="text-center py-12">
      <p class="text-slate-400">No CI/CD logs found for this service.</p>
    </div>
    <div v-else class="space-y-4">
      <div v-for="log in logs" :key="log.id" class="bg-[#1e293b] rounded-lg border border-slate-800 transition-all duration-300"
           :class="{'border-red-500/50': log.isOpen && log.severity === 'Critical', 'border-orange-500/50': log.isOpen && log.severity === 'High', 'border-yellow-500/50': log.isOpen && log.severity === 'Medium'}">
        <!-- Log Item Header -->
        <div @click="toggleLog(log.id)" class="p-4 cursor-pointer flex justify-between items-center">
          <div class="flex items-center gap-4">
            <div class="flex-shrink-0">
              <svg v-if="log.severity === 'Critical'" class="w-6 h-6 text-red-500" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>
              <svg v-else class="w-6 h-6 text-orange-400" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.46 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>
            </div>
            <div class="flex flex-col sm:flex-row sm:items-center sm:gap-4">
              <span class="font-medium text-slate-100">
                {{ log.error_title || 'Build Error' }}
              </span>
              <div class="flex items-center gap-2 mt-1 sm:mt-0">
                <!-- Fingerprint 중복 카운트 배지 -->
                <span v-if="log.duplicate_count > 0" class="text-xs bg-blue-500/20 text-blue-300 px-2 py-0.5 rounded-full border border-blue-500/30 flex items-center gap-1">
                  🔐 중복 {{ log.duplicate_count }}회
                </span>
                <!-- 솔루션 재생성 카운트 배지 -->
                <span v-if="log.regeneration_count > 0" class="text-xs bg-purple-500/20 text-purple-300 px-2 py-0.5 rounded-full border border-purple-500/30 flex items-center gap-1">
                  🔄 재생성 {{ log.regeneration_count }}회
                </span>
                <span class="text-sm text-slate-400">{{ log.timestamp }}</span>
              </div>
            </div>
          </div>
          <div class="flex items-center gap-3">
            <span class="text-xs font-semibold px-2.5 py-0.5 rounded-full" :class="severityClass(log.severity)">
              {{ log.severity }}
            </span>
            <!-- Cache Badge: 4 States (Fingerprint disabled) -->
            <!-- State 1: No cache - no badge displayed -->

            <!-- State 2: Fingerprint (exact match, disabled for testing) -->
            <span v-if="log.cache_type === 'fingerprint'" class="text-xs bg-blue-500/20 text-blue-300 px-2.5 py-0.5 rounded-full border border-blue-500/30 whitespace-nowrap">
              🔐 Fingerprint
            </span>

            <!-- State 3: Semantic only (Qdrant hit, Redis expired) -->
            <span v-else-if="log.cache_type === 'semantic'" class="text-xs bg-purple-500/20 text-purple-300 px-2.5 py-0.5 rounded-full border border-purple-500/30 whitespace-nowrap">
              🔮 Semantic Cache
            </span>

            <!-- State 4: Semantic + Redis (fastest, both hit) -->
            <span v-else-if="log.is_from_cache && (log.cache_type === 'semantic+redis' || log.cache_type === 'redis')" class="text-xs bg-emerald-500/20 text-emerald-300 px-2.5 py-0.5 rounded-full border border-emerald-500/30 whitespace-nowrap">
              ⚡ Semantic+Redis
            </span>

            <!-- Fallback: Generic cache -->
            <span v-else-if="log.is_from_cache" class="text-xs bg-slate-500/20 text-slate-300 px-2.5 py-0.5 rounded-full border border-slate-500/30 whitespace-nowrap">
              💾 Cached
            </span>
            <svg class="w-5 h-5 text-slate-400 transition-transform duration-300" :class="{'rotate-180': log.isOpen}" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <polyline points="6 9 12 15 18 9"></polyline>
            </svg>
          </div>
        </div>

        <!-- Log Item Detail (Collapsible) -->
        <div v-if="log.isOpen" class="px-6 pb-6 border-t border-slate-700/50">
          <div v-if="log.log_content" class="py-4">
            <h4 class="font-semibold text-slate-200 mb-2">로그 요약</h4>
            <div class="bg-slate-900/70 rounded-md p-3">
              <pre class="text-sm text-slate-300 whitespace-pre-wrap font-mono">{{ log.showFullLog ? log.log_content : truncatedLog(log.log_content) }}</pre>
            </div>
            <button v-if="log.log_content.length > 500" @click="log.showFullLog = !log.showFullLog" class="mt-2 text-sm text-sky-400 hover:text-sky-300">
              {{ log.showFullLog ? '로그 접기' : '로그 전체보기' }}
            </button>
          </div>

          <div v-if="log.ai_analysis || log.suggested_solution" class="py-4">
            <h4 class="font-semibold text-slate-200 mb-4">AI 분석 및 제안</h4>
            <div class="space-y-4">
              <div v-if="log.ai_analysis" class="flex items-start gap-4">
                <div class="bg-slate-700/50 p-2 rounded-full mt-1">
                  <svg class="w-5 h-5 text-sky-400" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m8 21 4-4 4 4"></path><path d="M12 17V3"></path><path d="M5 3h14"></path></svg>
                </div>
                <div class="flex-1">
                  <p class="text-sm text-slate-300 mb-2">문제 분석:</p>
                  <MarkdownRenderer :content="log.ai_analysis" />
                </div>
              </div>
              <div v-if="log.suggested_solution" class="flex items-start gap-4">
                <div class="bg-slate-700/50 p-2 rounded-full mt-1">
                  <svg class="w-5 h-5 text-sky-400" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="16 18 22 12 16 6"></polyline><polyline points="8 6 2 12 8 18"></polyline></svg>
                </div>
                <div class="flex-1">
                  <p class="text-sm text-slate-300 mb-2">제안된 해결책:</p>
                  <MarkdownRenderer :content="log.suggested_solution" />

                  <!-- Tavily 참고 문서 표시 -->
                  <div v-if="log.tavilyHistory && log.tavilyHistory.history && log.tavilyHistory.history.length > 0" class="mt-4 pt-4 border-t border-slate-700/50">
                    <p class="text-xs text-slate-400 mb-2">
                      해당 솔루션은 Tavily를 통해
                      <span v-for="(url, index) in getUniqueDocUrls(log.tavilyHistory.history[0].referenced_urls)" :key="url">
                        <a :href="url" target="_blank" class="text-sky-400 hover:text-sky-300 underline">{{ getDocName(url) }}</a><span v-if="index < getUniqueDocUrls(log.tavilyHistory.history[0].referenced_urls).length - 1">, </span>
                      </span>
                      를 참고하여 생성되었습니다.
                    </p>
                  </div>
                </div>
              </div>
              <div v-if="log.file_path" class="flex items-start gap-4">
                <div class="bg-slate-700/50 p-2 rounded-full mt-1">
                  <svg class="w-5 h-5 text-sky-400" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline></svg>
                </div>
                <div class="text-sm text-slate-300">
                  <span class="text-slate-400">문제 발생 파일:</span>
                  <code class="ml-2 bg-slate-800 px-2 py-1 rounded">{{ log.file_path }}{{ log.line_number ? `:${log.line_number}` : '' }}</code>
                </div>
              </div>
            </div>
          </div>

          <div v-if="log.source_code_context" class="py-4">
            <h4 class="font-semibold text-slate-200 mb-2">소스 코드 컨텍스트</h4>
            <div class="bg-slate-900/70 rounded-md p-3">
              <pre class="text-sm text-slate-300 whitespace-pre-wrap font-mono">{{ log.source_code_context }}</pre>
            </div>
          </div>

          <!-- Latest GitHub Commit Section -->
          <div v-if="log.github_commit" class="py-4 border-t border-slate-700/50">
            <h4 class="font-semibold text-slate-200 mb-4">최신 GitHub 커밋</h4>
            <div class="bg-slate-900/50 rounded-lg p-4 border border-sky-500/30">
              <div class="flex items-start justify-between gap-4">
                <div class="flex-1 min-w-0">
                  <div class="flex items-center gap-2 mb-2">
                    <a :href="log.github_commit.url" target="_blank" rel="noopener noreferrer"
                       class="text-xs font-mono text-sky-400 hover:text-sky-300 underline">
                      {{ log.github_commit.sha.substring(0, 7) }}
                    </a>
                    <span v-if="log.github_commit.blame_url" class="text-xs bg-amber-500/20 text-amber-300 px-2 py-0.5 rounded-full">
                      에러 라인 최종 수정
                    </span>
                  </div>
                  <p class="text-sm text-slate-300 mb-3">{{ log.github_commit.message }}</p>
                  <div class="flex items-center gap-4 text-xs text-slate-400 flex-wrap">
                    <div class="flex items-center gap-1">
                      <svg class="w-4 h-4" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"></path>
                        <circle cx="12" cy="7" r="4"></circle>
                      </svg>
                      <span>{{ log.github_commit.author }} ({{ log.github_commit.author_email }})</span>
                    </div>
                    <div class="flex items-center gap-1">
                      <svg class="w-4 h-4" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <circle cx="12" cy="12" r="10"></circle>
                        <polyline points="12 6 12 12 16 14"></polyline>
                      </svg>
                      <span>{{ formatTimestamp(log.github_commit.date) }}</span>
                    </div>
                  </div>
                  <div v-if="log.github_commit.blame_url" class="mt-3 pt-3 border-t border-slate-700/30">
                    <a :href="log.github_commit.blame_url" target="_blank" rel="noopener noreferrer"
                       class="text-xs text-sky-400 hover:text-sky-300 flex items-center gap-1">
                      <svg class="w-4 h-4" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path>
                        <polyline points="15 3 21 3 21 9"></polyline>
                        <line x1="10" y1="14" x2="21" y2="3"></line>
                      </svg>
                      GitHub에서 에러 라인 보기
                    </a>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- GitHub Commit History Section -->
          <div v-if="log.github_commit_history && log.github_commit_history.length > 0" class="py-4 border-t border-slate-700/50">
            <h4 class="font-semibold text-slate-200 mb-4">GitHub 커밋 히스토리 (최근 5개)</h4>
            <div class="space-y-3">
              <div v-for="commit in log.github_commit_history" :key="commit.sha"
                   class="bg-slate-900/50 rounded-lg p-3 border border-slate-700/30 hover:border-slate-600/50 transition-colors">
                <div class="flex items-start justify-between gap-4">
                  <div class="flex-1 min-w-0">
                    <div class="flex items-center gap-2 mb-1">
                      <a :href="commit.url" target="_blank" rel="noopener noreferrer"
                         class="text-xs font-mono text-sky-400 hover:text-sky-300 underline">
                        {{ commit.sha.substring(0, 7) }}
                      </a>
                    </div>
                    <p class="text-sm text-slate-300 mb-2">{{ commit.message }}</p>
                    <div class="flex items-center gap-4 text-xs text-slate-400">
                      <div class="flex items-center gap-1">
                        <svg class="w-4 h-4" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                          <path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"></path>
                          <circle cx="12" cy="7" r="4"></circle>
                        </svg>
                        <span>{{ commit.author }}</span>
                      </div>
                      <div class="flex items-center gap-1">
                        <svg class="w-4 h-4" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                          <circle cx="12" cy="12" r="10"></circle>
                          <polyline points="12 6 12 12 16 14"></polyline>
                        </svg>
                        <span>{{ formatTimestamp(commit.date) }}</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div v-if="log.job_name || log.build_number || log.is_from_cache" class="py-4 border-t border-slate-700/50">
            <div class="flex justify-between items-center flex-wrap gap-4">
              <div class="flex gap-6 text-sm flex-wrap">
                <div v-if="log.job_name">
                  <span class="text-slate-400">Job:</span>
                  <span class="ml-2 text-slate-300">{{ log.job_name }}</span>
                </div>
                <div v-if="log.build_number">
                  <span class="text-slate-400">Build:</span>
                  <span class="ml-2 text-slate-300">#{{ log.build_number }}</span>
                </div>
                <!-- Cache Type Badge -->
                <div v-if="log.cache_type === 'fingerprint'" class="flex items-center gap-2">
                  <span class="text-xs bg-blue-500/20 text-blue-300 px-2 py-1 rounded-full border border-blue-500/30">
                    🔐 Fingerprint Cache
                  </span>
                </div>
                <div v-else-if="log.cache_type === 'semantic'" class="flex items-center gap-2">
                  <span class="text-xs bg-purple-500/20 text-purple-300 px-2 py-1 rounded-full border border-purple-500/30">
                    🔮 Semantic Cache
                  </span>
                  <span v-if="log.similarity_threshold" class="text-slate-400">
                    {{ (log.similarity_threshold * 100).toFixed(1) }}%
                  </span>
                </div>
                <div v-else-if="log.is_from_cache && (log.cache_type === 'semantic+redis' || log.cache_type === 'redis')" class="flex items-center gap-2">
                  <span class="text-xs bg-emerald-500/20 text-emerald-300 px-2 py-1 rounded-full border border-emerald-500/30">
                    ⚡ Semantic+Redis
                  </span>
                  <span v-if="log.similarity_threshold" class="text-slate-400">
                    {{ (log.similarity_threshold * 100).toFixed(1) }}%
                  </span>
                </div>
                <div v-else-if="log.is_from_cache">
                  <span class="text-xs bg-slate-500/20 text-slate-300 px-2 py-1 rounded-full border border-slate-500/30">
                    💾 Cached
                  </span>
                </div>
                <div v-if="log.similar_case_log_id">
                  <span class="text-slate-400">Similar to:</span>
                  <a :href="`#log-${log.similar_case_log_id}`" class="ml-2 text-sky-400 hover:text-sky-300 underline">
                    #{{ log.similar_case_log_id }}
                  </a>
                </div>
              </div>

              <!-- Regenerate Solution Button -->
              <button
                @click="regenerateSolution(log.id)"
                :disabled="log.regenerating"
                class="flex items-center gap-2 px-4 py-2 bg-sky-600 hover:bg-sky-700 disabled:bg-slate-600 disabled:cursor-not-allowed text-white text-sm font-medium rounded-lg transition-colors duration-200">
                <svg v-if="!log.regenerating" class="w-4 h-4" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <polyline points="23 4 23 10 17 10"></polyline>
                  <path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"></path>
                </svg>
                <svg v-else class="w-4 h-4 animate-spin" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                  <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                  <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                </svg>
                <span>{{ log.regenerating ? '재생성 중...' : '솔루션 재생성' }}</span>
              </button>
            </div>
          </div>

          <!-- Feedback Section -->
          <SolutionFeedback
            v-if="log.ai_analysis"
            :log-id="log.id"
            log-type="cicd"
            @feedback-submitted="handleFeedbackSubmitted"
          />
        </div>
      </div>
    </div>

    <!-- Infinite Scroll Loading Indicator -->
    <div v-if="loadingMore" class="text-center py-8">
      <div class="inline-flex items-center gap-2 text-slate-400">
        <svg class="animate-spin h-5 w-5" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
          <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
          <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
        </svg>
        <span>Loading more logs...</span>
      </div>
    </div>

    <!-- End of Logs Message -->
    <div v-if="!loading && !hasMore && logs.length > 0" class="text-center py-8">
      <p class="text-slate-500 text-sm">모든 로그를 불러왔습니다</p>
    </div>

    <!-- RegenerationModal 추가 -->
    <RegenerationModal
      :is-open="showRegenerationModal"
      :log-id="currentRegeneratingLogId"
      log-type="cicd"
      @close="closeRegenerationModal"
      @regenerate="handleRegenerate"
    />
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue';
import { useRoute } from 'vue-router';

const route = useRoute();
const serviceId = parseInt(route.params.id, 10);

const service = ref(null);
const logs = ref([]);
const loading = ref(true);
const loadingMore = ref(false);
const error = ref(null);
const hasMore = ref(true);
const currentPage = ref(0);
const pageSize = 10;
const refreshing = ref(false);

// RegenerationModal 관련 상태
const showRegenerationModal = ref(false);
const currentRegeneratingLogId = ref(null);

const { $axios } = useNuxtApp();

// 초기 로딩: 기본 정보만 로드 (GitHub 정보는 lazy load)
const fetchServiceAndLogs = async (reset = true) => {
  try {
    if (reset) {
      loading.value = true;
      currentPage.value = 0;
      logs.value = [];
    } else {
      loadingMore.value = true;
    }

    // Fetch service details (첫 로딩 시에만)
    if (reset) {
      const serviceResponse = await $axios.get(`/service/${serviceId}`);
      service.value = serviceResponse.data.service;
    }

    // Fetch CI/CD logs (기본 정보만, GitHub 정보 제외)
    const offset = currentPage.value * pageSize;
    const logsResponse = await $axios.get(`/service/cicd/${serviceId}`, {
      params: { limit: pageSize, offset }
    });

    const newLogs = logsResponse.data.map((log) => ({
      ...log,
      isOpen: false,
      severity: determineSeverity(log.error_title),
      timestamp: formatTimestamp(log.created_at),
      regenerating: false,
      detailsLoaded: false, // 상세 정보 로드 여부 플래그
      loadingDetails: false, // 상세 정보 로딩 중 플래그
      showFullLog: false,
      tavilyHistory: null  // Tavily 검색 히스토리
    }));

    if (reset) {
      logs.value = newLogs;
      // 첫 번째 로그 자동 펼치기
      if (logs.value.length > 0) {
        await toggleLog(logs.value[0].id);
      }
    } else {
      logs.value = [...logs.value, ...newLogs];
    }

    // 더 이상 로드할 로그가 없는지 확인
    hasMore.value = newLogs.length === pageSize;
    currentPage.value++;

  } catch (err) {
    console.error('Failed to fetch service CI/CD logs:', err);
    error.value = 'Failed to load CI/CD logs';
  } finally {
    loading.value = false;
    loadingMore.value = false;
  }
};

const truncatedLog = (content) => {
  const limit = 500; // characters
  if (content.length > limit) {
    return content.substring(0, limit) + '...';
  }
  return content;
};

// Determine severity based on error title or other criteria
const determineSeverity = (errorTitle) => {
  if (!errorTitle) return 'Medium';
  const title = errorTitle.toLowerCase();
  if (title.includes('critical') || title.includes('failed') || title.includes('error')) {
    return 'Critical';
  } else if (title.includes('warning') || title.includes('timeout')) {
    return 'High';
  }
  return 'Medium';
};

// Format timestamp
const formatTimestamp = (timestamp) => {
  if (!timestamp) return '';
  const date = new Date(timestamp);
  return date.toLocaleString('ko-KR', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  });
};

// 로그 항목을 열고 닫는 함수 (Lazy loading 포함)
const toggleLog = async (id) => {
  const log = logs.value.find(l => l.id === id);
  if (!log) return;

  // 이미 열려있으면 닫기
  if (log.isOpen) {
    log.isOpen = false;
    return;
  }

  // 열기: 상세 정보가 로드되지 않았으면 로드
  if (!log.detailsLoaded && !log.loadingDetails) {
    log.loadingDetails = true;
    try {
      const detailResponse = await $axios.get(`/cicd_logs/${log.id}`);
      // 상세 정보를 로그 객체에 병합
      Object.assign(log, detailResponse.data, {
        detailsLoaded: true,
        loadingDetails: false
      });
    } catch (err) {
      console.error(`Failed to fetch details for log ${log.id}:`, err);
      log.loadingDetails = false;
    }
  }

  // Tavily 검색 히스토리 가져오기
  if (!log.tavilyHistory) {
    try {
      const tavilyResponse = await $axios.get(`http://localhost:8000/cicd_logs/${log.id}/tavily_history`);
      log.tavilyHistory = tavilyResponse.data;
    } catch (err) {
      console.error(`Failed to fetch Tavily history for log ${log.id}:`, err);
    }
  }

  log.isOpen = true;
};

// 심각도에 따라 다른 스타일을 적용하는 함수
const severityClass = (severity) => {
  switch (severity) {
    case 'Critical':
      return 'bg-red-500/10 text-red-400 border border-red-500/20';
    case 'High':
      return 'bg-orange-500/10 text-orange-400 border border-orange-500/20';
    case 'Medium':
      return 'bg-yellow-500/10 text-yellow-400 border border-yellow-500/20';
    default:
      return 'bg-slate-500/10 text-slate-400';
  }
};

// 솔루션 재생성 함수 - 모달 열기
const regenerateSolution = (logId) => {
  currentRegeneratingLogId.value = logId;
  showRegenerationModal.value = true;
};

// 실제 재생성 핸들러
const handleRegenerate = async (payload) => {
  const log = logs.value.find(l => l.id === currentRegeneratingLogId.value);
  if (!log) return;

  try {
    log.regenerating = true;
    showRegenerationModal.value = false;

    // API 호출 - payload에 공식 문서 정보 포함
    const response = await $axios.post(
      `http://localhost:8000/cicd_logs/${currentRegeneratingLogId.value}/regenerate_solution`,
      payload
    );

    if (response.data && response.data.solution) {
      const updatedSolution = response.data.solution;

      // Update the log with new solution
      Object.assign(log, {
        ...updatedSolution,
        isOpen: true,
        severity: determineSeverity(updatedSolution.error_title),
        timestamp: formatTimestamp(updatedSolution.created_at),
        regenerating: false
      });

      // Tavily 히스토리 다시 로드 (재생성 시 Tavily 사용했을 경우)
      if (payload.use_tavily) {
        try {
          const tavilyResponse = await $axios.get(`http://localhost:8000/cicd_logs/${log.id}/tavily_history`);
          log.tavilyHistory = tavilyResponse.data;
        } catch (err) {
          console.error('Failed to refresh Tavily history:', err);
        }
      }

      // Show success message
      alert('솔루션이 재생성되었습니다!');
    }
  } catch (err) {
    console.error('Failed to regenerate solution:', err);
    const errorDetail = err.response?.data?.detail || '솔루션 재생성에 실패했습니다.';
    alert(`솔루션 재생성 실패\n\n${errorDetail}\n\n관리자에게 문의해주세요.`);
  } finally {
    log.regenerating = false;
  }
};

const closeRegenerationModal = () => {
  showRegenerationModal.value = false;
  currentRegeneratingLogId.value = null;
};

// 피드백 제출 핸들러
const handleFeedbackSubmitted = (payload) => {
  console.log('✅ Feedback submitted for log:', payload.logId, payload.feedbackType);

  // 부정적 피드백의 경우 재생성 제안 (선택사항)
  if (payload.feedbackType === 'not_helpful' || payload.feedbackType === 'incorrect') {
    const shouldRegenerate = confirm('솔루션을 다시 생성하시겠습니까?');
    if (shouldRegenerate) {
      regenerateSolution(payload.logId);
    }
  }
};

// 무한 스크롤: 페이지 하단에 도달하면 다음 페이지 로드
const handleScroll = () => {
  const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
  const scrollHeight = document.documentElement.scrollHeight;
  const clientHeight = document.documentElement.clientHeight;

  // 스크롤이 바닥에서 200px 이내에 도달하면 다음 페이지 로드
  if (scrollTop + clientHeight >= scrollHeight - 200) {
    loadMoreLogs();
  }
};

// 더 많은 로그 로드
const loadMoreLogs = () => {
  if (!loadingMore.value && hasMore.value) {
    fetchServiceAndLogs(false);
  }
};

// Tavily 참조 URL에서 문서 이름 추출
const getDocName = (url) => {
  if (url.includes('docs.python.org')) return 'Python 공식 문서';
  if (url.includes('fastapi.tiangolo.com')) return 'FastAPI 공식 문서';
  if (url.includes('docs.oracle.com') || url.includes('java')) return 'Java 공식 문서';
  if (url.includes('spring.io')) return 'Spring 공식 문서';
  if (url.includes('nodejs.org')) return 'Node.js 공식 문서';
  if (url.includes('vuejs.org')) return 'Vue.js 공식 문서';
  if (url.includes('react.dev') || url.includes('reactjs.org')) return 'React 공식 문서';
  if (url.includes('golang.org') || url.includes('go.dev')) return 'Go 공식 문서';
  if (url.includes('kubernetes.io')) return 'Kubernetes 공식 문서';
  if (url.includes('docker.com')) return 'Docker 공식 문서';
  return '공식 문서';
};

// 중복 제거된 문서 URL 목록 추출
const getUniqueDocUrls = (urls) => {
  if (!urls || urls.length === 0) return [];
  const uniqueDomains = new Set();
  const uniqueUrls = [];
  urls.forEach(url => {
    const docName = getDocName(url);
    if (!uniqueDomains.has(docName)) {
      uniqueDomains.add(docName);
      uniqueUrls.push(url);
    }
  });
  return uniqueUrls;
};

// 새로고침 함수
const refreshLogs = async () => {
  try {
    refreshing.value = true;
    await fetchServiceAndLogs(true); // reset = true로 전체 다시 로드
  } catch (err) {
    console.error('Failed to refresh logs:', err);
    alert('로그 새로고침에 실패했습니다.');
  } finally {
    refreshing.value = false;
  }
};

onMounted(() => {
  fetchServiceAndLogs();
  window.addEventListener('scroll', handleScroll);
});

onUnmounted(() => {
  window.removeEventListener('scroll', handleScroll);
});

useHead(() => ({
  title: service.value ? `${service.value.service_name} - CI/CD Logs | LogLens` : 'CI/CD Logs | LogLens',
}));
</script>

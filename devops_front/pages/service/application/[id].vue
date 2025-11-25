<template>
  <div v-if="loading" class="container mx-auto px-4 sm:px-6 lg:px-8 py-8">
    <div class="text-center">
      <p class="text-slate-400">Loading application logs...</p>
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
        <h1 v-if="service" class="text-3xl font-bold text-slate-50">{{ service.service_name }} - Application Logs</h1>
        <p v-if="service" class="mt-1 text-slate-400">Real-time error monitoring and AI-powered troubleshooting for {{ service.service_name }}.</p>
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
    <div class="mb-6 flex gap-4">
      <div class="relative inline-block w-48">
        <select v-model="selectedLevel" class="w-full bg-slate-800 border border-slate-700 rounded-md py-2 px-3 text-slate-300 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:border-sky-500 appearance-none">
          <option value="">Level: All</option>
          <option value="ERROR">ERROR</option>
          <option value="WARN">WARN</option>
          <option value="WARNING">WARNING</option>
        </select>
        <div class="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2 text-slate-400">
          <svg class="fill-current h-4 w-4" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><path d="M9.293 12.95l.707.707L15.657 8l-1.414-1.414L10 10.828 5.757 6.586 4.343 8z"/></svg>
        </div>
      </div>

      <div class="relative inline-block w-48">
        <select v-model="selectedCacheFilter" class="w-full bg-slate-800 border border-slate-700 rounded-md py-2 px-3 text-slate-300 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:border-sky-500 appearance-none">
          <option value="">Cache: All</option>
          <option value="cached">Cached Solutions</option>
          <option value="new">New Analysis</option>
        </select>
        <div class="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2 text-slate-400">
          <svg class="fill-current h-4 w-4" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><path d="M9.293 12.95l.707.707L15.657 8l-1.414-1.414L10 10.828 5.757 6.586 4.343 8z"/></svg>
        </div>
      </div>
    </div>

    <!-- Logs List -->
    <div v-if="filteredLogs.length === 0" class="text-center py-12">
      <p class="text-slate-400">No application logs found for this service.</p>
    </div>
    <div v-else class="space-y-4">
      <div v-for="log in filteredLogs" :key="log.id" class="bg-[#1e293b] rounded-lg border border-slate-800 transition-all duration-300"
           :class="{'border-red-500/50': log.isOpen && log.log_level === 'ERROR', 'border-orange-500/50': log.isOpen && (log.log_level === 'WARN' || log.log_level === 'WARNING')}">
        <!-- Log Item Header -->
        <div @click="toggleLog(log.id)" class="p-4 cursor-pointer flex justify-between items-center">
          <div class="flex items-center gap-4">
            <div class="flex-shrink-0">
              <svg v-if="log.log_level === 'ERROR'" class="w-6 h-6 text-red-500" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>
              <svg v-else class="w-6 h-6 text-orange-400" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.46 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>
            </div>
            <div class="flex flex-col sm:flex-row sm:items-center sm:gap-4">
              <span class="font-medium text-slate-100">
                {{ log.error_title || 'Application Error' }}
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
                <span class="text-sm text-slate-400">{{ formatTimestamp(log.created_at) }}</span>
              </div>
            </div>
          </div>
          <div class="flex items-center gap-3">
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
            <span class="text-xs font-semibold px-2.5 py-0.5 rounded-full" :class="levelClass(log.log_level)">
              {{ log.log_level }}
            </span>
            <svg class="w-5 h-5 text-slate-400 transition-transform duration-300" :class="{'rotate-180': log.isOpen}" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <polyline points="6 9 12 15 18 9"></polyline>
            </svg>
          </div>
        </div>

        <!-- Log Item Detail (Collapsible) -->
        <div v-if="log.isOpen" class="px-6 pb-6 border-t border-slate-700/50">
          <div v-if="log.log_content" class="py-4">
            <h4 class="font-semibold text-slate-200 mb-2">로그 내용</h4>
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

          <!-- Source Code & Git Info (Enhanced Context) -->
          <div v-if="parseContext(log).hasEnhanced" class="py-4">
            <!-- Source Code Lines -->
            <div v-if="parseContext(log).sourceLines" class="mb-6">
              <h4 class="font-semibold text-slate-200 mb-3">에러 발생 코드</h4>
              <div class="bg-slate-900/70 rounded-md p-3 overflow-x-auto">
                <div class="font-mono text-sm">
                  <div v-for="line in parseContext(log).sourceLines" :key="line.line_num"
                       class="flex hover:bg-slate-800/50"
                       :class="{'bg-red-900/20 border-l-4 border-red-500': line.is_error_line}">
                    <span class="text-slate-500 select-none pr-4 text-right w-16 flex-shrink-0">{{ line.line_num }}</span>
                    <pre class="text-slate-300 flex-1"><code>{{ line.content }}</code></pre>
                  </div>
                </div>
              </div>
            </div>

            <!-- Git Blame Info -->
            <div v-if="parseContext(log).gitBlame" class="mb-4">
              <h4 class="font-semibold text-slate-200 mb-3">Git Blame 정보</h4>
              <div class="bg-slate-900/70 rounded-md p-4">
                <div class="grid grid-cols-2 gap-4 text-sm">
                  <div>
                    <span class="text-slate-400">마지막 수정:</span>
                    <span class="ml-2 text-slate-300">{{ parseContext(log).gitBlame.author }}</span>
                  </div>
                  <div>
                    <span class="text-slate-400">커밋:</span>
                    <code class="ml-2 bg-slate-800 px-2 py-1 rounded text-sky-400">{{ parseContext(log).gitBlame.commit_hash }}</code>
                  </div>
                  <div>
                    <span class="text-slate-400">날짜:</span>
                    <span class="ml-2 text-slate-300">{{ parseContext(log).gitBlame.date }}</span>
                  </div>
                  <div v-if="parseContext(log).gitBlame.message" class="col-span-2">
                    <span class="text-slate-400">메시지:</span>
                    <span class="ml-2 text-slate-300">{{ parseContext(log).gitBlame.message }}</span>
                  </div>
                </div>
              </div>
            </div>

            <!-- Recent Commits -->
            <div v-if="parseContext(log).recentCommits && parseContext(log).recentCommits.length > 0" class="mb-4">
              <h4 class="font-semibold text-slate-200 mb-3">최근 커밋 이력</h4>
              <div class="space-y-2">
                <div v-for="commit in parseContext(log).recentCommits" :key="commit.hash"
                     class="bg-slate-900/70 rounded-md p-3 flex items-start gap-3">
                  <code class="bg-slate-800 px-2 py-1 rounded text-sky-400 text-sm font-mono">{{ commit.hash }}</code>
                  <div class="flex-1">
                    <p class="text-sm text-slate-300">{{ commit.message }}</p>
                    <p class="text-xs text-slate-500 mt-1">{{ commit.author }} - {{ commit.date }}</p>
                  </div>
                </div>
              </div>
            </div>

            <!-- Current Branch -->
            <div v-if="parseContext(log).currentBranch" class="mb-4">
              <span class="text-sm text-slate-400">현재 브랜치:</span>
              <code class="ml-2 bg-slate-800 px-2 py-1 rounded text-green-400">{{ parseContext(log).currentBranch }}</code>
            </div>

            <!-- Stack Trace (if available) -->
            <div v-if="parseContext(log).stackTrace" class="mt-4">
              <h4 class="font-semibold text-slate-200 mb-2">스택 트레이스</h4>
              <div class="bg-slate-900/70 rounded-md p-3 max-h-96 overflow-y-auto">
                <pre class="text-sm text-slate-300 whitespace-pre-wrap font-mono">{{ parseContext(log).stackTrace }}</pre>
              </div>
            </div>
          </div>

          <!-- Fallback: Old Format (Plain Stack Trace) -->
          <div v-else-if="log.source_code_context" class="py-4">
            <h4 class="font-semibold text-slate-200 mb-2">스택 트레이스</h4>
            <div class="bg-slate-900/70 rounded-md p-3 max-h-96 overflow-y-auto">
              <pre class="text-sm text-slate-300 whitespace-pre-wrap font-mono">{{ log.source_code_context }}</pre>
            </div>
          </div>

          <div v-if="log.is_from_cache || log.similar_case_log_id || log.ai_analysis" class="py-4 border-t border-slate-700/50">
            <div class="flex justify-between items-center">
              <div class="flex gap-6 text-sm flex-wrap">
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
              <button
                v-if="log.ai_analysis"
                @click="regenerateSolution(log.id)"
                :disabled="log.regenerating"
                class="flex items-center gap-2 px-3 py-1.5 text-sm font-medium rounded-md transition-colors"
                :class="log.regenerating
                  ? 'bg-slate-700 text-slate-500 cursor-not-allowed'
                  : 'bg-sky-600 hover:bg-sky-700 text-white'"
              >
                <svg v-if="log.regenerating" class="animate-spin h-4 w-4" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                  <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                  <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                </svg>
                <svg v-else class="w-4 h-4" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M21.5 2v6h-6M2.5 22v-6h6M2 11.5a10 10 0 0 1 18.8-4.3M22 12.5a10 10 0 0 1-18.8 4.2"/>
                </svg>
                {{ log.regenerating ? '재생성 중...' : '솔루션 재생성' }}
              </button>
            </div>
          </div>

          <!-- Feedback Section -->
          <SolutionFeedback
            v-if="log.ai_analysis"
            :log-id="log.id"
            log-type="application"
            @feedback-submitted="handleFeedbackSubmitted"
          />
        </div>
      </div>
    </div>

    <!-- RegenerationModal 추가 -->
    <RegenerationModal
      :is-open="showRegenerationModal"
      :log-id="currentRegeneratingLogId"
      log-type="application"
      @close="closeRegenerationModal"
      @regenerate="handleRegenerate"
    />
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue';
import { useRoute } from 'vue-router';

const route = useRoute();
const serviceId = parseInt(route.params.id, 10);

const service = ref(null);
const logs = ref([]);
const loading = ref(true);
const error = ref(null);
const selectedLevel = ref('');
const selectedCacheFilter = ref('');
const refreshing = ref(false);

// RegenerationModal 관련 상태
const showRegenerationModal = ref(false);
const currentRegeneratingLogId = ref(null);

const { $axios } = useNuxtApp();

const fetchServiceAndLogs = async () => {
  try {
    loading.value = true;

    // Fetch service details
    const serviceResponse = await $axios.get(`/service/${serviceId}`);
    service.value = serviceResponse.data.service;

    // Fetch application logs
    const logsResponse = await $axios.get(`/service/application/${serviceId}`, {
      params: { limit: 50 }
    });

    logs.value = logsResponse.data.map((log) => {
      return {
        ...log,
        isOpen: false,
        regenerating: false,
        showFullLog: false,
        tavilyHistory: null
      };
    });

    // Open the first log by default
    if (logs.value.length > 0) {
      logs.value[0].isOpen = true;
    }
  } catch (err) {
    console.error('Failed to fetch service application logs:', err);
    error.value = 'Failed to load application logs';
  } finally {
    loading.value = false;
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
      `http://localhost:8000/application_logs/${currentRegeneratingLogId.value}/regenerate_solution`,
      payload
    );

    if (response.data && response.data.solution) {
      // Update the log with the new solution
      Object.assign(log, response.data.solution);
      log.isOpen = true; // Keep it open to show the new solution

      // Tavily 히스토리 다시 로드 (재생성 시 Tavily 사용했을 경우)
      if (payload.use_tavily) {
        try {
          const tavilyResponse = await $axios.get(`http://localhost:8000/application_logs/${log.id}/tavily_history`);
          log.tavilyHistory = tavilyResponse.data;
        } catch (err) {
          console.error('Failed to refresh Tavily history:', err);
        }
      }

      alert('솔루션이 재생성되었습니다!');
    }
  } catch (err) {
    console.error('Failed to regenerate solution:', err);
    alert('솔루션 재생성에 실패했습니다. 다시 시도해주세요.');
  } finally {
    log.regenerating = false;
  }
};

const closeRegenerationModal = () => {
  showRegenerationModal.value = false;
  currentRegeneratingLogId.value = null;
};

// Computed filtered logs
const filteredLogs = computed(() => {
  let filtered = logs.value;

  // Filter by level
  if (selectedLevel.value) {
    filtered = filtered.filter(log => log.log_level === selectedLevel.value);
  }

  // Filter by cache status
  if (selectedCacheFilter.value === 'cached') {
    filtered = filtered.filter(log => log.is_from_cache === true);
  } else if (selectedCacheFilter.value === 'new') {
    filtered = filtered.filter(log => log.is_from_cache === false);
  }

  return filtered;
});

const truncatedLog = (content) => {
  const limit = 500; // characters
  if (content.length > limit) {
    return content.substring(0, limit) + '...';
  }
  return content;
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

// Toggle log open/close
const toggleLog = async (id) => {
  const log = logs.value.find(l => l.id === id);
  if (log) {
    log.isOpen = !log.isOpen;

    // 로그가 열릴 때 Tavily 이력 가져오기 (아직 가져오지 않았다면)
    if (log.isOpen && !log.tavilyHistory) {
      try {
        const response = await $axios.get(`http://localhost:8000/application_logs/${id}/tavily_history`);
        log.tavilyHistory = response.data;
      } catch (err) {
        console.error('Failed to fetch Tavily history:', err);
        // 에러가 나도 로그는 계속 표시되도록 함
      }
    }
  }
};

// Parse source_code_context (enhanced JSON or plain text)
const parseContext = (log) => {
  if (!log.source_code_context) {
    return { hasEnhanced: false };
  }

  try {
    // Try to parse as JSON
    const context = JSON.parse(log.source_code_context);

    return {
      hasEnhanced: !!(context.source_lines || context.git_blame),
      sourceLines: context.source_lines || null,
      gitBlame: context.git_blame || null,
      recentCommits: context.recent_commits || [],
      currentBranch: context.current_branch || null,
      stackTrace: context.stack_trace || null
    };
  } catch (e) {
    // Not JSON, return as plain stack trace
    return {
      hasEnhanced: false
    };
  }
};

// Tavily 참고 문서 관련 헬퍼 함수
const getDocName = (url) => {
  if (url.includes('docs.python.org')) return 'Python 공식 문서';
  if (url.includes('fastapi.tiangolo.com')) return 'FastAPI 공식 문서';
  if (url.includes('docs.oracle.com') || url.includes('java')) return 'Java 공식 문서';
  if (url.includes('spring.io')) return 'Spring 공식 문서';
  return '공식 문서';
};

const getUniqueDocUrls = (urls) => {
  if (!urls || urls.length === 0) return [];
  // URL 목록에서 고유한 도메인만 추출 (같은 문서의 여러 페이지를 하나로 표시)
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

// Log level styling
const levelClass = (level) => {
  switch (level) {
    case 'ERROR':
      return 'bg-red-500/10 text-red-400 border border-red-500/20';
    case 'WARN':
    case 'WARNING':
      return 'bg-orange-500/10 text-orange-400 border border-orange-500/20';
    default:
      return 'bg-slate-500/10 text-slate-400';
  }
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

// 새로고침 함수
const refreshLogs = async () => {
  try {
    refreshing.value = true;
    await fetchServiceAndLogs();
  } catch (err) {
    console.error('Failed to refresh logs:', err);
    alert('로그 새로고침에 실패했습니다.');
  } finally {
    refreshing.value = false;
  }
};

onMounted(() => {
  fetchServiceAndLogs();
});

useHead(() => ({
  title: service.value ? `${service.value.service_name} - Application Logs | LogLens` : 'Application Logs | LogLens',
}));
</script>

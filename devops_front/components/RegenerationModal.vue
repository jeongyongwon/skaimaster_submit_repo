<template>
  <div v-if="isOpen" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="close">
    <div class="bg-slate-800 rounded-lg shadow-xl max-w-4xl w-full mx-4 max-h-[90vh] overflow-y-auto">
      <!-- Header -->
      <div class="px-6 py-4 border-b border-slate-700 flex justify-between items-center">
        <h3 class="text-xl font-semibold text-slate-100">솔루션 재생성 옵션</h3>
        <button @click="close" class="text-slate-400 hover:text-slate-300">
          <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/>
          </svg>
        </button>
      </div>

      <!-- Body -->
      <div class="px-6 py-4 space-y-6">
        <!-- 공식 문서 참조 옵션 -->
        <div class="flex items-start gap-3">
          <input
            v-model="useTavily"
            type="checkbox"
            id="use-tavily"
            class="mt-1 w-4 h-4 text-sky-600 bg-slate-700 border-slate-600 rounded focus:ring-sky-500"
          />
          <div class="flex-1">
            <label for="use-tavily" class="text-slate-200 font-medium cursor-pointer">
              공식 문서 참조하여 재생성
            </label>
            <p class="text-sm text-slate-400 mt-1">
              Tavily AI를 사용하여 선택한 공식 문서에서 최신 정보를 검색하고 솔루션을 생성합니다.
            </p>
          </div>
        </div>

        <!-- 공식 문서 선택 (useTavily가 true일 때만 표시) -->
        <div v-if="useTavily" class="space-y-4 pl-7 border-l-2 border-sky-500/30">
          <h4 class="text-slate-300 font-medium">공식 문서 선택</h4>

          <!-- 로딩 상태 -->
          <div v-if="loadingDocs" class="text-center py-4">
            <div class="inline-flex items-center gap-2 text-slate-400">
              <svg class="animate-spin h-5 w-5" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
              </svg>
              <span>공식 문서 목록 로딩 중...</span>
            </div>
          </div>

          <!-- 문서 선택 카드들 -->
          <div v-else class="space-y-3">
            <div
              v-for="doc in documentationSources"
              :key="doc.tech_name"
              class="bg-slate-900/50 rounded-lg p-4 border border-slate-700 hover:border-slate-600 transition-colors"
            >
              <!-- 문서 선택 체크박스 -->
              <div class="flex items-start gap-3">
                <input
                  v-model="selectedDocs"
                  :value="doc.tech_name"
                  type="checkbox"
                  :id="`doc-${doc.tech_name}`"
                  class="mt-1 w-4 h-4 text-sky-600 bg-slate-700 border-slate-600 rounded focus:ring-sky-500"
                />
                <div class="flex-1">
                  <label :for="`doc-${doc.tech_name}`" class="text-slate-200 font-medium cursor-pointer">
                    {{ doc.display_name }}
                  </label>
                  <p class="text-xs text-slate-400 mt-1">{{ doc.description }}</p>

                  <!-- 버전 선택 (문서가 선택되었을 때만 표시) -->
                  <div v-if="selectedDocs.includes(doc.tech_name)" class="mt-3">
                    <label class="text-sm text-slate-300 mb-2 block">버전 선택:</label>
                    <div class="flex flex-wrap gap-2">
                      <button
                        v-for="version in getVersionsForDoc(doc.tech_name)"
                        :key="version.id"
                        @click="toggleVersion(doc.tech_name, version)"
                        :class="[
                          'px-3 py-1.5 text-sm rounded-md transition-colors border',
                          isVersionSelected(doc.tech_name, version.version_number)
                            ? 'bg-sky-600 border-sky-500 text-white'
                            : 'bg-slate-800 border-slate-600 text-slate-300 hover:border-slate-500'
                        ]"
                      >
                        {{ version.version_label }}
                        <span v-if="version.is_lts" class="ml-1 text-xs">⭐</span>
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- 선택 요약 -->
          <div v-if="selectedDocs.length > 0" class="bg-sky-500/10 border border-sky-500/30 rounded-lg p-4">
            <h5 class="text-sky-300 text-sm font-medium mb-2">선택된 공식 문서:</h5>
            <div class="space-y-1">
              <div v-for="doc in selectedDocs" :key="doc" class="text-sm text-slate-300">
                • {{ getDocDisplayName(doc) }}
                <span v-if="selectedVersions[doc] && selectedVersions[doc].length > 0" class="text-slate-400">
                  (버전: {{ selectedVersions[doc].join(', ') }})
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Footer -->
      <div class="px-6 py-4 border-t border-slate-700 flex justify-end gap-3">
        <button
          @click="close"
          class="px-4 py-2 bg-slate-700 hover:bg-slate-600 text-slate-200 rounded-lg transition-colors"
        >
          취소
        </button>
        <button
          @click="regenerate"
          :disabled="loading || (useTavily && selectedDocs.length === 0)"
          class="px-4 py-2 bg-sky-600 hover:bg-sky-700 disabled:bg-slate-600 disabled:cursor-not-allowed text-white rounded-lg transition-colors flex items-center gap-2"
        >
          <svg v-if="loading" class="animate-spin h-4 w-4" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
          </svg>
          <span>{{ loading ? '재생성 중...' : '재생성 시작' }}</span>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue';

const props = defineProps({
  isOpen: Boolean,
  logId: Number,
  logType: String
});

const emit = defineEmits(['close', 'regenerate']);

const { $axios } = useNuxtApp();

// State
const useTavily = ref(false);
const selectedDocs = ref([]);
const selectedVersions = ref({});
const documentationSources = ref([]);
const documentationVersions = ref([]);
const loading = ref(false);
const loadingDocs = ref(false);

// 공식 문서 목록 로드
const loadDocumentation = async () => {
  try {
    loadingDocs.value = true;

    const [sourcesRes, versionsRes] = await Promise.all([
      $axios.get('http://localhost:8000/api/documentation/sources'),
      $axios.get('http://localhost:8000/api/documentation/versions')
    ]);

    documentationSources.value = sourcesRes.data;
    documentationVersions.value = versionsRes.data;
  } catch (error) {
    console.error('Failed to load documentation:', error);
    alert('공식 문서 목록을 불러오는데 실패했습니다.');
  } finally {
    loadingDocs.value = false;
  }
};

// 특정 문서의 버전 목록 가져오기
const getVersionsForDoc = (techName) => {
  const source = documentationSources.value.find(d => d.tech_name === techName);
  if (!source) return [];

  return documentationVersions.value
    .filter(v => v.documentation_source_id === source.id)
    .sort((a, b) => b.version_order - a.version_order); // 최신 버전 우선
};

// 버전 선택/해제
const toggleVersion = (docName, version) => {
  if (!selectedVersions.value[docName]) {
    selectedVersions.value[docName] = [];
  }

  const index = selectedVersions.value[docName].indexOf(version.version_number);
  if (index > -1) {
    selectedVersions.value[docName].splice(index, 1);
  } else {
    selectedVersions.value[docName].push(version.version_number);
  }
};

// 버전이 선택되었는지 확인
const isVersionSelected = (docName, versionNumber) => {
  return selectedVersions.value[docName]?.includes(versionNumber) || false;
};

// 문서 표시 이름 가져오기
const getDocDisplayName = (techName) => {
  return documentationSources.value.find(d => d.tech_name === techName)?.display_name || techName;
};

// 문서 선택이 해제되면 해당 버전도 초기화
watch(selectedDocs, (newDocs, oldDocs) => {
  const removed = oldDocs.filter(d => !newDocs.includes(d));
  removed.forEach(doc => {
    delete selectedVersions.value[doc];
  });
});

// 재생성 실행
const regenerate = () => {
  loading.value = true;

  const payload = {
    use_tavily: useTavily.value,
    documentation_sources: useTavily.value
      ? selectedDocs.value.map(doc => ({
          tech_name: doc,
          versions: selectedVersions.value[doc] || []
        }))
      : []
  };

  emit('regenerate', payload);
};

const close = () => {
  emit('close');
};

// 모달이 열릴 때 데이터 로드
watch(() => props.isOpen, (newVal) => {
  if (newVal) {
    loadDocumentation();
    // 초기화
    useTavily.value = false;
    selectedDocs.value = [];
    selectedVersions.value = {};
    loading.value = false;
  }
});
</script>

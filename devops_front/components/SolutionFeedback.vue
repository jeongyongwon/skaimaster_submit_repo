<template>
  <div v-if="showFeedback" class="feedback-section py-4 border-t border-slate-700/50">
    <p class="text-sm text-slate-400 mb-3">이 솔루션이 도움이 되었나요?</p>

    <div v-if="!feedbackSubmitted" class="flex gap-3 flex-wrap">
      <button
        @click="submitFeedback('helpful')"
        :disabled="submitting"
        class="flex items-center gap-2 px-4 py-2 bg-green-600/20 hover:bg-green-600/30 border border-green-500/30 text-green-300 text-sm font-medium rounded-lg transition-colors duration-200 disabled:opacity-50 disabled:cursor-not-allowed">
        <span>👍</span>
        <span>도움됨</span>
      </button>
      <button
        @click="submitFeedback('not_helpful')"
        :disabled="submitting"
        class="flex items-center gap-2 px-4 py-2 bg-orange-600/20 hover:bg-orange-600/30 border border-orange-500/30 text-orange-300 text-sm font-medium rounded-lg transition-colors duration-200 disabled:opacity-50 disabled:cursor-not-allowed">
        <span>👎</span>
        <span>도움 안 됨</span>
      </button>
      <button
        @click="showCommentBox = true"
        :disabled="submitting"
        class="flex items-center gap-2 px-4 py-2 bg-red-600/20 hover:bg-red-600/30 border border-red-500/30 text-red-300 text-sm font-medium rounded-lg transition-colors duration-200 disabled:opacity-50 disabled:cursor-not-allowed">
        <span>❌</span>
        <span>잘못된 분석</span>
      </button>
    </div>

    <div v-else class="flex items-center gap-2 text-sm text-green-400">
      <svg class="w-5 h-5" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <polyline points="20 6 9 17 4 12"></polyline>
      </svg>
      <span>피드백이 제출되었습니다. 감사합니다!</span>
    </div>

    <!-- Detailed Feedback Comment -->
    <div v-if="showCommentBox && !feedbackSubmitted" class="mt-4">
      <textarea
        v-model="feedbackComment"
        placeholder="어떤 점이 잘못되었나요? (선택사항)"
        class="w-full bg-slate-800 border border-slate-700 rounded-md p-3 text-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-sky-500 focus:border-sky-500"
        rows="3"
      ></textarea>
      <div class="flex gap-2 mt-2">
        <button
          @click="submitFeedback('incorrect', feedbackComment)"
          :disabled="submitting"
          class="px-4 py-2 bg-sky-600 hover:bg-sky-700 text-white text-sm font-medium rounded-lg transition-colors duration-200 disabled:opacity-50 disabled:cursor-not-allowed">
          {{ submitting ? '제출 중...' : '제출' }}
        </button>
        <button
          @click="showCommentBox = false"
          :disabled="submitting"
          class="px-4 py-2 bg-slate-700 hover:bg-slate-600 text-slate-300 text-sm font-medium rounded-lg transition-colors duration-200">
          취소
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue';

const props = defineProps({
  logId: {
    type: Number,
    required: true
  },
  logType: {
    type: String,
    required: true,
    validator: (value) => ['cicd', 'application'].includes(value)
  },
  showFeedback: {
    type: Boolean,
    default: true
  }
});

const emit = defineEmits(['feedbackSubmitted']);

const { $axios } = useNuxtApp();

const submitting = ref(false);
const feedbackSubmitted = ref(false);
const showCommentBox = ref(false);
const feedbackComment = ref('');

const submitFeedback = async (feedbackType, comment = null) => {
  if (submitting.value) return;

  try {
    submitting.value = true;

    const response = await $axios.post('/feedback', null, {
      params: {
        log_id: props.logId,
        log_type: props.logType,
        feedback_type: feedbackType,
        user_comment: comment
      }
    });

    if (response.data) {
      feedbackSubmitted.value = true;
      showCommentBox.value = false;
      feedbackComment.value = '';

      // 부모 컴포넌트에 피드백 제출 알림
      emit('feedbackSubmitted', {
        logId: props.logId,
        feedbackType: feedbackType
      });

      // Success toast (선택사항 - 기본 alert 사용)
      console.log('✅ Feedback submitted successfully');
    }
  } catch (error) {
    console.error('Failed to submit feedback:', error);
    alert('피드백 제출에 실패했습니다. 다시 시도해주세요.');
  } finally {
    submitting.value = false;
  }
};
</script>

<style scoped>
.feedback-section {
  animation: fadeIn 0.3s ease-in-out;
}

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(-10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>

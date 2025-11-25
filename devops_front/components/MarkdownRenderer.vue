<template>
  <div class="markdown-content" v-html="renderedHtml" ref="contentRef"></div>
</template>

<script setup>
import { computed, onMounted, nextTick, ref, watch } from 'vue';
import { marked } from 'marked';
import hljs from 'highlight.js';

const props = defineProps({
  content: {
    type: String,
    required: true
  }
});

const contentRef = ref(null);

// Configure marked with highlight.js
marked.setOptions({
  highlight: function(code, lang) {
    if (lang && hljs.getLanguage(lang)) {
      try {
        return hljs.highlight(code, { language: lang }).value;
      } catch (err) {
        console.error('Highlight error:', err);
      }
    }
    return hljs.highlightAuto(code).value;
  },
  breaks: true,
  gfm: true
});

const renderedHtml = computed(() => {
  if (!props.content) return '';
  return marked(props.content);
});

const addCopyButtons = () => {
  if (!contentRef.value) return;

  const codeBlocks = contentRef.value.querySelectorAll('pre code');

  codeBlocks.forEach((code) => {
    // Save original text BEFORE highlighting (to preserve whitespace)
    const originalText = code.textContent || '';

    // Apply highlighting
    if (!code.classList.contains('hljs')) {
      hljs.highlightElement(code);
    }

    const pre = code.parentElement;
    if (!pre) return;

    // Skip if button already exists
    if (pre.querySelector('.copy-button')) return;

    // Store original text in data attribute
    pre.setAttribute('data-code', originalText);

    // Create copy button
    const button = document.createElement('button');
    button.className = 'copy-button';
    button.innerHTML = `
      <svg class="copy-icon" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
        <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
      </svg>
      <svg class="check-icon hidden" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <polyline points="20 6 9 17 4 12"></polyline>
      </svg>
    `;

    button.addEventListener('click', async () => {
      // Get original text from data attribute
      const codeText = pre.getAttribute('data-code') || code.textContent || '';

      try {
        await navigator.clipboard.writeText(codeText);

        // Show check icon
        const copyIcon = button.querySelector('.copy-icon');
        const checkIcon = button.querySelector('.check-icon');
        copyIcon?.classList.add('hidden');
        checkIcon?.classList.remove('hidden');
        button.classList.add('copied');

        // Reset after 2 seconds
        setTimeout(() => {
          copyIcon?.classList.remove('hidden');
          checkIcon?.classList.add('hidden');
          button.classList.remove('copied');
        }, 2000);
      } catch (err) {
        console.error('Failed to copy:', err);
      }
    });

    pre.appendChild(button);
  });
};

onMounted(() => {
  nextTick(() => {
    addCopyButtons();
  });
});

watch(() => props.content, () => {
  nextTick(() => {
    addCopyButtons();
  });
});
</script>

<style>
/* Import highlight.js theme */
@import 'highlight.js/styles/github-dark.css';

.markdown-content {
  @apply text-slate-300;
}

/* Headings */
.markdown-content h1 {
  @apply text-2xl font-bold text-slate-100 mt-6 mb-4;
}

.markdown-content h2 {
  @apply text-xl font-bold text-slate-100 mt-5 mb-3;
}

.markdown-content h3 {
  @apply text-lg font-semibold text-slate-200 mt-4 mb-2;
}

.markdown-content h4 {
  @apply text-base font-semibold text-slate-200 mt-3 mb-2;
}

/* Paragraphs and text */
.markdown-content p {
  @apply mb-4 leading-relaxed;
}

.markdown-content strong {
  @apply font-semibold text-slate-100;
}

.markdown-content em {
  @apply italic;
}

/* Lists */
.markdown-content ul {
  @apply list-disc list-inside mb-4 space-y-1;
}

.markdown-content ol {
  @apply list-decimal list-inside mb-4 space-y-1;
}

.markdown-content li {
  @apply ml-4;
}

/* Code blocks */
.markdown-content pre {
  @apply bg-slate-900 rounded-lg p-4 mb-4 overflow-x-auto border border-slate-700 relative;
}

.markdown-content pre code {
  @apply font-mono text-sm leading-relaxed;
  background: transparent !important;
  padding: 0 !important;
}

/* Copy button */
.markdown-content .copy-button {
  @apply absolute top-2 right-2 p-1.5 rounded-md transition-all duration-200;
  @apply bg-slate-800 hover:bg-slate-700 border border-slate-600;
  @apply text-slate-400 hover:text-slate-200;
  @apply opacity-0 group-hover:opacity-100;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}

.markdown-content pre:hover .copy-button {
  @apply opacity-100;
}

.markdown-content .copy-button:hover {
  @apply bg-slate-700 text-slate-100;
}

.markdown-content .copy-button.copied {
  @apply bg-green-900 border-green-700 text-green-400;
}

.markdown-content .copy-button .hidden {
  display: none;
}

/* Inline code */
.markdown-content code {
  @apply bg-slate-800 text-sky-400 px-1.5 py-0.5 rounded font-mono text-sm;
}

.markdown-content pre code {
  @apply bg-transparent text-slate-300 px-0 py-0;
}

/* Links */
.markdown-content a {
  @apply text-sky-400 hover:text-sky-300 underline;
}

/* Blockquotes */
.markdown-content blockquote {
  @apply border-l-4 border-slate-600 pl-4 italic text-slate-400 my-4;
}

/* Tables */
.markdown-content table {
  @apply w-full border-collapse mb-4;
}

.markdown-content th {
  @apply bg-slate-800 text-slate-200 font-semibold p-2 border border-slate-700;
}

.markdown-content td {
  @apply p-2 border border-slate-700;
}

/* Horizontal rule */
.markdown-content hr {
  @apply border-slate-700 my-6;
}

/* Code language badge */
.markdown-content pre {
  @apply relative;
}

/* Syntax highlighting adjustments for dark theme */
.markdown-content .hljs {
  @apply bg-slate-900 text-slate-300;
}

.markdown-content .hljs-comment,
.markdown-content .hljs-quote {
  @apply text-slate-500;
}

.markdown-content .hljs-keyword,
.markdown-content .hljs-selector-tag {
  @apply text-purple-400;
}

.markdown-content .hljs-string {
  @apply text-green-400;
}

.markdown-content .hljs-number {
  @apply text-orange-400;
}

.markdown-content .hljs-function,
.markdown-content .hljs-title {
  @apply text-blue-400;
}

.markdown-content .hljs-params {
  @apply text-slate-300;
}

.markdown-content .hljs-built_in {
  @apply text-cyan-400;
}

.markdown-content .hljs-variable {
  @apply text-red-400;
}
</style>

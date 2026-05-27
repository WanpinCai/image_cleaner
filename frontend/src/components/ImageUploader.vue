<script setup lang="ts">
import { ImgComparisonSlider } from "@img-comparison-slider/vue";
import { computed, onBeforeUnmount, ref } from "vue";
import {
  downloadBlob,
  uploadAutoRemove,
  type UploadApiError,
} from "../api/upload";
import DropZone from "./DropZone.vue";

const imageFile = ref<File | null>(null);
const imagePreview = ref<string | null>(null);

const loading = ref(false);
const error = ref<string | null>(null);
const successMessage = ref<string | null>(null);

const beforeUrl = ref<string | null>(null);
const afterUrl = ref<string | null>(null);
const resultBlob = ref<Blob | null>(null);
const downloading = ref(false);

const canSubmit = computed(() => !!imageFile.value && !loading.value);
const canDownload = computed(
  () => !!resultBlob.value && !downloading.value && !loading.value,
);

function revokeAfterUrl() {
  if (afterUrl.value && afterUrl.value.startsWith("blob:")) {
    URL.revokeObjectURL(afterUrl.value);
  }
}

function setPreview(file: File) {
  if (imagePreview.value) URL.revokeObjectURL(imagePreview.value);
  imagePreview.value = URL.createObjectURL(file);
}

function onImageSelect(file: File) {
  imageFile.value = file;
  setPreview(file);
  revokeAfterUrl();
  afterUrl.value = null;
  resultBlob.value = null;
  successMessage.value = null;
  error.value = null;
}

async function submit() {
  if (!imageFile.value) {
    error.value = "请先上传图片";
    return;
  }

  loading.value = true;
  error.value = null;
  successMessage.value = null;
  revokeAfterUrl();
  afterUrl.value = null;
  resultBlob.value = null;

  try {
    const { resultUrl, resultBlob: blob } = await uploadAutoRemove(
      imageFile.value,
    );
    beforeUrl.value = imagePreview.value;
    afterUrl.value = resultUrl;
    resultBlob.value = blob;
    successMessage.value = "自动检测文字并完成去水印";
  } catch (e) {
    const err = e as UploadApiError;
    error.value = err?.message ?? "处理失败";
  } finally {
    loading.value = false;
  }
}

async function downloadResult() {
  if (!resultBlob.value) return;
  downloading.value = true;
  try {
    await downloadBlob(resultBlob.value, "result.jpg");
  } catch (e) {
    error.value = e instanceof Error ? e.message : "下载失败";
  } finally {
    downloading.value = false;
  }
}

function reset() {
  imageFile.value = null;
  if (imagePreview.value) URL.revokeObjectURL(imagePreview.value);
  revokeAfterUrl();
  imagePreview.value = null;
  beforeUrl.value = null;
  afterUrl.value = null;
  resultBlob.value = null;
  error.value = null;
  successMessage.value = null;
}

onBeforeUnmount(() => {
  if (imagePreview.value) URL.revokeObjectURL(imagePreview.value);
  revokeAfterUrl();
});
</script>

<template>
  <div class="mx-auto w-full max-w-4xl space-y-8">
    <header class="space-y-2 text-center">
      <h1 class="text-3xl font-bold tracking-tight text-white">图片去水印</h1>
      <p class="text-sm text-slate-400">
        上传图片后自动识别文字水印（EasyOCR），无需手动掩膜
      </p>
    </header>

    <DropZone
      label="原图"
      hint="支持 JPG、PNG、WebP 等"
      :preview-url="imagePreview"
      :disabled="loading"
      class="mx-auto max-w-xl"
      @select="onImageSelect"
      @reject="(msg) => (error = msg)"
    />

    <div class="flex flex-wrap items-center justify-center gap-4">
      <button
        type="button"
        class="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-900/40 transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
        :disabled="!canSubmit"
        @click="submit"
      >
        <svg
          v-if="loading"
          class="h-5 w-5 animate-spin"
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
        >
          <circle
            class="opacity-25"
            cx="12"
            cy="12"
            r="10"
            stroke="currentColor"
            stroke-width="4"
          />
          <path
            class="opacity-75"
            fill="currentColor"
            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
          />
        </svg>
        {{ loading ? "识别并处理中…" : "自动去水印" }}
      </button>
      <button
        type="button"
        class="rounded-xl border border-slate-600 px-6 py-3 text-sm font-medium text-slate-300 transition hover:border-slate-500 hover:bg-slate-800"
        :disabled="loading"
        @click="reset"
      >
        重置
      </button>
    </div>

    <p
      v-if="error"
      class="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-center text-sm text-red-300"
    >
      {{ error }}
    </p>
    <p
      v-if="successMessage"
      class="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-center text-sm text-emerald-300"
    >
      {{ successMessage }}
    </p>

    <section
      v-if="beforeUrl && afterUrl"
      class="space-y-4 rounded-2xl border border-slate-800 bg-slate-900/50 p-6"
    >
      <h2 class="text-center text-lg font-semibold text-slate-200">
        处理前后对比
      </h2>
      <p class="text-center text-xs text-slate-500">
        拖动中间滑块查看 Before / After
      </p>

      <ImgComparisonSlider class="comparison-slider rounded-xl shadow-2xl">
        <img slot="first" :src="beforeUrl" alt="处理前" />
        <img slot="second" :src="afterUrl" alt="处理后" />
      </ImgComparisonSlider>

      <div class="flex flex-wrap items-center justify-center gap-4">
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-emerald-900/30 transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="!canDownload"
          @click="downloadResult"
        >
          {{ downloading ? "下载中…" : "下载处理后图片" }}
        </button>
      </div>

      <div class="flex justify-center gap-8 text-xs text-slate-500">
        <span>← 处理前</span>
        <span>处理后 →</span>
      </div>
    </section>
  </div>
</template>

<style scoped>
.comparison-slider {
  --divider-width: 3px;
  --divider-color: #818cf8;
  --default-handle-opacity: 1;
  width: 100%;
  max-height: 70vh;
}

.comparison-slider img {
  width: 100%;
  height: auto;
  max-height: 70vh;
  object-fit: contain;
  display: block;
}
</style>

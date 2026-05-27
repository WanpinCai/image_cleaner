<script setup lang="ts">
import { ImgComparisonSlider } from "@img-comparison-slider/vue";
import { computed, onBeforeUnmount, ref } from "vue";
import {
  downloadImage,
  pickStreamUrl,
  pickViewUrl,
  uploadForProcessing,
  type UploadApiError,
} from "../api/upload";
import DropZone from "./DropZone.vue";

const imageFile = ref<File | null>(null);
const maskFile = ref<File | null>(null);
const imagePreview = ref<string | null>(null);
const maskPreview = ref<string | null>(null);

const loading = ref(false);
const error = ref<string | null>(null);
const successMessage = ref<string | null>(null);

const beforeUrl = ref<string | null>(null);
const afterUrl = ref<string | null>(null);
const downloadUrl = ref<string | null>(null);
const downloadFilename = ref("result.jpg");
const downloading = ref(false);

const canSubmit = computed(
  () => !!imageFile.value && !!maskFile.value && !loading.value,
);

const canDownload = computed(
  () => !!downloadUrl.value && !downloading.value && !loading.value,
);

function setPreview(file: File, target: typeof imagePreview) {
  if (target.value) URL.revokeObjectURL(target.value);
  target.value = URL.createObjectURL(file);
}

function onImageSelect(file: File) {
  imageFile.value = file;
  setPreview(file, imagePreview);
  beforeUrl.value = null;
  afterUrl.value = null;
  downloadUrl.value = null;
  successMessage.value = null;
  error.value = null;
}

function onMaskSelect(file: File) {
  maskFile.value = file;
  setPreview(file, maskPreview);
  beforeUrl.value = null;
  afterUrl.value = null;
  downloadUrl.value = null;
  successMessage.value = null;
  error.value = null;
}

async function submit() {
  if (!imageFile.value || !maskFile.value) {
    error.value = "请同时上传原图和掩膜（白色区域为水印）";
    return;
  }

  loading.value = true;
  error.value = null;
  successMessage.value = null;

  try {
    const data = await uploadForProcessing(imageFile.value, maskFile.value);

    if (!data.processed?.view && !data.result_url) {
      error.value = data.message || "请同时上传原图与掩膜";
      return;
    }

    beforeUrl.value =
      pickViewUrl(data.original, data.original_url) || imagePreview.value!;
    afterUrl.value = pickViewUrl(data.processed, data.result_url);
    downloadUrl.value = pickStreamUrl(data.processed, data.result_url);
    downloadFilename.value = data.result?.stored_name ?? "result.jpg";
    successMessage.value = data.message;

    if (data.processed?.expires_at) {
      const exp = new Date(data.processed.expires_at).toLocaleString("zh-CN");
      successMessage.value += `（结果链接建议于 ${exp} 前查看）`;
    }
  } catch (e) {
    const err = e as UploadApiError;
    error.value = err?.message ?? "处理失败";
  } finally {
    loading.value = false;
  }
}

async function downloadResult() {
  if (!downloadUrl.value) return;
  downloading.value = true;
  error.value = null;
  try {
    await downloadImage(downloadUrl.value, downloadFilename.value);
  } catch (e) {
    error.value = e instanceof Error ? e.message : "下载失败";
  } finally {
    downloading.value = false;
  }
}

function reset() {
  imageFile.value = null;
  maskFile.value = null;
  if (imagePreview.value) URL.revokeObjectURL(imagePreview.value);
  if (maskPreview.value) URL.revokeObjectURL(maskPreview.value);
  imagePreview.value = null;
  maskPreview.value = null;
  beforeUrl.value = null;
  afterUrl.value = null;
  downloadUrl.value = null;
  error.value = null;
  successMessage.value = null;
}

onBeforeUnmount(() => {
  if (imagePreview.value) URL.revokeObjectURL(imagePreview.value);
  if (maskPreview.value) URL.revokeObjectURL(maskPreview.value);
});
</script>

<template>
  <div class="mx-auto w-full max-w-4xl space-y-8">
    <header class="space-y-2 text-center">
      <h1 class="text-3xl font-bold tracking-tight text-white">
        图片去水印
      </h1>
      <p class="text-sm text-slate-400">
        请在本页面（
        <a
          href="http://127.0.0.1:5173"
          class="text-indigo-400 underline"
          >127.0.0.1:5173</a
        >）上传原图与掩膜；勿直接访问后端 8000 端口
      </p>
    </header>

    <div class="grid gap-6 md:grid-cols-2">
      <DropZone
        label="原图"
        hint="需要去水印的照片"
        :preview-url="imagePreview"
        :disabled="loading"
        @select="onImageSelect"
        @reject="(msg) => (error = msg)"
      />
      <DropZone
        label="掩膜 (Mask)"
        hint="白色区域 = 水印位置"
        :preview-url="maskPreview"
        :disabled="loading"
        @select="onMaskSelect"
        @reject="(msg) => (error = msg)"
      />
    </div>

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
        {{ loading ? "处理中…" : "上传并去水印" }}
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
          <svg
            v-if="downloading"
            class="h-4 w-4 animate-spin"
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
          <svg
            v-else
            class="h-4 w-4"
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            stroke-width="2"
          >
            <path
              stroke-linecap="round"
              stroke-linejoin="round"
              d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5M16.5 12L12 16.5m0 0L7.5 12m4.5 4.5V3"
            />
          </svg>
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

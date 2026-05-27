<script setup lang="ts">
import { ref } from "vue";

const props = defineProps<{
  label: string;
  hint?: string;
  accept?: string;
  previewUrl?: string | null;
  disabled?: boolean;
}>();

const emit = defineEmits<{
  select: [file: File];
  reject: [message: string];
}>();

const dragging = ref(false);
const inputRef = ref<HTMLInputElement | null>(null);

function onFiles(files: FileList | null) {
  if (!files?.length || props.disabled) return;
  const file = files[0];
  if (!file.type.startsWith("image/")) {
    emit("reject", "请选择图片文件（JPG、PNG、WebP 等）");
    return;
  }
  emit("select", file);
}

function onDrop(e: DragEvent) {
  e.preventDefault();
  dragging.value = false;
  onFiles(e.dataTransfer?.files ?? null);
}

function onDragOver(e: DragEvent) {
  e.preventDefault();
  if (!props.disabled) dragging.value = true;
}

function onDragLeave() {
  dragging.value = false;
}

function openPicker() {
  if (!props.disabled) inputRef.value?.click();
}
</script>

<template>
  <div
    class="group relative flex min-h-[200px] cursor-pointer flex-col overflow-hidden rounded-2xl border-2 border-dashed transition-all duration-200"
    :class="[
      dragging
        ? 'border-indigo-400 bg-indigo-500/10'
        : 'border-slate-600 bg-slate-900/60 hover:border-slate-500 hover:bg-slate-900',
      disabled ? 'pointer-events-none opacity-50' : '',
    ]"
    @click="openPicker"
    @drop="onDrop"
    @dragover="onDragOver"
    @dragleave="onDragLeave"
  >
    <input
      ref="inputRef"
      type="file"
      class="hidden"
      :accept="accept ?? 'image/*'"
      @change="onFiles(($event.target as HTMLInputElement).files)"
    />

    <img
      v-if="previewUrl"
      :src="previewUrl"
      :alt="label"
      class="absolute inset-0 h-full w-full object-contain p-2"
    />

    <div
      class="relative z-10 flex flex-1 flex-col items-center justify-center gap-2 p-6 text-center"
      :class="previewUrl ? 'bg-slate-950/70 backdrop-blur-sm' : ''"
    >
      <div
        class="flex h-12 w-12 items-center justify-center rounded-full bg-slate-800 text-indigo-400"
      >
        <svg
          xmlns="http://www.w3.org/2000/svg"
          class="h-6 w-6"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          stroke-width="1.5"
        >
          <path
            stroke-linecap="round"
            stroke-linejoin="round"
            d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5"
          />
        </svg>
      </div>
      <p class="text-sm font-medium text-slate-200">{{ label }}</p>
      <p v-if="hint" class="max-w-xs text-xs text-slate-400">{{ hint }}</p>
      <p class="text-xs text-slate-500">拖拽到此处，或点击选择文件</p>
    </div>
  </div>
</template>

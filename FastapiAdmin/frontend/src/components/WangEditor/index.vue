<template>
  <div style="z-index: 999; border: 1px solid var(--el-border-color)">
    <Toolbar
      v-if="!props.readonly"
      :editor="editorRef"
      mode="default"
      :default-config="toolbarConfig"
      style="border-bottom: 1px solid var(--el-border-color)"
    />
    <Editor
      v-model="modelValue"
      :style="{ minHeight: height, overflowY: 'hidden' }"
      :default-config="editorConfig"
      mode="default"
      @on-created="handleCreated"
    />
  </div>
</template>

<script setup lang="ts">
import "@wangeditor-next/editor/dist/css/style.css";
import { Toolbar, Editor } from "@wangeditor-next/editor-for-vue";
import { IToolbarConfig, IEditorConfig } from "@wangeditor-next/editor";
import ParamsAPI from "@/api/module_system/params";

type InsertFnType = (_url: string, _alt: string, _href: string) => void;

const props = defineProps({
  height: {
    type: String,
    default: "200px",
  },
  readonly: {
    type: Boolean,
    default: false,
  },
  autoFocus: {
    type: Boolean,
    default: true,
  },
  scroll: {
    type: Boolean,
    default: true,
  },
});

const modelValue = defineModel("modelValue", {
  type: String,
  required: false,
});

const editorRef = shallowRef();
const toolbarConfig = ref<Partial<IToolbarConfig>>({});
const editorConfig = ref<Partial<IEditorConfig>>({
  placeholder: "请输入内容...",
  readOnly: props.readonly,
  autoFocus: props.autoFocus,
  scroll: props.scroll,
  MENU_CONF: {
    uploadImage: {
      async customUpload(file: File, insertFn: InsertFnType) {
        const formData = new FormData();
        formData.append("file", file);
        try {
          const res = await ParamsAPI.uploadFile(formData);
          insertFn(res.data.data.file_url, file.name, res.data.data.file_url);
        } catch (error) {
          console.error("图片上传失败:", error);
        }
      },
    } as any,
  },
});

watch(
  () => props.readonly,
  (newVal) => {
    if (editorConfig.value) {
      editorConfig.value.readOnly = newVal;
    }
  }
);

const handleCreated = (editor: any) => {
  editorRef.value = editor;
};

onBeforeUnmount(() => {
  if (editorRef.value) {
    editorRef.value.destroy();
    editorRef.value = null;
  }
});
</script>

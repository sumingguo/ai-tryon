<!-- 用户列表 -->
<template>
  <div class="app-container">
    <!-- 内容区域 -->
    <el-card class="data-table">
      <template #header>
        <div class="card-header">
          <span>
            用户列表列表
            <el-tooltip content="用户列表列表">
              <QuestionFilled class="w-4 h-4 mx-1" />
            </el-tooltip>
          </span>
        </div>

        <!-- 搜索区域 -->
        <div v-show="visible" class="search-container">
          <el-form
            ref="queryFormRef"
            :model="queryFormData"
            label-suffix=":"
            :inline="true"
            @submit.prevent="handleQuery"
          >
            <el-form-item label="昵称" prop="nickname">
              <el-input v-model="queryFormData.nickname" placeholder="请输入昵称" clearable />
            </el-form-item>
            <el-form-item label="手机号" prop="phone">
              <el-input v-model="queryFormData.phone" placeholder="请输入手机号" clearable />
            </el-form-item>
            <el-form-item label="性别" prop="gender">
              <el-select v-model="queryFormData.gender" placeholder="请选择性别" style="width: 180px" clearable>
                <el-option v-for="dict in dictStore.getDictArray('sys_user_sex')" :key="dict.dict_value" :label="dict.dict_label" :value="dict.dict_value" />
              </el-select>
            </el-form-item>
            <el-form-item prop="status" label="状态">
              <el-select
                v-model="queryFormData.status"
                placeholder="请选择状态"
                style="width: 170px"
                clearable
              >
                <el-option value="0" label="启用" />
                <el-option value="1" label="停用" />
              </el-select>
            </el-form-item>
            <el-form-item v-if="isExpand" prop="created_time" label="创建时间">
              <DatePicker
                v-model="createdDateRange"
                @update:model-value="handleCreatedDateRangeChange"
              />
            </el-form-item>
            <!-- 查询、重置、展开/收起按钮 -->
            <el-form-item>
              <el-button
                v-hasPerm="['module_gencode:ai_user:query']"
                type="primary"
                icon="search"
                @click="handleQuery"
              >
                查询
              </el-button>
              <el-button
                v-hasPerm="['module_gencode:ai_user:query']"
                icon="refresh"
                @click="handleResetQuery"
              >
                重置
              </el-button>
              <!-- 展开/收起 -->
              <template v-if="isExpandable">
                <el-link 
                  class="ml-3"
                  type="primary"
                  underline="never"
                  @click="isExpand = !isExpand"
                >
                  {{ isExpand ? "收起" : "展开" }}
                  <el-icon>
                    <template v-if="isExpand">
                      <ArrowUp />
                    </template>
                    <template v-else>
                      <ArrowDown />
                    </template>
                  </el-icon>
                </el-link>
              </template>
            </el-form-item>
          </el-form>
        </div>
      </template>

      <!-- 功能区域 -->
      <div class="data-table__toolbar">
        <div class="data-table__toolbar--left">
          <el-row :gutter="10">
            <el-col :span="1.5">
              <el-button
                v-hasPerm="['module_gencode:ai_user:create']"
                type="success"
                icon="plus"
                @click="handleOpenDialog('create')"
              >
                新增
              </el-button>
            </el-col>
            <el-col :span="1.5">
              <el-button
                v-hasPerm="['module_gencode:ai_user:delete']"
                type="danger"
                icon="delete"
                :disabled="selectIds.length === 0"
                @click="handleDelete(selectIds)"
              >
                批量删除
              </el-button>
            </el-col>
            <el-col :span="1.5">
              <el-dropdown v-hasPerm="['module_gencode:ai_user:batch']" trigger="click">
                <el-button type="default" :disabled="selectIds.length === 0" icon="ArrowDown">
                  更多
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item :icon="Check" @click="handleMoreClick('0')">
                      批量启用
                    </el-dropdown-item>
                    <el-dropdown-item :icon="CircleClose" @click="handleMoreClick('1')">
                      批量停用
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </el-col>
          </el-row>
        </div>
        <div class="data-table__toolbar--right">
          <el-row :gutter="10">
            <el-col :span="1.5">
              <el-tooltip content="导入">
                <el-button
                  v-hasPerm="['module_gencode:ai_user:import']"
                  type="success"
                  icon="upload"
                  circle
                  @click="handleOpenImportDialog"
                />
              </el-tooltip>
            </el-col>
            <el-col :span="1.5">
              <el-tooltip content="导出">
                <el-button
                  v-hasPerm="['module_gencode:ai_user:export']"
                  type="warning"
                  icon="download"
                  circle
                  @click="handleOpenExportsModal"
                />
              </el-tooltip>
            </el-col>
            <el-col :span="1.5">
              <el-tooltip content="搜索显示/隐藏">
                <el-button
                  v-hasPerm="['*:*:*']"
                  type="info"
                  icon="search"
                  circle
                  @click="visible = !visible"
                />
              </el-tooltip>
            </el-col>
            <el-col :span="1.5">
              <el-tooltip content="刷新">
                <el-button
                  v-hasPerm="['module_gencode:ai_user:query']"
                  type="primary"
                  icon="refresh"
                  circle
                  @click="handleRefresh"
                />
              </el-tooltip>
            </el-col>
            <el-col :span="1.5">
              <el-popover placement="bottom" trigger="click">
                <template #reference>
                  <el-button type="danger" icon="operation" circle></el-button>
                </template>
                <el-scrollbar max-height="350px">
                  <template v-for="column in tableColumns" :key="column.prop">
                    <el-checkbox v-if="column.prop" v-model="column.show" :label="column.label" />
                  </template>
                </el-scrollbar>
              </el-popover>
            </el-col>
          </el-row>
        </div>
      </div>

      <!-- 表格区域：系统配置列表 -->
      <el-table
        ref="tableRef"
        v-loading="loading"
        :data="pageTableData"
        highlight-current-row
        class="data-table__content"
        border
        stripe
        @selection-change="handleSelectionChange"
      >
        <template #empty>
          <el-empty :image-size="80" description="暂无数据" />
        </template>
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'selection')?.show"
          type="selection"
          min-width="55"
          align="center"
        />
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'id')?.show"
          label="ID"
          prop="id"
          min-width="140"
          show-overflow-tooltip
        />
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'nickname')?.show"
          label="昵称"
          prop="nickname"
          min-width="140"
          show-overflow-tooltip
        />
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'phone')?.show"
          label="手机号"
          prop="phone"
          min-width="140"
          show-overflow-tooltip
        />
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'avatar_url')?.show"
          label="头像URL"
          prop="avatar_url"
          min-width="140"
          show-overflow-tooltip
        >
          <template #default="scope">
            <el-image
              v-if="scope.row.avatar_url"
              :src="scope.row.avatar_url"
              :preview-src-list="[scope.row.avatar_url]"
              style="width: 50px; height: 50px"
              fit="cover"
              preview-teleported
            />
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'birthday')?.show"
          label="生日"
          prop="birthday"
          min-width="140"
          show-overflow-tooltip
        />
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'gender')?.show"
          label="性别"
          prop="gender"
          min-width="140"
          show-overflow-tooltip
        />
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'height')?.show"
          label="身高(cm)"
          prop="height"
          min-width="140"
          show-overflow-tooltip
        />
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'weight')?.show"
          label="体重(kg)"
          prop="weight"
          min-width="140"
          show-overflow-tooltip
        />
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'body_image_url')?.show"
          label="体型图片URL"
          prop="body_image_url"
          min-width="140"
          show-overflow-tooltip
        >
          <template #default="scope">
            <el-image
              v-if="scope.row.body_image_url"
              :src="scope.row.body_image_url"
              :preview-src-list="[scope.row.body_image_url]"
              style="width: 50px; height: 50px"
              fit="cover"
              preview-teleported
            />
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'status')?.show"
          label="是否启用"
          prop="status"
          min-width="140"
          show-overflow-tooltip
        >
          <template #default="scope">
            <el-tag :type="scope.row.status == '0' ? 'success' : 'info'">
              {{ scope.row.status == "0" ? "启用" : "停用" }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'last_login_ip')?.show"
          label="最后登录IP"
          prop="last_login_ip"
          min-width="140"
          show-overflow-tooltip
        />
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'created_time')?.show"
          label="创建时间"
          prop="created_time"
          min-width="140"
          show-overflow-tooltip
        />
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'updated_time')?.show"
          label="更新时间"
          prop="updated_time"
          min-width="140"
          show-overflow-tooltip
        />
        <el-table-column
          v-if="tableColumns.find((col) => col.prop === 'operation')?.show"
          fixed="right"
          label="操作"
          align="center"
          min-width="180"
        >
          <template #default="scope">
            <el-button
              v-hasPerm="['module_gencode:ai_user:detail']"
              type="info"
              size="small"
              link
              icon="document"
              @click="handleOpenDialog('detail', scope.row.id)"
            >
              详情
            </el-button>
            <el-button
              v-hasPerm="['module_gencode:ai_user:update']"
              type="primary"
              size="small"
              link
              icon="edit"
              @click="handleOpenDialog('update', scope.row.id)"
            >
              编辑
            </el-button>
            <el-button
              v-hasPerm="['module_gencode:ai_user:delete']"
              type="danger"
              size="small"
              link
              icon="delete"
              @click="handleDelete([scope.row.id])"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页区域 -->
      <template #footer>
        <pagination
          v-model:total="total"
          v-model:page="queryFormData.page_no"
          v-model:limit="queryFormData.page_size"
          @pagination="loadingData"
        />
      </template>
    </el-card>

    <!-- 弹窗区域 -->
    <el-dialog
      v-model="dialogVisible.visible"
      :title="dialogVisible.title"
      @close="handleCloseDialog"
    >
      <!-- 详情 -->
      <template v-if="dialogVisible.type === 'detail'">
        <el-descriptions :column="4" border>
          <el-descriptions-item label="ID" :span="2">
            {{ detailFormData.id }}
          </el-descriptions-item>
          <el-descriptions-item label="唯一id" :span="2">
            {{ detailFormData.uuid }}
          </el-descriptions-item>
          <el-descriptions-item label="昵称" :span="2">
            {{ detailFormData.nickname }}
          </el-descriptions-item>
          <el-descriptions-item label="手机号" :span="2">
            {{ detailFormData.phone }}
          </el-descriptions-item>
          <el-descriptions-item label="头像URL" :span="2">
            {{ detailFormData.avatar_url }}
          </el-descriptions-item>
          <el-descriptions-item label="生日" :span="2">
            {{ detailFormData.birthday }}
          </el-descriptions-item>
          <el-descriptions-item label="性别" :span="2">
            {{ detailFormData.gender }}
          </el-descriptions-item>
          <el-descriptions-item label="身高(cm)" :span="2">
            {{ detailFormData.height }}
          </el-descriptions-item>
          <el-descriptions-item label="体重(kg)" :span="2">
            {{ detailFormData.weight }}
          </el-descriptions-item>
          <el-descriptions-item label="体型图片URL" :span="2">
            {{ detailFormData.body_image_url }}
          </el-descriptions-item>
          <el-descriptions-item label="状态" :span="2">
            <el-tag :type="detailFormData.status == '0' ? 'success' : 'danger'">
              {{ detailFormData.status == "0" ? "启用" : "停用" }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="备注/描述" :span="2">
            {{ detailFormData.description }}
          </el-descriptions-item>
          <el-descriptions-item label="设备系统..." :span="2">
            {{ detailFormData.device_os }}
          </el-descriptions-item>
          <el-descriptions-item label="设备型号..." :span="2">
            {{ detailFormData.device_model }}
          </el-descriptions-item>
          <el-descriptions-item label="设备唯一标识ID" :span="2">
            {{ detailFormData.device_id }}
          </el-descriptions-item>
          <el-descriptions-item label="App版本号" :span="2">
            {{ detailFormData.app_version }}
          </el-descriptions-item>
          <el-descriptions-item label="注册来源..." :span="2">
            {{ detailFormData.register_source }}
          </el-descriptions-item>
          <el-descriptions-item label="最后活跃时间" :span="2">
            {{ detailFormData.last_active_time }}
          </el-descriptions-item>
          <el-descriptions-item label="最后登录IP" :span="2">
            {{ detailFormData.last_login_ip }}
          </el-descriptions-item>
          <el-descriptions-item label="创建时间" :span="2">
            {{ detailFormData.created_time }}
          </el-descriptions-item>
          <el-descriptions-item label="更新时间" :span="2">
            {{ detailFormData.updated_time }}
          </el-descriptions-item>
          <el-descriptions-item label="创建人" :span="2">
            {{ detailFormData.created_by?.name }}
          </el-descriptions-item>
          <el-descriptions-item label="更新人" :span="2">
            {{ detailFormData.updated_by?.name }}
          </el-descriptions-item>
        </el-descriptions>
      </template>

      <!-- 新增、编辑表单 -->
      <template v-else>
        <el-form
          ref="dataFormRef"
          :model="formData"
          :rules="rules"
          label-suffix=":"
          label-width="auto"
          label-position="right"
        >
          <el-form-item label="昵称" prop="nickname" :required="false">
            <el-input v-model="formData.nickname" placeholder="请输入昵称" />
          </el-form-item>
          <el-form-item label="手机号" prop="phone" :required="false">
            <el-input v-model="formData.phone" placeholder="请输入手机号" />
          </el-form-item>
          <el-form-item label="头像URL" prop="avatar_url">
            <SingleImageUpload v-model="formData.avatar_url" />
          </el-form-item>
          <el-form-item label="生日" prop="birthday" :required="false">
            <el-date-picker v-model="formData.birthday" type="datetime" value-format="YYYY-MM-DD HH:mm:ss" placeholder="请选择生日" />
          </el-form-item>
          <el-form-item label="性别" prop="gender" :required="false">
            <el-select v-model="formData.gender" placeholder="请选择性别">
              <el-option v-for="dict in dictStore.getDictArray('sys_user_sex')" :key="dict.dict_value" :label="dict.dict_label" :value="dict.dict_value" />
            </el-select>
          </el-form-item>
          <el-form-item label="身高(cm)" prop="height" :required="false">
            <el-input v-model="formData.height" placeholder="请输入身高(cm)" />
          </el-form-item>
          <el-form-item label="体重(kg)" prop="weight" :required="false">
            <el-input v-model="formData.weight" placeholder="请输入体重(kg)" />
          </el-form-item>
          <el-form-item label="体型图片URL" prop="body_image_url">
            <SingleImageUpload v-model="formData.body_image_url" />
          </el-form-item>
          <el-form-item label="状态" prop="status" :required="true">
            <el-radio-group v-model="formData.status">
              <el-radio value="0">启用</el-radio>
              <el-radio value="1">停用</el-radio>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="描述" prop="description">
            <el-input
              v-model="formData.description"
              :rows="4"
              :maxlength="100"
              show-word-limit
              type="textarea"
              placeholder="请输入描述"
            />
          </el-form-item>
          <el-form-item label="设备系统..." prop="device_os" :required="false">
            <el-input v-model="formData.device_os" placeholder="请输入设备系统..." />
          </el-form-item>
          <el-form-item label="设备型号..." prop="device_model" :required="false">
            <el-input v-model="formData.device_model" placeholder="请输入设备型号..." />
          </el-form-item>
          <el-form-item label="设备唯一标识ID" prop="device_id" :required="false">
            <el-input v-model="formData.device_id" placeholder="请输入设备唯一标识ID" />
          </el-form-item>
          <el-form-item label="App版本号" prop="app_version" :required="false">
            <el-input v-model="formData.app_version" placeholder="请输入App版本号" />
          </el-form-item>
          <el-form-item label="注册来源..." prop="register_source" :required="false">
            <el-input v-model="formData.register_source" placeholder="请输入注册来源..." />
          </el-form-item>
          <el-form-item label="最后活跃时间" prop="last_active_time" :required="false">
            <el-input v-model="formData.last_active_time" placeholder="请输入最后活跃时间" />
          </el-form-item>
          <el-form-item label="最后登录IP" prop="last_login_ip" :required="false">
            <el-input v-model="formData.last_login_ip" placeholder="请输入最后登录IP" />
          </el-form-item>
        </el-form>
      </template>

      <template #footer>
        <div class="dialog-footer">
          <!-- 详情弹窗不需要确定按钮的提交逻辑 -->
          <el-button @click="handleCloseDialog">取消</el-button>
          <el-button v-if="dialogVisible.type !== 'detail'" type="primary" @click="handleSubmit">
            确定
          </el-button>
          <el-button v-else type="primary" @click="handleCloseDialog">确定</el-button>
        </div>
      </template>
    </el-dialog>

    <!-- 导入弹窗 -->
    <ImportModal
      v-model="importDialogVisible"
      :content-config="curdContentConfig"
      :loading="uploadLoading"
      @upload="handleUpload"
    />

    <!-- 导出弹窗 -->
    <ExportModal
      v-model="exportsDialogVisible"
      :content-config="curdContentConfig"
      :query-params="queryFormData"
      :page-data="pageTableData"
      :selection-data="selectionRows"
    />
  </div>
</template>

<script setup lang="ts">
defineOptions({
  name: "AiUser",
  inheritAttrs: false,
});

import { ref, reactive, onMounted } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { QuestionFilled, ArrowUp, ArrowDown, Check, CircleClose } from "@element-plus/icons-vue";
import { formatToDateTime } from "@/utils/dateUtil";
import { useDictStore } from "@/store";
import { ResultEnum } from "@/enums/api/result.enum";
import DatePicker from "@/components/DatePicker/index.vue";
import type { IContentConfig } from "@/components/CURD/types";
import ImportModal from "@/components/CURD/ImportModal.vue";
import ExportModal from "@/components/CURD/ExportModal.vue";
import AiUserAPI, {
  AiUserPageQuery,
  AiUserTable,
  AiUserForm,
} from "@/api/module_gencode/ai_user";

const visible = ref(true);
const queryFormRef = ref();
const dataFormRef = ref();
const total = ref(0);
const selectIds = ref<number[]>([]);
const selectionRows = ref<AiUserTable[]>([]);
const loading = ref(false);
const isExpand = ref(false);
const isExpandable = ref(true);

// 分页表单
const pageTableData = ref<AiUserTable[]>([]);

// 表格列配置
const tableColumns = ref([
  { prop: "selection", label: "选择框", show: true },
  { prop: "id", label: "ID", show: true },
  { prop: "nickname", label: "昵称", show: true },
  { prop: "phone", label: "手机号", show: true },
  { prop: "avatar_url", label: "头像URL", show: true },
  { prop: "birthday", label: "生日", show: true },
  { prop: "gender", label: "性别", show: true },
  { prop: "height", label: "身高(cm)", show: true },
  { prop: "weight", label: "体重(kg)", show: true },
  { prop: "body_image_url", label: "体型图片URL", show: true },
  { prop: "status", label: "是否启用(1:启用 0:禁用)", show: true },
  { prop: "device_os", label: "设备系统...", show: true },
  { prop: "device_model", label: "设备型号...", show: true },
  { prop: "device_id", label: "设备唯一标识ID", show: true },
  { prop: "app_version", label: "App版本号", show: true },
  { prop: "register_source", label: "注册来源...", show: true },
  { prop: "last_active_time", label: "最后活跃时间", show: true },
  { prop: "last_login_ip", label: "最后登录IP", show: true },
  { prop: "created_time", label: "创建时间", show: true },
  { prop: "updated_time", label: "更新时间", show: true },
  { prop: "created_id", label: "创建人ID", show: true },
  { prop: "updated_id", label: "更新人ID", show: true },
  { prop: "operation", label: "操作", show: true },
]);

// 导出列（不含选择/序号/操作）
const exportColumns = [
  { prop: "id", label: "ID" },
  { prop: "nickname", label: "昵称" },
  { prop: "phone", label: "手机号" },
  { prop: "avatar_url", label: "头像URL" },
  { prop: "birthday", label: "生日" },
  { prop: "gender", label: "性别" },
  { prop: "height", label: "身高(cm)" },
  { prop: "weight", label: "体重(kg)" },
  { prop: "body_image_url", label: "体型图片URL" },
  { prop: "status", label: "是否启用(1:启用 0:禁用)" },
  { prop: "device_os", label: "设备系统..." },
  { prop: "device_model", label: "设备型号..." },
  { prop: "device_id", label: "设备唯一标识ID" },
  { prop: "app_version", label: "App版本号" },
  { prop: "register_source", label: "注册来源..." },
  { prop: "last_active_time", label: "最后活跃时间" },
  { prop: "last_login_ip", label: "最后登录IP" },
  { prop: "created_time", label: "创建时间" },
  { prop: "updated_time", label: "更新时间" },
  { prop: "created_id", label: "创建人ID" },
  { prop: "updated_id", label: "更新人ID" },
];

// 导入/导出配置
const curdContentConfig = {
  permPrefix: "module_gencode:ai_user",
  cols: exportColumns as any,
  importTemplate: () => AiUserAPI.downloadTemplateAiUser(),
  exportsAction: async (params: any) => {
    const query: any = { ...params };
    query.status = "0";
    query.page_no = 1;
    query.page_size = 9999;
    const all: any[] = [];
    while (true) {
      const res = await AiUserAPI.listAiUser(query);
      const items = res.data?.data?.items || [];
      const total = res.data?.data?.total || 0;
      all.push(...items);
      if (all.length >= total || items.length === 0) break;
      query.page_no += 1;
    }
    return all;
  },
} as unknown as IContentConfig;

// 详情表单
const detailFormData = ref<AiUserTable>({});
// 日期范围临时变量
const createdDateRange = ref<[Date, Date] | []>([]);
// 更新时间范围临时变量
const updatedDateRange = ref<[Date, Date] | []>([]);

// 处理创建时间范围变化
function handleCreatedDateRangeChange(range: [Date, Date]) {
  createdDateRange.value = range;
  if (range && range.length === 2) {
    queryFormData.created_time = [formatToDateTime(range[0]), formatToDateTime(range[1])];
  } else {
    queryFormData.created_time = undefined;
  }
}

// 处理更新时间范围变化
function handleUpdatedDateRangeChange(range: [Date, Date]) {
  updatedDateRange.value = range;
  if (range && range.length === 2) {
    queryFormData.updated_time = [formatToDateTime(range[0]), formatToDateTime(range[1])];
  } else {
    queryFormData.updated_time = undefined;
  }
}

// 分页查询参数
const queryFormData = reactive<AiUserPageQuery>({
  page_no: 1,
  page_size: 10,
  nickname: undefined,
  phone: undefined,
  gender: undefined,
  status: undefined,
  device_os: undefined,
  device_model: undefined,
  device_id: undefined,
  app_version: undefined,
  register_source: undefined,
  last_active_time: undefined,
  last_login_ip: undefined,
  created_time: undefined,
  updated_time: undefined,
  created_id: undefined,
  updated_id: undefined,
});

// 编辑表单
const formData = reactive<AiUserForm>({
  nickname: undefined,
  phone: undefined,
  avatar_url: undefined,
  birthday: undefined,
  gender: undefined,
  height: undefined,
  weight: undefined,
  body_image_url: undefined,
  status: undefined,
  description: undefined,
  device_os: undefined,
  device_model: undefined,
  device_id: undefined,
  app_version: undefined,
  register_source: undefined,
  last_active_time: undefined,
  last_login_ip: undefined,
});

// 字典仓库与需要加载的字典类型
const dictStore = useDictStore();
const dictTypes: any = [
  "sys_user_sex",
  "sys_common_status",
];

// 弹窗状态
const dialogVisible = reactive({
  title: "",
  visible: false,
  type: "create" as "create" | "update" | "detail",
});

// 表单验证规则
const rules = reactive({
  nickname: [{ required: true, message: "请输入昵称", trigger: "blur" }],
  phone: [{ required: true, message: "请输入手机号", trigger: "blur" }],
  avatar_url: [{ required: true, message: "请输入头像URL", trigger: "blur" }],
  birthday: [{ required: true, message: "请输入生日", trigger: "blur" }],
  gender: [{ required: true, message: "请输入性别", trigger: "blur" }],
  height: [{ required: true, message: "请输入身高(cm)", trigger: "blur" }],
  weight: [{ required: true, message: "请输入体重(kg)", trigger: "blur" }],
  body_image_url: [{ required: true, message: "请输入体型图片URL", trigger: "blur" }],
  status: [{ required: false, message: "请输入是否启用(1:启用 0:禁用)", trigger: "blur" }],
  description: [{ required: true, message: "请输入备注/描述", trigger: "blur" }],
  device_os: [{ required: true, message: "请输入设备系统...", trigger: "blur" }],
  device_model: [{ required: true, message: "请输入设备型号...", trigger: "blur" }],
  device_id: [{ required: true, message: "请输入设备唯一标识ID", trigger: "blur" }],
  app_version: [{ required: true, message: "请输入App版本号", trigger: "blur" }],
  register_source: [{ required: true, message: "请输入注册来源...", trigger: "blur" }],
  last_active_time: [{ required: true, message: "请输入最后活跃时间", trigger: "blur" }],
  last_login_ip: [{ required: true, message: "请输入最后登录IP", trigger: "blur" }],
  created_time: [{ required: false, message: "请输入创建时间", trigger: "blur" }],
  updated_time: [{ required: false, message: "请输入更新时间", trigger: "blur" }],
  created_id: [{ required: true, message: "请输入创建人ID", trigger: "blur" }],
  updated_id: [{ required: true, message: "请输入更新人ID", trigger: "blur" }],
});

// 导入弹窗显示状态
const importDialogVisible = ref(false);
const uploadLoading = ref(false);

// 导出弹窗显示状态
const exportsDialogVisible = ref(false);

// 打开导入弹窗
function handleOpenImportDialog() {
  importDialogVisible.value = true;
}

// 打开导出弹窗
function handleOpenExportsModal() {
  exportsDialogVisible.value = true;
}

// 列表刷新
async function handleRefresh() {
  await loadingData();
}

// 加载表格数据
async function loadingData() {
  loading.value = true;
  try {
    const response = await AiUserAPI.listAiUser(queryFormData);
    pageTableData.value = response.data.data.items;
    total.value = response.data.data.total;
  } catch (error: any) {
    console.error(error);
  } finally {
    loading.value = false;
  }
}

// 查询（重置页码后获取数据）
async function handleQuery() {
  queryFormData.page_no = 1;
  loadingData();
}

// 选择创建人后触发查询
function handleConfirm() {
  handleQuery();
}

// 重置查询
async function handleResetQuery() {
  queryFormRef.value.resetFields();
  queryFormData.page_no = 1;
  // 重置日期范围选择器
  createdDateRange.value = [];
  updatedDateRange.value = [];
  queryFormData.created_time = undefined;
  queryFormData.updated_time = undefined;
  loadingData();
}

// 定义初始表单数据常量
const initialFormData: AiUserForm = {
  nickname: undefined,
  phone: undefined,
  avatar_url: undefined,
  birthday: undefined,
  gender: undefined,
  height: undefined,
  weight: undefined,
  body_image_url: undefined,
  status: undefined,
  description: undefined,
  device_os: undefined,
  device_model: undefined,
  device_id: undefined,
  app_version: undefined,
  register_source: undefined,
  last_active_time: undefined,
  last_login_ip: undefined,
};

// 重置表单
async function resetForm() {
  if (dataFormRef.value) {
    dataFormRef.value.resetFields();
    dataFormRef.value.clearValidate();
  }
  // 完全重置 formData 为初始状态
  Object.assign(formData, initialFormData);
}

// 行复选框选中项变化
async function handleSelectionChange(selection: any) {
  selectIds.value = selection.map((item: any) => item.id);
  selectionRows.value = selection;
}

// 关闭弹窗
async function handleCloseDialog() {
  dialogVisible.visible = false;
  resetForm();
}

// 打开弹窗
async function handleOpenDialog(type: "create" | "update" | "detail", id?: number) {
  dialogVisible.type = type;
  if (id) {
    const response = await AiUserAPI.detailAiUser(id);
    if (type === "detail") {
      dialogVisible.title = "详情";
      Object.assign(detailFormData.value, response.data.data);
    } else if (type === "update") {
      dialogVisible.title = "修改";
      Object.assign(formData, response.data.data);
    }
  } else {
    dialogVisible.title = "新增AiUser";
    formData.nickname = undefined;
    formData.phone = undefined;
    formData.email = undefined;
    formData.avatar_url = undefined;
    formData.birthday = undefined;
    formData.gender = undefined;
    formData.height = undefined;
    formData.weight = undefined;
    formData.body_image_url = undefined;
    formData.status = undefined;
    formData.description = undefined;
    formData.device_os = undefined;
    formData.device_model = undefined;
    formData.device_id = undefined;
    formData.app_version = undefined;
    formData.register_source = undefined;
    formData.last_active_time = undefined;
    formData.last_login_ip = undefined;
  }
  dialogVisible.visible = true;
}

// 提交表单（防抖）
async function handleSubmit() {
  // 表单校验
  dataFormRef.value.validate(async (valid: any) => {
    if (valid) {
      loading.value = true;
      // 根据弹窗传入的参数(deatil\create\update)判断走什么逻辑
      const submitData = { ...formData };
      const id = formData.id;
      if (id) {
        try {
          await AiUserAPI.updateAiUser(id, { id, ...submitData });
          dialogVisible.visible = false;
          resetForm();
          handleCloseDialog();
          handleResetQuery();
        } catch (error: any) {
          console.error(error);
        } finally {
          loading.value = false;
        }
      } else {
        try {
          await AiUserAPI.createAiUser(submitData);
          dialogVisible.visible = false;
          resetForm();
          handleCloseDialog();
          handleResetQuery();
        } catch (error: any) {
          console.error(error);
        } finally {
          loading.value = false;
        }
      }
    }
  });
}

// 删除、批量删除
async function handleDelete(ids: number[]) {
  ElMessageBox.confirm("确认删除该项数据?", "警告", {
    confirmButtonText: "确定",
    cancelButtonText: "取消",
    type: "warning",
  })
    .then(async () => {
      try {
        loading.value = true;
        await AiUserAPI.deleteAiUser(ids);
        handleResetQuery();
      } catch (error: any) {
        console.error(error);
      } finally {
        loading.value = false;
      }
    })
    .catch(() => {
      ElMessageBox.close();
    });
}

// 批量启用/停用
async function handleMoreClick(status: string) {
  if (selectIds.value.length) {
    ElMessageBox.confirm(`确认${status === "0" ? "启用" : "停用"}该项数据?`, "警告", {
      confirmButtonText: "确定",
      cancelButtonText: "取消",
      type: "warning",
    })
      .then(async () => {
        try {
          loading.value = true;
          await AiUserAPI.batchAiUser({ ids: selectIds.value, status });
          handleResetQuery();
        } catch (error: any) {
          console.error(error);
        } finally {
          loading.value = false;
        }
      })
      .catch(() => {
        ElMessageBox.close();
      });
  }
}

// 处理上传
const handleUpload = async (formData: FormData) => {
  try {
    uploadLoading.value = true;
    const response = await AiUserAPI.importAiUser(formData);
    if (response.data.code === ResultEnum.SUCCESS) {
      ElMessage.success(`${response.data.msg}，${response.data.data}`);
      importDialogVisible.value = false;
      await handleQuery();
    }
  } catch (error: any) {
    console.error(error);
  } finally {
    uploadLoading.value = false;
  }
};

onMounted(async () => {
  // 预加载字典数据
  if (dictTypes.length > 0) {
    await dictStore.getDict(dictTypes);
  }
  loadingData();
});
</script>

<style lang="scss" scoped></style>

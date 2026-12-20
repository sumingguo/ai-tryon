import request from "@/utils/request";

const API_PATH = "/gencode/ai_user";

const AiUserAPI = {
  // 列表查询
  listAiUser(query: AiUserPageQuery) {
    return request<ApiResponse<PageResult<AiUserTable[]>>>({
      url: `${API_PATH}/list`,
      method: "get",
      params: query,
    });
  },

  // 详情查询
  detailAiUser(id: number) {
    return request<ApiResponse<AiUserTable>>({
      url: `${API_PATH}/detail/${id}`,
      method: "get",
    });
  },

  // 新增
  createAiUser(body: AiUserForm) {
    return request<ApiResponse>({
      url: `${API_PATH}/create`,
      method: "post",
      data: body,
    });
  },

  // 修改（带主键）
  updateAiUser(id: number, body: AiUserForm) {
    return request<ApiResponse>({
      url: `${API_PATH}/update/${id}`,
      method: "put",
      data: body,
    });
  },

  // 删除（支持批量）
  deleteAiUser(ids: number[]) {
    return request<ApiResponse>({
      url: `${API_PATH}/delete`,
      method: "delete",
      data: ids,
    });
  },

  // 批量启用/停用
  batchAiUser(body: BatchType) {
    return request<ApiResponse>({
      url: `${API_PATH}/available/setting`,
      method: "patch",
      data: body,
    });
  },

  // 导出
  exportAiUser(query: AiUserPageQuery) {
    return request<Blob>({
      url: `${API_PATH}/export`,
      method: "post",
      data: query,
      responseType: "blob",
    });
  },

  // 下载导入模板
  downloadTemplateAiUser() {
    return request<Blob>({
      url: `${API_PATH}/download/template`,
      method: "post",
      responseType: "blob",
    });
  },

  // 导入
  importAiUser(body: FormData) {
    return request<ApiResponse>({
      url: `${API_PATH}/import`,
      method: "post",
      data: body,
      headers: { "Content-Type": "multipart/form-data" },
    });
  },
};

export default AiUserAPI;

// ------------------------------
// TS 类型声明
// ------------------------------

// 列表查询参数
export interface AiUserPageQuery extends PageQuery {
  nickname?: string;
  phone?: string;
  email?: string;
  gender?: string;
  status?: string;
  device_os?: string;
  device_model?: string;
  device_id?: string;
  app_version?: string;
  register_source?: string;
  last_active_time?: string;
  last_login_ip?: string;
  created_id?: number;
  updated_id?: number;
  created_time?: string[];
  updated_time?: string[];
}

// 列表展示项
export interface AiUserTable extends BaseType {
  nickname?: string;
  phone?: string;
  email?: string;
  avatar_url?: string;
  birthday?: string;
  gender?: boolean;
  height?: string;
  weight?: string;
  body_image_url?: string;
  device_os?: string;
  device_model?: string;
  device_id?: string;
  app_version?: string;
  register_source?: string;
  last_active_time?: string;
  last_login_ip?: string;
  created_id?: string;
  updated_id?: string;
  created_by?: CommonType;
  updated_by?: CommonType;
}

// 新增/修改/详情表单参数
export interface AiUserForm extends BaseFormType {
  nickname?: string;
  phone?: string;
  email?: string;
  avatar_url?: string;
  birthday?: string;
  gender?: boolean;
  height?: string;
  weight?: string;
  body_image_url?: string;
  device_os?: string;
  device_model?: string;
  device_id?: string;
  app_version?: string;
  register_source?: string;
  last_active_time?: string;
  last_login_ip?: string;
}

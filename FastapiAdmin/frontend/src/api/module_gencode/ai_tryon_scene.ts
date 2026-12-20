import request from "@/utils/request";

const API_PATH = "/gencode/ai_tryon_scene";

const AiTryonSceneAPI = {
  // 列表查询
  listAiTryonScene(query: AiTryonScenePageQuery) {
    return request<ApiResponse<PageResult<AiTryonSceneTable[]>>>({
      url: `${API_PATH}/list`,
      method: "get",
      params: query,
    });
  },

  // 详情查询
  detailAiTryonScene(id: number) {
    return request<ApiResponse<AiTryonSceneTable>>({
      url: `${API_PATH}/detail/${id}`,
      method: "get",
    });
  },

  // 新增
  createAiTryonScene(body: AiTryonSceneForm) {
    return request<ApiResponse>({
      url: `${API_PATH}/create`,
      method: "post",
      data: body,
    });
  },

  // 修改（带主键）
  updateAiTryonScene(id: number, body: AiTryonSceneForm) {
    return request<ApiResponse>({
      url: `${API_PATH}/update/${id}`,
      method: "put",
      data: body,
    });
  },

  // 删除（支持批量）
  deleteAiTryonScene(ids: number[]) {
    return request<ApiResponse>({
      url: `${API_PATH}/delete`,
      method: "delete",
      data: ids,
    });
  },

  // 批量启用/停用
  batchAiTryonScene(body: BatchType) {
    return request<ApiResponse>({
      url: `${API_PATH}/available/setting`,
      method: "patch",
      data: body,
    });
  },

  // 导出
  exportAiTryonScene(query: AiTryonScenePageQuery) {
    return request<Blob>({
      url: `${API_PATH}/export`,
      method: "post",
      data: query,
      responseType: "blob",
    });
  },

  // 下载导入模板
  downloadTemplateAiTryonScene() {
    return request<Blob>({
      url: `${API_PATH}/download/template`,
      method: "post",
      responseType: "blob",
    });
  },

  // 导入
  importAiTryonScene(body: FormData) {
    return request<ApiResponse>({
      url: `${API_PATH}/import`,
      method: "post",
      data: body,
      headers: { "Content-Type": "multipart/form-data" },
    });
  },
};

export default AiTryonSceneAPI;

// ------------------------------
// TS 类型声明
// ------------------------------

// 列表查询参数
export interface AiTryonScenePageQuery extends PageQuery {
  name?: string;
  cover_url?: string;
  prompt?: string;
  image_prompt?: string;
  video_prompt?: string;
  status?: number;
  desc?: string;
  weight?: number;
  created_time?: string[];
  updated_time?: string[];
}

// 列表展示项
export interface AiTryonSceneTable extends Omit<BaseType, 'status'> {
  name?: string;
  cover_url?: string;
  prompt?: string;
  image_prompt?: string;
  video_prompt?: string;
  desc?: string;
  weight?: number;
  status?: number;
  created_by?: CommonType;
  updated_by?: CommonType;
}

// 新增/修改/详情表单参数
export interface AiTryonSceneForm extends Omit<BaseFormType, 'status'> {
  name?: string;
  cover_url?: string;
  prompt?: string;
  image_prompt?: string;
  video_prompt?: string;
  desc?: string;
  weight?: number;
  status?: number;
}

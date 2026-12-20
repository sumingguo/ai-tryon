# 穿衣搭配推荐系统需求文档

## 1. 项目概述
这是一个基于语义理解与视觉搜索的智能穿衣搭配推荐系统。系统利用 **Milvus** 向量数据库存储服装与搭配数据，通过 AI 模型实现“衣橱数字化”、“智能搭配检索”及“虚拟试穿展示”的一站式体验。

## 2. 技术栈
- **关系数据库**: mysql (用于基础数据存储)
- **向量数据库**: Milvus (用于高效向量检索)
- **大模型框架**: LangGraph
- **AI 模型能力**:
  - **文本向量化**: 通义千问 `text-embedding-v4` (1024维)
  - **图像识别**: 支持 **多模态模型 (Qwen-VL)**。
  - **虚拟试穿**: 即梦AI `图片生成、视频生成`
- **开发语言**: Python 3.9+（推荐 3.13.2）

## 3. 数据模型设计

### 3.1 用户衣橱表 (User_Wardrobe)
| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| id | INT64 | 主键 |
| user_id | INT64 | 用户唯一标识 |
| image_url | VARCHAR | 服装原图或处理后的 URL |
| clothing_name | VARCHAR | 服装名称 (如：白色圆领T恤) |
| category | VARCHAR | 类别 (上装/下装/外套/鞋履/配饰) |
| color | VARCHAR | 颜色属性 |
| tags | VARCHAR | 风格/材质标签 (逗号分隔) |
| description | VARCHAR | AI 生成或搜索得到的详细描述 |
| embedding | FLOAT_VECTOR(1024) | 描述文本生成的语义向量 |

## 4. 核心功能需求

### 4.1 灵活的服装识别入库 (双路径方案)
系统需支持通过配置切换以下两种识别模式：
- **多模态识别**: 
  - 调用 Qwen-VL 等模型直接分析图片，输出名称、颜色、类别和描述。
- **统一入库**: 将提取的信息通过 `text-embedding-v4` 转化为向量并存入 `User_Wardrobe`。

### 4.3 智能闭环搭配搜索 (核心逻辑)
1. **意图理解**: 转化用户输入（如“下雨天去办公室怎么穿？”）为搜索向量。
2. **两阶段检索逻辑**:
   - **Step 1: 衣橱拥有权匹配**:
     - 针对每个方案，查询 `User_Wardrobe` 中是否存在该方案所需类别的相似单品。
     - **匹配标准**: 方案中的“上装关键词”与用户衣橱中的“clothing_name”或“description”向量相似度需高于阈值。
   - **Step 3: 结果重排**: 仅返回用户衣橱能“凑齐”或“高度相似替代”的搭配方案。
3. 穿搭方案推荐
  - 从用户衣橱分别获取上装和下装列表
  - 根据用户查询中的季节、温度等条件进一步过滤
  - 取前10条，随机选1条让大模型生成推荐理由
  - 如果没有匹配到穿搭方案，则把衣橱所有物品丢给大模型自动搭配兜底

### 4.4 虚拟试穿 (Virtual Try-On)
1. **输入**: 用户选择的衣橱单品图片 + 用户预设的模特图 + 场景背景图 + 穿搭提示词。
2. **生成**: 调用 即梦AI 异步生成试穿效果。
3. **反馈**: 展示生成结果，并允许用户保存或分享。

### 4.5 FastApi 接口
1. 需要提供接口文档，方便前端调用。
2. 接口包括：
   - 服装图片上传接口
   - 根据服装图片id来识别服装信息接口
   - 搭配推荐接口
   - 虚拟试穿生成效果图接口


## 5. 示例代码与 API 参考

### 5.1 图像识别与搜索 (阿里云示例)
```python
# 模式 B: 商品搜索提取示例
from alibabacloud_imagesearch20201214.client import Client
from alibabacloud_imagesearch20201214.models import SearchItemRequest

def search_clothing_info(image_path):
    # 初始化 Client 逻辑...
    # 返回示例见下文 5.2 结构
    pass
```

### 5.2 商品搜索返回结构参考
```json
{
  "data": {
    "auctions": [
      {
        "result": {
          "title": "【官方推荐】日系简约白色圆领T恤",
          "categoryName": "上装/T恤",
          "subTitle": "全棉材质，透气舒适"
        }
      }
    ]
  },
  "success": true
}
```

### 5.3 文本向量化 (LangChain 风格)
```python
from langchain_community.embeddings import DashScopeEmbeddings

embeddings = DashScopeEmbeddings(
    model="text-embedding-v4",
    dashscope_api_key=os.environ["DASHSCOPE_API_KEY"]
)

vector = embeddings.embed_query("白色圆领T恤 休闲风")
```

### 5.4 大模型对话交互 (OpenAI SDK 兼容)
```python
import os
from openai import OpenAI

client = OpenAI(
    api_key=os.getenv("DASHSCOPE_API_KEY"),
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
)
completion = client.chat.completions.create(
    model="qwen-plus",
    messages=[{'role': 'system', 'content': 'You are a helpful assistant.'},
                {'role': 'user', 'content': '你是谁？'}],
    stream=True,
    stream_options={"include_usage": True}
)
for chunk in completion:
    print(chunk.model_dump_json())
```

### 5.5 图像识别理解 (Qwen-VL 示例)
```python
import os
from openai import OpenAI

client = OpenAI(
    api_key=os.getenv("DASHSCOPE_API_KEY"),
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
)
completion = client.chat.completions.create(
    model="qwen-vl-plus",
    messages=[{"role": "user","content": [
            {"type": "image_url",
             "image_url": {"url": "https://dashscope.oss-cn-beijing.aliyuncs.com/images/dog_and_girl.jpeg"}},
            {"type": "text", "text": "这是什么"},
            ]}]
)
print(completion.model_dump_json())
```

## 6. 非功能性需求
- **可扩展性**: 识别方案需解耦，便于未来接入更多视觉模型。
- **配置化**: 搜索过滤的相似度阈值（如 0.75）需在配置文件中可调。
- **安全性**: 敏感 API 凭证必须存储于 `.env` 文件中。

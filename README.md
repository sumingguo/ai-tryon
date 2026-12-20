# AI Try-On — 多模态 RAG 穿搭推荐与虚拟试衣后端

面向电商场景的 AI 穿搭/试衣后端服务：服饰图片语义入库 → 向量检索 → LLM 搭配推荐 → 虚拟试衣图/视频生成，全链路基于 **Python + FastAPI + LangChain/LangGraph + Milvus** 实现。

> 作者：苏明国 ｜ 2024.06–2026.07 在深圳市随你科技有限公司期间开发

## 功能概览

| 模块 | 说明 |
| :--- | :--- |
| 衣橱管理 `wardrobe` | 服饰图片上传 → 多模态模型识别（颜色/品类/风格/描述）→ `text-embedding-v4` 向量化写入 Milvus；支持人工修正后回写向量 |
| 穿搭推荐 `outfit` | `LangGraph` 工作流编排「意图理解 → 衣橱向量检索 → 天气/场景过滤 → LLM 生成搭配理由」 |
| 虚拟试衣 `tryon` | 用户衣橱单品 + 模特图 + 场景图 + 提示词 → 异步提交图像/视频生成任务（即梦 AI） |
| 场景配置 `ai_tryon_scene` | 场景库、提示词模板、权重配置，运营后台可维护 |
| 后台管理 | 基于 FastapiAdmin（FastAPI）搭建：系统/权限/日志/任务队列 |

## 技术栈

- **语言**：Python 3.9+（推荐 3.13）
- **框架**：FastAPI、SQLAlchemy(async)、LangGraph、LangChain
- **向量库**：Milvus（`FLOAT_VECTOR(1024)`，`User_Wardrobe` 集合）
- **大模型**：通义千问 `text-embedding-v4`（Embedding 1024 维）、`Qwen-VL`（多模态图像理解）、即梦 AI（图/视频生成）
- **数据库**：MySQL 5.7
- **部署**：Docker Compose（dev/stage/prod 三套环境）+ GitLab CI/CD

## 核心链路

```
用户上传服饰图
   └─ Qwen-VL 识别 → 结构化属性（颜色/品类/风格/描述）
        └─ text-embedding-v4 → 1024 维向量 → Milvus 入库
用户提问（如「下雨天去办公室怎么穿？」）
   └─ LangGraph: 意图理解 → 衣橱相似检索 → 天气/场景过滤 → LLM 生成搭配方案
        └─ 命中则推荐；未命中则把整套衣橱交给 LLM 兜底
选定方案 → 试衣/视频生成任务 → 返回结果
```

## 目录结构

```
FastapiAdmin/
├── backend/
│   ├── app/
│   │   ├── plugin/module_app/wardrobe/   # 衣橱：CRUD + Milvus 向量库 + 识别
│   │   ├── plugin/module_app/outfit/     # 穿搭推荐：LangGraph workflow.py
│   │   ├── plugin/module_app/tryon/      # 虚拟试衣
│   │   ├── plugin/module_ai/             # AI 对话/工具
│   │   └── core/milvus.py                # Milvus 连接与集合管理
│   └── sql/mysql/ai_tryon_tables.sql     # 表结构（schema only，无业务数据）
└── frontend/                              # 管理后台前端
docker-compose-milvus.yml                  # Milvus + etcd + MinIO 本地依赖
Dockerfile / docker-compose.*.yml          # 三环境部署
```

## 本地运行

```bash
# 1. 启动 Milvus 依赖（etcd + minio + milvus）
docker-compose -f docker-compose-milvus.yml up -d

# 2. 后端
cd FastapiAdmin/backend
pip install -r requirements.txt
cp env/.env.dev.example env/.env.dev   # 按需修改数据库/模型 Key
python main.py

# 3. 前端
cd FastapiAdmin/frontend
npm install && npm run dev
```

> 说明：本项目为脱敏后的展示版本，不含真实密钥、数据库数据与用户上传文件；`.env` 请按 `.env.*.example` 自行配置。

## 我负责的部分

- 后端整体架构设计与实现：衣橱入库、向量检索、穿搭推荐 LangGraph 工作流、试衣任务调度
- Milvus 集合设计与向量写入/检索（含 `_embed_text` 封装）
- 多模态识别链路（Qwen-VL 识别 → 结构化属性 → Embedding 回写）
- Docker 化与 GitLab CI/CD 多环境部署

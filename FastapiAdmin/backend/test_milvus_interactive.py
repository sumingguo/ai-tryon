"""
Milvus 向量召回交互式测试工具

功能：
- 支持输入中文查询文本
- 自动转换为向量进行召回
- 实时显示召回结果

使用方法：
python test_milvus_interactive.py
"""
import asyncio
import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from pymilvus import MilvusClient
from openai import AsyncOpenAI

# 配置
MILVUS_HOST = "localhost"
MILVUS_PORT = 19530
COLLECTION_NAME = "User_Wardrobe"
DASHSCOPE_API_KEY = "sk-********************************"


async def embed_text(text: str) -> list[float]:
    """使用 DashScope text-embedding-v4 生成向量"""
    client = AsyncOpenAI(
        api_key=DASHSCOPE_API_KEY,
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
    )
    completion = await client.embeddings.create(
        model="text-embedding-v4",
        input=text,
    )
    return completion.data[0].embedding


def connect_milvus():
    """连接 Milvus"""
    try:
        client = MilvusClient(uri=f"http://{MILVUS_HOST}:{MILVUS_PORT}")
        print(f"[OK] Milvus 连接成功: {MILVUS_HOST}:{MILVUS_PORT}")
        
        # 确保 collection 已加载到内存
        client.load_collection(collection_name=COLLECTION_NAME)
        print(f"[OK] Collection 已加载\n")
        
        return client
    except Exception as e:
        print(f"[ERROR] Milvus 连接失败: {e}")
        sys.exit(1)


async def search_by_text(client: MilvusClient, query_text: str, top_k: int = 5, user_id: int = None):
    """根据文本查询进行向量召回"""
    try:
        # 1. 生成查询向量
        print(f"\n正在生成向量...")
        query_vector = await embed_text(query_text)
        print(f"[OK] 向量生成成功 (维度: {len(query_vector)})")
        
        # 2. 执行向量搜索
        print(f"正在搜索...")
        search_params = {
            "metric_type": "COSINE",
            "params": {"nprobe": 10}
        }
        
        filter_expr = f"user_id == {user_id}" if user_id else ""
        
        results = client.search(
            collection_name=COLLECTION_NAME,
            data=[query_vector],
            limit=top_k,
            output_fields=["wardrobe_id", "user_id", "clothing_name", "category", 
                          "color", "style", "scene", "season", "tags", "description", "image_url"],
            search_params=search_params,
            filter=filter_expr
        )
        
        # 3. 显示结果
        print("\n" + "=" * 80)
        print(f"查询结果 (Top {top_k})".center(80))
        print("=" * 80)
        
        if not results or not results[0]:
            print("\n未找到匹配结果\n")
            return
        
        for idx, hit in enumerate(results[0], 1):
            entity = hit.get("entity", {})
            distance = hit.get("distance", 0)
            similarity = distance * 100  # COSINE 距离转相似度百分比
            
            print(f"\n第 {idx} 名 | 相似度: {similarity:.2f}%")
            print("-" * 80)
            print(f"  衣物ID: {entity.get('wardrobe_id')}")
            print(f"  名称: {entity.get('clothing_name')}")
            print(f"  分类: {entity.get('category')} | 颜色: {entity.get('color')} | 风格: {entity.get('style')}")
            print(f"  场景: {entity.get('scene')} | 季节: {entity.get('season')}")
            print(f"  标签: {entity.get('tags')}")
            print(f"  描述: {entity.get('description')}")
            print(f"  图片: {entity.get('image_url')}")
        
        print("\n" + "=" * 80 + "\n")
        
    except Exception as e:
        print(f"\n[ERROR] 搜索失败: {e}\n")
        import traceback
        traceback.print_exc()


async def show_stats(client: MilvusClient):
    """显示数据库统计信息"""
    try:
        stats = client.get_collection_stats(collection_name=COLLECTION_NAME)
        row_count = stats.get("row_count", 0)
        
        print("=" * 80)
        print(f"数据统计".center(80))
        print("=" * 80)
        print(f"Collection: {COLLECTION_NAME}")
        print(f"记录总数: {row_count} 条")
        
        if row_count > 0:
            # 查询示例数据
            results = client.query(
                collection_name=COLLECTION_NAME,
                filter="",
                output_fields=["wardrobe_id", "clothing_name", "category", "color", "style"],
                limit=10
            )
            
            print(f"\n所有衣物列表：")
            print("-" * 80)
            for idx, item in enumerate(results, 1):
                print(f"{idx}. ID={item.get('wardrobe_id')} | {item.get('clothing_name')} | "
                      f"{item.get('category')} | {item.get('color')} | {item.get('style')}")
        
        print("=" * 80 + "\n")
        return row_count > 0
        
    except Exception as e:
        print(f"[ERROR] 获取统计信息失败: {e}\n")
        return False


async def interactive_mode(client: MilvusClient):
    """交互式查询模式"""
    print("\n" + "=" * 80)
    print("交互式召回测试".center(80))
    print("=" * 80)
    print("\n使用说明：")
    print("  - 直接输入查询文本，如：蓝色、休闲衬衫、格子上衣等")
    print("  - 输入 'stats' 查看数据统计")
    print("  - 输入 'quit' 或 'exit' 退出程序")
    print("  - 按 Ctrl+C 也可退出\n")
    print("=" * 80 + "\n")
    
    while True:
        try:
            # 获取用户输入
            query = input("请输入查询文本 >>> ").strip()
            
            if not query:
                continue
            
            # 处理特殊命令
            if query.lower() in ['quit', 'exit', 'q']:
                print("\n再见！\n")
                break
            
            if query.lower() == 'stats':
                await show_stats(client)
                continue
            
            # 询问返回数量
            try:
                top_k_input = input("返回数量 (默认5) >>> ").strip()
                top_k = int(top_k_input) if top_k_input else 5
            except ValueError:
                top_k = 5
            
            # 执行搜索
            await search_by_text(client, query, top_k)
            
        except KeyboardInterrupt:
            print("\n\n程序已中断，再见！\n")
            break
        except Exception as e:
            print(f"\n[ERROR] 发生错误: {e}\n")


async def main():
    """主函数"""
    print("\n" + "=" * 80)
    print("Milvus 向量召回交互式测试工具".center(80))
    print("=" * 80 + "\n")
    
    # 连接 Milvus
    client = connect_milvus()
    
    # 显示数据统计
    has_data = await show_stats(client)
    
    if not has_data:
        print("[WARNING] 数据库中没有数据，请先添加衣物到衣橱\n")
        return
    
    # 进入交互模式
    await interactive_mode(client)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n程序已退出\n")

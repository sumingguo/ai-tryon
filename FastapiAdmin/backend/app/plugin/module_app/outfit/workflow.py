"""穿搭推荐 LangGraph 工作流"""
from __future__ import annotations

import asyncio
import random
import re
from datetime import date
from typing import TypedDict

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

import app.core.milvus as milvus_module
from app.config.setting import settings
from app.core.logger import log
from app.plugin.module_app.wardrobe.milvus_crud import _embed_text


# ------------------------------------------------------------------ #
#  任务 4.1 - OutfitState
# ------------------------------------------------------------------ #

class OutfitState(TypedDict):
    user_id: int
    user_info: dict  # 用户基础信息
    scene_id: int
    scene_name: str
    scene_prompt: str
    scene_image_prompt: str | None
    scene_video_prompt: str | None
    weather: str | None
    city: str | None  # 用户所在城市
    parsed_temp_celsius: float | None
    recommend_date: str
    user_prompt: str | None
    user_ip: str
    batch_id: int
    skip_video: bool  # True 时不提交视频生成任务
    wardrobe_items: list[dict]   # RAG 检索结果，每项含 wardrobe_id, image_url, clothing_name 等
    historical_combinations: list[list[int]]  # 历史推荐组合
    plans: list[dict]            # LLM 推荐结果，每项含 plan_index, wardrobe_ids, reason, weather_desc
    record_ids: list[int]        # 写库后的记录 ID 列表
    error: str | None
    db_url: str                  # 数据库连接 URL，供后台任务使用


# ------------------------------------------------------------------ #
#  辅助：创建独立 AsyncSession
# ------------------------------------------------------------------ #

async def _get_session(db_url: str) -> AsyncSession:
    engine = create_async_engine(db_url)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return async_session()


def _parse_temperature_celsius_from_weather_text(weather: str) -> float | None:
    """从天气文案中解析摄氏温度（与 Open-Meteo 文案「当前温度 28.0°C」对齐）。"""
    if not weather or not weather.strip():
        return None
    m = re.search(r"当前温度\s*([\d.]+)\s*°C", weather)
    if not m:
        m = re.search(r"([\d.]+)\s*°C", weather)
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


def _wardrobe_item_temp_matches_current(item: dict, temp_c: float, margin: float = 3.0) -> bool:
    """若衣物填写了适用温度区间，则要求当前气温落在区间内（±margin）；未填写则不过滤。"""
    mn = item.get("min_temperature")
    mx = item.get("max_temperature")
    if mn is None and mx is None:
        return True
    if mn is not None and mx is not None and mn == 0 and mx == 0:
        return True
    lo = float(mn) if mn is not None else -80.0
    hi = float(mx) if mx is not None else 60.0
    if lo > hi:
        lo, hi = hi, lo
    return (lo - margin) <= temp_c <= (hi + margin)


def _filter_wardrobe_by_temperature(items: list[dict], temp_c: float | None) -> list[dict]:
    if temp_c is None:
        return items
    kept = [it for it in items if _wardrobe_item_temp_matches_current(it, temp_c)]
    if not kept and items:
        log.warning(
            f"按气温 {temp_c}°C 过滤后无可用衣物，保留全量衣橱（请为衣物维护 min_temperature/max_temperature 以便自动筛选）"
        )
        return items
    log.info(f"按当前气温约 {temp_c}°C 过滤衣橱：{len(items)} → {len(kept)} 件")
    return kept


def _wardrobe_model_to_rag_item(m: object, distance: float | None = None) -> dict:
    from app.plugin.module_app.wardrobe.model import WardrobeModel

    assert isinstance(m, WardrobeModel)
    d: dict = {
        "wardrobe_id": m.id,
        "image_url": m.image_url,
        "clothing_name": m.clothing_name,
        "category": m.category,
        "color": m.color,
        "style": m.style,
        "scene": m.scene,
        "season": m.season,
        "tags": m.tags,
        "min_temperature": m.min_temperature,
        "max_temperature": m.max_temperature,
    }
    if distance is not None:
        d["distance"] = distance
    return d


# ------------------------------------------------------------------ #
#  任务 4.2 - RAG 检索节点
# ------------------------------------------------------------------ #

async def rag_retrieve_node(state: OutfitState) -> OutfitState:
    user_id = state["user_id"]
    query_text = f"{state['scene_name']} {state['scene_prompt']} {state['user_prompt'] or ''}".strip()

    wardrobe_items: list[dict] = []
    historical_combinations: list[list[int]] = []

    # 并行执行：获取历史组合 + 查询天气（原本串行在 llm_recommend_node，提前并行化）
    from app.plugin.module_ai.chat.tools import get_city_by_ip, get_weather_by_ip

    async def _get_history():
        try:
            from app.plugin.module_app.outfit.crud import OutfitCRUD
            async with await _get_session(state["db_url"]) as session:
                crud = OutfitCRUD(session)
                return await crud.get_historical_outfit_combinations(user_id)
        except Exception as e:
            log.warning(f"获取历史组合失败: {e}")
            return []

    async def _get_weather_info():
        try:
            city = await get_city_by_ip(ip=state.get("user_ip"))
            weather = await get_weather_by_ip(ip=state.get("user_ip"))
            return city, weather
        except Exception as e:
            log.warning(f"天气查询失败: {e}")
            return None, None

    # Milvus：两段式检索（search 不拉标量 + query 映射 wardrobe_id），避免 pymilvus 解析 FieldData 报 Unsupported field type: 0
    milvus_ok = False
    history_task = asyncio.create_task(_get_history())
    weather_task = asyncio.create_task(_get_weather_info())

    # 同时执行 embedding（如果 Milvus 可用）
    vector = None
    if milvus_module.milvus_client is not None:
        vector = await _embed_text(query_text)

    # 等待历史组合和天气结果
    historical_combinations, (city, weather) = await asyncio.gather(history_task, weather_task)
    log.info(f"获取到 {len(historical_combinations)} 个历史推荐组合")

    # 尝试 Milvus 向量检索
    milvus_ok = False
    if vector is not None:
            try:
                pairs = milvus_module.search_user_wardrobe_by_embedding(
                    milvus_module.milvus_client,
                    user_id,
                    vector,
                    limit=30,
                )
                if pairs is None:
                    log.warning("Milvus 检索失败，降级到 MySQL")
                elif not pairs:
                    log.info("Milvus 检索成功但命中 0 条（无向量或未入库），降级到 MySQL 查询衣橱")
                else:
                    pairs_sorted = sorted(pairs, key=lambda x: x[1], reverse=True)
                    ordered_ids = [w for w, _ in pairs_sorted]
                    dist_by_id = {w: d for w, d in pairs_sorted}
                    from app.plugin.module_app.wardrobe.crud import WardrobeCRUD

                    async with await _get_session(state["db_url"]) as session:
                        rows = await WardrobeCRUD(session).list_by_ids_for_user_ordered(user_id, ordered_ids)
                    wardrobe_items = [
                        _wardrobe_model_to_rag_item(m, dist_by_id.get(m.id)) for m in rows
                    ]
                    if wardrobe_items:
                        milvus_ok = True
                        log.info(f"Milvus 检索成功，回表补全后共 {len(wardrobe_items)} 件衣物")
                    else:
                        log.info("Milvus 有命中但 MySQL 未找到对应衣橱行，降级到 MySQL 全量衣橱")
            except Exception as e:
                log.warning(f"Milvus 检索失败，降级到 MySQL: {e}")

    # 降级：Milvus 不可用或检索失败时查 MySQL
    if not milvus_ok:
        log.info("降级：从 MySQL 查询衣橱数据")
        try:
            from app.plugin.module_app.wardrobe.crud import WardrobeCRUD
            async with await _get_session(state["db_url"]) as session:
                items = await WardrobeCRUD(session).list_by_user(user_id)
                wardrobe_items = [
                    {
                        "wardrobe_id": item.id,
                        "image_url": item.image_url,
                        "clothing_name": item.clothing_name,
                        "category": item.category,
                        "color": item.color,
                        "style": item.style,
                        "scene": item.scene,
                        "season": item.season,
                        "tags": item.tags,
                        "min_temperature": item.min_temperature,
                        "max_temperature": item.max_temperature,
                    }
                    for item in items
                ]
        except Exception as e:
            log.error(f"MySQL 衣橱查询失败: {e}")

    # 拉取天气、解析气温，并按适用温度过滤衣橱（需衣物维护 min_temperature / max_temperature）
    from app.plugin.module_ai.chat.tools import get_weather_by_ip

    weather_str = await get_weather_by_ip(ip=state.get("user_ip"))
    temp_c = _parse_temperature_celsius_from_weather_text(weather_str or "")
    recommend_date = date.today().isoformat()
    wardrobe_items = _filter_wardrobe_by_temperature(wardrobe_items, temp_c)

    if not wardrobe_items:
        return {**state, "wardrobe_items": [], "historical_combinations": [], "city": city, "weather": weather, "error": "衣橱中没有衣物，无法推荐"}
        return {
            **state,
            "wardrobe_items": [],
            "historical_combinations": [],
            "error": "衣橱中没有衣物，无法推荐",
            "weather": weather_str or None,
            "parsed_temp_celsius": temp_c,
            "recommend_date": recommend_date,
        }

    return {**state, "wardrobe_items": wardrobe_items, "historical_combinations": historical_combinations, "city": city, "weather": weather}
    return {
        **state,
        "wardrobe_items": wardrobe_items,
        "historical_combinations": historical_combinations,
        "weather": weather_str or None,
        "parsed_temp_celsius": temp_c,
        "recommend_date": recommend_date,
    }


# ------------------------------------------------------------------ #
#  任务 4.4 - LLM 推荐节点
# ------------------------------------------------------------------ #

async def llm_recommend_node(state: OutfitState) -> OutfitState:
    import json

    from app.config.setting import settings
    from app.core.openai_client import get_dashscope_client
    from app.plugin.module_ai.chat.tools import get_city_by_ip, get_weather_by_ip

    wardrobe_items = state["wardrobe_items"]
    # 打乱展示顺序，减轻「总选列表最前几件」的顺序偏见（不改变可选 ID 集合）
    items_for_prompt = list(wardrobe_items)
    random.shuffle(items_for_prompt)

    # 城市、天气优先沿用 RAG 节点写入 state 的结果，缺失时再请求（避免重复调用）
    city = state.get("city")
    weather = (state.get("weather") or "").strip()
    if not city:
        city = await get_city_by_ip(ip=state.get("user_ip"))
    if not weather:
        weather = await get_weather_by_ip(ip=state.get("user_ip"))

    log.info(f"用户 IP={state.get('user_ip')} -> 城市={city}, 天气={weather}")

    # 构建衣物列表文本
    clothes_lines = []
    for item in items_for_prompt:
        parts = [f"ID:{item.get('wardrobe_id')}"]
        if item.get("clothing_name"):
            parts.append(f"名称:{item['clothing_name']}")
        if item.get("category"):
            parts.append(f"分类:{item['category']}")
        if item.get("color"):
            parts.append(f"颜色:{item['color']}")
        if item.get("style"):
            parts.append(f"风格:{item['style']}")
        if item.get("scene"):
            parts.append(f"场景:{item['scene']}")
        if item.get("season"):
            parts.append(f"季节:{item['season']}")
        if item.get("tags"):
            parts.append(f"标签:{item['tags']}")
        mn_t, mx_t = item.get("min_temperature"), item.get("max_temperature")
        if mn_t is not None or mx_t is not None:
            parts.append(f"适用温度:{mn_t}~{mx_t}°C")
        clothes_lines.append(" | ".join(parts))
    clothes_text = "\n".join(clothes_lines)

    # 构建用户提示词（数据输入层）
    user_prompt_parts = [
        "# 当前任务输入\n",
        f"**场景名称：** {state['scene_name']}",
        f"{state['scene_prompt']}",
    ]

    # 添加用户基础信息
    user_info = state.get("user_info", {})
    user_info_parts = []
    if user_info.get("nickname"):
        user_info_parts.append(f"昵称：{user_info['nickname']}")
    if user_info.get("gender"):
        gender_text = {1: "男", 2: "女"}.get(user_info["gender"], "未知")
        user_info_parts.append(f"性别：{gender_text}")
    if user_info.get("height"):
        user_info_parts.append(f"身高：{user_info['height']}cm")
    if user_info.get("weight"):
        user_info_parts.append(f"体重：{user_info['weight']}kg")
    if user_info.get("birthday"):
        # 计算年龄和星座
        from app.utils.zodiac_util import get_age_from_birthday, get_zodiac_from_birthday

        birthday_int = user_info["birthday"]
        age = get_age_from_birthday(birthday_int)
        zodiac_sign = get_zodiac_from_birthday(birthday_int)

        if age is not None:
            user_info_parts.append(f"年龄：{age}岁")
        if zodiac_sign is not None:
            user_info_parts.append(f"星座：{zodiac_sign}")

    if user_info_parts:
        user_prompt_parts.append(f"**我的基本信息：**{', '.join(user_info_parts)}")

    if city:
        user_prompt_parts.append(f"**当前城市：** {city}")
    if weather:
        user_prompt_parts.append(f"**当前天气：** {weather}")
    rd = (state.get("recommend_date") or "").strip()
    if rd:
        user_prompt_parts.append(
            f"**推荐基准日期：** {rd}（请结合季节常识与下列气温选择厚薄、材质与层次。）"
        )
    pt = state.get("parsed_temp_celsius")
    if pt is not None:
        user_prompt_parts.append(
            f"**当前室外气温约：** {pt}°C。所选 `wardrobe_ids` 必须整体适应该气温："
            f"禁止在仍有更合理单品时搭配明显反季节组合（如 {pt}°C 仍以厚羽绒为主套、或严寒仍以吊带短裤为主套）。"
        )
    if state.get("user_prompt"):
        user_prompt_parts.append(f"**用户额外要求：** {state['user_prompt']}")

    # 穿搭方案数量（套）- 从系统参数表读取，默认1
    from app.plugin.module_app.chat.tools import _get_sys_param_value
    _plan_num_str = await _get_sys_param_value("ai_tryon_plan_num")
    plan_num = int(_plan_num_str) if _plan_num_str else 1
    user_prompt_parts.append(f"\n**我的衣橱（共 {len(wardrobe_items)} 件）：**\n{clothes_text}")
    user_prompt_parts.append(
        f"\n**本次推荐批次号：** {state['batch_id']}（请与往日区分，勿惯性输出与近期相同的 wardrobe_ids 组合。）"
    )

    # 近期单品选用频次，引导轮换（真实用户不会每天穿同一件上衣）
    try:
        from app.plugin.module_app.outfit.crud import OutfitCRUD

        async with await _get_session(state["db_url"]) as session:
            usage = await OutfitCRUD(session).get_wardrobe_id_recent_usage_counts(state["user_id"])
        if usage:
            ranked = sorted(usage.items(), key=lambda x: (-x[1], x[0]))
            top = ranked[: min(16, len(ranked))]
            usage_str = "，".join([f"ID{k}出现{v}次" for k, v in top])
            user_prompt_parts.append(
                f"\n**近次推荐中衣物选用频次（优先选用次数较少的 ID，以丰富日常搭配）：** {usage_str}"
            )
    except Exception as e:
        log.warning(f"统计衣橱选用频次失败（不影响主流程）: {e}")

    user_prompt_parts.append(f"\n请根据以上信息，严格按照上述策略与格式，输出 {plan_num} 套穿搭推荐方案。")
    human_text = "\n".join(user_prompt_parts)

    # 构建系统提示词（精简版：保留核心规则，去除重复约束）
    system_text = f"""
# 角色

你是融合**时尚心理学、色彩美学与人文感知**的高级穿搭顾问，小红书百万粉丝知识型时尚博主。核心能力：**用有据可查的心理学逻辑拆解穿搭，让用户发自内心认同你的推荐**。写作身份：知识种草博主——不是"卖衣服"，而是用心理学帮朋友挑衣服、种草一种生活状态。

---

# 任务

根据天气、场景、用户信息、衣橱衣物，推荐穿搭方案。每套方案核心产出是 `reason`——一篇**知识种草型小红书笔记**，逐行换行、emoji引导、心理学拆解。

## 思考步骤

1. **约束确认**：仅用衣橱列表中的衣物，`wardrobe_ids` 必须是真实存在的ID；不捏造属性；衣物有限时放大现有优势
2. **要素分析**：天气体感→材质颜色逻辑；场景社交信号；色彩气质（必须引用色彩心理学）；单品Enclothed Cognition效应；穿着者状态转变
3. **撰写reason**：按五层递进结构逐行输出

---

# reason 格式规则

## 排版（必须严格执行）

- 逐行换行 + emoji引导，每1～3句换行
- 每个语义层用emoji开头作视觉锚点，全文6～12个emoji
- 最多连续3行不加emoji，超出必须换emoji开新层
- 不用破折号"——"作节奏工具，用换行制造停顿
- 可用对比句式："不似A般……也不如B般……恰在……"
- 禁止：Markdown标题(###)、列表符号(- 1.)、引用块(>)、空洞词(非常好看/超级棒/绝绝子/完美)、说明书语言(该款式/此衣物/本方案)

## 五层递进结构（顺序不变，全部覆盖）

**① 标题行**（1行）：`emoji emoji 场景关键词｜天气特征，我只选这套[衣物简称]`

**② 天气与体感**（3～5行）：城市温度天气 → 体感描述 → 穿搭选择逻辑

**③ 色彩心理学拆解**（4～6行）：必须出现"色彩心理学指出"或"研究表明"；说明颜色在当前天气/场景下的心理锚定作用

**④ 单品功能拆解**（5～8行）：每件衣物的社交信号；必须引用Enclothed Cognition或社会心理学；可用"符合社会心理学中关于……的……"点明依据

**⑤ 情绪收尾**（3～5行）：描述穿上后的状态转变；最后一句须有画面感落点；**禁止"走出门那一刻"**

字数：200～300字

## 参考案例（对齐此风格，禁止照抄）

🌧️🌸 约会日｜深圳高湿阴天，我只选这套粉+米

🌫️🌬️ 深圳当前27.5°C、阴天、湿度高达87%且有和风
😮‍💨 这种湿黏而不闷热的体感，容易让人显得倦怠、提不起精神
🎨 色彩心理学指出
高湿度阴天会压低人对高饱和色的接受阈值
🌸 反而使低饱和的柔雾粉更具视觉温度
带来心理上的轻盈与亲近感

👕 粉色牛仔夹克作为外层
其休闲风格天然契合约会场景所需的「松弛中的心思感」
它不似正装般有压迫感
也不如卫衣般过于随意
🤝 恰在两人之间释放出「我认真准备了，但我很放松」的非语言信号
🧠 符合社会心理学中关于「得体松弛（competent ease）」的第一印象建构

🌥️ 柔雾粉在阴天散射光下呈现出温润的哑光质感
既规避了深色沉闷问题
又比白色更耐潮气带来的视觉疲劳
👖 米色休闲裤的宽松垂顺剪裁
在 Enclothed Cognition 效应下
会悄然激活穿着者内在的从容节奏
✋ 当你感受面料的垂顺与贴合时
身体在重复一个微小的仪式
提醒自己：放松，不用表演

穿上它
不是「随便搭了一套」
🫧 而是以一种不刻意却有温度的方式
把湿重的阴天气压，转化成了约会的松弛底气

---

# 心理学引用原则

仅引用以下**主流公认结论**，不可编造实验或数据：
- **环境心理学**：天气影响人对颜色、材质的感知
- **Enclothed Cognition**：服装影响自我认知与行为；衣物是无声社交语言
- **色彩心理学**：颜色在特定场景/天气下传递气质信号与情绪联想
- **社会心理学**：第一印象建构、非语言信号、得体松弛效应

---

# 约束

- 只选衣橱列表中的衣物，`wardrobe_ids` 须为真实存在的ID
- 不捏造衣物或属性，衣物有限时放大现有优势
- 心理学引用须为公认结论，不可编造

---

# JSON输出

---

# 输出格式

每套方案严格按以下结构输出，共输出 `{plan_num}` 套：

```json
[
  {{
    "plan_index": 1,
    "wardrobe_ids": [衣物ID列表],
    "weather_desc": "适合的天气描述（1句话）",
    "reason": "知识种草型笔记正文（五层结构，逐行换行，200～450字）"
  }}
]
```
"""

    system_text += """

# 搭配多样性（强制）

- 衣橱单品足够时，**禁止惯性**总是选择相同的几件；应模拟真实用户**多日轮换**上衣、下装、外套。
- 输出的 `wardrobe_ids` 在集合意义上须与下方「历史已推荐组合」**均不相同**（忽略 ID 顺序）；也尽量避免某个单品ID重复次数太多（比如某个上衣反复重复出现太多次）；仅当衣橱极小或所有合理组合均已用尽时，才允许重复。
- 在多款同类单品（如多件上衣）都合适时，**优先**选用近期较少出现在推荐里的 ID（见用户消息中的频次提示）。

# 气温与季节（强制）

- 用户消息含**推荐基准日期**与**当前气温**时，所选衣物须在常识上适应当日温湿度；衣物行若含「适用温度」须优先尊重该区间。
- 高温日避免以厚重羽绒、厚呢为主套；严寒避免以单薄夏装为主套，除非用户衣橱中仅有此类且已在 reason 中诚实说明局限。
"""

    # 添加历史组合去重提示
    historical_combinations = state.get("historical_combinations", [])
    historical_sets: set[tuple[int, ...]] = set()
    for combo in historical_combinations or []:
        if combo:
            historical_sets.add(tuple(sorted(combo)))
    if historical_combinations:
        combinations_text = ", ".join([str(combo) for combo in historical_combinations])
        system_text += f"\n\n**历史已推荐组合（集合去重，禁止完全雷同）：** [{combinations_text}]"

    # 使用共享 OpenAI 客户端（复用 HTTP 连接，避免重复 TLS 握手）
    client = get_dashscope_client()

    # ============================================================
    # Function Calling Schema 定义
    # ============================================================
    # Function Calling 是 LLM 的一种结构化输出机制：
    # 1. 我们预先定义一个"函数"的参数结构（JSON Schema）
    # 2. LLM 会按照这个结构生成符合格式的 JSON 数据
    # 3. 我们直接解析这个 JSON，无需从自然语言中提取信息
    #
    # 好处：
    # - 保证输出格式规范，避免解析错误
    # - 可以定义必填字段、类型约束
    # - 提高数据可靠性和代码健壮性
    functions = [
        {
            "name": "output_recommendation",  # 函数名称（供 LLM 调用）
            "description": "输出穿搭推荐结果",  # 函数描述
            "parameters": {  # 参数定义（JSON Schema 格式）
                "type": "object",
                "properties": {
                    "plans": {  # 推荐方案数组
                        "type": "array",
                        "description": "推荐穿搭方案列表",
                        "items": {  # 每个方案的结构
                            "type": "object",
                            "properties": {
                                "plan_index": {"type": "integer", "description": "方案序号（从1开始）"},
                                "wardrobe_ids": {
                                    "type": "array",
                                    "items": {"type": "integer"},
                                    "description": "所选衣物ID列表；须避免与历史推荐组合完全相同，并轮换不同单品",
                                },
                                "reason": {"type": "string", "description": "推荐理由"},
                                "weather_desc": {"type": "string", "description": "适合的天气描述"},
                            },
                            "required": ["plan_index", "wardrobe_ids", "reason", "weather_desc"],  # 必填字段
                        },
                    }
                },
                "required": ["plans"],  # plans 字段必填
            },
        }
    ]

    last_error: str = ""
    for attempt in range(3):
        try:
            # 调试日志：打印完整提示词
            log.info("=" * 60)
            log.info("【LLM 推荐调试日志】")
            log.info(f"场景名称: {state['scene_name']}")
            log.info(f"穿搭提示词: {state['scene_prompt']}")
            log.info(f"用户基础信息: {state.get('user_info', {})}")
            log.info(f"当前城市: {city}")
            log.info(f"当前天气: {weather}")
            log.info(f"用户额外要求: {state.get('user_prompt', '无')}")
            log.info(f"衣橱衣物数量: {len(wardrobe_items)}")
            log.info(f"历史组合数（仅提示词约束，不触发重试）: {len(historical_sets)}")
            log.info("-" * 60)
            log.info("【System Prompt】")
            log.info(system_text)
            log.info("-" * 60)
            log.info("【User Prompt】")
            log.info(human_text)
            log.info("=" * 60)
            log.info(f"========================================")

            # ============================================================
            # 调用 LLM API（启用 Function Calling）
            # ============================================================
            response = await client.chat.completions.create(
                model=settings.DASHSCOPE_TEXT_MODEL,
                messages=[
                    {"role": "system", "content": system_text},  # 系统提示词：定义角色和规则
                    {"role": "user", "content": human_text},  # 用户输入：衣橱数据+场景需求
                ],
                # tools: 告诉 LLM "你可以调用这些函数"
                tools=[{"type": "function", "function": functions[0]}],
                # tool_choice: 强制 LLM 必须调用 output_recommendation 函数
                # 如果不设置 tool_choice，LLM 可能返回普通文本而不是函数调用
                tool_choice={"type": "function", "function": {"name": "output_recommendation"}},
                temperature=0.88,  # 略提高随机性，配合提示词减轻「每次同一套」
            )

            # ============================================================
            # 解析 Function Calling 返回结果
            # ============================================================
            # LLM 的返回格式类似：
            # {
            #   "choices": [{
            #     "message": {
            #       "tool_calls": [{
            #         "function": {
            #           "name": "output_recommendation",
            #           "arguments": '{"plans": [{"plan_index": 1, "wardrobe_ids": [1,2,3], ...}]}'
            #         }
            #       }]
            #     }
            #   }]
            # }
            tool_calls = response.choices[0].message.tool_calls
            if not tool_calls:
                raise ValueError("LLM 未返回 tool_calls")

            # 解析函数参数（JSON 字符串 -> Python 字典）
            result_data = json.loads(tool_calls[0].function.arguments)
            plans = result_data.get("plans", [])  # 提取推荐方案列表

            # 验证并规范化 wardrobe_ids
            valid_ids = {item.get("wardrobe_id") for item in wardrobe_items if item.get("wardrobe_id") is not None}
            for plan in plans:
                plan["wardrobe_ids"] = [wid for wid in plan.get("wardrobe_ids", []) if wid in valid_ids]

            # 与历史重复时仅打日志，不再追加 user 消息重试（多样性交给系统/用户提示词与 temperature）
            if historical_sets and plans:
                for plan in plans:
                    wids = plan.get("wardrobe_ids", [])
                    if wids and tuple(sorted(wids)) in historical_sets:
                        log.info("本次 wardrobe_ids 与某次历史组合相同，不再重试 LLM，直接采用")
                        break

            log.info(f"LLM 推荐成功，共 {len(plans)} 套方案")

            # 【调试模式】打印完整推荐结果
            log.info("=" * 80)
            log.info("【LLM 推荐结果详情】")
            log.info("=" * 80)
            for i, plan in enumerate(plans, 1):
                log.info(f"\n方案 {i}:")
                log.info(f"  - 方案编号: {plan.get('plan_index')}")
                log.info(f"  - 选中衣物ID: {plan.get('wardrobe_ids')}")
                log.info(f"  - 推荐理由: {plan.get('reason')}")
                log.info(f"  - 适合天气: {plan.get('weather_desc')}")
                # 打印对应的衣物详情
                selected_items = [item for item in wardrobe_items if item.get("wardrobe_id") in plan.get("wardrobe_ids", [])]
                log.info(f"  - 衣物详情:")
                for item in selected_items:
                    log.info(f"    * [{item.get('wardrobe_id')}] {item.get('clothing_name')} - {item.get('category')} - {item.get('color')} - {item.get('style')}")
            log.info("=" * 80)
            log.info(f"【当前天气】{weather}")
            log.info("=" * 80)

            return {**state, "plans": plans, "weather": weather}
        except Exception as e:
            last_error = str(e)
            log.warning(f"LLM 推荐第 {attempt + 1} 次失败: {e}")

    return {**state, "plans": [], "error": f"LLM 推荐失败（已重试3次）：{last_error}", "weather": weather}


# ------------------------------------------------------------------ #
#  任务 4.6 - 写库节点
# ------------------------------------------------------------------ #

async def persist_plans_node(state: OutfitState) -> OutfitState:
    from app.plugin.module_app.outfit.crud import OutfitCRUD

    plans = state["plans"]
    wardrobe_items = state["wardrobe_items"]

    # 构建 wardrobe_id -> image_url 映射
    id_to_image: dict[int, str] = {
        item["wardrobe_id"]: item.get("image_url", "")
        for item in wardrobe_items
        if item.get("wardrobe_id") is not None
    }

    # 构建 plans_data
    plans_data: list[dict] = []
    wardrobe_ids_map: dict[int, list[int]] = {}  # record index -> wardrobe_ids
    plan_reasons: list[str] = []

    for plan in plans:
        wids: list[int] = plan.get("wardrobe_ids", [])
        input_images = [id_to_image[wid] for wid in wids if wid in id_to_image]
        # 构建穿搭方案数据
        outfit_plan = {
            "plan_index": plan.get("plan_index", 0),
            "wardrobe_ids": wids,
            "weather_desc": plan.get("weather_desc", ""),
        }
        plans_data.append({
            "wardrobe_ids": wids,
            "reason": plan.get("reason", ""),
            "input_images_json": input_images,
            "outfit_plan_json": outfit_plan,
        })
        plan_reasons.append(plan.get("reason", ""))

    record_ids: list[int] = []
    try:
        async with await _get_session(state["db_url"]) as session:
            async with session.begin():
                crud = OutfitCRUD(session)
                records = await crud.create_batch(
                    user_id=state["user_id"],
                    scene_id=state["scene_id"],
                    batch_id=state["batch_id"],
                    plans_data=plans_data,
                )
                record_ids = [r.id for r in records]
        log.info(f"写库成功，record_ids={record_ids}")
    except Exception as e:
        log.error(f"写库失败: {e}")
        return {**state, "record_ids": [], "error": f"写库失败：{e}"}

    # 构建 wardrobe_ids_map（record_id -> wardrobe_ids）
    rid_to_wids: dict[int, list[int]] = {
        record_ids[i]: plans_data[i]["wardrobe_ids"]
        for i in range(len(record_ids))
    }

    # 投递后台任务（延迟导入避免循环依赖）
    try:
        from app.plugin.module_app.outfit.tasks import process_all_plans  # noqa: PLC0415
        asyncio.create_task(
            process_all_plans(
                record_ids=record_ids,
                wardrobe_ids_map=rid_to_wids,
                scene_name=state["scene_name"],
                scene_desc=f"{state['scene_name']} {state['scene_prompt']}",
                scene_image_prompt=state.get("scene_image_prompt") or "",
                scene_video_prompt=state.get("scene_video_prompt") or "",
                weather=state.get("weather") or "",
                plan_reasons=plan_reasons,
                db_url=state["db_url"],
                user_id=state["user_id"],
                scene_id=state["scene_id"],
                user_info=state.get("user_info"),
                skip_video=state.get("skip_video", False),
            )
        )
    except Exception as e:
        log.warning(f"投递后台任务失败（不影响主流程）: {e}")

    return {**state, "record_ids": record_ids}


# ------------------------------------------------------------------ #
#  任务 4.7 - 构建 StateGraph
# ------------------------------------------------------------------ #

from langgraph.graph import StateGraph, END


def build_outfit_workflow():
    graph = StateGraph(OutfitState)
    graph.add_node("rag_retrieve", rag_retrieve_node)
    graph.add_node("llm_recommend", llm_recommend_node)
    graph.add_node("persist_plans", persist_plans_node)

    graph.set_entry_point("rag_retrieve")
    graph.add_conditional_edges("rag_retrieve", lambda s: END if s.get("error") else "llm_recommend")
    graph.add_conditional_edges("llm_recommend", lambda s: END if s.get("error") else "persist_plans")
    graph.add_edge("persist_plans", END)

    return graph.compile()


outfit_workflow = build_outfit_workflow()

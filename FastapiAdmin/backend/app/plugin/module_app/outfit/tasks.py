"""穿搭推荐异步后台任务"""
import asyncio
import json
import random
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.config.setting import settings
from app.core.logger import log
from app.plugin.module_app.outfit.crud import OutfitCRUD
from app.plugin.module_app.tryon.service import generate_tryon_image, generate_tryon_video
from app.plugin.module_app.wardrobe.model import WardrobeModel
from app.utils.qiniu_fetch_util import sync_image_url_to_qiniu


async def _make_session(db_url: str) -> AsyncSession:
    engine = create_async_engine(db_url)
    factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return factory()


# 数据库写法：`[随机背景：甲/乙/丙]` → 服务端每次随机择一（生图模型不会自己「随机」）
_RANDOM_BRACKET_PATTERN = re.compile(r"\[随机[^\]：]+[：:]([^\]]+)\]")


def _compose_scene_image_prompt(scene_image_prompt: str) -> str:
    """
    将数据库中的生图场景文案展开为单次请求用语。

    约定（可选）：用三个英文分号 `;;;` 分隔——
    - 第 1 段：稳定主语义（任务/约束/场景母题），每次必带；
    - 第 2 段及以后：变体池，每次随机选其中 **一条** 拼在主语义后，增加画面多样性。

    不含 `;;;` 时与原行为一致，整段作为场景补充。
    """
    raw = (scene_image_prompt or "").strip()
    if not raw or ";;;" not in raw:
        return raw
    chunks = [c.strip() for c in raw.split(";;;") if c.strip()]
    if not chunks:
        return raw
    if len(chunks) == 1:
        return chunks[0]
    picked = random.choice(chunks[1:])
    return f"{chunks[0]} {picked}".strip()


def _substitute_user_avatar_phrase(user_info: dict | None, has_body_image: bool) -> str:
    if has_body_image:
        return "人物：保持面部特征/体型比例/肤色/发型与图1完全一致，不得美化变形。服装：严格还原款式/颜色/图案/剪裁，保留印花Logo，服装贴合人体，无漂浮错位，无穿模，面料自然垂坠，领口袖口腰线与皮肤过渡自然，全身搭配完整展示。"
    if user_info:
        parts: list[str] = []
        if user_info.get("gender"):
            parts.append({1: "男性", 2: "女性"}.get(user_info["gender"], "人物"))
        if user_info.get("height"):
            parts.append(f"身高约{user_info['height']}cm")
        if user_info.get("weight"):
            parts.append(f"体重约{user_info['weight']}kg")
        if parts:
            return "模特为" + "、".join(parts) + "的全身人像"
    return "生成与推荐衣物风格匹配的全身模特形象"


def _expand_random_brackets(text: str) -> str:
    def _pick_options(blob: str) -> str:
        opts = [s.strip() for s in blob.split("/") if s.strip()]
        return random.choice(opts) if opts else blob

    def _repl(m: re.Match[str]) -> str:
        return _pick_options(m.group(1))

    return _RANDOM_BRACKET_PATTERN.sub(_repl, text)


def _pick_preset_pool_entry(
    stripped: str,
    *,
    log_label: str,
    exclude_preset_id: str | None = None,
) -> tuple[str, str | None]:
    """
    从 JSON preset_pool（或 variants）加权随机选一条，返回 (text, id)。
    条目的 `id` 用于与生图/视频另一 JSON 对齐；无 id 或非 JSON 池则为 None。

    exclude_preset_id：若给出且在池中存在其它可选项，则**不选**该 id（避免与上一次生成相同）；
    排除后若无候选则回退为全量池。
    """
    if not stripped.startswith("{"):
        return stripped, None
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError:
        return stripped, None
    if not isinstance(data, dict):
        return stripped, None

    pool = data.get("preset_pool")
    if pool is None:
        pool = data.get("variants")
    if not isinstance(pool, list):
        return stripped, None

    if not pool:
        fb = (data.get("fallback") or data.get("legacy_prompt") or "").strip()
        if fb:
            log.warning(f"{log_label} preset_pool 为空，已使用 fallback")
            return fb, None
        log.warning(f"{log_label} JSON 中 preset_pool 为空且无 fallback，整段将被忽略")
        return "", None

    entries: list[tuple[str, float, str | None]] = []
    top_weights = data.get("weights")
    for i, item in enumerate(pool):
        text_piece = ""
        w = 1.0
        entry_id: str | None = None
        if isinstance(item, str):
            text_piece = item.strip()
        elif isinstance(item, dict):
            text_piece = (item.get("text") or item.get("prompt") or "").strip()
            rid = item.get("id")
            if rid is not None:
                entry_id = str(rid).strip() or None
            if item.get("weight") is not None:
                try:
                    w = float(item["weight"])
                except (TypeError, ValueError):
                    w = 1.0
        if not text_piece:
            continue
        if isinstance(top_weights, list) and i < len(top_weights):
            try:
                w = float(top_weights[i])
            except (TypeError, ValueError):
                pass
        entries.append((text_piece, max(w, 0.0), entry_id))

    if not entries:
        fb = (data.get("fallback") or "").strip()
        return (fb, None) if fb else ("", None)

    if exclude_preset_id and exclude_preset_id.strip():
        ex = exclude_preset_id.strip()
        filtered = [e for e in entries if e[2] is None or str(e[2]).strip() != ex]
        if filtered:
            entries = filtered
            log.info(f"{log_label} 排除上次 scene_preset_id={ex!r}，剩余 {len(entries)} 条候选")
        else:
            log.warning(f"{log_label} 排除 {ex!r} 后无候选，回退为全量池")

    indices = list(range(len(entries)))
    w_use = [entries[j][1] for j in indices]
    if sum(w_use) <= 0:
        w_use = [1.0] * len(entries)
    chosen_i = random.choices(indices, weights=w_use, k=1)[0]
    text, _, eid = entries[chosen_i]
    log.info(
        f"{log_label} preset_pool 命中一条（共 {len(entries)} 条候选），id={eid!r}，预览: {text[:100]}..."
    )
    return text, eid


def _preset_pool_pick_text(raw: str, *, log_label: str, exclude_preset_id: str | None = None) -> str:
    """
    若 raw 为 JSON 且含 preset_pool（或 variants），则从中加权随机选 **一整段** 文案；
    否则返回 strip 后的 raw（走轴随机等旧逻辑）。

    JSON 示例见 finalize_scene_image_prompt 文档。
    """
    text, _ = _pick_preset_pool_entry(
        (raw or "").strip(), log_label=log_label, exclude_preset_id=exclude_preset_id
    )
    return text


def _preset_pool_text_by_id(raw: str, preset_id: str, *, log_label: str) -> str | None:
    """在视频（或另一）JSON 的 preset_pool 中按相同 id 取 text；找不到返回 None。"""
    stripped = (raw or "").strip()
    if not stripped.startswith("{") or not (preset_id or "").strip():
        return None
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    pool = data.get("preset_pool")
    if pool is None:
        pool = data.get("variants")
    if not isinstance(pool, list):
        return None
    want = str(preset_id).strip()
    for item in pool:
        if not isinstance(item, dict):
            continue
        rid = item.get("id")
        if rid is None or str(rid).strip() != want:
            continue
        t = (item.get("text") or item.get("prompt") or "").strip()
        if t:
            log.info(f"{log_label} 按 id={want!r} 选取 preset（与生图对齐）")
            return t
    return None


def _apply_scene_prompt_finalize(
    picked_fragment: str,
    user_info: dict | None,
    has_body_image: bool,
    *,
    wardrobe_combo_video_phrase: str,
) -> str:
    """对已从池中选中的一段文案做占位符替换与 `;;;` 组合。"""
    raw = picked_fragment
    phrase = _substitute_user_avatar_phrase(user_info, has_body_image)
    raw = raw.replace("[用户形象]", phrase)
    raw = raw.replace("[用户衣柜衣物组合]", wardrobe_combo_video_phrase)
    raw = raw.replace("[衣物材质]", "人物身上所穿衣物的面料与质感")
    raw = _expand_random_brackets(raw)
    raw = re.sub(r"\s+", " ", raw).strip()
    return _compose_scene_image_prompt(raw)


def _finalize_scene_prompt_core(
    scene_prompt: str,
    user_info: dict | None,
    has_body_image: bool,
    *,
    wardrobe_combo_video_phrase: str,
    log_label: str,
) -> str:
    picked_text, _ = _pick_preset_pool_entry((scene_prompt or "").strip(), log_label=log_label)
    return _apply_scene_prompt_finalize(
        picked_text,
        user_info,
        has_body_image,
        wardrobe_combo_video_phrase=wardrobe_combo_video_phrase,
    )


def finalize_scene_image_prompt(
    scene_image_prompt: str,
    user_info: dict | None,
    has_body_image: bool,
) -> str:
    """
    L1/L2 场景文案终稿（试穿任务约束由 L0 base_prompt 负责）。

    **方式 A — JSON 大模版 preset_pool（推荐，避免背景/光影/视角乱配）**
    `image_prompt` 存合法 JSON，顶层字段：
    - `preset_pool`（或 `variants`）：数组，每项为 **一整段连贯中文**，或 `{"id":"data1","text":"...","weight":2}`。
    - 若条目含 **`id`**（如 `data1`），与 `video_prompt` 同结构 JSON 中 **相同 id** 的条目会在一次穿搭任务内 **成对使用**（生图随机到 data3 则视频也用 data3）。
    - `weights`（可选）：与 `preset_pool` 等长的数字数组，与各项一一对应权重（可与单项 `weight` 叠加逻辑：单项优先）。
    - `fallback` / `legacy_prompt`（可选）：`preset_pool` 为空时的回退字符串。

    每次请求在池中 **加权随机选一条** 整段；推荐任务会 **排除与上一批相同的 `id`**（读 `ai_tryon_history.outfit_plan_json.scene_preset_id`），避免连续两次抽到同一套 preset。再替换 `[用户形象]` 等，并对段内 `[随机…]` 做轴随机。

    **方式 B — 纯文本**
    仍支持 `[随机背景：a/b]`、`;;;` 变体池等旧行为。
    """
    return _finalize_scene_prompt_core(
        scene_image_prompt,
        user_info,
        has_body_image,
        wardrobe_combo_video_phrase="将图2及之后各图所示衣物按搭配方案完整上身，层次与比例真实自然",
        log_label="[outfit task] 生图",
    )


def finalize_scene_video_prompt(
    scene_video_prompt: str,
    user_info: dict | None,
    has_body_image: bool,
) -> str:
    """
    视频场景文案终稿（与生图同源处理）。

    占位符（库表 `video_prompt` / 场景配置）：`[用户形象]`、`[用户衣柜衣物组合]`、`[衣物材质]`、
    `[随机xxx：选项甲/选项乙]`（斜杠分隔，每次随机一项）。亦支持 JSON `preset_pool` 与 `;;;` 变体池，见 `finalize_scene_image_prompt`。

    注意：推荐任务后台 `process_outfit_plan` 会按生图选中的 **`preset_pool[].id`** 选取视频 JSON 同 id 条目，避免图/视频随机不一致；
    本函数单独调用时仍为池内加权随机。
    """
    return _finalize_scene_prompt_core(
        scene_video_prompt,
        user_info,
        has_body_image,
        wardrobe_combo_video_phrase="完整展示已穿搭衣物的动态、垂坠与材质细节",
        log_label="[outfit task] 视频",
    )


async def process_outfit_plan(
    record_id: int,
    wardrobe_ids: list[int],
    scene_name: str,
    scene_desc: str,
    scene_image_prompt: str,
    scene_video_prompt: str,
    weather: str,
    plan_reason: str,
    db_url: str,
    user_info: dict | None = None,
    skip_video: bool = False,
    max_image_retries: int = 2,
    max_video_retries: int = 2,
    *,
    image_preset_picked: tuple[str, str | None] | None = None,
) -> None:
    """
    处理单个穿搭方案：生成效果图后再根据效果图生成视频。

    流程：
    1. 查询衣橱图片
    2. 生成试衣效果图（失败重试）
    3. 效果图生成成功后，提交视频生成任务（失败重试）
    4. 更新数据库状态
    """
    session = await _make_session(db_url)
    try:
        # 1. 查询 wardrobe_ids 对应的 image_url 列表
        result = await session.execute(
            select(WardrobeModel).where(WardrobeModel.id.in_(wardrobe_ids))
        )
        items = result.scalars().all()
        wardrobe_image_urls = [item.image_url for item in items if item.image_url]

        # 2. 构建完整图片列表：用户形象照 + 衣橱衣物
        image_urls = []
        
        # 如果用户有形象照，优先放在第一张
        if user_info and user_info.get("body_image_url"):
            image_urls.append(user_info["body_image_url"])
            log.info(f"[outfit task] record_id={record_id} 使用用户形象照: {user_info['body_image_url']}")
        
        # 添加衣橱衣物图片
        image_urls.extend(wardrobe_image_urls)
        
        if not image_urls:
            log.warning(f"[outfit task] record_id={record_id} 无有效图片，跳过")
            await OutfitCRUD(session).update_image_result(
                record_id, None, {"error": "无有效图片"}
            )
            await session.commit()
            return

        has_body = bool(user_info and user_info.get("body_image_url"))

        # 2. 检查是否启用生成效果图
        if not settings.OUTFIT_IMAGE_ENABLE:
            log.info(f"[outfit task] record_id={record_id} 穿搭效果图生成已关闭，跳过生图和生视频")
            return

        # 生图 preset：批次级已选定时直接用；否则单机回退为加权随机（无排除）
        stripped_img = (scene_image_prompt or "").strip()
        if image_preset_picked is not None:
            picked_img_fragment, scene_preset_id = image_preset_picked
        else:
            picked_img_fragment, scene_preset_id = _pick_preset_pool_entry(
                stripped_img, log_label="[outfit task] 生图"
            )
        if scene_preset_id:
            try:
                await OutfitCRUD(session).merge_outfit_plan_json(
                    record_id, {"scene_preset_id": scene_preset_id}
                )
                await session.commit()
            except Exception as e:
                log.warning(f"[outfit task] record_id={record_id} 写回 scene_preset_id 失败: {e}")

        scene_part = _apply_scene_prompt_finalize(
            picked_img_fragment,
            user_info,
            has_body,
            wardrobe_combo_video_phrase="将图2及之后各图所示衣物按搭配方案完整上身，层次与比例真实自然",
        )

        # 3. 生成试衣效果图（支持重试）
        image_url = None
        last_image_error = ""
        for attempt in range(1, max_image_retries + 1):
            try:
                user_info_str = ""
                if user_info:
                    parts = []
                    gender = int(user_info.get("gender") or 0)
                    gender_text = {1: "男性", 2: "女性"}.get(gender, "未知性别")
                    parts.append(f"性别：{gender_text}")
                    if user_info.get("height"):
                        parts.append(f"身高：{int(user_info['height'])}cm")
                    if user_info.get("weight"):
                        parts.append(f"体重：{int(user_info['weight'])}kg")
                    if user_info.get("bmi"):
                        parts.append(f"BMI：{user_info['bmi']}")
                    if user_info.get("birthday"):
                        parts.append(f"生日：{user_info['birthday']}")
                    if parts:
                        user_info_str = "用户信息：" + ", ".join(parts) + "。"

                # 优化后的提示词：更自然、更具体
                base_prompt = f"请将图2及后续图片中的服装或配饰穿搭到图1人物身上。若图1为服装图，自动生成与服装调性匹配的模特。"
                suffix_bits: list[str] = []
                if (weather or "").strip():
                    suffix_bits.append((weather or "").strip().rstrip("。"))
                if (user_info_str or "").strip():
                    suffix_bits.append((user_info_str or "").strip().rstrip("。"))
                if suffix_bits:
                    image_prompt = f"{base_prompt} {scene_part}。" + "。".join(suffix_bits) + "。"
                else:
                    image_prompt = f"{base_prompt} {scene_part}。"
                log.info(f"[outfit task] record_id={record_id} 生图完整提示词: {image_prompt}")
                image_url, raw = await generate_tryon_image(
                    images=image_urls,
                    prompt=image_prompt,
                )

                persisted_image_url = image_url
                if settings.QINIU_ACCESS_KEY and settings.QINIU_SECRET_KEY and settings.QINIU_BUCKET_NAME:
                    success, qiniu_result = await sync_image_url_to_qiniu(image_url, record_id)
                    if success:
                        persisted_image_url = qiniu_result
                        log.info(f"[outfit task] record_id={record_id} 图片URL已同步到七牛云: {persisted_image_url}")
                    else:
                        log.warning(f"[outfit task] record_id={record_id} 图片URL同步到七牛云失败: {qiniu_result}，保留原临时URL")

                await OutfitCRUD(session).update_image_result(record_id, persisted_image_url, raw)
                await session.commit()
                log.info(f"[outfit task] record_id={record_id} 效果图生成成功: {persisted_image_url}")
                break
            except Exception as e:
                last_image_error = str(e)
                log.warning(f"[outfit task] record_id={record_id} 效果图第{attempt}次失败: {e}")
                if attempt < max_image_retries:
                    await asyncio.sleep(2)  # 重试前等待

        if not image_url:
            log.error(f"[outfit task] record_id={record_id} 效果图生成失败（已重试{max_image_retries}次）: {last_image_error}")
            try:
                await OutfitCRUD(session).update_image_failed(record_id, last_image_error)
                await session.commit()
            except Exception as e:
                log.warning(f"[outfit task] record_id={record_id} 更新图片失败状态异常: {e}")
            return

        if skip_video:
            log.info(f"[outfit task] record_id={record_id} skip_video=True，跳过视频任务")
            return

        # 3. 根据效果图提交视频生成任务（支持重试）
        video_submitted = False
        # 4. 检查是否启用生成视频
        if not settings.OUTFIT_VIDEO_ENABLE:
            log.info(f"[outfit task] record_id={record_id} 穿搭视频生成已关闭，跳过生视频")
            return

        # 视频 preset：与生图同 id 对齐；整段任务只选一次，重试提交视频不重新抽签
        stripped_vid = (scene_video_prompt or "").strip()
        if scene_preset_id:
            picked_vid_fragment = _preset_pool_text_by_id(
                stripped_vid, scene_preset_id, log_label="[outfit task] 视频"
            )
            if not picked_vid_fragment:
                log.warning(
                    f"[outfit task] record_id={record_id} 视频 preset_pool 无 id={scene_preset_id!r}，回退加权随机"
                )
                picked_vid_fragment = _preset_pool_pick_text(
                    stripped_vid, log_label="[outfit task] 视频"
                )
        else:
            picked_vid_fragment = _preset_pool_pick_text(
                stripped_vid, log_label="[outfit task] 视频"
            )
        vp = _apply_scene_prompt_finalize(
            picked_vid_fragment,
            user_info,
            has_body,
            wardrobe_combo_video_phrase="完整展示已穿搭衣物的动态、垂坠与材质细节",
        )

        # 5. 根据效果图提交视频生成任务（支持重试）
        last_video_error = ""
        for attempt in range(1, max_video_retries + 1):
            try:
                w = (weather or "").strip().rstrip("。")
                if vp:
                    video_prompt = f"{w}。{vp}" if w else vp
                else:
                    fb = f"模特展示{scene_desc}穿搭效果，缓缓转身，自然流畅"
                    video_prompt = f"{w}。{fb}" if w else fb
                log.info(f"[outfit task] record_id={record_id} 生视频完整提示词: {video_prompt}")
                task_id, _status, _raw = await generate_tryon_video(
                    image_url=image_url,
                    prompt=video_prompt,
                )
                await OutfitCRUD(session).update_video_task(record_id, task_id)
                await session.commit()
                log.info(f"[outfit task] record_id={record_id} 视频任务提交成功: task_id={task_id}")
                video_submitted = True
                break
            except Exception as e:
                last_video_error = str(e)
                log.warning(f"[outfit task] record_id={record_id} 视频任务第{attempt}次失败: {e}")
                if attempt < max_video_retries:
                    await asyncio.sleep(3)

        if not video_submitted and last_video_error:
            log.error(
                f"[outfit task] record_id={record_id} 视频任务提交失败（已重试{max_video_retries}次）: {last_video_error}"
            )
            try:
                await OutfitCRUD(session).update_video_result_by_id(
                    record_id, None, "failed", {"submit_error": last_video_error}
                )
                await session.commit()
            except Exception:
                pass

    finally:
        await session.close()


async def process_all_plans(
    record_ids: list[int],
    wardrobe_ids_map: dict[int, list[int]],
    scene_name: str,
    scene_desc: str,
    scene_image_prompt: str,
    scene_video_prompt: str,
    weather: str,
    plan_reasons: list[str],
    db_url: str,
    user_id: int,
    scene_id: int,
    user_info: dict | None = None,
    skip_video: bool = False,
) -> None:
    """并发处理所有穿搭方案（同一批次共用一次生图 preset 选择，且与上一批不同 id）。"""
    image_preset_picked: tuple[str, str | None] | None = None
    if settings.OUTFIT_IMAGE_ENABLE and record_ids:
        read_session = await _make_session(db_url)
        try:
            last_pid = await OutfitCRUD(read_session).get_last_scene_preset_id(user_id, scene_id)
            stripped_img = (scene_image_prompt or "").strip()
            image_preset_picked = _pick_preset_pool_entry(
                stripped_img,
                log_label="[outfit task] 生图(batch)",
                exclude_preset_id=last_pid,
            )
            log.info(
                f"[outfit task] 批次共用 image preset id={image_preset_picked[1]!r} "
                f"(上次={last_pid!r})"
            )
        finally:
            await read_session.close()

    tasks = [
        process_outfit_plan(
            record_id=record_id,
            wardrobe_ids=wardrobe_ids_map.get(record_id, []),
            scene_name=scene_name,
            scene_desc=scene_desc,
            scene_image_prompt=scene_image_prompt,
            scene_video_prompt=scene_video_prompt,
            weather=weather,
            plan_reason=plan_reasons[i] if i < len(plan_reasons) else "",
            db_url=db_url,
            user_info=user_info,
            skip_video=skip_video,
            image_preset_picked=image_preset_picked,
        )
        for i, record_id in enumerate(record_ids)
    ]

    results = await asyncio.gather(*tasks, return_exceptions=True)

    for record_id, result in zip(record_ids, results):
        if isinstance(result, Exception):
            log.error(f"[outfit task] record_id={record_id} 任务异常: {result}")
        else:
            log.info(f"[outfit task] record_id={record_id} 任务完成")

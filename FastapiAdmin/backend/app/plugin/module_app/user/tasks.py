"""用户图像处理异步任务"""
import asyncio
import base64
import json
import uuid
from datetime import datetime

import httpx
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.config.setting import settings
from app.core.logger import log
from app.plugin.module_app.common.service import CommonService

# ARK API 配置
ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
IMAGE_GEN_MODEL = "doubao-seedream-5-0-260128"

# 体型照美化：ai_user.gender — 1 男 / 2 女 / 0 或 NULL 视为未知（走默认分支）
USER_BODY_BEAUTIFY_PROMPT_FEMALE = """将图中人物进行高质量人像精修，背景替换为纯色 #F6F6F6，
保留人物的原始发型、服装与姿态不变，
对人物外貌进行以下美化处理：

【脸型】（强制修改，最高优先级）
无论原图人物是方脸、圆脸、国字脸、宽下颌、宽颧骨或任何脸型，
最终输出必须将脸型调整为标准瓜子脸：
- 下颌角强制收窄，消除方形下颌与突出颧骨
- 下巴拉长微尖，形成自然流畅的尖下巴轮廓
- 面部整体纵向拉长，横向收窄，最终比例接近1:1.5（宽高比）
- 脸型参考：额头自然，颧骨内收，下半脸收窄成倒三角形收尾
- 修改效果必须自然真实，皮肤贴合骨骼过渡，无变形感

【皮肤】
皮肤均匀细腻，毛孔收细，必须痘印与瑕疵消除，
肤色自然白皙通透，面部高光区域（额头、鼻梁、颧骨）
呈现健康光泽感，整体皮肤质感类似高端商业棚拍修图风格。

【五官与妆容】
眉毛修整为细致流畅的弓形眉，颜色自然；
眼睛放大增亮，带美瞳清晰有神，眼白干净；
眼线细腻流畅，眼尾微微上扬；
睫毛浓密纤长，根根分明；
嘴唇饱满圆润，唇色清透粉润；
整体妆容风格参考韩系精致网红妆，精致但不夸张。

【身材】
身材纤细，腰线收紧，呈现自然S型曲线，
四肢比例修长，整体视觉效果偏向纤细清瘦。

【整体风格】
最终效果参考：韩系高端写真馆精修风格，
清透白皙，精致自然，商业级人像质感，
非卡通、非插画风格，保持真实人物面部特征与相貌，
脸型必须为瓜子脸，不得保留原图脸型。"""

USER_BODY_BEAUTIFY_PROMPT_MALE = """从原始照片中精准抠出人物主体，保持人物可辨识的五官与气质，背景替换为纯色 #F6F6F6。
对男性进行自然、克制的人像优化，整体风格接近高端男士形象照与商业修图，要求真实、干净、无明显「女性化」或网红妆感：

【轮廓与脸型】
在保留男性骨骼感的前提下修饰脸型：下颌线清晰、轮廓利落，可适当收紧双颊与下颌，避免瓜子脸、尖下巴、过度削脸等女性化比例；颧骨与眉骨自然，禁止改成网红小脸。

【皮肤】
皮肤质感真实：均匀肤色、淡化痘印与暗沉、适度控油哑光或自然光泽，保留毛孔与细微纹理，拒绝过度磨皮、瓷白或粉嫩妆感。

【五官】
眉形干净有型、略粗或自然平眉，避免细弯眉；眼型有神即可，禁止夸张眼线、浓密假睫毛、美瞳浓妆；鼻型挺直自然；嘴唇润泽有血色，避免饱满嘟嘟唇与艳丽唇色。

【须发】
保留原有胡须形态（如有）；仅整理边缘与密度观感，不强行去须；头发蓬松有型、发丝清晰，避免过度柔顺「女团发」。

【身材】
肩宽与体态挺拔，腰腹适度收紧，肌肉线条自然；避免过度纤瘦、S 曲线或拉长四肢等女性化身形处理。

【光影】
光线立体硬朗或柔和均可，但需符合男士棚拍/街拍质感，画面清晰通透。

【最终要求】
高清、真实、自然，不改变人物身份，不产生畸形；整体为「精修后的同一位男性」，而非女性化美颜。"""


def _body_beautify_prompt_for_gender(gender: int | None) -> str:
    """gender: ai_user 字段 0 未知 / 1 男 / 2 女。未知时沿用女性向提示（与历史单一路径兼容）。"""
    if gender == 1:
        return USER_BODY_BEAUTIFY_PROMPT_MALE
    if gender == 2:
        return USER_BODY_BEAUTIFY_PROMPT_FEMALE
    return USER_BODY_BEAUTIFY_PROMPT_FEMALE


async def _make_session(db_url: str) -> AsyncSession:
    """创建数据库会话"""
    engine = create_async_engine(db_url)
    factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return factory()


def _get_ark_headers() -> dict:
    """获取 ARK API 请求头"""
    api_key = getattr(settings, "ARK_API_KEY", "")
    if not api_key:
        raise ValueError("ARK_API_KEY 未配置")
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }


async def _download_image_as_base64(image_url: str) -> str:
    """下载图片并转为 base64"""
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            resp = await client.get(image_url)
            resp.raise_for_status()
        except Exception as e:
            log.error(f"[user_image_task] 图片下载失败: {e}")
            raise

    content_type = resp.headers.get("content-type", "image/png").split(";")[0].strip()
    b64 = base64.b64encode(resp.content).decode("utf-8")
    return f"data:{content_type};base64,{b64}"


async def _call_ark_image_process(
    original_image_url: str,
    prompt: str = "",
    size: str = "2K",
    max_retries: int = 2,
) -> tuple[str, dict]:
    """
    调用豆包 API 处理图片

    Returns:
        (processed_image_url, raw_response)
    """
    last_error = ""
    for attempt in range(1, max_retries + 1):
        try:
            # 将图片转为 base64
            image_b64 = await _download_image_as_base64(original_image_url)

            payload = {
                "model": IMAGE_GEN_MODEL,
                "prompt": prompt,
                "image": [image_b64],  # 注意：这里是数组
                "sequential_image_generation": "disabled",
                "size": size,
                "output_format": "png",
                "watermark": False,
            }

            async with httpx.AsyncClient(timeout=120.0) as client:
                resp = await client.post(
                    f"{ARK_BASE_URL}/images/generations",
                    headers=_get_ark_headers(),
                    json=payload,
                )
                resp.raise_for_status()

            data = resp.json()
            image_url = data["data"][0]["url"]
            log.info(f"[user_image_task] ARK API 调用成功: {image_url}")
            return image_url, data

        except Exception as e:
            last_error = str(e)
            log.warning(f"[user_image_task] ARK API 第{attempt}次调用失败: {e}")
            if attempt < max_retries:
                await asyncio.sleep(2)  # 重试前等待

    raise RuntimeError(f"ARK API 调用失败（已重试{max_retries}次）: {last_error}")


async def _upload_to_qiniu(image_url: str) -> str:
    """
    从 URL 下载图片并上传到七牛云

    Returns:
        七牛云上的文件访问 URL
    """
    # 1. 下载图片
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.get(image_url)
        resp.raise_for_status()
        file_content = resp.content

    # 2. 生成七牛云 key
    key = f"uploads/img/user_body/{datetime.now().strftime('%Y/%m/%d')}/{uuid.uuid4().hex}.png"
    safe_filename = f"{uuid.uuid4().hex}.png"

    # 3. 委托 CommonService 上传（统一使用 HTTPS）
    file_url = await CommonService._upload_bytes_to_qiniu(
        file_content=file_content,
        key=key,
        safe_filename=safe_filename,
        origin_filename=safe_filename,
        mime_type="image/png",
    )
    log.info(f"[user_image_task] 七牛云上传成功: {file_url}")
    return file_url


async def process_user_body_image(
    user_id: int,
    original_image_url: str,
    process_record_id: int,
    db_url: str,
) -> None:
    """
    处理用户体型图片的异步任务

    流程：
    1. 调用 ARK API 美化图片
    2. 上传到七牛云
    3. 更新用户表的 body_image_url
    4. 更新 ai_image_process 表的处理结果
    """
    # 导入需要在函数内部进行，避免循环导入
    from app.plugin.module_app.user.model import AiImageProcessModel, AiUserModel

    session = await _make_session(db_url)

    try:
        # 0. 读取用户性别，用于选择美化提示词（1 男 / 2 女 / 其它→女性向默认）
        gender_row = await session.execute(select(AiUserModel.gender).where(AiUserModel.id == user_id))
        gender = gender_row.scalar_one_or_none()
        beautify_prompt = _body_beautify_prompt_for_gender(gender)
        if gender == 1:
            gender_label = "男"
        elif gender == 2:
            gender_label = "女"
        else:
            gender_label = "未知(使用女性向默认)"
        log.info(f"[user_image_task] user_id={user_id} 性别={gender_label} (raw={gender})")

        # 1. 更新处理状态为"处理中"
        await session.execute(
            update(AiImageProcessModel)
            .where(AiImageProcessModel.id == process_record_id)
            .values(process_status=1)  # 处理中
        )
        await session.commit()
        log.info(f"[user_image_task] user_id={user_id} 开始处理图片")

        # 2. 调用 ARK API 处理图片
        processed_url, raw_response = await _call_ark_image_process(
            original_image_url=original_image_url,
            prompt=beautify_prompt,
            size="2K",
        )

        # 3. 上传到七牛云
        qiniu_url = await _upload_to_qiniu(processed_url)

        # 4. 更新用户表的 body_image_url
        await session.execute(
            update(AiUserModel)
            .where(AiUserModel.id == user_id)
            .values(body_image_url=qiniu_url, updated_time=datetime.now())
        )

        # 5. 更新处理记录为成功
        await session.execute(
            update(AiImageProcessModel)
            .where(AiImageProcessModel.id == process_record_id)
            .values(
                processed_image_url=qiniu_url,
                process_status=2,  # 处理成功
                result_json=json.dumps(raw_response, ensure_ascii=False),
                updated_time=datetime.now(),
            )
        )

        await session.commit()
        log.info(f"[user_image_task] user_id={user_id} 图片处理成功: {qiniu_url}")

    except Exception as e:
        log.error(f"[user_image_task] user_id={user_id} 图片处理失败: {e}")

        # 更新处理记录为失败
        try:
            await session.execute(
                update(AiImageProcessModel)
                .where(AiImageProcessModel.id == process_record_id)
                .values(
                    process_status=3,  # 处理失败
                    error_msg=str(e),
                    updated_time=datetime.now(),
                )
            )
            await session.commit()
        except Exception as update_error:
            log.error(f"[user_image_task] 更新失败状态失败: {update_error}")

    finally:
        await session.close()

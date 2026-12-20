"""穿搭推荐定时任务：轮询视频生成状态"""
import asyncio

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.config.setting import settings
from app.core.logger import log
from app.plugin.module_app.outfit.crud import OutfitCRUD
from app.plugin.module_app.tryon.service import query_video_task
from app.utils.qiniu_fetch_util import sync_video_url_to_qiniu

_TERMINAL_STATUSES = {"succeeded", "failed", "cancelled", "expired"}


async def poll_video_status() -> None:
    """轮询 video_status='running' 的记录，查询豆包 API 并写库"""
    db_url = settings.DB_URI
    async_url = db_url.replace("mysql+pymysql://", "mysql+asyncmy://", 1)

    engine = create_async_engine(async_url)
    factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    session: AsyncSession = factory()

    try:
        crud = OutfitCRUD(session)
        records = await crud.list_running_video()
        log.info(f"[outfit scheduler] 发现 {len(records)} 条 running 视频记录")

        for record in records:
            task_id: str | None = record.video_task_id
            if not task_id:
                continue
            try:
                result = await query_video_task(task_id)
                status: str = result["status"]
                if status in _TERMINAL_STATUSES:
                    video_url = result.get("video_url")
                    raw = result.get("raw", {})

                    persisted_video_url = video_url
                    if video_url and settings.QINIU_ACCESS_KEY and settings.QINIU_SECRET_KEY and settings.QINIU_BUCKET_NAME:
                        success, qiniu_result = await sync_video_url_to_qiniu(video_url, record.id)
                        if success:
                            persisted_video_url = qiniu_result
                            log.info(f"[outfit scheduler] record_id={record.id} 视频URL已同步到七牛云: {persisted_video_url}")
                        else:
                            log.warning(f"[outfit scheduler] record_id={record.id} 视频URL同步到七牛云失败: {qiniu_result}，保留原临时URL")

                    await crud.update_video_result_by_id(record.id, persisted_video_url, status, raw)
                    await session.commit()
                    log.info(
                        f"[outfit scheduler] task_id={task_id} 终态={status}，已写库 video_url={persisted_video_url}"
                    )
            except Exception as e:
                log.error(
                    f"[outfit scheduler] task_id={task_id} 查询/更新失败: {e}",
                    exc_info=True,
                )
    finally:
        await session.close()
        await engine.dispose()


def register_outfit_scheduler() -> None:
    """向 APScheduler 注册视频状态轮询任务（每 30 秒执行一次）"""
    from apscheduler.triggers.interval import IntervalTrigger

    from app.core.ap_scheduler import scheduler

    scheduler.add_job(
        poll_video_status,
        trigger=IntervalTrigger(seconds=30),
        id="outfit_video_poller",
        replace_existing=True,
    )
    log.info("[outfit scheduler] outfit_video_poller 已注册，间隔 30 秒")

"""文字内容 CRUD"""
from sqlalchemy import and_, select

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.module_system.notice.model import NoticeModel


class NoticeCRUD:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_type(self, notice_type: str) -> NoticeModel | None:
        result = await self.db.execute(
            select(NoticeModel).where(
                and_(
                    NoticeModel.notice_type == notice_type,
                    NoticeModel.status == "0",
                )
            )
        )
        return result.scalars().first()

    async def get_all_enabled(self) -> list[NoticeModel]:
        result = await self.db.execute(
            select(NoticeModel).where(NoticeModel.status == "0")
        )
        return list(result.scalars().all())

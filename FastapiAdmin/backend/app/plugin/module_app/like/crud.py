"""用户点赞 CRUD"""
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..tryon.model import TryonHistoryModel
from .model import UserLikeModel


class UserLikeCRUD:

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_existing(
        self, user_id: int, target_id: int, like_type: str
    ) -> UserLikeModel | None:
        """查询用户对某目标的点赞记录（包含已取消的）"""
        result = await self.db.execute(
            select(UserLikeModel).where(
                UserLikeModel.user_id == user_id,
                UserLikeModel.target_id == target_id,
                UserLikeModel.like_type == like_type,
            )
        )
        return result.scalars().first()

    async def like(
        self, user_id: int, target_id: int, like_type: str
    ) -> tuple[UserLikeModel, bool]:
        """
        点赞或取消点赞。

        - 若记录不存在：创建 status=1（点赞）的记录，返回 liked=True
        - 若记录存在且 status=1（已点赞）：改为 status=0（取消），返回 liked=False
        - 若记录存在且 status=0（已取消）：改为 status=1（点赞），返回 liked=True

        Returns:
            (obj, liked): obj 为最新记录，liked 为操作后是否处于点赞状态
        """
        now = datetime.now()
        existing = await self.get_existing(user_id, target_id, like_type)

        if existing is None:
            # 新增点赞记录
            obj = UserLikeModel(
                user_id=user_id,
                target_id=target_id,
                like_type=like_type,
                status=1,
                created_id=user_id,
                updated_id=user_id,
                created_time=now,
                updated_time=now,
            )
            self.db.add(obj)
            await self.db.flush()
            await self.db.refresh(obj)
            return obj, True

        if existing.status == 1:
            # 已点赞 -> 取消
            await self.db.execute(
                update(UserLikeModel)
                .where(UserLikeModel.id == existing.id)
                .values(status=0, updated_time=now, updated_id=user_id)
            )
            await self.db.flush()
            existing.status = 0
            return existing, False
        else:
            # 已取消 -> 点赞
            await self.db.execute(
                update(UserLikeModel)
                .where(UserLikeModel.id == existing.id)
                .values(status=1, updated_time=now, updated_id=user_id)
            )
            await self.db.flush()
            existing.status = 1
            return existing, True

    async def list_by_user_page(
        self,
        user_id: int,
        like_type: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[dict], int]:
        """
        分页查询用户点赞列表（关联 ai_tryon_history 表）。

        仅返回 status=1（当前点赞）的记录。
        """
        # 基础条件：当前用户 + 点赞状态
        base_conditions = [
            UserLikeModel.user_id == user_id,
            UserLikeModel.status == 1,
        ]
        if like_type:
            base_conditions.append(UserLikeModel.like_type == like_type)

        # 统计总数
        total_result = await self.db.execute(
            select(func.count()).select_from(UserLikeModel).where(*base_conditions)
        )
        total = total_result.scalar() or 0

        # 分页查询点赞记录
        like_subquery = (
            select(UserLikeModel.id)
            .where(*base_conditions)
            .order_by(UserLikeModel.created_time.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .subquery()
        )

        # 关联 ai_tryon_history，取 image_result_url、video_result_url、description
        result = await self.db.execute(
            select(
                UserLikeModel,
                TryonHistoryModel.image_result_url,
                TryonHistoryModel.video_result_url,
                TryonHistoryModel.description,
            )
            .outerjoin(
                TryonHistoryModel,
                TryonHistoryModel.id == UserLikeModel.target_id,
            )
            .where(UserLikeModel.id.in_(select(like_subquery)))
            .order_by(UserLikeModel.created_time.desc())
        )
        rows = result.all()

        items = []
        for row in rows:
            like_obj = row[0]
            image_result_url = row[1]
            video_result_url = row[2]
            description = row[3]
            items.append({
                "id": like_obj.id,
                "uuid": like_obj.uuid,
                "target_id": like_obj.target_id,
                "like_type": like_obj.like_type,
                "status": like_obj.status,
                "created_time": like_obj.created_time,
                "image_result_url": image_result_url,
                "video_result_url": video_result_url,
                "description": description,
            })

        return items, total

    async def check_liked(
        self, user_id: int, target_id: int, like_type: str
    ) -> bool:
        """检查用户是否已点赞某目标"""
        result = await self.db.execute(
            select(UserLikeModel).where(
                UserLikeModel.user_id == user_id,
                UserLikeModel.target_id == target_id,
                UserLikeModel.like_type == like_type,
                UserLikeModel.status == 1,
            )
        )
        return result.scalars().first() is not None

    async def count_likes_by_user(self, user_id: int) -> int:
        """查询用户的点赞总数（status=1）"""
        result = await self.db.execute(
            select(func.count()).select_from(UserLikeModel).where(
                UserLikeModel.user_id == user_id,
                UserLikeModel.status == 1,
            )
        )
        return result.scalar() or 0

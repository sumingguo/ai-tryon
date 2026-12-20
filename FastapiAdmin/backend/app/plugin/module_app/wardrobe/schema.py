"""衣橱 Schema"""
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.validator import DateTimeStr


class WardrobeUploadSchema(BaseModel):
    """上传衣物图片请求（AI异步识别，先入库后后台处理）"""

    image_url: str = Field(..., max_length=500, description="已上传的衣物图片URL")
    category: str = Field(..., max_length=50, description="指定分类(上装/下装/鞋履/配饰等)")


class WardrobeCreateSchema(BaseModel):
    """新增衣物（user_id 由 token 注入）"""

    image_url: str = Field(..., max_length=500, description="衣物图片URL")
    clothing_name: str = Field(..., max_length=200, description="衣物名称")
    category: str | None = Field(None, max_length=50, description="分类(上装/下装/鞋履/配饰)")
    color: str | None = Field(None, max_length=50, description="颜色")
    style: str | None = Field(None, max_length=100, description="风格")
    scene: str | None = Field(None, max_length=100, description="适用场景")
    season: str | None = Field(None, max_length=50, description="适用季节")
    min_temperature: float | None = Field(None, description="最低适用温度")
    max_temperature: float | None = Field(None, description="最高适用温度")
    tags: str | None = Field(None, max_length=500, description="标签(逗号分隔)")
    description: str | None = Field(None, description="备注")
    weight: int = Field(0, description="排序权重")
    status: int = Field(0, description="状态(0:待处理 1:处理中 2:识别成功 3:识别失败)")


class WardrobeUpdateSchema(BaseModel):
    """更新衣物（不传或为空则不更新对应字段）"""

    image_url: str | None = Field(None, max_length=500, description="衣物图片URL")
    clothing_name: str | None = Field(None, max_length=200, description="衣物名称")
    category: str | None = Field(None, max_length=50, description="分类(上装/下装/鞋履/配饰)")
    color: str | None = Field(None, max_length=50, description="颜色")
    style: str | None = Field(None, max_length=100, description="风格")
    scene: str | None = Field(None, max_length=100, description="适用场景")
    season: str | None = Field(None, max_length=50, description="适用季节")
    min_temperature: float | None = Field(None, description="最低适用温度")
    max_temperature: float | None = Field(None, description="最高适用温度")
    tags: str | None = Field(None, max_length=500, description="标签(逗号分隔)")
    description: str | None = Field(None, description="备注")
    weight: int | None = Field(None, description="排序权重")
    status: int | None = Field(None, description="状态(0:待处理 1:处理中 2:识别成功 3:识别失败)")

    @model_validator(mode="after")
    def filter_empty_fields(self) -> "WardrobeUpdateSchema":
        """过滤掉空字符串和 None 值，只保留有实际值的字段"""
        data = self.model_dump(exclude_unset=True)
        filtered = {k: v for k, v in data.items() if v is not None and v != ""}
        for key in filtered:
            object.__setattr__(self, key, filtered[key])
        return self


class WardrobeOutSchema(BaseModel):
    """衣物响应"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="衣物ID")
    user_id: int = Field(description="用户ID")
    image_url: str = Field(description="衣物图片URL")
    clothing_name: str = Field(description="衣物名称")
    category: str | None = Field(None, description="分类")
    color: str | None = Field(None, description="颜色")
    style: str | None = Field(None, description="风格")
    scene: str | None = Field(None, description="适用场景")
    season: str | None = Field(None, description="适用季节")
    min_temperature: float | None = Field(None, description="最低适用温度")
    max_temperature: float | None = Field(None, description="最高适用温度")
    tags: str | None = Field(None, description="标签")
    description: str | None = Field(None, description="备注")
    status: int = Field(description="状态(0:待处理 1:处理中 2:识别成功 3:识别失败)")
    weight: int = Field(description="排序")
    created_time: DateTimeStr | None = Field(None, description="创建时间")


class WardrobeListSchema(BaseModel):
    """衣橱列表分页响应"""

    items: list[WardrobeOutSchema] = Field(default_factory=list, description="衣物列表")
    total: int = Field(description="总数")
    page: int = Field(description="当前页")
    page_size: int = Field(description="每页数量")


class WardrobeRecognizeOutSchema(BaseModel):
    """AI 识别结果（供前端预览确认）"""

    clothing_name: str | None = Field(None, description="衣物名称")
    category: str | None = Field(None, description="分类")
    color: str | None = Field(None, description="颜色")
    style: str | None = Field(None, description="风格")
    scene: str | None = Field(None, description="适用场景")
    season: str | None = Field(None, description="适用季节")
    min_temperature: float | None = Field(None, description="最低适用温度")
    max_temperature: float | None = Field(None, description="最高适用温度")
    tags: str | None = Field(None, description="标签")
    description: str | None = Field(None, description="详细描述")

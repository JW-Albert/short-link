"""
資料庫模型定義
使用 SQLModel 結合 SQLAlchemy 與 Pydantic
"""
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field, Column, DateTime, UniqueConstraint
from sqlalchemy import func
from pydantic import HttpUrl, field_validator
import secrets
import string


class ShortLinkBase(SQLModel):
    """短網址基礎模型"""
    short_code: str = Field(
        index=True,
        max_length=64,
        description="短碼（唯一）"
    )
    long_url: str = Field(
        max_length=2048,
        description="原始長網址"
    )
    created_by_ip: Optional[str] = Field(
        default=None,
        max_length=45,
        description="建立者 IP 位址"
    )


class ShortLink(ShortLinkBase, table=True):
    """短網址資料表模型"""
    __tablename__ = "shortlinks"
    __table_args__ = (
        UniqueConstraint("short_code", name="unique_short_code"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime, server_default=func.now())
    )
    visit_count: int = Field(default=0, description="訪問次數")
    last_accessed_at: Optional[datetime] = Field(
        default=None,
        description="最後訪問時間"
    )


class ShortLinkCreate(ShortLinkBase):
    """建立短網址請求模型"""
    custom_code: Optional[str] = Field(
        default=None,
        max_length=64,
        description="自定義短碼（選填）"
    )

    @field_validator('custom_code')
    @classmethod
    def validate_custom_code(cls, v):
        """驗證自定義短碼格式"""
        if v is None:
            return v
        
        # 檢查長度
        if len(v) < 3 or len(v) > 64:
            raise ValueError("短碼長度必須介於 3 到 64 字元之間")
        
        # 只允許字母、數字、底線、連字號
        allowed_chars = string.ascii_letters + string.digits + '_-'
        if not all(c in allowed_chars for c in v):
            raise ValueError("短碼只能包含字母、數字、底線(_)和連字號(-)")
        
        # 檢查保留字
        reserved_words = {'admin', 'api', 'static', 'docs', 'redoc', 'openapi', 'favicon.ico'}
        if v.lower() in reserved_words:
            raise ValueError(f"短碼 '{v}' 為系統保留字，無法使用")
        
        return v

    @field_validator('long_url')
    @classmethod
    def validate_long_url(cls, v):
        """驗證長網址格式"""
        if not v:
            raise ValueError("長網址不能為空")
        
        # 檢查長度
        if len(v) > 2048:
            raise ValueError("長網址不能超過 2048 字元")
        
        # 檢查 scheme（必須為 http 或 https）
        v_lower = v.lower().strip()
        if not (v_lower.startswith('http://') or v_lower.startswith('https://')):
            raise ValueError("網址必須以 http:// 或 https:// 開頭")
        
        # 阻擋危險的 scheme
        dangerous_schemes = ['data:', 'javascript:', 'vbscript:', 'file:', 'about:']
        for scheme in dangerous_schemes:
            if v_lower.startswith(scheme):
                raise ValueError(f"不允許的網址格式：{scheme}")
        
        return v


class ShortLinkResponse(SQLModel):
    """短網址回應模型"""
    status: str = "success"
    message: str = "短網址建立成功"
    data: dict = Field(
        default_factory=lambda: {
            "short_code": "",
            "short_url": "",
            "long_url": ""
        }
    )


class ErrorResponse(SQLModel):
    """錯誤回應模型"""
    status: str = "error"
    message: str


def generate_short_code(length: int = 8) -> str:
    """
    自動生成短碼
    
    Args:
        length: 短碼長度（預設 8）
    
    Returns:
        隨機生成的短碼字串
    """
    alphabet = string.ascii_letters + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(length))


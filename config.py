"""
應用程式設定
使用 pydantic-settings 從環境變數載入設定
"""
from pydantic_settings import BaseSettings
from typing import Optional
import os


class Settings(BaseSettings):
    """應用程式設定"""
    # 資料庫
    database_url: str = os.getenv(
        "DATABASE_URL",
        "sqlite:///./shortlink.db"
    )
    
    # 管理介面
    admin_username: str = os.getenv("ADMIN_USERNAME", "admin")
    admin_password: str = os.getenv("ADMIN_PASSWORD", "change_me_in_production")
    secret_key: str = os.getenv("SECRET_KEY", "change_this_to_a_random_secret_key_min_32_chars")
    csrf_secret_key: str = os.getenv("CSRF_SECRET_KEY", "change_this_to_another_random_secret_key")
    
    # 安全設定
    allowed_domains: Optional[str] = os.getenv("ALLOWED_DOMAINS", "")
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "10"))
    
    # Logging
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    
    # 外部網址（用於 Cloudflare Tunnel 等反向代理）
    # 例如：https://link.jw-albert.tw
    base_url: str = os.getenv("BASE_URL", "http://localhost:8000")
    
    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()


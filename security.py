"""
安全相關函式：認證、CSRF、Rate Limiting、URL 驗證
"""
from datetime import datetime, timedelta
from typing import Optional, Dict
from collections import defaultdict
from urllib.parse import urlparse
from jose import JWTError, jwt
from passlib.context import CryptContext
from itsdangerous import URLSafeTimedSerializer
import logging

from config import settings

logger = logging.getLogger(__name__)

# 密碼雜湊上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# CSRF Token 序列化器
csrf_serializer = URLSafeTimedSerializer(settings.csrf_secret_key)

# Rate Limiting：使用簡單的記憶體 token bucket
# 生產環境建議使用 Redis
_rate_limit_store: Dict[str, list] = defaultdict(list)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    驗證密碼
    
    Args:
        plain_password: 明文密碼
        hashed_password: 雜湊後的密碼
    
    Returns:
        是否匹配
    """
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """
    產生密碼雜湊
    
    Args:
        password: 明文密碼
    
    Returns:
        bcrypt 雜湊字串
    """
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    建立 JWT token
    
    Args:
        data: 要編碼的資料
        expires_delta: 過期時間（預設 24 小時）
    
    Returns:
        JWT token 字串
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(hours=24)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm="HS256")
    return encoded_jwt


def verify_token(token: str) -> Optional[dict]:
    """
    驗證 JWT token
    
    Args:
        token: JWT token 字串
    
    Returns:
        解碼後的資料或 None
    """
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        return payload
    except JWTError:
        return None


def generate_csrf_token() -> str:
    """
    產生 CSRF token
    
    Returns:
        CSRF token 字串
    """
    return csrf_serializer.dumps("csrf_token")


def verify_csrf_token(token: str, max_age: int = 3600) -> bool:
    """
    驗證 CSRF token
    
    Args:
        token: CSRF token
        max_age: token 最大有效期（秒）
    
    Returns:
        是否有效
    """
    try:
        csrf_serializer.loads(token, max_age=max_age)
        return True
    except Exception:
        return False


def check_rate_limit(client_ip: str) -> bool:
    """
    檢查 Rate Limit
    
    使用簡單的記憶體 token bucket 演算法。
    生產環境建議使用 Redis。
    
    Args:
        client_ip: 客戶端 IP
    
    Returns:
        True 表示允許，False 表示超過限制
    """
    now = datetime.utcnow()
    minute_ago = now - timedelta(minutes=1)
    
    # 清理過期記錄
    _rate_limit_store[client_ip] = [
        ts for ts in _rate_limit_store[client_ip] if ts > minute_ago
    ]
    
    # 檢查是否超過限制
    if len(_rate_limit_store[client_ip]) >= settings.rate_limit_per_minute:
        logger.warning(f"Rate limit exceeded for IP: {client_ip}")
        return False
    
    # 記錄本次請求
    _rate_limit_store[client_ip].append(now)
    return True


def validate_target_url(url: str):
    """
    驗證目標 URL 是否安全（防止開放轉址攻擊）
    
    Args:
        url: 要驗證的 URL
    
    Returns:
        (是否允許, 錯誤訊息)
    """
    try:
        parsed = urlparse(url)
        
        # 檢查 scheme（必須是 http 或 https）
        if parsed.scheme not in ['http', 'https']:
            return False, "只允許 http 或 https 協定"
        
        # 如果有設定白名單，檢查域名
        if settings.allowed_domains:
            allowed_list = [d.strip() for d in settings.allowed_domains.split(',')]
            if parsed.netloc not in allowed_list:
                return False, f"目標域名 {parsed.netloc} 不在允許清單中"
        
        return True, None
    except Exception as e:
        logger.error(f"URL 驗證失敗: {e}")
        return False, "URL 格式無效"


def sanitize_log_url(url: str, max_length: int = 100) -> str:
    """
    遮蔽日誌中的敏感資訊
    
    Args:
        url: 原始 URL
        max_length: 日誌中顯示的最大長度
    
    Returns:
        遮蔽後的 URL
    """
    if len(url) <= max_length:
        return url
    
    # 如果 URL 太長，只顯示前後部分
    prefix = url[:max_length // 2]
    suffix = url[-max_length // 2:]
    return f"{prefix}...{suffix}"


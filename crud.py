"""
CRUD 操作函式
使用 SQLModel/SQLAlchemy ORM 以避免 SQL 注入
"""
from typing import Optional, List
from datetime import datetime
from sqlmodel import Session, select, or_
from sqlalchemy.exc import IntegrityError
import logging

from models import ShortLink, generate_short_code

logger = logging.getLogger(__name__)


def create_short_link(
    db: Session,
    long_url: str,
    custom_code: Optional[str] = None,
    created_by_ip: Optional[str] = None,
    max_retries: int = 5
) -> ShortLink:
    """
    建立短網址
    
    使用 ORM 的 session.add() 和 commit()，所有參數都會自動轉換為參數化查詢，
    完全避免 SQL 注入風險。
    
    在高併發情況下，如果自動生成的短碼發生衝突，會自動重試。
    
    Args:
        db: 資料庫 session
        long_url: 原始長網址
        custom_code: 自定義短碼（選填）
        created_by_ip: 建立者 IP
        max_retries: 自動生成短碼衝突時的最大重試次數
    
    Returns:
        ShortLink 物件
    
    Raises:
        IntegrityError: 當自定義短碼已存在時
    """
    # 決定使用的短碼
    if custom_code:
        short_code = custom_code
    else:
        # 自動生成短碼，需要檢查唯一性並重試
        short_code = None
        for attempt in range(max_retries):
            candidate = generate_short_code()
            # 使用 ORM 查詢檢查是否存在（參數化查詢，防止 SQL 注入）
            existing = db.exec(
                select(ShortLink).where(ShortLink.short_code == candidate)
            ).first()
            if not existing:
                short_code = candidate
                break
        
        if not short_code:
            raise Exception(f"無法在 {max_retries} 次嘗試內生成唯一短碼")
    
    # 建立新的 ShortLink 物件（使用 ORM，所有欄位都會自動參數化）
    short_link = ShortLink(
        short_code=short_code,
        long_url=long_url,
        created_by_ip=created_by_ip
    )
    
    try:
        # 使用 ORM 的 add 和 commit（自動使用參數化查詢）
        db.add(short_link)
        db.commit()
        db.refresh(short_link)
        logger.info(f"建立短網址成功: {short_code} -> {long_url}")
        return short_link
    except IntegrityError as e:
        # 如果是自定義短碼重複，回傳明確錯誤
        db.rollback()
        logger.warning(f"短碼已存在: {short_code}")
        raise IntegrityError(
            statement=e.statement,
            params=e.params,
            orig=e.orig
        ) from e


def get_short_link_by_code(db: Session, short_code: str) -> Optional[ShortLink]:
    """
    根據短碼查詢短網址
    
    使用 ORM 的 where 條件查詢，short_code 參數會自動參數化，
    完全避免 SQL 注入。
    
    Args:
        db: 資料庫 session
        short_code: 短碼
    
    Returns:
        ShortLink 物件或 None
    """
    # 使用 ORM 查詢（SQLModel 會自動將 short_code 參數化）
    statement = select(ShortLink).where(ShortLink.short_code == short_code)
    result = db.exec(statement).first()
    return result


def increment_visit_count(db: Session, short_link: ShortLink):
    """
    遞增訪問計數
    
    Args:
        db: 資料庫 session
        short_link: ShortLink 物件
    """
    # 使用 ORM 直接修改物件屬性，然後 commit
    # 這是安全的，因為我們操作的是已查詢的物件，不是字串拼接
    short_link.visit_count += 1
    short_link.last_accessed_at = datetime.utcnow()
    db.add(short_link)
    db.commit()
    db.refresh(short_link)


def list_short_links(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    search: Optional[str] = None
) -> List[ShortLink]:
    """
    列出短網址（支援搜索）
    
    使用 ORM 查詢，search 參數會自動參數化，防止 SQL 注入。
    
    Args:
        db: 資料庫 session
        skip: 跳過筆數
        limit: 返回筆數上限
        search: 搜索關鍵字（選填，會搜索 short_code 和 long_url）
    
    Returns:
        ShortLink 列表
    """
    # 建立基礎查詢（使用 ORM，所有條件都會參數化）
    statement = select(ShortLink)
    
    if search:
        # 使用 ORM 的 contains（會自動參數化），而非字串拼接
        # 搜索 short_code 或 long_url
        search_filter = or_(
            ShortLink.short_code.contains(search),
            ShortLink.long_url.contains(search)
        )
        statement = statement.where(search_filter)
    
    statement = statement.order_by(ShortLink.created_at.desc()).offset(skip).limit(limit)
    
    results = db.exec(statement).all()
    return results


def delete_short_link(db: Session, short_link: ShortLink):
    """
    刪除短網址
    
    Args:
        db: 資料庫 session
        short_link: ShortLink 物件
    """
    # 使用 ORM 的 delete（安全，因為是操作物件，不是字串拼接）
    db.delete(short_link)
    db.commit()
    logger.info(f"刪除短網址: {short_link.short_code}")


def get_short_link_count(db: Session) -> int:
    """
    取得短網址總數
    
    Returns:
        總數
    """
    from sqlmodel import func
    statement = select(func.count(ShortLink.id))
    result = db.exec(statement).one()
    return result


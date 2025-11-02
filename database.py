"""
資料庫連線與 session 管理
"""
from sqlmodel import SQLModel, create_engine, Session
from contextlib import contextmanager
import logging

from config import settings

logger = logging.getLogger(__name__)

# 建立資料庫引擎
# connect_args 確保 SQLite 使用外鍵約束
engine = create_engine(
    settings.database_url,
    echo=False,  # 設為 True 可看到 SQL 查詢日誌
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {}
)


def init_db():
    """初始化資料庫（建立所有資料表）"""
    SQLModel.metadata.create_all(engine)
    logger.info("資料庫初始化完成")


@contextmanager
def get_db():
    """
    資料庫 session 上下文管理器
    
    使用範例：
        with get_db() as db:
            link = crud.get_short_link_by_code(db, "abc123")
    """
    db = Session(engine)
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


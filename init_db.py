"""
資料庫初始化腳本
建立所有必要的資料表
"""
import logging
from database import init_db, engine
from config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

if __name__ == "__main__":
    logger.info(f"初始化資料庫: {settings.database_url}")
    init_db()
    logger.info("資料庫初始化完成！")


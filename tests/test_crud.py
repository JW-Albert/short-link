"""
測試 CRUD 操作
"""
import pytest
from sqlmodel import Session, create_engine
from sqlalchemy.exc import IntegrityError

from models import ShortLink
from crud import (
    create_short_link,
    get_short_link_by_code,
    increment_visit_count,
    list_short_links,
    delete_short_link,
    get_short_link_count
)
from database import SQLModel


@pytest.fixture
def db_session():
    """建立測試用的資料庫 session"""
    engine = create_engine("sqlite:///:memory:")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def test_create_short_link_auto_code(db_session):
    """測試自動生成短碼"""
    link = create_short_link(
        db_session,
        long_url="https://example.com"
    )
    assert link.short_code is not None
    assert len(link.short_code) == 8
    assert link.long_url == "https://example.com"
    assert link.visit_count == 0


def test_create_short_link_custom_code(db_session):
    """測試自定義短碼"""
    link = create_short_link(
        db_session,
        long_url="https://example.com",
        custom_code="mylink"
    )
    assert link.short_code == "mylink"
    assert link.long_url == "https://example.com"


def test_create_short_link_duplicate(db_session):
    """測試重複短碼（應該拋出 IntegrityError）"""
    create_short_link(
        db_session,
        long_url="https://example.com",
        custom_code="duplicate"
    )
    
    # 嘗試建立重複的短碼
    with pytest.raises(IntegrityError):
        create_short_link(
            db_session,
            long_url="https://example2.com",
            custom_code="duplicate"
        )


def test_get_short_link_by_code(db_session):
    """測試根據短碼查詢"""
    created = create_short_link(
        db_session,
        long_url="https://example.com",
        custom_code="testlink"
    )
    
    found = get_short_link_by_code(db_session, "testlink")
    assert found is not None
    assert found.short_code == "testlink"
    assert found.long_url == "https://example.com"
    
    # 不存在的短碼
    not_found = get_short_link_by_code(db_session, "nonexistent")
    assert not_found is None


def test_increment_visit_count(db_session):
    """測試遞增訪問計數"""
    link = create_short_link(
        db_session,
        long_url="https://example.com",
        custom_code="test"
    )
    
    assert link.visit_count == 0
    assert link.last_accessed_at is None
    
    increment_visit_count(db_session, link)
    db_session.refresh(link)
    
    assert link.visit_count == 1
    assert link.last_accessed_at is not None


def test_list_short_links(db_session):
    """測試列出短網址"""
    # 建立多個短網址
    for i in range(5):
        create_short_link(
            db_session,
            long_url=f"https://example.com/{i}",
            custom_code=f"link{i}"
        )
    
    links = list_short_links(db_session)
    assert len(links) == 5


def test_list_short_links_search(db_session):
    """測試搜索功能"""
    create_short_link(db_session, "https://example.com", "test1")
    create_short_link(db_session, "https://google.com", "test2")
    create_short_link(db_session, "https://github.com", "github")
    
    # 搜索包含 "test" 的
    results = list_short_links(db_session, search="test")
    assert len(results) == 2
    
    # 搜索包含 "github" 的
    results = list_short_links(db_session, search="github")
    assert len(results) >= 1


def test_delete_short_link(db_session):
    """測試刪除短網址"""
    link = create_short_link(
        db_session,
        long_url="https://example.com",
        custom_code="todelete"
    )
    
    delete_short_link(db_session, link)
    
    # 確認已刪除
    found = get_short_link_by_code(db_session, "todelete")
    assert found is None


def test_get_short_link_count(db_session):
    """測試取得總數"""
    assert get_short_link_count(db_session) == 0
    
    create_short_link(db_session, "https://example.com", "link1")
    create_short_link(db_session, "https://example.com", "link2")
    
    assert get_short_link_count(db_session) == 2


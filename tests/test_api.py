"""
測試 API 端點（整合測試）
"""
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine
from sqlalchemy.pool import StaticPool

from main import app
from database import get_db, SQLModel
from models import ShortLink


@pytest.fixture
def db_session():
    """建立測試用的資料庫"""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture
def client(db_session):
    """建立測試用的 FastAPI client"""
    def override_get_db():
        yield db_session
    
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_create_short_url_auto(client):
    """測試自動生成短碼"""
    response = client.post(
        "/api/create",
        json={"long_url": "https://example.com"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "short_code" in data["data"]
    assert len(data["data"]["short_code"]) == 8


def test_create_short_url_custom(client):
    """測試自定義短碼"""
    response = client.post(
        "/api/create",
        json={
            "long_url": "https://example.com",
            "custom_code": "mylink"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["data"]["short_code"] == "mylink"


def test_create_short_url_duplicate(client):
    """測試重複短碼（應該回傳 409）"""
    # 第一次建立
    client.post(
        "/api/create",
        json={
            "long_url": "https://example.com",
            "custom_code": "duplicate"
        }
    )
    
    # 第二次建立（應該失敗）
    response = client.post(
        "/api/create",
        json={
            "long_url": "https://example2.com",
            "custom_code": "duplicate"
        }
    )
    assert response.status_code == 409
    assert "已存在" in response.json()["detail"]


def test_redirect_short_url(client, db_session):
    """測試短網址轉址"""
    # 建立短網址
    create_response = client.post(
        "/api/create",
        json={
            "long_url": "https://example.com",
            "custom_code": "redirect"
        }
    )
    assert create_response.status_code == 200
    
    # 訪問短網址（不跟隨重定向，只檢查狀態碼）
    redirect_response = client.get("/redirect", follow_redirects=False)
    assert redirect_response.status_code == 302
    assert redirect_response.headers["location"] == "https://example.com"


def test_redirect_nonexistent(client):
    """測試不存在的短碼"""
    response = client.get("/nonexistent")
    assert response.status_code == 404


def test_invalid_url_scheme(client):
    """測試無效的 URL scheme"""
    response = client.post(
        "/api/create",
        json={"long_url": "javascript:alert('xss')"}
    )
    assert response.status_code == 422  # Pydantic 驗證錯誤


def test_rate_limiting(client):
    """測試 Rate Limiting"""
    # 發送超過限制的請求（預設 10 次/分鐘）
    responses = []
    for i in range(12):
        response = client.post(
            "/api/create",
            json={"long_url": f"https://example.com/{i}"}
        )
        responses.append(response.status_code)
    
    # 至少應該有一些請求被限制（429）
    assert 429 in responses


def test_health_check(client):
    """測試健康檢查端點"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


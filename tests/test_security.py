"""
測試安全功能
"""
import pytest
from security import (
    verify_password,
    get_password_hash,
    create_access_token,
    verify_token,
    generate_csrf_token,
    verify_csrf_token,
    check_rate_limit,
    validate_target_url,
    sanitize_log_url
)


def test_password_hashing():
    """測試密碼雜湊"""
    password = "test_password_123"
    hashed = get_password_hash(password)
    
    # 雜湊不應該是明文
    assert hashed != password
    
    # 應該可以驗證
    assert verify_password(password, hashed) is True
    assert verify_password("wrong_password", hashed) is False


def test_jwt_token():
    """測試 JWT token"""
    data = {"username": "admin", "sub": "admin"}
    token = create_access_token(data)
    
    assert token is not None
    assert isinstance(token, str)
    
    # 驗證 token
    payload = verify_token(token)
    assert payload is not None
    assert payload["username"] == "admin"


def test_invalid_token():
    """測試無效的 token"""
    invalid_token = "invalid_token_string"
    payload = verify_token(invalid_token)
    assert payload is None


def test_csrf_token():
    """測試 CSRF token"""
    token = generate_csrf_token()
    assert token is not None
    
    # 驗證 token
    assert verify_csrf_token(token) is True
    assert verify_csrf_token("invalid_token") is False


def test_rate_limiting():
    """測試 Rate Limiting"""
    ip = "192.168.1.1"
    
    # 前 10 次應該都允許（預設限制）
    for i in range(10):
        assert check_rate_limit(ip) is True
    
    # 第 11 次應該被限制
    assert check_rate_limit(ip) is False


def test_validate_target_url():
    """測試 URL 驗證"""
    # 有效的 URL
    is_valid, msg = validate_target_url("https://example.com")
    assert is_valid is True
    
    # 只允許 http/https
    is_valid, msg = validate_target_url("ftp://example.com")
    assert is_valid is False
    
    # http 也可以
    is_valid, msg = validate_target_url("http://example.com")
    assert is_valid is True


def test_sanitize_log_url():
    """測試日誌 URL 遮蔽"""
    short_url = "https://example.com"
    assert sanitize_log_url(short_url) == short_url
    
    # 長 URL 應該被截斷
    long_url = "https://example.com/" + "a" * 200
    sanitized = sanitize_log_url(long_url, max_length=50)
    assert len(sanitized) <= 100  # 前後各 25 + "..."
    assert "..." in sanitized


"""
測試模型驗證功能
"""
import pytest
from models import ShortLinkCreate, generate_short_code


def test_generate_short_code():
    """測試自動生成短碼"""
    code = generate_short_code(8)
    assert len(code) == 8
    assert code.isalnum()  # 只包含字母和數字


def test_short_link_create_valid():
    """測試有效的短網址建立請求"""
    link = ShortLinkCreate(
        long_url="https://example.com",
        custom_code="test123"
    )
    assert link.long_url == "https://example.com"
    assert link.custom_code == "test123"


def test_custom_code_length_validation():
    """測試短碼長度驗證"""
    # 太短
    with pytest.raises(ValueError, match="長度必須介於"):
        ShortLinkCreate(
            long_url="https://example.com",
            custom_code="ab"  # 太短
        )
    
    # 太長
    with pytest.raises(ValueError):
        ShortLinkCreate(
            long_url="https://example.com",
            custom_code="a" * 65  # 超過 64
        )


def test_custom_code_characters_validation():
    """測試短碼字元驗證"""
    # 無效字元
    with pytest.raises(ValueError, match="只能包含"):
        ShortLinkCreate(
            long_url="https://example.com",
            custom_code="test@123"  # 包含無效字元
        )


def test_custom_code_reserved_words():
    """測試保留字驗證"""
    reserved = ['admin', 'api', 'static']
    for word in reserved:
        with pytest.raises(ValueError, match="系統保留字"):
            ShortLinkCreate(
                long_url="https://example.com",
                custom_code=word
            )


def test_long_url_validation():
    """測試長網址驗證"""
    # 必須是 http 或 https
    with pytest.raises(ValueError, match="必須以 http"):
        ShortLinkCreate(
            long_url="ftp://example.com",
            custom_code="test"
        )
    
    # 阻擋危險 scheme
    with pytest.raises(ValueError, match="不允許的網址格式"):
        ShortLinkCreate(
            long_url="javascript:alert('xss')",
            custom_code="test"
        )
    
    # URL 長度限制
    with pytest.raises(ValueError, match="不能超過"):
        ShortLinkCreate(
            long_url="https://example.com/" + "a" * 2050,
            custom_code="test"
        )


def test_long_url_valid():
    """測試有效的長網址"""
    valid_urls = [
        "https://example.com",
        "http://example.com",
        "https://example.com/path?query=value"
    ]
    for url in valid_urls:
        link = ShortLinkCreate(long_url=url, custom_code="test")
        assert link.long_url == url


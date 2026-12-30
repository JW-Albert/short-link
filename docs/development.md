# 開發與測試

```bash
pytest tests -q
```

在 Python 3.11 與 `requirements.txt` 所列版本上，結果是 21 個通過、10 個失敗：

| 檔案 | 失敗數 |
| --- | --- |
| `tests/test_api.py` | 6 |
| `tests/test_models.py` | 3 |
| `tests/test_security.py`（密碼雜湊） | 1 |

要讓核心流程恢復，需要處理：

1. `database.get_db` 以 `@contextmanager` 裝飾後又交給 FastAPI 的 `Depends`，路由拿到的不是 session。
2. `ShortLinkCreate` 繼承的 `short_code` 是必填。
3. `/{short_code}` 的註冊順序早於 `/admin` 與 `/health`。
4. `bcrypt` 未鎖版本，會裝到與 `passlib` 1.7.4 不相容的 5.x。

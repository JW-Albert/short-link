# 設定

設定由 `config.py` 從環境變數或專案根目錄的 `.env` 讀取。

| 變數 | 預設值 | 說明 |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./shortlink.db` | SQLAlchemy 連線字串。要用預設值時請整行省略，留空會讓啟動失敗 |
| `ADMIN_USERNAME` | `admin` | 後台帳號 |
| `ADMIN_PASSWORD` | 請自行設定 | 後台密碼 |
| `SECRET_KEY` | 請自行設定 | 簽發登入權杖 |
| `CSRF_SECRET_KEY` | 請自行設定 | 簽發表單的 CSRF 權杖 |
| `ALLOWED_DOMAINS` | 空 | 允許的目標網域，以逗號分隔，必須與網址的主機名稱（含連接埠）完全相同；空值代表不限制 |
| `RATE_LIMIT_PER_MINUTE` | `10` | 每個來源每分鐘可建立的次數 |
| `LOG_LEVEL` | `INFO` | 日誌等級 |
| `BASE_URL` | `http://localhost:8000` | 組出短網址時使用的對外網址 |

產生隨機字串：

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

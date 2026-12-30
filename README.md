# short-link

給想自架短網址服務的人：以 API 送入一個長網址，服務會產生（或採用自訂的）短碼、負責轉址並記錄點擊次數，另附管理後台。以 FastAPI 與 SQLModel 撰寫，資料庫可用 SQLite 或 PostgreSQL。

> **目前狀態：原型，核心功能無法使用。** 以 `requirements.txt` 的版本安裝後可以啟動，但建立短網址、轉址與後台登入都會失敗，實測結果見[限制](#限制)。程式未經公開部署審查。

## 快速開始

需要 Python 3.11。

```bash
git clone https://github.com/JW-Albert/short-link.git && cd short-link
python3.11 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
printf 'ADMIN_PASSWORD=change-me\nSECRET_KEY=change-me\nCSRF_SECRET_KEY=change-me\n' > .env
python init_db.py
uvicorn main:app --host 127.0.0.1 --port 8000
```

啟動後可在 <http://localhost:8000/docs> 查看 OpenAPI 文件。`.env` 裡的三個值請換成自己的隨機字串；所有設定見 [docs/configuration.md](docs/configuration.md)。

安裝、`init_db.py` 與 `/docs` 已在 Python 3.11 上以測試用設定執行過；`uvicorn` 監聽連接埠的那一步尚未驗證。

## 架構

```mermaid
flowchart LR
    U[使用者] -->|POST /api/create| A[main.py<br/>路由與頻率限制]
    V[訪客] -->|GET /短碼| A
    M[管理員] -->|/admin| A
    A --> S[security.py<br/>登入、CSRF、JWT]
    A --> C[crud.py<br/>短碼產生與查詢]
    C --> D[(SQLite 或 PostgreSQL)]
```

| 檔案 | 用途 |
| --- | --- |
| `main.py` | 路由、頻率限制、頁面輸出 |
| `crud.py`、`models.py` | 資料存取、欄位與網址檢查 |
| `security.py`、`config.py` | 登入與權杖、環境變數 |
| `templates/` | 後台與 404 頁面 |
| `tests/` | pytest 測試 |

## 關鍵設計決策

**短碼以亂數產生，由資料庫保證唯一**
- 問題：流水號短碼容易被依序猜出。
- 選擇：用 `secrets` 產生 8 碼，先查是否重複，最多重試 5 次；資料庫另設唯一約束。
- 代價：每次建立多一次查詢；兩個請求同時搶到同一短碼時，其中一個會得到 409。

**轉址用 302，不用 301**
- 問題：瀏覽器會快取 301，之後的點擊不會再經過伺服器，次數就不準。
- 選擇：一律回 302，並在每次轉址時更新次數與最後訪問時間。
- 代價：每次點擊都要打到伺服器並寫入資料庫。

**頻率限制放在記憶體**
- 問題：建立短網址不需要帳號，需要基本的用量限制。
- 選擇：以來源位址做每分鐘的滑動視窗計數，不依賴 Redis。
- 代價：重啟後歸零，多個行程之間也不共用。

## 限制

以下是在 Python 3.11、`requirements.txt` 所列版本與全新 SQLite 資料庫上，以 FastAPI 測試用戶端觀察到的結果：

| 操作 | 結果 | 原因 |
| --- | --- | --- |
| `POST /api/create`，不帶 `short_code` | 422 | 請求模型把 `short_code` 當成必填 |
| `POST /api/create`，帶 `short_code` | 500 | 資料庫 session 的相依注入寫法有誤 |
| `GET /{short_code}` | 500 | 同上 |
| `GET /admin`、`GET /health` | 404 或 500 | 被較早註冊的 `/{short_code}` 路由攔截 |
| `POST /admin/login`，密碼正確 | 500 | `passlib` 1.7.4 與未鎖版本的 `bcrypt` 5 不相容 |

- `pytest tests` 的結果是 21 個通過、10 個失敗，詳見 [docs/development.md](docs/development.md)。
- `install.sh` 產生的 `.env` 會把 `DATABASE_URL` 留空，資料庫初始化會因此失敗，處理方式見 [docs/deployment.md](docs/deployment.md)。
- PostgreSQL、Docker 映像與 systemd 服務尚未驗證。

## 文件

- [設定](docs/configuration.md)
- [部署、備份與切換 PostgreSQL](docs/deployment.md)
- [API](docs/api.md)
- [安全機制](docs/security.md)
- [開發與測試](docs/development.md)

## 授權

這個 repo 沒有附授權檔，因此未授予使用、修改或散布的權利。

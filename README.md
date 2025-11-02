# 短網址服務 (Short Link Service)

一個基於 FastAPI 的輕量級短網址服務，支援自定義短碼、管理介面、安全防護等功能。

## 功能特色

- 公開 API：免註冊即可建立短網址
- 自定義短碼支援
- 自動生成短碼
- 訪問統計（訪問次數、最後訪問時間）
- 管理後台（登入、列表、刪除、搜索）
- SQLite / PostgreSQL 支援（可切換）
- 完整的安全防護（SQL 注入、XSS、CSRF、Rate Limiting）
- 詳細的日誌記錄

## 系統需求

- Python 3.11+
- Debian 13 (或相容的 Linux 發行版)
- SQLite (預設) 或 PostgreSQL 13+

## 快速安裝

### 使用安裝腳本（推薦）

```bash
# 執行安裝腳本（需要 root 或 sudo 權限）
sudo ./install.sh
```

腳本會自動：
- 檢查並安裝系統依賴
- 建立 Python 虛擬環境
- 安裝所有 Python 套件
- 建立 .env 檔案（包含隨機產生的密碼和金鑰）
- 初始化資料庫

**注意**：腳本會自動產生管理員密碼和 SECRET_KEY，請務必記錄下來。

### 手動安裝步驟

如果您偏好手動安裝，請按照以下步驟：

### 1. 安裝系統依賴（Debian 13）

```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv build-essential libpq-dev
```

### 2. 克隆或下載專案

```bash
cd /path/to/short-link
```

### 3. 建立虛擬環境

```bash
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

### 4. 安裝 Python 依賴

```bash
pip install -r requirements.txt
```

### 5. 設定環境變數

```bash
cp .env.example .env
# 編輯 .env 檔案，設定管理員帳號密碼和 SECRET_KEY
nano .env
```

**重要**：請務必修改以下設定：
- `ADMIN_USERNAME`: 管理員帳號
- `ADMIN_PASSWORD`: 管理員密碼（會自動使用 bcrypt 雜湊）
- `SECRET_KEY`: 至少 32 字元的隨機字串（用於 JWT）
- `CSRF_SECRET_KEY`: 另一個隨機字串（用於 CSRF 保護）

### 6. 初始化資料庫

```bash
# 使用 SQLite（預設）
python init_db.py

# 或使用 PostgreSQL（需先設定 DATABASE_URL）
export DATABASE_URL="postgresql://user:password@localhost:5432/shortlink"
python init_db.py
```

### 7. 設定外部網址

如果您使用 Cloudflare Tunnel 或其他反向代理，請在 `.env` 中設定 `BASE_URL`：

```bash
BASE_URL=https://link.jw-albert.tw
```

這將用於產生短網址的完整 URL。如果不設定，預設為 `http://localhost:8000`。

### 8. 啟動服務

#### 開發模式

```bash
# 內部監聽 localhost（對外透過 Cloudflare Tunnel）
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

#### 生產模式（使用 systemd）

```bash
# 複製服務檔案
sudo cp shortlink.service /etc/systemd/system/

# 編輯服務檔案，設定正確的工作目錄和 Python 路徑
# 注意：服務預設監聽 127.0.0.1:8000（僅本地），對外透過 Cloudflare Tunnel
sudo nano /etc/systemd/system/shortlink.service

# 啟動服務
sudo systemctl daemon-reload
sudo systemctl enable shortlink
sudo systemctl start shortlink

# 查看狀態
sudo systemctl status shortlink
```


## 使用方式

### API 端點

#### 建立短網址

```bash
# 自動生成短碼
curl -X POST "http://localhost:8000/api/create" \
  -H "Content-Type: application/json" \
  -d '{"long_url": "https://example.com/very/long/url"}'

# 自定義短碼
curl -X POST "http://localhost:8000/api/create" \
  -H "Content-Type: application/json" \
  -d '{"long_url": "https://example.com", "custom_code": "my-link"}'
```

#### 轉址（使用短碼）

瀏覽器開啟：`http://localhost:8000/{short_code}`

### 管理介面

1. 訪問：`http://localhost:8000/admin`
2. 使用 `.env` 中設定的 `ADMIN_USERNAME` 和 `ADMIN_PASSWORD` 登入
3. 功能包括：
   - 查看所有短網址列表
   - 搜索短網址
   - 查看訪問統計
   - 刪除短網址

## 環境變數說明

| 變數名稱                | 說明                                                                  | 預設值                     | 必填 |
| ----------------------- | --------------------------------------------------------------------- | -------------------------- | ---- |
| `DATABASE_URL`          | 資料庫連線字串（留空使用 SQLite）                                     | `sqlite:///./shortlink.db` | 否   |
| `ADMIN_USERNAME`        | 管理員帳號                                                            | `admin`                    | 是   |
| `ADMIN_PASSWORD`        | 管理員密碼                                                            | -                          | 是   |
| `SECRET_KEY`            | JWT 簽章金鑰                                                          | -                          | 是   |
| `CSRF_SECRET_KEY`       | CSRF 保護金鑰                                                         | -                          | 是   |
| `ALLOWED_DOMAINS`       | 允許的目標域名白名單（逗號分隔，留空則允許所有）                      | -                          | 否   |
| `RATE_LIMIT_PER_MINUTE` | 每 IP 每分鐘的 API 請求限制                                           | `10`                       | 否   |
| `LOG_LEVEL`             | 日誌等級（DEBUG, INFO, WARNING, ERROR）                               | `INFO`                     | 否   |
| `BASE_URL`              | 外部公開網址（用於產生短網址完整 URL，例如 Cloudflare Tunnel 的網址） | `http://localhost:8000`    | 否   |

## 資料庫備份與還原

### SQLite

```bash
# 備份
cp shortlink.db shortlink.db.backup

# 還原
cp shortlink.db.backup shortlink.db
```

### PostgreSQL

```bash
# 備份
pg_dump -h localhost -U user -d shortlink > backup.sql

# 還原
psql -h localhost -U user -d shortlink < backup.sql
```

## 切換到 PostgreSQL

1. 安裝 PostgreSQL：

```bash
sudo apt install -y postgresql postgresql-contrib
```

2. 建立資料庫與使用者：

```bash
sudo -u postgres psql
```

```sql
CREATE DATABASE shortlink;
CREATE USER shortlink_user WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE shortlink TO shortlink_user;
\q
```

3. 設定環境變數：

```bash
export DATABASE_URL="postgresql://shortlink_user:your_password@localhost:5432/shortlink"
```

4. 執行初始化：

```bash
python init_db.py
```

## 測試

執行所有測試：

```bash
pytest tests/ -v
```

執行特定測試：

```bash
pytest tests/test_api.py -v
pytest tests/test_security.py -v
```

## 安全考量

詳細的安全實作說明請參考 [SECURITY.md](SECURITY.md)。

主要安全功能：
- SQL 注入防護（使用 ORM 與參數化查詢）
- XSS 防護（模板自動轉義）
- CSRF 保護
- Rate Limiting
- 密碼雜湊（bcrypt）
- URL 驗證與白名單

## 授權

本專案採用 MIT 授權。


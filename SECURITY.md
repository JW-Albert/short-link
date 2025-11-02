# 安全考量與實作說明

本文檔詳細說明短網址服務所實作的安全防護措施。

## 1. SQL 注入防護

### 風險說明
SQL 注入攻擊是指攻擊者透過惡意 SQL 語句注入，破壞資料庫查詢的結構，導致未授權的資料存取或修改。

### 防護措施

本專案使用 **SQLModel/SQLAlchemy ORM** 完全避免 SQL 注入，所有資料庫操作都使用參數化查詢：

#### 1.1 查詢操作（`crud.py`）

所有查詢都使用 ORM 的方法，而非字串拼接：

```python
# 正確：使用 ORM where 條件（自動參數化）
statement = select(ShortLink).where(ShortLink.short_code == short_code)
result = db.exec(statement).first()

# 錯誤：字串拼接（絕對不要這樣做）
# query = f"SELECT * FROM shortlinks WHERE short_code = '{short_code}'"
```

#### 1.2 建立操作（`crud.py`）

使用 ORM 的 `add()` 方法，所有欄位值都會自動參數化：

```python
# 正確：使用 ORM 物件
short_link = ShortLink(short_code=short_code, long_url=long_url)
db.add(short_link)
db.commit()

# ❌ 錯誤：字串拼接 SQL（絕對不要這樣做）
# db.execute(f"INSERT INTO shortlinks (short_code, long_url) VALUES ('{short_code}', '{long_url}')")
```

#### 1.3 更新操作（`crud.py`）

直接修改 ORM 物件屬性：

```python
# 正確：修改物件屬性
short_link.visit_count += 1
db.add(short_link)
db.commit()
```

#### 1.4 搜索操作（`crud.py`）

使用 ORM 的 `contains()` 方法（自動參數化）：

```python
# 正確：使用 ORM contains
statement = statement.where(ShortLink.short_code.contains(search))
```

### 資料庫約束

此外，在資料庫層級設定 unique constraint：

```python
__table_args__ = (
    UniqueConstraint("short_code", name="unique_short_code"),
)
```

即使應用層邏輯有漏洞，資料庫也會防止重複短碼。

---

## 2. XSS（跨站腳本攻擊）防護

### 風險說明
XSS 攻擊是指攻擊者注入惡意 JavaScript 程式碼到網頁中，當其他使用者瀏覽時會執行這些程式碼。

### 防護措施

#### 2.1 模板自動轉義（`templates/`）

Jinja2 預設會自動轉義所有變數輸出：

```html
<!-- 正確：自動轉義 -->
<td>{{ link.short_code }}</td>

<!-- 錯誤：使用 |safe 過濾器會關閉轉義（不建議） -->
<!-- <td>{{ link.short_code | safe }}</td> -->
```

所有在模板中顯示的資料（短碼、網址等）都會自動進行 HTML 轉義。

#### 2.2 輸出驗證

對於需要顯示的 URL，使用 `target="_blank" rel="noopener noreferrer"` 防止 `window.opener` 攻擊：

```html
<a href="{{ link.long_url }}" target="_blank" rel="noopener noreferrer">
    {{ link.long_url[:50] }}
</a>
```

---

## 3. CSRF（跨站請求偽造）防護

### 風險說明
CSRF 攻擊是指攻擊者誘導已登入的使用者在不知情的情況下執行非預期的操作。

### 防護措施

#### 3.1 CSRF Token（`security.py`, `main.py`）

所有管理介面的表單提交都要求 CSRF token：

1. **產生 Token**：
```python
csrf_token = generate_csrf_token()
```

2. **在表單中嵌入**：
```html
<input type="hidden" name="csrf_token" value="{{ csrf_token }}">
```

3. **驗證 Token**：
```python
if not verify_csrf_token(csrf_token):
    raise HTTPException(status_code=403, detail="無效的 CSRF token")
```

#### 3.2 Token 過期機制

CSRF token 具有時效性（預設 1 小時），使用 `itsdangerous.URLSafeTimedSerializer` 實作。

---

## 4. 認證與授權

### 風險說明
未授權存取管理介面可能導致資料被惡意修改或刪除。

### 防護措施

#### 4.1 密碼雜湊（`security.py`）

管理員密碼使用 **bcrypt** 進行雜湊，絕不儲存明文：

```python
hashed_password = get_password_hash(password)  # bcrypt 雜湊
verify_password(plain_password, hashed_password)  # 驗證
```

#### 4.2 JWT Token（`security.py`）

登入成功後發放 JWT token，包含：
- 使用者名稱
- 過期時間（24 小時）
- HS256 演算法簽章

Token 儲存在 HttpOnly Cookie 中，防止 JavaScript 存取。

#### 4.3 權限檢查

所有管理端點都檢查認證：

```python
def verify_admin(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)):
    payload = verify_token(credentials.credentials)
    if not payload or payload.get("username") != settings.admin_username:
        raise HTTPException(status_code=401, detail="無效的認證憑證")
    return payload
```

---

## 5. 輸入驗證

### 風險說明
未經驗證的使用者輸入可能導致各種攻擊（注入、XSS、開放轉址等）。

### 防護措施

#### 5.1 短碼驗證（`models.py`）

使用 Pydantic 驗證器：

```python
@field_validator('custom_code')
def validate_custom_code(cls, v):
    # 長度檢查（3-64 字元）
    if len(v) < 3 or len(v) > 64:
        raise ValueError("短碼長度必須介於 3 到 64 字元之間")
    
    # 字元白名單（只允許 A-Za-z0-9_-）
    allowed_chars = string.ascii_letters + string.digits + '_-'
    if not all(c in allowed_chars for c in v):
        raise ValueError("短碼只能包含字母、數字、底線(_)和連字號(-)")
    
    # 保留字檢查
    reserved_words = {'admin', 'api', 'static', 'docs', 'redoc', 'openapi'}
    if v.lower() in reserved_words:
        raise ValueError(f"短碼 '{v}' 為系統保留字，無法使用")
```

#### 5.2 URL 驗證（`models.py`, `security.py`）

多重驗證層級：

1. **Pydantic 驗證器**：
   - 必須是 `http://` 或 `https://`
   - 最大長度 2048 字元
   - 阻擋危險 scheme（`data:`, `javascript:`, `vbscript:`, `file:`, `about:`）

2. **目標 URL 驗證**（`security.py`）：
   - 解析 URL 結構
   - 可選的域名白名單（環境變數 `ALLOWED_DOMAINS`）

#### 5.3 FastAPI 自動驗證

FastAPI 會自動驗證所有 Pydantic 模型，不符合格式的請求會回傳 422 錯誤。

---

## 6. Rate Limiting（速率限制）

### 風險說明
未限制的 API 請求可能導致：
- 濫用服務（大量建立短網址）
- DDoS 攻擊
- 資源耗盡

### 防護措施（`security.py`）

實作簡單的 token bucket 演算法：

```python
def check_rate_limit(client_ip: str) -> bool:
    # 每 IP 每分鐘限制 N 次（預設 10 次）
    # 清理過期記錄
    # 檢查是否超過限制
```

**注意**：目前使用記憶體儲存，適合單一伺服器。生產環境建議使用 Redis 分散式 rate limiting。

---

## 7. 開放轉址攻擊防護

### 風險說明
惡意使用者可能建立指向惡意網站的短網址，誘導使用者點擊。

### 防護措施（`security.py`）

#### 7.1 URL Scheme 驗證

只允許 `http://` 和 `https://`，阻擋其他危險協定。

#### 7.2 域名白名單（可選）

透過環境變數 `ALLOWED_DOMAINS` 設定允許的目標域名：

```bash
ALLOWED_DOMAINS=example.com,trusted-site.com
```

如果設定，只有白名單內的域名可以作為轉址目標。

---

## 8. 日誌與隱私

### 風險說明
日誌中可能包含敏感資訊（如完整 URL 中的 token）。

### 防護措施（`security.py`, `main.py`）

#### 8.1 URL 遮蔽

```python
def sanitize_log_url(url: str, max_length: int = 100) -> str:
    # 如果 URL 太長，只顯示前後部分
    # 例如：https://example.com/very/long/url/with/secret?token=abc123...
    # 顯示為：https://example.com/very/long...token=abc123...
```

#### 8.2 日誌記錄內容

記錄以下資訊：
- 客戶端 IP（考慮反向代理的 `X-Forwarded-For`）
- User-Agent（截斷至 100 字元）
- 短碼
- 遮蔽後的 URL

**不記錄**：
- 完整未遮蔽的 URL（可能含敏感資訊）
- 密碼（即使雜湊後）
- JWT token 完整內容

---

## 9. 安全標頭（建議）

雖然目前未實作，建議在生產環境使用反向代理（如 Nginx）設定以下 HTTP 安全標頭：

```
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 1; mode=block
Strict-Transport-Security: max-age=31536000; includeSubDomains
Content-Security-Policy: default-src 'self'
```

---

## 10. 資料庫安全

### 10.1 連線字串

資料庫連線字串從環境變數讀取，不寫死在程式碼中。

### 10.2 PostgreSQL SSL（建議）

生產環境使用 PostgreSQL 時，建議啟用 SSL 連線：

```python
DATABASE_URL=postgresql://user:pass@host:5432/db?sslmode=require
```

---

## 11. 部署安全建議

1. **環境變數保護**：
   - 使用 `.env` 檔案（加入 `.gitignore`）
   - 不要將 `.env` 提交到版本控制

2. **HTTPS**：
   - 使用反向代理（Nginx）終止 SSL
   - 設定 `secure=True` 的 Cookie 標記

3. **檔案權限**：
   - `.env` 檔案權限設為 `600`（僅擁有者可讀寫）
   - 應用程式目錄權限適當設定

4. **系統服務**（`shortlink.service`）：
   - 使用非 root 使用者執行
   - 設定 `NoNewPrivileges=true`
   - 限制檔案系統存取（`ProtectSystem=strict`）

5. **定期更新**：
   - 定期更新 Python 套件依賴
   - 檢查已知漏洞（使用 `pip audit` 或 `safety`）

---

## 12. 已知限制與改進方向

1. **Rate Limiting**：
   - 目前使用記憶體儲存，多伺服器環境需要 Redis

2. **管理介面**：
   - 目前只支援單一管理員帳號，可擴展為多使用者系統

3. **審計日誌**：
   - 可加強記錄所有管理操作（建立、刪除、修改）

4. **兩階段驗證（2FA）**：
   - 可加入 TOTP 驗證提升安全性

5. **IP 白名單**：
   - 可實作管理介面 IP 白名單功能

---

## 總結

本專案實作了多層次的安全防護：

- SQL 注入：使用 ORM，完全避免字串拼接
- XSS：模板自動轉義
- CSRF：Token 驗證
- 認證：bcrypt 雜湊 + JWT
- 輸入驗證：Pydantic + 自訂驗證器
- Rate Limiting：防止濫用
- URL 驗證：防止開放轉址攻擊
- 日誌遮蔽：保護隱私

所有安全措施都有對應的測試案例（`tests/test_security.py`），確保功能正常運作。


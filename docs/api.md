# API

本頁描述程式碼定義的介面。目前版本中多數端點無法正常回應，實測結果見 [README 的限制](../README.md#限制)。

| 方法與路徑 | 用途 | 需要登入 |
| --- | --- | --- |
| `POST /api/create` | 建立短網址 | 否 |
| `GET /{short_code}` | 302 轉址並累計次數 | 否 |
| `GET /health` | 健康檢查 | 否 |
| `GET /docs` | OpenAPI 文件 | 否 |
| `GET /admin` | 登入頁 | 否 |
| `POST /admin/login` | 登入 | 否 |
| `GET /admin/dashboard` | 短網址列表，支援 `page` 與 `search`，每頁 20 筆 | 是 |
| `POST /admin/delete/{short_code}` | 刪除短網址 | 是 |
| `POST /admin/logout` | 登出 | 是 |
| `GET /api/admin/stats` | 統計資料，以 Bearer 權杖驗證 | 是 |

## 建立短網址

```bash
curl -X POST http://localhost:8000/api/create \
  -H 'Content-Type: application/json' \
  -d '{"long_url": "https://example.com/page", "short_code": "my-link"}'
```

- `long_url` 必須是 `http` 或 `https`，長度不超過 2048。
- `short_code` 為 3 到 64 個字元，可用英數字、`_` 與 `-`。
- 保留字不可使用：`admin`、`api`、`static`、`docs`、`redoc`、`openapi`、`favicon.ico`。
- 短碼重複回 409，超過頻率限制回 429。

設計上 `short_code` 可以省略並由系統產生，但目前省略會得到 422。

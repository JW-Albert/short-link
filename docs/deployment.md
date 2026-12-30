# 部署

本頁的步驟依 repo 內的腳本與設定檔整理，尚未在實機上驗證。部署前請先看 [README 的限制](../README.md#限制)：目前版本的核心功能無法使用。

## install.sh

`install.sh` 以 Debian 為對象，需要 root 或 sudo。它會：

1. 用 apt 安裝 `python3-pip`、`python3-venv`、`build-essential`、`libpq-dev`。
2. 建立 `venv/` 並安裝 `requirements.txt`。
3. 沒有 `.env` 時產生一份，內含隨機的密碼與金鑰。
4. 執行 `init_db.py`。

已知問題：第 3 步寫入空的 `DATABASE_URL=`，第 4 步會因連線字串無法解析而中止。刪除 `.env` 裡那一行，再執行 `python init_db.py` 即可繼續。

## systemd

`shortlink.service` 寫死以下條件，路徑或帳號不同時要先修改：

- 專案位於 `/opt/short-link`，虛擬環境在 `/opt/short-link/venv`
- 以 `www-data` 執行，且只有專案目錄可寫
- 監聽 `127.0.0.1:8000`，對外需另外架設反向代理

```bash
sudo cp shortlink.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now shortlink
```

對外提供服務時，把 `BASE_URL` 設為實際網址。

## Docker

映像以 `python:3.11-slim` 為底、使用非 root 帳號，監聽容器內的 8000。應用程式啟動時會自動建立缺少的資料表。

```bash
docker build -t short-link .
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 short-link
```

使用 SQLite 時，資料庫檔案在容器內，刪除容器就會消失。

## 切換到 PostgreSQL

先建立資料庫與帳號，在 `.env` 設定連線字串，再執行 `python init_db.py` 或直接啟動服務來建表。既有的 SQLite 資料不會自動搬移。

```text
DATABASE_URL=postgresql://<帳號>:<密碼>@localhost:5432/<資料庫>
```

## 備份與還原

SQLite 請先停止服務再複製檔案：

```bash
cp shortlink.db shortlink.backup.db
```

PostgreSQL：

```bash
pg_dump -U <帳號> <資料庫> > backup.sql
psql -U <帳號> <資料庫> < backup.sql
```

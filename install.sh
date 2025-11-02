#!/bin/bash
# 短網址服務快速安裝腳本
# 適用於 Debian 13 及相容的 Linux 發行版

set -e  # 遇到錯誤立即退出

echo "==================================="
echo "短網址服務安裝腳本"
echo "==================================="
echo ""

# 檢查是否為 root 或具有 sudo 權限
if [ "$EUID" -ne 0 ] && ! sudo -n true 2>/dev/null; then
    echo "錯誤: 此腳本需要 root 權限或 sudo 權限"
    echo "請使用: sudo $0"
    exit 1
fi

# 顏色定義
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 函數：輸出成功訊息
success() {
    echo -e "${GREEN}[成功]${NC} $1"
}

# 函數：輸出錯誤訊息
error() {
    echo -e "${RED}[錯誤]${NC} $1"
}

# 函數：輸出警告訊息
warning() {
    echo -e "${YELLOW}[警告]${NC} $1"
}

# 檢查 Python 版本
echo "檢查 Python 版本..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version | cut -d' ' -f2 | cut -d'.' -f1,2)
    success "找到 Python $PYTHON_VERSION"
    if [ "$(echo "$PYTHON_VERSION >= 3.11" | bc -l 2>/dev/null || echo 0)" -eq 0 ]; then
        warning "建議使用 Python 3.11 或更高版本"
    fi
else
    error "未找到 Python 3，請先安裝"
    exit 1
fi

# 檢查是否在專案目錄
if [ ! -f "requirements.txt" ]; then
    error "未找到 requirements.txt，請確認在專案根目錄執行此腳本"
    exit 1
fi

# 安裝系統依賴
echo ""
echo "安裝系統依賴..."
if [ -f /etc/debian_version ]; then
    sudo apt-get update -qq
    sudo apt-get install -y python3-pip python3-venv build-essential libpq-dev > /dev/null 2>&1
    success "系統依賴安裝完成"
else
    warning "非 Debian 系統，請手動安裝: python3-pip python3-venv build-essential libpq-dev"
fi

# 建立虛擬環境
echo ""
echo "建立虛擬環境..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    success "虛擬環境建立完成"
else
    warning "虛擬環境已存在，跳過建立步驟"
fi

# 啟動虛擬環境
source venv/bin/activate

# 升級 pip
echo ""
echo "升級 pip..."
pip install --upgrade pip -q
success "pip 升級完成"

# 安裝 Python 依賴
echo ""
echo "安裝 Python 依賴套件..."
pip install -r requirements.txt -q
success "Python 依賴安裝完成"

# 設定環境變數檔案
echo ""
echo "設定環境變數..."
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        cp .env.example .env
        success "已從 .env.example 建立 .env 檔案"
    else
        # 如果沒有 .env.example，建立一個基本的 .env
        # 產生隨機密碼和金鑰
        if command -v openssl &> /dev/null; then
            ADMIN_PASS=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-25)
            SECRET_KEY=$(openssl rand -base64 48 | tr -d "=+/" | cut -c1-48)
            CSRF_KEY=$(openssl rand -base64 48 | tr -d "=+/" | cut -c1-48)
        else
            # 如果沒有 openssl，使用 /dev/urandom
            ADMIN_PASS=$(cat /dev/urandom | tr -dc 'a-zA-Z0-9' | fold -w 25 | head -n 1)
            SECRET_KEY=$(cat /dev/urandom | tr -dc 'a-zA-Z0-9' | fold -w 48 | head -n 1)
            CSRF_KEY=$(cat /dev/urandom | tr -dc 'a-zA-Z0-9' | fold -w 48 | head -n 1)
        fi
        
        cat > .env << EOF
# 資料庫設定
DATABASE_URL=

# 管理介面設定
ADMIN_USERNAME=admin
ADMIN_PASSWORD=$ADMIN_PASS
SECRET_KEY=$SECRET_KEY
CSRF_SECRET_KEY=$CSRF_KEY

# 安全設定
ALLOWED_DOMAINS=
RATE_LIMIT_PER_MINUTE=10

# Logging
LOG_LEVEL=INFO

# 外部網址（用於 Cloudflare Tunnel 等反向代理）
BASE_URL=http://localhost:8000
EOF
        success "已建立 .env 檔案（包含隨機產生的密碼和金鑰）"
        warning "請記下自動產生的 ADMIN_PASSWORD、SECRET_KEY 和 CSRF_SECRET_KEY"
    fi
else
    warning ".env 檔案已存在，跳過建立步驟"
fi

# 初始化資料庫
echo ""
echo "初始化資料庫..."
python init_db.py
success "資料庫初始化完成"

# 顯示下一步指示
echo ""
echo "==================================="
echo "安裝完成！"
echo "==================================="
echo ""
echo "下一步："
echo "1. 編輯 .env 檔案，設定以下重要項目："
echo "   - ADMIN_USERNAME: 管理員帳號（預設: admin）"
echo "   - ADMIN_PASSWORD: 管理員密碼（已自動產生，請記錄）"
echo "   - BASE_URL: 您的公開網址（例如: https://link.jw-albert.tw）"
echo ""
echo "2. 啟動服務："
echo "   開發模式: source venv/bin/activate && uvicorn main:app --reload --host 127.0.0.1 --port 8000"
echo "   或使用 systemd: 參考 README.md 中的 systemd 服務設定"
echo ""
echo "3. 訪問管理介面: http://localhost:8000/admin"
echo "   預設帳號: admin"
echo "   預設密碼: 請查看 .env 檔案中的 ADMIN_PASSWORD"
echo ""
if grep -q "ADMIN_PASSWORD=" .env 2>/dev/null; then
    ADMIN_PASS=$(grep "^ADMIN_PASSWORD=" .env | cut -d'=' -f2)
    echo "   當前密碼: $ADMIN_PASS"
fi
echo ""

success "安裝腳本執行完成！"


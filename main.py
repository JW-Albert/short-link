"""
FastAPI 主應用程式
實作短網址服務的 API 端點、轉址功能和管理介面
"""
from fastapi import FastAPI, Request, Response, HTTPException, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.exc import IntegrityError
from typing import Optional
import logging
from datetime import datetime
import uvicorn

from config import settings
from database import get_db, init_db
from models import ShortLinkCreate, ShortLinkResponse, ErrorResponse
from crud import (
    create_short_link,
    get_short_link_by_code,
    increment_visit_count,
    list_short_links,
    delete_short_link,
    get_short_link_count
)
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

# 設定日誌
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 建立 FastAPI 應用程式
app = FastAPI(
    title="短網址服務",
    description="一個安全、功能完整的短網址服務",
    version="1.0.0"
)

# Jinja2 模板
templates = Jinja2Templates(directory="templates")

# HTTP Bearer 認證
security = HTTPBearer(auto_error=False)

# 初始化資料庫（應用程式啟動時）
@app.on_event("startup")
async def startup_event():
    """應用程式啟動時的初始化"""
    init_db()
    logger.info("短網址服務啟動完成")


def get_client_ip(request: Request) -> str:
    """取得客戶端 IP（考慮反向代理）"""
    # 檢查 X-Forwarded-For header（由反向代理設定）
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        # 取第一個 IP（可能是客戶端真實 IP）
        return forwarded_for.split(",")[0].strip()
    # 備用：使用直接連線 IP
    return request.client.host if request.client else "unknown"


def log_request(request: Request, short_code: Optional[str] = None, long_url: Optional[str] = None):
    """記錄請求日誌"""
    client_ip = get_client_ip(request)
    user_agent = request.headers.get("User-Agent", "unknown")
    
    # 遮蔽敏感資訊
    safe_url = sanitize_log_url(long_url) if long_url else None
    
    log_msg = f"IP: {client_ip}, User-Agent: {user_agent[:100]}"
    if short_code:
        log_msg += f", Short Code: {short_code}"
    if safe_url:
        log_msg += f", URL: {safe_url}"
    
    logger.info(log_msg)


def verify_admin(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)) -> dict:
    """
    驗證管理員權限（用於 API 端點）
    
    Returns:
        解碼後的 token payload
    
    Raises:
        HTTPException: 如果認證失敗
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="需要認證"
        )
    
    payload = verify_token(credentials.credentials)
    if not payload or payload.get("username") != settings.admin_username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="無效的認證憑證"
        )
    
    return payload


# ========== API 端點 ==========

@app.post("/api/create", response_model=ShortLinkResponse)
async def create_short_url(
    request: Request,
    link_data: ShortLinkCreate,
    db=Depends(get_db)
):
    """
    建立短網址（公開 API）
    
    - 支援自定義短碼或自動生成
    - 實作 Rate Limiting
    - 驗證 URL 安全性
    """
    client_ip = get_client_ip(request)
    
    # Rate Limiting
    if not check_rate_limit(client_ip):
        log_request(request)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="請求過於頻繁，請稍後再試"
        )
    
    # 驗證目標 URL（防止開放轉址攻擊）
    is_valid, error_msg = validate_target_url(link_data.long_url)
    if not is_valid:
        log_request(request)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_msg or "無效的目標網址"
        )
    
    try:
        # 建立短網址（使用 ORM，防止 SQL 注入）
        short_link = create_short_link(
            db=db,
            long_url=link_data.long_url,
            custom_code=link_data.custom_code,
            created_by_ip=client_ip
        )
        
        # 記錄日誌
        log_request(request, short_link.short_code, link_data.long_url)
        
        # 建立完整短網址（使用設定檔中的 BASE_URL，適用於 Cloudflare Tunnel）
        base_url = settings.base_url.rstrip('/')
        short_url = f"{base_url}/{short_link.short_code}"
        
        return ShortLinkResponse(
            status="success",
            message="短網址建立成功",
            data={
                "short_code": short_link.short_code,
                "short_url": short_url,
                "long_url": link_data.long_url
            }
        )
    
    except IntegrityError:
        # 短碼已存在
        log_request(request, link_data.custom_code)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"短碼 '{link_data.custom_code}' 已存在，請選擇其他短碼"
        )
    except Exception as e:
        logger.error(f"建立短網址失敗: {e}")
        log_request(request)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="建立短網址時發生錯誤"
        )


@app.get("/{short_code}")
async def redirect_short_url(
    short_code: str,
    request: Request,
    db=Depends(get_db)
):
    """
    短網址轉址
    
    - 302 暫時轉址
    - 遞增訪問計數
    - 記錄訪問日誌
    """
    # 檢查保留路徑
    if short_code in ['admin', 'api', 'static', 'docs', 'redoc', 'openapi']:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="短碼不存在")
    
    # 查詢短網址（使用 ORM，防止 SQL 注入）
    short_link = get_short_link_by_code(db, short_code)
    
    if not short_link:
        log_request(request, short_code)
        # 返回友善的 404 頁面
        return templates.TemplateResponse(
            "404.html",
            {"request": request, "short_code": short_code},
            status_code=404
        )
    
    # 遞增訪問計數
    increment_visit_count(db, short_link)
    
    # 記錄訪問日誌
    log_request(request, short_code, short_link.long_url)
    
    # 302 暫時轉址
    return RedirectResponse(url=short_link.long_url, status_code=302)


# ========== 管理介面 ==========

@app.get("/admin", response_class=HTMLResponse)
async def admin_login_page(request: Request):
    """管理登入頁面"""
    csrf_token = generate_csrf_token()
    return templates.TemplateResponse(
        "admin_login.html",
        {"request": request, "csrf_token": csrf_token}
    )


@app.post("/admin/login")
async def admin_login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    csrf_token: str = Form(...)
):
    """管理員登入"""
    # 驗證 CSRF token
    if not verify_csrf_token(csrf_token):
        return templates.TemplateResponse(
            "admin_login.html",
            {
                "request": request,
                "error": "無效的 CSRF token",
                "csrf_token": generate_csrf_token()
            },
            status_code=400
        )
    
    # 驗證帳號密碼
    if username != settings.admin_username:
        logger.warning(f"登入失敗：使用者名稱錯誤 (IP: {get_client_ip(request)})")
        return templates.TemplateResponse(
            "admin_login.html",
            {
                "request": request,
                "error": "使用者名稱或密碼錯誤",
                "csrf_token": generate_csrf_token()
            },
            status_code=401
        )
    
    # 驗證密碼（使用 bcrypt）
    # 注意：第一次使用時需要產生雜湊，之後比較雜湊
    # 這裡簡化處理：直接比較明文（生產環境應預先雜湊）
    # 實際應用中，應該將管理員密碼雜湊後存在環境變數或資料庫
    hashed_password = get_password_hash(settings.admin_password)
    if not verify_password(password, hashed_password):
        # 如果密碼錯誤，檢查是否為初始預設密碼（向後相容）
        if password != settings.admin_password:
            logger.warning(f"登入失敗：密碼錯誤 (IP: {get_client_ip(request)})")
            return templates.TemplateResponse(
                "admin_login.html",
                {
                    "request": request,
                    "error": "使用者名稱或密碼錯誤",
                    "csrf_token": generate_csrf_token()
                },
                status_code=401
            )
    
    # 建立 JWT token
    access_token = create_access_token(data={"username": username, "sub": username})
    
    # 設定 cookie（HttpOnly, Secure 建議在 HTTPS 環境使用）
    response = RedirectResponse(url="/admin/dashboard", status_code=303)
    response.set_cookie(
        key="admin_token",
        value=access_token,
        httponly=True,
        secure=False,  # 生產環境應設為 True（HTTPS）
        samesite="lax",
        max_age=86400  # 24 小時
    )
    
    log_request(request)
    logger.info(f"管理員登入成功: {username}")
    return response


def get_admin_from_cookie(request: Request) -> dict:
    """從 Cookie 取得管理員認證（用於模板路由）"""
    token = request.cookies.get("admin_token")
    if not token:
        return None
    
    payload = verify_token(token)
    if not payload or payload.get("username") != settings.admin_username:
        return None
    
    return payload


@app.get("/admin/dashboard", response_class=HTMLResponse)
async def admin_dashboard(
    request: Request,
    page: int = 1,
    search: Optional[str] = None,
    db=Depends(get_db)
):
    """管理後台儀表板"""
    # 檢查認證
    admin = get_admin_from_cookie(request)
    if not admin:
        return RedirectResponse(url="/admin", status_code=303)
    
    # 分頁設定
    per_page = 20
    skip = (page - 1) * per_page
    
    # 查詢短網址列表
    links = list_short_links(db, skip=skip, limit=per_page, search=search)
    total_count = get_short_link_count(db)
    total_pages = (total_count + per_page - 1) // per_page
    
    csrf_token = generate_csrf_token()
    
    log_request(request)
    
    return templates.TemplateResponse(
        "admin_dashboard.html",
        {
            "request": request,
            "links": links,
            "page": page,
            "total_pages": total_pages,
            "total_count": total_count,
            "search": search or "",
            "csrf_token": csrf_token,
            "admin_username": admin.get("username")
        }
    )


@app.post("/admin/delete/{short_code}")
async def admin_delete_link(
    short_code: str,
    request: Request,
    csrf_token: str = Form(...),
    db=Depends(get_db)
):
    """刪除短網址"""
    # 檢查認證
    admin = get_admin_from_cookie(request)
    if not admin:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    
    # 驗證 CSRF token
    if not verify_csrf_token(csrf_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="無效的 CSRF token")
    
    # 查詢並刪除
    short_link = get_short_link_by_code(db, short_code)
    if not short_link:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    
    delete_short_link(db, short_link)
    log_request(request, short_code)
    logger.info(f"管理員刪除短網址: {short_code} (by {admin.get('username')})")
    
    return RedirectResponse(url="/admin/dashboard", status_code=303)


@app.post("/admin/logout")
async def admin_logout(request: Request):
    """管理員登出"""
    response = RedirectResponse(url="/admin", status_code=303)
    response.delete_cookie("admin_token")
    log_request(request)
    return response


# ========== 管理 API（JSON）==========

@app.get("/api/admin/stats")
async def admin_stats(
    request: Request,
    admin: dict = Depends(verify_admin),
    db=Depends(get_db)
):
    """取得統計資訊（需要 API 認證）"""
    total_count = get_short_link_count(db)
    log_request(request)
    return {
        "status": "success",
        "data": {
            "total_links": total_count
        }
    }


# ========== 健康檢查 ==========

@app.get("/health")
async def health_check():
    """健康檢查端點"""
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


if __name__ == "__main__":
    # 內部監聽 localhost（對外透過 Cloudflare Tunnel）
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=True
    )


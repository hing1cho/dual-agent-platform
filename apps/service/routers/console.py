"""console 域路由（FE1 T01，specs/frontend-fe1 design §1）：控制台静态托管。

模式逐字沿用 observability.py:/widget 先例（FileResponse 相对 cwd 的
os.path.join("apps",…) 写法——隐含约束"从仓库根启动 uvicorn"，install.sh
WorkingDirectory=$REPO_ROOT 已保证）。静态资产文件名单层白名单
`[a-z0-9_.-]`+固定根目录拼接，拒绝 `..`/子目录（路径穿越防护，S1）；
本路由器只托管文件，零业务逻辑、零数据读取（前端纯消费既有端点）。
"""
import os
import re

from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter()

_FNAME_RE = re.compile(r"^[a-z0-9_.-]+$")
_MEDIA_TYPES = {
    ".html": "text/html",
    ".js": "application/javascript",
    ".css": "text/css",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}


def _serve_console(static_root: str, fname: str):
    """白名单校验+固定根拼接后 FileResponse；不合法=404（存在性不泄漏不适用于
    纯静态托管，统一 404 即可）。"""
    if not _FNAME_RE.match(fname or "") or ".." in (fname or ""):
        from fastapi.responses import JSONResponse
        return JSONResponse({"error": {"code": "E_NOT_FOUND", "message": "not found",
                                       "request_id": ""}}, status_code=404)
    path = os.path.join(static_root, fname)
    if not os.path.isfile(path):
        from fastapi.responses import JSONResponse
        return JSONResponse({"error": {"code": "E_NOT_FOUND", "message": "not found",
                                       "request_id": ""}}, status_code=404)
    ext = os.path.splitext(fname)[1]
    return FileResponse(path, media_type=_MEDIA_TYPES.get(ext, "application/octet-stream"))


_STATIC_ROOT = os.path.join("apps", "service", "static", "console")
_TOUR_ROOT = os.path.join("apps", "service", "static", "tour")


@router.get("/console")
def console_index():
    return _serve_console(_STATIC_ROOT, "index.html")


@router.get("/console/{fname}")
def console_asset(fname: str):
    return _serve_console(_STATIC_ROOT, fname)


# 一键演示动线页（FE1 T04，specs/frontend-fe1 design §4/S8）：纯静态导航辅助物，
# 零 API 数据依赖；托管仍在本路由器（=T01 授权的新文件内，main.py 接线零增量）。
@router.get("/tour")
def tour_index():
    return _serve_console(_TOUR_ROOT, "index.html")


@router.get("/tour/{fname}")
def tour_asset(fname: str):
    return _serve_console(_TOUR_ROOT, fname)

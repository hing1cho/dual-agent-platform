"""访客双层限流器（2026-12-03 作品集形态·访客试用批）。

两层独立计数，落 SQLite（logs/public_limit.db，与 AUDIT_PATH 同为仓库根相对约定）：
  第一层 per-IP：滑动窗口 1 小时内，单 IP 最多 PUBLIC_RATE_IP 次（默认 10）；
  第二层 全站：自然日（服务器本地时区）总配额 PUBLIC_RATE_GLOBAL 次（默认 200）。
超限抛 PublicLimitExceeded（scope="ip"/"global"），由路由层转 429 E_RATE_LIMIT
+ 友好话术；仅「通过检查的请求」才记录——被拒请求不计入配额。

设计约束（demo 部署形态=单进程 uvicorn）：
  - 每次检查独立建连/关闭，无长连接与线程共享面；
  - 时钟可注入（now 参数）——测试滑窗过期不必真等一小时；
  - 每次检查顺手清理 25 小时前的旧行，表不无限增长；
  - 数值支持环境变量覆盖，调用时读取（测试可 monkeypatch env）。
"""
import os
import sqlite3
from datetime import timedelta

from base import clock

DB_PATH = os.path.join("logs", "public_limit.db")
_WINDOW = timedelta(hours=1)
_PRUNE_AFTER = timedelta(hours=25)


class PublicLimitExceeded(Exception):
    """双层限流命中。

    scope="ip"：单访客滑窗超限（1 小时内超 PUBLIC_RATE_IP）；
    scope="global"：全站自然日配额用尽（超 PUBLIC_RATE_GLOBAL）。
    limit=命中的那层上限数值（响应话术可引用）。
    """

    def __init__(self, scope: str, limit: int):
        self.scope = scope
        self.limit = limit
        super().__init__(
            f"public rate limit exceeded: scope={scope} limit={limit}")


def _limits() -> tuple:
    """读取双层上限（调用时读 env——测试/运维可运行时覆盖，无需重启进程）。"""
    ip_cap = int(os.environ.get("PUBLIC_RATE_IP", "10"))
    global_cap = int(os.environ.get("PUBLIC_RATE_GLOBAL", "200"))
    return ip_cap, global_cap


def _connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS public_hit("
        " ip TEXT NOT NULL, ts TEXT NOT NULL)")
    return conn


def ip_from_request(client_host: str, forwarded_for) -> str:
    """访客 IP 归一：反代环境取 X-Forwarded-For 首跳；缺省回退 client.host。

    截断到 64 字符防异常头撑库；空串归 "unknown"（仍受全站配额约束）。
    """
    if forwarded_for:
        first = str(forwarded_for).split(",")[0].strip()
        if first:
            return first[:64]
    return (client_host or "unknown")[:64]


def check_and_record(ip: str, now=None) -> None:
    """检查双层限流；两层均通过则记录一次访问，超限抛 PublicLimitExceeded。

    检查顺序：先 per-IP 滑窗、后全站日配额——单访客刷量先在第一层弹开，
    不消耗全站配额的判定读数（配额只被真实放行的请求消耗）。
    """
    now = now or clock.now()
    ip_cap, global_cap = _limits()
    conn = _connect()
    try:
        # 旧行清理：保留最近 25 小时（滑窗 1 小时的 25 倍余量，日配额按自然日
        # 统计 substr(ts,1,10)，25 小时前记录对两种口径都已无影响）。
        conn.execute("DELETE FROM public_hit WHERE ts < ?",
                     ((now - _PRUNE_AFTER).isoformat(timespec="seconds"),))
        window_start = (now - _WINDOW).isoformat(timespec="seconds")
        ip_count = conn.execute(
            "SELECT COUNT(*) FROM public_hit WHERE ip=? AND ts>=?",
            (ip, window_start)).fetchone()[0]
        if ip_count >= ip_cap:
            raise PublicLimitExceeded("ip", ip_cap)
        today = now.strftime("%Y-%m-%d")
        global_count = conn.execute(
            "SELECT COUNT(*) FROM public_hit WHERE substr(ts,1,10)=?",
            (today,)).fetchone()[0]
        if global_count >= global_cap:
            raise PublicLimitExceeded("global", global_cap)
        conn.execute("INSERT INTO public_hit(ip, ts) VALUES(?,?)",
                     (ip, now.isoformat(timespec="seconds")))
        conn.commit()
    finally:
        conn.close()


def reset_all() -> None:
    """清空限流记录（测试/运维专用；生产正常路径不调用）。"""
    conn = _connect()
    try:
        conn.execute("DELETE FROM public_hit")
        conn.commit()
    finally:
        conn.close()

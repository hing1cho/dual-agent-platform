"""认证核心（切片 2 design §4）：login_user / login_service / logout。

全部经 platform.db（调用方传入连接）；失败统一 AuthError——不区分
"用户不存在/密码错误/已停用"（specs.md S1 存在性不泄漏）。
token=secrets.token_hex(12)（24 位 hex），登出=删行；Demo 不过期（诚实矩阵标注）。
零新增第三方依赖，仅标准库。pbkdf2 算法单一来源在本模块，种子脚本复用。
"""
import hashlib
import json
import secrets

# 时钟注入约定（契约 §3）：auth_tokens 无时效逻辑（Demo 不过期），created_at 仅记录；
# 默认取种子固定时钟，注入点保留为 now 参数。
DEFAULT_NOW = "2026-11-14T00:00:00"

PBKDF2_ITERATIONS = 100_000  # design §1；data/synthetic/seed.py 复用本实现

AUTH_MESSAGE = "认证失败"  # 统一 message：不区分用户不存在/密码错误/已停用

SEAT_MESSAGE = "seat_limit_exceeded"  # specs.md S8：message 含 seat_limit_exceeded


class AuthError(Exception):
    """认证失败（统一错误，不携带具体原因）。"""

    def __init__(self, message: str = AUTH_MESSAGE):
        super().__init__(message)
        self.message = message


class SeatError(Exception):
    """席位耗尽（同租户并发人类 token 达 seat_limit；specs.md S8）。"""

    def __init__(self, message: str = SEAT_MESSAGE):
        super().__init__(message)
        self.message = message


def check_seats(db, tenant_id: str) -> None:
    """席位薄层（design §2）：同租户有效人类 token 数 >= seat_limit → SeatError。

    只数 principal_type='user'（service token 不占人类席位）；登出=删行即释放。
    未注册租户 fail closed 按 AuthError（login_user 路径下不可达，保留守护）。
    """
    row = db.execute(
        "SELECT seat_limit FROM tenants WHERE id=?", (tenant_id,)
    ).fetchone()
    if row is None:
        raise AuthError()
    seat_limit = row[0]
    n_human = db.execute(
        "SELECT COUNT(*) FROM auth_tokens"
        " WHERE tenant_id=? AND principal_type='user'",
        (tenant_id,),
    ).fetchone()[0]
    if n_human >= seat_limit:
        raise SeatError()


def hash_secret(secret: str, salt_hex: str) -> str:
    """pbkdf2_hmac('sha256', secret, salt, 100_000) 的 hex；salt 为 16 位 hex。"""
    return hashlib.pbkdf2_hmac(
        "sha256", secret.encode("utf-8"), bytes.fromhex(salt_hex), PBKDF2_ITERATIONS
    ).hex()


def login_user(db, username: str, password: str, now: str = DEFAULT_NOW) -> dict:
    """用户登录：校验通过则签发 token 并入 auth_tokens。"""
    row = db.execute(
        "SELECT id, password_hash, password_salt, tenant_id, role"
        " FROM users WHERE username=? AND active=1",
        (username,),
    ).fetchone()
    if row is None or hash_secret(password, row[2]) != row[1]:
        raise AuthError()
    user_id, _stored_hash, _salt, tenant_id, role = row
    check_seats(db, tenant_id)  # 席位薄层（S8）：仅凭据有效后检查，只约束人类登录
    token = secrets.token_hex(12)
    db.execute(
        "INSERT INTO auth_tokens(token, principal_type, principal_id, tenant_id,"
        " role, actions, created_at) VALUES(?,?,?,?,?,NULL,?)",
        (token, "user", user_id, tenant_id, role, now),
    )
    db.commit()
    return {
        "token": token,
        "principal_type": "user",
        "principal_id": user_id,
        "tenant_id": tenant_id,
        "role": role,
        "actions": None,
    }


def login_service(db, client_id: str, client_secret: str, now: str = DEFAULT_NOW) -> dict:
    """service account 登录：校验通过则签发 token，actions=白名单 JSON。"""
    row = db.execute(
        "SELECT id, client_secret_hash, client_secret_salt, tenant_id, actions"
        " FROM service_accounts WHERE name=? AND active=1",
        (client_id,),
    ).fetchone()
    if row is None or hash_secret(client_secret, row[2]) != row[1]:
        raise AuthError()
    sa_id, _stored_hash, _salt, tenant_id, actions_json = row
    token = secrets.token_hex(12)
    db.execute(
        "INSERT INTO auth_tokens(token, principal_type, principal_id, tenant_id,"
        " role, actions, created_at) VALUES(?,?,?,?,NULL,?,?)",
        (token, "service", sa_id, tenant_id, actions_json, now),
    )
    db.commit()
    return {
        "token": token,
        "principal_type": "service",
        "principal_id": sa_id,
        "tenant_id": tenant_id,
        "role": None,
        "actions": json.loads(actions_json),
    }


def logout(db, token: str) -> bool:
    """登出：删 token 行（立即失效）；无效 token 抛 AuthError。"""
    cur = db.execute("DELETE FROM auth_tokens WHERE token=?", (token,))
    db.commit()
    if cur.rowcount == 0:
        raise AuthError()
    return True


def resolve_token(db, token: str):
    """按 token 查 principal（design §4 中间件取数）；无效/已登出返回 None。

    返回形状与 login_* 一致（rbac.authorize 直接消费）；actions 为 JSON 白名单。
    """
    row = db.execute(
        "SELECT principal_type, principal_id, tenant_id, role, actions"
        " FROM auth_tokens WHERE token=?",
        (token,),
    ).fetchone()
    if row is None:
        return None
    ptype, principal_id, tenant_id, role, actions_json = row
    return {
        "token": token,
        "principal_type": ptype,
        "principal_id": principal_id,
        "tenant_id": tenant_id,
        "role": role,
        "actions": json.loads(actions_json) if actions_json else None,
    }

"""测试级时钟夹具（design §10 契约 §3：验收以 env 固定钟端到端可复现）。

背景：test_statement_endpoint_csv_summary_tiers_disputed_shadow_note 的
种子数据与 month 查询写死 2026-11；真实时钟跨月后 chat 计量行落入下月窗口，
被对账单自然月过滤，断言红。此处仅对该用例注入固定钟（回到种子所在月），
不改任何断言、不改被测代码语义——让测试按自身设定的时间语境复现。

夹具 autouse 但按 nodeid 精准匹配；其余用例零环境改动（含 test_clock 的
real/fixed 覆盖）。start_server 起的 uvicorn 子进程继承本进程 env，
审计时钟收拢后（base/audit/log.py 走 base.clock.now）固定钟对该用例生效。
"""
import os
import shutil
import sqlite3
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# 测试库隔离（生产安全地基）
# 22 个测试历史直连 data/tenants/*.db 并含写操作，曾真实污染源库。
# 这里在 collection 之前（模块 import 时）一次性：
#   1) 把 data/tenants/*.db 复制到会话隔离目录；
#   2) 设 TENANT_DB_DIR，令 open_tenant_db / deps.PLATFORM_PATH 走隔离库
#      （uvicorn 子进程继承 env，自动生效）；
#   3) patch sqlite3.connect，把任何硬编码指向源库目录的连接重定向到隔离库
#      ——覆盖那些不走 open_tenant_db、直接 os.path.join("data","tenants") 的测试。
# 生产代码不感知本文件；未设 TENANT_DB_DIR 时行为与历史完全一致。
# ---------------------------------------------------------------------------
_REPO = Path(__file__).resolve().parents[1]
_SRC_TENANTS = _REPO / "data" / "tenants"
_ISOLATED = _REPO / ".pytest_tmp" / "_isolated_tenants"
_BASELINE = _REPO / ".pytest_tmp" / "_baseline_tenants"


# 只隔离真正的租户库（platform.db + 注册租户），跳过回放/评测产物库
# （general_chat_readonly_replay.db / tool_replay.db 等——它们不是 open_tenant_db 目标）
_TENANT_DB_NAMES = ("platform.db", "retail_demo_1.db", "retail_demo_2.db",
                    "factory_demo.db", "factory_demo_2.db")


def _copy_tenant_dbs(src_dir: Path, dst_dir: Path):
    # pytest --basetemp 清空 .pytest_tmp 可能发生在 conftest import 之后，
    # 这里防御性重建目录（幂等）。
    dst_dir.mkdir(parents=True, exist_ok=True)
    for name in _TENANT_DB_NAMES:
        src = src_dir / name
        dst = dst_dir / name
        if not src.exists():
            continue
        # 保持 inode 不变（原地覆盖内容）：uvicorn 子进程可能已持有该文件句柄，
        # 若替换 inode（shutil.copy 默认截断重写虽同源但语义等价，这里显式
        # 用 read+write 保证句柄指向同一 inode，避免 WAL/journal 错配）。
        data = src.read_bytes()
        with open(dst, "wb") as f:
            f.write(data)


def _setup_isolated_tenants():
    if os.environ.get("PYTEST_TENANT_ISOLATION") == "1":
        return  # 已初始化（防止重复 import）
    _ISOLATED.mkdir(parents=True, exist_ok=True)
    _BASELINE.mkdir(parents=True, exist_ok=True)
    # 基线只读一次：session 开始时从源库复制到 .pytest_tmp 内部，
    # 之后 per-test 从基线复制（避开 sandbox 对源库目录的并发路径代理）。
    _copy_tenant_dbs(_SRC_TENANTS, _BASELINE)
    _copy_tenant_dbs(_BASELINE, _ISOLATED)
    os.environ["TENANT_DB_DIR"] = str(_ISOLATED)
    os.environ["PYTEST_TENANT_ISOLATION"] = "1"
    # 测试跑在隔离沙库：放行全部工具写以验证真实执行；
    # 生产默认 shadow（见 base/ops/release.py），必须显式 promote。
    os.environ["RELEASE_MODE"] = "full"

    _real_connect = sqlite3.connect
    _src = str(_SRC_TENANTS.resolve())

    def _isolated_connect(database, *args, **kwargs):
        try:
            p = Path(str(database)).resolve()
            if p.parent == Path(_src) and p.name in _TENANT_DB_NAMES:
                database = str(_ISOLATED / p.name)
        except (TypeError, ValueError, OSError):
            pass
        return _real_connect(database, *args, **kwargs)

    sqlite3.connect = _isolated_connect


_setup_isolated_tenants()

_TARGET = "test_statement_endpoint_csv_summary_tiers_disputed_shadow_note"
_FIXED_TS = "2026-11-30T23:00:00"
_KEYS = ("CLOCK_SOURCE", "CLOCK_FIXED_TS")


@pytest.fixture(autouse=True)
def _reset_isolated_tenants(request):
    """每个测试前把隔离库重置回干净源库，杜绝测试间状态污染。

    源库只读复制（shutil.copy2），永不写入；uvicorn 子进程继承 TENANT_DB_DIR，
    指向同一隔离目录，重置发生在 fixture setup 阶段（子进程启动前）。
    """
    if os.environ.get("PYTEST_TENANT_ISOLATION") != "1":
        yield
        return
    # API 级测试（含 start_server）自带 reset_state() 重建种子库，跳过 here，
    # 避免与 uvicorn 子进程持有的连接/种子重建打架。
    _API_FIXTURES = {"fresh", "base", "proc", "server", "api"}
    if not (_API_FIXTURES & set(request.fixturenames)):
        # basetemp 被清空时重建 baseline（源库只读，不污染源库）
        if not any((_BASELINE / n).exists() for n in _TENANT_DB_NAMES):
            _copy_tenant_dbs(_SRC_TENANTS, _BASELINE)
        _copy_tenant_dbs(_BASELINE, _ISOLATED)
    yield


@pytest.fixture(autouse=True)
def _billing_statement_fixed_clock(request):
    if request.node.name != _TARGET:
        yield
        return
    saved = {k: os.environ.get(k) for k in _KEYS}
    os.environ["CLOCK_SOURCE"] = "fixed"
    os.environ["CLOCK_FIXED_TS"] = _FIXED_TS
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

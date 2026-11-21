"""F-13 场景包 schema v1 校验器（B-S7 specs.md S1 / design §1）。

标准槽位（共享底座规格 F-13 行）：platform/scenario/pack_version/synthetic/
escalation_keywords/block_keywords/intents[]；可选槽位：合规词表/评测集指针/扩展点占位。
validate_pack 为纯函数：返回 (ok, first_error)，first_error 含字段路径；
loader 层（T02）负责把它转成 LoadError（违规拒载，不降级不跳过）。

扩展点三字段（documents_adapter/cost_model/approval_chain）仅占位声明：
本模块只校验其形状（dict），不执行任何值——实现于后续切片（design §6 桩表）。

SEC1 加严（specs/sec1-safety-hardening specs.md S8，CHANGE-PLAN-SEC1-v1 ②）：
fallback_answer 必填非空+fallback_status ∈ {unresolved, escalated}（resolved
禁用=防未命中误计费）+intents[].keywords 非空列表——审计 Must 5 三漏洞修复；
既有四包合规核实=零补包（tests/test_pack_schema_strict.py 正向）。
"""
import re

PLATFORMS = {"service", "factory"}
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")

REQUIRED_SLOTS = [
    "platform", "scenario", "pack_version", "synthetic",
    "escalation_keywords", "block_keywords", "intents",
    "fallback_answer",  # SEC1 T07/S8（CHANGE-PLAN-SEC1-v1 ②）：fallback 必填
    "fallback_status",  # SEC1 T07/S8：枚举校验锚点（缺省判由 REQUIRED 承载）
]
INTENT_REQUIRED = ["name", "keywords", "answer_template"]
OPTIONAL_EXTENSION_POINTS = {"documents_adapter", "cost_model", "approval_chain"}
# fallback_status 枚举（SEC1 S8：resolved 禁用——未命中被当 resolved=误计费口径）
FALLBACK_STATUSES = ("unresolved", "escalated")


def _first_error_of(*errors):
    """多错并存只报首个（specs.md S1）。errors 为 (field_path, message) 或 None。"""
    for e in errors:
        if e is not None:
            return f"{e[0]}: {e[1]}"
    return None


def _check_platform(pack):
    v = pack.get("platform")
    if not isinstance(v, str) or v not in PLATFORMS:
        # 消息含契约短语「platform 校验失败」（tests/contract/test_consumer_a.py 兼容）
        return ("platform",
                f"platform 校验失败: 须为 {sorted(PLATFORMS)} 之一，得到 {v!r}")
    return None


def _check_scenario(pack):
    v = pack.get("scenario")
    if not isinstance(v, str) or not v.strip():
        return ("scenario", "须为非空字符串")
    return None


def _check_pack_version(pack):
    v = pack.get("pack_version")
    if not isinstance(v, str) or not SEMVER_RE.match(v):
        return ("pack_version", f"须为语义版本 x.y.z，得到 {v!r}")
    return None


def _check_synthetic(pack):
    if pack.get("synthetic") is not True:
        return ("synthetic", "合成演示包必须 synthetic=true（铁律 1）")
    return None


def _check_str_list(pack, field):
    v = pack.get(field)
    if not isinstance(v, list) or not all(isinstance(k, str) and k for k in v):
        return (field, "须为非空字符串列表")
    return None


def _check_intents(pack):
    intents = pack.get("intents")
    if not isinstance(intents, list) or not intents:
        return ("intents", "须为非空 intents 列表")
    for i, intent in enumerate(intents):
        if not isinstance(intent, dict):
            return (f"intents[{i}]", "须为对象")
        for key in INTENT_REQUIRED:
            v = intent.get(key)
            if key == "keywords":
                # SEC1 S8：keywords 空列表拒载（all([]) 真空=旧校验漏洞）
                if (not isinstance(v, list) or not v
                        or not all(isinstance(k, str) and k for k in v)):
                    return (f"intents[{i}].keywords", "须为非空字符串列表")
            elif not isinstance(v, str) or not v:
                return (f"intents[{i}].{key}", "须为非空字符串")
    return None


def _check_fallback(pack):
    """SEC1 S8 加严：fallback_answer 非空+fallback_status ∈ {unresolved,
    escalated}（resolved 禁用——防未命中误计费）。"""
    fa = pack.get("fallback_answer")
    if not isinstance(fa, str) or not fa.strip():
        return ("fallback_answer", "须为非空字符串")
    fs = pack.get("fallback_status")
    if fs not in FALLBACK_STATUSES:
        return ("fallback_status",
                f"须为 {sorted(FALLBACK_STATUSES)} 之一（resolved 禁用），得到 {fs!r}")
    return None


def _check_extension_points(pack):
    """扩展点占位仅校验形状（dict，键白名单），透传不执行（specs.md S6）。"""
    ep = pack.get("extension_points")
    if ep is None:
        return None
    if not isinstance(ep, dict):
        return ("extension_points", "须为对象（占位声明）")
    unknown = set(ep) - OPTIONAL_EXTENSION_POINTS
    if unknown:
        return ("extension_points", f"未知扩展点槽位 {sorted(unknown)}")
    return None


def validate_pack(pack):
    """校验场景包 dict：返回 (ok, first_error)；ok=True 时 first_error=None。"""
    if not isinstance(pack, dict):
        return False, "pack: 须为 JSON 对象"
    # platform 是包归属判别字段（E6 语义）：存在即先校验其值——归属非法直接拒载，
    # 不让"缺其他槽位"的报错遮蔽归属错误（消费者契约短语承载于此）。
    if "platform" in pack:
        err = _check_platform(pack)
        if err is not None:
            return False, f"{err[0]}: {err[1]}"
    missing = [k for k in REQUIRED_SLOTS if k not in pack]
    if missing:
        # 缺失槽位按槽位顺序报首个（首个违例字段）
        return False, f"{missing[0]}: 缺失必填槽位"
    err = _first_error_of(
        _check_platform(pack),
        _check_scenario(pack),
        _check_pack_version(pack),
        _check_synthetic(pack),
        _check_str_list(pack, "escalation_keywords"),
        _check_str_list(pack, "block_keywords"),
        _check_intents(pack),
        _check_fallback(pack),  # SEC1 S8 加严（变更单②）
        _check_extension_points(pack),
    )
    return (True, None) if err is None else (False, err)

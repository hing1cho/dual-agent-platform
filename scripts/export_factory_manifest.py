#!/usr/bin/env python3
"""出厂审计报表（A M5 T02，specs/a-m5-privatization-poc specs.md S2/design §2；
FR-A10 平台增量=数据出厂清单）。

汇总导出 reports/factory_manifest_<seed>.json（seed=仓库主种子 20261114，
机器派生自 knowledge_manifest["seed"] 非硬编码）：
- 标注（首键=文件头标注，铁律 1 导出物全覆盖；export_weekly_report ANNOTATION 同款句式）
- seed_manifests：各生成器 manifest 汇总（knowledge/qa_eval/parse_samples/cpq/
  cwru external 五份文件全量嵌入=schema/数量/seed 承载）+workorder 派生段
  （无 manifest 文件：apps/factory/workorder_seed.py WORKORDER_SEED 字面常量派生
  ——design §2 输入清单含 workorder，汇总形态=源码常量派生并登记 source 指针）
- file_checksums：KEY_FILES 逐文件 sha256（显式关键文件清单=design §2"关键文件
  清单"；生成器 manifest+评测集/语料/本体关键件，排除运行期状态件）
- synthetic_label_check：逐 manifest synthetic:true 断言（design §2"逐 manifest
  synthetic:true 断言"机器判据；反题=缺键判 False）
- base_version：base/__version__
- generated_at：FIXED_TS 注入钟（单一来源=data/synthetic/seed.py FIXED_TS 经
  importlib spec 装载；契约 §3 时钟纪律——脚本缺省注入钟非系统取时，两次运行
  diff=0；--now 可再注入）
两次运行 diff=0（FIXED_TS）为验收判据（accept_a5 检查③）；导出物不入 git
（.gitignore reports/factory_manifest_*.json；EXECUTION-NOTES §1.5 生成物裁决）。
仅标准库；零出站。
"""
import hashlib
import importlib.util
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

REPORTS_DIR = os.path.join(REPO_ROOT, "reports")

# 生成器 manifest 清单（design §2：qa_eval/parse_samples/cpq/cwru external +
# 仓库主种子 manifest=gen_data.write_manifest；全量嵌入=schema/数量/seed 承载）
MANIFEST_PATHS = (
    "data/synthetic/knowledge_manifest.json",
    "data/factory/qa_eval/manifest.json",
    "data/factory/parse_samples/manifest.json",
    "data/factory/cpq/manifest.json",
    "data/factory/external/manifest.json",
)

# 关键文件 checksum 清单（design §2"+关键文件清单"；manifest 五件+seed 固定
# 生成关键件；运行期状态件（data/eval/.last_regression_state.json 等）不入单）
KEY_FILES = MANIFEST_PATHS + (
    "data/synthetic/digital3c_seed.json",
    "data/synthetic/injection_knowledge_cases.json",
    "data/factory/qa_eval/cases.json",
    "data/factory/qa_eval/kb_map.json",
    "data/factory/parse_samples/truth.json",
    "data/factory/cpq/factory_demo.json",
    "data/factory/cpq/factory_demo_2.json",
    "data/factory/external/cwru_eval.json",
    "data/factory/external/cwru_spec.json",
    "data/factory/external/kb_map.json",
)

# FIXED_TS 单一来源=data/synthetic/seed.py（data/ 非包目录，importlib spec 装载）
_SEED_SPEC = importlib.util.spec_from_file_location(
    "a5_seed_fixedts", os.path.join(REPO_ROOT, "data", "synthetic", "seed.py"))
_SEED_REF = importlib.util.module_from_spec(_SEED_SPEC)
_SEED_SPEC.loader.exec_module(_SEED_REF)
FIXED_TS = _SEED_REF.FIXED_TS  # "2026-11-14T00:00:00"（seed.py 单一来源）

ANNOTATION = "合成演示数据 · 规则替身（非模型判定）· 只计量不收费"


def synthetic_label_check(manifests: dict) -> dict:
    """逐 manifest synthetic:true 断言（纯函数；反题=缺键/False → False）。"""
    checks = {}
    for rel, manifest in sorted(manifests.items()):
        checks[rel] = manifest.get("synthetic") is True
    return checks


def _workorder_summary() -> dict:
    """workorder 派生段（design §2 输入清单含 workorder；无 manifest 文件，
    字面常量派生+source 指针登记）。"""
    from apps.factory.workorder_seed import WORKORDER_SEED
    status_counts = {}
    for wo in WORKORDER_SEED:
        status_counts[wo["status"]] = status_counts.get(wo["status"], 0) + 1
    return {"source": "apps/factory/workorder_seed.py WORKORDER_SEED",
            "seed": 20261121, "total": len(WORKORDER_SEED),
            "status_counts": status_counts, "synthetic": True}


def build_report(now: str = FIXED_TS) -> dict:
    """组装出厂报表（S2 五字段+标注；纯读+派生，零业务写）。"""
    manifests = {}
    for rel in MANIFEST_PATHS:
        with open(os.path.join(REPO_ROOT, rel), encoding="utf-8") as f:
            manifests[rel] = json.load(f)
    seed_manifests = {rel: {"seed": m["seed"], "synthetic": m["synthetic"],
                            "manifest": m}
                      for rel, m in sorted(manifests.items())}
    seed_manifests["workorder_seed"] = _workorder_summary()
    file_checksums = {}
    for rel in KEY_FILES:
        with open(os.path.join(REPO_ROOT, rel), "rb") as f:
            file_checksums[rel] = hashlib.sha256(f.read()).hexdigest()
    checks = synthetic_label_check(manifests)
    checks["all_pass"] = all(checks[rel] for rel in MANIFEST_PATHS)
    return {
        "标注": f"{ANNOTATION}；出厂审计报表=数据出厂清单（seed 汇总/checksum/"
                "合成标注核对）",
        "generated_at": now,           # 注入钟（FIXED_TS 缺省=两次 diff=0）
        "base_version": __import__("base").__version__,
        "seed_manifests": seed_manifests,
        "file_checksums": file_checksums,
        "synthetic_label_check": checks,
    }


def report_path(report: dict) -> str:
    """reports/factory_manifest_<seed>.json（seed=主种子机器派生）。"""
    seed = report["seed_manifests"][
        "data/synthetic/knowledge_manifest.json"]["seed"]
    return os.path.join(REPORTS_DIR, f"factory_manifest_{seed}.json")


def write_report(out_path: str = None, now: str = FIXED_TS) -> str:
    """构建+落盘（无 sort_keys=插入序，标注保持首键；缺省路径按 seed 命名）。"""
    report = build_report(now=now)
    if out_path is None:
        out_path = report_path(report)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return out_path


def main() -> int:
    now = FIXED_TS
    out_dir = None
    args = sys.argv[1:]
    if "--now" in args:
        now = args[args.index("--now") + 1]
    if "--out-dir" in args:
        out_dir = args[args.index("--out-dir") + 1]
    report = build_report(now=now)
    if out_dir:
        seed = report["seed_manifests"][
            "data/synthetic/knowledge_manifest.json"]["seed"]
        path = os.path.join(out_dir, f"factory_manifest_{seed}.json")
    else:
        path = report_path(report)
    write_report(path, now=now)
    print(f"合成演示数据出厂报表已导出：{path}（generated_at={now}；"
          f"checksum {len(report['file_checksums'])} 件；"
          f"synthetic_label_check all_pass={report['synthetic_label_check']['all_pass']}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())

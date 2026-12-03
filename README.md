# FactoryAgent × ServiceAgent 双产品 Demo（产品仓库）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费——界面/报告/导出物全覆盖标注，不声称上线。

两个独立 B2B 垂直 Agent 产品——A=FactoryAgent（制造：知识管道+RAG 问答+CPQ 报价+设备工单）、B=ServiceAgent（零售/电商：客服对话+工具编排+按办结计费）——消费同一套共享底座（`base/`：多租户/网关/知识/对话/工作流/计费/评测/安全/trace/工具编排/合规/发布档位）。单服务双域：B 侧 `/api/*`，A 侧 `/factory/api/*`（同 uvicorn 同端口）。

## 快速开始

```bash
# 0) 依赖（首次）：python3 -m venv .venv && .venv/bin/pip install -r requirements.lock.txt
# 1) 重建种子（确定性：固定 seed，两次运行逐字节一致；演示数据全部合成）
.venv/bin/python data/synthetic/seed.py
# 2) 起服务（单服务双域，端口 8000）
.venv/bin/python -m uvicorn apps.service.main:app --port 8000
# 3) 日常门禁（seed 确定性 + pytest 全量分块 + 卫生扫描 + 服务冒烟，约 8 分钟）
bash scripts/check.sh
# 4) 全量测试
.venv/bin/python -m pytest tests/ -q
```

> 真模型轨（可选）：`export MODEL_API_KEY=$(security find-generic-password -s MODEL_API_KEY -w)` 后经租户 tenant_config 切 gateway_mode=model；**无 key=自动降级 rule_stand_in**（界面标注"非模型判定"，不冒充真模型效果）。

## 仓库结构（作品集形态，2026-12-03 瘦身）

```
demo/
├── apps/
│   ├── service/               # B=ServiceAgent（routers/ 判定/计费/看板/影子/工具编排/合规）
│   └── factory/               # A=FactoryAgent（解析/检索/RAG/补录工单/CPQ/费率卡/报价小组/ROI）
├── base/                      # 共享底座（两产品唯一依赖，零 apps 反向依赖有测试断言）
├── data/                      # synthetic/seed.py 生成器+eval 期望库+factory 语料（合成标注全覆盖）
├── tests/                     # pytest 全量（1160+ 用例，含渗透/契约/web）+ fixtures/（场景包验收夹具）
├── scripts/                   # check.sh 日常门禁 + seed + run_eval + 运维（release_gate/rollback）
├── deploy/                    # 离线安装四件套（install.sh + wheelhouse 构建 + 出网白名单 + 出厂报表）
├── docs/
│   ├── eval/                  # 评测工件（golden_replay/grid_search 产物，测试运行时读取）
│   └── plan/横切技术契约-v0.1.md  # 契约测试运行时读取
├── reports/                   # 工具链评测期望（test_tool_chain 运行时读取）
└── .github/workflows/ci.yml   # CI=check.sh 同一口径
```

## 开发期叙事（证据已上移工作区根目录）

开发过程采用「切片 spec → TDD → 审计 → 签收 tag」受管流程：15 个签收 tag（`demo-exit` 总装出口、`fe1-signoff` 前端等）+ 两轮外部审计 + 31 项受管门禁（`scripts/gate.sh` 历史件原文保留）+ 复利笔记与变更单全档案。完整证据链（specs/handoffs/docs/reports/评测脚本/外部数据集）见仓库上级目录 `../specs ../handoffs ../docs ../reports ../archive ../eval-scripts ../external-data`，`../AGENTS.md` 为过程文档地图。

## 引用与路径约定

1. 功能实现只依赖仓库内路径（`docs/eval`、`docs/plan/横切技术契约-v0.1.md`、`reports/common_qa_taxonomy*`、`tests/fixtures/` 为测试运行时读取项，勿移动）。
2. 演示约束：合成数据标注全覆盖；界面/导出物不声称上线；自动退款仅 ≤100 元 demo 记账口径，非真实支付。

## 状态

功能完成度与诚实边界逐行登记于 `IMPLEMENTATION_STATUS.md`（每行带边界，桩不冒充实现）。

# AGENTS.md — 产品仓库 Agent 入口（作品集形态，2026-12-03 瘦身版）

> 接手本仓库的 coding agent 从本文件开始。历史过程文档（铁律/变更单/切片 specs/审计签收/复利笔记）已整体上移至上级工作区，见 `../AGENTS.md` 与 `../archive/`。

## 项目一句话

两个**独立** B2B 垂直 Agent 产品——A=FactoryAgent（制造）、B=ServiceAgent（零售/电商）——共享同一底座 `base/`（多租户/网关/知识/对话/工作流/计费/安全/trace/工具编排/合规/发布档位）。交付物=可复现 Demo（合成数据强制标注），一条命令验收，不声称上线。

## 命令

```bash
# 日常门禁（唯一验收标准）：seed 确定性 + pytest 全量 + 卫生扫描 + 服务冒烟
bash scripts/check.sh

# 起服务 / 全量测试
.venv/bin/python -m uvicorn apps.service.main:app --port 8000
.venv/bin/python -m pytest tests/ -q

# 真模型轨 key（可选，走 macOS 钥匙串，不落盘）
export MODEL_API_KEY=$(security find-generic-password -s MODEL_API_KEY -w)
```

## 功能性边界（改动前必读）

1. **测试运行时读取项，勿移动**：`docs/eval/`（ROI/网格评测工件）、`docs/plan/横切技术契约-v0.1.md`（契约测试断言）、`reports/common_qa_taxonomy*`（工具链测试）、`tests/fixtures/`（F-13 场景包夹具）。
2. **安全语义**：安全层（拦截词/越权/金额上限/PII/数值溯源）为规则硬控制，模型输出不得越过；block 词「纯咨询语境放行、诉求式拦截」（2026-12 语义）。
3. **演示口径**：合成数据标注全覆盖；自动退款 ≤100 元 demo 记账口径；无 key 自动降级 rule_stand_in 并标注"非模型判定"。
4. **发布档位**：`data/ops/release_config.json` 三档（shadow/canary/full），生产默认 shadow；运维工具 `scripts/release_gate.py`、`scripts/release_rollback.py`。
5. 架构不变式：`base/` 零 apps 反向依赖（有测试断言）；CI 与本地同一门禁 `scripts/check.sh`。

## 历史

开发期曾运行「spec 四件+审计+签收 tag」受管流程（15 个 tag、两轮外部审计、gate.sh 31 项）——证据链与流程机器已封存至上级工作区，本仓只保留功能实现。

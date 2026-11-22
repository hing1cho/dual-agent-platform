# FactoryAgent × ServiceAgent 双产品 Demo（产品仓库）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费——界面/报告/导出物全覆盖标注，不声称上线。

两个独立 B2B 垂直 Agent 产品——A=FactoryAgent（制造：知识管道+RAG 问答+CPQ 报价）、B=ServiceAgent（零售/电商：客服对话+按办结计费）——消费同一套**版本化共享底座包**（F-01~F-13，当前 v1.2.0）。单服务双域：B 侧 `/api/*`，A 侧 `/factory/api/*`（同 uvicorn 同端口，不占新端口）。口径唯一来源=《共享底座规格》（论证工作区 docs/product/，不在本仓）；本 README 只做导航。

## 快速开始

```bash
# 0) 依赖（首次）：python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
# 1) 重建种子（确定性：固定 seed，两次运行一致；演示数据全部合成）
.venv/bin/python data/synthetic/seed.py
# 2) 起服务（单服务双域，端口 8000；B=/api/*，A=/factory/api/*）
.venv/bin/python -m uvicorn apps.service.main:app --port 8000
# 3) 一键回归门禁（gate 31 项 ALL PASS；第 31 项=一条命令全量验收 accept_final）
bash scripts/gate.sh
# 4) 全量测试
.venv/bin/python -m pytest tests/ -q
```

> 真模型轨（可选）：`export MODEL_API_KEY=$(security find-generic-password -s MODEL_API_KEY -w)` 后经租户 tenant_config 切 gateway_mode=model；**无 key=自动降级 rule_stand_in**（铁律 9："非模型判定"标注，不冒充真模型效果）。

## 给 agent 看的入口

**AGENTS.md（根目录，唯一入口）** → 按其文档地图渐进读取。流程=PLAYBOOK.md，强制层=CONSTRAINTS.md，踩坑笔记=docs/solutions/（做计划前必读全部）。

## 仓库导航

| 想了解 | 看这里 |
|---|---|
| 功能实况（每行带边界，桩不冒充实现） | `IMPLEMENTATION_STATUS.md`（诚实矩阵） |
| 每切片口径与执行/审计/签收记录 | `specs/<切片>/`（spec 四件+RETURN+AUDIT/SIGNOFF 镜像） |
| 踩坑复利笔记 | `docs/solutions/`（每课一文件，现 14 篇 0001-0014，持续追加；计数由 scripts/check_doc_numbers.py 机器对账） |
| 派发件索引 | `handoffs/README.md` |
| 底座/产品口径权威源 | 论证工作区 `docs/product/`+`docs/plan/`（横切契约/路线图/阈值表，不在本仓） |

## 目录结构

```
demo/
├── AGENTS.md                  # agent 入口（铁律/命令/文档地图，镜像自论证工作区）
├── README.md                  # 本文件（产品仓库导航）
├── PLAYBOOK.md                # 开发流程手册（镜像）
├── CONSTRAINTS.md             # 质量底线：强制层 E1-E8（镜像）
├── IMPLEMENTATION_STATUS.md   # 诚实矩阵（逐功能已实现/桩/未做+边界）
├── apps/
│   ├── service/               # B=ServiceAgent（routers/ 判定/计费/看板/影子/trace）
│   └── factory/               # A=FactoryAgent（解析/检索/RAG/补录工单/CPQ/费率卡）
├── base/                      # 共享底座 F-01~F-13（多租户/网关/知识/对话/工作流/计费/评测/安全/trace）
├── data/                      # synthetic/seed.py 生成器+eval 期望库+factory 语料（合成标注全覆盖）
├── scripts/                   # gate.sh + accept_*(11+2) + check_*(8) + run_eval(_factory) + 成本/导出工具
├── specs/                     # 切片 spec+RETURN+EXECUTION-NOTES+审计/签收镜像（每切片一目录）
├── handoffs/                  # 派发指令镜像（索引=handoffs/README.md）
├── docs/                      # 论证文档镜像（adr/solutions/plan/process/research/retention-policy）
├── reports/                   # 评测/验收报告（合成标注强制）
└── logs/                      # audit.jsonl/trace.jsonl/calls.jsonl（gitignore）
```

## 引用与路径约定（防漂移）

1. **文档按名引用**，物理位置以 AGENTS.md 文档地图为准——移动文件只需改地图与显式路径，不改全文。
2. 本仓内相对路径一律**相对仓库根**；论证工作区相对路径一律相对其工作区根。
3. 口径唯一来源纪律：F-xx 验收=共享底座规格；本 README 只做导航，不定义任何口径。

## 落位约定（执行反馈/审计/报告）

| 产物 | 位置 | 谁写 |
|---|---|---|
| 执行反馈 RETURN.md | specs/<切片>/RETURN.md（随代码提交） | 执行 agent |
| 审计 AUDIT / 签收 SIGNOFF | specs/<切片>/（镜像自论证工作区） | 审计 agent/计划会话 |
| ADR（选型裁决） | docs/adr/ADR-NNN-<题>.md | 执行 agent |
| 评测/验收报告 | reports/（合成标注强制） | 执行 agent |
| 复利笔记 | docs/solutions/NNNN-标题.md（工作区与 demo 各存一份，T00 同步） | 计划会话 |
| 实施状态 | IMPLEMENTATION_STATUS.md | 执行 agent |

## 状态

> **进度唯一来源=AGENTS.md「当前阶段」段**（论证工作区为权威源，本仓镜像同步）；本节不维护时点快照。工作区 2026-11-14 开工存档随工作区 README 保留，不在本仓复刻。

#!/bin/bash
# 【2026-12-03 作品集形态拍板：本门禁封存为开发期历史件】日常门禁=scripts/check.sh
# （seed 确定性+pytest 分块+服务冒烟）。本脚本保留全部 31 项用例原文与授权链注释，
# 不再日常运行、不再补登治理清单（check_doc_numbers/check_protected/check_control_plane
# 已移入 scripts/governance-archive/）；作为"开发期曾建立 31 项 AI 受管门禁"的叙事证据。
# 统一门禁 gate.sh（G1–G3 批次）：逐项打印 PASS/FAIL <用例号> <名称>，结尾汇总；任一 FAIL → exit 1。
# 用例 1–13 编号唯一来源=docs/process/G1-gate用例清单.md（13 条）；用例 14=eval 回归（T-G2-4）；
# 用例 15=越权套件（T-G3-4）；用例 16=可观测验收（B-S3 T09，C03 授权）；用例 17=网关验收（B-S4 T12，CHANGE-PLAN-B3B4-ADJ-v1 C03 授权）；用例 18=知识验收（B-S5，C03 授权）；用例 19=场景包验收（B-S7，tasks T07 授权）；用例 20=对话验收（B-S6，specs/b-m6-dialogue tasks T08 授权）；用例 21=办结验收（B-S8/B-S9，specs/m3-batch-bs8s9 tasks T11 授权）；用例 22/23/24=计费/看板/影子验收（B-S10/11/12，specs/m4-batch tasks T14 授权）；用例 25=文档数字对账（AUD-01/D1，specs/m4f1-batch tasks T02 授权）；用例 26=A 知识管道验收（A M2，specs/a-m2-knowledge tasks T09 授权：解析达标/效期双边界/工序级发布态/废止零召回/导入脏数据反题/RBAC 矩阵/跨租户 absence/时钟 grep）。用例 27=A 问答评测验收（A M3，specs/a-m3-qa-eval tasks T08 授权+CHANGE-PLAN-A3-EVAL-v1：A-EVAL60 diff=0/runner 60×2 一致/三指标达标/反向红/数据飞轮机器判据/公开集 CWRU/黄金集挂起/RBAC+judge_lite 零 diff）。
# CI 与本地同一脚本（E8）。检查脚本全部只用标准库；本脚本禁改既有检查语义，只增不减（E8 防削弱）。
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
FAILS=0

# run <用例号> <名称> <命令...>：执行命令，rc=0 → PASS 行；否则 FAIL 行
run() {
  local n=$1 name=$2
  shift 2
  local out rc
  out=$("$@" 2>&1)
  rc=$?
  [ -n "$out" ] && echo "$out"
  if [ $rc -eq 0 ]; then
    echo "PASS $n $name"
  else
    echo "FAIL $n $name rc=$rc (details above)"
    FAILS=1
  fi
}

echo "===== gate.sh 开始（31 项用例；内层防递归态=自动排除 31[accept_final 自身]实跑 30 项） ====="

# 用例 1：pytest 全量绿（T00 rc=5 例外已废止，A-2②）；用例 2：无 skip/空收集（共用一次 pytest 运行）
pytest_out=$($PY -m pytest tests/ -q 2>&1)
rc=$?
echo "$pytest_out"
if [ $rc -eq 0 ]; then
  echo "PASS 1 pytest 全量绿"
else
  echo "FAIL 1 pytest 全量绿 rc=$rc"
  FAILS=1
fi
run 2 "pytest 无skip" $PY scripts/check_no_skip.py <<< "$pytest_out"

# 用例 3：合成标注覆盖（check_labels）
run 3 "合成标注覆盖" $PY scripts/check_labels.py

# 用例 4：无 key 落盘（check_secrets）
run 4 "无key落盘" $PY scripts/check_secrets.py

# 用例 5：黄金集不入公开仓库（E4，check_golden_deny）
run 5 "黄金集deny" $PY scripts/check_golden_deny.py

# 用例 6：场景包不跨产品混装（E6，check_pack_platform）
run 6 "包混装校验" $PY scripts/check_pack_platform.py

# 用例 7：验收脚本全绿（accept_skeleton，含 EXPECTED_CHECKS 断言）
run 7 "验收脚本全绿" $PY scripts/accept_skeleton.py

# 用例 8：依赖锁定（check_deps）
run 8 "依赖锁定" $PY scripts/check_deps.py

# 用例 9：无网络出站代码（check_network）
run 9 "无网络出站" $PY scripts/check_network.py

# 用例 10：控制面哈希（check_control_plane）
run 10 "控制面哈希" $PY scripts/check_control_plane.py

# 用例 11：CI/本地同脚本（check_ci_same_gate，结构性检查）
run 11 "CI同脚本" $PY scripts/check_ci_same_gate.py

# 用例 12：检查文件防削弱（E8，check_protected）
run 12 "检查防削弱" $PY scripts/check_protected.py

# 用例 13：消费者契约最小形态（D3；并入 pytest 全量，单独打印用例号）
run 13 "消费者契约" $PY -m pytest tests/contract/ -q

# 用例 14：eval 回归（G2 仿真回归库，T-G2-4；60 条全过才算过）
run 14 "eval回归" $PY scripts/run_eval.py

# 用例 15：越权套件（G3 越权闸，T-G3-4；切片 2 pen_test_tenant 100% 拦截才算过）
run 15 "越权套件" $PY -m pytest tests/pen_test_tenant.py -q

# 用例 16：可观测验收（B-S3，C03 授权；trace↔审计对账 + 篡改反向红）
run 16 "observability acceptance" $PY scripts/accept_observability.py

# 用例 17：网关验收（B-S4，C03 授权；两模式回归+降级留痕+限流+成本归因）
run 17 "gateway acceptance" $PY scripts/accept_gateway.py

# 用例 18：知识验收（B-S5，C03 授权；F-03 管道+F-05 最小集+RBAC 加行+CSV）
run 18 "knowledge acceptance" $PY scripts/accept_knowledge.py

# 用例 19：场景包验收（B-S7，tasks T07 授权；F-13 验收题+schema/loader/E6+切包语义）
run 19 "scenepack acceptance" $PY scripts/accept_scenepack.py

# 用例 20：对话验收（B-S6，specs/b-m6-dialogue tasks T08 授权；FR-B03/04+安全层铁律+路由评测+数字核验）
run 20 "dialogue acceptance" $PY scripts/accept_dialogue.py

# 用例 21：办结验收（B-S8/B-S9，specs/m3-batch-bs8s9 tasks T11 授权；状态机穷举/边界回滚/执行器五路/审批分离/交接单/SLA/幂等/时钟注入 grep）
run 21 "closure acceptance" $PY scripts/accept_closure.py

# 用例 22：计费验收（B-S10，specs/m4-batch tasks T14 授权；BE- ID/24h 边界/对账误差 0/对账单四态+跨租户 404/阶梯计价/防刷/影子期免费/时钟 grep）
run 22 "billing acceptance" $PY scripts/accept_billing.py

# 用例 23：看板验收（B-S11，specs/m4-batch tasks T14 授权；四指标+原因分布=重算逐项/口径文档带分母+CSAT/ADR-007 记录/跨租户 absence）
run 23 "dashboard acceptance" $PY scripts/accept_dashboard.py

# 用例 24：影子+仿真库+发布闸验收（B-S12，specs/m4-batch tasks T14 授权；台账≥50 亲算/影子报告端到端回放/零计量零外发/发布闸快照比对+反向红）
run 24 "shadow acceptance" $PY scripts/accept_shadow.py

# 用例 25：文档数字机器对账（AUD-01/D1，specs/m4f1-batch tasks T02 授权；5 真值文件系统推+白名单活文档对账，故意错→FAIL）
run 25 "doc numbers" $PY scripts/check_doc_numbers.py

# 用例 26：A 知识管道验收（A M2，specs/a-m2-knowledge tasks T09 授权；accept_factory 9 检查）
run 26 "factory knowledge acceptance" $PY scripts/accept_factory.py

# 用例 27：A 问答评测验收（A M3，specs/a-m3-qa-eval tasks T08 授权，CHANGE-PLAN-A3-EVAL-v1：accept_a3_qa 8 检查——A-EVAL60 diff=0/runner 60×2/三指标/反向红/飞轮机器判据/公开集/黄金集挂起/RBAC+judge_lite 零 diff）
run 27 "factory qa eval acceptance" $PY scripts/accept_a3_qa.py

# 用例 28：A CPQ 验收（A M4-1，specs/a-m4-1-cpq tasks T10 授权+CHANGE-PLAN-A4-CPQ-v1；accept_a4_cpq 9 检查——种子在位/40 条重算误差 0/快估两向/端到端 metered(quote_issued)/签发红线/bump 失效+回流验收题/解释页/计量对账/RBAC+零 diff）
run 28 "factory cpq acceptance" $PY scripts/accept_a4_cpq.py

# 用例 29：A 设备工单+报价小组+ROI 验收（A M4-2，specs/a-m4-2-ops-team-roi tasks T08 授权+CHANGE-PLAN-A4-2-v1；accept_a4_2 9 检查——maintenance pack 加载+E6 错装+控制面哈希/工单穷举+双步门/回填治理双态/检索处置+拒答转补录/团队交接投影对账/不可绕过签发/对拍误差 0+难档/ROI 对账+截尾+挂起/RBAC+零 diff+base v1.3.0）
run 29 "factory ops team roi acceptance" $PY scripts/accept_a4_2.py

# 用例 30：A 私有化+POC 验收（A M5，specs/a-m5-privatization-poc tasks T05 授权+CHANGE-PLAN-A5-PRIV-v1 ③；accept_a5 8 检查——install.sh 干跑+--dry-run 零写/wheelhouse --verify diff=0 快照/出厂报表 diff=0+checksum/模板安装→开箱 checklist 全绿/出网白名单/POC RBAC/部署包文档边界[Compose=生产参考]/合成标注）
run 30 "factory poc acceptance" $PY scripts/accept_a5.py

# 用例 31：一条命令全量验收（总装，specs/final-assembly specs.md S5/design §1/tasks T05 授权+CHANGE-PLAN-FINAL-v1 ①；
# accept_final 6 检查=一条命令串联：①gate 双跑②家族 16+矩阵引用③runner 连跑×2 两次一致④verify_traces⑤seed 租户库 checksum⑥两次全量 diff=0）。
# 防递归（design §1+EXECUTION-NOTES §3）：accept_final 调用本脚本时注入 ACCEPT_FINAL_INNER=1——
# 内层态跳过用例 31（调用方=检查 31 自身，零检查信息损失；外层 gate 31 照常执行）。
if [ -z "${ACCEPT_FINAL_INNER:-}" ]; then
  run 31 "final acceptance" $PY scripts/accept_final.py
fi

echo "===== gate.sh 汇总 ====="
if [ $FAILS -eq 0 ]; then
  echo "ALL PASS（31 项用例）"
  exit 0
else
  echo "存在 FAIL → exit 1"
  exit 1
fi

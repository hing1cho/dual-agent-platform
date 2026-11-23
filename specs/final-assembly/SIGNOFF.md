# SIGNOFF — 总装批次签收（一条命令验收+彩排+Demo 出口）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。
> 签收依据：specs/final-assembly/{proposal,specs,design,tasks}.md 四件+CHANGE-PLAN-FINAL-v1+CHANGE-PLAN-F1-TENANT-v1；审计=AUDIT.md（2026-11-24 02:56–04:55，**PASS：Critical=0/Important=0/Minor=4 一行登记**）。
> 签收拍板：**2026-11-24 用户三拍板**——①现在签收（tag `demo-exit` 原子同轮）②Minor×4 按审计建议处置③复利笔记落盘第 15 篇（docs/solutions/0015）。
> 执行基线：f1-fix1=32a1576 → T06=0e92ea3（HEAD）；审计取证=0e92ea3 树。

## S1 一条命令全量验收 —— 达成

accept_final ×2 6/6 ALL PASS（≈30.5/30 分钟/调用）外层归一后 diff=0；六检查体（gate 内层防递归/accept 家族 16 脚本+矩阵引用 67 缺失=0/runner 双跑一致/verify_traces 紧邻/seed 租户库 sha256/两次全量捕获）×2 全过。AGENTS 命令节「一条命令验收」兑现登记在场（开工承诺闭环）。

## S2 合成标注全覆盖扫描 —— 达成

check_labels 14 目标全 PASS；审计侧反向红亲测（roi.py 剥 3 处→rc=1 精确定位→还原→绿）；既有双短语零放宽；MD_TARGETS 含 rehearsal.md。

## S3 诚实矩阵核对 —— 达成（零漂移）

机器核对（矩阵引用内嵌 accept_final 检查②×2）+人工抽核 ≥10 行数字现值全吻合；T03 十项更正全部纯措辞对齐（变更单②边界），未触发口径级停止条件②。

## S4 验收剧本彩排+约束解除 —— 达成

rehearsal.md 12 幕逐幕四要素齐备；SEC1+A M5 双 tag 在场=退款/影子两幕解锁登记在场；影子高潮钉值对账逐值相等（144/52.8%/0.7%/hold）；竞品保鲜刷新三家带源全【厂商自报】（铁律 8）。

## S5 gate 31 与计数同步 —— 达成

gate.sh 独立审计轮 31 项 ALL PASS（40.8 分钟）；计数结构（30 run 行+1 内联防递归壳）与 G1 清单/头部/汇总四处同步实测；check_doc_numbers 真值=31 PASS。

## S6 通用+铁律 1–9 —— 达成

pytest 966 零 skip；grep 三条 0/0/0；judge.py/judge_lite 对 T05 零 diff；apps/base 对 a-m5-signoff 零改动；零新依赖（lock 79 项）；check_* 家族全 PASS；端口/git 净态；铁律 1–9 逐条有机器判据（详见 AUDIT §⑥）。

## F-1 闭环登记

缺陷 F-1（accept_tenant 检查8 期望未随 SEC1 订单级退款守卫同步）由独立修复批 f1-fix1 闭环：组合断言（SO-1-001 订单级守卫拒绝反题+SO-1-002 成功链路换单）经审计侧 accept_tenant ×2 8/8 亲测复核；修复面与 CHANGE-PLAN-F1-TENANT-v1 授权逐条一致（EXPECTED_CHECKS=8 不变/零产品代码/检查1–7 零触碰）；产品退款路径人证+pytest 双证绿（审计 ③ Important=0 依据）。

## Minor×4 处置（按审计建议，2026-11-24 用户拍板）

1. **M1 rehearsal.md 幕1 证据路径笔误**——签收批兑现：docs/research→docs/product 方向确认书（一行更正，随本签收 commit）。
2. **M2 缺独立 T02a 红测 commit**——只登记；纪律升格入复利笔记 0015 课三（红绿双 commit 对号自检），历史件不追溯补拆。
3. **M3 accept_final.py 不在 manifest/protected PATTERNS**——登记下批变更单候选（是否扩 PATTERNS 待裁决；调用入口 gate.sh+test_accept_final 已受保护，削弱面有限）。
4. **M4 竞品刷新记录未入复利笔记/变更单②**——只登记（T04 commit+文件头注记+幕 5 等价可追溯已成立）。

## 建议区处置（只登记不修，随签收落盘）

- accept_tenant.py 潜伏 subprocess NameError（:215）=下批一行补 import 候选；cost_report/shadow_report 入 TARGETS 候选；TCO 计算器独立实现=产品化候选。
- check_labels 剥 1 处不红=子串断言设计语义；「逐标注点」级反作弊（计数断言）=下批评估候选。
- **外层 diff 两处固有易变行归一口径升格复利笔记 0015 课二**（头行时间戳+pass1 用时）。

## 出口声明

**总装批次签收达成（2026-11-24，用户拍板），tag `demo-exit` 原子同轮=Demo 范围完整出口。** 至此 B 主干 7 切片+A 侧 8 切片（A-S0~S8）+底座 v1.4.0+安全整固+私有化 POC+总装全部签收闭环；交付形态=可复现 Demo（一条命令验收 accept_final 6/6+gate 31 ALL PASS+断网零出站口径）。下一步=B-S14 L1 多轮派发窗口（spec 四件+指令对已备）+人力项（G-B100/G-A60 标注+D10 数据集选型）+v1.1 候选。

# RETURN — FE1 可交互 Web 前端批次执行回报

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费
> 执行会话 2026-11-28；spec 权威源=specs/frontend-fe1/ 四件；本件只回执，不改口径。

## 交付清单

- B 侧控制台 `/console`：登录（8 演示账号含 service 分支）+五功能区（对话台/知识工作台/售后退款/影子模式/看板含 trace 时间线与 CSV 三段解析）+控制面页（admin:users）。
- A 侧控制台 `/factory/console`：登录（5 演示账号无 service 分支）+五功能区（工厂问答/知识管道/CPQ/设备工单/ROI）。
- 一键演示动线页 `/tour`：验收剧本-v0.2 幕序；UI 可演幕实链+非 UI 幕口播+幕 3 诚实标注。
- 后端改动面=2 个新 console 路由器 + 2 个 main.py 各 2 行接线（/tour 托管在 B console 路由器内，main 接线零增量）；**零后端逻辑改动**（judge/gateway/rbac/种子/库 schema/既有端点零 diff）。
- manifest：main.py ×2 重算 + console.py ×2 登记 + 去重既有 2 行重复（T03 授权）+ T04 对已登记 console.py 追加 /tour 后的重算伴随（T06 补记）；protected_baseline：tests/web/ 3 新文件登记（T07）。
- 文本同步：IMPLEMENTATION_STATUS.md FE1 节+F-03/FR-A03 UI 措辞更新；切片路线图补记；handoffs/README 索引；AGENTS.md 在办段（T00）。

## 执行侧自省三条（总汇 §8 候选）

1. **已登记文件再改动→同 commit 内重算 manifest**：T04 在 console.py 追加 /tour 后未伴随重算，全量 pytest 首跑才被 test_factory_maintenance_pack 抓出（哈希不一致 FAIL）。登记义务与改动义务同 commit 兑现，否则全量回归才暴露=反馈环过长。
2. **静态扫描断言先行于功能区实现**：B/A 六区全部用 data-action/data-zone/data-need 静态扫描锁定，HTML/JS 重构（T04 大段重写）不破坏已验收结构；「属性即契约」在前端无框架场景同样成立。
3. **字段级契约必须读源**：B/A login 响应形状（user 无 actions）、tenant/users 只有 users、quote-run refused=stop_stage/stop_reason——design §3 映射表两处与源有出入，全部以源为准并在 EXECUTION-NOTES 登记；映射表是索引不是真值。

## 绝对路径清单（0008/0014 课一；执行中读写过的仓库外路径）

- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo（demo 仓库根，唯一写入根）
- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/specs/frontend-fe1/（工作区权威源，T00 只读复制来源）
- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/handoffs/{交接指令,审计指令}-frontend-fe1.md（T00 只读复制来源）
- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/AGENTS.md（T00 订正 demo 副本的权威源）

## 终态证据（T07，实测填写）

- pytest 全量 ×2：待终态
- gate 31 ×2：待终态
- accept_final ×2：待终态
- 手测清单：见 EXECUTION-NOTES T06 节

## 停止

执行至 T07 完成=停止，交审计（用户派发 handoffs/审计指令-frontend-fe1.md）。

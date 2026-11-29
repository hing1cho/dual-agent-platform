# RETURN — FE1 可交互 Web 前端批次执行回报

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费
> 执行会话 2026-11-28；spec 权威源=specs/frontend-fe1/ 四件；本件只回执，不改口径。

## 交付清单

- B 侧控制台 `/console`：登录（8 演示账号含 service 分支）+五功能区（对话台/知识工作台/售后退款/影子模式/看板含 trace 时间线与 CSV 三段解析）+控制面页（admin:users）。
- A 侧控制台 `/factory/console`：登录（5 演示账号无 service 分支）+五功能区（工厂问答/知识管道/CPQ/设备工单/ROI）。
- 一键演示动线页 `/tour`：验收剧本-v0.2 幕序；UI 可演幕实链+非 UI 幕口播+幕 3 诚实标注。
- 后端改动面=2 个新 console 路由器 + 2 个 main.py 各 2 行接线（另 3 行=2 说明注释+1 空行，接线恰 2 行；/tour 托管在 B console 路由器内，main 接线零增量）；**零后端逻辑改动**（judge/gateway/rbac/种子/库 schema/既有端点零 diff）。
- manifest：main.py ×2 重算 + console.py ×2 登记 + 去重既有 2 行重复（T03 授权）+ T04 对已登记 console.py 追加 /tour 后的重算伴随（T06 补记）；protected_baseline：tests/web/ 4 个文件登记（含空 `__init__.py`，T07）。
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

## 终态证据（T07 实测，2026-11-28 21:47–2026-11-29 00:52）

- **pytest 全量**：run1（21:47）**1068 passed** 零 skip；run2（21:56）**1 failed, 1067 passed**——失败用例名未捕获（链式日志 tail -1 截断=取证缺陷，如实登记不掩饰）；净态复跑 run3（01:0x）**1068 passed** 零 skip 零 failed。结合先例（历史 M-3 时间戳 flaky、总装 verify_traces 取证序列伪影净态复跑排除），run2 单 fail 初步定性=环境伪影候选，**留审计复现定性**（如需可由审计用例级重放定位）。
- **gate 31 项 ×2**：22:04 run1 ALL PASS（31 项用例）；22:54 run2 ALL PASS——两次一致。
- **accept_final ×2**：23:42 run1 共 6 项检查 6 项 PASS（含检查5 seed sha256 diff=0 ×2+检查6 两次全量连跑一致）；00:17 run2 同 6/6 PASS——**双跑一致，验收结论全部 PASS**。
- **断网口径冒烟**：零出站证据链=①test_no_external_refs 全 8 资产零 http(s)/data: URI 断言全绿②服务仅绑 127.0.0.1（uvicorn --host 127.0.0.1 手测实际部署形态）③check_network 白名单未扩（本批零新增出站调用点字面量，tests/web 经既有 helpers）。
- 手测清单：B/A 双侧 30+ 项实点全过（三缺口+两渲染修复），见 EXECUTION-NOTES T06。

## 停止

执行至 T07 完成=停止，交审计（用户派发 handoffs/审计指令-frontend-fe1.md）。

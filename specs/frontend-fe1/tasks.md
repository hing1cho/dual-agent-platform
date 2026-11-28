# Tasks — FE1 批次

> 前置=demo-exit（Demo 范围完整出口）+ 审计尾巴收口批签收（tag `protect-tail-signoff`）+ demo 工作树净态。授权链=proposal 头部四项用户拍板（2026-11-28）。TDD a/b；每任务一 commit。**manifest/protected 更新授权点=T01/T03/T07（各任务行明示），更新 commit 信息必须含任务号。**

## T00 同步+前置+探针复核
demo 工作树净态复核（git status）；**demo/AGENTS.md 副本在办段已过时（停在 B-S14 待审计）——先订正为与根目录权威版一致，再写 FE1 执行中**；spec 四件+指令对迁入 demo 仓库对应目录；handoffs/README 索引两件登记。探针：①确认 check_control_plane 对未登记新静态文件不 FAIL（读脚本+临时演练后还原；已预核=仅校验已登记行、无覆盖校验）②check_protected 模式覆盖面确认（tests/web 新文件须登记）③manifest 现状 93 行含 2 行重复登记（routers/roi.py、roi.py）——去重授权见 T01/T03。前置核验落 EXECUTION-NOTES。commit `T00`。

## T01 B 侧路由接线+控制台骨架（TDD）
tests/web/（带 __init__.py）test_console_routes.py B 侧段（/console 200、app.js/style.css 可达、标注条文本存在、路径穿越 404）→红；`apps/service/routers/console.py` 新建（FileResponse 相对 cwd 写法逐字沿 observability.py:/widget 先例）+main.py 2 行接线→绿；**同步更新 control_plane_manifest.txt**（main.py 重算+console.py 登记+B 侧 manifest 无重复行则不动；更新授权点=本行，commit 含 T01）。骨架=index.html 壳（导航+标注条+登录视图+功能区容器）+app.js 基座（API 客户端/错误包络渲染/401 回流/429 提示/hash 路由/role→矩阵表副本[与 rbac.py 逐字一致]）。commit `T01a/b`。

## T02 B 侧五功能区+控制面页（TDD+手测清单起草）
S5 逐区实现：对话台→知识工作台（publish/deprecate 无 body、import-csv=CSV 文本）→售后退款→影子→看板（含 trace 时间线组件+**CSV 三段解析**）→控制面页（S7）。第一步=逐端点读 routers 源抄请求/响应字段（design §3 纪律），偏差登记 EXECUTION-NOTES。测试：路由层静态扫描扩展（功能区 DOM 容器/按钮 data-action 存在）→红→绿；手测清单 B 侧段起草（每区一行操作验证）。commit `T02a/b`。

## T03 A 侧路由接线+控制台骨架（TDD）
tests/web A 侧段（/factory/console 同构断言）→红；`apps/factory/routers/console.py`+main.py 2 行接线→绿；**同步更新 manifest**（main.py 重算+console.py 登记+**去重既有 2 行重复登记[routers/roi.py/roi.py]**；更新授权点=本行，commit 含 T03）。骨架同 T01 同构复制（不跨侧 import）。commit `T03a/b`。

## T04 A 侧五功能区+演示动线页（TDD+清单）
S6 逐区实现：工厂问答（citations 条件字段渲染）→知识管道（search 驱动列表+import-batch rows）→CPQ（签发按钮仅 approver 可见+admin 只读+无列表端点经创建响应进入+explanation/page 链接）→设备工单（双步办结禁用态+MW- 徽标）→ROI；动线页 tour/（S8，UI 可演幕实链+非 UI 幕口播指引，幕序数据自验收剧本-v0.2 抄录）。测试+手测清单 A 侧段+动线段。commit `T04a/b`。

## T05 断网/外链/静态扫描测试族收口（TDD）
test_no_external_refs.py（全资产零 http(s) 外链 grep 断言+禁 token 落 localStorage 静态扫描）→红（若 T02/T04 有违例则修）→绿；S2 模型真轨标注动态切换（answer_source/mode 驱动）断言+**前端 role→矩阵表副本与 rbac.py ROLE_MATRIX 一致性断言**。commit `T05a/b`。

## T06 手测清单执行+文本同步
手测清单全过（B 五区+A 五区+控制面+动线，浏览器实点，结果落 EXECUTION-NOTES）；文本同步：诚实矩阵 FE1 行（=已实现 Demo 口径）+路线图+handoffs/README 索引（两件派发件移"流转中"）+check_doc_numbers 真值联动复核。commit `T06`。

## T07 protected 登记+终态回归+RETURN+停止交审计
tests/web/ 新文件登记 protected_baseline.txt（commit 含 T07）；终态：pytest 全量 ×2（零回归+新族全绿）+gate 31 ×2+accept_final ×2 双跑一致（如实记录 rc，不宣称未达成的全绿）+断网口径冒烟（无外链实断验证）；RETURN.md（自省三条+绝对路径清单节）+**停止，交审计**（用户亲自派发）。commit `T07`。

## 停止条件（stop_conditions）
- 任一既有 gate/pytest 用例因接线变红→停机申报（预期不发生：纯增量）。
- 端点字段与 design §3 映射表不符且影响页面可用性→以源为准实现并登记；若需后端逻辑改动才能支撑 UI→**停机申报**（本批禁改后端逻辑）。
- manifest/protected 更新外的任何检查修改→停机（铁律 6）。

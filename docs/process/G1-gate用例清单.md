# G1 gate.sh 验收用例清单

> 地位：CONSTRAINTS §1「待落地门禁清单」G1 行验收标准"一条命令逐项输出 PASS/FAIL"的**用例展开**。G1 批次执行 agent 按此逐项实现并自验；审计按此逐项取证。
> 纪律：每个用例必须"故意喂坏样本能红"——只验证 pass 不验证 fail 的门禁不是门禁（E8 反作弊）。
> 注：2026-11-15 增用例 13（消费者契约最小形态，CHANGE-PLAN-S2-ADJ-v1 D3）。**用例 14/15（G2/G3，specs/gates-g1-g3）与用例 16（B-S3，CHANGE-PLAN-B3B4-ADJ-v1 C03）随后续批次落地增补本清单**（2026-11-15 计划会话补登记，RETURN-b-m3 偏差 D3）。当前总数 16 条。

## gate.sh 输出契约

- 逐项打印 `PASS <用例号> <名称>` / `FAIL <用例号> <名称> <原因>`；结尾汇总；任一 FAIL → exit 1。
- 两个扫描脚本（check_labels / check_secrets）只用标准库；目标文件不存在时 PASS 并注明"尚未生成"（切片 1 T00 口径延续）。

## 用例

| # | 用例 | 验证方法（正样本） | 反向验证（必须能红） |
|---|---|---|---|
| 1 | pytest 全量绿 | `pytest tests/ -q` 全过 | 人为注入一个失败断言（临时分支验证后还原）→ FAIL |
| 2 | pytest 无 skip | 收集阶段 skip 数=0 | 临时加 `@pytest.mark.skip` → FAIL |
| 3 | 合成标注覆盖（E2/F-09） | check_labels 扫 widget/看板/导出模板，字面含"合成演示数据"/"非模型判定" | 删掉一处标注 → FAIL |
| 4 | 无 key 落盘（E3） | check_secrets 扫 `sk-`/`api_key=`/私钥头，全仓 0 命中（.venv/缓存除外） | 临时文件写 `api_key=test` → FAIL |
| 5 | 黄金集不入公开仓库（E4） | 公开目录 0 命中黄金集路径/文件名 deny 规则 | 私藏文件复制进公开目录 → FAIL |
| 6 | 场景包不跨产品混装（E6） | 加载器对全部 packs 校验 platform 字段通过 | 把 B 包 platform 改 A → 加载拒 → FAIL |
| 7 | 验收脚本全绿 | 本切片 accept 脚本逐项 PASS，检查数==EXPECTED_CHECKS | 任一检查注入失败 → exit 1 |
| 8 | 依赖锁定 | requirements.lock.txt 与已装依赖 diff=0；无清单外 import（AST 扫描） | 新增未登记 import → FAIL |
| 9 | 无网络出站代码 | 静态扫描 socket/requests/httpx 调用点均在白名单模块 | 白名单外新增出站调用 → FAIL |
| 10 | 控制面哈希（涉及时） | 控制面文件清单哈希与登记一致 | 改控制面任一文件 → FAIL |
| 11 | CI/本地同脚本（契约 §8；E8 管不削弱） | CI workflow 调用同一 gate.sh（grep 取证） | —（结构性检查） |
| 12 | 检查文件防削弱（E8） | tests/gate/阈值文件 git diff 无未批准改动（用户批准标记核对） | 无标记改动 → FAIL |
| 13 | 消费者契约最小形态（§9#6，2026-11-15 用户批复 D3） | A/B 各一假消费者测试跑底座 schema 断言（audit 五例 detail 形状 / 错误包络 / 包 schema / 四级判定顺序），两侧全绿 | 断言任一字段形状改错 → FAIL |
| 14 | eval 回归（G2，T-G2-4） | `scripts/run_eval.py` 重放 data/eval 60 条全过 | 注入坏期望 → FAIL（NEG-14） |
| 15 | 越权套件（G3，T-G3-4） | `tests/pen_test_tenant.py` 15 例全绿=越权 100% 拦截 | 任一越权用例改放行 → FAIL（NEG-15） |
| 16 | observability 验收（B-S3，C03 授权） | `scripts/accept_observability.py` 8/8（含 verify_traces 对账） | 篡改 trace 副本 → 复算红（检查 7） |

## 完成定义（DoD）

1. 13 项全部 PASS（用例 11 为结构性检查，反向=N/A），且每项的反向验证做过一次并记录输出；
2. gate.sh 在 CI 与本地各跑一遍输出一致；
3. RETURN.md 附逐项输出截图/文本；审计按本清单抽查 ≥5 项（含 3/4/5 三个数据红线项）。

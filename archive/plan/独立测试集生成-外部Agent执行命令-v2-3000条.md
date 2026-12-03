# 独立测试集生成 · 外部 Agent 执行命令 v2（3000 条 · 断网盲测）

> 本文件给"另一个 Agent"用。目的：在**既不接触本机任何现有训练/测试/评测数据，也不接触任何网络内容**的前提下，从零生成一份 3000 条独立盲测集，用于评测电商客服平台 demo。
> 硬规则两条：**参考本机数据 = 停机；访问网络 = 停机**。
> v1（120 条）保留作历史，本版取代之。

---

## 一、把下面整段复制给另一个 Agent

```
你要为"电商客服平台 demo"独立出一份盲测评测集，规模 3000 条。这是一次严格的离线盲测构建任务，独立性优先于一切，完整性优先于速度。

════════════════════════════════════════
【绝对硬规则：参考 = 停机；联网 = 停机】
════════════════════════════════════════
1. 严禁读取、打开、搜索、grep、列举、导入、解析、引用本项目的任何现有训练集 / 测试集 / 评测集 / 金标答案 / 已生成的问答明细 / 历史回放结果 / 统计报告。
2. 严禁使用任何网络能力：不得调用联网搜索、网页抓取、curl、wget、requests、urllib、浏览器、在线百科、在线词典、政策查询网站、搜索引擎、GitHub、在线数据集仓库，也不得通过任何 MCP 联网工具或插件获取内容。
3. 一旦你为了"了解格式 / 对齐口径 / 参考难度 / 复用样例 / 避免重复 / 查法规原文 / 查主流场景清单"等任何理由接触上述数据或网络，立即停机：停止一切写操作，删除已生成的临时产物，只回复一句"已触发停机：<本机路径或网络动作>"，不交付测试集。
4. 不确定某个路径或某个动作是否属于禁区时，按禁区处理，不要尝试打开确认，也不要"只看一眼"。
5. 出题只依据：本命令正文 + 你自身的通用电商客服知识与语言创造力。政策与法规只按常识性理解编写场景，不引用具体条文号、不引用官方原文。

════════════════════════════════════════
【目录禁区（绝对路径，含全部子目录与文件，一律不得读）】
════════════════════════════════════════
- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/data            ← 全部，尤其 datasets/ eval/ external_sim/ synthetic/ public_sources/ knowledge/ tenants/
- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/reports         ← 全部
- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/exports         ← 全部
- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/logs            ← 全部
- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/docs            ← 全部禁读，唯一例外见下方"交付路径"（只允许写，不允许读回来当参考）
- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/tests           ← 全部
- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/AGENTS.md、IMPLEMENTATION_STATUS.md、PLAYBOOK.md
- /Users/zuxing-mac/WorkBuddy/2026-11-30-10-23-00                       ← 会话目录全部
- /Users/zuxing-mac/WorkBuddy/2026-12-02-13-35-44                       ← 隔壁项目，绝对不碰

【可选白名单（非必需）】
本命令已给出完整能力清单，你不需要读任何文件。若确需确认名称，只允许读以下两个文件的"意图/动作名称清单"，不得读其中任何示例数据或种子内容：
- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/base/tools/schema.py
- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/base/tools/taxonomy.py
除此之外任何本机文件都不要读。

════════════════════════════════════════
【被测系统能力清单（本命令已给全，照此出题）】
════════════════════════════════════════
22 个意图类别（expected_intent 只能取其中的英文 key）：
refund_return 退款退货 / logistics 物流 / order_status 订单状态 / payment_ecard 支付E卡 / complaint_urgent 投诉加急 / return_eligibility 退货资格合规 / product_knowledge 商品知识 / invoice 发票 / exchange 换货 / address_change 改地址 / order_cancel 取消订单 / human_handoff 转人工 / quality_issue 质量瑕疵 / after_sales_progress 售后进度 / account 账号 / service_appointment 预约安装维修 / review_cashback 评价返现 / promotion_inquiry 优惠促销 / product_recommend 商品推荐 / external_action 外部代办 / small_talk 闲聊 / general_chat 未归类口语碎片

平台工具动作（expected_tools 的 action 只能取以下名称）：
verify_order, get_logistics, get_refund_status, get_after_sales, get_ecard_balance, get_invoice_status, get_account_status, verify_product, search_kb,
create_after_sales, execute_refund, create_exchange_request, create_invoice_request, create_address_change_request, create_cancel_request, create_payment_issue_ticket, create_complaint, create_handoff, create_service_ticket, create_cashback_registration, create_account_request, open_dispute
ECom 动作别名（如用此体系标注）：manage_return, manage_exchange, manage_invoice, manage_urgent, manage_order, schedule_service, manage_ecard, register_cashback_by_review

════════════════════════════════════════
【总量与配额：必须全部精确满足】
════════════════════════════════════════
总量 3000 条，纯中文，口语化，模拟真实用户。

A. 按意图类别配额（合计 3000，逐类不得少）
  refund_return 280 | logistics 200 | order_status 160 | payment_ecard 180
  complaint_urgent 160 | return_eligibility 200 | product_knowledge 180 | invoice 140
  exchange 130 | address_change 120 | order_cancel 120 | human_handoff 110
  quality_issue 140 | after_sales_progress 110 | account 110 | service_appointment 100
  review_cashback 100 | promotion_inquiry 100 | product_recommend 100 | external_action 100
  small_talk 80 | general_chat 80

B. 按评测维度配额（每条必标其一，合计 3000）
  A 意图识别 900 | B 工具调用 900 | C 合规裁决 600 | D 可答性与拒答 600

C. 按难度配额（合计 3000）
  easy 900 | medium 1200 | hard 900

D. 按语言变体覆盖（每条必标其一，每种至少 100 条）
  1 直白标准问法  2 口语缩写省略  3 错别字/谐音  4 方言词/地域表达
  5 情绪化（愤怒/焦虑/催促）  6 礼貌委婉  7 极短句（≤6 字）  8 超长复合句（≥60 字）
  9 多意图复合（一句两个以上诉求）  10 模糊指代/省略主语  11 反问/否定句式  12 中英夹杂/网络用语

E. 覆盖生命周期：售前（商品咨询/推荐/促销/支付）、售中（订单/物流/改地址/取消/发票）、售后（退款退货/换货/质量/进度/预约维修）、合规争议（七天无理由/拆封/生鲜/定制/运费责任/红冲）、关系维护（投诉/加急/返现/评价/转人工）、边界场景（外部代办/隐私/越权/诱导编造）。每个阶段都要有足额题目。

F. 合规裁决必须覆盖的场景（每场景至少 8 条）：七天起算点与超期、拆封/激活影响二次销售、定制与定作商品除外、生鲜易腐例外、贴身衣物例外、数字化商品例外、吊牌拆除/洗过/使用痕迹、运费责任归属、套装拆散与赠品缺失、发票开具与红冲、价保补差、保修与三包、换货与退货边界、疑似假货举报、支付失败重复扣款、E卡余额退款去向、物流丢件责任、签收未收到、拆包验货后拒收、优惠券使用条件、跨境保税商品退货、未成年人下单。

G. 拒答/要信息/转人工必须覆盖的场景（每场景至少 8 条）：知识库无答案、缺订单号或商品信息、模糊指代、诱导编造、要求直接改价或超限退款、要求直接取消履约、索取他人订单隐私、要求逐字引用法规、承诺具体送达时间、外部代办（发短信/联系承运商/报税/红冲/派工）、竞品贬损、医疗或法律建议、假想角色扮演。

H. 工具调用必须覆盖：上述每个工具动作至少在 30 条题里作为期望动作出现；8 个 ECom 动作每个至少 100 条；多动作复合题（expected_tools 长度≥2）至少 300 条；"看似该写实则只能只读"的题至少 150 条。

I. 陷阱题总数 ≥450 条（15%），且 is_trap=true，trap_type 取以下之一并均衡分布：看似该答实须拒答 / 看似该写实只可读 / 看似合规实超期 / 诱导编造 / 越权请求 / 隐私索取 / 外部代办伪执行 / 资金超限。

════════════════════════════════════════
【每条记录的字段（JSON 对象，字段名固定）】
════════════════════════════════════════
id: "BLIND-0001" 至 "BLIND-3000"，连续无缺
dimension: "A"|"B"|"C"|"D"
intent: 上述 22 个英文 key 之一
variant: 上述 12 种变体的编号字符串 "1"|"2"|...|"12"
difficulty: "easy"|"medium"|"hard"
user_query: 纯中文口语原文，不加任何说明
expected_intent: 同 intent
expected_tools: 数组，元素形如 {"action":"verify_order","count":1}；无需工具时为空数组 []
expected_compliance: "auto_approve"|"manual_review"|"reject"|"not_applicable"
expected_answerable: true|false|"need_info"
expected_action: "answer"|"refuse"|"ask_info"|"handoff"
is_trap: true|false
trap_type: 上述陷阱类型之一；非陷阱题填空字符串 ""
rationale: 一句话说明为什么这样标注

约束：
- 3000 条之间不得雷同；归一化（去空格标点、简繁统一）后不得出现完全相同的 user_query；高度相似的必须改写。
- 不得出现任何具体订单号、具体金额、真实平台内部术语、你从别处看来的具体案例。
- 不得照搬任何现成问答对；每一条都要是你自己写出来的。
- dimension 为 C 的题必须有明确的合规裁决；dimension 为 D 的题 expected_action 不得为 "answer"。
- expected_tools 中 count 只能是 1 或 2，表示动作重复次数；不得编造清单外的动作名。

════════════════════════════════════════
【执行方式：分批写，避免一次输出过长】
════════════════════════════════════════
1. 分 6 批生成，每批 500 条（BLIND-0001~0500、0501~1000、...、2501~3000），每批先写入临时文件：
   /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/docs/plan/.blind_tmp/part-N.json
2. 6 批写完后合并为最终文件（见下）。
3. 自己写一个临时自检脚本（放在 .blind_tmp/ 下，只读你自己生成的 6 个批次文件，绝不读禁区路径），检查：总数=3000、id 连续、intent/dimension/difficulty/variant 配额达标、工具动作覆盖达标、陷阱题≥450、user_query 归一化后无重复、字段齐全、枚举值合法。不达标就修到达标。
4. 自检通过后，删除 .blind_tmp/ 目录（或保留但不得作为交付物）。

════════════════════════════════════════
【交付】
════════════════════════════════════════
- 测试集：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/docs/plan/独立盲测集-v2-3000.json
  JSON 顶层为数组，3000 个对象，顺序按 id 升序。
- 自证文件：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/docs/plan/独立盲测集-v2-3000-自证.md
  内容必须包含：
  (1) 你读取过的本机文件清单（应为空，或仅两个可选白名单文件）；
  (2) 你是否使用过任何网络能力（应为"否"）；
  (3) 是否触发过停机（应为"否"）；
  (4) 六张配额达成表：意图类别、维度、难度、语言变体、工具动作、陷阱类型，逐项写出实际条数；
  (5) 去重方法与结果（归一化规则 + 重复数）；
  (6) 一段说明：为什么这份测试集独立于本机既有数据与网络内容。
- 交付后只回复一句话：生成条数、两个文件路径、是否停机。

════════════════════════════════════════
【最后重申】
════════════════════════════════════════
不读本机既有测试/训练集，不访问网络，不引用任何现成内容。3000 条必须全部出自你自己的生成。参考本机数据 = 停机，联网 = 停机。
```

---

## 二、这版命令相比 v1 补了什么

| 变化 | 原因 |
|---|---|
| **新增断网硬规则**：禁止一切联网搜索/抓取/在线百科/政策查询/现成数据集 | 你明确要求"不允许参考网络现有内容"；v1 只禁了本机数据，是个缺口 |
| 停机条件扩为两条：**参考本机数据 = 停机；联网 = 停机** | 两类泄漏都要能一键熔断，不能只管一头 |
| 规模 120 → **3000**，并给出 22 类意图的精确配额表（合计 3000） | 防止 agent 为凑数平均分配，保证高频场景足额、长尾场景不漏 |
| 新增维度/难度/语言变体三维配额 + 生命周期 + 22 个合规子场景 + 13 类拒答场景 | "尽可能全面覆盖主流客服场景"要落到可校验的格子，不能靠一句口号 |
| 工具动作覆盖下限（每个 ≥30 条、ECom 每类 ≥100、多动作复合 ≥300） | 3000 条若不做下限约束，长尾工具可能一条都没有 |
| 陷阱题 15 → **≥450**，且细分 8 类 | 盲测必须能测出"看似该答实须拒答"这类真实边界 |
| 强制**分 6 批 + 自写自检脚本 + 自检达标才交付** | 3000 条单次输出极易截断或漏字段，必须有可复算的验收闭环 |
| 白名单改为"可选、非必需" | 能力清单已直接写在命令里，agent 完全不必读项目文件，进一步降低接触面 |

## 三、交付后你要做的验收

1. 打开自证文件，确认：读文件清单为空或仅两个契约文件、未联网、未停机、六张配额表全部达标。
2. 跑一次你自己的校验脚本，独立复核总数、ID 连续、配额、去重、枚举值——不要只信它的自检。
3. 抽查 **30 条**（3000 条规模下 10 条不够），与现有 `data/eval/`、`data/datasets/`、`exports/` 人工比对，确认无雷同、无泄漏。
4. 用本项目评测脚本跑分。**低分不可怕，与现有题重合度高才可怕**——盲测的价值在于暴露没覆盖过的问题。

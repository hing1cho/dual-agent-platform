# 客服 A 侧四维度全细节报告 v0.1

> 生成日期：2026-12-02
> 适用对象：求职展示 / 生产前验证；所有数字来自本仓可复算报告，口径隔离、禁止混算
> 配套数据：`data/public_sources/bitext_3examples_per_intent.json`（27 意图 × 3 例 = 81 例）

本报告回答四个具体问题：
1. 意图分几类、每类怎么判定（§1）
2. 工具调用怎么判、正确率多少、隐藏动作能否召回（§2）
3. 合规提升空间与多维度重判结论（§3）
4. 答案可答性是什么口径、怎么算成功（§4）
并给出端到端完整流转（§5）与 27 意图逐类问答示例（§6）。

---

## 0. 一句话总览

| 维度 | 数据集 | 核心指标 | 口径 |
|---|---|---|---|
| 意图识别 | Bitext 27K | **98.55%**（test 6706 条） | TF-IDF+朴素贝叶斯，train/test 隔离 |
| 工具调用 | ECom-Bench | **F1 79.64%** 全量 / 可见层约 84% | 动作级多重集，动作名对齐；隐藏动作 12 实例真模型零召回 |
| 合规裁决 | 自建退换货合规集 | **75.27%**（186 题） | 五层词面 + LLM 语义复判双轨；46 错题多维度复判仅 6.52% 全一致 |
| 答案可答性 | Mix-ECom | **25.75% 题目级 / 43.52% 要点级** | 半开卷 RAG + LLM judge 要点覆盖 |

---

## 1. 意图识别：几类、怎么判定

### 1.1 类别定义

采用 Bitext Open-Set Customer Support 数据集的原生标注体系，共 **27 类**意图，覆盖电商客服完整场景：

| # | 意图（英文标识） | 中文含义 | 典型触发 |
|---|---|---|---|
| 1 | cancel_order | 取消订单 | 取消/不想要了 |
| 2 | change_order | 修改订单 | 换商品/增减条目 |
| 3 | change_shipping_address | 修改收货地址 | 地址填错 |
| 4 | check_cancellation_fee | 查询取消费用 | 取消要扣多少 |
| 5 | check_invoice | 查询发票 | 发票状态 |
| 6 | check_payment_methods | 查询支付方式 | 支持哪些支付 |
| 7 | check_refund_policy | 查询退款政策 | 多久退款 |
| 8 | complaint | 投诉 | 不满/差评 |
| 9 | contact_customer_service | 联系客服 | 转人工入口 |
| 10 | contact_human_agent | 联系人工坐席 | 真人客服 |
| 11 | create_account | 创建账号 | 注册 |
| 12 | delete_account | 注销账号 | 删号 |
| 13 | delivery_options | 配送方式 | 有哪些快递 |
| 14 | delivery_period | 配送时效 | 几天到 |
| 15 | edit_account | 编辑账号资料 | 改手机号 |
| 16 | get_invoice | 获取发票 | 开发票 |
| 17 | get_refund | 申请退款 | 要回钱 |
| 18 | newsletter_subscription | 订阅资讯 | 邮件订阅 |
| 19 | payment_issue | 支付问题 | 付不了款 |
| 20 | place_order | 下单 | 我要买 |
| 21 | recover_password | 找回密码 | 忘记密码 |
| 22 | registration_problems | 注册问题 | 注册失败 |
| 23 | review | 评价 | 打分/晒单 |
| 24 | set_up_shipping_address | 设置收货地址 | 新增地址 |
| 25 | switch_account | 切换账号 | 换号登录 |
| 26 | track_order | 查询订单物流 | 到哪了 |
| 27 | track_refund | 查询退款进度 | 退款到哪了 |

### 1.2 怎么判定（决策规则）

生产链路里意图由分类器给出，规则如下（脚本 `scripts/eval_intent_model.py`）：

1. **向量化**：纯 Python 实现 TF-IDF（词频 × 逆文档频率），对 instruction 文本建词袋，去除停用词与低频词；
2. **分类**：朴素贝叶斯（多项式），对每个意图计算后验概率，取最大者；
3. **置信度门槛**：`min_confidence` 以下输出 `not_attempted`（不硬猜），避免低置信度误判；
4. **数据隔离**：按 intent 分层切分 train/test，测试集 6706 条完全不参与训练——这是 98.55% 可信的前提，**不是训练即测试**；
5. **判据**：题目级 accuracy = 预测意图 == 标注意图的比例；`accuracy_all` 与 `accuracy_on_attempted` 均为 98.55%（not_attempted 为 0）。

**为什么不用关键词规则**：旧规则替身只达 78.5%，且对问法变体（"cancel order" / "can you help me cancel purchase" / "I bought some items, I need help to cancel"）不稳定。分类器从标注语料学习，对同义问法鲁棒。

---

## 2. 工具调用：怎么调用、怎么判定

### 2.1 有哪些工具动作

ECom-Bench（EMNLP 2025 Industry）定义了 8 类平台动作，对应可调用的工具：

| 动作 | 含义 | 触发短语（精确词表） |
|---|---|---|
| manage_return | 退货 | 退货/退回/退掉/申请退货 |
| manage_exchange | 换货 | 换货/换新/调换/换一个 |
| manage_invoice | 发票 | 发票/开票 |
| manage_urgent | 加急/投诉 | 加急/投诉/赔偿/催单 |
| manage_order | 订单操作 | 下单/取消订单/订单状态/物流信息/物流情况/收不到货/改地址 |
| schedule_service | 预约服务 | 预约安装/预约维修/需要维修/安排上门 |
| manage_ecard | E卡/余额 | E卡/ecard/余额/充值/礼品卡 |
| register_cashback_by_review | 晒单返现 | 返现/晒单/登记返现 |

### 2.2 怎么调用（决策流程）

脚本 `scripts/eval_tooluse_model.py` 的调用判定分四步：

1. **结构化定位**：只取 `<意图N>...</意图N>` 用户目标段，剔除画像噪声（画像里的"价值敏感型顾客"等描述会造成 FP）；
2. **精确触发**：每类动作用上表短语匹配，替代旧版宽泛单字（"服务""核实""卡"）；
3. **负向约束**：命中"仅咨询/不希望预约/不执行"等表述时抑制对应动作（如"仅咨询维修政策，不希望预约"不触发 schedule_service）；
4. **多重集计数**：每类动作至多预测 1 次（实测按词频计数会把"下单+取消订单"误算成 2 次，FP 从 18 涨到 63）。

**真模型轨**（`scripts/eval_tooluse_llm.py`）额外做：给 DeepSeek 动作定义 + 用户目标段，让它输出动作 JSON 数组。实测 F1 78.84%，未超过规则轨——说明瓶颈不在动作识别能力。

### 2.3 怎么判定成功（判据）

- **口径**：动作级**多重集 F1**（Counter 交集），不是题目级准确率。同一个动作调用 2 次必须预测 2 次才算对；
- **TP/FP/FN**：TP = 预测与 gold 的动作实例交集，FP = 多预测，FN = 漏预测；
- **当前结果**：gold 115 个动作，预测 104 个，TP 88 / FP 18 / FN 27 → **precision 82.69% / recall 76.52% / F1 79.64%**；
- **分母隔离**：与 rule_proxy 旧轨（72.65%）同分母 R-ECB 并列报告，不混算。

### 2.4 隐藏动作能否召回（本轮新增验证）

**问题**：初判有 14 个 gold 动作实例在用户目标段无任何触发词，被判为"隐藏动作"。能否召回？（注：其中 3 个经核查是词表遗漏，补词表后降为 11 道题 / 12 个实例，详见下文）

**验证方法**（`scripts/analyze_hidden_actions.py` + `scripts/recall_hidden_actions_llm.py`）：
1. 逐条列出隐藏动作的 case_id / 动作 / 目标段 / 画像段；
2. 测试三种上下文：仅目标 / 目标+画像 / 目标+画像给真模型抽取；
3. 区分三类：词表可修（有近义表述）/ 语义可召回（真模型能判）/ 真隐藏（文本无依据）。

**关键发现与修正**：
- 第一轮 14 个隐藏动作里，有 3 个其实是**词表遗漏**（"物流情况""需要维修"未进词表）。补词表后 F1 从 78.54% → **79.64%**（+1.1 点），隐藏动作降到 11 道 / 12 个实例；
- 剩余 12 个实例：真模型读完整画像+目标也**零召回**（degraded=0，100% 真实调用）；
- 结论：**9 个是真隐藏**（如 M-006 退货单里 gold 含 manage_ecard，但目标和画像都没提 E卡，是数据集把"平台侧自动动作"算进 gold）；2 个词表可修但 FP 风险高（"购买2台"的"购买"泛化词会引入大量 FP）；1 个是间接引用（"按之前相同方式支付"没明说 E卡）。

**判定**：这是**数据集信息天花板**，不是模型能力问题。要召回这些动作需要接入用户画像 API / 历史支付方式 / 工具 schema，属于另一层系统能力，不能靠加词表刷分。

---

## 3. 合规裁决：能否提升、多维度重判结论

### 3.1 现有判据与结果

- **数据集**：自建电商退换货合规集 186 题，按法规条款分组隔离切 train 51 / val 21 / test 114，含 10 个 canary；
- **生成轨**：DeepSeek 按 system prompt 输出"结论+理由+依据条款"三段式答案；
- **双轨判据**：
  - 五层词面判据（L1 结论标签 → L5 词级 F1）：rule 轨 0%（对真模型过严，must_include 硬匹配）；
  - LLM 语义复判（`scripts/judge_compliance_llm.py`）：结论/条款/事实三维语义一致 → **v2 75.27%**（train 90.2% / val 61.9% / test 71.05%）；
- **口径隔离**：复判与词面轨并列，禁止覆盖。

### 3.2 还能提升吗

**已做**：重裁 19 题自相矛盾的标签（依据法规原文、留审计日志 `reports/compliance_label_repair_log.json`），从 70.43% → 75.27%。

**剩余瓶颈**（46 个 wrong 的错误分布）：
- 15 题是"理由条款都对、只有标签字面不一致"——根因是五类标签（可退/不可退/不合规/需确认/转人工）无法表达复合场景；
- 31 题是模型真错（如算错七日时限、把明确结论改成需确认）。

### 3.3 多维度标签重判（本轮新增）

**新维度体系**（`scripts/judge_compliance_multidim.py`），把单一标签拆成 5 个正交维度：

| 维度 | 可选值 |
|---|---|
| eligibility 可退性 | 可退 / 不可退 / 有条件可退 / 不适用 |
| refund_form 退款形式 | 原路退回 / 现金 / 代金券 / 不适用 |
| timing 时限条件 | 七日内 / 超期 / 质量问题不受限 / 不适用 |
| compliance 合规性 | 合规 / 不合规 / 不适用 |
| route 处理路由 | 自动答复 / 需确认 / 转人工 |

**结果**：对 46 道错题逐维复判（degraded=0），**五维全一致仅 3 题（6.52%）**；各维一致数：可退性 25/46、退款形式 45/46、时限 41/46、合规性 23/46、路由 19/46。

**结论**：多维度拆解后，旧标签的"假阴性"只占极小比例——**绝大多数错题是模型真的答错**（可退性冲突 21 题、路由冲突 27 题）。这否定了"改标签就能到 90%"的假设。要真正提升需要：① 补业务规则知识（时限计算、运费承担、补偿上限）进 RAG 库；② 多轮对话决策训练；③ 更精细的标签体系重构。这三项都是数据集/系统级工作，不是评测口径调整。

---

## 4. 答案可答性：什么口径

### 4.1 为什么要换指标

旧指标"实体可定位率 48.66%"只测检索能否定位到实体，且 112 题因 database_gt 为空被剔除（售中推荐题）——**口径太窄且分母不完整**。

### 4.2 新口径定义

`scripts/eval_answerability_llm.py`：

1. **全量纳入**：299 题（售后 a + 售中 d + 物流 l）全部参与，不再剔除；
2. **RAG 上下文**（系统实际可得的知识）：
   - `database_gt` 的 order_info / logistics_info / remark_info；
   - `trajectory` 的 `<Observation>` 工具查询返回（含运费、补偿红包、发图验证、拒绝补发等业务规则）；
   - **不使用**对话里的 Assistant 原答案（用了等于抄答案）；
3. **生成**：DeepSeek 按上下文生成客服答案（半开卷）；
4. **判定**：LLM judge 逐条判 `key_answer` 要点是否被生成答案语义覆盖，全部覆盖才题目级 correct；同时输出要点级覆盖率。

### 4.3 结果

- **题目级正确率 25.75%** / **要点级覆盖率 43.52%**（degraded=0，100% 真模型）；
- 比初版只用 database_gt（19.4%）提升 6 点——证明 trajectory 里的业务规则知识是必要的；
- 低分的真实原因（抽查确认）：模型没按业务规则行事（该拒绝补发却答应、该告知运费却没说），不是 judge 错配。

### 4.4 与旧口径的关系

**禁止混算**：新指标测"给定数据能否按规则答出要点"，旧指标测"检索能否定位实体"，是不同能力维度。二者并列报告，不可覆盖或平均。

---

## 5. 端到端完整流转

一次客服问答从用户消息到最终判定，完整链路如下：

```
用户消息
  │
  ├─① 意图识别（TF-IDF+NB 分类器，27 类，98.55%）
  │     └─ 输出 intent + confidence；低置信度走 not_attempted
  │
  ├─② 工具调用决策（ECom 词表 + 负向约束 / 真模型动作抽取）
  │     └─ 输出动作列表（多重集）；隐藏动作需画像 API（本仓未接，标为天花板）
  │
  ├─③ RAG 检索
  │     ├─ 数据库真值（order_info / logistics_info）
  │     └─ 工具轨迹 Observation（业务规则知识）
  │
  ├─④ 答案生成（DeepSeek openai/deepseek-chat，半开卷）
  │     └─ 合规场景额外要求：结论+理由+依据条款三段式
  │
  └─⑤ 判定
        ├─ 意图：题目级 accuracy
        ├─ 工具：动作级多重集 F1
        ├─ 合规：五层词面 + LLM 语义复判 + 多维度复判（三轨并列）
        └─ 可答性：key_answer 要点语义覆盖率（题目级 + 要点级）
```

**审计与隔离**：
- 所有模型调用逐条记录 model_name / degraded 状态，降级调用不冒充真模型分数；
- 切 model 轨用 `configure_model_mode` 快照 + `restore_model_mode` 复原，实测四个租户均回到 `rule_stand_in`；
- 控制面哈希登记，评测集 train/test 隔离，canary 防泄漏。

---

## 6. 27 意图逐类问答示例（每类 3 例）

> 来源：Bitext 数据集原生样本，保留英文原文与占位符 `{{Order Number}}`（生产环境替换为真实订单号）。
> 完整 81 例见 `data/public_sources/bitext_3examples_per_intent.json`。

### 6.1 cancel_order

**例 1**
- 用户：cancel order
- 客服：I've realized that you're seeking assistance in canceling an order. I'll be happy to guide you through the process. Could you please provide me with the order number or any relevant details about the order you would like to cancel? With that information, I'll …

**例 2**
- 用户：can you help me cancel purchase {{Order Number}}?
- 客服：I understood that you need assistance with canceling your purchase with the order number {{Order Number}}. Rest assured, I'm here to guide you through the process. Here's what you need to do:  1. Log into Your Account: Access our platform by signing in to your…

**例 3**
- 用户：I bought some items, I need help to cancel purchase {{Order Number}}
- 客服：I'm cognizant of the fact that you need assistance with canceling your purchase with the order number {{Order Number}}. We apologize for any inconvenience caused and are here to guide you through the cancellation process.  To cancel your purchase, please follo…


### 6.2 change_order

**例 1**
- 用户：change order
- 客服：Thank you for your message to us regarding the change to your order. We strive to provide excellent service and assistance with order modifications. To proceed with the change, could you please provide the order number that you would like to modify? This way, …

**例 2**
- 用户：help removing an article from order {{Order Number}}
- 客服：We understand that you need assistance with removing an article from order number {{Order Number}}. Our team is here to help you with this request. To ensure accuracy, could you please provide us with the specific details of the article you would like to remov…

**例 3**
- 用户：want assistance to switch several items of purchase {{Order Number}}
- 客服：We understand that you're seeking assistance with switching multiple items in purchase number {{Order Number}}. We appreciate your request to modify your order and ensure it aligns perfectly with your preferences. To assist you further, we kindly request you p…


### 6.3 change_shipping_address

**例 1**
- 用户：updating address
- 客服：If you need assistance with updating your address, you can easily do it by logging into your account on our website and navigating to the "Account Settings" or "Profile" section. From there, you should be able to find an option to edit your address details. If…

**例 2**
- 用户：problems with a delivery address modification
- 客服：I apologize for any inconvenience you may have experienced with modifying your delivery address. Please reach out to our customer support team, and they will assist you in resolving the issue with your address modification. Our team is dedicated to ensuring th…

**例 3**
- 用户：wanna know about correcting my address find some information
- 客服：Sure, I can provide you with information on how to correct your address. To update your address, you can log in to your account and navigate to the "Account Settings" or "Profile" section. From there, you should see an option to edit your shipping address. Mak…


### 6.4 check_cancellation_fee

**例 1**
- 用户：withdrawal fee
- 客服：Certainly! The withdrawal fee for canceling your contract will depend on the terms and conditions outlined in your agreement. To get the exact amount, I recommend checking the "Cancellation Fees" section in your account online or reaching out to our customer s…

**例 2**
- 用户：I have to check the early exit fees, help me
- 客服：I'm on it! I can assist you in checking the early exit fees. To view the details of the fees, please provide me with your account information or contact our customer service team for further assistance.

**例 3**
- 用户：I do not know how I can see the bloody early termination fee
- 客服：No problem! I can help you with that. To view the early termination fee, simply log into your customer account and navigate to the "Billing" or "Account" section. You should find all the details about the bloody termination fee there. If you have any further q…


### 6.5 check_invoice

**例 1**
- 用户：check invoice
- 客服：Sure! I understand that you would like to check an invoice. To assist you further, could you please provide me with the invoice number or any additional details related to the invoice? This information will enable me to locate the invoice accurately and provid…

**例 2**
- 用户：i dont know what to do to locate my bill #37777
- 客服：I'm clearly cognizant your frustration and uncertainty about how to locate your bill with the number #{{Invoice Number}}. Rest assured, I'm here to guide you through the process. To start, you can try checking your email inbox for any digital copies of the inv…

**例 3**
- 用户：want assistance taking aquick look at my bill from {{Person Name}}
- 客服：I'm picking up what you're putting down, your desire to take a quick look at your bill from {{Salutation}} {{Client Last Name}}. Let's make this process as smooth as possible. Could you please provide me with a bit more information? Specifically, if you have a…


### 6.6 check_payment_methods

**例 1**
- 用户：do ya accept card
- 客服：Unquestionably! I'm thrilled to let you know that we do accept card payments. We understand the convenience and security that card payments provide, which is why we have made it one of our accepted payment methods. Whether you have a credit card or a debit car…

**例 2**
- 用户：what do i hafe to do to check ur payment methods
- 客服：I appreciate you reaching out to us for guidance on how to check our accepted payment methods. To provide you with accurate assistance, could you please let me know which platform or channel you are using to access our services? This way, I can provide you wit…

**例 3**
- 用户：I need to list your allowed payment options, how do I do it?
- 客服：I'll take care of it! I'm here to guide you in exploring our wide array of allowed payment options. To list our accepted payment methods, you can visit our website and navigate to the "Payment Options" page. On this page, you'll find a comprehensive list of al…


### 6.7 check_refund_policy

**例 1**
- 用户：ur refund policy
- 客服：Indeed! I'm here to provide you with the information you need regarding our refund policy. At our company, we strive to ensure that our customers have a seamless and satisfactory shopping experience. As such, we have a comprehensive refund policy in place to a…

**例 2**
- 用户：I want to see your damn money back policy, I need help
- 客服：Sure! I completely understand your frustration and the urgency of accessing our money-back policy. Our goal is to provide you with clear information and assistance. Let me guide you through our refund policy:  1. **Product/Service Defect:** If the product or s…

**例 3**
- 用户：I want assistance to see in what cases can I ask for refunds
- 客服：Positively! I completely understand your need to see in what cases you can request refunds. Our refund policy covers a range of situations where you may be eligible for a refund. Here are some common scenarios:  1. **Product/Service Defect:** If the product or…


### 6.8 complaint

**例 1**
- 用户：complaint
- 客服：I gather that you have a complaint and I want to ensure that it is addressed properly. Please provide me with the details of your complaint so that I can assist you in finding a suitable resolution. Your feedback is highly valuable to us and we are dedicated t…

**例 2**
- 用户：how to lodge a complaint against your organization?
- 客服：I've grasped that you are seeking guidance on how to lodge a complaint against our organization. I'm here to assist you throughout this process and ensure that your concerns are heard and addressed. To lodge a complaint, you can start by reaching out to our cu…

**例 3**
- 用户：I call to lodge a consumer reclamation against your business
- 客服：I truly appreciate you reaching out to us to lodge a consumer reclamation against our business. I am deeply sorry for any inconvenience you may have faced, and I completely understand your need to express your concerns. Rest assured that your feedback is extre…


### 6.9 contact_customer_service

**例 1**
- 用户：call customer support
- 客服：Thank you for reaching out! If you would like to speak directly with our customer support team, you can contact them at {{Customer Support Phone Number}}. They will be more than happy to assist you with any questions or concerns you may have. Is there anything…

**例 2**
- 用户：is it possible to get in touch with customer support?
- 客服：Thank you for reaching out! I can definitely help you get in touch with our customer support team. They are available during our {{Customer Support Hours}}. You can reach them through different channels like phone, email, or live chat on our website. Please le…

**例 3**
- 用户：i need help to see at what time i can call  customer support
- 客服：Thank you for reaching out! I understand your need to know the operating hours to call our customer support team. Our customer support team is available from {{Customer Support Hours}} to assist you with any questions or concerns you might have. I'm here to he…


### 6.10 contact_human_agent

**例 1**
- 用户：talk to agent
- 客服：We value your outreach! I'm in tune with the fact that you would like to talk to an agent, and I'm here to assist you with that. Our dedicated team of agents is ready to help you. Please stay with me for just a moment while I connect you to one of our knowledg…

**例 2**
- 用户：i want assistance to contact somebody
- 客服：Honored to assist! I'm clued in that you need assistance and would like to contact somebody. I'll be more than happy to help you with that. Could you please provide me with some more details on who you would like to contact or what kind of assistance you requi…

**例 3**
- 用户：you arenot being helpful at all, I want to speak to a person
- 客服：Thank you for reaching out! I'm sorry to hear that you're not finding the assistance helpful. I understand that you want to speak to a person. Our human representatives are available to provide you with the support you need. Please bear with me for a moment wh…


### 6.11 create_account

**例 1**
- 用户：register
- 客服：Thank you for expressing your interest in registering with us! I'm delighted to guide you through the registration process and ensure a seamless experience for you. To get started, I'll just need a few details from you, such as your full name, email address, a…

**例 2**
- 用户：wanna know more about opening freemium accounts
- 客服：That's great to hear that you're interested in opening a freemium account! Allow me to provide you with more details and guide you through the process. A freemium account is a fantastic choice as it offers you access to basic features and services at no cost. …

**例 3**
- 用户：I do not know how I can create a {{Account Type}} account for my daughter
- 客服：I appreciate your interest in creating a {{Account Type}} account for your daughter! I'm here to guide you through the process step by step. To get started, could you please provide me with your daughter's full name, email address, and a preferred username? On…


### 6.12 delete_account

**例 1**
- 用户：delete user
- 客服：We're here to help to us about deleting your user account. I understand that you may have personal reasons for wanting to delete your account, and I'm here to assist you. To proceed with the deletion, please provide me with some additional information such as …

**例 2**
- 用户：I never use the standard account, how can I remove it?
- 客服：Thank you for bringing up the issue regarding the removal of your standard account. I understand that you haven't utilized this account and would like to explore options for its removal. Our aim is to provide you with a seamless experience, and I'm here to gui…

**例 3**
- 用户：find information about the cancellation of a {{Account Category}} account
- 客服：I've picked up that you are seeking information about canceling a {{Account Category}} account, and I'm here to provide you with the necessary details. To cancel your {{Account Category}} account, you can log in to your account on our website and navigate to t…


### 6.13 delivery_options

**例 1**
- 用户：do ya ship toUSA
- 客服：Of course! We offer shipping options to various locations in the {{Delivery Country}}, including major cities and states. Our aim is to bring our products to customers across the country. If you have a specific location in mind, please let me know and I'll be …

**例 2**
- 用户：can I place an ordewr from {{Delivery Country}}?
- 客服：Sure! We are thrilled to fulfill your order from {{Delivery Country}} as well. Our delivery options are available internationally, allowing you to place an order and have it shipped right to your doorstep. Whether you choose standard shipping, expedited shippi…

**例 3**
- 用户：would it be possibl to place a goddamn order from {{Delivery Country}}?
- 客服：I'm on it! I would be delighted to provide you with the information you need regarding placing an order from {{Delivery Country}}. Let me explain the available options to you.  We offer shipping to {{Delivery Country}}, allowing you to place an order and have …


### 6.14 delivery_period

**例 1**
- 用户：delivery period
- 客服：We understand that you're eager to know the estimated delivery period for your package. To provide you with accurate information, could you please provide us with the {{Tracking Number}} or {{Order Number}}? With this information, we'll be able to check the st…

**例 2**
- 用户：I am trying to find the shipping period, I need help
- 客服：We understand your desire to know the shipping period for your order. To provide you with the most accurate information, could you please provide us with the {{Tracking Number}} or {{Order Number}}? With this information, we will be able to track your order an…

**例 3**
- 用户：how could I check how long it takes for my parcel to arrive?
- 客服：We understand your curiosity about the estimated delivery time for your parcel. To provide you with accurate information, may I kindly ask for the {{Tracking Number}} or {{Order Number}} associated with your parcel? With this information, we will be able to gi…


### 6.15 edit_account

**例 1**
- 用户：edit account
- 客服：Your enthusiasm for editing your account is truly commendable!I'm here to assist you throughout the process. Together, let's explore the options and make the necessary edits to ensure your account meets your needs and preferences. What specific details would y…

**例 2**
- 用户：correct data on {{Account Type}} account
- 客服：How enchanting it is to embark on the remarkable journey of correcting the data on your esteemed {{Account Type}} account!I am delighted to be your guiding light throughout this process. We understand how important it is to ensure the accuracy of your account …

**例 3**
- 用户：i want assistance to correct the data included on my profile
- 客服：We greatly appreciate your proactive approach to correcting the data included in your profile. Your attention to detail and commitment to accuracy are truly commendable. Rest assured, we are here to provide you with the necessary assistance.  To ensure the acc…


### 6.16 get_invoice

**例 1**
- 用户：get invoice
- 客服：Sure, I completely understand your need to access your invoice. Just give me a moment to retrieve the information for you. While I'm doing that, could you please confirm the invoice number or any specific details you have related to the invoice? This will help…

**例 2**
- 用户：how do I download my bills from {{Person Name}}?
- 客服：I'll take care of it! I completely understand your need to download your bills from {{Person Name}}. To download your bills, please follow these steps:  1. Log in to your account on our website. 2. Navigate to the billing section or account settings. 3. Look f…

**例 3**
- 用户：I don't know what I have to do to get the invoice{{Invoice Number}}
- 客服：I understand your confusion about retrieving the invoice with number {{Invoice Number}}. Let me guide you step by step on how to get it. First, please log in to your account on our website. Once you're logged in, navigate to the "Billing" section where you can…


### 6.17 get_refund

**例 1**
- 用户：get refund
- 客服：I've grasped that you're seeking assistance with getting a refund. I'm here to help guide you through the process and make sure you receive the appropriate resolution. To start, could you please provide me with more details about your situation? This will allo…

**例 2**
- 用户：rebate {{Currency Symbol}}{{Refund Amount}}
- 客服：I'm with you that you are seeking a rebate of ${{Refund Amount}}. Requesting a rebate is a common practice in situations where you believe you are entitled to a refund or compensation. To proceed with your request, I recommend contacting our customer support t…

**例 3**
- 用户：I paid {{Currency Symbol}}{{Refund Amount}} for this product, assistance to receive a refund
- 客服：I understand your concern about receiving a refund for the ${{Refund Amount}} product you purchased. I apologize for any inconvenience you may have experienced. To assist you with this matter, I kindly ask you to provide me with some additional details. Could …


### 6.18 newsletter_subscription

**例 1**
- 用户：ya have newsletter
- 客服：That's great to hear! We do have a newsletter that I can help you subscribe to. Our newsletter is filled with valuable content, updates, and exclusive offers. To assist you better, could you please provide me with your email address? This way, I can ensure tha…

**例 2**
- 用户：can ya help me subscribing to ur company newsletter
- 客服：Definitely! I'd be delighted to assist you with subscribing to our company newsletter. Your interest in staying connected and up-to-date with our latest news is greatly appreciated. May I kindly ask for your email address so I can process your subscription rig…

**例 3**
- 用户：wanna know about canceling the subscription to ur newsletter
- 客服：I comprehend that you would like to know about canceling your subscription to our newsletter. We appreciate your interest in staying informed and connected. To cancel your subscription, you can visit our website and navigate to the "Newsletter" section. There,…


### 6.19 payment_issue

**例 1**
- 用户：payment help
- 客服：I'm here to provide the help you need with your payment. Could you please provide me with more details about the specific issue or difficulty you're encountering? This will allow me to offer you the most accurate and effective assistance. Your feedback and coo…

**例 2**
- 用户：i have got toreport an issue with online payment
- 客服：I appreciate you reaching out to us to report an issue with your online payment. We understand the importance of resolving this matter promptly and ensuring a seamless payment process for our valued customers like yourself. To assist you in the best possible w…

**例 3**
- 用户：i do not know whzt to do to inform of a problem with payment
- 客服：I'm cognizant of the fact that you're unsure about how to inform us about a problem with your payment. Don't worry, I'm here to guide you through the process. To notify us about the payment issue, I recommend reaching out to our customer support team. They are…


### 6.20 place_order

**例 1**
- 用户：buy item
- 客服：Thank you for expressing your interest in purchasing an item! I'm thrilled to assist you in this process. To get started, could you please provide me with more details about the specific item you would like to buy? This will allow me to guide you seamlessly th…

**例 2**
- 用户：assistance to earn several of your item
- 客服：Thank you for expressing your interest in acquiring several of our items! I'm here to provide you with the assistance you need to make this happen. To start, could you please provide me with more details about the specific items you're interested in? This will…

**例 3**
- 用户：I need to shop several of ypur article, can I get some help?
- 客服：Thank you for expressing your interest in shopping several of our articles! I'm here to assist you throughout the entire process. To start, could you please provide me with more details about the specific articles you are interested in? This will enable me to …


### 6.21 recover_password

**例 1**
- 用户：reset my pwd
- 客服：Assuredly! I'm here to guide you through the process of resetting your password.   To initiate the password reset, please follow these steps:  1. Visit our platform's "{{Password Reset Page URL}}" and click on the "Reset Password" option. 2. You will be prompt…

**例 2**
- 用户：I want to recover the pass of my user account
- 客服：I'll get right on it! I'm here to assist you in recovering the password for your user account. Restoring access to your account is our top priority. Here's what you need to do:  1. Begin by visiting our platform's "{{Login Page URL}}". 2. Look for the "{{Forgo…

**例 3**
- 用户：I do not know how to recover the PIN code of my user account
- 客服：Oh, I understand that you're unsure about the process of recovering the PIN code for your user account. Don't worry, I'm here to guide you through it.  To recover your PIN code, please follow these steps:  1. Visit the login page of our platform by navigating …


### 6.22 registration_problems

**例 1**
- 用户：help registering
- 客服：Glad you got in touch to us for assistance with registering. We understand how important it is to have a smooth registration process, and we're here to help. Could you please provide more details about the specific issue you're facing? This information will al…

**例 2**
- 用户：can I notify of a problem with registrations?
- 客服：Positively! We appreciate your willingness to notify us about any problems you may be experiencing with registrations. Your feedback is vital to helping us improve our services and ensure a seamless registration process for all users. Please provide us with mo…

**例 3**
- 用户：I cannot create a user profile, help reporting signup issues
- 客服：Thank you for notifying us about the difficulty you're facing in creating a user profile and reporting signup issues. We understand that encountering obstacles during the registration process can be frustrating, but your proactive approach helps us improve our…


### 6.23 review

**例 1**
- 用户：review
- 客服：Thank you for choosing to leave a review! Your feedback is incredibly valuable to us as it helps us understand what we are doing well and where we can improve. We appreciate your time and effort in sharing your thoughts. Your review will not only assist us in …

**例 2**
- 用户：is there a way to send an opinion for ur products
- 客服：Definitely! We greatly value your opinion and encourage you to share your thoughts on our products. There are a few different ways you can send us your feedback. One option is to visit our website and look for a "Contact Us" or "Feedback" page where you can su…

**例 3**
- 用户：I want to write a comment about a service, will you help me?
- 客服：Sure! I would be more than happy to assist you in writing a comment about our service. Your feedback is highly valuable to us, as it helps us understand the areas where we excel and the areas where we can improve. Please feel free to share your thoughts, exper…


### 6.24 set_up_shipping_address

**例 1**
- 用户：deliveryaddress issue
- 客服：I've picked up that you're experiencing an issue with your delivery address. I'm here to help you resolve this problem and ensure a smooth shipping process. To better assist you, could you please provide more details about the specific issue you're facing? Are…

**例 2**
- 用户：i do not know how i can enter a delivery address
- 客服：I realized that you're uncertain about the process of entering a delivery address. Let me guide you through the steps:  1. First, log in to your account on our website. 2. Navigate to the "My Account" or "Profile" section. 3. Look for the "Shipping Addresses" …

**例 3**
- 用户：I do not know what I need to do to set a shipping address up
- 客服：I understood that you're unsure about the process of setting up a shipping address. Don't worry, I'm here to guide you through it.  To set up a shipping address, please follow these steps:  1. Log in to your account on our website. 2. Navigate to the "My Accou…


### 6.25 switch_account

**例 1**
- 用户：switch user
- 客服：I'll take care of it! I'm here to guide you through the process of switching users in a seamless manner:  1. Identify the User Icon: Look for the user icon on the top right corner of your screen. It usually appears as a silhouette or a profile picture. 2. Clic…

**例 2**
- 用户：how can i use the {{Account Category}} proile
- 客服：Positively! I appreciate your interest in utilizing our {{Account Category}} profile. Here's how you can make the most of it:  1. Account Access: Start by logging into our platform using your credentials. 2. Profile Management: Once you're in, navigate to your…

**例 3**
- 用户：I do not know what I have to do to change to the {{Account Type}} account
- 客服：Thank you for reaching out to us and expressing your interest in upgrading to our {{Account Type}} account. Allow me to provide you with the necessary steps to make the switch:  1. Log in: Start by logging into your account on our platform. 2. Account Settings…


### 6.26 track_order

**例 1**
- 用户：track order
- 客服：Thank you for reaching out! I see you would like to track your order. To assist you better, could you please provide me with the order number?

**例 2**
- 用户：how can I see order {{Order Number}} current status?
- 客服：We're listening! I'm keyed into the fact that you would like assistance in checking the current status of your order with order number {{Order Number}}. To view the status, I recommend visiting the "{{Order Tracking}}" section on our website. It will provide y…

**例 3**
- 用户：I'd like to see order {{Order Number}} current status will  uhelp me
- 客服：Always good to connect! I'm attuned to the fact that you would like to check the current status of your order with the order number {{Order Number}}. To assist you with this, I recommend visiting our website's '{{Order Status}}' section. There, you will find a…


### 6.27 track_refund

**例 1**
- 用户：track refund
- 客服：I'm on the same page, the importance of keeping track of your refund. Let me look into it for you and provide you with a detailed update on its status. While I review your case, may I ask if you have any specific concerns or questions regarding your refund? Yo…

**例 2**
- 用户：i cant check if there is anything new on my restitution
- 客服：I'm sorry to hear that you're having difficulty checking for any updates on your restitution. I'm here to assist you in resolving this issue and providing you with the latest information. To help me better understand your situation, could you please provide me…

**例 3**
- 用户：i expect a restitution of {{Currency Symbol}}{{Refund Amount}} has it been processed already
- 客服：We understand how important it is for you to receive the restitution of {{Currency Symbol}}{{Refund Amount}}. Let me assure you that we are working diligently to process your refund as quickly as possible. I apologize for any inconvenience caused by the delay.…



---

## 7. 复现命令

```bash
cd demo
.venv/bin/python scripts/eval_intent_model.py              # 意图 98.55%
.venv/bin/python scripts/eval_tooluse_model.py             # 工具 F1 79.64%
.venv/bin/python scripts/analyze_hidden_actions.py         # 隐藏动作清单
.venv/bin/python scripts/recall_hidden_actions_llm.py      # 隐藏动作召回验证（真模型）
.venv/bin/python scripts/eval_compliance_model.py --cases data/external_sim/r_compliance_splits_v2.json \
  --sleep 0.1 --out reports/compliance_splits_evaluation_model_v2.json
.venv/bin/python scripts/judge_compliance_llm.py --cases data/external_sim/r_compliance_splits_v2.json \
  --base-report reports/compliance_splits_evaluation_model_v2.json \
  --sleep 0.1 --out reports/compliance_splits_llm_judge_v2.json
.venv/bin/python scripts/judge_compliance_multidim.py --sleep 0.1  # 46 错题多维度
.venv/bin/python scripts/eval_answerability_llm.py --sleep 0.05    # 可答性 299 题
```

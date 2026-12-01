"""评测内核：badcase / golden / 满意度代理 / RAG 质量（纯函数零网络）。

RAG 质量（rag_metrics）：四维（RAGAS 风格）+ canary + 惩罚评分 + 三层错误归因；
judge 默认规则代理可离线复算，真实 LLM judge 由调用方注入（本模块零出站）。
"""

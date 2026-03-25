# DSL Agent

基于 `意图识别 + DSL 规则引擎 + 可选 LLM 增强` 的客服对话原型。

## 快速开始

```bash
pip install -r requirements.txt
```

可选：配置 `.env`（或系统环境变量）

```bash
cp .env.example .env
# 填写 DEEPSEEK_API_KEY
```

运行：

```bash
python main.py
```

## 运行测试

```bash
python test_stub.py
python test_regression.py
```

## 目录说明

- `main.py`: 命令行对话入口
- `hybrid_intent_analyzer.py`: LLM+规则混合意图识别
- `intelligent_dsl_interpreter.py`: DSL 解析与执行核心
- `dsl_scripts/*.dsl`: 业务规则脚本
- `models.py`: LLM API 客户端封装

## 设计说明

- 未配置 `DEEPSEEK_API_KEY` 时，系统仍可运行，自动回退到规则路径。
- DSL 支持 `WHEN/SET/CALL/RESPOND/JMP/JMP_IF/#LABEL` 等结构。
- 模板变量支持简单表达式与函数调用，例如：
  - `{total_price*quantity}`
  - `{get_suggestion(error_code)}`

# 未知意图处理脚本 - 优先级：1
PRIORITY 1

# 处理无意义输入
WHEN intent == "unknown" AND user_input.length < 10 THEN
    RESPOND "抱歉，我没有理解您的输入。您可以尝试：\n1. 描述具体问题\n2. 询问产品价格\n3. 寻求技术支持\n4. 讲个笑话放松一下"

# 处理长无意义输入
WHEN intent == "unknown" AND user_input.length >= 10 THEN
    RESPOND "您的输入似乎有些复杂，我没有完全理解。\n请尝试用更简单的语言描述您的问题。"

FALLBACK "我不太确定您的意思。您可以换个说法或告诉我具体想了解什么？"
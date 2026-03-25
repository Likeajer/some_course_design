# 问候脚本 - 优先级：10
PRIORITY 10

# 入口点：基础问候检测
#LABEL greeting_start
WHEN intent == "greeting" OR user_input CONTAINS "你好" OR user_input CONTAINS "您好" THEN
    CALL analyze_sentiment()
    CALL get_time()
    JMP_IF (conversation.length > 0) TO returning_greeting
    JMP first_time_greeting

# 首次问候
#LABEL first_time_greeting
WHEN TRUE THEN
    CALL get_date()
    JMP_IF (current_time CONTAINS "上午") TO morning_greeting
    JMP_IF (current_time CONTAINS "下午") TO afternoon_greeting
    JMP_IF (current_time CONTAINS "晚上") TO evening_greeting
    JMP general_greeting

# 上午问候
#LABEL morning_greeting
WHEN TRUE THEN
    RESPOND "☀️ 早上好！我是智能客服助手，新的一天很高兴为您服务。有什么可以帮您的吗？"
    JMP offer_assistance

# 下午问候
#LABEL afternoon_greeting
WHEN TRUE THEN
    RESPOND "🌞 下午好！我是智能客服助手，下午愉快。有什么需要帮助的吗？"
    JMP offer_assistance

# 晚上问候
#LABEL evening_greeting
WHEN TRUE THEN
    RESPOND "🌙 晚上好！我是智能客服助手，晚上还在线为您服务。有什么可以帮您的？"
    JMP offer_assistance

# 通用问候
#LABEL general_greeting
WHEN TRUE THEN
    RESPOND "👋 您好！我是智能客服助手，很高兴为您服务。有什么可以帮您的吗？"
    JMP offer_assistance

# 再次问候（有对话历史）
#LABEL returning_greeting
WHEN conversation.length > 0 THEN
    JMP_IF (sentiment.label == "negative") TO apology_greeting
    JMP_IF (sentiment.label == "positive") TO positive_return_greeting
    JMP neutral_return_greeting

# 道歉问候（上次有负面情绪）
#LABEL apology_greeting
WHEN sentiment.label == "negative" THEN
    RESPOND "🙏 您好，我们又见面了。上次没能完全解决您的问题，非常抱歉。
    请问还有什么可以帮您的？我会更认真地为您服务。"
    JMP offer_assistance

# 积极返回问候
#LABEL positive_return_greeting
WHEN sentiment.label == "positive" THEN
    RESPOND "😊 您好，很高兴再次见到您！
    上次的交流很愉快，今天有什么需要帮助的吗？"
    JMP offer_assistance

# 中性返回问候
#LABEL neutral_return_greeting
WHEN TRUE THEN
    RESPOND "👋 您好，欢迎回来！继续为您服务。
    请问今天有什么需要帮助的吗？"
    JMP offer_assistance

# 提供帮助选项
#LABEL offer_assistance
WHEN TRUE THEN
    CALL get_hot_products()
    RESPOND "💡 我可以为您提供以下帮助：
    1. 产品购买和咨询
    2. 订单查询和管理
    3. 技术支持和服务
    4. 投诉和建议反馈
    
    当前热门商品：{hot_products}
    
    请告诉我您需要什么帮助？"
    JMP conversation_start

# 开始对话流程
#LABEL conversation_start
WHEN TRUE THEN
    # 设置对话状态变量
    RESPOND "我已经准备好为您服务，请随时告诉我您的需求。"

# 特殊问候类型处理
WHEN user_input CONTAINS "早上好" THEN
    RESPOND "☀️ 早上好！祝您今天心情愉快，有什么可以帮助您的？"
    JMP offer_assistance

WHEN user_input CONTAINS "下午好" THEN
    RESPOND "🌞 下午好！下午时光美好，有什么需要帮助的吗？"
    JMP offer_assistance

WHEN user_input CONTAINS "晚上好" THEN
    RESPOND "🌙 晚上好！晚上还在为您服务，有什么可以帮您的？"
    JMP offer_assistance

WHEN user_input CONTAINS "嗨" OR user_input CONTAINS "hi" OR user_input CONTAINS "hello" THEN
    RESPOND "👋 嗨！我是您的智能客服助手，很高兴见到您！有什么可以帮您的吗？"
    JMP offer_assistance

# 问候结束处理
#LABEL greeting_end
WHEN TRUE THEN
    # 清理临时变量
    RESPOND "问候流程结束，等待您的下一步指示。"

FALLBACK "您好！欢迎使用我们的服务，有什么可以帮您的吗？"
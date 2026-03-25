# 投诉脚本 - 优先级：80
PRIORITY 80

# 1. 明确投诉意图
WHEN intent == "complaint" AND entities.complaint_type THEN
    SET complaint_type = entities.complaint_type
    CALL analyze_sentiment()
    CALL get_date()
    CALL get_time()
    RESPOND "非常抱歉您对{complaint_type}不满意。
    投诉时间：{current_date} {current_time}
    {sentiment.label == 'negative' ? '检测到您情绪比较激动，我们会优先处理！' : ''}
    请详细描述您遇到的问题，我们会立即调查。"
    JMP_IF (sentiment.label == 'negative') TO priority_handling

# 2. 有负面词但没有明确投诉类型
WHEN intent == "complaint" OR (intent == "unknown" AND entities.sentiment == "negative") THEN
    CALL analyze_sentiment()
    RESPOND "非常抱歉让您有不好的体验。{sentiment.label == 'negative' ? '听到您的不满我们很重视！' : ''}
    请告诉我您要投诉的具体问题：
    1. 商品质量问题
    2. 服务态度问题
    3. 技术问题
    4. 其他问题"
    JMP_IF (sentiment.label == 'negative') TO priority_handling
    JMP_IF (user_input CONTAINS "网络") TO network_complaint

# 3. 网络相关问题投诉
#LABEL network_complaint
WHEN user_input CONTAINS "网络" OR entities.complaint_type CONTAINS "网络" THEN
    RESPOND "网络问题投诉已记录。我们的网络技术支持团队将在1小时内联系您处理。"
    JMP escalation_procedure

# 4. 优先处理流程
#LABEL priority_handling
WHEN sentiment.label == 'negative' OR entities.urgency == "high" THEN
    CALL generate_order_id("COMP")
    RESPOND "优先投诉处理！您的投诉编号：{order_id}。客服主管将在15分钟内联系您。"
    JMP escalation_procedure

# 5. 升级处理流程
#LABEL escalation_procedure
WHEN TRUE THEN
    RESPOND "为了更好解决您的问题，我们需要：
    1. 记录您的联系方式
    2. 了解具体发生时间
    3. 收集相关证据（截图、订单号等）
    
    请提供上述信息，或直接拨打投诉专线：400-123-4567"
    JMP feedback_request

# 6. 反馈请求
#LABEL feedback_request
WHEN TRUE THEN
    CALL get_time()
    RESPOND "我们已经启动投诉处理流程（{current_time}）。请保持电话畅通，我们会在24小时内给您反馈。"
    JMP case_closed

# 7. 投诉关闭
#LABEL case_closed
WHEN TRUE THEN
    RESPOND "感谢您的反馈。我们会认真调查并改进，祝您生活愉快！"

# 8. 通用投诉处理
WHEN intent == "complaint" THEN
    RESPOND "非常抱歉给您带来不便。请详细说明您遇到的问题，我们会认真处理。"
    JMP general_processing

# 9. 通用处理流程
#LABEL general_processing
WHEN TRUE THEN
    RESPOND "已记录您的投诉，我们的客服专员会在2小时内联系您。请提供：
    1. 订单号（如有）
    2. 问题发生的具体时间
    3. 您的联系方式"

FALLBACK "投诉已记录，我们会尽快安排专员与您联系处理。"
# 技术支持脚本 - 支持条件跳转
PRIORITY 85

# 入口点
#LABEL tech_support
WHEN intent == "support" AND entities.error_code THEN
    SET error_code = entities.error_code
    CALL explain_http_code(error_code)
    CALL get_time()
    RESPOND "🛠️ 技术支持分析（{current_time}）状态码 {error_code}：{explanation}建议操作：1. {get_suggestion(error_code)}2. 检查网络连接3. 联系系统管理员"
    JMP_IF (error_code == "404") TO common_errors

# 常见错误处理
#LABEL common_errors
WHEN error_code == "404" THEN
    RESPOND "404错误通常表示页面不存在。请检查URL是否正确，或尝试清除浏览器缓存。"

# 网络相关问题
WHEN intent == "support" AND user_input CONTAINS "网络" THEN
    CALL get_time()
    RESPOND "🌐 网络问题诊断（{current_time}）建议排查步骤：1. 检查网络连接状态2. 重启路由器3. 尝试使用其他网络"
    JMP_IF (user_input CONTAINS "慢") TO slow_network

# 网络慢处理
#LABEL slow_network
WHEN user_input CONTAINS "慢" THEN
    RESPOND "网络慢可能是由于：1. 带宽不足 2. 服务器负载高 3. 本地网络问题。建议联系网络提供商。"

FALLBACK "技术问题需要具体分析，请提供更多细节信息。"
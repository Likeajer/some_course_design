# 笑话脚本 - 优先级：70
PRIORITY 70

# 入口点：检测笑话意图
#LABEL joke_start
WHEN intent == "joke" OR user_input CONTAINS "笑话" OR user_input CONTAINS "搞笑" THEN
    CALL analyze_sentiment()
    CALL get_time()
    JMP_IF (sentiment.label == "negative") TO mood_enhancement_joke
    JMP_IF (current_time CONTAINS "早上" OR current_time CONTAINS "上午") TO morning_joke
    JMP_IF (current_time CONTAINS "晚上") TO evening_joke
    JMP general_joke_request

# 情绪增强笑话（用户情绪负面时）
#LABEL mood_enhancement_joke
WHEN sentiment.label == "negative" THEN
    RESPOND "😔 检测到您心情不太好，让我讲个笑话帮您放松一下..."
    CALL llm_enhance("uplifting_joke")
    RESPOND "{llm_enhanced_response}"
    JMP joke_follow_up

# 早上笑话
#LABEL morning_joke
WHEN TRUE THEN
    RESPOND "🌅 早上的好心情从笑话开始！让我想想..."
    JMP_IF (llm_available) TO llm_morning_joke
    JMP builtin_morning_joke

# 早上笑话 - LLM版本
#LABEL llm_morning_joke
WHEN llm_available THEN
    CALL llm_enhance("morning_joke")
    RESPOND "{llm_enhanced_response}"
    JMP joke_follow_up

# 早上笑话 - 内置版本
#LABEL builtin_morning_joke
WHEN TRUE THEN
    RESPOND "☕ 早上喝咖啡时想到的：为什么咖啡杯会迟到？因为它需要时间酝酿！"
    JMP joke_follow_up

# 晚上笑话
#LABEL evening_joke
WHEN TRUE THEN
    RESPOND "🌙 晚上适合轻松一下，让我讲个晚安笑话..."
    JMP_IF (llm_available) TO llm_evening_joke
    JMP builtin_evening_joke

# 晚上笑话 - LLM版本
#LABEL llm_evening_joke
WHEN llm_available THEN
    CALL llm_enhance("evening_joke")
    RESPOND "{llm_enhanced_response}"
    JMP joke_follow_up

# 晚上笑话 - 内置版本
#LABEL builtin_evening_joke
WHEN TRUE THEN
    RESPOND "🌃 晚上程序员在想什么？'为什么我写的代码白天能运行，晚上就报错？因为代码也怕黑！'"
    JMP joke_follow_up

# 通用笑话请求
#LABEL general_joke_request
WHEN TRUE THEN
    RESPOND "😄 哈哈，好的！现在时间{current_time}，让我给您讲个笑话："
    JMP_IF (confidence > 0.8) TO high_confidence_joke
    JMP low_confidence_joke

# 高置信度笑话
#LABEL high_confidence_joke
WHEN confidence > 0.8 THEN
    CALL tell_joke()
    RESPOND "{joke}"
    JMP joke_follow_up

# 低置信度笑话
#LABEL low_confidence_joke
WHEN TRUE THEN
    CALL llm_enhance("joke")
    RESPOND "{llm_enhanced_response}"
    JMP joke_follow_up

# 用户澄清不是投诉，只是想听笑话
WHEN user_input CONTAINS "不是要投诉" AND user_input CONTAINS "笑话" THEN
    RESPOND "😅 抱歉刚才误解了！原来您是想听笑话呀！"
    JMP_IF (user_input CONTAINS "程序员") TO programmer_joke
    JMP general_joke_request

# 程序员笑话
#LABEL programmer_joke
WHEN user_input CONTAINS "程序员" THEN
    RESPOND "👨‍💻 程序员笑话来啦！为什么程序员总把万圣节和圣诞节搞混？因为 Oct 31 == Dec 25！"
    JMP joke_follow_up

# 用户说"讲个笑话"
WHEN user_input CONTAINS "讲个笑话" OR user_input CONTAINS "说个笑话" THEN
    RESPOND "🎭 笑话时间到！"
    CALL get_time()
    RESPOND "现在时间{current_time}，让我为您精心挑选一个..."
    JMP_IF (user_input CONTAINS "冷") TO cold_joke
    JMP_IF (user_input CONTAINS "短") TO short_joke
    JMP random_joke_type

# 冷笑话
#LABEL cold_joke
WHEN user_input CONTAINS "冷" THEN
    RESPOND "❄️ 冷笑话来啦：为什么北极熊不吃企鹅？因为企鹅在南极！"
    JMP joke_follow_up

# 短笑话
#LABEL short_joke
WHEN user_input CONTAINS "短" THEN
    RESPOND "⚡ 短笑话：程序员节日：1024"
    JMP joke_follow_up

# 随机笑话类型
#LABEL random_joke_type
WHEN TRUE THEN
    RESPOND "🤔 让我想想...有了！"
    CALL tell_joke()
    RESPOND "{joke}"
    JMP joke_follow_up

# 笑话后互动
#LABEL joke_follow_up
WHEN TRUE THEN
    RESPOND "希望这个笑话能让您开心一笑！😊
    
    还想听更多笑话吗？或者有其他需要帮助的？"
    JMP_IF (sentiment.label == "positive") TO positive_follow_up
    JMP neutral_follow_up

# 积极情绪后跟进
#LABEL positive_follow_up
WHEN sentiment.label == "positive" THEN
    RESPOND "😄 看到您喜欢笑话真好！我可以继续讲，或者帮您解决其他问题。"
    JMP joke_continuation_options

# 中性情绪后跟进
#LABEL neutral_follow_up
WHEN TRUE THEN
    RESPOND "🤔 这个笑话怎么样？需要换个类型的笑话吗？"
    JMP joke_continuation_options

# 笑话继续选项
#LABEL joke_continuation_options
WHEN TRUE THEN
    RESPOND "💡 接下来可以：
    1. 再来一个笑话
    2. 换个类型的笑话（冷的/程序员/短的）
    3. 开始其他业务咨询
    4. 结束笑话时间"
    JMP joke_session_end

# 笑话会话结束
#LABEL joke_session_end
WHEN TRUE THEN
    CALL get_time()
    RESPOND "🎉 笑话时间结束（{current_time}），感谢您的收听！
    
    希望您今天保持好心情，有什么需要随时叫我！"

# 备选笑话源（当其他条件都不匹配时）
#LABEL fallback_joke
WHEN TRUE THEN
    CALL tell_joke()
    RESPOND "🤖 让我试试讲个笑话：{joke}
    
    想听笑话是吗？您可以直接说'讲个笑话'或者'幽默一下'。"

FALLBACK "想听笑话是吗？我虽然不是很擅长讲笑话，但我会尽力让您开心！您可以试试说'讲个笑话'或者'幽默一下'。"
# 价格询问脚本 - 优先级：20
PRIORITY 20

# 入口点：价格查询流程
#LABEL price_inquiry_start
WHEN intent == "price" OR user_input CONTAINS "多少钱" OR user_input CONTAINS "价格" THEN
    CALL extract_price()
    CALL analyze_sentiment()
    JMP_IF (entities.product) TO specific_product_price
    JMP general_price_inquiry

# 特定产品价格查询
#LABEL specific_product_price
WHEN entities.product THEN
    SET product = entities.product
    CALL check_inventory(product)
    CALL extract_price_from_context()
    JMP_IF (extracted_price > 0) TO price_found_in_input
    JMP query_product_price

# 从输入中找到价格
#LABEL price_found_in_input
WHEN extracted_price > 0 THEN
    SET unit_price = extracted_price
    JMP_IF (entities.quantity) TO calculate_total_with_quantity
    JMP display_price_info

# 计算带数量的总价
#LABEL calculate_total_with_quantity
WHEN entities.quantity THEN
    SET quantity = entities.quantity
    CALL calculate_total_price(unit_price, quantity)
    CALL apply_discount()
    JMP display_detailed_price

# 显示详细价格信息
#LABEL display_detailed_price
WHEN total_price > 0 THEN
    CALL format_currency(total_price)
    CALL format_currency(discounted_price)
    RESPOND "💰 价格明细：
    产品：{product}
    单价：{unit_price}{currency_symbol}
    数量：{quantity}
    总价：{formatted_amount}
    {discounted_price != total_price ? '折扣后：' + formatted_discounted_price + '（已优惠' + round((1 - discounted_price/total_price)*100, 1) + '%）' : ''}"
    JMP price_comparison

# 显示价格信息
#LABEL display_price_info
WHEN TRUE THEN
    RESPOND "💰 {product}的价格信息：
    当前{inventory_status}
    参考价格范围：{get_price_range(product)}
    具体价格因型号、配置和促销活动而异。"
    JMP offer_detailed_query

# 查询产品价格
#LABEL query_product_price
WHEN TRUE THEN
    RESPOND "🔍 正在查询{product}的价格信息..."
    JMP_IF (inventory_status CONTAINS "有货") TO in_stock_price
    JMP_IF (inventory_status CONTAINS "缺货") TO out_of_stock_price
    JMP unknown_product_price

# 有货产品价格
#LABEL in_stock_price
WHEN inventory_status CONTAINS "有货" THEN
    RESPOND "✅ {product}目前有货！
    价格信息：
    基础款：{get_base_price(product)}
    标准款：{get_standard_price(product)}
    高端款：{get_premium_price(product)}
    
    您对哪个型号感兴趣？"
    JMP offer_configuration

# 缺货产品价格
#LABEL out_of_stock_price
WHEN inventory_status CONTAINS "缺货" OR inventory_status CONTAINS "无货" THEN
    CALL get_suggested_products(product)
    RESPOND "❌ 抱歉，{product}目前缺货。
    
    您可以考虑以下替代产品：
    {suggested_products}
    
    或者等有货时通知您？"
    JMP offer_notification

# 未知产品价格
#LABEL unknown_product_price
WHEN TRUE THEN
    CALL get_hot_products()
    RESPOND "🤔 暂时没有找到{product}的详细价格信息。
    
    您可以：
    1. 提供更具体的型号
    2. 查看热门产品价格
    3. 联系客服获取报价
    
    当前热门产品：{hot_products}"
    JMP general_price_inquiry

# 通用价格询问
#LABEL general_price_inquiry
WHEN TRUE THEN
    CALL get_hot_products()
    RESPOND "📋 您想问哪个产品的价格呢？
    
    我可以为您查询以下产品：
    {hot_products}
    
    或者告诉我具体产品名称，我为您详细查询。"
    JMP specific_product_selection

# 产品选择指导
#LABEL specific_product_selection
WHEN TRUE THEN
    RESPOND "💡 请告诉我您想了解的具体产品名称和型号。
    
    例如：
    - '苹果手机的价格'
    - '笔记本电脑多少钱'
    - '咖啡机价格'"
    JMP price_query_end

# 价格比较
#LABEL price_comparison
WHEN TRUE THEN
    CALL get_competitor_price(product)
    RESPOND "📊 价格比较：
    我们：{unit_price}{currency_symbol}
    市场参考价：{competitor_price}{currency_symbol}
    {unit_price < competitor_price ? '✅ 我们的价格更有优势！' : '💡 建议关注我们的促销活动'} 
    
    需要了解更多型号或配置吗？"
    JMP offer_configuration

# 提供配置选项
#LABEL offer_configuration
WHEN TRUE THEN
    RESPOND "⚙️ 不同配置价格：
    1. 基础配置：{get_base_price(product)}
    2. 标准配置：{get_standard_price(product)}
    3. 高端配置：{get_premium_price(product)}
    4. 定制配置：需联系客服报价
    
    您对哪种配置感兴趣？"
    JMP offer_purchase_assistance

# 购买协助
#LABEL offer_purchase_assistance
WHEN TRUE THEN
    RESPOND "🛒 价格了解清楚了吗？
    
    下一步：
    1. 了解更多配置详情
    2. 查看用户评价
    3. 直接购买
    4. 咨询客服
    
    请告诉我您的选择。"
    JMP price_query_end

# 提供详细查询
#LABEL offer_detailed_query
WHEN TRUE THEN
    RESPOND "🔎 需要更详细的价格信息吗？
    
    您可以：
    1. 询问具体型号价格
    2. 了解折扣信息
    3. 比较不同配置
    4. 查询促销活动
    
    请告诉我您的需求。"
    JMP price_query_end

# 提供到货通知
#LABEL offer_notification
WHEN TRUE THEN
    RESPOND "📅 想等{product}有货时收到通知吗？
    
    请提供您的联系方式，有货时第一时间通知您。"
    JMP price_query_end

# 价格查询结束
#LABEL price_query_end
WHEN TRUE THEN
    CALL get_time()
    RESPOND "⏰ 价格查询服务结束（{current_time}）。
    
    有任何价格问题，随时再问我！"

# 辅助函数定义
WHEN function == "get_price_range" THEN
    SET price_ranges = {
        "手机": "¥1000 - ¥10000",
        "电脑": "¥3000 - ¥20000", 
        "咖啡": "¥50 - ¥500",
        "茶": "¥30 - ¥300",
        "耳机": "¥100 - ¥2000",
        "手表": "¥500 - ¥5000"
    }
    RESPOND "{price_ranges.get(product, '¥100 - ¥10000')}"

WHEN function == "get_base_price" THEN
    SET base_prices = {
        "手机": "¥1999",
        "电脑": "¥3999",
        "咖啡": "¥99",
        "耳机": "¥199"
    }
    RESPOND "{base_prices.get(product, '¥999')}"

WHEN function == "get_standard_price" THEN
    SET standard_prices = {
        "手机": "¥2999",
        "电脑": "¥5999",
        "咖啡": "¥199",
        "耳机": "¥399"
    }
    RESPOND "{standard_prices.get(product, '¥1999')}"

WHEN function == "get_premium_price" THEN
    SET premium_prices = {
        "手机": "¥5999",
        "电脑": "¥9999",
        "咖啡": "¥299",
        "耳机": "¥799"
    }
    RESPOND "{premium_prices.get(product, '¥2999')}"

WHEN function == "get_competitor_price" THEN
    SET competitor_prices = {
        "手机": "¥2499",
        "电脑": "¥5499",
        "咖啡": "¥129",
        "耳机": "¥299"
    }
    RESPOND "{competitor_prices.get(product, '¥1499')}"

FALLBACK "价格信息因产品而异，请告诉我具体想了解什么产品？我会为您详细查询。"
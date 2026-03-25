PRIORITY 95

#LABEL purchase_start
WHEN intent == "purchase" THEN
    CALL analyze_sentiment()
    JMP_IF (entities.product AND entities.quantity AND entities.unit_price) TO complete_purchase_info
    JMP_IF (entities.product AND entities.quantity) TO partial_purchase_info
    JMP_IF (entities.product) TO product_only
    JMP_IF (user_input CONTAINS "确认" OR entities.action == "confirm") TO confirm_purchase
    JMP_IF (user_input CONTAINS "取消" OR user_input CONTAINS "修改") TO modify_purchase
    JMP_IF (user_input CONTAINS "订单状态" OR user_input CONTAINS "查询订单") TO check_order_status
    JMP general_purchase_inquiry

#LABEL complete_purchase_info
WHEN entities.product AND entities.quantity AND entities.unit_price THEN
    SET product = entities.product
    SET quantity = entities.quantity
    SET unit_price = entities.unit_price
    CALL extract_price(unit_price)
    CALL calculate_total_price()
    CALL format_currency(total_price)
    CALL generate_order_id("PUR")
    CALL check_inventory(product)
    CALL get_date()
    CALL get_time()
    JMP_IF (inventory_status CONTAINS "缺货" OR inventory_status CONTAINS "无货") TO process_out_of_stock
    JMP wait_confirmation

#LABEL partial_purchase_info
WHEN entities.product AND entities.quantity THEN
    SET product = entities.product
    SET quantity = entities.quantity
    CALL check_inventory(product)
    JMP_IF (inventory_status CONTAINS "缺货" OR inventory_status CONTAINS "无货") TO process_out_of_stock
    JMP query_price_for_product

#LABEL product_only
WHEN entities.product THEN
    SET product = entities.product
    SET quantity = 1
    CALL check_inventory(product)
    JMP query_price_for_product

#LABEL query_price_for_product
WHEN intent == "purchase" AND (product OR entities.product) THEN
    CALL get_suggested_products(product)
    RESPOND "{product} 的价格信息：
    当前库存：{inventory_status}
    参考价格：请提供具体型号后确认最终价格。
    建议搭配：{suggested_products}
    如需下单，请补充数量和单价（例如：手机 两个 单价3000元）。"

#LABEL wait_confirmation
WHEN intent == "purchase" AND order_id THEN
    CALL check_pending_order()
    RESPOND "订单待确认：
    订单号：{pending_order_info.order_id}
    商品：{pending_order_info.product}
    数量：{pending_order_info.quantity}
    金额：{formatted_amount}
    请回复“确认”完成下单，回复“修改”调整订单，或回复“取消”结束流程。"

#LABEL confirm_purchase
WHEN user_input CONTAINS "确认" OR entities.action == "confirm" THEN
    CALL get_pending_order()
    CALL check_order_status()
    RESPOND "订单已确认：
    订单号：{pending_order_info.order_id}
    商品：{pending_order_info.product}
    数量：{pending_order_info.quantity}
    当前状态：{order_status}
    感谢下单。"

#LABEL modify_purchase
WHEN user_input CONTAINS "取消" OR user_input CONTAINS "修改" THEN
    RESPOND "已进入订单修改流程，请按“商品 数量 单价”重新发送，例如：手机 2 3000元。"

#LABEL check_order_status
WHEN user_input CONTAINS "订单状态" OR user_input CONTAINS "查询订单" OR entities.order_id THEN
    CALL get_pending_order()
    CALL check_order_status()
    RESPOND "订单状态查询：
    订单号：{pending_order_info.order_id}
    当前状态：{order_status}
    如需人工协助，请回复“转人工”。"

#LABEL process_out_of_stock
WHEN intent == "purchase" AND (inventory_status CONTAINS "缺货" OR inventory_status CONTAINS "无货") THEN
    CALL get_suggested_products(product)
    RESPOND "很抱歉，{product} 当前库存不足。
    你可以考虑这些替代商品：{suggested_products}
    回复“到货通知”可在补货后第一时间提醒你。"

#LABEL process_unknown_inventory
WHEN intent == "purchase" THEN
    RESPOND "暂时无法确认库存状态，请补充更具体的商品型号。"

#LABEL general_purchase_inquiry
WHEN intent == "purchase" THEN
    RESPOND "我可以帮你完成下单，请告诉我商品、数量和单价。
    示例：我要买手机 两个 单价3000元。"

FALLBACK "暂时没有理解你的购买需求，请告诉我商品名称、数量和单价。"


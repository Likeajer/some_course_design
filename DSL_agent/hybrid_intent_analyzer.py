"""
智能融合意图识别模块 - 结合LLM的智能和规则的确定性

这个模块实现了混合意图识别系统，结合了大型语言模型(LLM)的智能理解能力
和规则系统的确定性优势。系统首先尝试使用LLM进行意图识别，如果LLM
失败或置信度不足，则回退到规则匹配。

主要特性：
1. 智能优先：优先使用LLM进行意图理解
2. 规则保障：规则系统作为回退保障
3. 混合决策：LLM和规则可以协同工作
4. 错误恢复：多种异常处理机制
"""
import json
import re
from typing import Dict, Any, List, Optional
from models import get_api_client  # 假设有一个获取API客户端的模块


class HybridIntentAnalyzer:
    """
    混合意图分析器 - LLM智能 + 规则确定性
    
    这个类实现了混合意图识别策略：
    1. 主要使用LLM进行智能意图识别
    2. 使用规则系统作为回退和验证
    3. 支持多种语言和表达方式
    4. 提供详细的意图分析结果
    
    使用示例：
        analyzer = HybridIntentAnalyzer(api_key="your_api_key")
        result = analyzer.analyze_intent("我想买一杯咖啡")
    """
    
    def __init__(self, api_key: str = None):
        """
        初始化混合意图分析器
        
        参数:
            api_key: LLM API的密钥，如果为None则使用默认配置
        """
        # 获取LLM API客户端，用于与语言模型交互
        self.api_client = get_api_client(api_key)
        
        # 基础意图映射（用于规则回退）
        # 每个意图对应一组关键词，当LLM不可用时使用这些规则进行匹配
        self.base_intents = {
            "greeting": ["你好", "您好", "hi", "hello", "早上好", "下午好", "晚上好", "嗨"],
            "purchase": ["买", "购买", "想买", "要买", "给我", "下单", "订购", "购物"],
            "inquiry": ["问", "咨询", "查询", "了解", "怎么", "如何", "哪里", "什么时候"],
            "complaint": ["投诉", "抱怨", "不满", "生气", "问题", "错误", "故障", "坏了"],
            "support": ["帮助", "支持", "客服", "人工", "解决", "怎么办", "怎么解决"],
            "joke": ["笑话", "搞笑", "幽默", "讲个笑话", "开心一下", "逗我笑"],
            "logistics": ["物流", "快递", "送货", "配送", "运输", "发货", "到货"],
            "name": ["名字", "姓名", "叫什么", "你是谁", "what's your name", "who are you"],
            "price": ["多少钱", "价格", "售价", "报价", "价位", "how much"],
            "thanks": ["谢谢", "感谢", "多谢", "thx", "thanks", "thank you"]
        }
    
    def analyze_intent(self, user_input: str, context: List[Dict] = None) -> Dict[str, Any]:
        """
        混合意图分析 - 主要使用LLM，规则作为回退
        
        这是主要的外部接口方法，处理整个意图分析流程：
        1. 首先尝试使用LLM进行智能分析
        2. 如果LLM分析成功且置信度足够高，直接使用LLM结果
        3. 否则，使用规则系统进行回退分析
        4. 如果LLM调用失败，直接使用规则分析
        
        参数:
            user_input: 用户输入的文本
            context: 对话上下文，格式为消息列表，每个消息是字典，包含role和content
            
        返回:
            意图分析结果，包含以下字段:
            - success: 分析是否成功
            - intent: 识别的意图类别
            - confidence: 置信度(0.0-1.0)
            - entities: 提取的实体信息
            - description: 意图描述
            - method: 使用的分析方法
            - is_clear: 意图是否明确
            
        示例:
            result = analyzer.analyze_intent("你好，我想买一杯咖啡")
            print(result["intent"])  # 输出: purchase
            print(result["confidence"])  # 输出: 0.85
        """
        # 首先尝试LLM分析（保持智能）
        try:
            # 调用LLM进行意图分析
            llm_result = self._llm_analyze_intent(user_input, context)
            
            # 如果LLM分析成功且置信度足够高，直接使用
            # 置信度阈值设为0.6，可根据实际需求调整
            if llm_result.get("success", False) and llm_result.get("confidence", 0) > 0.6:
                return llm_result
            
            # 如果LLM分析失败或置信度不足，使用规则回退
            # 规则系统会参考LLM的结果，进行混合决策
            return self._rule_fallback_analysis(user_input, llm_result)
            
        except Exception as e:
            # 如果LLM分析过程出现异常，记录日志并使用纯规则分析
            print(f"[意图分析] LLM分析异常，使用规则回退: {str(e)}")
            return self._pure_rule_analysis(user_input)
    
    def _llm_analyze_intent(self, user_input: str, context: List[Dict] = None) -> Dict[str, Any]:
        """
        LLM智能意图分析（主要方法）
        
        使用大型语言模型进行意图识别，可以理解复杂的、模糊的、
        有错误的用户输入，并提供详细的意图分析结果。
        
        参数:
            user_input: 用户输入的文本
            context: 对话上下文
            
        返回:
            LLM分析结果，包含意图、置信度、实体等信息
        """
        # 构建对话上下文字符串，让LLM了解对话历史
        context_str = self._build_context_string(context)
        
        # 智能系统提示 - 让LLM理解我们的业务场景
        # 这个提示词非常重要，它定义了LLM需要完成的任务和输出格式
        system_prompt = """你是一个智能客服系统的意图分析专家。请分析用户的输入，识别其真实意图。

任务说明：
1. 理解用户的真实需求，即使是模糊的、错误的、拼写有问题的输入
2. 识别用户意图，并从以下类别中选择：
   - greeting: 问候/打招呼
   - purchase: 购买商品/服务
   - inquiry: 咨询/询问信息
   - complaint: 投诉/抱怨
   - support: 寻求技术支持
   - logistics: 物流查询
   - name: 询问姓名/身份
   - price: 询问价格
   - joke: 请求讲笑话/娱乐
   - thanks: 感谢
   - unknown: 无法识别

3. 提取关键实体信息（如产品名称、数量、错误代码等）
4. 理解上下文，如果当前对话与历史相关，请考虑上下文

特别提示：
- 用户可能输入拼音、错别字、混合中英文，请尽量理解
- 用户可能表达不清晰或开玩笑，请识别真实意图
- 对于"多少钱"、"什么名字"等直接询问，直接对应到price/name意图

请返回严格的JSON格式：
{
    "intent": "意图类别",
    "confidence": 0.0-1.0的置信度,
    "entities": {"key": "value"},
    "description": "中文描述，解释为什么这样分类",
    "is_clear": true/false  # 意图是否明确
}"""
        
        # 用户提示：结合上下文和用户输入
        user_prompt = f"{context_str}用户输入：{user_input}\n请分析意图。"
        
        try:
            # 调用LLM API，传入用户提示和系统提示
            response = self.api_client.simple_chat(user_prompt, system_prompt)
            
            # 解析LLM的响应，提取JSON格式的结果
            return self._parse_llm_response(response, user_input)
            
        except Exception as e:
            # 如果LLM调用失败，返回失败结果
            print(f"[意图分析] LLM调用失败: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def _parse_llm_response(self, response: str, user_input: str) -> Dict[str, Any]:
        """
        解析LLM响应
        
        从LLM的响应中提取JSON格式的结果，并进行验证和修正。
        如果JSON解析失败，尝试从文本中提取意图信息。
        
        参数:
            response: LLM返回的文本响应
            user_input: 原始用户输入
            
        返回:
            解析后的意图分析结果
        """
        try:
            # 尝试提取JSON部分，使用正则表达式匹配{}中的内容
            # re.DOTALL标志让.匹配包括换行符在内的所有字符
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                json_str = json_match.group()
                # 将JSON字符串解析为Python字典
                result = json.loads(json_str)
                
                # 验证和修正结果
                intent = result.get("intent", "unknown")  # 获取意图，默认为unknown
                confidence = float(result.get("confidence", 0.5))  # 获取置信度，默认为0.5
                
                # 确保意图在允许的范围内
                allowed_intents = list(self.base_intents.keys()) + ["unknown"]
                if intent not in allowed_intents:
                    # 尝试将LLM返回的意图映射到我们的类别
                    # 比如LLM返回"打招呼"，我们映射为"greeting"
                    intent = self._map_llm_intent(intent, result.get("description", ""))
                
                # 确保置信度在合理范围内(0.0-1.0)
                confidence = max(0.0, min(1.0, confidence))
                
                # 返回标准化结果
                return {
                    "success": True,
                    "intent": intent,
                    "confidence": confidence,
                    "entities": result.get("entities", {}),
                    "description": result.get("description", "LLM分析结果"),
                    "method": "llm",  # 标记为LLM方法
                    "is_clear": result.get("is_clear", confidence > 0.7)
                }
            
        except json.JSONDecodeError as e:
            # 如果JSON解析失败，打印错误信息
            print(f"[意图分析] JSON解析失败: {e}")
        
        # 如果JSON解析失败，尝试从文本中提取意图信息
        return self._extract_from_text(response, user_input)
    
    def _map_llm_intent(self, llm_intent: str, description: str) -> str:
        """
        将LLM返回的意图映射到我们的意图类别
        
        LLM可能返回各种格式的意图描述，我们需要将其标准化为
        我们的意图类别体系。
        
        参数:
            llm_intent: LLM返回的原始意图
            description: LLM返回的意图描述
            
        返回:
            映射后的标准意图类别
        """
        # 将LLM意图转换为小写，方便匹配
        llm_intent_lower = llm_intent.lower()
        
        # 意图映射表：将各种表达方式映射到标准意图
        intent_mapping = {
            "打招呼": "greeting",
            "问候": "greeting",
            "hello": "greeting",
            "购买": "purchase",
            "购物": "purchase",
            "买": "purchase",
            "询问": "inquiry",
            "咨询": "inquiry",
            "问题": "inquiry",
            "投诉": "complaint",
            "抱怨": "complaint",
            "支持": "support",
            "帮助": "support",
            "客服": "support",
            "物流": "logistics",
            "快递": "logistics",
            "姓名": "name",
            "名字": "name",
            "身份": "name",
            "价格": "price",
            "价钱": "price",
            "费用": "price",
            "笑话": "joke",
            "幽默": "joke",
            "感谢": "thanks",
            "谢谢": "thanks",
            "cost": "price",
            "discount": "price",
            "pricing": "price",
            
            # 添加确认相关映射
            "confirm": "purchase",
            "confirmation": "purchase",
            "place_order": "purchase",
            "order": "purchase"
        }
        
        # 首先检查直接映射：LLM返回的意图是否在映射表中
        if llm_intent_lower in intent_mapping:
            return intent_mapping[llm_intent_lower]
        
        # 检查描述中的关键词：如果意图不在映射表中，检查描述中是否包含关键词
        description_lower = description.lower()
        for keyword, mapped_intent in intent_mapping.items():
            if keyword in description_lower:
                return mapped_intent
        
        # 如果都无法匹配，返回unknown
        return "unknown"
    
    def _extract_from_text(self, text: str, user_input: str) -> Dict[str, Any]:
        """
        从LLM的文本响应中提取意图
        
        当LLM没有返回标准JSON格式时，从文本中提取意图信息。
        通过关键词匹配的方式识别意图。
        
        参数:
            text: LLM返回的文本响应
            user_input: 原始用户输入
            
        返回:
            从文本中提取的意图分析结果
        """
        text_lower = text.lower()
        
        # 初始化意图和置信度
        intent = "unknown"
        confidence = 0.5
        
        # 检查文本中的关键词，判断意图类别
        # 注意：这里的匹配顺序会影响结果，更具体的匹配应该放在前面
        if any(word in text_lower for word in ["问候", "你好", "打招呼", "hello", "hi"]):
            intent = "greeting"
            confidence = 0.8
        elif any(word in text_lower for word in ["购买", "买", "购物", "下单"]):
            intent = "purchase"
            confidence = 0.8
        elif any(word in text_lower for word in ["询问", "咨询", "查询", "了解"]):
            intent = "inquiry"
            confidence = 0.7
        elif any(word in text_lower for word in ["投诉", "抱怨", "不满"]):
            intent = "complaint"
            confidence = 0.8
        elif any(word in text_lower for word in ["支持", "帮助", "客服", "解决"]):
            intent = "support"
            confidence = 0.8
        elif any(word in text_lower for word in ["物流", "快递", "送货"]):
            intent = "logistics"
            confidence = 0.9
        elif any(word in text_lower for word in ["名字", "姓名", "who", "what's your"]):
            intent = "name"
            confidence = 0.9
        elif any(word in text_lower for word in ["价格", "多少钱", "价钱", "how much"]):
            intent = "price"
            confidence = 0.9
        elif any(word in text_lower for word in ["笑话", "幽默", "搞笑"]):
            intent = "joke"
            confidence = 0.8
        elif any(word in text_lower for word in ["感谢", "谢谢", "thanks"]):
            intent = "thanks"
            confidence = 0.9
        
        # 提取实体信息
        entities = self._extract_entities(user_input)
        
        # 返回从文本提取的结果
        return {
            "success": True,
            "intent": intent,
            "confidence": confidence,
            "entities": entities,
            "description": f"从文本提取: {text[:100]}...",  # 只取前100字符
            "method": "llm_text",  # 标记为从文本提取的方法
            "is_clear": confidence > 0.6  # 置信度大于0.6认为意图明确
        }
    
    def _rule_fallback_analysis(self, user_input: str, llm_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        规则回退分析（当LLM不够好时使用）
        
        当LLM分析结果置信度不足时，使用规则系统进行验证或回退。
        可以结合LLM的结果和规则匹配，提高分析准确性。
        
        参数:
            user_input: 用户输入的文本
            llm_result: LLM分析的结果
            
        返回:
            规则回退分析结果
        """
        user_input_lower = user_input.lower()
        
        # 如果LLM结果可用但置信度低，我们可以结合规则
        if llm_result.get("success", False):
            llm_intent = llm_result.get("intent", "unknown")
            llm_confidence = llm_result.get("confidence", 0)
            
            # 检查规则是否支持该意图
            # 规则系统会检查用户输入中是否包含该意图的关键词
            rule_support = self._check_rule_support(user_input_lower, llm_intent)
            
            if rule_support["supported"]:
                # 规则支持，可以提高置信度
                # 置信度增加0.1，但不超过0.9
                return {
                    "success": True,
                    "intent": llm_intent,
                    "confidence": min(llm_confidence + 0.1, 0.9),
                    "entities": llm_result.get("entities", {}),
                    "description": f"LLM分析，规则验证: {rule_support['reason']}",
                    "method": "llm_rule_hybrid",  # 标记为混合方法
                    "is_clear": True
                }
        
        # 如果LLM完全失败或规则不支持，使用纯规则分析
        return self._pure_rule_analysis(user_input)
    
    def _check_rule_support(self, user_input: str, intent: str) -> Dict[str, Any]:
        """
        检查规则是否支持该意图
        
        检查用户输入中是否包含指定意图的关键词。
        用于验证LLM的分析结果或提供额外支持。
        
        参数:
            user_input: 用户输入（小写）
            intent: 要检查的意图
            
        返回:
            包含是否支持和原因的字典
        """
        # 检查基础意图关键词
        if intent in self.base_intents:
            keywords = self.base_intents[intent]
            # 查找匹配的关键词
            matched_keywords = [k for k in keywords if k in user_input]
            
            if matched_keywords:
                return {
                    "supported": True,
                    "reason": f"匹配关键词: {', '.join(matched_keywords[:3])}"
                }
        
        # 特殊规则检查：处理一些特殊情况
        special_rules = {
            "purchase": ["woxiangmaini", "wo yao mai", "buy", "purchase"],
            "name": ["what's your name", "who are you", "ni jiao shenme", "你的名字"],
            "price": ["duoshao qian", "how much", "price", "cost"]
        }
        
        # 检查特殊规则
        if intent in special_rules:
            for keyword in special_rules[intent]:
                if keyword in user_input:
                    return {
                        "supported": True,
                        "reason": f"匹配特殊规则: {keyword}"
                    }
        
        # 如果都不匹配，返回不支持
        return {"supported": False, "reason": "无规则支持"}
    
    def _pure_rule_analysis(self, user_input: str) -> Dict[str, Any]:
        """
        纯规则分析（最后的手段）
        
        当LLM完全不可用时，使用纯规则进行意图识别。
        包括多种规则：关键词匹配、拼音处理、英文处理等。
        
        参数:
            user_input: 用户输入的文本
            
        返回:
            纯规则分析结果
        """
        user_input_lower = user_input.lower()
        
        # 负面关键词映射：专门处理投诉和负面情绪
        # 包括拼音、英文和中文的负面词汇
        negative_keywords = {
            # 拼音负面词
            "nihenlan": "complaint",  # 你很烂
            "nihenchou": "complaint",  # 你很丑
            "nichou": "complaint",     # 你丑
            "nihentao": "complaint",   # 你很讨厌
            "henlan": "complaint",     # 很烂
            "buhuai": "complaint",     # 不好
            "zaogao": "complaint",     # 糟糕
            
            # 英文负面词
            "toxic": "complaint",
            "terrible": "complaint",
            "awful": "complaint",
            "horrible": "complaint",
            "bad": "complaint",
            "poor": "complaint",
            "worst": "complaint",
            "hate": "complaint",
            "dislike": "complaint",
            "stupid": "complaint",
            "idiot": "complaint",
            "dumb": "complaint",
            
            # 中文负面词扩展
            "烂": "complaint",
            "差": "complaint",
            "糟糕": "complaint",
            "讨厌": "complaint",
            "恶心": "complaint",
            "垃圾": "complaint",
        }
        
        # 首先检查负面关键词（高优先级）
        for keyword, intent in negative_keywords.items():
            if keyword in user_input_lower:
                return {
                    "success": True,
                    "intent": intent,
                    "confidence": 0.8,  # 负面关键词置信度较高
                    "entities": {"complaint_type": "负面评价"},
                    "description": f"匹配负面关键词: {keyword}",
                    "method": "negative_keyword_rule",
                    "is_clear": True
                }
        
        # 检查每个意图的基础关键词
        for intent, keywords in self.base_intents.items():
            matched_keywords = []
            
            # 检查关键词
            for keyword in keywords:
                if keyword in user_input_lower:
                    matched_keywords.append(keyword)
            
            if matched_keywords:
                # 置信度计算：基础0.3 + 每个匹配关键词0.15，最高0.8
                confidence = min(0.3 + (len(matched_keywords) * 0.15), 0.8)
                
                # 提取实体
                entities = self._extract_entities(user_input)
                
                return {
                    "success": True,
                    "intent": intent,
                    "confidence": confidence,
                    "entities": entities,
                    "description": f"规则匹配: {', '.join(matched_keywords[:3])}",
                    "method": "pure_rule",
                    "is_clear": len(matched_keywords) > 0
                }
        
        # 特殊规则：拼音处理（无空格拼音）
        pinyin_intents = {
            "woxiangmaini": "purchase",  # 我想买你
            "nijiaoshenme": "name",      # 你叫什么
            "duoshaoqian": "price",      # 多少钱
            "wodemingzi": "name",        # 我的名字
            "dacuotecuo": "complaint"    # 打错特错
        }
        
        # 移除空格后检查拼音匹配
        user_input_no_spaces = user_input_lower.replace(" ", "")
        for pinyin, intent in pinyin_intents.items():
            if pinyin in user_input_no_spaces:
                return {
                    "success": True,
                    "intent": intent,
                    "confidence": 0.7,
                    "entities": {},
                    "description": f"拼音匹配: {pinyin} -> {intent}",
                    "method": "pinyin_rule",
                    "is_clear": True
                }
        
        # 英文处理
        english_intents = {
            "what's your name": "name",
            "who are you": "name",
            "how much": "price",
            "buy": "purchase",
            "purchase": "purchase",
            "help": "support",
            "support": "support",
            "error": "support",
            "thanks": "thanks",
            "thank you": "thanks"
        }
        
        for english, intent in english_intents.items():
            if english in user_input_lower:
                return {
                    "success": True,
                    "intent": intent,
                    "confidence": 0.8,
                    "entities": {},
                    "description": f"英文匹配: {english} -> {intent}",
                    "method": "english_rule",
                    "is_clear": True
                }
        
        # 默认未知：所有规则都不匹配
        return {
            "success": True,
            "intent": "unknown",
            "confidence": 0.3,  # 未知意图置信度较低
            "entities": {},
            "description": "无法识别意图",
            "method": "fallback",
            "is_clear": False
        }
    
    def _extract_entities(self, user_input: str) -> Dict[str, str]:
        """提取实体"""
        entities = {}
        
        # 提取产品（支持拼音）
        if 'mai' in user_input.lower() or '买' in user_input:
            # 提取mai后面的产品名
            product_match = re.search(r'(?:mai|买)(.+?)(?:价格为|价格|$)', user_input)
            if product_match:
                product = product_match.group(1).replace('的', '').strip()
                if product:
                    entities["product"] = product
        
        # 如果没有提取到产品，尝试其他方法
        if "product" not in entities:
            product_patterns = [
                (r'一杯(.+?)[，。！？]', "杯"),
                (r'一个(.+?)[，。！？]', "个"),
                (r'一部(.+?)[，。！？]', "部"),
                (r'(.+?)多少钱', ""),
                (r'买(.+?)[，。！？]', ""),
                (r'购买(.+?)[，。！？]', ""),
                (r'来(.+?)[，。！？]', ""),
                (r'要(.+?)[，。！？]', ""),
            ]
            
            for pattern, unit in product_patterns:
                match = re.search(pattern, user_input)
                if match:
                    product = match.group(1).strip()
                    if product:
                        entities["product"] = product
                        if unit:
                            entities["unit"] = unit
                        break
        
        # 提取数量（支持中文数字）
        if '一杯' in user_input:
            entities["quantity"] = "一杯"
        elif '一个' in user_input:
            entities["quantity"] = "一个"
        elif '一部' in user_input:
            entities["quantity"] = "一部"
        else:
            # 尝试提取中文数字+量词，如"三杯"
            chinese_quantity_match = re.search(r'([一二三四五六七八九十两])\s*(杯|个|部)', user_input)
            if chinese_quantity_match:
                chinese_num = chinese_quantity_match.group(1)
                unit = chinese_quantity_match.group(2)
                entities["quantity"] = f"{chinese_num}{unit}"
            else:
                # 尝试提取纯数字
                num_match = re.search(r'(\d+)\s*(杯|个|部)', user_input)
                if num_match:
                    entities["quantity"] = f"{num_match.group(1)}{num_match.group(2)}"
                else:
                    # 提取单独的数字
                    num_only_match = re.search(r'(\d+|[一二三四五六七八九十两])', user_input)
                    if num_only_match:
                        entities["quantity"] = num_only_match.group(1)
        
        # 提取价格信息（支持$符号）
        price_patterns = [
            (r'价格为\s*(\d+(?:\.\d+)?)\s*[\$￥元]', "unit_price"),
            (r'价格\s*(\d+(?:\.\d+)?)\s*[\$￥元]', "unit_price"),
            (r'(\d+(?:\.\d+)?)\s*[\$￥元](?:/杯|/个|/部)?', "unit_price"),
            (r'单价\s*(\d+(?:\.\d+)?)', "unit_price"),
            (r'(\d+(?:\.\d+)?)\s*块(?:钱)?', "unit_price"),
            (r'\$(\d+(?:\.\d+)?)', "unit_price"),
            (r'USD\s*(\d+(?:\.\d+)?)', "unit_price"),
            (r'(\d+(?:\.\d+)?)\s*美元', "unit_price"),
        ]
        
        for pattern, key in price_patterns:
            match = re.search(pattern, user_input)
            if match:
                price_value = match.group(1)
                # 检查是否有货币符号
                if '$' in user_input or 'USD' in user_input.upper() or '美元' in user_input:
                    entities["currency"] = "USD"
                    entities["currency_symbol"] = "$"
                else:
                    entities["currency"] = "CNY"
                    entities["currency_symbol"] = "¥"
                entities[key] = price_value
                break
        
        # 提取折扣信息（支持"全价"）
        discount_patterns = [
            (r'打\s*([一二三四五六七八九十]|九[五]?)\s*折', "discount"),
            (r'([一二三四五六七八九十]|九[五]?)\s*折', "discount"),
            (r'(\d+(?:\.\d+)?)%\s*(?:off|折扣|优惠)', "discount"),
            (r'折扣\s*(\d+(?:\.\d+)?)%', "discount"),
            (r'(\d+(?:\.\d+)?)\s*折(?:扣)?', "discount"),
            (r'全价(?:购买)?', "discount"),  # 匹配"全价"或"全价购买"
            (r'不打折', "discount"),
            (r'无折扣', "discount"),
        ]
        
        for pattern, key in discount_patterns:
            match = re.search(pattern, user_input)
            if match:
                if '全价' in match.group() or '不打折' in match.group() or '无折扣' in match.group():
                    entities[key] = '全价'
                else:
                    entities[key] = match.group(1) + ("折" if "折" not in match.group(1) and "%" not in match.group(1) else "")
                break
        
        # 提取确认动作
        confirm_words = ["确认", "确定", "是的", "下单", "好的", "行", "可以", "同意"]
        if any(word in user_input for word in confirm_words):
            entities["action"] = "confirm"
        
        # 提取订单号
        order_match = re.search(r'(PUR|ORD)_[A-Z0-9_]+', user_input)
        if order_match:
            entities["order_id"] = order_match.group()
        
        return entities
    
    def _build_context_string(self, context: List[Dict] = None) -> str:
        """
        构建上下文字符串
        
        将对话历史转换为文本格式，供LLM理解上下文。
        只保留最近的对话记录，避免上下文过长。
        
        参数:
            context: 对话上下文，消息列表
            
        返回:
            格式化的上下文字符串
        """
        if not context or len(context) == 0:
            return ""
        
        context_str = "\n对话历史：\n"
        # 只取最近的3轮对话（6条消息，每轮2条）
        recent_context = context[-6:] if len(context) > 6 else context
        
        for msg in recent_context:
            # 确定角色：用户或客服
            role = "用户" if msg.get("role") == "user" else "客服"
            content = msg.get("content", "")
            context_str += f"{role}: {content}\n"
        
        return context_str
    
    def get_supported_intents(self) -> List[str]:
        """
        获取支持的意图列表
        
        返回所有支持的意图类别，用于外部调用者了解系统能力。
        
        返回:
            支持的意图类别列表
        """
        return list(self.base_intents.keys())

import jokes_provider
import re
import json
import ast
import operator
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
from datetime import datetime

class IntelligentDSLInterpreter:

    def __init__(self, scripts_dir: str = "dsl_scripts", api_key: str = None):

        self.scripts_dir = Path(scripts_dir)

        self.scripts_dir.mkdir(exist_ok=True)

        from models import get_api_client
        self.api_client = get_api_client(api_key)

        self.grammar = {
            "RULE": r"WHEN\s+(.+?)\s+THEN\s+(.+?)(?=\s+WHEN|\s+FALLBACK|$)",

            "FALLBACK": r'FALLBACK\s*"([\s\S]*?)"',
            "RESPOND":  r'RESPOND\s*"([\s\S]*?)"',

            "SET": r"SET\s+(\w+)\s*=\s*(.*)",
            "CALL": r"CALL\s+(\w+)\((.*?)\)",
            "PRIORITY": r"PRIORITY\s+(\d+)",
            "LABEL": r"#LABEL\s+(\w+)",
            "JMP":    r"JMP\s+([\w.]+)",
            "JMP_IF": r"JMP_IF\s*\((.+?)\)\s+TO\s+([\w.]+)",
            "INCLUDE": r"#INCLUDE\s+\"(.+?)\""
        }

        self.functions = {
            "get_time": self._func_get_time,
            "get_date": self._func_get_date,
            "extract_product": self._func_extract_product,
            "extract_price": self._func_extract_price,
            "calculate_discount": self._func_calculate_discount,
            "format_currency": self._func_format_currency,
            "generate_order_id": self._func_generate_order_id,
            "check_inventory": self._func_check_inventory,
            "analyze_sentiment": self._func_analyze_sentiment,
            "llm_enhance": self._func_llm_enhance,
            "explain_http_code": self._func_explain_http_code,
            "get_suggestion": self._func_get_suggestion,
            "calculate_total_price": self._func_calculate_total_price,
            "apply_discount": self._func_apply_discount,
            "parse_discount": self._func_parse_discount,
            "route_to_script": self._func_route_to_script,
            "get_suggested_products": self._func_get_suggested_products,
            "get_hot_products": self._func_get_hot_products,
            "check_pending_order": self._func_check_pending_order,
            "check_order_status": self._func_check_order_status,
            "get_pending_order": self._func_get_pending_order,
            "jump_to_label": self._func_jump_to_label,
            "call_subroutine": self._func_call_subroutine,
            "tell_joke": self._func_tell_joke,
            "return_from_subroutine": self._func_return_from_subroutine,
            "goto": self._func_jump_to_label,
        }

        self.rules_cache = {}

        self.variables = {}
        self.max_jump_depth = 10

        self.load_scripts()

    def _func_extract_price(self, context, text=None):

        if text is None:
            text = context.get("user_input", "")

        price_patterns = [
            r'(\d+(?:\.\d{1,2})?)\s*元',
            r'(\d+(?:\.\d{1,2})?)\s*块',
            r'(\d+(?:\.\d{1,2})?)\s*鍏冧汉姘戝竵',
            r'浜烘皯甯乗s*(\d+(?:\.\d{1,2})?)',
            r'浠锋牸\s*(\d+(?:\.\d{1,2})?)',
            r'(\d+(?:\.\d{1,2})?)\s*USD',
            r'(\d+(?:\.\d{1,2})?)\s*缇庡厓',
            r'\$(\d+(?:\.\d{1,2})?)',
            r'(\d+(?:\.\d{1,2})?)\s*\$',
        ]

        for pattern in price_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                price = float(match.group(1))

                currency = "CNY"
                currency_symbol = "楼"
                if '$' in match.group() or 'USD' in match.group().upper() or '缇庡厓' in match.group():
                    currency = "USD"
                    currency_symbol = "$"

                self.variables["currency"] = currency
                self.variables["currency_symbol"] = currency_symbol

                return ("extracted_price", price)

        return ("extracted_price", "")
    def _func_calculate_discount(self, context, original_price, discount_rate=None):

        try:

            original_str = str(original_price).replace(',', '').replace('￥', '')
            original = float(original_str)

            if discount_rate is None:
                discount_rate = context.get("discount_rate", 0.1)
            else:
                discount_rate_str = str(discount_rate).replace(',', '').replace('￥', '')
                discount_rate = float(discount_rate_str)

            discount_rate = max(0, min(1, discount_rate))

            discounted_price = original * (1 - discount_rate)

            discounted_price = round(discounted_price, 2)

            return ("discounted_price", discounted_price)
        except (ValueError, TypeError) as e:
            print(f"[DSL] 鎶樻墸璁＄畻澶辫触: {str(e)}")

            return ("discounted_price", original_price)

    def _func_generate_order_id(self, context, prefix="ORD"):

        import random
        import string

        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

        order_id = f"{prefix}_{timestamp}_{random_str}"

        return ("order_id", order_id)

    def _func_analyze_sentiment(self, context, text=None):

        if text is None:
            text = context.get("user_input", "")

        positive_words = [
            "好", "棒", "赞", "优秀", "满意", "喜欢", "高兴", "开心", "不错",
            "thanks", "thank you", "good", "great", "excellent", "perfect"
        ]

        negative_words = [
            "差", "坏", "烂", "糟糕", "失望", "生气", "愤怒", "讨厌", "不好",
            "bad", "terrible", "awful", "disappointed", "angry", "hate"
        ]

        text_lower = text.lower()

        positive_count = sum(1 for word in positive_words if word in text_lower)
        negative_count = sum(1 for word in negative_words if word in text_lower)

        if positive_count > negative_count:
            sentiment_score = 1.0
        elif negative_count > positive_count:
            sentiment_score = -1.0
        else:
            sentiment_score = 0.0

        if sentiment_score > 0:
            sentiment_label = "positive"
        elif sentiment_score < 0:
            sentiment_label = "negative"
        else:
            sentiment_label = "neutral"

        return ("sentiment", {
            "score": sentiment_score,
            "label": sentiment_label,
            "positive_words": positive_count,
            "negative_words": negative_count
        })

    def _parse_script(self, content: str):
        script_data = {"rules": [], "fallback": "", "priority": 0, "labels": {}}

        lines = content.splitlines()
        kept = []
        for line in lines:
            s = line.strip()
            if s.startswith("#") and (not s.startswith("#LABEL")) and (not s.startswith("#INCLUDE")):
                continue
            kept.append(line)
        content = "\n".join(kept)

        m = re.search(self.grammar["FALLBACK"], content)
        if m:
            script_data["fallback"] = m.group(1).strip()

        m = re.search(self.grammar["PRIORITY"], content)
        if m:
            script_data["priority"] = int(m.group(1))

        lines = content.splitlines()
        pending_label = None
        i = 0
        while i < len(lines):
            line = lines[i].strip()

            lm = re.match(self.grammar["LABEL"], line)
            if lm:
                pending_label = lm.group(1).strip()
                i += 1
                continue

            if line.startswith("WHEN ") and line.endswith(" THEN"):
                condition = line[len("WHEN "): -len(" THEN")].strip()

                i += 1
                action_lines = []
                while i < len(lines):
                    t = lines[i].strip()
                    if t.startswith("#LABEL") or t.startswith("WHEN ") or t.startswith("FALLBACK") or t.startswith("PRIORITY"):
                        break
                    action_lines.append(lines[i])
                    i += 1

                actions_block = "\n".join(action_lines).strip()

                rule = {
                    "condition": condition,
                    "actions": [],
                    "priority": script_data["priority"],
                    "index": len(script_data["rules"])
                }

                if pending_label:
                    rule["label"] = pending_label
                    script_data["labels"][pending_label] = rule["index"]
                    pending_label = None

                self._parse_actions_with_jump(actions_block, rule)

                script_data["rules"].append(rule)
                continue

            i += 1

        return script_data
    def _parse_actions(self, actions_block, rule):

        return self._parse_actions_with_jump(actions_block, rule)

    def _parse_actions_with_jump(self, actions_block: str, rule: dict):
        print(f"[DSL] 瑙ｆ瀽鍔ㄤ綔鍧楋紝闀垮害: {len(actions_block)}")
        if not actions_block.strip():
            print("[DSL] 璀﹀憡: 鍔ㄤ綔鍧椾负绌?")
            return

        lines = actions_block.splitlines()
        i = 0

        def strip_indent(s: str) -> str:
            return s.strip()

        def split_call_args(arg_text: str) -> List[str]:

            if not arg_text:
                return []

            parts: List[str] = []
            buffer_chars: List[str] = []
            quote_char: Optional[str] = None
            depth = 0

            for ch in arg_text:
                if quote_char:
                    buffer_chars.append(ch)
                    if ch == quote_char:
                        quote_char = None
                    continue

                if ch in ('"', "'"):
                    quote_char = ch
                    buffer_chars.append(ch)
                    continue

                if ch == "(":
                    depth += 1
                    buffer_chars.append(ch)
                    continue

                if ch == ")" and depth > 0:
                    depth -= 1
                    buffer_chars.append(ch)
                    continue

                if ch == "," and depth == 0:
                    item = "".join(buffer_chars).strip()
                    if item:
                        parts.append(item)
                    buffer_chars = []
                    continue

                buffer_chars.append(ch)

            tail = "".join(buffer_chars).strip()
            if tail:
                parts.append(tail)

            return parts
        while i < len(lines):
            raw = lines[i]
            line = raw.strip()

            if not line:
                i += 1
                continue

            if line.startswith("RESPOND"):

                start_pos = raw.find('"')
                if start_pos == -1:

                    i += 1
                    continue

                end_pos_same_line = raw.find('"', start_pos + 1)
                if end_pos_same_line != -1:
                    content = raw[start_pos + 1:end_pos_same_line].strip()
                    rule["actions"].append({"type": "respond", "content": content})
                    i += 1
                    continue

                buf = [raw[start_pos + 1:]]
                i += 1

                closed = False
                while i < len(lines):
                    if '"' in lines[i]:

                        end_pos = lines[i].rfind('"')
                        buf.append(lines[i][:end_pos])
                        closed = True
                        i += 1
                        break
                    else:
                        buf.append(lines[i])
                        i += 1

                content = "\n".join(buf).strip() if closed else "\n".join(buf).strip()
                rule["actions"].append({"type": "respond", "content": content})
                continue

            sm = re.match(r"^\s*SET\s+(\w+)\s*=\s*(.*)\s*$", raw)
            if sm:
                rule["actions"].append({
                    "type": "set",
                    "variable": sm.group(1).strip(),
                    "value": sm.group(2).strip()
                })
                i += 1
                continue

            cm = re.match(r"^\s*CALL\s+(\w+)\((.*?)\)\s*$", raw)
            if cm:
                func_name = cm.group(1).strip()
                func_args = cm.group(2)
                args = []
                if func_args.strip():
                    args = split_call_args(func_args)
                rule["actions"].append({"type": "call", "function": func_name, "args": args})
                i += 1
                continue

            jm = re.match(r"^\s*JMP_IF\s*\((.*?)\)\s+TO\s+([\w.]+)\s*$", raw)
            if jm:
                rule["actions"].append({
                    "type": "jmp_if",
                    "condition": jm.group(1).strip(),
                    "target": jm.group(2).strip()
                })
                i += 1
                continue

            jm2 = re.match(r"^\s*JMP\s+([\w.]+)\s*$", raw)
            if jm2:
                rule["actions"].append({"type": "jmp", "target": jm2.group(1).strip()})
                i += 1
                continue

            i += 1

        print(f"[DSL] parsed actions: {len(rule['actions'])}")
    def load_scripts(self):

        script_files = list(self.scripts_dir.glob("*.dsl"))

        if not script_files:
            print("[DSL] 娌℃湁鎵惧埌鑴氭湰锛屽垱寤烘櫤鑳借剼鏈?..")
            self._create_intelligent_scripts()
            script_files = list(self.scripts_dir.glob("*.dsl"))

        for script_file in script_files:
            script_name = script_file.stem
            try:
                with open(script_file, 'r', encoding='utf-8') as f:
                    content = f.read()

                rules = self._parse_script(content)
                self.rules_cache[script_name] = rules
                print(f"[DSL] 鍔犺浇鑴氭湰: {script_name} ({len(rules['rules'])} 鏉¤鍒?")

            except Exception as e:
                print(f"[DSL] 鍔犺浇鑴氭湰澶辫触 {script_file.name}: {str(e)}")

    def _resolve_jump_target(self, target: str, default_script: str) -> Tuple[str, str]:

        cleaned = str(target).strip()
        if "." not in cleaned:
            return default_script, cleaned

        parts = cleaned.split(".")
        if len(parts) == 2 and all(parts):
            return parts[0], parts[1]

        return default_script, cleaned

    def _is_self_jump(
        self,
        jump_script: str,
        jump_target: str,
        current_script: str,
        current_label: Optional[str],
    ) -> bool:
        return bool(current_label) and jump_script == current_script and jump_target == current_label

    def _safe_eval_arithmetic(self, expression: str, context: Dict[str, Any]) -> Optional[Any]:

        expr = (expression or "").strip()
        if not expr:
            return None

        allowed_bin_ops = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.Mod: operator.mod,
        }
        allowed_unary_ops = {
            ast.UAdd: operator.pos,
            ast.USub: operator.neg,
        }
        allowed_funcs = {
            "round": round,
            "abs": abs,
            "min": min,
            "max": max,
        }

        def _resolve_name(name: str):
            if name in self.variables:
                return self.variables[name]
            if name in context:
                return context[name]
            entities = context.get("entities", {})
            if isinstance(entities, dict) and name in entities:
                return entities[name]
            return None

        def _to_number(value: Any) -> Any:
            if isinstance(value, (int, float)):
                return value
            if isinstance(value, str):
                raw = value.strip()
                if raw.replace(".", "", 1).isdigit():
                    return float(raw) if "." in raw else int(raw)
            return value

        def _eval(node: ast.AST):
            if isinstance(node, ast.Expression):
                return _eval(node.body)

            if isinstance(node, ast.Constant):
                return node.value

            if isinstance(node, ast.Num):
                return node.n

            if isinstance(node, ast.Name):
                value = _resolve_name(node.id)
                if value is None:
                    raise ValueError(f"unknown symbol: {node.id}")
                return _to_number(value)

            if isinstance(node, ast.BinOp):
                op_type = type(node.op)
                if op_type not in allowed_bin_ops:
                    raise ValueError(f"operator not allowed: {op_type.__name__}")
                left = _to_number(_eval(node.left))
                right = _to_number(_eval(node.right))
                return allowed_bin_ops[op_type](left, right)

            if isinstance(node, ast.UnaryOp):
                op_type = type(node.op)
                if op_type not in allowed_unary_ops:
                    raise ValueError(f"operator not allowed: {op_type.__name__}")
                return allowed_unary_ops[op_type](_to_number(_eval(node.operand)))

            if isinstance(node, ast.Call):
                if not isinstance(node.func, ast.Name):
                    raise ValueError("only simple function calls are allowed")
                func_name = node.func.id
                if func_name not in allowed_funcs:
                    raise ValueError(f"function not allowed: {func_name}")
                args = [_to_number(_eval(arg)) for arg in node.args]
                return allowed_funcs[func_name](*args)

            raise ValueError(f"unsupported expression node: {type(node).__name__}")

        try:
            parsed = ast.parse(expr, mode="eval")
            return _eval(parsed)
        except Exception:
            return None

    def execute(self, intent_result: Dict[str, Any], conversation: List[Dict] = None) -> str:

        context = self._prepare_context(intent_result, conversation)

        self.jump_history = []

        return self._try_dsl_matching_with_jump(context)

    def _try_dsl_matching_with_jump(self, context: Dict[str, Any]) -> str:

        matched_rule, script_name = self._find_matching_rule_with_script(context)

        if not matched_rule:

            return self._get_fallback_response(context)

        jump_count = 0
        current_script = script_name
        current_rule = matched_rule

        while jump_count < self.max_jump_depth:

            response, jump_target, jump_script = self._execute_rule_with_jump(
                current_rule, context, current_script
            )

            if current_rule is not None:
                from_label = current_rule.get('label')
                if not from_label:

                    rule_index = current_rule.get('index', 0)
                    from_label = f"rule_{rule_index}"
            else:
                from_label = "unknown_rule"

            jump_record = {
                "from": f"{current_script}.{from_label}",
                "to": f"{jump_script}.{jump_target}" if jump_target else None
            }
            self.jump_history.append(jump_record)

            if not jump_target:
                if response:
                    return response
                else:

                    return self._get_script_fallback(current_script, context)

            current_script = jump_script

            target_rule = self._find_rule_by_label(current_script, jump_target)
            if not target_rule:
                print(f"[DSL] 璺宠浆鐩爣涓嶅瓨鍦? {current_script}.{jump_target}")
                return self._get_script_fallback(current_script, context)

            current_rule = target_rule
            jump_count += 1

            print(f"[DSL] 璺宠浆 #{jump_count}: {jump_record['from']} -> {jump_record['to']}")

        print(f"[DSL] 璀﹀憡: 璺宠浆娆℃暟瓒呰繃闄愬埗 ({self.max_jump_depth})")
        return "抱歉，处理流程过于复杂，请重新描述您的问题。"
    def _get_script_fallback(self, script_name, context):

        if script_name in self.rules_cache:
            script_data = self.rules_cache[script_name]
            fallback = script_data.get("fallback")
            if fallback:
                return self._replace_variables(fallback, context)

        return "抱歉，我没有理解您的问题。您能说得更具体一些吗？"
    def _try_llm_enhancement(self, context: Dict[str, Any], dsl_response: str, conversation: List[Dict] = None) -> Optional[str]:

        try:

            system_prompt = """你是一个智能客服助手。请根据用户问题和上下文，生成自然且有帮助的回复。
要求：
1. 语气专业、友好。
2. 问题不清楚时先澄清。
3. 在当前回复基础上优化表达。
4. 保持与对话历史一致。
5. 用户有负面情绪时要体现理解与安抚。"""

            user_prompt = f"鐢ㄦ埛鎰忓浘: {context.get('intent', 'unknown')}\n"
            user_prompt += f"鐢ㄦ埛杈撳叆: {context.get('user_input', '')}\n"

            if conversation:
                recent_conv = conversation[-4:] if len(conversation) > 4 else conversation
                user_prompt += "\n瀵硅瘽鍘嗗彶:\n"
                for msg in recent_conv:
                    role = "鐢ㄦ埛" if msg.get("role") == "user" else "瀹㈡湇"
                    user_prompt += f"{role}: {msg.get('content', '')}\n"

            user_prompt += f"\n褰撳墠鍥炲: {dsl_response}\n"
            user_prompt += "璇风敓鎴愪竴涓洿濂界殑鍥炲:"

            enhanced_response = self.api_client.simple_chat(user_prompt, system_prompt)

            enhanced_response = enhanced_response.strip()

            if enhanced_response and len(enhanced_response) > 5:
                return enhanced_response

        except Exception as e:
            print(f"[DSL] LLM澧炲己澶辫触: {str(e)}")

        return None

    def _intelligent_fallback(self, context: Dict[str, Any], conversation: List[Dict] = None) -> str:

        intent = context.get("intent", "unknown")

        fallback_responses = {
            "name": ["我是智能客服助手，很高兴为你服务。"],
            "price": ["请告诉我具体商品名称，我来帮你查价格。"],
            "purchase": ["我可以帮你下单，请提供商品、数量和单价。"],
            "inquiry": ["请补充更多细节，我会尽快帮你查询。"],
            "complaint": ["抱歉给你带来不便，请描述具体问题，我马上处理。"],
            "support": ["请提供报错信息或操作步骤，我来帮你定位问题。"],
            "logistics": ["请提供订单号或手机号，我帮你查询物流状态。"],
            "unknown": ["我还没完全理解你的问题，可以换种说法吗？"],
        }

        responses = fallback_responses.get(intent, fallback_responses["unknown"])

        if conversation and len(conversation) > 1:
            last_response = ""
            for msg in reversed(conversation):
                if msg.get("role") == "assistant":
                    last_response = msg.get("content", "")
                    break
            for resp in responses:
                if resp not in last_response:
                    return resp

        return responses[0]

    def _is_good_response(self, response: str, context: Dict[str, Any]) -> bool:

        if not response or len(response.strip()) < 3:
            return False

        intent = context.get("intent", "unknown")
        if intent != "unknown" and "我不太确定" in response and "请补充" not in response:
            return False

        return True

    def _prepare_context(self, intent_result, conversation):

        user_input = ""
        if conversation:
            for msg in reversed(conversation):
                if msg.get("role") == "user":
                    user_input = msg.get("content", "")
                    break

        context = {
            "intent": intent_result.get("intent", "unknown"),
            "confidence": intent_result.get("confidence", 0),
            "entities": intent_result.get("entities", {}),
            "user_input": user_input,
            "conversation": conversation if conversation else [],
            "variables": self.variables.copy()
        }

        for key, value in context["entities"].items():
            self.variables[key] = value

        return context

    def _find_matching_rule_with_script(self, context):

        all_matches = []
        current_intent = context.get("intent", "unknown")

        for script_name, script_data in self.rules_cache.items():
            for rule in script_data["rules"]:
                condition = rule.get("condition", "")
                has_intent_clause = "intent" in condition
                has_input_clause = any(token in condition for token in ["user_input", "entities.", "conversation"])

                if current_intent != "unknown" and (not has_intent_clause) and (not has_input_clause):
                    continue

                if self._evaluate_condition(condition, context):
                    priority = rule.get("priority", 0)
                    if not has_intent_clause:
                        priority -= 20
                    all_matches.append({
                        "rule": rule,
                        "priority": priority,
                        "script_name": script_name
                    })

        if all_matches:
            all_matches.sort(key=lambda x: x["priority"], reverse=True)
            best_match = all_matches[0]
            return best_match["rule"], best_match["script_name"]

        return None, None
    def _evaluate_expression(self, expr, context):

        if expr is None:
            return ""

        expr = str(expr).strip()

        if not expr:
            return ""

        if (expr.startswith('"') and expr.endswith('"')) or \
        (expr.startswith("'") and expr.endswith("'")):
            return expr[1:-1]

        if expr.replace('.', '', 1).isdigit():
            return float(expr) if '.' in expr else int(expr)

        if expr.upper() == "TRUE":
            return True
        if expr.upper() == "FALSE":
            return False

        if expr.startswith("entities."):
            key = expr[9:]
            return context.get("entities", {}).get(key, "")

        if expr in self.variables:
            return self.variables[expr]

        if expr in context:
            return context[expr]

        if '.' in expr:
            parts = expr.split('.')
            base_var = parts[0]
            nested_key = parts[1]

            if base_var in self.variables:
                base_value = self.variables[base_var]
                if isinstance(base_value, dict) and nested_key in base_value:
                    return base_value[nested_key]

            if base_var in context:
                base_value = context[base_var]
                if isinstance(base_value, dict) and nested_key in base_value:
                    return base_value[nested_key]
                if nested_key == "length" and hasattr(base_value, "__len__"):
                    return len(base_value)

        arithmetic_value = self._safe_eval_arithmetic(expr, context)
        if arithmetic_value is not None:
            return arithmetic_value

        return expr
    def _find_rule_by_label(self, script_name, label):

        if script_name not in self.rules_cache:
            return None

        script_data = self.rules_cache[script_name]
        if label not in script_data["labels"]:

            for included_script in script_data.get("included_scripts", []):
                full_label = f"{included_script}_{label}"
                if full_label in script_data["labels"]:
                    label = full_label
                    break

        if label in script_data["labels"]:
            rule_index = script_data["labels"][label]
            if rule_index < len(script_data["rules"]):
                return script_data["rules"][rule_index]

        return None

    def _func_tell_joke(self, context, kind="general"):

        try:
            if not kind:
                kind = "general"
            joke = jokes_provider.get_random_joke(str(kind))
        except Exception:
            joke = "给你来个冷笑话：你知道 404 吗？它说快乐未找到。"
        return ("joke", joke)
    def _execute_rule_with_jump(self, rule, context, script_name):

        response = ""
        jump_target = None
        jump_script = script_name

        current_label = rule.get('label')

        for action_index, action in enumerate(rule.get("actions", [])):
            if action.get("type") == "set":
                var_name = action.get("variable")
                var_value_expr = action.get("value", "")
                var_value = self._evaluate_expression(var_value_expr, context)

                if var_name == "quantity":
                    var_value = self._convert_quantity(var_value)

                self.variables[var_name] = var_value

            elif action.get("type") == "call":
                func_name = action.get("function")
                args = action.get("args", [])

                if func_name in self.functions:
                    try:
                        processed_args = []
                        for arg in args:
                            arg_value = self._evaluate_expression(arg, context)
                            processed_args.append(arg_value)

                        result = self.functions[func_name](context, *processed_args)

                        if isinstance(result, tuple) and len(result) == 2:
                            key, value = result
                            self.variables[key] = value
                            if key == "jump_target":
                                jump_target = str(value).strip()
                            elif key == "jump_script":
                                jump_script = str(value).strip() or script_name

                        elif isinstance(result, list):

                                if isinstance(item, tuple) and len(item) == 2:
                                    key, value = item
                                    self.variables[key] = value
                                    if key == "jump_target":
                                        jump_target = str(value).strip()
                                    elif key == "jump_script":
                                        jump_script = str(value).strip() or script_name

                        if jump_target:
                            jump_script, jump_target = self._resolve_jump_target(
                                jump_target if "." in jump_target else f"{jump_script}.{jump_target}",
                                script_name,
                            )
                            if self._is_self_jump(jump_script, jump_target, script_name, current_label):
                                print(f"[DSL] 璀﹀憡: 闃绘璺宠浆鍒拌嚜韬? {script_name}.{current_label}")
                                jump_target = None
                                jump_script = script_name
                            else:
                                print(f"[DSL] 鍑芥暟瑙﹀彂璺宠浆鍒? {jump_script}.{jump_target}")
                                break
                    except Exception as e:
                        print(f"[DSL] 鍑芥暟璋冪敤澶辫触 {func_name}: {str(e)}")

            elif action.get("type") == "jmp_if":

                condition = action.get("condition")
                target = action.get("target")

                if not target or not isinstance(target, str):
                    print(f"[DSL] 璺宠浆鐩爣鏃犳晥: {target}")
                    continue

                try:
                    condition_result = self._evaluate_condition(condition, context)

                    if condition_result:
                        jump_script, jump_target = self._resolve_jump_target(target, script_name)

                        if self._is_self_jump(jump_script, jump_target, script_name, current_label):
                            print(f"[DSL] 璀﹀憡: 闃绘璺宠浆鍒拌嚜韬? {script_name}.{current_label}")
                            jump_target = None
                            jump_script = script_name
                        else:
                            print(f"[DSL] 鏉′欢璺宠浆鍒? {jump_script}.{jump_target}")
                            break
                except Exception as e:
                    print(f"[DSL] 鏉′欢璺宠浆璇勪及澶辫触: {condition}, 閿欒: {str(e)}")

            elif action.get("type") == "jmp":

                target = action.get("target")

                if not target or not isinstance(target, str):
                    print(f"[DSL] 璺宠浆鐩爣鏃犳晥: {target}")
                    continue

                jump_script, jump_target = self._resolve_jump_target(target, script_name)

                if self._is_self_jump(jump_script, jump_target, script_name, current_label):
                    print(f"[DSL] 璀﹀憡: 闃绘璺宠浆鍒拌嚜韬? {script_name}.{current_label}")
                    jump_target = None
                    jump_script = script_name
                else:
                    print(f"[DSL] 璺宠浆鍒? {jump_script}.{jump_target}")
                    break

        if not jump_target:
            for action in rule.get("actions", []):
                if action.get("type") == "respond":
                    response = action.get("content", "")
                    response = self._replace_variables(response, context)
                    break

        if jump_target == "":
            jump_target = None

        return response, jump_target, jump_script
    def _get_fallback_response(self, context):

        for script_name, script_data in self.rules_cache.items():
            fallback = script_data.get("fallback")
            if fallback:

                return self._replace_variables(fallback, context)

        intent = context.get("intent", "unknown")
        if intent == "unknown":
            return "抱歉，我没有理解您的问题。您能说得更具体一些吗？"
        else:
            return "好的，我明白了。请问您还有其他问题吗？"

    def validate_and_fix_rules(self):

        for script_name, script_data in self.rules_cache.items():
            for rule in script_data["rules"]:

                if "priority" not in rule:
                    rule["priority"] = 0

                if "actions" not in rule:
                    rule["actions"] = []

                if "condition" in rule:
                    rule["condition"] = rule["condition"].strip()

        print("[DSL] 瑙勫垯楠岃瘉瀹屾垚")

    def _evaluate_condition(self, condition, context):

        try:
            condition = condition.strip()

            condition = re.sub(r'\s+', ' ', condition)

            if '(' in condition and ')' in condition:

                while '(' in condition and ')' in condition:
                    start = condition.rfind('(')
                    end = condition.find(')', start)
                    if start < end:
                        sub_condition = condition[start+1:end]
                        sub_result = self._evaluate_condition(sub_condition, context)
                        condition = condition[:start] + str(sub_result).upper() + condition[end+1:]

            if ' AND ' in condition.upper():
                sub_conditions = re.split(r'\s+AND\s+', condition, flags=re.IGNORECASE)
                return all(self._evaluate_simple_condition(sub.strip(), context) for sub in sub_conditions)

            if ' OR ' in condition.upper():
                sub_conditions = re.split(r'\s+OR\s+', condition, flags=re.IGNORECASE)
                return any(self._evaluate_simple_condition(sub.strip(), context) for sub in sub_conditions)

            return self._evaluate_simple_condition(condition, context)

        except Exception as e:
            print(f"[DSL] 鏉′欢璇勪及澶辫触: {condition}, 閿欒: {str(e)}")
            return False

    def _evaluate_simple_condition(self, condition, context):

        try:
            condition = condition.strip()

            if ' CONTAINS ' in condition.upper():
                parts = re.split(r'\s+CONTAINS\s+', condition, flags=re.IGNORECASE)
                if len(parts) == 2:
                    left = parts[0].strip()
                    right = parts[1].strip()

                    left_val = self._get_value(left, context)
                    if left_val is None:
                        left_val = ""

                    if (right.startswith('"') and right.endswith('"')) or \
                    (right.startswith("'") and right.endswith("'")):
                        right_val = right[1:-1]
                    else:
                        right_val = self._get_value(right, context)

                    if right_val is None:
                        right_val = ""

                    if right_val == "":
                        return False

                    result = str(right_val) in str(left_val)

                    return result

            if ' LIKE ' in condition.upper():
                parts = re.split(r'\s+LIKE\s+', condition, flags=re.IGNORECASE)
                if len(parts) == 2:
                    left = parts[0].strip()
                    right = parts[1].strip().strip('"\'')
                    if '*' in right:
                        right = right.replace('*', '.*')
                    left_val = self._get_value(left, context)
                    if left_val is None:
                        left_val = ""
                    result = bool(re.match(right, str(left_val), re.IGNORECASE))

                    return result

            compare_ops = [
                (">=", operator.ge),
                ("<=", operator.le),
                (">", operator.gt),
                ("<", operator.lt),
            ]
            for op_symbol, op_func in compare_ops:
                if op_symbol in condition:
                    left, right = condition.split(op_symbol, 1)
                    left_val = self._get_value(left.strip(), context)
                    right_val = self._get_value(right.strip(), context)

                    try:
                        left_num = float(left_val)
                        right_num = float(right_val)
                        return op_func(left_num, right_num)
                    except Exception:

                        return op_func(str(left_val), str(right_val))

            if '==' in condition:
                left, right = condition.split('==', 1)
                left_val = self._get_value(left.strip(), context)
                right_val = self._get_value(right.strip(), context)

                if left_val is None:
                    left_val = ""
                if right_val is None:
                    right_val = ""

                result = str(left_val).strip() == str(right_val).strip()

                return result

            if '!=' in condition:
                left, right = condition.split('!=', 1)
                left_val = self._get_value(left.strip(), context)
                right_val = self._get_value(right.strip(), context)

                if left_val is None:
                    left_val = ""
                if right_val is None:
                    right_val = ""

                result = str(left_val).strip() != str(right_val).strip()

                return result

            if ' IN ' in condition.upper():
                parts = re.split(r'\s+IN\s+', condition, flags=re.IGNORECASE)
                if len(parts) == 2:
                    left = parts[0].strip().strip('"\'')
                    right = parts[1].strip()
                    right_val = self._get_value(right, context)
                    if right_val is None:
                        right_val = ""
                    result = left in str(right_val)

                    return result

            value = self._get_value(condition, context)
            if value is None:
                value = ""
            result = bool(value) and str(value).lower() not in ["false", "0", "no", "否", ""]

            return result

        except Exception as e:
            print(f"[DSL] 鏉′欢璇勪及閿欒: {condition}, 閿欒: {str(e)}")
            return False

    def _get_value(self, expression, context):

        expression = expression.strip()

        if expression == '':
            return ''

        if (expression.startswith('"') and expression.endswith('"')) or \
        (expression.startswith("'") and expression.endswith("'")):
            return expression[1:-1]

        if expression.upper() == "TRUE":
            return True
        if expression.upper() == "FALSE":
            return False

        if expression.replace('.', '', 1).isdigit():
            return float(expression) if '.' in expression else int(expression)

        if any(op in expression for op in ['+', '-', '*', '/', '(', ')']):
            result = self._safe_eval_arithmetic(expression, context)
            if result is not None:
                return result

        if expression in self.variables:
            return self.variables[expression]
        if expression in context:
            return context[expression]

        if expression.startswith("entities."):
            key = expression[9:]
            return context.get("entities", {}).get(key, "")

        if '.' in expression:
            parts = expression.split('.')
            base_var = parts[0]
            prop = parts[1]

            base_value = None
            if base_var in self.variables:
                base_value = self.variables[base_var]
            elif base_var in context:
                base_value = context[base_var]

            if isinstance(base_value, dict) and prop in base_value:
                return base_value[prop]
            if prop == "length" and hasattr(base_value, "__len__"):
                return len(base_value)

        return ""

    def _extract_variable_value(self, var_name, context):

        var_name = var_name.strip()

        if var_name in self.variables:
            return self.variables[var_name]

        if var_name in context:
            return context[var_name]

        if var_name.startswith("entities."):
            key = var_name[9:]
            return context.get("entities", {}).get(key, "")

        if '.' in var_name:
            parts = var_name.split('.')
            base_var = parts[0]
            nested_key = parts[1]

            base_value = None
            if base_var in self.variables:
                base_value = self.variables[base_var]
            elif base_var in context:
                base_value = context[base_var]

            if isinstance(base_value, dict) and nested_key in base_value:
                return base_value[nested_key]

        return ""

    def _replace_variables(self, text, context):

        if not text:
            return text

        result = text

        if "current_time" in result:
            time_result = self._func_get_time(context)
            if isinstance(time_result, tuple) and len(time_result) == 2:
                key, value = time_result
                result = result.replace("current_time", str(value))

        conditional_pattern = r'\{([^}]+?)\s*\?\s*([^:]+?)\s*:\s*([^}]*?)\}'

        def replace_conditional(match):
            condition = match.group(1).strip()
            true_value = match.group(2).strip()
            false_value = match.group(3).strip()

            try:
                condition_result = self._evaluate_simple_condition(condition, context)
                selected = true_value if condition_result else false_value
                evaluated = self._evaluate_expression(selected, context)
                return str(evaluated) if evaluated is not None else ""
            except Exception as e:
                print(f"[DSL] 鏉′欢琛ㄨ揪寮忚瘎浼板け璐? {condition}, 閿欒: {str(e)}")
                return match.group(0)

        result = re.sub(conditional_pattern, replace_conditional, result)

        variable_pattern = r'\{([^}]+)\}'

        def replace_simple_variable(match):
            var_name = match.group(1).strip()

            func_match = re.fullmatch(r'([a-zA-Z_]\w*)\((.*)\)', var_name)
            if func_match and func_match.group(1) in self.functions:
                func_name = func_match.group(1)
                raw_args = func_match.group(2).strip()
                call_args: List[Any] = []
                if raw_args:
                    parts = [p.strip() for p in re.split(r',(?![^()]*\))', raw_args) if p.strip()]
                    call_args = [self._evaluate_expression(p, context) for p in parts]
                try:
                    call_result = self.functions[func_name](context, *call_args)
                    if isinstance(call_result, tuple) and len(call_result) == 2:
                        key, value = call_result
                        self.variables[key] = value
                        return str(value)
                    if isinstance(call_result, list):
                        last_value = ""
                        for item in call_result:
                            if isinstance(item, tuple) and len(item) == 2:
                                key, value = item
                                self.variables[key] = value
                                last_value = value
                        return str(last_value)
                    return str(call_result) if call_result is not None else ""
                except Exception as e:
                    print(f"[DSL] 妯℃澘鍑芥暟璋冪敤澶辫触: {func_name}, 閿欒: {str(e)}")
                    return ""

            if any(op in var_name for op in ["+", "-", "*", "/", "(", ")"]):
                result_value = self._safe_eval_arithmetic(var_name, context)
                if result_value is not None:
                    return str(result_value)

            value = self._evaluate_expression(var_name, context)
            return str(value) if value is not None else ""

        max_iterations = 5
        for i in range(max_iterations):
            new_result = re.sub(variable_pattern, replace_simple_variable, result)
            if new_result == result:
                break
            result = new_result

        return result

    def _create_intelligent_scripts(self):

        scripts = {
            "greeting": """# 闂€欒剼鏈?
WHEN intent == "greeting" THEN
RESPOND "鎮ㄥソ锛佹垜鏄櫤鑳藉鏈嶅姪鎵嬶紝寰堥珮鍏翠负鎮ㄦ湇鍔°€傛湁浠€涔堝彲浠ュ府鎮ㄧ殑鍚楋紵"

FALLBACK "鎮ㄥソ锛佹杩庝娇鐢ㄦ垜浠殑鏈嶅姟銆?
""",
            "name": """# 濮撳悕璇㈤棶鑴氭湰
WHEN intent == "name" THEN
CALL llm_enhance("name_response")
RESPOND "{llm_enhanced_response}"

FALLBACK "鎴戞槸鏅鸿兘瀹㈡湇鍔╂墜锛屾偍鍙互鍙垜灏忔櫤銆傛湁浠€涔堥渶瑕佸府鍔╃殑鍚楋紵"
""",
            "price": """# 浠锋牸璇㈤棶鑴氭湰
WHEN intent == "price" AND entities.product THEN
SET product = entities.product
CALL check_inventory(product)
RESPOND "鎮ㄦ兂浜嗚В{product}鐨勪环鏍兼槸鍚楋紵鐩墠{inventory_status}锛屼环鏍奸渶瑕佹牴鎹叿浣撳瀷鍙风‘瀹氥€傛偍瀵瑰摢涓瀷鍙锋劅鍏磋叮锛?

WHEN intent == "price" THEN
RESPOND "鎮ㄦ兂闂摢涓骇鍝佺殑浠锋牸鍛紵璇峰憡璇夋垜鍏蜂綋鍚嶇О锛屾垜濂戒负鎮ㄦ煡璇€?

FALLBACK "浠锋牸淇℃伅鍥犱骇鍝佽€屽紓锛岃鍛婅瘔鎴戝叿浣撴兂浜嗚В浠€涔堜骇鍝侊紵"
""",
            "purchase": """# 璐拱鑴氭湰
WHEN intent == "purchase" AND entities.product THEN
SET product = entities.product
CALL check_inventory(product)
CALL format_currency("1999")
RESPOND "鎮ㄦ兂璐拱{product}鏄悧锛熺洰鍓峽inventory_status}銆傜被浼间骇鍝佽捣鍞环涓簕formatted_amount}锛屾偍闇€瑕佷粈涔堥厤缃憿锛?

WHEN intent == "purchase" THEN
RESPOND "鎮ㄦ兂璐拱浠€涔堝晢鍝佸憿锛熻鍛婅瘔鎴戝叿浣撳悕绉板拰鎮ㄧ殑闇€姹傘€?

FALLBACK "寰堥珮鍏翠负鎮ㄦ彁渚涜喘鐗╁府鍔╋紒璇峰憡璇夋垜鎮ㄦ兂涔颁粈涔堬紵"
""",
            "general": """# 閫氱敤鑴氭湰
WHEN intent == "unknown" AND user_input.length < 5 THEN
RESPOND "鎮ㄧ殑杈撳叆鏈夌偣绠€鐭紝鎴戜笉澶‘瀹氭偍鐨勬剰鎬濄€傝璇︾粏璇存槑鎮ㄧ殑闂銆?

WHEN intent == "thanks" THEN
RESPOND "涓嶅姘旓紒寰堥珮鍏磋兘甯姪鎮ㄣ€傚鏋滆繕鏈夊叾浠栭棶棰橈紝闅忔椂鍛婅瘔鎴戙€?

WHEN intent == "joke" THEN
CALL get_time()
RESPOND "鐜板湪鏃堕棿{current_time}銆傝鎴戞兂鎯?..涓轰粈涔堢數鑴戞案杩滀笉浼氭劅鍐掞紵鍥犱负瀹冩湁Windows锛堢獥鎴凤級浣嗕粠涓嶆墦寮€锛?

FALLBACK "鎴戣繕鍦ㄥ涔犱腑锛屾湁浜涢棶棰樺彲鑳藉洖绛斿緱涓嶅濂姐€傛偍鍙互鎹釜鏂瑰紡鎻愰棶锛屾垨鑰呰仈绯讳汉宸ュ鏈嶃€?
"""
        }

        for name, content in scripts.items():
            file_path = self.scripts_dir / f"{name}.dsl"
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"[DSL] 鍒涘缓鏅鸿兘鑴氭湰: {name}.dsl")

    def _convert_quantity(self, quantity_str):

        if quantity_str is None:
            return 1

        if isinstance(quantity_str, int):
            return max(1, quantity_str)

        if isinstance(quantity_str, float):
            return max(1, int(quantity_str))

        text = str(quantity_str).strip()
        if not text:
            return 1

        text = re.sub(r"[个件只台部张杯瓶份盒]", "", text)

        if text.isdigit():
            return max(1, int(text))

        cn_map = {
            "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
            "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
            "十": 10,
        }

        if text in cn_map:
            return cn_map[text]

        if text.startswith("十") and len(text) == 2 and text[1] in cn_map:
            return 10 + cn_map[text[1]]

        if text.endswith("十") and len(text) == 2 and text[0] in cn_map:
            return cn_map[text[0]] * 10

        if len(text) == 3 and text[1] == "十" and text[0] in cn_map and text[2] in cn_map:
            return cn_map[text[0]] * 10 + cn_map[text[2]]

        return 1
    def _func_llm_enhance(self, context, response_type, conversation=None):

        user_input = context.get("user_input", "")
        intent = context.get("intent", "unknown")

        if not getattr(self, "api_client", None):
            return ("llm_enhanced_response", "抱歉，我目前无法调用模型服务，请描述得更具体一些。")

        try:
            system_prompt = "你是一个智能客服助手，请生成简洁、友好、准确的中文回复。"
            user_prompt = f"意图: {intent}\n用户输入: {user_input}\n请给出更自然的回复。"

            if conversation:
                recent = conversation[-4:] if len(conversation) > 4 else conversation
                history = "\n".join(
                    f"{'用户' if m.get('role') == 'user' else '助手'}: {m.get('content', '')}" for m in recent
                )
                user_prompt = f"{history}\n{user_prompt}"

            response = self.api_client.simple_chat(user_prompt, system_prompt)
            response = (response or "").strip()
            if response:
                return ("llm_enhanced_response", response)
        except Exception as e:
            print(f"[DSL] LLM enhancement failed: {str(e)}")

        return ("llm_enhanced_response", "抱歉，我暂时无法优化这条回复，请告诉我更多细节。")

    def _func_get_time(self, context, *args):

        return ("current_time", datetime.now().strftime("%H:%M:%S"))

    def _func_extract_product(self, context, text=None):

        if text is None:
            text = context.get("user_input", "")

        products = ["手机", "电脑", "咖啡", "茶", "衣服", "鞋子", "耳机", "手表"]
        for product in products:
            if product in str(text):
                return ("detected_product", product)

        return ("detected_product", "未知产品")

    def _func_check_inventory(self, context, product):

        inventory = {
            "手机": "有货，库存充足",
            "电脑": "有货，库存紧张",
            "咖啡": "有货，库存充足",
            "茶": "有货，库存充足",
            "耳机": "有货，库存充足",
            "手表": "有货，库存充足",
        }

        product_text = str(product)
        for key, value in inventory.items():
            if key in product_text or product_text in key:
                return ("inventory_status", value)

        return ("inventory_status", "商品信息未知，请联系人工客服确认")

    def _func_format_currency(self, context, amount):

        try:
            num = float(amount)
            formatted = f"¥{num:,.2f}"
            self.variables["formatted_total_price"] = formatted
            self.variables["formatted_discounted_price"] = formatted
            return ("formatted_amount", formatted)
        except Exception:
            return ("formatted_amount", amount)

    def _func_get_date(self, context, *args):

        return ("current_date", datetime.now().strftime("%Y-%m-%d"))

    def _func_explain_http_code(self, context, error_code):

        code = str(error_code)
        mapping = {
            "200": ("请求成功", "无需额外处理"),
            "400": ("请求参数错误", "检查请求参数和格式"),
            "401": ("未授权", "检查登录状态或认证信息"),
            "403": ("无访问权限", "检查账号权限"),
            "404": ("资源不存在", "检查 URL 或资源标识"),
            "500": ("服务内部错误", "稍后重试或联系技术支持"),
            "503": ("服务不可用", "服务维护中，请稍后重试"),
            "504": ("网关超时", "检查网络链路和超时配置"),
            "800": ("业务自定义错误", "请参考业务文档或联系支持"),
        }
        explanation, suggestion = mapping.get(code, (f"未知状态码 {code}", "请检查文档或联系技术支持"))
        return ("explanation", f"{explanation}\n建议：{suggestion}")

    def get_suggestion(self, error_code):

        suggestion_map = {
            "200": "正常，无需处理",
            "403": "检查访问权限",
            "404": "检查 URL 或资源标识",
            "500": "稍后重试或联系技术支持",
            "503": "服务维护中，请稍后重试",
            "800": "参考业务文档或联系支持",
            "504": "检查网络链路与超时配置",
        }
        return suggestion_map.get(str(error_code), "请检查网络连接或联系技术支持")

    def _func_get_suggestion(self, context, error_code):

        return ("suggestion", self.get_suggestion(error_code))

    def _func_route_to_script(self, context, target_script):

        return ("target_script", target_script)
    def _func_calculate_total_price(self, context, unit_price=None, quantity=None):

        try:
            if unit_price is None:
                unit_price = self.variables.get("extracted_price", context.get("entities", {}).get("unit_price", 0))
            if isinstance(unit_price, str):
                m = re.search(r"(\d+(?:\.\d+)?)", unit_price)
                unit_price = float(m.group(1)) if m else 0.0
            unit_price = float(unit_price)

            if quantity is None:
                quantity = self.variables.get("quantity", context.get("entities", {}).get("quantity", 1))
            quantity = self._convert_quantity(quantity)

            total_price = round(unit_price * quantity, 2)
            self.variables["total_price"] = total_price
            return ("total_price", total_price)
        except Exception as e:
            print(f"[DSL] calculate_total_price failed: {str(e)}")
            return ("total_price", 0)

    def _func_apply_discount(self, context, original_price=None, discount_rate=None):

        try:
            if original_price is None:
                original_price = self.variables.get("total_price", 0)
            original_price = float(original_price)

            if discount_rate is None:
                discount_str = context.get("entities", {}).get("discount", "")
                discount_rate = self._func_parse_discount(context, discount_str)[1] if discount_str else 0
            discount_rate = max(0.0, min(1.0, float(discount_rate)))

            discounted_price = round(original_price * (1 - discount_rate), 2)
            self.variables["discount_rate"] = discount_rate
            return ("discounted_price", discounted_price)
        except Exception as e:
            print(f"[DSL] apply_discount failed: {str(e)}")
            return ("discounted_price", original_price if original_price is not None else 0)

    def _func_parse_discount(self, context, discount_str):

        text = str(discount_str or "").strip()
        if not text:
            return ("parsed_discount", 0.0)

        if text in ["全价", "不打折", "无折扣", "原价"]:
            return ("parsed_discount", 0.0)

        m = re.search(r"(\d+(?:\.\d+)?)\s*折", text)
        if m:
            n = float(m.group(1))
            if n <= 10:
                return ("parsed_discount", max(0.0, min(1.0, (10 - n) / 10)))

        m = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
        if m:
            return ("parsed_discount", max(0.0, min(1.0, float(m.group(1)) / 100)))

        cn_map = {
            "九五折": 0.05, "九折": 0.10, "八折": 0.20, "七折": 0.30,
            "六折": 0.40, "五折": 0.50, "四折": 0.60, "三折": 0.70,
            "二折": 0.80, "一折": 0.90,
        }
        for k, v in cn_map.items():
            if k in text:
                return ("parsed_discount", v)

        return ("parsed_discount", 0.0)

    def _extract_price_from_text(self, text):

        match = re.search(r"(\d+(?:\.\d+)?)", str(text))
        if match:
            return float(match.group(1))
        return 0
    def _func_get_suggested_products(self, context, product=None):

        if product is None:
            product = context.get("entities", {}).get("product", "")

        suggestions_map = {
            "手机": "耳机、充电宝、手机壳、钢化膜",
            "电脑": "鼠标、键盘、电脑包、散热器",
            "咖啡": "糖包、奶精、咖啡杯、搅拌棒",
            "茶": "茶杯、茶壶、茶包、茶具",
            "耳机": "耳机包、耳套、蓝牙适配器",
            "手表": "表带、充电器、保护膜",
        }

        return ("suggested_products", suggestions_map.get(str(product), ""))

    def _func_get_hot_products(self, context):

        return ("hot_products", "手机、电脑、咖啡、耳机、手表、平板、智能音箱")

    def _func_check_pending_order(self, context):

        product = self.variables.get("product", "未知产品")
        quantity = self.variables.get("quantity", 1)
        order_id = self.variables.get("order_id", "")
        total_price = self.variables.get("total_price", "")
        discounted_price = self.variables.get("discounted_price", "")

        if not order_id:
            order_id = self._func_generate_order_id(context, "PUR")[1]
            self.variables["order_id"] = order_id

        return ("pending_order_info", {
            "product": product,
            "quantity": quantity,
            "order_id": order_id,
            "total_price": total_price,
            "discounted_price": discounted_price,
        })
    def _func_jump_to_label(self, context, label, script_name=None):

        if script_name is None:

            script_name = context.get("current_script", "main")

        return [("jump_target", label), ("jump_script", script_name)]

    def _func_call_subroutine(self, context, subroutine_name, *args):

        for i, arg in enumerate(args):
            self.variables[f"arg_{i}"] = arg

        return [("jump_target", "start"), ("jump_script", subroutine_name)]

    def _func_return_from_subroutine(self, context, return_value=None):

        if return_value is not None:
            self.variables["return_value"] = return_value

        if self.jump_history:
            last_jump = self.jump_history[-1]

            return [("jump_target", "return_point"), ("jump_script", "main")]

        return [("jump_target", "main"), ("jump_script", "main")]
    def _func_check_order_status(self, context):

        order_id = context.get("entities", {}).get("order_id", self.variables.get("order_id", "PUR_000000"))
        self.variables["order_id"] = order_id

        import random
        statuses = ["待支付", "已确认", "备货中", "已发货", "配送中", "已签收"]
        return ("order_status", random.choice(statuses))

    def _func_get_pending_order(self, context):

        return self._func_check_pending_order(context)

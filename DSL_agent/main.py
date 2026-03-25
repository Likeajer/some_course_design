#!/usr/bin/env python3
"""
智能客服机器人主程序 - 智能融合版
"""
import os
import sys
from colorama import init, Fore, Style

init(autoreset=True)

# 导入智能模块
try:
    from hybrid_intent_analyzer import HybridIntentAnalyzer
    from intelligent_dsl_interpreter import IntelligentDSLInterpreter
    from history import ConversationHistory
    
    class SmartInputHandler:
        def get_input(self, prompt="[您] "):
            try:
                return input(prompt).strip()
            except (EOFError, KeyboardInterrupt):
                return "quit"

except ImportError as e:
    print(Fore.RED + f"导入模块失败: {e}")
    sys.exit(1)

class IntelligentChatbot:
    """智能客服机器人"""
    
    def __init__(self):
        print(Fore.CYAN + "="*60)
        print(Fore.CYAN + "智能客服机器人 v3.0")
        print(Fore.CYAN + "融合LLM智能与DSL规则引擎")
        print(Fore.CYAN + "="*60)
        
        # API密钥（优先读取环境变量，避免将密钥写入代码仓库）
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            print(Fore.YELLOW + "[系统] 未检测到 DEEPSEEK_API_KEY，当前以规则模式运行（LLM增强不可用）。")
        
        # 初始化智能模块
        print(Fore.BLUE + "[系统] 初始化智能模块...")
        self.user_input = SmartInputHandler()
        self.intent_analyzer = HybridIntentAnalyzer(api_key)
        self.dsl_interpreter = IntelligentDSLInterpreter(api_key=api_key)
        self.history = ConversationHistory()
        
        print(Fore.GREEN + "✓ 系统初始化完成")
       # print(Fore.YELLOW + f"  支持意图: {', '.join(self.intent_analyzer.get_supported_intents())}")
    
    def run(self):
        """运行主循环"""
        print(Fore.CYAN + "\n" + "="*60)
        print(Fore.CYAN + "智能客服已就绪")
        print(Fore.CYAN + "特点:")
        print(Fore.CYAN + "  • 智能理解模糊、拼音、错别字输入")
        print(Fore.CYAN + "  • 结合LLM的灵活性和规则的确定性")
        print(Fore.CYAN + "  • 上下文感知的对话")
        print(Fore.CYAN + "="*60)
        
        conversation_count = 0
        
        while True:
            try:
                # 获取输入
                user_message = self.user_input.get_input()
                conversation_count += 1
                
                # 检查退出
                if user_message.lower() in ['quit', 'exit', '退出', 'bye', '再见', 'q']:
                    print(Fore.YELLOW + "\n再见！感谢使用智能客服。")
                    break
                
                # 特殊命令
                if self._handle_special_commands(user_message):
                    continue
                
                # 添加到历史
                self.history.add_message("user", user_message)
                
                # 智能意图分析
                print(Fore.BLUE + f"\n[系统] 第{conversation_count}轮对话 - 智能分析中...")
                intent_result = self.intent_analyzer.analyze_intent(
                    user_message,
                    self.history.get_conversation()
                )
                
                # 显示分析结果
                self._display_analysis(intent_result)
                
                # 智能DSL执行
                print(Fore.BLUE + "[系统] 智能生成回复...")
                bot_response = self.dsl_interpreter.execute(
                    intent_result,
                    self.history.get_conversation()
                )
                
                # 添加到历史并显示
                self.history.add_message("assistant", bot_response)
                print(Fore.GREEN + f"\n[机器人] {bot_response}")
                print(Fore.CYAN + "-"*60)
                
            except KeyboardInterrupt:
                print(Fore.YELLOW + "\n\n对话已结束。")
                break
            except Exception as e:
                print(Fore.RED + f"\n[系统错误] {str(e)}")
                print(Fore.YELLOW + "[机器人] 抱歉，系统出了点问题。请重新提问。")
    
    def _handle_special_commands(self, message: str) -> bool:
        """处理特殊命令"""
        if message.lower() == 'clear':
            self.history.clear()
            print(Fore.YELLOW + "✓ 对话历史已清空")
            return True
        elif message.lower() == 'help':
            self._show_help()
            return True
        elif message.lower() == 'test':
            self._run_test_cases()
            return True
        return False
    
    def _display_analysis(self, intent_result: dict):
        """显示意图分析结果"""
        intent = intent_result.get("intent", "unknown")
        confidence = intent_result.get("confidence", 0)
        method = intent_result.get("method", "unknown")
        description = intent_result.get("description", "")
        
        # 颜色编码
        if confidence >= 0.8:
            conf_color = Fore.GREEN
        elif confidence >= 0.6:
            conf_color = Fore.YELLOW
        else:
            conf_color = Fore.RED
        
        print(Fore.MAGENTA + f"[意图分析]")
        print(f"  识别结果: {Fore.CYAN}{intent}{Fore.RESET}")
        print(f"  置信度: {conf_color}{confidence:.2%}{Fore.RESET}")
        print(f"  分析方法: {Fore.BLUE}{method}{Fore.RESET}")
        
        if description:
            print(f"  分析说明: {Fore.WHITE}{description}{Fore.RESET}")
        
        # 显示实体
        entities = intent_result.get("entities", {})
        if entities:
            print(f"  提取实体: {Fore.CYAN}{entities}{Fore.RESET}")
    
    def _show_help(self):
        """显示帮助"""
        print(Fore.CYAN + "\n" + "="*60)
        print(Fore.CYAN + "智能客服帮助")
        print(Fore.CYAN + "="*60)
        print(Fore.YELLOW + "您可以:")
        print("  • 正常对话: '你好'、'咖啡多少钱'、'我要买手机'")
        print("  • 拼音输入: 'woxiangmaini'、'nijiaoshenme'")
        print("  • 英文输入: 'what's your name'、'how much'")
        print("  • 模糊表达: '大错特错'、'狗屎'、'？？？'")
        print(Fore.YELLOW + "\n系统将:")
        print("  • 智能理解模糊输入")
        print("  • 结合上下文理解")
        print("  • 提供个性化回复")
        print(Fore.CYAN + "="*60 + "\n")
    
    def _run_test_cases(self):
        """运行测试用例"""
        test_cases = [
            "woxiangmaini",
            "what's your name?",
            "你的名字是社么？",
            "狗屎",
            "买一杯爵士乐酒吧",
            "大错特错",
            "咖啡多少钱？",
            "系统报错了fatal error 404",
            "讲个笑话",
            "谢谢"
        ]
        
        print(Fore.CYAN + "\n" + "="*60)
        print(Fore.CYAN + "运行智能测试...")
        print(Fore.CYAN + "="*60)
        
        for test_input in test_cases:
            print(f"\n测试输入: {Fore.YELLOW}{test_input}")
            
            # 分析意图
            intent_result = self.intent_analyzer.analyze_intent(test_input)
            print(f"识别意图: {Fore.CYAN}{intent_result['intent']} {Fore.RESET}({intent_result['confidence']:.2%})")
            
            # 生成回复
            response = self.dsl_interpreter.execute(intent_result, [])
            print(f"生成回复: {Fore.GREEN}{response}")
        
        print(Fore.CYAN + "="*60)
        print("测试完成！")
        print(Fore.CYAN + "="*60)

def main():
    """主函数"""
    try:
        chatbot = IntelligentChatbot()
        chatbot.run()
    except Exception as e:
        print(Fore.RED + f"系统启动失败: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()

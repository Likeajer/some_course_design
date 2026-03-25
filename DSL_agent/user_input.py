"""
用户输入处理模块 - 跨平台兼容版本
"""
import sys
import os
from typing import List, Optional

class UserInputHandler:
    def __init__(self, enable_history: bool = True):
        """
        初始化用户输入处理器
        
        Args:
            enable_history: 是否启用输入历史记录
        """
        self.input_history = []
        self.history_index = -1
        self.enable_history = enable_history
        
        # 尝试加载适合平台的命令行历史支持
        self.readline_available = False
        
        if enable_history:
            self._init_readline()
    
    def _init_readline(self):
        """初始化命令行历史支持"""
        try:
            # Windows 使用 pyreadline3
            if sys.platform == "win32":
                try:
                    import pyreadline3 as readline
                    self.readline_available = True
                    print("[系统] 使用 pyreadline3 支持命令行历史")
                except ImportError:
                    print("[提示] 安装 pyreadline3 以获得更好的命令行体验: pip install pyreadline3")
                    self.readline_available = False
            
            # Linux/Mac 使用 readline
            else:
                try:
                    import readline
                    self.readline_available = True
                except ImportError:
                    self.readline_available = False
            
            if self.readline_available:
                # 设置历史文件路径
                history_file = os.path.expanduser("~/.dsl_chatbot_history")
                try:
                    readline.read_history_file(history_file)
                except FileNotFoundError:
                    pass
                
                # 设置自动补全
                readline.set_history_length(100)
                
                # 简单的自动补全函数
                def complete(text, state):
                    options = [i for i in self.input_history if i.startswith(text)]
                    if state < len(options):
                        return options[state]
                    return None
                
                readline.set_completer(complete)
                readline.parse_and_bind("tab: complete")
                
        except Exception as e:
            print(f"[警告] 命令行历史初始化失败: {e}")
            self.readline_available = False
    
    def get_input(self, prompt: str = "[您] ") -> str:
        """
        获取用户输入（跨平台兼容版本）
        
        Args:
            prompt: 输入提示符
            
        Returns:
            用户输入的字符串
        """
        try:
            # 显示提示并获取输入
            user_input = input(prompt).strip()
            
            # 如果输入为空，提示重新输入
            while not user_input:
                print("[系统] 请输入内容")
                user_input = input(prompt).strip()
            
            # 保存到历史
            if self.enable_history and user_input:
                self.input_history.append(user_input)
                self.history_index = len(self.input_history)
                
                # 如果 readline 可用，保存历史到文件
                if self.readline_available:
                    try:
                        import readline
                        history_file = os.path.expanduser("~/.dsl_chatbot_history")
                        readline.write_history_file(history_file)
                    except:
                        pass
            
            return user_input
            
        except EOFError:
            return "quit"
        except KeyboardInterrupt:
            raise
        except Exception as e:
            print(f"[错误] 获取输入时出错: {e}")
            # 尝试备用方式
            try:
                user_input = input(prompt).strip()
                return user_input if user_input else "quit"
            except:
                return "quit"
    
    def get_last_inputs(self, n: int = 5) -> List[str]:
        """
        获取最近n条输入历史
        
        Args:
            n: 要获取的历史记录数量
            
        Returns:
            历史记录列表
        """
        if n <= 0:
            return []
        return self.input_history[-n:] if self.input_history else []
    
    def clear_history(self):
        """清空输入历史"""
        self.input_history.clear()
        self.history_index = -1
        
        # 如果 readline 可用，清空其历史
        if self.readline_available:
            try:
                import readline
                readline.clear_history()
            except:
                pass
    
    def get_history_count(self) -> int:
        """获取历史记录数量"""
        return len(self.input_history)
    
    def save_history(self, filepath: Optional[str] = None):
        """
        保存历史记录到文件
        
        Args:
            filepath: 文件路径，如果为 None 则使用默认路径
        """
        if not self.input_history:
            return
        
        if filepath is None:
            filepath = "chatbot_history.txt"
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                for i, input_text in enumerate(self.input_history, 1):
                    f.write(f"{i:3d}. {input_text}\n")
            print(f"[历史] 已保存 {len(self.input_history)} 条记录到 {filepath}")
        except Exception as e:
            print(f"[历史] 保存失败: {e}")


# 全局输入处理器实例
_global_input_handler = None

def get_input_handler(enable_history: bool = True) -> UserInputHandler:
    """获取全局输入处理器实例"""
    global _global_input_handler
    if _global_input_handler is None:
        _global_input_handler = UserInputHandler(enable_history)
    return _global_input_handler
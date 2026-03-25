"""
对话历史管理模块
"""
import json
import datetime
from typing import List, Dict, Any
from pathlib import Path

class ConversationHistory:
    """对话历史管理器"""
    
    def __init__(self, max_history: int = 20, save_path: str = "conversation_history"):
        """
        初始化对话历史管理器
        
        Args:
            max_history: 最大历史记录条数
            save_path: 历史记录保存路径
        """
        self.max_history = max_history
        self.save_path = Path(save_path)
        self.conversation = []
        self.session_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 确保保存目录存在
        self.save_path.mkdir(exist_ok=True)
        
        # 加载历史对话（如果存在）
        self._load_previous_session()
    
    def add_message(self, role: str, content: str, metadata: Dict = None):
        """
        添加消息到对话历史
        
        Args:
            role: 角色 ('user' 或 'assistant')
            content: 消息内容
            metadata: 附加元数据
        """
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.datetime.now().isoformat(),
            "metadata": metadata or {}
        }
        
        self.conversation.append(message)
        
        # 限制历史记录长度
        if len(self.conversation) > self.max_history:
            self.conversation = self.conversation[-self.max_history:]
        
        # 定期保存
        if len(self.conversation) % 5 == 0:
            self.save_session()
    
    def get_conversation(self, limit: int = None) -> List[Dict]:
        """
        获取对话历史
        
        Args:
            limit: 限制返回的条数
            
        Returns:
            对话历史列表
        """
        if limit and limit > 0:
            return self.conversation[-limit:]
        return self.conversation.copy()
    
    def get_recent_context(self, n: int = 3) -> List[Dict]:
        """
        获取最近的对话上下文
        
        Args:
            n: 最近n条消息
            
        Returns:
            最近的对话上下文
        """
        return self.get_conversation(n)
    
    def clear(self):
        """清空当前对话历史"""
        # 先保存当前会话
        self.save_session()
        # 然后清空
        self.conversation = []
        # 生成新的session id
        self.session_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    
    def save_session(self, filename: str = None):
        """保存当前会话到文件"""
        if not filename:
            filename = f"session_{self.session_id}.json"
        
        filepath = self.save_path / filename
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump({
                    "session_id": self.session_id,
                    "start_time": self._get_session_start_time(),
                    "messages": self.conversation,
                    "total_messages": len(self.conversation)
                }, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[历史记录] 保存失败: {str(e)}")
    
    def _load_previous_session(self):
        """加载上一次的会话（如果存在）"""
        try:
            # 查找最新的会话文件
            json_files = list(self.save_path.glob("session_*.json"))
            if not json_files:
                return
            
            # 按修改时间排序
            latest_file = max(json_files, key=lambda p: p.stat().st_mtime)
            
            with open(latest_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
                # 可以在这里添加逻辑来恢复对话
                # 例如：self.conversation = data.get("messages", [])
                print(f"[历史记录] 找到之前的会话: {latest_file.name}")
                
        except Exception as e:
            print(f"[历史记录] 加载历史会话失败: {str(e)}")
    
    def _get_session_start_time(self) -> str:
        """获取会话开始时间"""
        if self.conversation:
            return self.conversation[0].get("timestamp", "")
        return datetime.datetime.now().isoformat()
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取对话统计信息"""
        user_messages = [msg for msg in self.conversation if msg["role"] == "user"]
        assistant_messages = [msg for msg in self.conversation if msg["role"] == "assistant"]
        
        return {
            "total_messages": len(self.conversation),
            "user_messages": len(user_messages),
            "assistant_messages": len(assistant_messages),
            "session_duration": self._calculate_session_duration(),
            "session_id": self.session_id
        }
    
    def _calculate_session_duration(self) -> str:
        """计算会话持续时间"""
        if len(self.conversation) < 2:
            return "0分钟"
        
        start_time_str = self.conversation[0].get("timestamp")
        end_time_str = self.conversation[-1].get("timestamp")
        
        try:
            start_time = datetime.datetime.fromisoformat(start_time_str)
            end_time = datetime.datetime.fromisoformat(end_time_str)
            
            duration = end_time - start_time
            minutes = duration.total_seconds() / 60
            
            if minutes < 1:
                return f"{int(duration.total_seconds())}秒"
            elif minutes < 60:
                return f"{int(minutes)}分钟"
            else:
                hours = minutes / 60
                return f"{hours:.1f}小时"
                
        except (ValueError, TypeError):
            return "未知"
    
    def export_to_text(self) -> str:
        """将对话导出为文本格式"""
        lines = []
        lines.append(f"会话ID: {self.session_id}")
        lines.append(f"开始时间: {self._get_session_start_time()}")
        lines.append(f"消息总数: {len(self.conversation)}")
        lines.append("="*50)
        
        for i, msg in enumerate(self.conversation, 1):
            role = "用户" if msg["role"] == "user" else "机器人"
            timestamp = msg.get("timestamp", "")
            content = msg.get("content", "")
            
            lines.append(f"{i}. [{timestamp}] {role}: {content}")
        
        return "\n".join(lines)
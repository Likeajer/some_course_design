"""
DeepSeek LLM API调用模块
"""
import os
import requests
from typing import Dict, Any

class DeepSeekAPI:
    """DeepSeek API客户端"""
    
    BASE_URL = "https://api.deepseek.com/v1/chat/completions"
    ENV_API_KEY = "DEEPSEEK_API_KEY"
    ENV_MODEL = "DEEPSEEK_MODEL"
    DEFAULT_MODEL = "deepseek-chat"
    
    def __init__(self, api_key: str = None):
        """
        初始化DeepSeek API客户端
        
        Args:
            api_key: DeepSeek API密钥
        """
        self.api_key = api_key or os.getenv(self.ENV_API_KEY)
        self.enabled = bool(self.api_key)
        self.headers = {
            "Content-Type": "application/json"
        }
        if self.enabled:
            self.headers["Authorization"] = f"Bearer {self.api_key}"
        self.model = os.getenv(self.ENV_MODEL, self.DEFAULT_MODEL)
    
    def call_api(self, 
                 messages: list, 
                 temperature: float = 0.7,
                 max_tokens: int = 1000) -> Dict[str, Any]:
        """
        调用DeepSeek API
        
        Args:
            messages: 消息列表
            temperature: 温度参数
            max_tokens: 最大token数
            
        Returns:
            API响应字典
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False
        }

        if not self.enabled:
            return {
                "success": False,
                "error": f"未配置 {self.ENV_API_KEY}，跳过LLM调用",
                "content": None
            }
        
        try:
            response = requests.post(
                self.BASE_URL,
                headers=self.headers,
                json=payload,
                timeout=30  # 30秒超时
            )
            
            response.raise_for_status()
            result = response.json()
            
            return {
                "success": True,
                "content": result["choices"][0]["message"]["content"],
                "usage": result.get("usage", {}),
                "full_response": result
            }
            
        except requests.exceptions.RequestException as e:
            return {
                "success": False,
                "error": f"API请求失败: {str(e)}",
                "content": None
            }
        except (KeyError, IndexError) as e:
            return {
                "success": False,
                "error": f"API响应解析失败: {str(e)}",
                "content": None
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"未知错误: {str(e)}",
                "content": None
            }
    
    def simple_chat(self, prompt: str, system_prompt: str = None) -> str:
        """
        简化的聊天接口
        
        Args:
            prompt: 用户提示
            system_prompt: 系统提示
            
        Returns:
            模型回复
        """
        messages = []
        
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        messages.append({"role": "user", "content": prompt})
        
        result = self.call_api(messages)
        
        if result["success"]:
            return result["content"]
        else:
            raise Exception(f"API调用失败: {result.get('error', '未知错误')}")


# 全局API客户端实例
_global_api_client = None

def get_api_client(api_key: str = None) -> DeepSeekAPI:
    """获取全局API客户端实例"""
    global _global_api_client
    if _global_api_client is None:
        _global_api_client = DeepSeekAPI(api_key)
    return _global_api_client

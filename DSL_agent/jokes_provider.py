from __future__ import annotations

import random
from typing import Dict, List


JOKES: Dict[str, List[str]] = {
    "general": [
        "有一天我问 AI：你会做饭吗？它说：会啊，我最擅长‘烩’答。",
        "我朋友说我太内向了，我回答：嗯。然后我们就结束了对话。",
        "我去健身房问教练：能练出马甲线吗？教练说：能，但你得先把外套脱了。",
    ],
    "programmer": [
        "为什么程序员总把万圣节和圣诞节搞混？因为 Oct 31 == Dec 25！",
        "程序员的世界里，1+1 可能等于 10（在二进制里）。",
        "我向老板解释 bug：这不是 bug，这是未写完的 feature。",
    ],
    "uplifting": [
        "别难过啦，至少你不是 404——你是被找到的快乐。",
        "你今天的心情就像 Wi‑Fi：可能不满格，但一直在线。",
    ],
}


def get_random_joke(kind: str = "general") -> str:
    pool = JOKES.get(kind) or JOKES["general"]
    return random.choice(pool)

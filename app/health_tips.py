'''健康小提示：从数据库读取，每小时轮换一句。

轮换策略：以「当前小时」为单位计算索引，保证同一小时内无论读取多少次
都返回同一条小提示，跨小时自动轮换到下一条。索引不依赖文件持久化，
避免重复读取导致高频轮换的问题。
'''

import datetime
import random
from . import storage
_EPOCH = datetime.datetime(2026, 1, 1, 0, 0, 0)

def _current_hour_index() -> int:
    '''返回从基准时间到当前整点的小时数。'''

    now = datetime.datetime.now()
    current_hour = now.replace(minute=0, second=0, microsecond=0)
    delta = current_hour - _EPOCH
    return int(delta.total_seconds() // 3600)

def get_current_tip() -> str:
    '''返回当前小时应展示的健康小提示（同小时内保持不变，跨小时轮换）。'''

    tips = storage.list_tips()
    if not tips:
        return '暂无健康小提示，请在「健康小提示」页添加。'
    idx = _current_hour_index() % len(tips)
    return tips[idx]['text']

def random_tip() -> str:
    tips = storage.list_tips()
    if not tips:
        return '暂无健康小提示。'
    return random.choice(tips)['text']

def tip_count() -> int:
    return len(storage.list_tips())


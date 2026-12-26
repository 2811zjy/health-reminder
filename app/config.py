"""全局配置与常量定义。"""

import os
import sys

APP_NAME = '久坐健康提醒'
APP_VERSION = '0.4.4'
APP_ID = 'health-reminder'

if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATA_DIR = os.path.join(os.path.expanduser('~'), '.health_reminder')
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, 'health_reminder.db')

DEFAULT_SETTINGS = {
    'remind_retry_min': 5,
    'tip_rotate_hours': 1,
    'sound_enabled': True,
    'start_at_login': False,
    'popup_duration_sec': 3,
    'reminder_schedule_enabled': False,
    'reminder_start_min': 570,
    'reminder_end_min': 1290,
    'pause_auto_resume_min': 60,
}

DEFAULT_REMINDERS = [
    {'key': 'water', 'label': '喝水', 'interval_min': 45, 'builtin': True},
    {'key': 'lookfar', 'label': '看远处', 'interval_min': 60, 'builtin': True},
    {'key': 'stand', 'label': '起身活动', 'interval_min': 90, 'builtin': True},
]

DEFAULT_TIPS = [
    '成年人每天应摄入 300–500 克蔬菜、200–350 克水果。',
    '每天盐摄入量建议不超过 5 克，相当于一个啤酒瓶盖的量。',
    '深色蔬菜（菠菜、西兰花、胡萝卜）营养价值更高，每天应占蔬菜一半。',
    '每天饮水 1500–1700 毫升，少量多次，不要等口渴再喝。',
    '早餐应包含优质蛋白（鸡蛋、牛奶），约占全天热量的 25%–30%。',
    '少吃精制糖，添加糖每天不超过 25 克（约 6 茶匙）。',
    '每周吃鱼 2 次以上，深海鱼富含对心脑有益的 Omega-3。',
    '全谷物（燕麦、糙米）应占主食的 1/3 以上。',
    '成年人每周至少进行 150 分钟中等强度有氧运动。',
    '每周应有 2 天以上做抗阻力量训练，锻炼大肌群。',
    '久坐 1 小时应起身活动 3–5 分钟，能显著降低代谢风险。',
    '每天步行 6000–8000 步，是久坐人群最易坚持的运动量。',
    '运动前热身 5 分钟、运动后拉伸，可有效减少损伤。',
    '保持正确坐姿：腰背挺直，双脚平放，屏幕与视线平齐。',
    '显示器顶端应与视线齐平，距离约一臂长（50–70 厘米）。',
    '鼠标键盘应让手臂自然下垂，肘关节呈 90 度左右。',
    '每坐 30–40 分钟，起身活动一下颈肩腰，预防劳损。',
    '腰部可垫靠枕支撑，避免长时间弓背前倾。',
    '每用眼 20 分钟，远眺 20 英尺（约 6 米）外 20 秒——「20-20-20」法则。',
    '屏幕亮度应与环境光协调，避免过亮或反光刺眼。',
    '多眨眼，长时间盯屏会减少眨眼导致眼睛干涩。',
    '使用人工泪液缓解眼干，但要避免长期依赖含防腐剂的产品。',
    '成年人每晚应睡 7–9 小时，睡眠不足会损害认知与免疫。',
    '尽量在 23 点前入睡，规律作息比补觉更有效。',
    '睡前 1 小时减少看手机屏幕，蓝光会抑制褪黑素分泌。',
    '卧室保持黑暗、安静、凉爽，更利于深度睡眠。',
    '午睡 20–30 分钟为宜，过长容易进入深睡导致昏沉。',
    '每天给自己几分钟放空，短暂休息能显著恢复专注力。',
    '压力大时试试「4-7-8 呼吸法」：吸气 4 秒、屏息 7 秒、呼气 8 秒。',
    '工作间隙做 1–2 分钟深呼吸，可降低皮质醇、缓解紧张。',
    '避免久坐焦虑，起来喝口水、看看窗外，给大脑一次重置。',
    '咖啡因每天不超过 400 毫克（约 2–3 杯咖啡）。',
    '坐着时双脚不要交叉久放，影响血液循环。',
    '保持体重指数（BMI）在 18.5–24 之间更健康。',
    '每年做一次体检，久坐人群尤其关注血压、血糖、颈椎。',
]
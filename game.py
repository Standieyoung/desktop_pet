"""
桌面宠物游戏 - Desktop Pet (Steam Mac版原型)
功能: 蛋孵化 → 喂养成长 → AI对话 → 时装系统
"""

import pygame
import sys
import math
import time
import json
import os
import random
import threading

# ─── 常量 ───────────────────────────────────────────
WINDOW_W, WINDOW_H = 480, 640
FPS = 60
SAVE_FILE = os.path.join(os.path.dirname(__file__), "save.json")

# 颜色
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
BG_COLOR = (30, 30, 45)
PANEL_COLOR = (45, 45, 65)
ACCENT = (120, 200, 255)
ACCENT2 = (255, 180, 100)
GREEN = (100, 220, 130)
RED = (255, 100, 100)
GRAY = (120, 120, 140)
DARK_GRAY = (60, 60, 80)
GOLD = (255, 215, 0)

# 成长阶段
STAGE_EGG = 0
STAGE_BABY = 1
STAGE_ADULT = 2
STAGE_NAMES = ["蛋", "幼年体", "成年体"]

# 成年体外观选择
ADULT_FORMS = {
    "cat": {"name": "猫咪", "color": (255, 180, 100), "desc": "温柔的小猫"},
    "dragon": {"name": "小龙", "color": (100, 200, 255), "desc": "酷酷的飞龙"},
    "slime": {"name": "史莱姆", "color": (100, 255, 150), "desc": "软萌的果冻"},
}

# 时装
COSTUMES = {
    "none": {"name": "无", "color": None},
    "hat": {"name": "帽子", "color": GOLD},
    "bow": {"name": "蝴蝶结", "color": (255, 100, 150)},
    "glasses": {"name": "墨镜", "color": (40, 40, 40)},
    "crown": {"name": "皇冠", "color": GOLD},
    "scarf": {"name": "围巾", "color": (200, 80, 80)},
}

# 食物 (名字, 饱食度, 心情, 颜色)
FOODS = {
    "bread": ("面包", 15, 5, (210, 180, 120)),
    "apple": ("苹果", 10, 10, (220, 60, 60)),
    "cake": ("蛋糕", 20, 15, (255, 200, 220)),
    "fish": ("小鱼", 25, 10, (100, 180, 255)),
    "star_candy": ("星星糖", 5, 25, GOLD),
}

# AI 生成的特殊饲料
AI_FOODS = {
    "rainbow_fruit": ("彩虹果", 30, 30, (200, 100, 255)),
    "dream_cookie": ("梦境饼干", 20, 35, (150, 200, 255)),
    "sunshine_jam": ("阳光果酱", 25, 25, (255, 220, 100)),
}


# ─── 宠物数据 ─────────────────────────────────────────
class PetData:
    def __init__(self):
        self.stage = STAGE_EGG
        self.exp = 0  # 经验值, 用于孵化和成长
        self.hunger = 80  # 饱食度 0-100
        self.mood = 80  # 心情 0-100
        self.adult_form = None  # 成年体选择
        self.costume = "none"
        self.inventory = {"bread": 5, "apple": 3}  # 初始背包
        self.ai_inventory = {}  # AI饲料背包
        self.chat_history = []
        self.last_tick = time.time()
        self.name = "小蛋"
        self.hatch_clicks = 0  # 孵化点击次数
        self.total_feeds = 0

    def save(self):
        data = {
            "stage": self.stage, "exp": self.exp,
            "hunger": self.hunger, "mood": self.mood,
            "adult_form": self.adult_form, "costume": self.costume,
            "inventory": self.inventory, "ai_inventory": self.ai_inventory,
            "last_tick": time.time(), "name": self.name,
            "hatch_clicks": self.hatch_clicks, "total_feeds": self.total_feeds,
        }
        with open(SAVE_FILE, "w") as f:
            json.dump(data, f, ensure_ascii=False)

    def load(self):
        if not os.path.exists(SAVE_FILE):
            return
        with open(SAVE_FILE) as f:
            data = json.load(f)
        for k, v in data.items():
            if hasattr(self, k):
                setattr(self, k, v)
        # 离线惩罚: 每分钟掉1点
        elapsed = (time.time() - self.last_tick) / 60
        self.hunger = max(0, self.hunger - elapsed * 0.5)
        self.mood = max(0, self.mood - elapsed * 0.3)

    def tick(self, dt):
        """每帧更新状态"""
        if self.stage == STAGE_EGG:
            return
        # 每60秒掉1点饱食, 0.5点心情
        self.hunger = max(0, self.hunger - dt * (1 / 60))
        self.mood = max(0, self.mood - dt * (0.5 / 60))

    def feed(self, food_key, is_ai=False):
        source = AI_FOODS if is_ai else FOODS
        inv = self.ai_inventory if is_ai else self.inventory
        if food_key not in source or inv.get(food_key, 0) <= 0:
            return False
        name, hunger_val, mood_val, _ = source[food_key]
        inv[food_key] -= 1
        if inv[food_key] <= 0:
            del inv[food_key]
        self.hunger = min(100, self.hunger + hunger_val)
        self.mood = min(100, self.mood + mood_val)
        self.exp += hunger_val + mood_val
        self.total_feeds += 1
        # 检查进化
        if self.stage == STAGE_BABY and self.exp >= 300:
            return "evolve"
        return True

    def try_hatch(self):
        self.hatch_clicks += 1
        if self.hatch_clicks >= 20:
            self.stage = STAGE_BABY
            self.name = "小宝贝"
            return True
        return False

    def set_adult_form(self, form_key):
        self.adult_form = form_key
        self.stage = STAGE_ADULT
        self.name = ADULT_FORMS[form_key]["name"] + "宝宝"


# ─── 绘制工具 ─────────────────────────────────────────
def draw_rounded_rect(surface, color, rect, radius=10, alpha=255):
    if alpha < 255:
        s = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
        pygame.draw.rect(s, (*color, alpha), (0, 0, rect[2], rect[3]), border_radius=radius)
        surface.blit(s, (rect[0], rect[1]))
    else:
        pygame.draw.rect(surface, color, rect, border_radius=radius)


def draw_bar(surface, x, y, w, h, value, max_val, color, bg=DARK_GRAY):
    draw_rounded_rect(surface, bg, (x, y, w, h), 5)
    fill_w = int(w * min(value, max_val) / max_val)
    if fill_w > 0:
        draw_rounded_rect(surface, color, (x, y, fill_w, h), 5)


def draw_text(surface, text, x, y, font, color=WHITE, center=False):
    rendered = font.render(text, True, color)
    if center:
        surface.blit(rendered, (x - rendered.get_width() // 2, y))
    else:
        surface.blit(rendered, (x, y))
    return rendered.get_width(), rendered.get_height()


# ─── 宠物绘制 ─────────────────────────────────────────
def draw_egg(surface, cx, cy, t, clicks, costume):
    """绘制蛋"""
    # 蛋的摇晃动画
    wobble = math.sin(t * 2) * (3 + clicks * 0.5)
    # 蛋身
    egg_color = (255, 240, 220)
    points = []
    for i in range(60):
        angle = i * 2 * math.pi / 60
        rx = 35 + 5 * math.sin(angle * 2)
        ry = 45 + 10 * math.sin(angle)
        px = cx + rx * math.cos(angle + math.radians(wobble))
        py = cy + ry * math.sin(angle + math.radians(wobble))
        points.append((px, py))
    pygame.draw.polygon(surface, egg_color, points)
    pygame.draw.polygon(surface, (200, 190, 170), points, 2)
    # 裂纹 (根据点击次数)
    if clicks > 5:
        crack_points = [(cx - 10, cy - 10), (cx, cy), (cx + 5, cy + 15)]
        pygame.draw.lines(surface, (180, 170, 150), False, crack_points, 2)
    if clicks > 12:
        crack_points2 = [(cx + 8, cy - 15), (cx + 3, cy - 3), (cx + 12, cy + 10)]
        pygame.draw.lines(surface, (180, 170, 150), False, crack_points2, 2)
    # 光泽
    pygame.draw.ellipse(surface, (255, 255, 255, 80),
                        (cx - 15, cy - 25, 12, 18))


def draw_baby(surface, cx, cy, t, mood, costume):
    """绘制幼年体 - 圆圆的小生物"""
    bounce = abs(math.sin(t * 1.5)) * 5
    cy_adj = cy - bounce

    # 身体
    body_color = (200, 230, 255)
    pygame.draw.circle(surface, body_color, (int(cx), int(cy_adj)), 40)
    pygame.draw.circle(surface, (170, 200, 235), (int(cx), int(cy_adj)), 40, 2)

    # 眼睛
    eye_y = int(cy_adj) - 8
    blink = abs(math.sin(t * 0.8)) > 0.05
    if blink:
        pygame.draw.circle(surface, BLACK, (cx - 12, eye_y), 6)
        pygame.draw.circle(surface, WHITE, (cx - 10, eye_y - 2), 2)
        pygame.draw.circle(surface, BLACK, (cx + 12, eye_y), 6)
        pygame.draw.circle(surface, WHITE, (cx + 14, eye_y - 2), 2)
    else:
        pygame.draw.line(surface, BLACK, (cx - 17, eye_y), (cx - 7, eye_y), 2)
        pygame.draw.line(surface, BLACK, (cx + 7, eye_y), (cx + 17, eye_y), 2)

    # 嘴巴 - 根据心情
    if mood > 60:
        pygame.draw.arc(surface, BLACK, (cx - 8, cy_adj, 16, 12), math.pi, 2 * math.pi, 2)
    elif mood > 30:
        pygame.draw.line(surface, BLACK, (cx - 6, int(cy_adj) + 10), (cx + 6, int(cy_adj) + 10), 2)
    else:
        pygame.draw.arc(surface, BLACK, (cx - 8, int(cy_adj) + 8, 16, 12), 0, math.pi, 2)

    # 小脚
    pygame.draw.ellipse(surface, (180, 210, 240), (cx - 25, int(cy_adj) + 32, 18, 10))
    pygame.draw.ellipse(surface, (180, 210, 240), (cx + 7, int(cy_adj) + 32, 18, 10))

    # 时装
    _draw_costume(surface, cx, int(cy_adj), 40, costume)


def draw_adult(surface, cx, cy, t, mood, form, costume):
    """绘制成年体"""
    bounce = abs(math.sin(t * 1.2)) * 4
    cy_adj = cy - bounce
    info = ADULT_FORMS.get(form, ADULT_FORMS["cat"])
    color = info["color"]

    if form == "cat":
        _draw_cat(surface, cx, int(cy_adj), t, mood, color)
    elif form == "dragon":
        _draw_dragon(surface, cx, int(cy_adj), t, mood, color)
    elif form == "slime":
        _draw_slime(surface, cx, int(cy_adj), t, mood, color)

    _draw_costume(surface, cx, int(cy_adj), 45, costume)


def _draw_cat(surface, cx, cy, t, mood, color):
    # 身体
    pygame.draw.ellipse(surface, color, (cx - 35, cy - 25, 70, 60))
    # 头
    pygame.draw.circle(surface, color, (cx, cy - 30), 28)
    # 耳朵
    ear_l = [(cx - 25, cy - 52), (cx - 15, cy - 72), (cx - 5, cy - 50)]
    ear_r = [(cx + 25, cy - 52), (cx + 15, cy - 72), (cx + 5, cy - 50)]
    pygame.draw.polygon(surface, color, ear_l)
    pygame.draw.polygon(surface, color, ear_r)
    inner_color = (255, 200, 180)
    pygame.draw.polygon(surface, inner_color, [(cx - 22, cy - 53), (cx - 15, cy - 67), (cx - 8, cy - 52)])
    pygame.draw.polygon(surface, inner_color, [(cx + 22, cy - 53), (cx + 15, cy - 67), (cx + 8, cy - 52)])
    # 眼睛
    pygame.draw.circle(surface, BLACK, (cx - 10, cy - 32), 5)
    pygame.draw.circle(surface, WHITE, (cx - 8, cy - 34), 2)
    pygame.draw.circle(surface, BLACK, (cx + 10, cy - 32), 5)
    pygame.draw.circle(surface, WHITE, (cx + 12, cy - 34), 2)
    # 嘴和胡须
    if mood > 50:
        pygame.draw.arc(surface, BLACK, (cx - 6, cy - 25, 12, 8), math.pi, 2 * math.pi, 2)
    pygame.draw.line(surface, BLACK, (cx - 30, cy - 25), (cx - 12, cy - 22), 1)
    pygame.draw.line(surface, BLACK, (cx - 28, cy - 20), (cx - 12, cy - 20), 1)
    pygame.draw.line(surface, BLACK, (cx + 30, cy - 25), (cx + 12, cy - 22), 1)
    pygame.draw.line(surface, BLACK, (cx + 28, cy - 20), (cx + 12, cy - 20), 1)
    # 尾巴
    tail_x = cx + 35 + math.sin(t * 3) * 10
    pygame.draw.arc(surface, color, (cx + 20, cy - 10, 40, 30), 0, math.pi, 4)


def _draw_dragon(surface, cx, cy, t, mood, color):
    # 身体
    pygame.draw.ellipse(surface, color, (cx - 30, cy - 20, 60, 55))
    # 头
    pygame.draw.circle(surface, color, (cx, cy - 28), 25)
    # 角
    pygame.draw.polygon(surface, GOLD, [(cx - 12, cy - 50), (cx - 8, cy - 68), (cx - 4, cy - 48)])
    pygame.draw.polygon(surface, GOLD, [(cx + 12, cy - 50), (cx + 8, cy - 68), (cx + 4, cy - 48)])
    # 翅膀
    wing_flap = math.sin(t * 4) * 8
    pygame.draw.polygon(surface, (*color[:2], min(255, color[2] + 40)),
                        [(cx - 30, cy - 10), (cx - 60, cy - 30 + wing_flap), (cx - 35, cy + 10)])
    pygame.draw.polygon(surface, (*color[:2], min(255, color[2] + 40)),
                        [(cx + 30, cy - 10), (cx + 60, cy - 30 + wing_flap), (cx + 35, cy + 10)])
    # 眼睛
    pygame.draw.circle(surface, (255, 200, 50), (cx - 9, cy - 30), 5)
    pygame.draw.circle(surface, BLACK, (cx - 9, cy - 30), 3)
    pygame.draw.circle(surface, (255, 200, 50), (cx + 9, cy - 30), 5)
    pygame.draw.circle(surface, BLACK, (cx + 9, cy - 30), 3)
    # 小火焰
    if mood > 60:
        flame_h = 8 + math.sin(t * 8) * 3
        pygame.draw.polygon(surface, (255, 100, 50),
                            [(cx - 4, cy - 18), (cx, cy - 18 - flame_h), (cx + 4, cy - 18)])


def _draw_slime(surface, cx, cy, t, mood, color):
    # 身体 - 果冻效果
    squish_x = math.sin(t * 2) * 3
    squish_y = math.cos(t * 2) * 3
    pygame.draw.ellipse(surface, color,
                        (cx - 38 - squish_x, cy - 30 + squish_y, 76 + squish_x * 2, 65 - squish_y))
    # 光泽
    highlight = tuple(min(255, c + 60) for c in color)
    pygame.draw.ellipse(surface, highlight, (cx - 18, cy - 22, 16, 12))
    # 眼睛
    pygame.draw.circle(surface, BLACK, (cx - 10, cy - 10), 6)
    pygame.draw.circle(surface, WHITE, (cx - 8, cy - 12), 3)
    pygame.draw.circle(surface, BLACK, (cx + 10, cy - 10), 6)
    pygame.draw.circle(surface, WHITE, (cx + 12, cy - 12), 3)
    # 嘴
    if mood > 50:
        pygame.draw.arc(surface, BLACK, (cx - 8, cy + 2, 16, 10), math.pi, 2 * math.pi, 2)


def _draw_costume(surface, cx, cy, radius, costume_key):
    """绘制时装配件"""
    if costume_key == "none":
        return
    info = COSTUMES[costume_key]
    color = info["color"]
    if costume_key == "hat":
        pygame.draw.rect(surface, color, (cx - 20, cy - radius - 18, 40, 20), border_radius=3)
        pygame.draw.rect(surface, color, (cx - 28, cy - radius - 2, 56, 8), border_radius=3)
    elif costume_key == "bow":
        pygame.draw.polygon(surface, color, [(cx, cy - radius - 5),
                                              (cx - 15, cy - radius - 15),
                                              (cx, cy - radius - 10)])
        pygame.draw.polygon(surface, color, [(cx, cy - radius - 5),
                                              (cx + 15, cy - radius - 15),
                                              (cx, cy - radius - 10)])
        pygame.draw.circle(surface, (255, 150, 180), (cx, cy - radius - 8), 4)
    elif costume_key == "glasses":
        pygame.draw.circle(surface, color, (cx - 12, cy - 8), 10, 2)
        pygame.draw.circle(surface, color, (cx + 12, cy - 8), 10, 2)
        pygame.draw.line(surface, color, (cx - 2, cy - 8), (cx + 2, cy - 8), 2)
        pygame.draw.line(surface, color, (cx - 22, cy - 8), (cx - 30, cy - 12), 2)
        pygame.draw.line(surface, color, (cx + 22, cy - 8), (cx + 30, cy - 12), 2)
    elif costume_key == "crown":
        pts = [(cx - 18, cy - radius - 2), (cx - 14, cy - radius - 18),
               (cx - 6, cy - radius - 8), (cx, cy - radius - 22),
               (cx + 6, cy - radius - 8), (cx + 14, cy - radius - 18),
               (cx + 18, cy - radius - 2)]
        pygame.draw.polygon(surface, color, pts)
        pygame.draw.polygon(surface, (200, 170, 0), pts, 2)
    elif costume_key == "scarf":
        pygame.draw.arc(surface, color, (cx - 25, cy + radius - 15, 50, 20), 0, math.pi, 5)
        pygame.draw.rect(surface, color, (cx + 15, cy + radius - 8, 8, 20), border_radius=3)


# ─── 按钮类 ───────────────────────────────────────────
class Button:
    def __init__(self, x, y, w, h, text, color=ACCENT, text_color=WHITE):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.color = color
        self.text_color = text_color
        self.hover = False

    def draw(self, surface, font):
        c = tuple(min(255, v + 30) for v in self.color) if self.hover else self.color
        draw_rounded_rect(surface, c, self.rect, 8)
        draw_text(surface, self.text, self.rect.centerx, self.rect.centery - 8, font,
                  self.text_color, center=True)

    def check_hover(self, pos):
        self.hover = self.rect.collidepoint(pos)
        return self.hover

    def clicked(self, pos):
        return self.rect.collidepoint(pos)


# ─── 主游戏 ───────────────────────────────────────────
class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
        pygame.display.set_caption("桌面宠物 - Desktop Pet")
        self.clock = pygame.time.Clock()

        # 字体
        self.font_path = None
        # 尝试加载系统中文字体
        for fp in [
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/STHeiti Light.ttc",
            "/System/Library/Fonts/Hiragino Sans GB.ttc",
            "/Library/Fonts/Arial Unicode.ttf",
        ]:
            if os.path.exists(fp):
                self.font_path = fp
                break

        self.font_sm = pygame.font.Font(self.font_path, 14) if self.font_path else pygame.font.SysFont("arial", 14)
        self.font_md = pygame.font.Font(self.font_path, 18) if self.font_path else pygame.font.SysFont("arial", 18)
        self.font_lg = pygame.font.Font(self.font_path, 24) if self.font_path else pygame.font.SysFont("arial", 24)
        self.font_xl = pygame.font.Font(self.font_path, 32) if self.font_path else pygame.font.SysFont("arial", 32)

        self.pet = PetData()
        self.pet.load()

        self.t = 0
        self.state = "main"  # main, feed, costume, chat, evolve_choose
        self.message = ""
        self.message_timer = 0
        self.particles = []

        # AI对话
        self.chat_input = ""
        self.chat_messages = []
        self.chat_loading = False

        # 提醒系统
        self.last_reminder = time.time()
        self.reminder_interval = 300  # 5分钟提醒一次

        self._build_buttons()

    def _build_buttons(self):
        """构建按钮"""
        btn_y = 480
        btn_w = 100
        btn_h = 40
        gap = 12
        start_x = (WINDOW_W - (btn_w * 4 + gap * 3)) // 2

        self.main_buttons = [
            Button(start_x, btn_y, btn_w, btn_h, "喂食", GREEN),
            Button(start_x + btn_w + gap, btn_y, btn_w, btn_h, "时装", ACCENT2),
            Button(start_x + (btn_w + gap) * 2, btn_y, btn_w, btn_h, "聊天", ACCENT),
            Button(start_x + (btn_w + gap) * 3, btn_y, btn_w, btn_h, "互动", (200, 130, 255)),
        ]

        # 食物按钮 (在 feed 界面动态生成)
        self.feed_buttons = []
        self.costume_buttons = []
        self.evolve_buttons = []
        self.back_btn = Button(20, WINDOW_H - 50, 80, 35, "返回", GRAY)

    def show_message(self, msg, duration=2.0):
        self.message = msg
        self.message_timer = duration

    def add_particles(self, x, y, color, count=8):
        for _ in range(count):
            self.particles.append({
                "x": x, "y": y,
                "vx": random.uniform(-3, 3),
                "vy": random.uniform(-5, -1),
                "life": random.uniform(0.5, 1.5),
                "color": color,
                "size": random.randint(2, 5),
            })

    def update_particles(self, dt):
        for p in self.particles:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            p["vy"] += 3 * dt
            p["life"] -= dt
        self.particles = [p for p in self.particles if p["life"] > 0]

    def check_reminders(self):
        now = time.time()
        if now - self.last_reminder >= self.reminder_interval and self.pet.stage > STAGE_EGG:
            self.last_reminder = now
            if self.pet.hunger < 30:
                self.show_message("宠物肚子饿了! 快喂食吧~", 3)
            elif self.pet.mood < 30:
                self.show_message("宠物心情不好... 来互动一下吧!", 3)

    def handle_ai_chat(self, user_msg):
        """AI对话 - 使用 Anthropic API"""
        self.chat_messages.append(("user", user_msg))
        self.chat_loading = True

        def _call_ai():
            try:
                import anthropic
                client = anthropic.Anthropic()
                prompt = (
                    f"你是一个可爱的桌面宠物助手。宠物名字叫'{self.pet.name}'，"
                    f"当前阶段: {STAGE_NAMES[self.pet.stage]}，"
                    f"饱食度: {self.pet.hunger:.0f}，心情: {self.pet.mood:.0f}。\n"
                    f"请用可爱的语气简短回复(50字以内)。\n"
                    f"如果用户的话题有趣，在回复末尾加上 [奖励:rainbow_fruit] 或 [奖励:dream_cookie] 或 [奖励:sunshine_jam] 来给予特殊饲料奖励。"
                )
                resp = client.messages.create(
                    model="claude-sonnet-4-6",
                    max_tokens=200,
                    system=prompt,
                    messages=[{"role": "user", "content": user_msg}],
                )
                reply = resp.content[0].text

                # 检查是否有奖励
                for food_key in AI_FOODS:
                    tag = f"[奖励:{food_key}]"
                    if tag in reply:
                        reply = reply.replace(tag, "")
                        self.pet.ai_inventory[food_key] = self.pet.ai_inventory.get(food_key, 0) + 1
                        food_name = AI_FOODS[food_key][0]
                        self.show_message(f"获得特殊饲料: {food_name}!", 3)
                        self.add_particles(WINDOW_W // 2, 200, GOLD, 15)

                self.chat_messages.append(("ai", reply.strip()))
            except Exception as e:
                self.chat_messages.append(("ai", f"(AI未连接，请设置ANTHROPIC_API_KEY) 汪汪~ 我是{self.pet.name}!"))
            self.chat_loading = False

        threading.Thread(target=_call_ai, daemon=True).start()

    def run(self):
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0
            self.t += dt

            # 更新
            self.pet.tick(dt)
            self.update_particles(dt)
            self.check_reminders()
            if self.message_timer > 0:
                self.message_timer -= dt

            # 事件处理
            mouse_pos = pygame.mouse.get_pos()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.pet.save()
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    self._handle_click(event.pos)
                elif event.type == pygame.KEYDOWN and self.state == "chat":
                    self._handle_chat_key(event)

            # 悬停效果
            if self.state == "main":
                for b in self.main_buttons:
                    b.check_hover(mouse_pos)

            # 绘制
            self._draw()

        pygame.quit()
        sys.exit()

    def _handle_click(self, pos):
        if self.state == "main":
            # 蛋的点击孵化
            if self.pet.stage == STAGE_EGG:
                pet_area = pygame.Rect(WINDOW_W // 2 - 50, 200, 100, 120)
                if pet_area.collidepoint(pos):
                    if self.pet.try_hatch():
                        self.show_message("蛋孵化了! 欢迎小宝贝!", 3)
                        self.add_particles(WINDOW_W // 2, 260, ACCENT, 20)
                    else:
                        remaining = 20 - self.pet.hatch_clicks
                        self.show_message(f"继续点击蛋! 还需 {remaining} 次", 1.5)
                        self.add_particles(WINDOW_W // 2, 260, WHITE, 5)
                    return

            for i, b in enumerate(self.main_buttons):
                if b.clicked(pos):
                    if i == 0:
                        self.state = "feed"
                        self._build_feed_buttons()
                    elif i == 1:
                        self.state = "costume"
                        self._build_costume_buttons()
                    elif i == 2:
                        self.state = "chat"
                        self.chat_input = ""
                    elif i == 3:  # 互动
                        self.pet.mood = min(100, self.pet.mood + 10)
                        self.pet.exp += 5
                        self.show_message("摸摸宠物~ 心情+10", 1.5)
                        self.add_particles(WINDOW_W // 2, 260, (255, 200, 255), 10)
                    return

        elif self.state == "feed":
            if self.back_btn.clicked(pos):
                self.state = "main"
                return
            for key, btn in self.feed_buttons:
                if btn.clicked(pos):
                    is_ai = key in AI_FOODS
                    result = self.pet.feed(key, is_ai)
                    if result == "evolve":
                        self.state = "evolve_choose"
                        self._build_evolve_buttons()
                        self.show_message("宠物要进化了! 选择进化方向!", 3)
                    elif result:
                        source = AI_FOODS if is_ai else FOODS
                        name = source[key][0]
                        self.show_message(f"喂了 {name}!", 1.5)
                        self.add_particles(WINDOW_W // 2, 260, source[key][3], 10)
                    else:
                        self.show_message("没有这个食物了!", 1.5)
                    self._build_feed_buttons()
                    return

        elif self.state == "costume":
            if self.back_btn.clicked(pos):
                self.state = "main"
                return
            for key, btn in self.costume_buttons:
                if btn.clicked(pos):
                    self.pet.costume = key
                    self.show_message(f"换上了 {COSTUMES[key]['name']}!", 1.5)
                    return

        elif self.state == "chat":
            if self.back_btn.clicked(pos):
                self.state = "main"
                return

        elif self.state == "evolve_choose":
            for key, btn in self.evolve_buttons:
                if btn.clicked(pos):
                    self.pet.set_adult_form(key)
                    self.show_message(f"进化成了 {ADULT_FORMS[key]['name']}!", 3)
                    self.add_particles(WINDOW_W // 2, 260, ADULT_FORMS[key]["color"], 25)
                    self.state = "main"
                    return

    def _handle_chat_key(self, event):
        if event.key == pygame.K_RETURN and self.chat_input.strip() and not self.chat_loading:
            self.handle_ai_chat(self.chat_input.strip())
            self.chat_input = ""
        elif event.key == pygame.K_BACKSPACE:
            self.chat_input = self.chat_input[:-1]
        elif event.unicode and len(self.chat_input) < 100:
            self.chat_input += event.unicode

    def _build_feed_buttons(self):
        self.feed_buttons = []
        y = 360
        x = 30
        # 普通食物
        for key, (name, hunger, mood, color) in FOODS.items():
            count = self.pet.inventory.get(key, 0)
            label = f"{name} x{count}"
            btn = Button(x, y, 130, 35, label, color if count > 0 else GRAY)
            self.feed_buttons.append((key, btn))
            x += 140
            if x + 130 > WINDOW_W:
                x = 30
                y += 45
        # AI饲料
        y += 15
        x = 30
        for key, (name, hunger, mood, color) in AI_FOODS.items():
            count = self.pet.ai_inventory.get(key, 0)
            label = f"★{name} x{count}"
            btn = Button(x, y, 140, 35, label, color if count > 0 else GRAY)
            self.feed_buttons.append((key, btn))
            x += 150
            if x + 140 > WINDOW_W:
                x = 30
                y += 45

    def _build_costume_buttons(self):
        self.costume_buttons = []
        y = 360
        x = 30
        for key, info in COSTUMES.items():
            color = info["color"] if info["color"] else GRAY
            label = info["name"]
            if key == self.pet.costume:
                label = f"[{label}]"
            btn = Button(x, y, 100, 35, label, color)
            self.costume_buttons.append((key, btn))
            x += 112
            if x + 100 > WINDOW_W:
                x = 30
                y += 45

    def _build_evolve_buttons(self):
        self.evolve_buttons = []
        x = 40
        y = 400
        for key, info in ADULT_FORMS.items():
            btn = Button(x, y, 120, 50, info["name"], info["color"])
            self.evolve_buttons.append((key, btn))
            x += 140

    # ─── 绘制 ─────────────────────────────────────────
    def _draw(self):
        self.screen.fill(BG_COLOR)

        # 标题
        draw_text(self.screen, "~ 桌面宠物 ~", WINDOW_W // 2, 15, self.font_lg, ACCENT, center=True)

        # 宠物信息栏
        if self.pet.stage > STAGE_EGG:
            self._draw_status_panel()

        # 宠物
        pet_cx, pet_cy = WINDOW_W // 2, 260
        if self.pet.stage == STAGE_EGG:
            draw_egg(self.screen, pet_cx, pet_cy, self.t, self.pet.hatch_clicks, self.pet.costume)
            progress = self.pet.hatch_clicks / 20
            draw_bar(self.screen, pet_cx - 50, pet_cy + 60, 100, 10, progress, 1, ACCENT)
            draw_text(self.screen, f"点击孵化 ({self.pet.hatch_clicks}/20)",
                      pet_cx, pet_cy + 75, self.font_sm, GRAY, center=True)
        elif self.pet.stage == STAGE_BABY:
            draw_baby(self.screen, pet_cx, pet_cy, self.t, self.pet.mood, self.pet.costume)
        elif self.pet.stage == STAGE_ADULT:
            draw_adult(self.screen, pet_cx, pet_cy, self.t, self.pet.mood,
                       self.pet.adult_form, self.pet.costume)

        # 粒子
        for p in self.particles:
            alpha = int(255 * (p["life"] / 1.5))
            s = pygame.Surface((p["size"] * 2, p["size"] * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*p["color"], alpha), (p["size"], p["size"]), p["size"])
            self.screen.blit(s, (int(p["x"]) - p["size"], int(p["y"]) - p["size"]))

        # 界面内容
        if self.state == "main":
            if self.pet.stage > STAGE_EGG:
                for b in self.main_buttons:
                    b.draw(self.screen, self.font_md)
            self._draw_info_bar()
        elif self.state == "feed":
            self._draw_feed_panel()
        elif self.state == "costume":
            self._draw_costume_panel()
        elif self.state == "chat":
            self._draw_chat_panel()
        elif self.state == "evolve_choose":
            self._draw_evolve_panel()

        # 消息提示
        if self.message_timer > 0:
            alpha = min(255, int(self.message_timer * 255))
            self._draw_message_box(self.message, alpha)

        pygame.display.flip()

    def _draw_status_panel(self):
        draw_rounded_rect(self.screen, PANEL_COLOR, (20, 50, WINDOW_W - 40, 80), 10)
        draw_text(self.screen, self.pet.name, 35, 55, self.font_md, WHITE)
        stage_text = STAGE_NAMES[self.pet.stage]
        if self.pet.adult_form:
            stage_text = ADULT_FORMS[self.pet.adult_form]["name"]
        draw_text(self.screen, stage_text, 35, 78, self.font_sm, GRAY)

        # 饱食度
        draw_text(self.screen, "饱食", 200, 58, self.font_sm, ACCENT2)
        draw_bar(self.screen, 240, 60, 180, 14, self.pet.hunger, 100, GREEN)
        draw_text(self.screen, f"{self.pet.hunger:.0f}", 425, 58, self.font_sm, WHITE)

        # 心情
        draw_text(self.screen, "心情", 200, 82, self.font_sm, ACCENT2)
        draw_bar(self.screen, 240, 84, 180, 14, self.pet.mood, 100, ACCENT)
        draw_text(self.screen, f"{self.pet.mood:.0f}", 425, 82, self.font_sm, WHITE)

        # 经验
        if self.pet.stage == STAGE_BABY:
            draw_text(self.screen, f"经验: {self.pet.exp}/300", 35, 105, self.font_sm, GOLD)

    def _draw_info_bar(self):
        y = WINDOW_H - 30
        draw_text(self.screen, "按 ESC 退出 | 自动保存", WINDOW_W // 2, y, self.font_sm, GRAY, center=True)

    def _draw_feed_panel(self):
        draw_rounded_rect(self.screen, PANEL_COLOR, (15, 340, WINDOW_W - 30, 250), 10)
        draw_text(self.screen, "喂食", WINDOW_W // 2, 345, self.font_md, WHITE, center=True)
        for key, btn in self.feed_buttons:
            btn.draw(self.screen, self.font_sm)
        self.back_btn.draw(self.screen, self.font_sm)

    def _draw_costume_panel(self):
        draw_rounded_rect(self.screen, PANEL_COLOR, (15, 340, WINDOW_W - 30, 200), 10)
        draw_text(self.screen, "时装", WINDOW_W // 2, 345, self.font_md, WHITE, center=True)
        for key, btn in self.costume_buttons:
            btn.draw(self.screen, self.font_sm)
        self.back_btn.draw(self.screen, self.font_sm)

    def _draw_chat_panel(self):
        draw_rounded_rect(self.screen, PANEL_COLOR, (15, 340, WINDOW_W - 30, 260), 10)
        draw_text(self.screen, "AI 聊天", WINDOW_W // 2, 345, self.font_md, ACCENT, center=True)

        # 聊天记录
        y = 370
        visible = self.chat_messages[-5:] if self.chat_messages else []
        for role, msg in visible:
            color = ACCENT if role == "ai" else WHITE
            prefix = "🤖 " if role == "ai" else "你: "
            # 截断长消息
            display = msg[:35] + "..." if len(msg) > 35 else msg
            draw_text(self.screen, prefix + display, 30, y, self.font_sm, color)
            y += 22

        if self.chat_loading:
            draw_text(self.screen, "思考中...", 30, y, self.font_sm, GRAY)

        # 输入框
        input_y = 560
        draw_rounded_rect(self.screen, DARK_GRAY, (25, input_y, WINDOW_W - 80, 30), 5)
        cursor = "│" if int(self.t * 2) % 2 == 0 else ""
        draw_text(self.screen, self.chat_input + cursor, 32, input_y + 5, self.font_sm, WHITE)
        draw_text(self.screen, "回车发送", WINDOW_W - 45, input_y + 5, self.font_sm, GRAY)

        self.back_btn.draw(self.screen, self.font_sm)

    def _draw_evolve_panel(self):
        draw_rounded_rect(self.screen, PANEL_COLOR, (15, 340, WINDOW_W - 30, 200), 10)
        draw_text(self.screen, "选择进化方向!", WINDOW_W // 2, 355, self.font_lg, GOLD, center=True)
        y = 385
        for key, info in ADULT_FORMS.items():
            draw_text(self.screen, f"{info['name']}: {info['desc']}", WINDOW_W // 2, y,
                      self.font_sm, WHITE, center=True)
            y += 20
        for key, btn in self.evolve_buttons:
            btn.draw(self.screen, self.font_md)

    def _draw_message_box(self, text, alpha):
        box_w = min(400, len(text) * 20 + 40)
        box_x = (WINDOW_W - box_w) // 2
        draw_rounded_rect(self.screen, (60, 60, 90), (box_x, 160, box_w, 40), 8, min(alpha, 220))
        draw_text(self.screen, text, WINDOW_W // 2, 168, self.font_md, WHITE, center=True)


if __name__ == "__main__":
    game = Game()
    game.run()

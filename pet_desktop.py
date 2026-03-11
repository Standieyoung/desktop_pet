"""
桌面宠物 - macOS 原生透明窗口版
宠物直接在桌面上走动，点击弹出管理面板
支持 200+ 品种，4阶段进化，改名，进化路线退化
"""

import math
import random
import time
import json
import os
import threading

import objc
from Foundation import NSObject, NSTimer, NSDate, NSRunLoop
from AppKit import (
    NSApplication, NSApp, NSWindow, NSView, NSColor,
    NSBezierPath, NSFont, NSMutableParagraphStyle, NSAttributedString,
    NSForegroundColorAttributeName, NSFontAttributeName,
    NSParagraphStyleAttributeName, NSCenterTextAlignment,
    NSBackingStoreBuffered, NSWindowStyleMaskBorderless,
    NSApplicationActivationPolicyAccessory,
    NSScreen, NSEvent,
    NSMenuItem, NSMenu, NSStatusBar, NSVariableStatusItemLength,
    NSFloatingWindowLevel,
    NSTextField,
)

from breeds import (
    BREEDS, BREED_BY_NAME, BREED_NAMES, BREEDS_BY_SHAPE,
    BREEDS_BY_RARITY, RARITY_COLORS, SHAPE_NAMES,
)

# ─── 常量 ─────────────────────────────────────────────
QWEN_BASE_URL = os.environ.get("QWEN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
QWEN_API_KEY = os.environ.get("QWEN_API_KEY", "")
QWEN_MODEL = os.environ.get("QWEN_MODEL", "qwen3.5-plus")
PET_SIZE = 120
SAVE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "save.json")

STAGE_EGG = 0
STAGE_BABY = 1
STAGE_TEEN = 2
STAGE_ADULT = 3
STAGE_NAMES = ["蛋", "幼年体", "少年体", "成年体"]
STAGE_ICONS = ["🥚", "🐣", "🐾", "⭐"]

EXP_TO_TEEN = 300
EXP_TO_ADULT = 800

SHAPE_COLORS = {
    "cat": (0.78, 0.9, 1.0), "dog": (0.85, 0.75, 0.6),
    "bunny": (0.9, 0.85, 0.78), "hamster": (0.95, 0.85, 0.7),
    "bird": (0.5, 0.85, 0.6), "penguin": (0.3, 0.35, 0.45),
    "bear": (0.65, 0.5, 0.35), "fox": (0.9, 0.6, 0.3),
    "deer": (0.8, 0.6, 0.4), "owl": (0.7, 0.6, 0.48),
    "frog": (0.4, 0.82, 0.4), "turtle": (0.4, 0.65, 0.35),
    "duck": (1.0, 0.9, 0.4), "squirrel": (0.75, 0.55, 0.3),
    "hedgehog": (0.75, 0.65, 0.5), "dragon": (0.4, 0.8, 1.0),
    "slime": (0.4, 1.0, 0.6), "unicorn": (0.95, 0.85, 0.9),
    "fish": (0.4, 0.7, 0.95), "pig": (0.95, 0.78, 0.78),
}

COSTUMES = {
    "none": {"name": "无"},
    "hat": {"name": "帽子", "color": (1.0, 0.84, 0)},
    "bow": {"name": "蝴蝶结", "color": (1.0, 0.4, 0.6)},
    "glasses": {"name": "墨镜", "color": (0.15, 0.15, 0.15)},
    "crown": {"name": "皇冠", "color": (1.0, 0.84, 0)},
    "scarf": {"name": "围巾", "color": (0.8, 0.3, 0.3)},
    "wings": {"name": "翅膀", "color": (0.7, 0.85, 1.0)},
    "flower": {"name": "头花", "color": (1.0, 0.5, 0.6)},
    "bandana": {"name": "头巾", "color": (0.3, 0.6, 0.9)},
    "cape": {"name": "披风", "color": (0.7, 0.2, 0.2)},
    "star_pin": {"name": "星星胸针", "color": (1.0, 0.9, 0.3)},
}

FOODS = {
    "bread": ("面包", 15, 5),
    "apple": ("苹果", 10, 10),
    "cake": ("蛋糕", 20, 15),
    "fish": ("小鱼", 25, 10),
    "star_candy": ("星星糖", 5, 25),
}

AI_FOODS = {
    "rainbow_fruit": ("彩虹果", 30, 30),
    "dream_cookie": ("梦境饼干", 20, 35),
    "sunshine_jam": ("阳光果酱", 25, 25),
}

SHOP_PRICES = {
    "bread": 20,
    "apple": 25,
    "cake": 40,
    "fish": 50,
    "star_candy": 30,
}

RARITY_CN = {
    "common": "普通", "uncommon": "不常见",
    "rare": "稀有", "epic": "史诗", "legendary": "传说",
}


# ─── 宠物数据 ─────────────────────────────────────────
class PetData:
    def __init__(self):
        self.stage = STAGE_EGG
        self.exp = 0
        self.hunger = 80.0
        self.mood = 80.0
        self.body_shape = None
        self.breed_name = None
        self.costume = "none"
        self.inventory = {"bread": 5, "apple": 3}
        self.ai_inventory = {}
        self.last_tick = time.time()
        self.name = "小蛋"
        self.custom_name = False
        self.hatch_clicks = 0
        self.total_feeds = 0
        self.evolution_history = []
        self.gold = 0
        self.last_daily = ""

    def save(self):
        data = {
            "stage": self.stage, "exp": self.exp,
            "hunger": self.hunger, "mood": self.mood,
            "body_shape": self.body_shape, "breed_name": self.breed_name,
            "costume": self.costume,
            "inventory": self.inventory, "ai_inventory": self.ai_inventory,
            "last_tick": time.time(), "name": self.name,
            "custom_name": self.custom_name,
            "hatch_clicks": self.hatch_clicks, "total_feeds": self.total_feeds,
            "evolution_history": self.evolution_history,
            "gold": self.gold, "last_daily": self.last_daily,
        }
        with open(SAVE_FILE, "w") as f:
            json.dump(data, f, ensure_ascii=False)

    def load(self):
        if not os.path.exists(SAVE_FILE):
            return
        try:
            with open(SAVE_FILE) as f:
                data = json.load(f)

            # migration from old format
            if "adult_form" in data and data.get("adult_form"):
                old = data["adult_form"]
                defaults = {"cat": "橘猫", "dragon": "蓝龙", "slime": "绿史莱姆"}
                data["body_shape"] = old
                data["breed_name"] = defaults.get(old, "橘猫")
                data["stage"] = STAGE_ADULT
                if "evolution_history" not in data or not data["evolution_history"]:
                    data["evolution_history"] = [
                        {"stage": 0, "form": "蛋"},
                        {"stage": 1, "form": "幼年体"},
                        {"stage": 2, "form": SHAPE_NAMES.get(old, old), "body_shape": old},
                        {"stage": 3, "form": defaults.get(old, "橘猫"),
                         "body_shape": old, "breed_name": defaults.get(old, "橘猫")},
                    ]
                del data["adult_form"]

            for k, v in data.items():
                if hasattr(self, k):
                    setattr(self, k, v)
            elapsed = (time.time() - self.last_tick) / 60
            self.hunger = max(0, self.hunger - elapsed * 0.5)
            self.mood = max(0, self.mood - elapsed * 0.3)

            import datetime
            today = datetime.date.today().isoformat()
            if self.last_daily != today:
                self.last_daily = today
                self.inventory["bread"] = self.inventory.get("bread", 0) + 3
                self.inventory["apple"] = self.inventory.get("apple", 0) + 2
                self.inventory["star_candy"] = self.inventory.get("star_candy", 0) + 1
                self.gold += 50
                self._daily_rewarded = True
            else:
                self._daily_rewarded = False
        except Exception as e:
            print(f"Load error: {e}")

    def tick(self, dt):
        if self.stage == STAGE_EGG:
            return
        self.hunger = max(0, self.hunger - dt * (1 / 60))
        self.mood = max(0, self.mood - dt * (0.5 / 60))

    def feed(self, food_key, is_ai=False):
        source = AI_FOODS if is_ai else FOODS
        inv = self.ai_inventory if is_ai else self.inventory
        if food_key not in source or inv.get(food_key, 0) <= 0:
            return False
        name, hunger_val, mood_val = source[food_key]
        inv[food_key] -= 1
        if inv[food_key] <= 0:
            del inv[food_key]
        self.hunger = min(100, self.hunger + hunger_val)
        self.mood = min(100, self.mood + mood_val)
        self.exp += hunger_val + mood_val
        self.gold += 5
        self.total_feeds += 1
        if self.stage == STAGE_BABY and self.exp >= EXP_TO_TEEN:
            return "evolve_shape"
        if self.stage == STAGE_TEEN and self.exp >= EXP_TO_ADULT:
            return "evolve_breed"
        return True

    def try_hatch(self):
        self.hatch_clicks += 1
        if self.hatch_clicks >= 20:
            self.stage = STAGE_BABY
            if not self.custom_name:
                self.name = "小宝贝"
            self.evolution_history = [
                {"stage": 0, "form": "蛋"},
                {"stage": 1, "form": "幼年体"},
            ]
            return True
        return False

    def evolve_to_teen(self, shape_key):
        self.body_shape = shape_key
        self.stage = STAGE_TEEN
        if not self.custom_name:
            self.name = f"小{SHAPE_NAMES.get(shape_key, shape_key)}"
        self.evolution_history.append({
            "stage": STAGE_TEEN, "body_shape": shape_key,
            "form": SHAPE_NAMES.get(shape_key, shape_key),
        })

    def evolve_to_adult(self, breed_name_str):
        breed = BREED_BY_NAME.get(breed_name_str)
        if not breed:
            return
        self.breed_name = breed_name_str
        self.stage = STAGE_ADULT
        if not self.custom_name:
            self.name = breed_name_str
        self.evolution_history.append({
            "stage": STAGE_ADULT, "body_shape": self.body_shape,
            "breed_name": breed_name_str, "form": breed_name_str,
        })

    def devolve_to(self, history_index):
        if history_index < 0 or history_index >= len(self.evolution_history):
            return False
        entry = self.evolution_history[history_index]
        target = entry.get("stage", 0)
        if target == STAGE_EGG:
            return False
        if target == STAGE_BABY:
            self.stage = STAGE_BABY
            self.body_shape = None
            self.breed_name = None
            if not self.custom_name:
                self.name = "小宝贝"
        elif target == STAGE_TEEN:
            self.stage = STAGE_TEEN
            self.body_shape = entry.get("body_shape")
            self.breed_name = None
            if not self.custom_name:
                self.name = f"小{SHAPE_NAMES.get(self.body_shape, '宝贝')}"
        elif target == STAGE_ADULT:
            self.stage = STAGE_ADULT
            self.body_shape = entry.get("body_shape")
            self.breed_name = entry.get("breed_name")
            if not self.custom_name:
                self.name = self.breed_name or "宝宝"
        return True

    def change_to_breed(self, breed_name_str):
        breed = BREED_BY_NAME.get(breed_name_str)
        if not breed:
            return False
        bname, bshape, _, _, _, _, _ = breed
        self.body_shape = bshape
        self.breed_name = breed_name_str
        self.stage = STAGE_ADULT
        if not self.custom_name:
            self.name = breed_name_str
        already = any(
            e.get("breed_name") == breed_name_str
            for e in self.evolution_history
        )
        if not already:
            if not any(e.get("stage") == STAGE_TEEN and e.get("body_shape") == bshape
                       for e in self.evolution_history):
                self.evolution_history.append({
                    "stage": STAGE_TEEN, "body_shape": bshape,
                    "form": SHAPE_NAMES.get(bshape, bshape),
                })
            self.evolution_history.append({
                "stage": STAGE_ADULT, "body_shape": bshape,
                "breed_name": breed_name_str, "form": breed_name_str,
            })
        return True

    def rename(self, new_name):
        new_name = new_name.strip()
        if not new_name:
            return False
        self.name = new_name
        self.custom_name = True
        return True

    def buy_food(self, food_key):
        price = SHOP_PRICES.get(food_key)
        if price is None or self.gold < price:
            return False
        self.gold -= price
        self.inventory[food_key] = self.inventory.get(food_key, 0) + 1
        return True

    def get_current_colors(self):
        if self.stage == STAGE_ADULT and self.breed_name:
            breed = BREED_BY_NAME.get(self.breed_name)
            if breed:
                return breed[2], breed[3]
        if self.stage >= STAGE_TEEN and self.body_shape:
            r, g, b = SHAPE_COLORS.get(self.body_shape, (0.7, 0.7, 0.7))
            return (r, g, b), (min(1, r+.15), min(1, g+.15), min(1, b+.15))
        return (0.78, 0.9, 1.0), (0.67, 0.78, 0.92)


# ─── 绘制辅助 ─────────────────────────────────────────
def _nscolor(r, g, b, a=1.0):
    return NSColor.colorWithCalibratedRed_green_blue_alpha_(r, g, b, a)


def _draw_text_at(text, x, y, size, rgba, center=False):
    font = NSFont.fontWithName_size_("PingFang SC", size)
    if not font:
        font = NSFont.systemFontOfSize_(size)
    color = _nscolor(*rgba)
    style = NSMutableParagraphStyle.alloc().init()
    if center:
        style.setAlignment_(NSCenterTextAlignment)
    attrs = {
        NSFontAttributeName: font,
        NSForegroundColorAttributeName: color,
        NSParagraphStyleAttributeName: style,
    }
    s = NSAttributedString.alloc().initWithString_attributes_(text, attrs)
    w = s.size().width
    if center:
        s.drawAtPoint_((x - w / 2, y))
    else:
        s.drawAtPoint_((x, y))


def _draw_eye(x, y, r):
    eye = NSBezierPath.bezierPath()
    eye.appendBezierPathWithOvalInRect_(((x - r, y - r), (r * 2, r * 2)))
    NSColor.blackColor().set()
    eye.fill()
    hl = NSBezierPath.bezierPath()
    hl.appendBezierPathWithOvalInRect_(((x - r + 2, y + 1), (r * 0.8, r * 0.8)))
    NSColor.whiteColor().set()
    hl.fill()


def _oval(cx, cy, w, h, color):
    p = NSBezierPath.bezierPath()
    p.appendBezierPathWithOvalInRect_(((cx - w / 2, cy - h / 2), (w, h)))
    color.set()
    p.fill()


def _tri(pts, color):
    p = NSBezierPath.bezierPath()
    p.moveToPoint_(pts[0])
    for pt in pts[1:]:
        p.lineToPoint_(pt)
    p.closePath()
    color.set()
    p.fill()


def _rrect(cx, cy, w, h, r, color):
    p = NSBezierPath.bezierPath()
    p.appendBezierPathWithRoundedRect_xRadius_yRadius_(
        ((cx - w / 2, cy - h / 2), (w, h)), r, r)
    color.set()
    p.fill()


# ─── 动物绘制函数 (20种体型) ──────────────────────────

def _draw_animal_cat(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c = _nscolor(r, g, b)
    _oval(cx, cy, 60, 50, c)
    _oval(cx, cy + 25, 44, 40, c)
    for s in [-1, 1]:
        _tri([(cx + s * 20, cy + 42), (cx + s * 12, cy + 58), (cx + s * 4, cy + 42)], c)
        _tri([(cx + s * 17, cy + 43), (cx + s * 12, cy + 54), (cx + s * 7, cy + 43)],
             _nscolor(1, 0.78, 0.7))
    _draw_eye(cx - 8, cy + 28, 4)
    _draw_eye(cx + 8, cy + 28, 4)
    w = NSBezierPath.bezierPath()
    _nscolor(0.3, 0.3, 0.3, 0.7).set()
    for dy in [0, -4]:
        w.moveToPoint_((cx - 25, cy + 22 + dy))
        w.lineToPoint_((cx - 10, cy + 24 + dy))
        w.moveToPoint_((cx + 25, cy + 22 + dy))
        w.lineToPoint_((cx + 10, cy + 24 + dy))
    w.setLineWidth_(1)
    w.stroke()
    tail = NSBezierPath.bezierPath()
    tw = math.sin(t * 3) * 8
    tail.moveToPoint_((cx + 28, cy))
    tail.curveToPoint_controlPoint1_controlPoint2_(
        (cx + 45 + tw, cy + 20), (cx + 35, cy - 5), (cx + 50 + tw, cy + 10))
    c.set()
    tail.setLineWidth_(5)
    tail.stroke()


def _draw_animal_dog(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    _oval(cx, cy, 56, 46, c)
    _oval(cx, cy - 2, 34, 26, c2)
    _oval(cx, cy + 26, 42, 36, c)
    dk = _nscolor(max(0, r - .12), max(0, g - .12), max(0, b - .12))
    for s in [-1, 1]:
        _oval(cx + s * 17, cy + 34, 18, 22, dk)
    _draw_eye(cx - 8, cy + 26, 4)
    _draw_eye(cx + 8, cy + 26, 4)
    _oval(cx, cy + 18, 8, 6, _nscolor(0.15, 0.15, 0.15))
    if mood > 50:
        _oval(cx, cy + 12, 6, 7, _nscolor(0.95, 0.5, 0.5))
    tw = math.sin(t * 5) * 10
    tail = NSBezierPath.bezierPath()
    tail.moveToPoint_((cx + 26, cy + 2))
    tail.curveToPoint_controlPoint1_controlPoint2_(
        (cx + 42 + tw, cy + 22), (cx + 32, cy - 3), (cx + 46 + tw, cy + 12))
    c.set()
    tail.setLineWidth_(5)
    tail.stroke()
    for px in [-14, -5, 5, 14]:
        _oval(cx + px, cy - 26, 10, 8, c)


def _draw_animal_bunny(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    _oval(cx, cy - 2, 50, 44, c)
    _oval(cx, cy + 22, 40, 34, c)
    ear_sway = math.sin(t * 1.5) * 3
    for s in [-1, 1]:
        _oval(cx + s * 12 + ear_sway * s, cy + 55, 12, 32, c)
        _oval(cx + s * 12 + ear_sway * s, cy + 55, 6, 24, _nscolor(0.95, 0.75, 0.75))
    _draw_eye(cx - 9, cy + 24, 5)
    _draw_eye(cx + 9, cy + 24, 5)
    _tri([(cx - 3, cy + 16), (cx + 3, cy + 16), (cx, cy + 13)], _nscolor(0.95, 0.6, 0.6))
    _oval(cx - 2, cy - 22, 12, 10, c2)
    for px in [-16, -6, 6, 16]:
        _oval(cx + px, cy - 26, 10, 7, c)


def _draw_animal_hamster(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    sq = math.sin(t * 2) * 2
    _oval(cx, cy, 58 + sq, 52 - sq, c)
    _oval(cx, cy - 4, 36, 28, c2)
    for s in [-1, 1]:
        _oval(cx + s * 22, cy + 18, 14, 12, c)
    for s in [-1, 1]:
        _oval(cx + s * 18, cy + 6, 16, 12, _nscolor(0.95, 0.75, 0.7))
    _draw_eye(cx - 8, cy + 8, 4)
    _draw_eye(cx + 8, cy + 8, 4)
    _oval(cx, cy + 2, 5, 4, _nscolor(0.95, 0.55, 0.55))
    for px in [-12, -4, 4, 12]:
        _oval(cx + px, cy - 28, 8, 6, c)


def _draw_animal_bird(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    _oval(cx, cy, 44, 40, c)
    _oval(cx, cy + 20, 34, 30, c)
    _oval(cx, cy - 3, 30, 22, c2)
    flap = math.sin(t * 4) * 5
    for s in [-1, 1]:
        wing = NSBezierPath.bezierPath()
        wing.moveToPoint_((cx + s * 20, cy + 5))
        wing.lineToPoint_((cx + s * 38, cy + 12 + flap * s))
        wing.lineToPoint_((cx + s * 22, cy - 8))
        wing.closePath()
        c.set()
        wing.fill()
    _draw_eye(cx - 6, cy + 22, 3)
    _draw_eye(cx + 6, cy + 22, 3)
    _tri([(cx - 4, cy + 14), (cx + 4, cy + 14), (cx, cy + 8)],
         _nscolor(1.0, 0.7, 0.2))
    _tri([(cx - 6, cy - 18), (cx + 6, cy - 18), (cx, cy - 28)], c)


def _draw_animal_penguin(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    _oval(cx, cy + 2, 48, 56, c)
    _oval(cx, cy - 2, 32, 38, c2)
    _oval(cx, cy + 26, 36, 30, c)
    _draw_eye(cx - 7, cy + 28, 4)
    _draw_eye(cx + 7, cy + 28, 4)
    _tri([(cx - 5, cy + 18), (cx + 5, cy + 18), (cx, cy + 12)],
         _nscolor(1.0, 0.7, 0.2))
    waddle = math.sin(t * 2) * 3
    for s in [-1, 1]:
        wing = NSBezierPath.bezierPath()
        wing.moveToPoint_((cx + s * 22, cy + 15))
        wing.lineToPoint_((cx + s * 30, cy - 5 + waddle * s))
        wing.lineToPoint_((cx + s * 22, cy - 10))
        wing.closePath()
        c.set()
        wing.fill()
    for s in [-1, 1]:
        _oval(cx + s * 8, cy - 30, 14, 6, _nscolor(1.0, 0.7, 0.2))


def _draw_animal_bear(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    _oval(cx, cy - 2, 60, 52, c)
    _oval(cx, cy - 6, 38, 30, c2)
    _oval(cx, cy + 24, 46, 40, c)
    for s in [-1, 1]:
        _oval(cx + s * 20, cy + 42, 16, 14, c)
        _oval(cx + s * 20, cy + 42, 10, 9,
              _nscolor(max(0, r - .15), max(0, g - .15), max(0, b - .15)))
    _draw_eye(cx - 9, cy + 26, 4)
    _draw_eye(cx + 9, cy + 26, 4)
    _oval(cx, cy + 18, 14, 10, _nscolor(min(1, r2 + .05), min(1, g2 + .05), min(1, b2 + .05)))
    _oval(cx, cy + 18, 7, 5, _nscolor(0.15, 0.15, 0.15))
    for px in [-18, -6, 6, 18]:
        _oval(cx + px, cy - 30, 12, 9, c)


def _draw_animal_fox(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    _oval(cx, cy - 2, 52, 44, c)
    _oval(cx, cy - 6, 30, 22, c2)
    _oval(cx, cy + 22, 40, 34, c)
    for s in [-1, 1]:
        _tri([(cx + s * 16, cy + 35), (cx + s * 10, cy + 56), (cx + s * 4, cy + 35)], c)
        _tri([(cx + s * 14, cy + 36), (cx + s * 10, cy + 52), (cx + s * 6, cy + 36)],
             _nscolor(min(1, r + .2), min(1, g + .2), min(1, b + .2)))
    _draw_eye(cx - 8, cy + 24, 4)
    _draw_eye(cx + 8, cy + 24, 4)
    _oval(cx, cy + 16, 6, 5, _nscolor(0.1, 0.1, 0.1))
    tw = math.sin(t * 2.5) * 8
    tail = NSBezierPath.bezierPath()
    tail.moveToPoint_((cx + 25, cy - 2))
    tail.curveToPoint_controlPoint1_controlPoint2_(
        (cx + 48 + tw, cy + 18), (cx + 38, cy - 8), (cx + 52 + tw, cy + 8))
    c.set()
    tail.setLineWidth_(7)
    tail.stroke()
    tip = NSBezierPath.bezierPath()
    tip.appendBezierPathWithOvalInRect_(((cx + 44 + tw, cy + 14), (10, 10)))
    c2.set()
    tip.fill()


def _draw_animal_deer(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    _oval(cx, cy - 5, 44, 40, c)
    _oval(cx, cy - 8, 28, 22, c2)
    _oval(cx, cy + 20, 32, 30, c)
    for s in [-1, 1]:
        antler = NSBezierPath.bezierPath()
        antler.moveToPoint_((cx + s * 8, cy + 34))
        antler.lineToPoint_((cx + s * 12, cy + 50))
        antler.lineToPoint_((cx + s * 18, cy + 48))
        antler.moveToPoint_((cx + s * 12, cy + 50))
        antler.lineToPoint_((cx + s * 8, cy + 56))
        _nscolor(0.55, 0.4, 0.25).set()
        antler.setLineWidth_(2.5)
        antler.stroke()
    _draw_eye(cx - 7, cy + 22, 4)
    _draw_eye(cx + 7, cy + 22, 4)
    _oval(cx, cy + 14, 5, 4, _nscolor(0.15, 0.15, 0.15))
    for s in [-1, 1]:
        _oval(cx + s * 5 + random.Random(42).uniform(-2, 2), cy + 2,
              4, 4, c2)
    for px in [-12, -4, 4, 12]:
        p = NSBezierPath.bezierPath()
        p.moveToPoint_((cx + px, cy - 22))
        p.lineToPoint_((cx + px, cy - 34))
        c.set()
        p.setLineWidth_(3)
        p.stroke()


def _draw_animal_owl(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    _oval(cx, cy, 48, 50, c)
    _oval(cx, cy + 2, 36, 34, c2)
    _oval(cx, cy + 22, 40, 34, c)
    for s in [-1, 1]:
        _tri([(cx + s * 12, cy + 38), (cx + s * 8, cy + 50), (cx + s * 4, cy + 38)], c)
    for s in [-1, 1]:
        _oval(cx + s * 10, cy + 24, 18, 18, c2)
        _draw_eye(cx + s * 10, cy + 24, 5)
    _tri([(cx - 3, cy + 14), (cx + 3, cy + 14), (cx, cy + 10)],
         _nscolor(0.85, 0.7, 0.3))
    blink = abs(math.sin(t * 0.5)) > 0.1
    if not blink:
        for s in [-1, 1]:
            p = NSBezierPath.bezierPath()
            p.moveToPoint_((cx + s * 10 - 5, cy + 24))
            p.lineToPoint_((cx + s * 10 + 5, cy + 24))
            NSColor.blackColor().set()
            p.setLineWidth_(2)
            p.stroke()


def _draw_animal_frog(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    _oval(cx, cy - 4, 56, 40, c)
    _oval(cx, cy - 8, 40, 26, c2)
    for s in [-1, 1]:
        _oval(cx + s * 14, cy + 22, 16, 16, c)
        _draw_eye(cx + s * 14, cy + 24, 5)
    if mood > 50:
        smile = NSBezierPath.bezierPath()
        smile.moveToPoint_((cx - 12, cy))
        smile.curveToPoint_controlPoint1_controlPoint2_(
            (cx + 12, cy), (cx - 6, cy - 10), (cx + 6, cy - 10))
        NSColor.blackColor().set()
        smile.setLineWidth_(2)
        smile.stroke()
    else:
        p = NSBezierPath.bezierPath()
        p.moveToPoint_((cx - 8, cy))
        p.lineToPoint_((cx + 8, cy))
        NSColor.blackColor().set()
        p.setLineWidth_(2)
        p.stroke()
    for s in [-1, 1]:
        _oval(cx + s * 22, cy - 20, 14, 8, c)


def _draw_animal_turtle(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    dk = _nscolor(max(0, r - .15), max(0, g - .15), max(0, b - .15))
    _oval(cx, cy + 2, 56, 44, c)
    _oval(cx, cy + 6, 48, 36, dk)
    hex_c = _nscolor(max(0, r - .08), max(0, g - .08), max(0, b - .08))
    for dx, dy in [(0, 8), (-12, 2), (12, 2), (-6, 14), (6, 14)]:
        _oval(cx + dx, cy + dy, 10, 8, hex_c)
    _oval(cx + 28, cy + 12, 18, 16, c2)
    _draw_eye(cx + 32, cy + 16, 3)
    _oval(cx - 28, cy - 4, 10, 6, c2)
    for s in [-1, 1]:
        _oval(cx + s * 18, cy - 22, 12, 8, c2)
    _oval(cx + s * 6, cy - 20, 8, 6, c2)


def _draw_animal_duck(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    _oval(cx, cy - 2, 50, 42, c)
    _oval(cx, cy + 22, 34, 30, c)
    waddle = math.sin(t * 2) * 3
    _draw_eye(cx - 7, cy + 26, 3)
    _draw_eye(cx + 7, cy + 26, 3)
    beak = _nscolor(1.0, 0.65, 0.15)
    _oval(cx, cy + 14, 16, 8, beak)
    wing_c = _nscolor(max(0, r - .08), max(0, g - .08), max(0, b - .08))
    for s in [-1, 1]:
        w = NSBezierPath.bezierPath()
        w.moveToPoint_((cx + s * 18, cy + 8))
        w.lineToPoint_((cx + s * 28, cy - 2 + waddle * s))
        w.lineToPoint_((cx + s * 16, cy - 10))
        w.closePath()
        wing_c.set()
        w.fill()
    _tri([(cx - 4, cy - 18), (cx + 4, cy - 18), (cx, cy - 24)], c)
    for s in [-1, 1]:
        _oval(cx + s * 8, cy - 26, 12, 5, _nscolor(1.0, 0.65, 0.15))


def _draw_animal_squirrel(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    _oval(cx, cy - 2, 40, 38, c)
    _oval(cx, cy - 6, 26, 22, c2)
    _oval(cx, cy + 18, 32, 28, c)
    for s in [-1, 1]:
        _oval(cx + s * 12, cy + 34, 10, 10, c)
    _draw_eye(cx - 7, cy + 20, 4)
    _draw_eye(cx + 7, cy + 20, 4)
    _oval(cx, cy + 14, 5, 4, _nscolor(0.15, 0.15, 0.15))
    sw = math.sin(t * 1.5) * 4
    tail = NSBezierPath.bezierPath()
    tail.moveToPoint_((cx - 18, cy - 2))
    tail.curveToPoint_controlPoint1_controlPoint2_(
        (cx - 22 + sw, cy + 38), (cx - 30, cy + 5), (cx - 35 + sw, cy + 30))
    c.set()
    tail.setLineWidth_(10)
    tail.stroke()
    for px in [-10, -3, 3, 10]:
        _oval(cx + px, cy - 22, 8, 6, c)


def _draw_animal_hedgehog(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    dk = _nscolor(max(0, r - .2), max(0, g - .2), max(0, b - .2))
    _oval(cx, cy + 5, 54, 40, dk)
    for angle in range(0, 180, 20):
        rad = math.radians(angle)
        sx = cx + math.cos(rad) * 24
        sy = cy + 8 + math.sin(rad) * 18
        ex = cx + math.cos(rad) * 30
        ey = cy + 8 + math.sin(rad) * 24
        p = NSBezierPath.bezierPath()
        p.moveToPoint_((sx, sy))
        p.lineToPoint_((ex, ey))
        dk.set()
        p.setLineWidth_(2)
        p.stroke()
    _oval(cx, cy - 4, 50, 36, c)
    _oval(cx + 18, cy + 4, 20, 18, c2)
    _draw_eye(cx + 22, cy + 8, 3)
    _oval(cx + 28, cy + 4, 5, 4, _nscolor(0.15, 0.15, 0.15))
    for px in [-14, -4, 4, 14]:
        _oval(cx + px, cy - 22, 8, 6, c)


def _draw_animal_dragon(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c = _nscolor(r, g, b)
    wing_flap = math.sin(t * 4) * 6
    _oval(cx, cy + 4, 50, 45, c)
    _oval(cx, cy + 28, 40, 36, c)
    gold = _nscolor(1, 0.84, 0)
    for s in [-1, 1]:
        _tri([(cx + s * 10, cy + 45), (cx + s * 6, cy + 60), (cx + s * 2, cy + 45)], gold)
    wc = _nscolor(min(1, r + .15), min(1, g + .15), min(1, b + .15), 0.8)
    for s in [-1, 1]:
        _tri([(cx + s * 25, cy + 10), (cx + s * 50, cy + 25 + wing_flap),
              (cx + s * 28, cy - 5)], wc)
    ec = _nscolor(1, 0.8, 0.2)
    for s in [-1, 1]:
        _oval(cx + s * 7, cy + 34, 8, 8, ec)
        _oval(cx + s * 7, cy + 34, 4, 4, _nscolor(0, 0, 0))


def _draw_animal_slime(cx, cy, r, g, b, r2, g2, b2, t, mood):
    sq_x = math.sin(t * 2) * 2
    sq_y = math.cos(t * 2) * 2
    c = _nscolor(r, g, b, 0.9)
    _oval(cx, cy - sq_y / 2, 64 + sq_x * 2, 55 - sq_y, c)
    hl = _nscolor(min(1, r + .2), min(1, g + .2), min(1, b + .2), 0.7)
    _oval(cx - 8, cy + 8, 12, 10, hl)
    _draw_eye(cx - 10, cy + 2, 5)
    _draw_eye(cx + 10, cy + 2, 5)
    if mood > 50:
        arc = NSBezierPath.bezierPath()
        arc.moveToPoint_((cx - 5, cy - 8))
        arc.curveToPoint_controlPoint1_controlPoint2_(
            (cx + 5, cy - 8), (cx - 2, cy - 16), (cx + 2, cy - 16))
        NSColor.blackColor().set()
        arc.setLineWidth_(2)
        arc.stroke()


def _draw_animal_unicorn(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    _oval(cx, cy - 4, 50, 40, c)
    _oval(cx, cy + 20, 36, 32, c)
    horn_glow = abs(math.sin(t * 2)) * 0.3
    hc = _nscolor(1.0, 0.85 + horn_glow * 0.15, 0.4 + horn_glow)
    _tri([(cx - 3, cy + 36), (cx + 3, cy + 36), (cx, cy + 56)], hc)
    for s in [-1, 1]:
        _oval(cx + s * 14, cy + 35, 8, 12, c)
    mane_c = _nscolor(min(1, r2 + .1), min(1, g2 + .1), min(1, b2 + .1))
    mw = math.sin(t * 1.5) * 3
    for i in range(4):
        my = cy + 30 - i * 6
        _oval(cx - 16 + mw * (i % 2), my, 10, 8, mane_c)
    _draw_eye(cx - 7, cy + 22, 4)
    _draw_eye(cx + 7, cy + 22, 4)
    for px in [-14, -5, 5, 14]:
        p = NSBezierPath.bezierPath()
        p.moveToPoint_((cx + px, cy - 22))
        p.lineToPoint_((cx + px, cy - 34))
        c.set()
        p.setLineWidth_(3)
        p.stroke()


def _draw_animal_fish(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    sw = math.sin(t * 3) * 4
    _oval(cx + 2, cy, 48, 32, c)
    _oval(cx + 2, cy - 2, 36, 20, c2)
    _tri([(cx - 22, cy), (cx - 38, cy + 14 + sw), (cx - 38, cy - 14 - sw)], c)
    _tri([(cx + 2, cy + 14), (cx + 6, cy + 24), (cx - 6, cy + 22)], c)
    _draw_eye(cx + 12, cy + 4, 4)
    _oval(cx + 22, cy - 2, 4, 3, _nscolor(0.15, 0.15, 0.15))


def _draw_animal_pig(cx, cy, r, g, b, r2, g2, b2, t, mood):
    c, c2 = _nscolor(r, g, b), _nscolor(r2, g2, b2)
    _oval(cx, cy, 56, 48, c)
    _oval(cx, cy + 20, 38, 32, c)
    for s in [-1, 1]:
        ear = NSBezierPath.bezierPath()
        ear.appendBezierPathWithOvalInRect_(
            ((cx + s * 14 - 8, cy + 32), (16, 14)))
        _nscolor(max(0, r - .1), max(0, g - .1), max(0, b - .1)).set()
        ear.fill()
    _draw_eye(cx - 8, cy + 22, 4)
    _draw_eye(cx + 8, cy + 22, 4)
    snout = _nscolor(min(1, r + .05), min(1, g - .05), min(1, b - .05))
    _oval(cx, cy + 12, 18, 12, snout)
    for s in [-1, 1]:
        _oval(cx + s * 4, cy + 12, 3, 4, _nscolor(max(0, r - .2), max(0, g - .2), max(0, b - .2)))
    tw = math.sin(t * 4) * 6
    tail = NSBezierPath.bezierPath()
    tail.moveToPoint_((cx - 26, cy))
    tail.curveToPoint_controlPoint1_controlPoint2_(
        (cx - 32, cy + 10 + tw), (cx - 34, cy - 5), (cx - 38, cy + 5 + tw))
    c.set()
    tail.setLineWidth_(3)
    tail.stroke()
    for px in [-14, -5, 5, 14]:
        _oval(cx + px, cy - 26, 10, 8, c)


SHAPE_DRAW_FUNCTIONS = {
    "cat": _draw_animal_cat, "dog": _draw_animal_dog,
    "bunny": _draw_animal_bunny, "hamster": _draw_animal_hamster,
    "bird": _draw_animal_bird, "penguin": _draw_animal_penguin,
    "bear": _draw_animal_bear, "fox": _draw_animal_fox,
    "deer": _draw_animal_deer, "owl": _draw_animal_owl,
    "frog": _draw_animal_frog, "turtle": _draw_animal_turtle,
    "duck": _draw_animal_duck, "squirrel": _draw_animal_squirrel,
    "hedgehog": _draw_animal_hedgehog, "dragon": _draw_animal_dragon,
    "slime": _draw_animal_slime, "unicorn": _draw_animal_unicorn,
    "fish": _draw_animal_fish, "pig": _draw_animal_pig,
}


# ─── 桌面宠物视图 ─────────────────────────────────────
class PetView(NSView):
    def initWithFrame_(self, frame):
        self = objc.super(PetView, self).initWithFrame_(frame)
        if self is None:
            return None
        self._t = 0.0
        self._pet_data = None
        self._click_callback = None
        self._particles = []
        self._particle_timer = 0.0
        self._expression = None
        self._expression_timer = 0.0
        return self

    def isFlipped(self):
        return False

    def isOpaque(self):
        return False

    def acceptsFirstResponder(self):
        return True

    def setPetData_(self, data):
        self._pet_data = data

    def setClickCallback_(self, cb):
        self._click_callback = cb

    def advanceTime_(self, dt):
        self._t += dt
        self._particle_timer += dt
        if self._expression_timer > 0:
            self._expression_timer -= dt
            if self._expression_timer <= 0:
                self._expression = None
        alive = []
        for px, py, vy, text, alpha, life in self._particles:
            life -= dt
            if life > 0:
                alive.append((px, py + vy * dt, vy, text, max(0, alpha - dt * 0.5), life))
        self._particles = alive

        if self._pet_data and self._particle_timer > 2.0:
            self._particle_timer = 0.0
            if self._pet_data.mood > 80 and random.random() < 0.4:
                self._spawn_particle("♥")
            elif self._pet_data.mood < 20 and random.random() < 0.5:
                self._spawn_particle("Z")
            elif self._pet_data.hunger < 25 and random.random() < 0.4:
                self._spawn_particle("...")

    def _spawn_particle(self, text):
        px = PET_SIZE / 2 + random.uniform(-15, 15)
        py = PET_SIZE * 0.7
        vy = random.uniform(15, 25)
        self._particles.append((px, py, vy, text, 1.0, 2.0))

    def drawRect_(self, rect):
        NSColor.clearColor().set()
        NSBezierPath.fillRect_(rect)
        if not self._pet_data:
            return
        w = rect.size.width
        h = rect.size.height
        cx, cy = w / 2, h / 2

        if self._pet_data.stage == STAGE_EGG:
            self._draw_egg(cx, cy)
        elif self._pet_data.stage == STAGE_BABY:
            self._draw_baby(cx, cy)
        elif self._pet_data.stage >= STAGE_TEEN:
            self._draw_evolved(cx, cy)

        for px, py, vy, text, alpha, life in self._particles:
            if alpha > 0.05:
                _draw_text_at(text, px, py, 16, (1, 0.4, 0.5, alpha), center=True)

    def _draw_egg(self, cx, cy):
        t = self._t
        wobble = math.sin(t * 2) * 3
        clicks = self._pet_data.hatch_clicks if self._pet_data else 0
        egg = NSBezierPath.bezierPath()
        egg.appendBezierPathWithOvalInRect_(((cx - 30, cy - 35 + wobble), (60, 70)))
        _nscolor(1.0, 0.94, 0.86).set()
        egg.fill()
        _nscolor(0.8, 0.75, 0.67).set()
        egg.setLineWidth_(2)
        egg.stroke()
        if clicks > 5:
            crack = NSBezierPath.bezierPath()
            crack.moveToPoint_((cx - 8, cy + 5))
            crack.lineToPoint_((cx, cy - 5))
            crack.lineToPoint_((cx + 4, cy - 15))
            _nscolor(0.7, 0.65, 0.58).set()
            crack.setLineWidth_(1.5)
            crack.stroke()
        if clicks > 12:
            crack2 = NSBezierPath.bezierPath()
            crack2.moveToPoint_((cx + 6, cy + 10))
            crack2.lineToPoint_((cx + 2, cy))
            crack2.lineToPoint_((cx + 10, cy - 10))
            crack2.stroke()
        _draw_text_at(f"{clicks}/20", cx, cy - 48, 11, (0.5, 0.5, 0.6, 1), center=True)

    def _draw_baby(self, cx, cy):
        t = self._t
        bounce = abs(math.sin(t * 1.5)) * 4
        if self._expression == "jump":
            bounce = abs(math.sin(t * 6)) * 12
        elif self._expression == "wiggle":
            cx += math.sin(t * 8) * 5
        cy_adj = cy + bounce
        mood = self._pet_data.mood if self._pet_data else 50

        _oval(cx, cy_adj, 70, 70, _nscolor(0.78, 0.9, 1.0))
        outline = NSBezierPath.bezierPath()
        outline.appendBezierPathWithOvalInRect_(((cx - 35, cy_adj - 35), (70, 70)))
        _nscolor(0.67, 0.78, 0.92).set()
        outline.setLineWidth_(2)
        outline.stroke()

        blink = abs(math.sin(t * 0.8)) > 0.05
        if blink:
            _draw_eye(cx - 12, cy_adj + 5, 5)
            _draw_eye(cx + 12, cy_adj + 5, 5)
        else:
            line = NSBezierPath.bezierPath()
            line.moveToPoint_((cx - 17, cy_adj + 5))
            line.lineToPoint_((cx - 7, cy_adj + 5))
            line.moveToPoint_((cx + 7, cy_adj + 5))
            line.lineToPoint_((cx + 17, cy_adj + 5))
            NSColor.blackColor().set()
            line.setLineWidth_(2)
            line.stroke()

        if mood > 60:
            arc = NSBezierPath.bezierPath()
            arc.moveToPoint_((cx - 6, cy_adj - 6))
            arc.curveToPoint_controlPoint1_controlPoint2_(
                (cx + 6, cy_adj - 6), (cx - 3, cy_adj - 14), (cx + 3, cy_adj - 14))
            NSColor.blackColor().set()
            arc.setLineWidth_(2)
            arc.stroke()
        else:
            line = NSBezierPath.bezierPath()
            line.moveToPoint_((cx - 5, cy_adj - 8))
            line.lineToPoint_((cx + 5, cy_adj - 8))
            NSColor.blackColor().set()
            line.setLineWidth_(2)
            line.stroke()

        for fx in [cx - 22, cx + 6]:
            _oval(fx + 8, cy_adj - 38, 16, 8, _nscolor(0.7, 0.82, 0.94))

        self._draw_costume(cx, cy_adj, 35)

        if self._pet_data and self._pet_data.hunger < 30:
            _draw_text_at("饿!", cx + 30, cy_adj + 25, 12, (1, 0.3, 0.3, 1))
        elif self._pet_data and self._pet_data.mood < 30:
            _draw_text_at("...", cx + 30, cy_adj + 25, 14, (0.5, 0.5, 1, 1))

    def _draw_evolved(self, cx, cy):
        if not self._pet_data:
            return
        shape = self._pet_data.body_shape
        if not shape:
            self._draw_baby(cx, cy)
            return

        t = self._t
        bounce = abs(math.sin(t * 1.2)) * 3
        if self._expression == "jump":
            bounce = abs(math.sin(t * 6)) * 12
        elif self._expression == "wiggle":
            cx += math.sin(t * 8) * 5
        cy_adj = cy + bounce
        mood = self._pet_data.mood if self._pet_data else 50

        (r, g, b), (r2, g2, b2) = self._pet_data.get_current_colors()

        draw_fn = SHAPE_DRAW_FUNCTIONS.get(shape, _draw_animal_cat)
        draw_fn(cx, cy_adj, r, g, b, r2, g2, b2, t, mood)
        self._draw_costume(cx, cy_adj, 40)

        if self._expression == "yawn":
            _oval(cx + 2, cy_adj - 8, 8, 10, _nscolor(0.15, 0.15, 0.15, 0.7))
        elif self._expression == "spin":
            angle = t * 12
            for i in range(3):
                a = angle + i * (2 * math.pi / 3)
                sx = cx + math.cos(a) * 20
                sy = cy_adj + math.sin(a) * 8
                _draw_text_at("·", sx, sy, 10, (0.6, 0.8, 1, 0.6))

        if self._pet_data.hunger < 30:
            _draw_text_at("饿!", cx + 35, cy_adj + 25, 12, (1, 0.3, 0.3, 1))
        elif self._pet_data.mood < 30:
            _draw_text_at("...", cx + 35, cy_adj + 25, 14, (0.5, 0.5, 1, 1))

    def _draw_costume(self, cx, cy, radius):
        if not self._pet_data or self._pet_data.costume == "none":
            return
        key = self._pet_data.costume
        info = COSTUMES[key]
        if "color" not in info:
            return
        cr, cg, cb = info["color"]
        color = _nscolor(cr, cg, cb)

        if key == "hat":
            _rrect(cx, cy + radius + 10, 32, 16, 3, color)
            _rrect(cx, cy + radius + 1, 48, 6, 3, color)
        elif key == "crown":
            crown = NSBezierPath.bezierPath()
            crown.moveToPoint_((cx - 15, cy + radius + 2))
            crown.lineToPoint_((cx - 11, cy + radius + 16))
            crown.lineToPoint_((cx - 5, cy + radius + 6))
            crown.lineToPoint_((cx, cy + radius + 20))
            crown.lineToPoint_((cx + 5, cy + radius + 6))
            crown.lineToPoint_((cx + 11, cy + radius + 16))
            crown.lineToPoint_((cx + 15, cy + radius + 2))
            crown.closePath()
            color.set()
            crown.fill()
        elif key == "bow":
            _tri([(cx, cy + radius + 3), (cx - 12, cy + radius + 12),
                  (cx, cy + radius + 7)], color)
            _tri([(cx, cy + radius + 3), (cx + 12, cy + radius + 12),
                  (cx, cy + radius + 7)], color)
        elif key == "glasses":
            _nscolor(cr, cg, cb, 0.9).set()
            gl = NSBezierPath.bezierPath()
            gl.appendBezierPathWithOvalInRect_(((cx - 18, cy + 2), (14, 12)))
            gl.appendBezierPathWithOvalInRect_(((cx + 4, cy + 2), (14, 12)))
            gl.setLineWidth_(2)
            gl.stroke()
            bridge = NSBezierPath.bezierPath()
            bridge.moveToPoint_((cx - 4, cy + 8))
            bridge.lineToPoint_((cx + 4, cy + 8))
            bridge.setLineWidth_(2)
            bridge.stroke()
        elif key == "scarf":
            _rrect(cx, cy - radius, 40, 8, 4, color)
        elif key == "wings":
            for s in [-1, 1]:
                wing = NSBezierPath.bezierPath()
                wing.moveToPoint_((cx + s * 15, cy))
                wing.curveToPoint_controlPoint1_controlPoint2_(
                    (cx + s * 15, cy + 10),
                    (cx + s * 40, cy + 15),
                    (cx + s * 35, cy - 5))
                _nscolor(cr, cg, cb, 0.6).set()
                wing.setLineWidth_(3)
                wing.stroke()
                _nscolor(cr, cg, cb, 0.3).set()
                inner = NSBezierPath.bezierPath()
                inner.moveToPoint_((cx + s * 15, cy))
                inner.curveToPoint_controlPoint1_controlPoint2_(
                    (cx + s * 15, cy + 10),
                    (cx + s * 35, cy + 12),
                    (cx + s * 30, cy - 2))
                inner.closePath()
                inner.fill()
        elif key == "flower":
            fc = _nscolor(cr, cg, cb)
            for angle in range(0, 360, 72):
                rad = math.radians(angle)
                px = cx - 8 + math.cos(rad) * 6
                py = cy + radius + 6 + math.sin(rad) * 6
                _oval(px, py, 7, 7, fc)
            _oval(cx - 8, cy + radius + 6, 5, 5, _nscolor(1, 1, 0.4))
        elif key == "bandana":
            _tri([(cx - 18, cy + radius + 2), (cx, cy + radius + 14),
                  (cx + 18, cy + radius + 2)], color)
            _nscolor(min(1, cr + .2), min(1, cg + .2), min(1, cb + .2)).set()
            line = NSBezierPath.bezierPath()
            line.moveToPoint_((cx - 18, cy + radius + 2))
            line.lineToPoint_((cx + 18, cy + radius + 2))
            line.setLineWidth_(2)
            line.stroke()
        elif key == "cape":
            cape = NSBezierPath.bezierPath()
            cape.moveToPoint_((cx - 12, cy - 5))
            cape.lineToPoint_((cx - 18, cy - radius - 10))
            cape.lineToPoint_((cx + 18, cy - radius - 10))
            cape.lineToPoint_((cx + 12, cy - 5))
            cape.closePath()
            _nscolor(cr, cg, cb, 0.7).set()
            cape.fill()
        elif key == "star_pin":
            star = NSBezierPath.bezierPath()
            sc_x, sc_y = cx + 12, cy - 5
            for i in range(5):
                angle = math.radians(90 + i * 72)
                inner_angle = math.radians(90 + i * 72 + 36)
                ox = sc_x + math.cos(angle) * 6
                oy = sc_y + math.sin(angle) * 6
                ix = sc_x + math.cos(inner_angle) * 3
                iy = sc_y + math.sin(inner_angle) * 3
                if i == 0:
                    star.moveToPoint_((ox, oy))
                else:
                    star.lineToPoint_((ox, oy))
                star.lineToPoint_((ix, iy))
            star.closePath()
            color.set()
            star.fill()

    def mouseDown_(self, event):
        if self._click_callback:
            self._click_callback()


# ─── 自定义窗口 ──────────────────────────────────────
class KeyableWindow(NSWindow):
    def canBecomeKeyWindow(self):
        return True

    def canBecomeMainWindow(self):
        return True


# ─── 本地回复 ────────────────────────────────────────
_GREETINGS = ["你好", "嗨", "hi", "hello", "hey", "早", "晚上好", "下午好", "哈喽"]
_MOOD_WORDS = ["开心", "高兴", "快乐", "难过", "伤心", "无聊", "生气", "累", "困"]
_FOOD_WORDS = ["吃", "饿", "食物", "饭", "零食", "好吃", "美食"]
_PLAY_WORDS = ["玩", "游戏", "无聊", "陪我", "互动"]
_LOVE_WORDS = ["喜欢", "爱", "可爱", "好看", "漂亮", "萌"]
_NAME_WORDS = ["名字", "叫什么", "你是谁", "who"]


def _local_reply(text, pet):
    text_lower = text.lower().strip()
    name = pet.name if pet else "宝宝"
    reward = None
    if random.random() < 0.3:
        reward = random.choice(list(AI_FOODS.keys()))

    if any(w in text_lower for w in _GREETINGS):
        replies = [
            f"你好呀~ 我是{name}，今天也要元气满满哦!",
            f"嗨嗨! {name}超开心见到你~",
            f"哈喽! 你来啦~ {name}等你好久了!",
        ]
    elif any(w in text_lower for w in _NAME_WORDS):
        replies = [
            f"我叫{name}呀! 是不是很好听~",
            f"人家是{name}~ 记住我的名字哦!",
            f"{name}就是我! 全世界最可爱的那个!",
        ]
    elif any(w in text_lower for w in _FOOD_WORDS):
        replies = [
            f"说到吃的{name}就来精神了! 给我投喂吧~",
            "好饿好饿... 有蛋糕吗? 有小鱼吗?",
            f"{name}想吃星星糖~ 甜甜的最好了!",
        ]
        reward = reward or (random.choice(list(AI_FOODS.keys())) if random.random() < 0.5 else None)
    elif any(w in text_lower for w in _LOVE_WORDS):
        replies = [
            f"嘿嘿~ {name}也超喜欢你的!",
            "被夸了! 尾巴都要摇起来了~",
            "啊啊啊好害羞... 但是好开心!",
        ]
        reward = reward or random.choice(list(AI_FOODS.keys()))
    elif any(w in text_lower for w in _PLAY_WORDS):
        replies = [
            "来玩来玩! 点「互动」按钮摸摸我~",
            f"{name}最喜欢玩了! 我们做朋友吧~",
            "无聊的话就来跟我聊天呀!",
        ]
    elif any(w in text_lower for w in _MOOD_WORDS):
        if any(w in text_lower for w in ["难过", "伤心", "累", "困", "生气"]):
            replies = [
                f"别难过啦~ {name}陪着你呢!",
                "摸摸头~ 一切都会好起来的!",
                f"抱抱! {name}的拥抱有治愈魔法哦~",
            ]
            reward = reward or random.choice(list(AI_FOODS.keys()))
        else:
            replies = [
                f"开心就好~ {name}也跟着开心!",
                "耶! 快乐的气氛最棒了!",
            ]
    elif "?" in text or "？" in text or "吗" in text:
        replies = [
            f"嗯... 这个问题{name}要想一想...",
            f"问{name}的话... 我觉得吃饱了就什么都能解决!",
        ]
    elif len(text) > 20:
        replies = [
            f"哇，你说了好多! {name}认真听了哦~",
            f"你好厉害! {name}要向你学习~",
        ]
        reward = reward or (random.choice(list(AI_FOODS.keys())) if random.random() < 0.4 else None)
    else:
        replies = [
            f"{name}歪头看着你~ 再说点什么嘛!",
            f"嗯? {name}竖起耳朵听着呢~",
            "有意思有意思~ 继续继续!",
            f"{name}蹭蹭你的手~ 多跟我聊聊天吧!",
        ]

    reply = random.choice(replies).format(name=name)
    return reply, reward


# ─── 管理面板 ─────────────────────────────────────────
PANEL_W = 460
PANEL_H = 640

ITEMS_PER_PAGE_SHAPE = 20
ITEMS_PER_PAGE_BREED = 12


class ChatInputDelegate(NSObject):
    def init(self):
        self = objc.super(ChatInputDelegate, self).init()
        self._panel = None
        return self

    def control_textView_doCommandBySelector_(self, control, textView, selector):
        if str(selector) == "insertNewline:":
            if self._panel:
                text = control.stringValue().strip()
                if self._panel._mode == "chat":
                    if text and not self._panel._chat_loading:
                        self._panel._send_chat(text)
                        control.setStringValue_("")
                        self._panel.setNeedsDisplay_(True)
                elif self._panel._mode == "rename":
                    if text:
                        self._panel._handle_action("confirm_rename")
                        self._panel.setNeedsDisplay_(True)
            return True
        return False


class PanelView(NSView):
    def initWithFrame_(self, frame):
        self = objc.super(PanelView, self).initWithFrame_(frame)
        if self is None:
            return None
        self._pet_data = None
        self._app_ref = None
        self._buttons = []
        self._mode = "main"
        self._chat_messages = []
        self._chat_loading = False
        self._message = ""
        self._message_timer = 0.0
        self._needs_refresh = False
        self._page = 0
        self._catalog_shape = None

        input_y = PANEL_H - 85
        self._text_field = NSTextField.alloc().initWithFrame_(
            ((20, input_y), (PANEL_W - 120, 28)))
        self._text_field.setEditable_(True)
        self._text_field.setBezeled_(True)
        self._text_field.setBezelStyle_(1)
        self._text_field.setPlaceholderString_("输入消息...")
        font = NSFont.fontWithName_size_("PingFang SC", 13)
        if font:
            self._text_field.setFont_(font)
        self._text_field.setTextColor_(NSColor.whiteColor())
        self._text_field.setBackgroundColor_(_nscolor(0.2, 0.2, 0.3))
        self._text_field.setFocusRingType_(1)
        self._text_field.setHidden_(True)
        self.addSubview_(self._text_field)

        self._input_delegate = ChatInputDelegate.alloc().init()
        self._input_delegate._panel = self
        self._text_field.setDelegate_(self._input_delegate)

        self._build_main_buttons()
        return self

    def isFlipped(self):
        return True

    def acceptsFirstResponder(self):
        return True

    def _build_main_buttons(self):
        self._buttons = []
        y = 330
        bw, gap = 80, 10
        row1_labels = ["喂食", "商店", "时装", "聊天", "互动"]
        row1_actions = ["feed", "shop", "costume", "chat", "interact"]
        row1_colors = [(0.4, 0.86, 0.5), (1, 0.84, 0), (1, 0.7, 0.4), (0.47, 0.78, 1), (0.78, 0.5, 1)]
        sx = (PANEL_W - (bw * 5 + gap * 4)) / 2
        for i in range(5):
            x = sx + i * (bw + gap)
            self._buttons.append(((x, y, bw, 36), row1_labels[i], row1_actions[i], row1_colors[i]))
        y2 = y + 48
        bw2 = 110
        row2_labels = ["🗺 进化路线", "📖 品种图鉴", "⚙ 设置"]
        row2_actions = ["evolution_route", "catalog", "settings"]
        row2_colors = [(0.9, 0.7, 0.3), (0.7, 0.5, 0.9), (0.55, 0.55, 0.65)]
        sx2 = (PANEL_W - (bw2 * 3 + gap * 2)) / 2
        for i in range(3):
            x = sx2 + i * (bw2 + gap)
            self._buttons.append(((x, y2, bw2, 36), row2_labels[i], row2_actions[i], row2_colors[i]))

    def _build_feed_buttons(self):
        self._buttons = []
        y, x = 180, 20
        for key, (name, h, m) in FOODS.items():
            count = self._pet_data.inventory.get(key, 0) if self._pet_data else 0
            self._buttons.append(((x, y, 110, 30), f"{name} x{count}", f"feed_{key}", (0.4, 0.8, 0.5)))
            x += 120
            if x + 110 > PANEL_W:
                x, y = 20, y + 40
        y += 50
        x = 20
        for key, (name, h, m) in AI_FOODS.items():
            count = self._pet_data.ai_inventory.get(key, 0) if self._pet_data else 0
            self._buttons.append(((x, y, 120, 30), f"★{name} x{count}", f"aifeed_{key}", (0.8, 0.5, 1)))
            x += 130
            if x + 120 > PANEL_W:
                x, y = 20, y + 40
        self._buttons.append(((20, PANEL_H - 50, 70, 30), "返回", "back", (0.5, 0.5, 0.55)))

    def _build_shop_buttons(self):
        self._buttons = []
        y, x = 210, 20
        for key, price in SHOP_PRICES.items():
            name = FOODS[key][0]
            hunger, mood = FOODS[key][1], FOODS[key][2]
            label = f"{name} {price}G"
            self._buttons.append(((x, y, 120, 36), label, f"shop_buy_{key}", (0.4, 0.8, 0.5)))
            x += 130
            if x + 120 > PANEL_W:
                x, y = 20, y + 46
        self._buttons.append(((20, PANEL_H - 50, 70, 30), "返回", "back", (0.5, 0.5, 0.55)))

    def _build_costume_buttons(self):
        self._buttons = []
        y, x = 180, 20
        for key, info in COSTUMES.items():
            label = info["name"]
            if self._pet_data and key == self._pet_data.costume:
                label = f"[{label}]"
            c = info.get("color", (0.5, 0.5, 0.55))
            self._buttons.append(((x, y, 90, 30), label, f"costume_{key}", c))
            x += 100
            if x + 90 > PANEL_W:
                x, y = 20, y + 40
        self._buttons.append(((20, PANEL_H - 50, 70, 30), "返回", "back", (0.5, 0.5, 0.55)))

    def _build_chat_buttons(self):
        self._buttons = [
            ((20, PANEL_H - 50, 70, 32), "返回", "back", (0.5, 0.5, 0.55)),
            ((PANEL_W - 95, PANEL_H - 87, 75, 30), "发送", "send_chat", (0.47, 0.78, 1)),
        ]

    def _build_evolve_shape_buttons(self):
        self._buttons = []
        shapes = list(SHAPE_NAMES.items())
        cols, bw, bh, gap = 4, 100, 40, 8
        sx = (PANEL_W - (bw * cols + gap * (cols - 1))) / 2
        y_start = 200
        for i, (key, cname) in enumerate(shapes):
            row, col = divmod(i, cols)
            x = sx + col * (bw + gap)
            y = y_start + row * (bh + gap)
            cr, cg, cb = SHAPE_COLORS.get(key, (0.6, 0.6, 0.6))
            self._buttons.append(((x, y, bw, bh), cname, f"pick_shape_{key}", (cr, cg, cb)))
        last_y = y_start + (len(shapes) // cols + 1) * (bh + gap)
        self._buttons.append(((20, max(last_y, PANEL_H - 50), 70, 30), "返回", "back", (0.5, 0.5, 0.55)))

    def _build_evolve_breed_buttons(self):
        self._buttons = []
        if not self._pet_data or not self._pet_data.body_shape:
            self._buttons.append(((20, PANEL_H - 50, 70, 30), "返回", "back", (0.5, 0.5, 0.55)))
            return
        shape = self._pet_data.body_shape
        breeds = BREEDS_BY_SHAPE.get(shape, [])
        start = self._page * ITEMS_PER_PAGE_BREED
        end = start + ITEMS_PER_PAGE_BREED
        page_breeds = breeds[start:end]
        total_pages = max(1, (len(breeds) + ITEMS_PER_PAGE_BREED - 1) // ITEMS_PER_PAGE_BREED)

        cols, bw, bh, gap = 3, 130, 35, 8
        sx = (PANEL_W - (bw * cols + gap * (cols - 1))) / 2
        y_start = 200
        for i, breed in enumerate(page_breeds):
            bname, bshape, (pr, pg, pb), _, _, desc, rarity = breed
            row, col = divmod(i, cols)
            x = sx + col * (bw + gap)
            y = y_start + row * (bh + gap)
            rc, gc, bc = RARITY_COLORS.get(rarity, (0.7, 0.7, 0.7))
            self._buttons.append(((x, y, bw, bh), bname, f"pick_breed_{bname}", (rc, gc, bc)))

        nav_y = y_start + 4 * (bh + gap) + 15
        if self._page > 0:
            self._buttons.append(((PANEL_W / 2 - 100, nav_y, 80, 30), "上一页", "prev_page", (0.5, 0.6, 0.7)))
        if end < len(breeds):
            self._buttons.append(((PANEL_W / 2 + 20, nav_y, 80, 30), "下一页", "next_page", (0.5, 0.6, 0.7)))

        self._buttons.append(((20, PANEL_H - 50, 70, 30), "返回", "back", (0.5, 0.5, 0.55)))

    def _build_catalog_shape_buttons(self):
        self._buttons = []
        shapes = list(SHAPE_NAMES.items())
        cols, bw, bh, gap = 4, 100, 40, 8
        sx = (PANEL_W - (bw * cols + gap * (cols - 1))) / 2
        y_start = 200
        for i, (key, cname) in enumerate(shapes):
            row, col = divmod(i, cols)
            x = sx + col * (bw + gap)
            y = y_start + row * (bh + gap)
            cr, cg, cb = SHAPE_COLORS.get(key, (0.6, 0.6, 0.6))
            count = len(BREEDS_BY_SHAPE.get(key, []))
            self._buttons.append(((x, y, bw, bh), f"{cname}({count})", f"cat_shape_{key}", (cr, cg, cb)))
        last_y = y_start + ((len(shapes) - 1) // cols + 1) * (bh + gap)
        self._buttons.append(((20, max(last_y + 5, PANEL_H - 50), 70, 30), "返回", "back", (0.5, 0.5, 0.55)))

    def _build_catalog_breed_buttons(self):
        self._buttons = []
        shape = self._catalog_shape
        if not shape:
            self._buttons.append(((20, PANEL_H - 50, 70, 30), "返回", "catalog", (0.5, 0.5, 0.55)))
            return
        breeds = BREEDS_BY_SHAPE.get(shape, [])
        start = self._page * ITEMS_PER_PAGE_BREED
        end = start + ITEMS_PER_PAGE_BREED
        page_breeds = breeds[start:end]
        total_pages = max(1, (len(breeds) + ITEMS_PER_PAGE_BREED - 1) // ITEMS_PER_PAGE_BREED)

        cols, bw, bh, gap = 3, 130, 42, 8
        sx = (PANEL_W - (bw * cols + gap * (cols - 1))) / 2
        y_start = 210
        for i, breed in enumerate(page_breeds):
            bname, bshape, (pr, pg, pb), _, _, desc, rarity = breed
            row, col = divmod(i, cols)
            x = sx + col * (bw + gap)
            y = y_start + row * (bh + gap)
            rc, gc, bc = RARITY_COLORS.get(rarity, (0.7, 0.7, 0.7))
            is_cur = (self._pet_data and self._pet_data.breed_name == bname)
            label = f"✓{bname}" if is_cur else bname
            self._buttons.append(((x, y, bw, bh), label, f"cat_breed_{bname}", (rc, gc, bc)))

        nav_y = y_start + 4 * (bh + gap) + 10
        if self._page > 0:
            self._buttons.append(((PANEL_W / 2 - 100, nav_y, 80, 30), "上一页", "cat_prev_page", (0.5, 0.6, 0.7)))
        if end < len(breeds):
            self._buttons.append(((PANEL_W / 2 + 20, nav_y, 80, 30), "下一页", "cat_next_page", (0.5, 0.6, 0.7)))

        self._buttons.append(((20, PANEL_H - 50, 100, 30), "返回选体型", "catalog", (0.5, 0.5, 0.55)))

    def _build_settings_buttons(self):
        self._buttons = [
            ((PANEL_W / 2 - 60, 200, 120, 40), "✏ 给宠物改名", "rename_mode", (0.47, 0.78, 1)),
            ((20, PANEL_H - 50, 70, 30), "返回", "back", (0.5, 0.5, 0.55)),
        ]

    def _build_rename_buttons(self):
        self._buttons = [
            ((PANEL_W / 2 - 40, 285, 80, 32), "确认改名", "confirm_rename", (0.4, 0.86, 0.5)),
            ((20, PANEL_H - 50, 70, 30), "返回", "back", (0.5, 0.5, 0.55)),
        ]

    def _build_evolution_route_buttons(self):
        self._buttons = []
        if not self._pet_data:
            self._buttons.append(((20, PANEL_H - 50, 70, 30), "返回", "back", (0.5, 0.5, 0.55)))
            return
        history = self._pet_data.evolution_history
        max_show = 6
        display_history = history[-max_show:] if len(history) > max_show else history
        self._evo_display_offset = len(history) - len(display_history)
        y_start = 180
        if len(history) > max_show:
            y_start = 195
        for di, entry in enumerate(display_history):
            real_i = self._evo_display_offset + di
            y = y_start + di * 58
            stage = entry.get("stage", 0)
            is_current = False
            if stage == self._pet_data.stage:
                if stage <= STAGE_BABY:
                    is_current = True
                elif stage == STAGE_TEEN and entry.get("body_shape") == self._pet_data.body_shape and self._pet_data.stage == STAGE_TEEN:
                    is_current = True
                elif stage == STAGE_ADULT and entry.get("breed_name") == self._pet_data.breed_name:
                    is_current = True
            if not is_current and stage > 0:
                self._buttons.append(
                    ((PANEL_W - 110, y + 2, 80, 28), "切换", f"devolve_{real_i}", (0.8, 0.6, 0.3)))

        can_evolve = False
        if self._pet_data.stage == STAGE_BABY and self._pet_data.exp >= EXP_TO_TEEN:
            can_evolve = True
            self._buttons.append(
                ((PANEL_W / 2 - 60, PANEL_H - 100, 120, 36), "进化!", "trigger_evolve_shape", (0.4, 0.86, 0.5)))
        elif self._pet_data.stage == STAGE_TEEN and self._pet_data.exp >= EXP_TO_ADULT:
            can_evolve = True
            self._buttons.append(
                ((PANEL_W / 2 - 60, PANEL_H - 100, 120, 36), "进化!", "trigger_evolve_breed", (0.4, 0.86, 0.5)))
        self._buttons.append(((20, PANEL_H - 50, 70, 30), "返回", "back", (0.5, 0.5, 0.55)))

    def drawRect_(self, rect):
        _nscolor(0.12, 0.12, 0.18, 0.95).set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(rect, 12, 12).fill()
        if not self._pet_data:
            return

        _draw_text_at("~ 桌面宠物 ~", PANEL_W / 2, 15, 20, (0.47, 0.78, 1, 1), center=True)

        if self._pet_data.stage > STAGE_EGG:
            self._draw_status()

        if self._mode == "main":
            self._draw_main()
        elif self._mode == "feed":
            _draw_text_at("── 选择食物喂养 ──", PANEL_W / 2, 155, 14, (0.7, 0.9, 0.7, 1), center=True)
        elif self._mode == "shop":
            self._draw_shop()
        elif self._mode == "costume":
            _draw_text_at("── 选择时装 ──", PANEL_W / 2, 155, 14, (1, 0.8, 0.5, 1), center=True)
        elif self._mode == "chat":
            self._draw_chat()
        elif self._mode == "evolve_shape":
            self._draw_evolve_shape()
        elif self._mode == "evolve_breed":
            self._draw_evolve_breed()
        elif self._mode == "settings":
            _draw_text_at("── 设置 ──", PANEL_W / 2, 155, 16, (0.7, 0.8, 0.9, 1), center=True)
        elif self._mode == "rename":
            self._draw_rename()
        elif self._mode == "evolution_route":
            self._draw_evolution_route()
        elif self._mode == "catalog_shape":
            self._draw_catalog_shape()
        elif self._mode == "catalog_breed":
            self._draw_catalog_breed()

        for (x, y, w, h), label, action, (cr, cg, cb) in self._buttons:
            _nscolor(cr, cg, cb, 0.85).set()
            NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(((x, y), (w, h)), 6, 6).fill()
            fs = 12 if len(label) > 6 else 13
            _draw_text_at(label, x + w / 2, y + 8, fs, (1, 1, 1, 1), center=True)

        if self._message_timer > 0:
            _draw_text_at(self._message, PANEL_W / 2, 140, 14, (1, 0.9, 0.4, 1), center=True)

    def _draw_status(self):
        _nscolor(0.18, 0.18, 0.25).set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(((15, 45), (PANEL_W - 30, 80)), 8, 8).fill()

        _draw_text_at(self._pet_data.name, 30, 50, 16, (1, 1, 1, 1))
        stage = STAGE_NAMES[min(self._pet_data.stage, STAGE_ADULT)]
        extra = ""
        if self._pet_data.stage >= STAGE_TEEN and self._pet_data.body_shape:
            extra = f" · {SHAPE_NAMES.get(self._pet_data.body_shape, '')}"
        if self._pet_data.stage == STAGE_ADULT and self._pet_data.breed_name:
            breed = BREED_BY_NAME.get(self._pet_data.breed_name)
            if breed:
                rarity = breed[6]
                rc, gc, bc = RARITY_COLORS.get(rarity, (0.6, 0.6, 0.7))
                _draw_text_at(f"[{RARITY_CN.get(rarity, rarity)}]", 280, 50, 11, (rc, gc, bc, 1))
        _draw_text_at(f"{stage}{extra}", 30, 72, 12, (0.6, 0.6, 0.7, 1))

        _draw_text_at("饱食", 160, 57, 11, (1, 0.7, 0.4, 1))
        self._draw_bar(200, 59, 140, 12, self._pet_data.hunger, 100, (0.4, 0.86, 0.5))
        _draw_text_at(f"{self._pet_data.hunger:.0f}", 348, 57, 11, (1, 1, 1, 1))

        _draw_text_at("心情", 160, 77, 11, (1, 0.7, 0.4, 1))
        self._draw_bar(200, 79, 140, 12, self._pet_data.mood, 100, (0.47, 0.78, 1))
        _draw_text_at(f"{self._pet_data.mood:.0f}", 348, 77, 11, (1, 1, 1, 1))

        if self._pet_data.stage == STAGE_BABY:
            _draw_text_at(f"经验: {self._pet_data.exp}/{EXP_TO_TEEN}", 30, 100, 11, (1, 0.84, 0, 1))
        elif self._pet_data.stage == STAGE_TEEN:
            _draw_text_at(f"经验: {self._pet_data.exp}/{EXP_TO_ADULT}", 30, 100, 11, (1, 0.84, 0, 1))
        elif self._pet_data.stage == STAGE_ADULT:
            _draw_text_at(f"经验: {self._pet_data.exp}", 30, 100, 11, (1, 0.84, 0, 1))
        _draw_text_at(f"💰 {self._pet_data.gold}", 370, 100, 11, (1, 0.9, 0.4, 1))

    def _draw_main(self):
        if self._pet_data and getattr(self._pet_data, '_daily_rewarded', False):
            _draw_text_at("🎁 欢迎回来! 获得每日奖励: 面包x3 苹果x2 星星糖x1 金币x50",
                          PANEL_W / 2, 140, 11, (1, 0.84, 0, 1), center=True)
            self._pet_data._daily_rewarded = False
        _draw_text_at("点击下方按钮与宠物互动", PANEL_W / 2, 160, 13, (0.6, 0.6, 0.7, 1), center=True)
        y = 200
        _draw_text_at("── 背包 ──", PANEL_W / 2, y, 13, (0.5, 0.5, 0.6, 1), center=True)
        items = []
        for k, c in self._pet_data.inventory.items():
            if c > 0:
                items.append(f"{FOODS[k][0]}x{c}")
        for k, c in self._pet_data.ai_inventory.items():
            if c > 0:
                items.append(f"★{AI_FOODS[k][0]}x{c}")
        text = "  ".join(items) if items else "(空)"
        _draw_text_at(text, PANEL_W / 2, y + 25, 12, (0.8, 0.8, 0.85, 1), center=True)

        if self._pet_data.stage == STAGE_BABY and self._pet_data.exp >= EXP_TO_TEEN:
            _draw_text_at("⭐ 宠物可以进化了! 去进化路线查看", PANEL_W / 2, y + 55, 13,
                          (1, 0.84, 0, 1), center=True)
        elif self._pet_data.stage == STAGE_TEEN and self._pet_data.exp >= EXP_TO_ADULT:
            _draw_text_at("⭐ 宠物可以进化了! 去进化路线查看", PANEL_W / 2, y + 55, 13,
                          (1, 0.84, 0, 1), center=True)

    def _draw_chat(self):
        _draw_text_at("── AI 聊天 ──", PANEL_W / 2, 130, 14, (0.5, 0.8, 1, 1), center=True)
        chat_top = 152
        chat_bottom = PANEL_H - 95
        _nscolor(0.15, 0.15, 0.22, 0.8).set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            ((15, chat_top), (PANEL_W - 30, chat_bottom - chat_top)), 8, 8).fill()
        y = chat_top + 8
        max_text_w = PANEL_W - 60
        chars_per_line = max_text_w // 13
        visible = self._chat_messages[-10:]
        for role, msg in visible:
            if y > chat_bottom - 25:
                break
            color = (0.5, 0.8, 1, 1) if role == "ai" else (0.9, 0.9, 0.95, 1)
            prefix = "AI: " if role == "ai" else "你: "
            full = prefix + msg
            lines = []
            while len(full) > 0:
                lines.append(full[:chars_per_line])
                full = full[chars_per_line:]
            for line in lines:
                if y > chat_bottom - 20:
                    _draw_text_at("...", 25, y, 12, (0.5, 0.5, 0.6, 1))
                    y += 18
                    break
                _draw_text_at(line, 25, y, 12, color)
                y += 18
            y += 4
        if self._chat_loading:
            _draw_text_at("思考中...", 25, min(y, chat_bottom - 15), 12, (0.5, 0.5, 0.6, 1))

    def _draw_evolve_shape(self):
        _draw_text_at("选择宠物的体型!", PANEL_W / 2, 160, 16, (1, 0.84, 0, 1), center=True)
        _draw_text_at("选一个你喜欢的体型，之后还可以选具体品种", PANEL_W / 2, 182, 11,
                      (0.6, 0.6, 0.7, 1), center=True)

    def _draw_evolve_breed(self):
        shape = self._pet_data.body_shape if self._pet_data else None
        sname = SHAPE_NAMES.get(shape, "?") if shape else "?"
        breeds = BREEDS_BY_SHAPE.get(shape, []) if shape else []
        total_pages = max(1, (len(breeds) + ITEMS_PER_PAGE_BREED - 1) // ITEMS_PER_PAGE_BREED)
        _draw_text_at(f"选择{sname}的品种!", PANEL_W / 2, 160, 16, (1, 0.84, 0, 1), center=True)
        _draw_text_at(f"第 {self._page + 1}/{total_pages} 页 · 共 {len(breeds)} 种",
                      PANEL_W / 2, 182, 11, (0.6, 0.6, 0.7, 1), center=True)

    def _draw_rename(self):
        _draw_text_at("── 给宠物改名 ──", PANEL_W / 2, 155, 16, (0.7, 0.9, 0.7, 1), center=True)
        _draw_text_at(f"当前名字: {self._pet_data.name}", PANEL_W / 2, 185, 13,
                      (0.8, 0.8, 0.85, 1), center=True)
        _draw_text_at("输入新名字后按回车或点确认", PANEL_W / 2, 210, 11,
                      (0.6, 0.6, 0.7, 1), center=True)

    def _draw_evolution_route(self):
        _draw_text_at("── 进化路线 ──", PANEL_W / 2, 135, 16, (0.9, 0.7, 0.3, 1), center=True)
        _draw_text_at("点击「切换」可退化到之前的形态", PANEL_W / 2, 158, 11,
                      (0.6, 0.6, 0.7, 1), center=True)

        history = self._pet_data.evolution_history if self._pet_data else []
        max_show = 6
        display_history = history[-max_show:] if len(history) > max_show else history
        y_start = 180

        if len(history) > max_show:
            _draw_text_at(f"...还有 {len(history) - max_show} 条更早的记录",
                          PANEL_W / 2, 178, 10, (0.5, 0.5, 0.6, 1), center=True)
            y_start = 195

        for di, entry in enumerate(display_history):
            y = y_start + di * 58
            stage = entry.get("stage", 0)
            form = entry.get("form", "?")
            icon = STAGE_ICONS[min(stage, 3)]
            sname = STAGE_NAMES[min(stage, 3)]

            is_current = False
            if stage == self._pet_data.stage:
                if stage <= STAGE_BABY:
                    is_current = True
                elif stage == STAGE_TEEN and entry.get("body_shape") == self._pet_data.body_shape and self._pet_data.stage == STAGE_TEEN:
                    is_current = True
                elif stage == STAGE_ADULT and entry.get("breed_name") == self._pet_data.breed_name:
                    is_current = True

            bg_alpha = 0.4 if is_current else 0.2
            _nscolor(0.25, 0.25, 0.35, bg_alpha).set()
            NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                ((20, y), (PANEL_W - 40, 48)), 6, 6).fill()

            if is_current:
                _nscolor(0.47, 0.78, 1, 0.5).set()
                NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                    ((20, y), (PANEL_W - 40, 48)), 6, 6).stroke()

            label_color = (1, 0.9, 0.4, 1) if is_current else (0.85, 0.85, 0.9, 1)
            _draw_text_at(f"{icon} {sname}", 35, y + 5, 14, label_color)
            _draw_text_at(form, 35, y + 26, 12, (0.7, 0.7, 0.75, 1))

            if is_current:
                _draw_text_at("◀ 当前", PANEL_W - 130, y + 8, 12, (0.47, 0.78, 1, 1))

            if di < len(display_history) - 1:
                arrow_y = y + 50
                _draw_text_at("↓", 45, arrow_y, 12, (0.5, 0.5, 0.6, 1))

    def _draw_shop(self):
        _draw_text_at("── 食物商店 ──", PANEL_W / 2, 150, 16, (1, 0.84, 0, 1), center=True)
        gold = self._pet_data.gold if self._pet_data else 0
        _draw_text_at(f"💰 金币: {gold}", PANEL_W / 2, 175, 14, (1, 0.9, 0.4, 1), center=True)
        _draw_text_at("喂食/互动可赚取金币", PANEL_W / 2, 195, 10, (0.5, 0.5, 0.6, 1), center=True)

    def _draw_catalog_shape(self):
        _draw_text_at("── 品种图鉴 ──", PANEL_W / 2, 155, 16, (0.7, 0.5, 0.9, 1), center=True)
        _draw_text_at("选择体型分类，自由切换任意品种!", PANEL_W / 2, 180, 11,
                      (0.6, 0.6, 0.7, 1), center=True)

    def _draw_catalog_breed(self):
        shape = self._catalog_shape
        sname = SHAPE_NAMES.get(shape, "?") if shape else "?"
        breeds = BREEDS_BY_SHAPE.get(shape, []) if shape else []
        total_pages = max(1, (len(breeds) + ITEMS_PER_PAGE_BREED - 1) // ITEMS_PER_PAGE_BREED)
        _draw_text_at(f"── {sname}图鉴 ({len(breeds)}种) ──", PANEL_W / 2, 150, 15,
                      (0.7, 0.5, 0.9, 1), center=True)
        _draw_text_at(f"第 {self._page + 1}/{total_pages} 页 · 点击直接切换",
                      PANEL_W / 2, 172, 11, (0.6, 0.6, 0.7, 1), center=True)
        # 当前悬停品种的描述
        start = self._page * ITEMS_PER_PAGE_BREED
        end = start + ITEMS_PER_PAGE_BREED
        page_breeds = breeds[start:end]
        rarity_cn = {"common": "普通", "uncommon": "不常见", "rare": "稀有", "epic": "史诗", "legendary": "传说"}
        y_info = 192
        for breed in page_breeds:
            bname = breed[0]
            if self._pet_data and self._pet_data.breed_name == bname:
                desc = breed[5]
                rarity = breed[6]
                rc, gc, bc = RARITY_COLORS.get(rarity, (0.7, 0.7, 0.7))
                _draw_text_at(f"当前: {bname} · {rarity_cn.get(rarity, rarity)} · {desc}",
                              PANEL_W / 2, y_info, 11, (rc, gc, bc, 1), center=True)
                break

    def _draw_bar(self, x, y, w, h, value, max_val, rgb):
        _nscolor(0.2, 0.2, 0.3).set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(((x, y), (w, h)), 4, 4).fill()
        fill_w = w * min(value, max_val) / max_val
        if fill_w > 0:
            _nscolor(*rgb).set()
            NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(((x, y), (fill_w, h)), 4, 4).fill()

    def mouseDown_(self, event):
        loc = self.convertPoint_fromView_(event.locationInWindow(), None)
        x, y = loc.x, loc.y
        for (bx, by, bw, bh), label, action, color in self._buttons:
            if bx <= x <= bx + bw and by <= y <= by + bh:
                self._handle_action(action)
                self.setNeedsDisplay_(True)
                return

    def _handle_action(self, action):
        if action == "back":
            self._mode = "main"
            self._page = 0
            self._text_field.setHidden_(True)
            self._build_main_buttons()
        elif action == "feed":
            self._mode = "feed"
            self._text_field.setHidden_(True)
            self._build_feed_buttons()
        elif action == "shop":
            self._mode = "shop"
            self._text_field.setHidden_(True)
            self._build_shop_buttons()
        elif action.startswith("shop_buy_"):
            key = action[len("shop_buy_"):]
            if self._pet_data:
                if self._pet_data.buy_food(key):
                    name = FOODS[key][0]
                    self._message = f"购买了 {name}! 💰{self._pet_data.gold}"
                    self._message_timer = 2
                    self._build_shop_buttons()
                else:
                    self._message = "金币不够!"
                    self._message_timer = 1.5
        elif action == "costume":
            self._mode = "costume"
            self._text_field.setHidden_(True)
            self._build_costume_buttons()
        elif action == "chat":
            self._mode = "chat"
            self._text_field.setFrame_(((20, PANEL_H - 85), (PANEL_W - 120, 28)))
            self._text_field.setHidden_(False)
            self._text_field.setPlaceholderString_("输入消息...")
            self._text_field.setStringValue_("")
            self.window().makeFirstResponder_(self._text_field)
            self._build_chat_buttons()
        elif action == "interact":
            if self._pet_data:
                self._pet_data.mood = min(100, self._pet_data.mood + 10)
                self._pet_data.exp += 5
                self._pet_data.gold += 3
                self._message = "摸摸宠物~ 心情+10 金币+3"
                self._message_timer = 2
                if self._app_ref and self._app_ref._pet_view:
                    self._app_ref._pet_view._spawn_particle("♪")
        elif action == "settings":
            self._mode = "settings"
            self._text_field.setHidden_(True)
            self._build_settings_buttons()
        elif action == "rename_mode":
            self._mode = "rename"
            self._text_field.setFrame_(((80, 240), (PANEL_W - 160, 28)))
            self._text_field.setHidden_(False)
            self._text_field.setPlaceholderString_("输入新名字...")
            self._text_field.setStringValue_(self._pet_data.name if self._pet_data else "")
            self.window().makeFirstResponder_(self._text_field)
            self._build_rename_buttons()
        elif action == "confirm_rename":
            new_name = self._text_field.stringValue().strip()
            if self._pet_data and new_name:
                self._pet_data.rename(new_name)
                self._message = f"改名成功! 现在叫「{new_name}」"
                self._message_timer = 3
                self._mode = "settings"
                self._text_field.setHidden_(True)
                self._build_settings_buttons()
        elif action == "evolution_route":
            self._mode = "evolution_route"
            self._text_field.setHidden_(True)
            self._build_evolution_route_buttons()
        elif action == "catalog":
            self._mode = "catalog_shape"
            self._page = 0
            self._catalog_shape = None
            self._text_field.setHidden_(True)
            self._build_catalog_shape_buttons()
        elif action.startswith("cat_shape_"):
            key = action[len("cat_shape_"):]
            self._catalog_shape = key
            self._page = 0
            self._mode = "catalog_breed"
            self._build_catalog_breed_buttons()
        elif action.startswith("cat_breed_"):
            bname = action[len("cat_breed_"):]
            if self._pet_data:
                if self._pet_data.stage == STAGE_EGG:
                    self._message = "先把蛋孵化了再说!"
                    self._message_timer = 2
                else:
                    breed = BREED_BY_NAME.get(bname)
                    if breed:
                        rarity_cn = {"common": "普通", "uncommon": "不常见",
                                     "rare": "稀有", "epic": "史诗", "legendary": "传说"}
                        self._pet_data.change_to_breed(bname)
                        desc = breed[5]
                        rarity = breed[6]
                        self._message = f"变身为「{bname}」! {rarity_cn.get(rarity, '')} · {desc}"
                        self._message_timer = 3
                        self._build_catalog_breed_buttons()
                        if self._app_ref:
                            self._app_ref._update_status_icon()
        elif action == "cat_prev_page":
            self._page = max(0, self._page - 1)
            self._build_catalog_breed_buttons()
        elif action == "cat_next_page":
            self._page += 1
            self._build_catalog_breed_buttons()
        elif action == "trigger_evolve_shape":
            self._mode = "evolve_shape"
            self._text_field.setHidden_(True)
            self._build_evolve_shape_buttons()
        elif action == "trigger_evolve_breed":
            self._mode = "evolve_breed"
            self._page = 0
            self._text_field.setHidden_(True)
            self._build_evolve_breed_buttons()
        elif action.startswith("pick_shape_"):
            key = action[len("pick_shape_"):]
            if self._pet_data:
                self._pet_data.evolve_to_teen(key)
                sname = SHAPE_NAMES.get(key, key)
                self._message = f"进化为少年体 · {sname}!"
                self._message_timer = 3
                if self._pet_data.exp >= EXP_TO_ADULT:
                    self._mode = "evolve_breed"
                    self._page = 0
                    self._build_evolve_breed_buttons()
                else:
                    self._mode = "main"
                    self._build_main_buttons()
        elif action.startswith("pick_breed_"):
            bname = action[len("pick_breed_"):]
            if self._pet_data:
                self._pet_data.evolve_to_adult(bname)
                self._message = f"进化为成年体 · {bname}!"
                self._message_timer = 3
                self._mode = "main"
                self._build_main_buttons()
        elif action.startswith("devolve_"):
            idx = int(action[len("devolve_"):])
            if self._pet_data:
                entry = self._pet_data.evolution_history[idx] if idx < len(self._pet_data.evolution_history) else None
                if entry and self._pet_data.devolve_to(idx):
                    form = entry.get("form", "?")
                    self._message = f"切换为「{form}」形态!"
                    self._message_timer = 3
                    self._build_evolution_route_buttons()
        elif action == "prev_page":
            self._page = max(0, self._page - 1)
            self._build_evolve_breed_buttons()
        elif action == "next_page":
            self._page += 1
            self._build_evolve_breed_buttons()
        elif action.startswith("feed_"):
            key = action[5:]
            if self._pet_data:
                result = self._pet_data.feed(key, False)
                if result == "evolve_shape":
                    self._message = "宠物可以进化了! 去进化路线选择体型"
                    self._message_timer = 3
                    self._build_feed_buttons()
                elif result == "evolve_breed":
                    self._message = "宠物可以进化了! 去进化路线选择品种"
                    self._message_timer = 3
                    self._build_feed_buttons()
                elif result:
                    self._message = f"喂了 {FOODS[key][0]}! 金币+5"
                    self._message_timer = 2
                    self._build_feed_buttons()
                    if self._app_ref and self._app_ref._pet_view:
                        self._app_ref._pet_view._spawn_particle("✨")
                else:
                    self._message = "没有了!"
                    self._message_timer = 1.5
        elif action.startswith("aifeed_"):
            key = action[7:]
            if self._pet_data:
                result = self._pet_data.feed(key, True)
                if result in ("evolve_shape", "evolve_breed"):
                    self._message = "宠物可以进化了!"
                    self._message_timer = 3
                    self._build_feed_buttons()
                elif result:
                    self._message = f"喂了 {AI_FOODS[key][0]}!"
                    self._message_timer = 2
                    self._build_feed_buttons()
                else:
                    self._message = "没有了!"
                    self._message_timer = 1.5
        elif action.startswith("costume_"):
            key = action[8:]
            if self._pet_data:
                self._pet_data.costume = key
                self._message = f"换上了 {COSTUMES[key]['name']}!"
                self._message_timer = 2
                self._build_costume_buttons()
        elif action == "send_chat":
            text = self._text_field.stringValue().strip()
            if text and not self._chat_loading:
                self._send_chat(text)
                self._text_field.setStringValue_("")

    def _send_chat(self, text):
        self._chat_messages.append(("user", text))
        self._chat_loading = True
        self.setNeedsDisplay_(True)

        panel_view = self

        def _call():
            replied = False
            try:
                from openai import OpenAI
                client = OpenAI(base_url=QWEN_BASE_URL, api_key=QWEN_API_KEY)
                system_prompt = (
                    f"你是一个可爱的桌面宠物助手。宠物叫'{panel_view._pet_data.name}'，"
                    f"当前阶段: {STAGE_NAMES[min(panel_view._pet_data.stage, STAGE_ADULT)]}，"
                    f"饱食度: {panel_view._pet_data.hunger:.0f}/100，心情: {panel_view._pet_data.mood:.0f}/100。\n"
                    f"请用可爱的语气简短回复用户(80字以内)。像一个真的宠物一样说话。\n"
                    f"如果用户的话题有趣或者夸了你，在回复末尾加上 [奖励:rainbow_fruit] 或 [奖励:dream_cookie] 或 [奖励:sunshine_jam] 来给予一个特殊饲料奖励。\n"
                    f"不要每次都给奖励，大约30%的概率给。不要解释奖励机制。"
                )
                resp = client.chat.completions.create(
                    model=QWEN_MODEL,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": text},
                    ],
                    max_tokens=200,
                    timeout=60,
                )
                reply = resp.choices[0].message.content
                for fk in AI_FOODS:
                    tag = f"[奖励:{fk}]"
                    if tag in reply:
                        reply = reply.replace(tag, "")
                        panel_view._pet_data.ai_inventory[fk] = panel_view._pet_data.ai_inventory.get(fk, 0) + 1
                        panel_view._message = f"获得: {AI_FOODS[fk][0]}!"
                        panel_view._message_timer = 3
                panel_view._chat_messages.append(("ai", reply.strip()))
                replied = True
            except Exception as e:
                print(f"Qwen error: {e}", flush=True)

            if not replied:
                reply, reward = _local_reply(text, panel_view._pet_data)
                panel_view._chat_messages.append(("ai", reply))
                if reward:
                    panel_view._pet_data.ai_inventory[reward] = panel_view._pet_data.ai_inventory.get(reward, 0) + 1
                    panel_view._message = f"获得: {AI_FOODS[reward][0]}!"
                    panel_view._message_timer = 3

            panel_view._chat_loading = False
            panel_view._needs_refresh = True

        threading.Thread(target=_call, daemon=True).start()


# ─── App Delegate ─────────────────────────────────────
class AppDelegate(NSObject):
    def init(self):
        self = objc.super(AppDelegate, self).init()
        if self is None:
            return None
        self._pet = None
        self._pet_window = None
        self._pet_view = None
        self._panel_window = None
        self._panel_view = None
        self._panel_visible = False
        self._status_item = None
        self._move_target = None
        self._move_speed = 1.5
        self._idle_time = 0
        self._screen_w = 0
        self._screen_h = 0
        return self

    def applicationDidFinishLaunching_(self, notification):
        self._pet = PetData()
        self._pet.load()

        screen = NSScreen.mainScreen().frame()
        self._screen_w = screen.size.width
        self._screen_h = screen.size.height

        pet_x = self._screen_w / 2 - PET_SIZE / 2
        pet_y = 100
        self._pet_window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            ((pet_x, pet_y), (PET_SIZE, PET_SIZE)),
            NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False)
        self._pet_window.setLevel_(NSFloatingWindowLevel)
        self._pet_window.setOpaque_(False)
        self._pet_window.setBackgroundColor_(NSColor.clearColor())
        self._pet_window.setHasShadow_(False)
        self._pet_window.setIgnoresMouseEvents_(False)
        self._pet_window.setMovableByWindowBackground_(True)
        self._pet_window.setCollectionBehavior_(1 << 0)

        self._pet_view = PetView.alloc().initWithFrame_(((0, 0), (PET_SIZE, PET_SIZE)))
        self._pet_view._pet_data = self._pet
        self._pet_view._click_callback = self._pet_clicked
        self._pet_window.setContentView_(self._pet_view)
        self._pet_window.orderFrontRegardless()

        panel_x = self._screen_w / 2 - PANEL_W / 2
        panel_y = self._screen_h / 2 - PANEL_H / 2
        self._panel_window = KeyableWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            ((panel_x, panel_y), (PANEL_W, PANEL_H)),
            NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False)
        self._panel_window.setLevel_(NSFloatingWindowLevel)
        self._panel_window.setOpaque_(False)
        self._panel_window.setBackgroundColor_(NSColor.clearColor())
        self._panel_window.setHasShadow_(True)
        self._panel_window.setMovableByWindowBackground_(True)

        self._panel_view = PanelView.alloc().initWithFrame_(((0, 0), (PANEL_W, PANEL_H)))
        self._panel_view._pet_data = self._pet
        self._panel_view._app_ref = self
        self._panel_window.setContentView_(self._panel_view)

        self._status_item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        self._update_status_icon()
        menu = NSMenu.alloc().init()
        show_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("显示/隐藏面板", "togglePanel:", "")
        show_item.setTarget_(self)
        quit_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("退出", "quitApp:", "q")
        quit_item.setTarget_(self)
        menu.addItem_(show_item)
        menu.addItem_(NSMenuItem.separatorItem())
        menu.addItem_(quit_item)
        self._status_item.setMenu_(menu)

        NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            1.0 / 30, self, "animationTick:", None, True)
        NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            3.0, self, "behaviorTick:", None, True)
        NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            30.0, self, "saveTick:", None, True)

        self._move_target = None
        self._idle_time = 0
        print("Desktop Pet started!")

    def _update_status_icon(self):
        if self._pet:
            icons = ["🥚", "🐣", "🐾", "⭐"]
            icon = icons[min(self._pet.stage, 3)]
            name = self._pet.name[:4] if self._pet.name else ""
            self._status_item.setTitle_(f"{icon}{name}")

    def animationTick_(self, timer):
        dt = 1.0 / 30
        self._pet_view.advanceTime_(dt)
        self._pet.tick(dt)
        self._pet_view.setNeedsDisplay_(True)

        panel_dirty = False
        if self._panel_view._message_timer > 0:
            self._panel_view._message_timer -= dt
            panel_dirty = True
        if self._panel_view._needs_refresh:
            self._panel_view._needs_refresh = False
            panel_dirty = True
        if self._panel_view._chat_loading:
            panel_dirty = True
        if panel_dirty and self._panel_visible:
            self._panel_view.setNeedsDisplay_(True)

        if self._move_target and self._pet.stage > STAGE_EGG:
            frame = self._pet_window.frame()
            cx, cy = frame.origin.x, frame.origin.y
            tx, ty = self._move_target
            dx, dy = tx - cx, ty - cy
            dist = math.sqrt(dx * dx + dy * dy)
            if dist < 3:
                self._move_target = None
            else:
                cx += (dx / dist) * self._move_speed
                cy += (dy / dist) * self._move_speed
                self._pet_window.setFrameOrigin_((cx, cy))

    def behaviorTick_(self, timer):
        if self._pet.stage == STAGE_EGG:
            return
        self._idle_time += 3

        if random.random() < 0.1 and self._pet_view:
            expr = random.choice(["jump", "yawn", "spin", "wiggle"])
            self._pet_view._expression = expr
            self._pet_view._expression_timer = 1.5
            if expr == "jump":
                self._pet_view._spawn_particle("!")
            elif expr == "yawn":
                self._pet_view._spawn_particle("~")

        if self._idle_time > 6 and random.random() < 0.4:
            margin = 50
            tx = random.uniform(margin, self._screen_w - PET_SIZE - margin)
            ty = random.uniform(margin, 300)
            self._move_target = (tx, ty)
            self._idle_time = 0

    def saveTick_(self, timer):
        self._pet.save()

    def _pet_clicked(self):
        if self._pet.stage == STAGE_EGG:
            if self._pet.try_hatch():
                self._panel_view._message = "蛋孵化了!"
                self._panel_view._message_timer = 3
                self._update_status_icon()
            else:
                remaining = 20 - self._pet.hatch_clicks
                self._panel_view._message = f"还需点击 {remaining} 次"
                self._panel_view._message_timer = 1.5
            self._pet_view.setNeedsDisplay_(True)
            if not self._panel_visible:
                self._toggle_panel()
            return
        self._toggle_panel()

    def _toggle_panel(self):
        if self._panel_visible:
            self._panel_window.orderOut_(None)
            self._panel_visible = False
        else:
            pet_frame = self._pet_window.frame()
            px = pet_frame.origin.x + PET_SIZE + 10
            py = pet_frame.origin.y
            if px + PANEL_W > self._screen_w:
                px = pet_frame.origin.x - PANEL_W - 10
            if py + PANEL_H > self._screen_h:
                py = self._screen_h - PANEL_H - 50
            self._panel_window.setFrameOrigin_((max(10, px), max(50, py)))
            self._panel_window.makeKeyAndOrderFront_(None)
            self._panel_view.setNeedsDisplay_(True)
            self._panel_visible = True

    @objc.IBAction
    def togglePanel_(self, sender):
        self._toggle_panel()

    @objc.IBAction
    def quitApp_(self, sender):
        self._pet.save()
        NSApp.terminate_(None)

    def applicationWillTerminate_(self, notification):
        if self._pet:
            self._pet.save()


# ─── 启动 ─────────────────────────────────────────────
def main():
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    delegate = AppDelegate.alloc().init()
    app.setDelegate_(delegate)
    app.activateIgnoringOtherApps_(True)
    global _keep_alive
    _keep_alive = delegate
    print("Starting Desktop Pet...")
    app.run()


if __name__ == "__main__":
    main()

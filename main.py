import sys
import httpx
import json
import os
import traceback
import re
import time
import threading
from datetime import datetime
import pyttsx3
from collections import deque
from pynput import keyboard
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QFrame,
                             QLabel, QLineEdit, QPushButton)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QObject, QTimer
from PyQt6.QtGui import QFont

def resource_path(relative_path: str) -> str:
    try:
        base_path = sys._MEIPASS  
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# ГЛОБАЛЬНЫЙ КЭШ ПРЕДМЕТОВ
ITEMS_CACHE = []
SLUG_SET = set()
TTS_LOCK = threading.Lock()

# СЛОВАРЬ РУССКИХ АЛИАСОВ
RU_ALIASES = {
    "комплект": "set", "сет": "set", "набор": "set",
    "чертеж": "blueprint", "чертёж": "blueprint", "блюпринт": "blueprint", "бп": "blueprint",
    "основной чертеж": "blueprint", "основной чертёж": "blueprint",
    "шлем": "helmet", "нейрооптика": "neuroptics", "нейро": "neuroptics",
    "каркас": "chassis", "система": "systems", "системы": "systems",
    "ствол": "barrel", "приклад": "stock", "ресивер": "receiver",
    "приемник": "receiver", "приёмник": "receiver", "рукоять": "handle",
    "клинок": "blade", "связка": "link", "пружина": "spring", "диск": "disc",
    "корпус": "receiver", "цефалон": "cephalon", "мод": "mod", "реликвия": "relic",
    "прайм": "prime", "уму": "umbra", "вандал": "vandal", "призрак": "wraith",
    "эксцалибур": "excalibur", "экскалибур": "excalibur", "экс": "excalibur",
    "вольт": "volt", "мэг": "mag", "маг": "mag", "рино": "rhino", "локи": "loki",
    "тринити": "trinity", "эмбер": "ember", "фрост": "frost", "никс": "nyx",
    "эш": "ash", "сарина": "saryn", "сарин": "saryn", "меса": "mesa",
    "некрос": "nekros", "валькир": "valkyr", "валькирия": "valkyr",
    "вобан": "vauban", "нова": "nova", "оберон": "oberon", "гидроид": "hydroid",
    "мираж": "mirage", "лимбо": "limbo", "хрома": "chroma", "эквинокс": "equinox",
    "атлас": "atlas", "вуконг": "wukong", "незха": "nezha", "нэчжа": "nezha",
    "инарос": "inaros", "титания": "titania", "нидус": "nidus", "октавия": "octavia",
    "харроу": "harrow", "гара": "gara", "кхора": "khora", "ревенант": "revenant",
    "гаруда": "garuda", "баруук": "baruuk", "барук": "baruuk", "хильдрин": "hildryn",
    "висп": "wisp", "гаусс": "gauss", "грендель": "grendel", "протея": "protea",
    "ксаку": "xaku", "зара": "xaku", "лавос": "lavos", "севагот": "sevagoth",
    "ярели": "yareli", "калибан": "caliban", "гайр": "gyre", "стианакс": "styanax",
    "воруна": "voruna", "цитрин": "citrine", "куллерво": "kullervo",
    "дагот": "dagath", "даг": "dagath", "корвекс": "qorvex", "данте": "dante", "джейд": "jade",
    "болтор": "boltor", "братон": "braton", "сома": "soma", "лекс": "lex",
    "хек": "hek", "тигрис": "tigris", "игнис": "ignis", "рубико": "rubico",
    "акцелтра": "acceltra", "кува": "kuva", "ортос": "orthos", "галетин": "galatine",
    "никана": "nikana", "дракон": "dragon", "волк": "wolf",
}

TRANSLIT_MAP = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e',
    'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
    'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
    'ф': 'f', 'х': 'h', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'sch',
    'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
}

LAYOUT_MAP = {
    'й': 'q', 'ц': 'w', 'у': 'e', 'к': 'r', 'е': 't', 'н': 'y', 'г': 'u',
    'ш': 'i', 'щ': 'o', 'з': 'p', 'х': '[', 'ъ': ']',
    'ф': 'a', 'ы': 's', 'в': 'd', 'а': 'f', 'п': 'g', 'р': 'h', 'о': 'j',
    'л': 'k', 'д': 'l', 'ж': ';', 'э': "'",
    'я': 'z', 'ч': 'x', 'с': 'c', 'м': 'v', 'и': 'b', 'т': 'n', 'ь': 'm',
    'б': ',', 'ю': '.',
}

def transliterate_ru(text: str) -> str:
    return "".join(TRANSLIT_MAP.get(ch, ch) for ch in text)

def fix_layout(text: str) -> str:
    return "".join(LAYOUT_MAP.get(ch, ch) for ch in text)

def normalize_query(query: str) -> list[str]:
    q = query.lower().strip()
    q = re.sub(r'[^\w\s\-]', ' ', q)
    q = re.sub(r'\s+', ' ', q).strip()
    variants = [q]

    if re.search('[а-яё]', q):
        fixed = fix_layout(q)
        if fixed != q and re.search('[a-z]', fixed):
            variants.append(fixed)

    words = q.split()
    mapped_words = []
    translit_words = []
    for w in words:
        if w in RU_ALIASES:
            mapped_words.append(RU_ALIASES[w])
            translit_words.append(RU_ALIASES[w])
        else:
            mapped_words.append(w)
            translit_words.append(transliterate_ru(w) if re.search('[а-яё]', w) else w)

    mapped = " ".join(mapped_words).strip()
    translited = " ".join(translit_words).strip()
    if mapped and mapped not in variants:
        variants.append(mapped)
    if translited and translited not in variants:
        variants.append(translited)

    final_variants = []
    for v in variants:
        final_variants.append(v)
        parts = v.split()
        if len(parts) == 2 and parts[0] == "prime":
            final_variants.append(f"{parts[1]} prime")
        if "set" in parts and parts[0] == "set" and len(parts) >= 2:
            final_variants.append(" ".join(parts[1:] + ["set"]))

    seen = set()
    result = []
    for v in final_variants:
        if v not in seen and v:
            seen.add(v)
            result.append(v)
    return result

# БАЗА ЗНАНИЙ
def check_knowledge_base(query: str):
    kb_path = resource_path("knowledge_base.json")
    if not os.path.exists(kb_path):
        return None
    try:
        with open(kb_path, "r", encoding="utf-8") as f:
            kb_data = json.load(f)
        query = query.lower().strip()
        for entry in kb_data:
            if any(kw in query for kw in entry.get("keywords", [])):
                return entry.get("answer")
    except Exception as e:
        print(f"[DEBUG] Ошибка чтения базы знаний: {e}")
    return None

# ЖИВОЕ СОСТОЯНИЕ МИРА (WORLD STATE)
def format_delta(seconds: float) -> str:
    seconds = max(0, int(seconds))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    parts = []
    if days:
        parts.append(f"{days} д")
    if hours:
        parts.append(f"{hours} ч")
    if minutes and not days:
        parts.append(f"{minutes} мин")
    return " ".join(parts) or "меньше минуты"


def format_timeleft_string(s: str) -> str:
    if not s:
        return "?"
    s = re.sub(r'(\d+)d', r'\1 д', s)
    s = re.sub(r'(\d+)h', r'\1 ч', s)
    s = re.sub(r'(\d+)m', r'\1 мин', s)
    s = re.sub(r'\s*\d+s', '', s).strip()
    return s or "?"


BARO_RELAY_MAP = {
    "Kronia Relay (Saturn)": "Реле Крония (Сатурн)",
    "Orcus Relay (Pluto)": "Реле Оркус (Плутон)",
    "Strata Relay (Earth)": "Реле Страта (Земля)",
    "Larunda Relay (Mercury)": "Реле Ларунда (Меркурий)",
    "Vesper Relay (Venus)": "Реле Веспер (Венера)",
}


def check_world_state(query: str):
    q = query.lower().strip()
    keywords = {
        "baro": ["баро", "барон", "baro", "ки'тир", "китир"],
        "fissures": ["разлом", "разломы", "fissure", "трещина"],
        "cetus": ["цетус", "cetus", "день", "ночь"],
        "cambion": ["дрейф", "камбион", "cambion", "фасс", "вом"],
        "sortie": ["сортировка", "sortie"],
        "archon": ["архонт", "archon", "охота"],
    }
    matched = None
    for section, words in keywords.items():
        if any(word in q for word in words):
            matched = section
            break
    if not matched:
        return None

    try:
        headers = {"User-Agent": "WarframeBuddy/0.1 (educational project)", "Accept": "application/json"}
        r = httpx.get("https://api.warframestat.us/pc", headers=headers, timeout=10)
        r.raise_for_status()
        data = r.json()
    except Exception as e:
        print(f"[DEBUG] Ошибка World State: {e}")
        return None

    def parse_time(t_str):
        try:
            return datetime.fromisoformat(t_str.replace("Z", "+00:00"))
        except Exception:
            return None

    if matched == "baro":
        vt = data.get("voidTrader", {})
        character = "Баро Ки'Тир"
        raw_loc = vt.get("location", "неизвестно")
        location = BARO_RELAY_MAP.get(raw_loc, raw_loc)
        active = vt.get("active")
        arr_time = parse_time(vt.get("activation"))
        exp_time = parse_time(vt.get("expiry"))
        now = datetime.now().astimezone()

        if active is None:
            active = bool(arr_time and arr_time <= now and (not exp_time or exp_time > now))

        if active:
            status = "сейчас в Реле"
            if exp_time and exp_time > now:
                time_left = f" (осталось {format_delta((exp_time - now).total_seconds())})"
            else:
                time_left = ""
        else:
            status = "прибудет"
            if arr_time and arr_time > now:
                time_left = f" через {format_delta((arr_time - now).total_seconds())}"
            else:
                time_left = ""

        answer = f"<b>{character}</b> {status} в <b>{location}</b>{time_left}.<br>"
        inventory = vt.get("inventory", [])
        if inventory:
            items = [i.get("item", "?") for i in inventory[:6]]
            answer += "В наличии: " + ", ".join(items) + (" и др." if len(inventory) > 6 else "")
        else:
            answer += "Список товаров появится по прибытии."

        voice = f"{character} {status} в {location}{time_left}."
        return {"title": answer, "voice": voice}

    if matched == "fissures":
        fissures = data.get("fissures", [])
        if not fissures:
            return {"title": "Сейчас нет активных Разломов.", "voice": "Сейчас нет активных Разломов."}
        lines = ["<b>Активные Разломы:</b>"]
        voice_lines = ["Активные разломы:"]
        for f in fissures[:5]:
            tier = f.get("tier", "?")
            mission = f.get("missionType", "?")
            node = f.get("node", "?")
            lines.append(f"• {tier}: {mission} — {node}")
            voice_lines.append(f"{tier}, {mission}, {node}")
        return {"title": "<br>".join(lines), "voice": " ".join(voice_lines)}

    if matched == "cetus":
        cycle = data.get("cetusCycle", {})
        is_day = cycle.get("isDay", False)
        state = "День" if is_day else "Ночь"
        time_left = format_timeleft_string(cycle.get("timeLeft", ""))
        answer = f"<b>Цетус:</b> сейчас {state}.<br>До смены: {time_left}."
        voice = f"В Цетусе сейчас {state}. До смены {time_left}."
        return {"title": answer, "voice": voice}

    if matched == "cambion":
        cycle = data.get("cambionCycle", {})
        state_raw = cycle.get("state", "").lower()
        state = "Фэз" if state_raw == "fass" else "Воум" if state_raw == "vome" else state_raw
        time_left = format_timeleft_string(cycle.get("timeLeft", ""))
        if time_left == "?":
            exp_time = parse_time(cycle.get("expiry"))
            now = datetime.now().astimezone()
            if exp_time and exp_time > now:
                time_left = format_delta((exp_time - now).total_seconds())
        answer = f"<b>Камбионский дрейф:</b> сейчас {state}.<br>До смены: {time_left}."
        voice = f"В Камбионском дрейфе сейчас {state}. До смены {time_left}."
        return {"title": answer, "voice": voice}

    if matched == "sortie":
        sortie = data.get("sortie", {})
        boss = sortie.get("boss", "?")
        faction = sortie.get("faction", "?")
        missions = sortie.get("missions", [])
        lines = [f"<b>Ежедневная Сортировка:</b> босс {boss} ({faction})"]
        for m in missions:
            mtype = m.get("missionType") or m.get("type") or "Миссия"
            lines.append(f"• {mtype} — {m.get('node', '?')}")
        voice = f"Сортировка: босс {boss}, {faction}."
        return {"title": "<br>".join(lines), "voice": voice}

    if matched == "archon":
        hunt = data.get("archonHunt", {})
        boss = hunt.get("boss", "?")
        faction = hunt.get("faction", "?")
        missions = hunt.get("missions", [])
        lines = [f"<b>Охота на Архонта:</b> босс {boss} ({faction})"]
        for m in missions:
            mtype = m.get("missionType") or m.get("type") or m.get("mission") or "Миссия"
            lines.append(f"• {mtype} — {m.get('node', '?')}")
        voice = f"Охота на Архонта: босс {boss}, {faction}."
        return {"title": "<br>".join(lines), "voice": voice}

    return None

# ЛОКАЛЬНЫЙ ГОЛОС (TTS)
def play_voice(text: str):
    clean_text = re.sub('<[^<]+?>', ' ', text)
    print(f"[DEBUG] Озвучиваю локально: {clean_text}")
    with TTS_LOCK:
        try:
            engine = pyttsx3.init()
            voices = engine.getProperty('voices')
            for voice in voices:
                if 'ru' in voice.id.lower() or 'russian' in voice.name.lower():
                    engine.setProperty('voice', voice.id)
                    break
            engine.setProperty('rate', 180)
            engine.say(clean_text)
            engine.runAndWait()
        except Exception as e:
            print(f"[DEBUG] Ошибка локальной озвучки: {e}")

# API WORKER
class ApiWorker(QThread):
    result_ready = pyqtSignal(dict)

    def __init__(self, query, memory: deque, start_time: float):
        super().__init__()
        self.query = query
        self.memory = memory
        self.start_time = start_time

    def find_best_item(self, candidates: list[str]):
        best_slug = None
        best_name = None
        best_score = 0
        for item in ITEMS_CACHE:
            i18n = item.get("i18n", {})
            en_name = i18n.get("en", {}).get("name", "")
            ru_name = i18n.get("ru", {}).get("name", "")
            en_lower = en_name.lower().strip()
            ru_lower = ru_name.lower().strip()
            slug = item.get("slug", "")
            if not en_lower:
                continue
            for idx, cand in enumerate(candidates):
                base_bonus = (len(candidates) - idx) * 5
                if cand == en_lower or (ru_lower and cand == ru_lower):
                    score = 100 + base_bonus
                elif en_lower == cand + " set":
                    score = 98 + base_bonus
                elif cand in en_lower or (ru_lower and cand in ru_lower):
                    score = 70 + base_bonus
                else:
                    cand_tokens = set(cand.split())
                    name_tokens = set(en_lower.replace("-", " ").split())
                    if cand_tokens and cand_tokens.issubset(name_tokens):
                        score = 60 + base_bonus
                    else:
                        continue
                if score > best_score:
                    best_score = score
                    best_slug = slug
                    best_name = en_name
                if score >= 110:
                    return best_slug, best_name
        return best_slug, best_name

    def fetch_min_price(self, slug: str, headers: dict):
        try:
            url = f"https://api.warframe.market/v2/orders/item/{slug}/top"
            r = httpx.get(url, headers=headers, timeout=10)
            if r.status_code != 200:
                return None
            sells = r.json().get("data", {}).get("sell", [])
            if not sells:
                return None
            return min(o.get("platinum", 999999) for o in sells)
        except Exception:
            return None

    def run_set_arbitrage(self, cleaned_query: str, headers: dict):
        candidates = normalize_query(cleaned_query)
        base_slug = None
        base_name = None

        for cand in candidates:
            possible_slug = cand.replace(" ", "_") + "_set"
            if possible_slug in SLUG_SET:
                base_slug = possible_slug[:-4]
                for item in ITEMS_CACHE:
                    if item.get("slug") == possible_slug:
                        base_name = item.get("i18n", {}).get("en", {}).get("name", "").replace(" Set", "")
                        break
                break

        if not base_slug:
            slug, real_name = self.find_best_item(candidates)
            if slug and slug.endswith("_set"):
                base_slug = slug[:-4]
                base_name = real_name.replace(" Set", "")
            elif slug:
                for suffix in [
                    "_set", "_blueprint", "_neuroptics_blueprint", "_chassis_blueprint",
                    "_systems_blueprint", "_neuroptics", "_chassis", "_systems",
                    "_helmet", "_barrel", "_stock", "_receiver", "_blade", "_handle"
                ]:
                    if slug.endswith(suffix):
                        base_slug = slug[:-len(suffix)]
                        base_name = (
                            real_name.replace(" Set", "")
                            .replace(" Blueprint", "")
                            .replace(" Neuroptics", "")
                            .replace(" Chassis", "")
                            .replace(" Systems", "")
                        )
                        break

        if not base_slug:
            self.emit_result({
                "type": "not_found",
                "title": f"🤷‍♂️ Не понял, для какого предмета считать выгоду: «{self.query}».<br>Попробуй: «выгодно ли собирать ревенант прайм».",
                "offers": [],
                "voice_text": "Не понял, для какого предмета считать выгоду.",
                "source": "warframe.market"
            })
            return

        wf_candidates = [
            f"{base_slug}_blueprint",
            f"{base_slug}_neuroptics_blueprint",
            f"{base_slug}_chassis_blueprint",
            f"{base_slug}_systems_blueprint",
        ]
        found_wf = [ps for ps in wf_candidates if ps in SLUG_SET]

        if len(found_wf) >= 2:
            part_slugs = found_wf
        else:
            weapon_candidates = [
                f"{base_slug}_blueprint", f"{base_slug}_barrel", f"{base_slug}_receiver",
                f"{base_slug}_stock", f"{base_slug}_blade", f"{base_slug}_handle",
                f"{base_slug}_link", f"{base_slug}_guard", f"{base_slug}_string",
                f"{base_slug}_disc", f"{base_slug}_carapace", f"{base_slug}_cerebrum",
                f"{base_slug}_ornament", f"{base_slug}_grip"
            ]
            part_slugs = [ps for ps in weapon_candidates if ps in SLUG_SET]

        set_slug = base_slug + "_set"
        if set_slug not in SLUG_SET:
            self.emit_result({
                "type": "not_found",
                "title": f"🤷‍♂️ Не нашёл сет для <b>{base_name or base_slug}</b>. Возможно, это не прайм-предмет.",
                "offers": [],
                "voice_text": "Не нашёл сет для этого предмета.",
                "source": "warframe.market"
            })
            return

        set_price = self.fetch_min_price(set_slug, headers)
        parts_prices = {}
        for ps in part_slugs:
            price = self.fetch_min_price(ps, headers)
            parts_prices[ps] = price

        valid_parts = {k: v for k, v in parts_prices.items() if v is not None}
        if set_price is None and not valid_parts:
            self.emit_result({
                "type": "not_found",
                "title": f"📉 Не удалось получить цены для <b>{base_name}</b>.",
                "offers": [],
                "voice_text": "Не удалось получить цены.",
                "source": "warframe.market"
            })
            return

        def pretty_part(ps: str) -> str:
            suffix = ps.replace(base_slug + "_", "")
            names = {
                "blueprint": "Основной чертёж",
                "neuroptics_blueprint": "Нейрооптика",
                "chassis_blueprint": "Каркас",
                "systems_blueprint": "Системы",
                "neuroptics": "Нейрооптика",
                "chassis": "Каркас",
                "systems": "Системы",
                "barrel": "Ствол",
                "receiver": "Ресивер",
                "stock": "Приклад",
                "blade": "Клинок",
                "handle": "Рукоять",
                "link": "Связка",
                "guard": "Гарда",
                "string": "Тетива",
                "disc": "Диск",
                "carapace": "Панцирь",
                "cerebrum": "Мозг",
                "ornament": "Орнамент",
                "grip": "Рукоять",
            }
            return names.get(suffix, suffix.replace("_", " ").capitalize())

        lines = [f"<b>Анализ выгоды: {base_name}</b><br>"]
        if set_price is not None:
            lines.append(f"• Готовый сет: <b>{set_price} пл.</b>")
        else:
            lines.append("• Готовый сет: нет в продаже")

        parts_sum = 0
        part_lines = []
        for ps, price in valid_parts.items():
            part_name = pretty_part(ps)
            parts_sum += price
            part_lines.append(f"&nbsp;&nbsp;— {part_name}: {price} пл.")

        lines.append(f"• Сумма частей ({len(valid_parts)}): <b>{parts_sum} пл.</b>")
        lines.extend(part_lines)

        if set_price is not None and valid_parts:
            diff = parts_sum - set_price
            if diff > 0:
                verdict = f"<br><b>Вердикт:</b> сет дешевле на <b>{diff} пл.</b> — выгоднее купить готовый комплект."
                voice = f"Сет {base_name} дешевле на {diff} платины. Выгоднее купить готовый."
            elif diff < 0:
                verdict = f"<br><b>Вердикт:</b> собирать по частям выгоднее на <b>{abs(diff)} пл.</b> (экономия)."
                voice = f"Собирать {base_name} по частям выгоднее на {abs(diff)} платины."
            else:
                verdict = "<br><b>Вердикт:</b> цены сета и частей равны."
                voice = "Цены сета и частей равны."
            lines.append(verdict)
        else:
            voice = f"Недостаточно данных для вердикта по {base_name}."

        self.emit_result({
            "type": "arbitrage",
            "title": "<br>".join(lines),
            "offers": [],
            "voice_text": voice,
            "source": "Арбитраж (warframe.market)"
        })

    def emit_result(self, payload: dict):
        payload["latency"] = time.perf_counter() - self.start_time
        self.result_ready.emit(payload)

    def run(self):
        global ITEMS_CACHE, SLUG_SET

        print(f"\n--- [DEBUG] Ищу: {self.query} ---")
        try:
            q_lower = self.query.lower().strip()

            ws_answer = check_world_state(self.query)
            if ws_answer:
                self.memory.append(self.query)
                self.emit_result({
                    "type": "worldstate",
                    "title": ws_answer["title"],
                    "offers": [],
                    "voice_text": ws_answer["voice"],
                    "source": "World State"
                })
                return

            arbitrage_triggers = ["выгодно", "выгоднее", "собрать", "собирать", "арбитраж", "окупаем", "дешевле ли"]
            if any(tr in q_lower for tr in arbitrage_triggers):
                cleaned = q_lower
                for w in ["выгодно", "выгоднее", "ли", "собрать", "собирать", "сет", "комплект", "варфрейм", "стоит", "покупать", "по", "частям", "арбитраж", "?"]:
                    cleaned = re.sub(rf'\b{re.escape(w)}\b', ' ', cleaned)
                cleaned = re.sub(r'\s+', ' ', cleaned).strip()

                # Грузим кэш
                if not ITEMS_CACHE:
                    headers = {"User-Agent": "WarframeBuddy/0.1 (educational project)", "Accept": "application/json", "Language": "en", "Platform": "pc"}
                    r = httpx.get("https://api.warframe.market/v2/items", headers=headers, timeout=15)
                    if r.status_code == 200:
                        ITEMS_CACHE = r.json().get("data", [])
                        SLUG_SET = {i.get("slug") for i in ITEMS_CACHE if i.get("slug")}
                    else:
                        self.emit_result({"type": "error", "title": "❌ Ошибка загрузки базы", "offers": [], "voice_text": "Ошибка загрузки базы.", "source": "warframe.market"})
                        return

                headers = {"User-Agent": "WarframeBuddy/0.1 (educational project)", "Accept": "application/json", "Language": "en", "Platform": "pc"}
                self.memory.append(self.query)
                self.run_set_arbitrage(cleaned, headers)
                return

            kb_answer = check_knowledge_base(self.query)
            if kb_answer:
                self.memory.append(self.query)
                self.emit_result({
                    "type": "kb",
                    "title": kb_answer,
                    "offers": [],
                    "voice_text": kb_answer,
                    "source": "База знаний"
                })
                return

            if not ITEMS_CACHE:
                print("[DEBUG] Загружаю базу предметов...")
                headers = {"User-Agent": "WarframeBuddy/0.1 (educational project)", "Accept": "application/json", "Language": "en", "Platform": "pc"}
                r = httpx.get("https://api.warframe.market/v2/items", headers=headers, timeout=15)
                if r.status_code != 200:
                    self.emit_result({
                        "type": "error",
                        "title": f"❌ Ошибка загрузки базы (Статус: {r.status_code})",
                        "offers": [],
                        "voice_text": "Ошибка загрузки базы предметов.",
                        "source": "warframe.market (ошибка)"
                    })
                    return
                ITEMS_CACHE = r.json().get("data", [])
                SLUG_SET = {i.get("slug") for i in ITEMS_CACHE if i.get("slug")}

            candidates = normalize_query(self.query)
            if self.memory:
                last_query = self.memory[-1]
                if "сет" in q_lower or "set" in q_lower:
                    for v in normalize_query(last_query):
                        if "set" not in v:
                            candidates.insert(0, v + " set")

            slug, real_name = self.find_best_item(candidates)
            if not slug:
                self.emit_result({
                    "type": "not_found",
                    "title": f"🤷‍♂️ Не нашёл предмет: «{self.query}».<br>Попробуй: ревенант прайм, вольт, шлем гаусса.",
                    "offers": [],
                    "voice_text": "Предмет не найден. Попробуй другое название.",
                    "source": "warframe.market"
                })
                return

            self.memory.append(self.query)

            headers = {"User-Agent": "WarframeBuddy/0.1 (educational project)", "Accept": "application/json", "Language": "en", "Platform": "pc"}
            url = f"https://api.warframe.market/v2/orders/item/{slug}/top"
            r = httpx.get(url, headers=headers, timeout=10)
            sells = r.json().get("data", {}).get("sell", [])[:3]

            if not sells:
                self.emit_result({
                    "type": "no_orders",
                    "title": f"📉 На <b>{real_name}</b> сейчас нет ордеров.",
                    "offers": [],
                    "voice_text": f"На {real_name} сейчас нет ордеров.",
                    "source": "warframe.market"
                })
                return

            offers = []
            voice_text = f"{real_name}. Лучшие предложения: "
            for o in sells:
                plat = o.get('platinum')
                user = o.get('user', {}).get('ingameName', 'Unknown')
                status = o.get('user', {}).get('status', '')
                command = f"/w {user} hi, wtb {real_name} for {plat}p"
                offers.append({"plat": plat, "user": user, "status": status, "command": command})
                voice_text += f"{plat} платины, "

            title_html = (
                f"<span style='font-size:14px; color:#5C9EFF;'><b>{real_name}</b></span><br>"
                f"<span style='font-size:11px; color:#A0A0A0;'>Нажми на продавца, чтобы скопировать команду /w:</span>"
            )
            self.emit_result({
                "type": "prices",
                "title": title_html,
                "offers": offers,
                "voice_text": voice_text,
                "source": "warframe.market"
            })

        except Exception as e:
            traceback.print_exc()
            self.emit_result({
                "type": "error",
                "title": f"⚠️ Ошибка: {str(e)}",
                "offers": [],
                "voice_text": "Произошла ошибка.",
                "source": "Система"
            })

# ИНТЕРФЕЙС
class HotkeySignal(QObject):
    toggle_window_signal = pyqtSignal()
    close_app_signal = pyqtSignal()

class BuddyWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Warframe Buddy")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.drag_pos = None
        self.memory = deque(maxlen=3)
        self.voice_enabled = True

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)

        self.frame = QFrame()
        self.frame.setObjectName("MainFrame")
        self.main_layout.addWidget(self.frame)

        self.setStyleSheet("""
            #MainFrame {
                background-color: rgba(25, 25, 30, 245);
                border-radius: 15px;
                border: 1px solid rgba(255, 255, 255, 40);
            }
            QLabel {
                color: #E0E0E0;
                background: transparent;
                font-family: 'Segoe UI', Arial, sans-serif;
            }
            QLineEdit {
                background-color: rgba(255, 255, 255, 20);
                border: 1px solid rgba(255, 255, 255, 50);
                padding: 10px;
                border-radius: 8px;
                color: white;
                font-size: 14px;
                margin-left: 15px;
                margin-right: 15px;
            }
            QLineEdit:focus { border: 1px solid #5C9EFF; }
            QPushButton#SearchBtn {
                background-color: #2A5A9E;
                border: none;
                padding: 10px;
                border-radius: 8px;
                color: white;
                font-weight: bold;
                font-size: 14px;
                margin-left: 15px;
                margin-right: 15px;
                margin-bottom: 15px;
            }
            QPushButton#SearchBtn:hover { background-color: #3A6ABE; }
            QPushButton#SearchBtn:pressed { background-color: #1A4A8E; }
            QPushButton#SearchBtn:disabled { background-color: #555; color: #aaa; }
            QPushButton#OfferBtn {
                background-color: rgba(42, 90, 158, 120);
                border: 1px solid rgba(92, 158, 255, 100);
                padding: 8px 10px;
                border-radius: 6px;
                color: #E8F0FF;
                font-size: 12px;
                text-align: left;
                margin-left: 15px;
                margin-right: 15px;
            }
            QPushButton#OfferBtn:hover {
                background-color: rgba(58, 106, 190, 200);
                border: 1px solid #5C9EFF;
            }
            QPushButton#OfferBtn:pressed { background-color: #1A4A8E; }
            QPushButton#ChipBtn {
                background-color: rgba(255, 255, 255, 18);
                border: 1px solid rgba(255, 255, 255, 45);
                padding: 5px 10px;
                border-radius: 12px;
                color: #C8D8F0;
                font-size: 11px;
            }
            QPushButton#ChipBtn:hover {
                background-color: rgba(92, 158, 255, 70);
                border: 1px solid #5C9EFF;
                color: white;
            }
            QPushButton#MuteBtn {
                background: transparent;
                border: none;
                color: #C8D8F0;
                font-size: 16px;
                padding: 2px 6px;
            }
            QPushButton#MuteBtn:hover { color: white; }
            QPushButton#CloseBtn {
                background: transparent;
                border: none;
                color: #C8D8F0;
                font-size: 15px;
                font-weight: bold;
                padding: 2px 6px;
            }
            QPushButton#CloseBtn:hover {
                color: #FF5A5A;
            }
                    """)

        self.init_ui()
        self.setup_hotkey()

    def init_ui(self):
        layout = QVBoxLayout(self.frame)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(8)

        # Шапка
        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(15, 0, 15, 0)
        title = QLabel("Warframe Buddy")
        title.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        title.setStyleSheet("color: #5C9EFF;")

        self.meta_label = QLabel("⏱ — · Готов")
        self.meta_label.setFont(QFont("Segoe UI", 9))
        self.meta_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.meta_label.setStyleSheet("color: #8A9BB0;")

        self.mute_btn = QPushButton("🔊")
        self.mute_btn.setObjectName("MuteBtn")
        self.mute_btn.setToolTip("Вкл/выкл озвучку")
        self.mute_btn.setFixedWidth(34)
        self.mute_btn.clicked.connect(self.toggle_voice)

        self.close_btn = QPushButton("✕")
        self.close_btn.setObjectName("CloseBtn")
        self.close_btn.setToolTip("Закрыть приложение (F9)")
        self.close_btn.setFixedWidth(30)
        self.close_btn.clicked.connect(self.close_app)

        top_bar.addWidget(title)
        top_bar.addStretch()
        top_bar.addWidget(self.meta_label)
        top_bar.addWidget(self.mute_btn)
        top_bar.addWidget(self.close_btn)

        self.output_label = QLabel("Привет, Тенно! Пиши по-русски или жми на быструю кнопку ниже.")
        self.output_label.setWordWrap(True)
        self.output_label.setFont(QFont("Segoe UI", 11))
        self.output_label.setMinimumHeight(80)
        self.output_label.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.output_label.setStyleSheet("margin-left: 15px; margin-right: 15px;")

        self.offers_container = QWidget()
        self.offers_layout = QVBoxLayout(self.offers_container)
        self.offers_layout.setContentsMargins(0, 0, 0, 0)
        self.offers_layout.setSpacing(6)

        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Например: ревенант прайм, выгодно ли собирать вольт прайм...")
        self.input_field.returnPressed.connect(self.start_search)

        chips_layout = QHBoxLayout()
        chips_layout.setContentsMargins(15, 0, 15, 0)
        chips_layout.setSpacing(6)
        chips = ["Разломы", "Цетус", "Баро", "Нейроды"]
        for chip_text in chips:
            btn = QPushButton(chip_text)
            btn.setObjectName("ChipBtn")
            btn.clicked.connect(lambda checked, t=chip_text: self.quick_search(t))
            chips_layout.addWidget(btn)
        chips_layout.addStretch()

        self.search_btn = QPushButton("Спросить")
        self.search_btn.setObjectName("SearchBtn")
        self.search_btn.clicked.connect(self.start_search)

        layout.addLayout(top_bar)
        layout.addWidget(self.output_label)
        layout.addWidget(self.offers_container)
        layout.addWidget(self.input_field)
        layout.addLayout(chips_layout)
        layout.addWidget(self.search_btn)

        self.resize(450, 420)

    def toggle_voice(self):
        self.voice_enabled = not self.voice_enabled
        self.mute_btn.setText("🔊" if self.voice_enabled else "🔇")

    def clear_offers(self):
        while self.offers_layout.count():
            item = self.offers_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

    def copy_command(self, cmd: str, button: QPushButton, original_text: str):
        QApplication.clipboard().setText(cmd)
        button.setText(f"✅ Скопировано: {cmd}")
        button.setStyleSheet("""
            QPushButton#OfferBtn {
                background-color: rgba(40, 140, 80, 180);
                border: 1px solid #4CAF50;
                padding: 8px 10px;
                border-radius: 6px;
                color: white;
                font-size: 12px;
                text-align: left;
                margin-left: 15px;
                margin-right: 15px;
            }
        """)
        QTimer.singleShot(2500, lambda: self.restore_button(button, original_text))

    def restore_button(self, button: QPushButton, original_text: str):
        try:
            button.setText(original_text)
            button.setStyleSheet("")
        except RuntimeError:
            pass

    def setup_hotkey(self):
        self.signal = HotkeySignal()
        self.signal.toggle_window_signal.connect(self.toggle_window)
        self.signal.close_app_signal.connect(self.close_app)

        def on_activate():
            self.signal.toggle_window_signal.emit()

        def on_close():
            self.signal.close_app_signal.emit()

        self.listener = keyboard.GlobalHotKeys({
            '<f8>': on_activate,
            '<f9>': on_close,
        })
        self.listener.start()

    def toggle_window(self):
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.activateWindow()
            self.input_field.setFocus()

    def close_app(self):
        print("[DEBUG] Закрытие приложения...")
        try:
            self.listener.stop()
        except Exception:
            pass
        QApplication.quit()

    def quick_search(self, query: str):
        self.input_field.setText(query)
        self.start_search()

    def start_search(self):
        query = self.input_field.text().strip()
        if not query:
            return
        self.output_label.setText("⏳ Думаю...")
        self.clear_offers()
        self.meta_label.setText("⏱ ...")
        self.meta_label.setStyleSheet("color: #8A9BB0;")
        self.input_field.clear()
        self.search_btn.setEnabled(False)

        start_time = time.perf_counter()
        self.worker = ApiWorker(query, self.memory, start_time)
        self.worker.result_ready.connect(self.on_result)
        self.worker.start()

    def on_result(self, data: dict):
        latency = data.get("latency", 0.0)
        source = data.get("source", "")
        badge_text = f"⏱ {latency:.2f} сек · {source}"
        self.meta_label.setText(badge_text)
        if latency > 3.0:
            self.meta_label.setStyleSheet("color: #FF7A45; font-weight: bold;")
        elif latency > 1.5:
            self.meta_label.setStyleSheet("color: #E6C200;")
        else:
            self.meta_label.setStyleSheet("color: #4CAF50; font-weight: bold;")

        self.output_label.setText(data.get("title", ""))
        self.clear_offers()

        offers = data.get("offers", [])
        if offers:
            for o in offers:
                plat = o["plat"]
                user = o["user"]
                status = o["status"]
                cmd = o["command"]
                status_icon = "🟢" if status == "online" else "🟡" if status == "ingame" else "⚪"
                btn_text = f"{status_icon} {plat} пл. — {user}   (📋 копировать /w)"
                btn = QPushButton(btn_text)
                btn.setObjectName("OfferBtn")
                btn.setToolTip(cmd)
                btn.clicked.connect(lambda checked, c=cmd, b=btn, t=btn_text: self.copy_command(c, b, t))
                self.offers_layout.addWidget(btn)

        self.adjustSize()
        self.search_btn.setEnabled(True)

        voice_text = data.get("voice_text", "")
        if voice_text and self.voice_enabled:
            threading.Thread(target=play_voice, args=(voice_text,), daemon=True).start()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.MouseButton.LeftButton and self.drag_pos is not None:
            self.move(event.globalPosition().toPoint() - self.drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self.drag_pos = None

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = BuddyWindow()
    window.show()
    sys.exit(app.exec())
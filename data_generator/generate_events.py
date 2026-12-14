"""
Генерация тестовых событий маркетплейса за N дней (контракт - docs/logging_contract.md).

Сценарии:
1. Рост аудитории от старта периода.
2. "Поломка поиска" в середине периода: results_count падает -> падает конверсия search->view.
3. "Исправление": конверсия возвращается к норме.

Запуск:  python generate_events.py
Результат: ../data/events.csv
"""

import csv
import os
import random
import uuid
from datetime import datetime, timedelta

# ---------- Параметры (в репозитории это config.py) ----------
START_DATE = datetime(2026, 10, 1, 0, 0, 0)   # старт генерации (UTC)
NUM_DAYS = 35                                  # дней данных
BASE_ACTIVE_USERS = 40                         # активных пользователей в день на старте
GROWTH_PER_DAY = 0.028                         # рост аудитории (~2.8% в день)

BREAK_START_DAY = 14   # с этого дня поиск "сломан"
BREAK_END_DAY = 21     # до этого дня (не включительно)
RESULTS_GOOD = (8, 45)   # сколько результатов находит поиск в норме
RESULTS_BAD = (0, 4)     # и когда сломан

DUP_RATE = 0.04            # 4% событий продублируются (тот же event_id)
MISSING_FIELD_RATE = 0.05  # доля событий с пустым опциональным полем

CATEGORIES = ["electronics", "furniture", "clothing", "auto", "hobby"]
QUERIES = {
    "electronics": ["iphone", "наушники", "ноутбук", "зарядка", "телевизор"],
    "furniture": ["диван", "стол", "шкаф", "кресло", "кровать"],
    "clothing": ["куртка", "кроссовки", "джинсы", "свитер", "платье"],
    "auto": ["шины", "масло", "багажник", "автомагнитола", "коврики"],
    "hobby": ["велосипед", "гитара", "спиннинг", "книги", "настолки"],
}

random.seed(42)

# ---------- Утилиты ----------

def is_weekend(dt: datetime) -> bool:
    return dt.weekday() >= 5  # суббота, воскресенье

def hour_weight(h: int, day: datetime) -> float:
    """Вес часа: вечерний пик, ночной минимум, выходные активнее."""
    w = 1.0
    if 18 <= h <= 22:
        w *= 1.6
    if 2 <= h <= 6:
        w *= 0.2
    if is_weekend(day):
        w *= 1.3
    return w

def results_count_for(day_index: int) -> int:
    """Сценарий поломки: в дни BREAK_START..BREAK_END поиск возвращает мало результатов."""
    if BREAK_START_DAY <= day_index < BREAK_END_DAY:
        return random.randint(*RESULTS_BAD)
    return random.randint(*RESULTS_GOOD)

def conversion_for(day_index: int, results: int) -> float:
    """Вероятность открыть товар после поиска: зависит от числа результатов и дня недели."""
    base = 0.62
    if results == 0:
        return 0.02                     # пустая выдача - почти никто не кликает
    if results <= 4:
        base = 0.22                     # бедная выдача - низкая конверсия (поломка)
    if is_weekend(START_DATE + timedelta(days=day_index)):
        base *= 1.05
    return min(base, 0.95)

# ---------- Генерация ----------

def generate() -> None:
    rows = []  # список словарей-событий

    total_users = int(BASE_ACTIVE_USERS * 2)  # запас, часть "догоняет" рост позже
    users = []
    for u in range(total_users):
        users.append({
            "user_id": f"u{10000 + u}",
            "anonymous_id": f"an{50000 + u}",
            "registered": False,
            "activity": random.choice(["low", "mid", "high"]),
        })

    for day_idx in range(NUM_DAYS):
        day = START_DATE + timedelta(days=day_idx)
        n_active = int(BASE_ACTIVE_USERS * (1 + GROWTH_PER_DAY) ** day_idx)

        for u in users[:n_active]:
            # Вероятность, что пользователь активен сегодня, зависит от типа
            p_active = {"low": 0.15, "mid": 0.5, "high": 0.95}[u["activity"]]
            if random.random() > p_active:
                continue

            # Сессии: 1-3 на активного в день
            for _ in range(random.randint(1, 3)):
                weights = [hour_weight(h, day) for h in range(24)]  # <-- исправленная строка
                hour = random.choices(range(24), weights=weights)[0]
                start = day.replace(hour=hour, minute=random.randint(0, 59))
                session_id = f"s{uuid.uuid4().hex[:12]}"
                device = random.choices(["mobile", "desktop"], weights=[0.7, 0.3])[0]
                platform = ("ios" if random.random() < 0.5 else "android") if device == "mobile" else "web"

                def ev(event_name, ts, **params):
                    """Собрать событие по контракту из Части 2."""
                    e = {
                        "event_id": str(uuid.uuid4()),
                        "event_name": event_name,
                        "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                        "user_id": u["user_id"] if u["registered"] else "",
                        "anonymous_id": u["anonymous_id"],
                        "session_id": session_id,
                        "device_type": device,
                        "platform": platform,
                        "search_query": "", "results_count": "", "category_id": "",
                        "filters_used": "", "product_id": "", "source": "",
                        "registration_method": "", "price": "",
                    }
                    e.update(params)
                    rows.append(e)

                # Шаг 1: иногда открывают каталог
                if random.random() < 0.6:
                    ev("catalog_viewed", start,
                       category_id=random.choice(CATEGORIES) if random.random() > MISSING_FIELD_RATE else "")

                # Шаг 2: регистрация (однократная), после неё user_id заполняется
                if not u["registered"] and random.random() < 0.25:
                    u["registered"] = True
                    ev("user_registered", start + timedelta(minutes=1),
                       registration_method=random.choice(["email", "phone", "social"]))

                # Шаг 3: несколько поисков с просмотрами
                for s in range(random.randint(1, 4)):
                    ts = start + timedelta(minutes=2 + s * random.randint(2, 8))
                    cat = random.choice(CATEGORIES)
                    query = random.choice(QUERIES[cat])
                    results = results_count_for(day_idx)
                    ev("search_performed", ts,
                       search_query=query,
                       results_count=results,
                       category_id=cat if random.random() > MISSING_FIELD_RATE else "",
                       filters_used="price" if random.random() < 0.4 else "")

                    # После поиска с некоторой вероятностью открывают товар (конверсия)
                    if random.random() < conversion_for(day_idx, results):
                        ev("product_viewed", ts + timedelta(seconds=random.randint(5, 120)),
                           product_id=f"p{random.randint(1000, 9999)}",
                           category_id=cat,
                           source="search")

                # Шаг 4: редко публикуют объявление (в основном "high" пользователи)
                p_post = {"low": 0.01, "mid": 0.03, "high": 0.08}[u["activity"]]
                if random.random() < p_post:
                    ev("product_created", start + timedelta(minutes=random.randint(10, 40)),
                       product_id=f"p{random.randint(1000, 9999)}",
                       category_id=random.choice(CATEGORIES),
                       price=random.randint(500, 150000) if random.random() > MISSING_FIELD_RATE else "")

    # Дубликаты: часть событий записывается повторно с тем же event_id
    dup_k = int(len(rows) * DUP_RATE)
    rows.extend(random.sample(rows, k=dup_k))

    fieldnames = ["event_id", "event_name", "timestamp", "user_id", "anonymous_id",
                  "session_id", "device_type", "platform", "search_query",
                  "results_count", "category_id", "filters_used", "product_id",
                  "source", "registration_method", "price"]
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "events.csv")
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    print(f"Готово: {out_path}")
    print(f"Уникальных событий: {len(rows) - dup_k}, с дубликатами: {len(rows)} (дублей {dup_k})")

if __name__ == "__main__":
    generate()
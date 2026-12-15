import httpx

items_cache = []

def get_market_items():
    global items_cache
    if not items_cache:
        print("Загружаю список предметов с warframe.market...")
        headers = {
            "User-Agent": "WarframeBuddy/0.1 (educational project; contact: student@example.com)",
            "Accept": "application/json",
            "Language": "en",
            "Platform": "pc"
        }
        r = httpx.get("https://api.warframe.market/v2/items", headers=headers, timeout=15)
        if r.status_code == 200:
            items_cache = r.json().get("data", [])
            print(f"Успешно загружено {len(items_cache)} предметов.")
        else:
            print("Ошибка загрузки:", r.status_code)
    return items_cache

def find_item_slug(name: str):
    items = get_market_items()
    name = name.lower().strip()
    best_match = None
    
    for item in items:
        # Достаем английское название из вложенного словаря i18n
        i18n = item.get("i18n", {})
        en_data = i18n.get("en", {})
        orig_name = en_data.get("name", "")
        
        item_name = orig_name.lower().strip()
        item_slug = item.get("slug", "")

        if not item_name:
            continue
        
        # 1. Ищем сет (например "revenant prime" -> "revenant prime set")
        if name + " set" == item_name:
            return item_slug, orig_name
        # 2. Точное совпадение
        elif name == item_name:
            best_match = (item_slug, orig_name)
        # 3. Частичное совпадение (если точного нет)
        elif name in item_name and not best_match:
            best_match = (item_slug, orig_name)

    return best_match if best_match else (None, None)

def get_top_sell_orders(slug: str):
    url = f"https://api.warframe.market/v2/orders/item/{slug}/top"
    headers = {
        "User-Agent": "WarframeBuddy/0.1 (educational project)",
        "Language": "en",
        "Platform": "pc",
        "Accept": "application/json"
    }
    r = httpx.get(url, headers=headers, timeout=10)

    if r.status_code != 200:
        print(f"Ошибка получения ордеров: {r.status_code}")
        print(r.text[:300])
        return []

    data = r.json()
    sells = data.get("data", {}).get("sell", [])
    
    print(f"\nТоп-5 предложений на продажу для {slug}:")
    for o in sells[:5]:
        user = o.get("user", {})
        print(f"  {o.get('platinum')} пл. — {user.get('ingameName')} ({user.get('status')})")
    return sells

if __name__ == "__main__":
    query = "revenant prime"
    print(f"Ищем: {query}")
    slug, real_name = find_item_slug(query)
    
    print(f"Найден предмет: {real_name}")
    print(f"Slug для API: {slug}")
    
    if slug:
        get_top_sell_orders(slug)
    else:
        print("Предмет не найден.")
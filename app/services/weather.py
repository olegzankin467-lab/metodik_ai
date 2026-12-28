import asyncio
import json
import urllib.parse
import urllib.request


def _get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "metodik-ai-bot/1.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _geocode_sync(query: str) -> tuple[float, float, str] | None:
    # 1. Try Open-Meteo geocoding first
    geo_url = (
        "https://geocoding-api.open-meteo.com/v1/search?"
        + urllib.parse.urlencode({"name": query, "count": 1, "language": "ru", "format": "json"})
    )
    try:
        geo = _get_json(geo_url)
        results = geo.get("results") or []
        if results:
            loc = results[0]
            admin = loc.get("admin1")
            label = f"{loc.get('name', query)}, {admin}" if admin else loc.get("name", query)
            return loc["latitude"], loc["longitude"], label
    except Exception:
        pass

    # 2. Fallback: OpenStreetMap Nominatim (finds small villages & oblast queries)
    nom_url = (
        "https://nominatim.openstreetmap.org/search?"
        + urllib.parse.urlencode({"q": query, "format": "json", "limit": 1, "accept-language": "ru"})
    )
    try:
        req = urllib.request.Request(nom_url, headers={"User-Agent": "metodik-ai-bot/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data:
            item = data[0]
            name = item.get("display_name", query).split(",")[0:2]
            return float(item["lat"]), float(item["lon"]), ", ".join(p.strip() for p in name)
    except Exception:
        pass

    return None


def _fetch_weather_sync(city: str) -> dict | None:
    coords = _geocode_sync(city)
    if not coords:
        return None

    lat, lon, resolved_name = coords

    fc_url = (
        "https://api.open-meteo.com/v1/forecast?"
        + urllib.parse.urlencode({
            "latitude": lat,
            "longitude": lon,
            "current": "relative_humidity_2m,wind_speed_10m",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max,relative_humidity_2m_mean",
            "wind_speed_unit": "ms",
            "timezone": "Europe/Moscow",
            "forecast_days": 2,
        })
    )
    fc = _get_json(fc_url)
    daily = fc.get("daily", {})
    current = fc.get("current", {})
    return {
        "city": resolved_name,
        "today_max": daily.get("temperature_2m_max", [None, None])[0],
        "today_min": daily.get("temperature_2m_min", [None, None])[0],
        "today_rain": daily.get("precipitation_sum", [0, 0])[0] or 0,
        "today_wind": current.get("wind_speed_10m", daily.get("wind_speed_10m_max", [0, 0])[0]) or 0,
        "today_humidity": current.get("relative_humidity_2m", daily.get("relative_humidity_2m_mean", [0, 0])[0]) or 0,
        "tomorrow_max": daily.get("temperature_2m_max", [None, None])[1],
        "tomorrow_min": daily.get("temperature_2m_min", [None, None])[1],
        "tomorrow_rain": daily.get("precipitation_sum", [0, 0])[1] or 0,
        "tomorrow_wind": daily.get("wind_speed_10m_max", [0, 0])[1] or 0,
        "tomorrow_humidity": daily.get("relative_humidity_2m_mean", [0, 0])[1] or 0,
    }


def format_weather_card(w: dict) -> str:
    tips = []
    if w["tomorrow_min"] is not None and w["tomorrow_min"] < 10:
        tips.append("Ночью прохладно — рассаду и теплолюбивые культуры держите в тепле, высадку лучше отложить.")
    if w["tomorrow_rain"] >= 1.0:
        tips.append("Завтра ожидается дождь — обработку по листу лучше перенести на сухой день.")
    if w["tomorrow_wind"] >= 7.0:
        tips.append("Завтра сильный ветер — опрыскивание по листу лучше отложить, препарат снесёт.")
    if w["tomorrow_humidity"] >= 80 and (w["tomorrow_min"] or 0) <= 15:
        tips.append("Высокая влажность и прохлада — следите за проветриванием, чтобы не появились грибки.")
    if not tips:
        tips.append("Погода спокойная — полив, подкормки и обработки по листу можно проводить по графику.")

    return (
        f"<b>☀️ Погода — {w['city']}</b>\n\n"
        f"<b>Сегодня</b>\n"
        f"• Днём: {w['today_max']:+.0f}°C  |  Ночью: {w['today_min']:+.0f}°C\n"
        f"• Ветер: {w['today_wind']:.0f} м/с  |  Влажность: {w['today_humidity']:.0f}%\n"
        f"• Осадки: {w['today_rain']:.1f} мм\n\n"
        f"<b>Завтра</b>\n"
        f"• Днём: {w['tomorrow_max']:+.0f}°C  |  Ночью: {w['tomorrow_min']:+.0f}°C\n"
        f"• Ветер: до {w['tomorrow_wind']:.0f} м/с  |  Влажность: {w['tomorrow_humidity']:.0f}%\n"
        f"• Осадки: {w['tomorrow_rain']:.1f} мм\n\n"
        f"<b>💡 Рекомендация для огорода</b>\n"
        + "\n".join(f"• {t}" for t in tips)
    )


async def get_weather_text(city: str) -> str:
    w = await asyncio.to_thread(_fetch_weather_sync, city)
    if not w:
        return f"Не удалось найти город «{city}». Попробуйте написать по-другому, например: /weather Москва"
    return format_weather_card(w)

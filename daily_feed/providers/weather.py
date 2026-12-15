from datetime import datetime, timedelta

from ..models import CST, FeedItem

NMC = "https://www.nmc.cn/rest"


def parse_weather(data: dict, city: str, now: datetime) -> list[FeedItem]:
    """Discard missing measurements and out-of-date forecasts.

    Args:
        data: NMC station report.
        city: Expected station name.
        now: Issue time in UTC+8.

    Returns:
        Today’s local observations and forecast.
    """
    real = data["real"]
    if real["station"]["city"] != city:
        raise ValueError("Station mismatch")
    parts = []
    observed = real["weather"]
    stamp = datetime.fromisoformat(real["publish_time"]).replace(tzinfo=CST)
    if (
        timedelta(0) <= now - stamp < timedelta(hours=3)
        and -100 < observed["temperature"] < 80
    ):
        parts.append(f"{stamp:%H:%M} 实况 {observed['temperature']:g}°C")
        if 0 <= observed["humidity"] <= 100:
            parts.append(f"湿度 {observed['humidity']:g}%")
        wind = real["wind"]["direct"] + real["wind"]["power"]
        if "9999" not in wind:
            parts.append(wind)
    extra = []
    if parts and -100 < observed.get("feelst", 9999) < 80:
        extra.append(f"体感 {observed['feelst']:g}°C")
    for key, name in (("sunrise", "日出"), ("sunset", "日落")):
        value = real.get("sunriseSunset", {}).get(key, "")
        if value and value.startswith(now.strftime("%Y-%m-%d ")) and len(value) >= 16:
            extra.append(f"{name} {value[11:16]}")
    forecasts = []
    for day in data["predict"]["detail"]:
        if day["date"] != now.date().isoformat():
            continue
        for field, label in (("day", "白天"), ("night", "夜间")):
            val = day[field]["weather"]
            if (
                val["info"] not in ("9999", "-", "")
                and -100 < float(val["temperature"]) < 80
            ):
                forecasts.append(f"{label}{val['info']} {val['temperature']}°C")
    if not parts and not forecasts:
        raise ValueError("Stale weather data")
    return [
        FeedItem(
            city + "   " + "   ".join(forecasts),
            "  ·  ".join(parts),
            "  ·  ".join(extra),
        )
    ]

"""Daily forecasts from the National Meteorological Center."""

from datetime import datetime, timedelta

from ..models import CST, FeedItem, WeatherCard
from ..profiles import ColumnOptions

NMC = "https://www.nmc.cn/rest"


def _number(value, low, high):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if low <= value <= high else None


def _wind(data):
    direct, power = (str(data.get(k) or "") for k in ("direct", "power"))
    return " ".join(v for v in (direct, power) if v and v not in ("9999", "-"))


def parse_weather(
    data: dict, city: str, now: datetime, options: ColumnOptions | None = None
) -> list[FeedItem]:
    """Pair the issue date's forecast with a recent station observation.

    Args:
        data: NMC station response.
        city: Expected station name.
        now: Issue time in China Standard Time.
        options: Fields selected for this edition.

    Returns:
        A single daily weather row.

    Raises:
        ValueError: The station or forecast date does not match.
    """
    options = options or ColumnOptions()
    forecast = data.get("predict") or {}
    real = data.get("real") or {}
    station = forecast.get("station") or real.get("station", {})
    if station.get("city") != city:
        raise ValueError("Station mismatch")
    if (real.get("station") or {}).get("city", city) != city:
        real = {}
    day = next(
        (
            row
            for row in forecast.get("detail") or []
            if row.get("date") == now.date().isoformat()
        ),
        {},
    )
    chart = next(
        (
            row
            for row in data.get("tempchart") or []
            if row.get("time") == now.strftime("%Y/%m/%d")
        ),
        {},
    )
    conditions = []
    temperatures = []
    winds = []
    for period, extreme in (("day", "max_temp"), ("night", "min_temp")):
        entry = day.get(period) or {}
        weather = entry.get("weather") or {}
        condition = next(
            (
                s
                for s in (weather.get("info"), chart.get(f"{period}_text"))
                if s and s not in ("9999", 9999, "-")
            ),
            "",
        )
        conditions.append(condition)
        temp = None
        for value in (chart.get(extreme), weather.get("temperature")):
            temp = _number(value, -95, 70)
            if temp is not None:
                break
        temperatures.append(temp)
        label = _wind(entry.get("wind") or {})
        if label and label not in winds:
            winds.append(label)
    high, low = temperatures
    daytime, night = conditions
    if daytime and night:
        sky = daytime if daytime == night else f"{daytime}转{night}"
    elif daytime:
        sky = f"白天{daytime}"
    else:
        sky = f"夜间{night}" if night else ""
    if low is not None and high is not None and low <= high:
        temp_range = f"{low:g}～{high:g}°C"
    elif low is not None:
        temp_range = f"{low:g}°C" if not daytime and night else f"最低 {low:g}°C"
    else:
        temp_range = f"最高 {high:g}°C" if high is not None else ""
    observed = current = ""
    metrics = []
    try:
        stamp = datetime.fromisoformat(real.get("publish_time") or "")
        stamp = stamp.astimezone(CST) if stamp.tzinfo else stamp.replace(tzinfo=CST)
    except (TypeError, ValueError):
        stamp = None
    if (
        options.live
        and stamp
        and stamp.date() == now.date()
        and timedelta(0) <= now - stamp < timedelta(hours=3)
    ):
        weather = real.get("weather") or {}
        wind = real.get("wind") or {}
        value = _number(weather.get("temperature"), -95, 70)
        if value is not None:
            observed = stamp.strftime("%H:%M")
            current = f"{value:g}°C"
            for enabled, label, raw, low_bound, high_bound, unit in [
                (options.feels_like, "体感", weather.get("feelst"), -110, 90, "°C"),
                (options.humidity, "湿度", weather.get("humidity"), 0, 100, "%"),
                (options.wind_speed, "风速", wind.get("speed"), 0, 150, " m/s"),
                (options.rain, "降水", weather.get("rain"), 0, 1000, " mm"),
                (
                    options.pressure,
                    "气压",
                    weather.get("airpressure"),
                    300,
                    1100,
                    " hPa",
                ),
            ]:
                number = _number(raw, low_bound, high_bound)
                if enabled and number is not None:
                    metrics.append((label, f"{number:g}{unit}"))
            if options.live_wind and (label := _wind(wind)):
                metrics.append(("风况", label))
    if not (temp_range or sky or current):
        raise ValueError("No weather available")
    if options.forecast_wind and winds:
        metrics.append(("预报风况", "转".join(winds)))
    if options.detail:
        for key, name in (("sunrise", "日出"), ("sunset", "日落")):
            try:
                value = datetime.fromisoformat(
                    (real.get("sunriseSunset") or {}).get(key) or ""
                )
            except (ValueError, TypeError):
                continue
            if value.date() == now.date():
                metrics.append((name, value.strftime("%H:%M")))
    card = WeatherCard(
        city,
        sky,
        temp_range,
        (sky or "温度") if options.covers else "",
        observed,
        current,
        tuple(metrics),
    )
    return [
        FeedItem(
            f"{city}   今日 {sky} {temp_range}".strip(),
            note=f"实况 {observed}  {current}" if observed else "",
            weather=card,
        )
    ]

"""AI 聊天工具模块 - 提供 IP 城市查询、天气查询等功能"""
import httpx
from redis.asyncio import Redis
from app.config.setting import settings
from app.core.logger import log

IP_LOCATION_CACHE_KEY = "ai:ip:city:"
IP_LOCATION_CACHE_TTL = 60 * 60 * 24

# Geocoding 坐标缓存 key 前缀和 TTL（城市坐标不常变，缓存 24 小时）
GEO_CACHE_KEY = "ai:geo:coord:"
GEO_CACHE_TTL = 60 * 60 * 24

# 内网 IP 段
INTERNAL_IP_PREFIXES = (
    "10.",
    "172.16.", "172.17.", "172.18.", "172.19.",
    "172.20.", "172.21.", "172.22.", "172.23.",
    "172.24.", "172.25.", "172.26.", "172.27.",
    "172.28.", "172.29.", "172.30.", "172.31.",
    "192.168.",
    "127.",
    "localhost",
)


def _is_internal_ip(ip: str) -> bool:
    """判断是否为内网 IP 或本地回环地址"""
    if not ip:
        return False
    ip_lower = ip.lower()
    if ip_lower in ("localhost", "::1", "0.0.0.0"):
        return True
    if ip_lower == "127.0.0.1":
        return True
    for prefix in INTERNAL_IP_PREFIXES:
        if ip.startswith(prefix):
            return True
    return False


async def get_city_by_ip(ip: str | None = None) -> str:
    """
    根据 IP 地址查询所在城市名称（带 Redis 缓存）。

    适用场景：
    - 用户询问天气时，需要先获取用户所在城市
    - 用户询问当地资讯、活动等信息
    - 其他需要知道用户地理位置的场景

    参数:
        ip: IP 地址。如果为空，自动获取公网 IP。

    返回:
        str: 城市名称，如 "Shenzhen"。如果查询失败，返回空字符串。
    """
    if not ip:
        ip = await _get_public_ip()
        if not ip:
            log.warning("无法获取公网 IP 地址")
            return ""

    # 内网 IP 或本地回环地址直接返回深圳
    if _is_internal_ip(ip):
        log.debug(f"IP {ip} 为内网/本地地址，直接返回深圳")
        return "Shenzhen"

    city = await _get_city_with_cache(ip)
    return city


async def _get_public_ip() -> str | None:
    """获取本机公网 IP 地址"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get("https://api.ipify.org?format=json")
            if resp.status_code == 200:
                data = resp.json()
                ip = data.get("ip")
                log.debug(f"获取到公网 IP: {ip}")
                return ip
    except Exception as e:
        log.warning(f"获取公网 IP 失败: {e}")
    return None


async def _get_city_with_cache(ip: str) -> str:
    """从缓存或 API 获取城市"""
    cache_key = f"{IP_LOCATION_CACHE_KEY}{ip}"
    redis_client = None

    # 尝试创建 Redis 连接
    try:
        if settings.REDIS_ENABLE:
            redis_client = Redis.from_url(
                url=settings.REDIS_URI,
                encoding="utf-8",
                decode_responses=True,
            )
            cached = await redis_client.get(cache_key)
            if cached:
                log.debug(f"IP {ip} 城市缓存命中: {cached}")
                await redis_client.close()
                return cached
    except Exception as e:
        log.warning(f"Redis 缓存读取失败: {e}")
        if redis_client:
            await redis_client.close()
        redis_client = None

    city = await _query_ip_location(ip)

    if city:
        try:
            if redis_client is None and settings.REDIS_ENABLE:
                redis_client = Redis.from_url(
                    url=settings.REDIS_URI,
                    encoding="utf-8",
                    decode_responses=True,
                )
            if redis_client:
                await redis_client.setex(cache_key, IP_LOCATION_CACHE_TTL, city)
                log.debug(f"IP {ip} 城市已缓存: {city}")
        except Exception as e:
            log.warning(f"Redis 缓存写入失败: {e}")
        finally:
            if redis_client:
                await redis_client.close()

    return city


async def _query_ip_location(ip: str) -> str:
    """调用 ipinfo.io API 获取城市"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"https://ipinfo.io/{ip}/json")
            if resp.status_code == 200:
                data = resp.json()
                city = data.get("city", "")
                if city:
                    log.debug(f"IP {ip} 定位结果: {city}")
                    return city
                log.warning(f"IP {ip} 定位结果无城市信息: {data}")
    except Exception as e:
        log.warning(f"IP {ip} 定位请求失败: {e}")
    return ""


# ------------------------------------------------------------------ #
#  天气查询工具
# ------------------------------------------------------------------ #

WEATHER_API_KEY = "weather_api_key"  # 替换为实际 API Key（如和风天气）

# 共享 httpx 客户端单例（天气查询用，复用 TLS 连接）
_weather_http_client: httpx.AsyncClient | None = None


def _get_weather_http_client() -> httpx.AsyncClient:
    """获取或创建共享的天气查询 httpx 客户端"""
    global _weather_http_client
    if _weather_http_client is None or _weather_http_client.is_closed:
        _weather_http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(10.0, connect=5.0),
            limits=httpx.Limits(
                max_connections=10,
                max_keepalive_connections=5,
                keepalive_expiry=120,
            ),
        )
    return _weather_http_client


async def _get_geo_coords(client: httpx.AsyncClient, city: str) -> tuple[float | None, float | None]:
    """获取城市经纬度坐标（带 Redis 缓存，坐标不常变，缓存 24 小时）"""
    cache_key = f"{GEO_CACHE_KEY}{city}"

    # 1. 尝试从 Redis 获取缓存的坐标
    try:
        if settings.REDIS_ENABLE:
            redis_client = Redis.from_url(
                url=settings.REDIS_URI,
                encoding="utf-8",
                decode_responses=True,
            )
            cached = await redis_client.get(cache_key)
            await redis_client.close()
            if cached:
                parts = cached.split(",")
                if len(parts) == 2:
                    log.debug(f"城市 {city} 坐标缓存命中: {cached}")
                    return float(parts[0]), float(parts[1])
    except Exception as e:
        log.warning(f"Redis 坐标缓存读取失败: {e}")

    # 2. 调用 geocoding API 查询坐标
    try:
        geo_resp = await client.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1, "language": "zh", "format": "json"},
        )
        if geo_resp.status_code != 200:
            return None, None

        geo_data = geo_resp.json()
        results = geo_data.get("results")
        if not results:
            log.warning(f"未找到城市 {city} 的坐标")
            return None, None

        lat = results[0].get("latitude")
        lon = results[0].get("longitude")

        # 3. 缓存坐标到 Redis
        if lat is not None and lon is not None:
            try:
                if settings.REDIS_ENABLE:
                    redis_client = Redis.from_url(
                        url=settings.REDIS_URI,
                        encoding="utf-8",
                        decode_responses=True,
                    )
                    await redis_client.setex(cache_key, GEO_CACHE_TTL, f"{lat},{lon}")
                    log.debug(f"城市 {city} 坐标已缓存: {lat},{lon}")
                    await redis_client.close()
            except Exception as e:
                log.warning(f"Redis 坐标缓存写入失败: {e}")

        return lat, lon
    except Exception as e:
        log.warning(f"城市 {city} 坐标查询失败: {e}")
        return None, None


async def get_weather_by_ip(ip: str | None = None) -> str:
    """
    根据 IP 地址查询当前天气信息（带 Redis 缓存）。

    参数:
        ip: IP 地址。如果为空，自动获取公网 IP。

    返回:
        str: 天气描述，如 "25°C，晴，东风2级，湿度60%"。查询失败返回空字符串。
    """
    city = await get_city_by_ip(ip)
    if not city:
        return ""

    return await _get_weather_with_cache(city)


async def get_weather(city: str) -> str:
    """
    查询指定城市当前天气（气温、天气现象、风、湿度等）。

    当用户询问「某地天气」「北京天气怎么样」等包含明确城市名的问题时必须调用本工具；
    city 为中文或英文城市名，例如：北京、上海、Beijing、Guangzhou。
    """
    city = (city or "").strip()
    if not city:
        return "未提供城市名称，无法查询天气。"
    weather = await _get_weather_with_cache(city)
    if not weather:
        return f"暂时无法获取「{city}」的天气数据，请核对城市名称或稍后重试。"
    return weather


async def _get_weather_with_cache(city: str) -> str:
    """从缓存或 API 获取天气，带缓存"""
    cache_key = f"ai:weather:{city}"
    redis_client = None

    try:
        if settings.REDIS_ENABLE:
            redis_client = Redis.from_url(
                url=settings.REDIS_URI,
                encoding="utf-8",
                decode_responses=True,
            )
            cached = await redis_client.get(cache_key)
            if cached:
                log.debug(f"城市 {city} 天气缓存命中: {cached}")
                await redis_client.close()
                return cached
    except Exception as e:
        log.warning(f"Redis 缓存读取失败: {e}")
        if redis_client:
            await redis_client.close()
        redis_client = None

    weather = await _query_weather(city)

    if weather:
        try:
            if redis_client is None and settings.REDIS_ENABLE:
                redis_client = Redis.from_url(
                    url=settings.REDIS_URI,
                    encoding="utf-8",
                    decode_responses=True,
                )
            if redis_client:
                # 天气缓存 30 分钟
                await redis_client.setex(cache_key, 60 * 30, weather)
                log.debug(f"城市 {city} 天气已缓存: {weather}")
        except Exception as e:
            log.warning(f"Redis 缓存写入失败: {e}")
        finally:
            if redis_client:
                await redis_client.close()

    return weather


async def _query_weather(city: str) -> str:
    """调用天气 API 获取天气信息（使用 Open-Meteo 免费 API）"""
    try:
        # 使用共享 httpx 客户端，复用 TLS 连接避免重复握手
        async with _get_weather_http_client() as client:
            # 先尝试从 Redis 缓存获取城市坐标（坐标不常变，缓存 24h）
            lat, lon = await _get_geo_coords(client, city)
            if lat is None or lon is None:
                return ""

            # 使用 Open-Meteo Weather API 获取天气
            weather_resp = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current_weather": True,
                    "hourly": "temperature_2m,relativehumidity_2m,weathercode",
                    "timezone": "auto",
                    "forecast_days": 1,
                },
            )
            if weather_resp.status_code != 200:
                return ""

            w_data = weather_resp.json()
            current = w_data.get("current_weather", {})
            hourly = w_data.get("hourly", {})

            temp = current.get("temperature", 0)
            wind_speed = current.get("windspeed", 0)
            weather_code = current.get("weathercode", 0)
            humidity = hourly.get("relativehumidity_2m", [0])[0] if hourly.get("relativehumidity_2m") else 0

            weather_desc = _weather_code_to_desc(weather_code)
            wind_desc = _wind_speed_to_desc(wind_speed)

            weather_text = f"当前温度 {temp}°C，{weather_desc}，{wind_desc}，湿度 {humidity}%"
            log.debug(f"城市 {city} 天气查询结果: {weather_text}")
            return weather_text

    except Exception as e:
        log.warning(f"城市 {city} 天气查询失败: {e}")
    return ""


def _weather_code_to_desc(code: int) -> str:
    """将 WMO 天气代码转为中文描述"""
    weather_map = {
        0: "晴",
        1: "晴间多云",
        2: "多云",
        3: "阴",
        45: "雾",
        48: "霜雾",
        51: "小毛毛雨",
        53: "中毛毛雨",
        55: "大毛毛雨",
        61: "小雨",
        63: "中雨",
        65: "大雨",
        71: "小雪",
        73: "中雪",
        75: "大雪",
        77: "雪粒",
        80: "小阵雨",
        81: "中阵雨",
        82: "大阵雨",
        85: "小阵雪",
        86: "大阵雪",
        95: "雷暴",
        96: "雷暴+小冰雹",
        99: "雷暴+大冰雹",
    }
    return weather_map.get(code, f"天气代码{code}")


def _wind_speed_to_desc(speed: float) -> str:
    """将风速转为中文描述"""
    if speed < 1:
        return "无风"
    elif speed < 6:
        return "软风"
    elif speed < 12:
        return "轻风"
    elif speed < 20:
        return "微风"
    elif speed < 29:
        return "和风"
    elif speed < 39:
        return "清风"
    elif speed < 50:
        return "强风"
    elif speed < 62:
        return "疾风"
    elif speed < 75:
        return "大风"
    elif speed < 89:
        return "烈风"
    elif speed < 103:
        return "狂风"
    else:
        return "暴风"

"""星座计算工具"""
from typing import Optional


def get_zodiac_sign(month: int, day: int) -> str:
    """根据月份和日期计算星座
    
    Args:
        month: 月份 (1-12)
        day: 日期 (1-31)
        
    Returns:
        星座名称
    """
    if (month == 3 and day >= 21) or (month == 4 and day <= 19):
        return "白羊座"
    elif (month == 4 and day >= 20) or (month == 5 and day <= 20):
        return "金牛座"
    elif (month == 5 and day >= 21) or (month == 6 and day <= 20):
        return "双子座"
    elif (month == 6 and day >= 21) or (month == 7 and day <= 22):
        return "巨蟹座"
    elif (month == 7 and day >= 23) or (month == 8 and day <= 22):
        return "狮子座"
    elif (month == 8 and day >= 23) or (month == 9 and day <= 22):
        return "处女座"
    elif (month == 9 and day >= 23) or (month == 10 and day <= 22):
        return "天秤座"
    elif (month == 10 and day >= 23) or (month == 11 and day <= 21):
        return "天蝎座"
    elif (month == 11 and day >= 22) or (month == 12 and day <= 21):
        return "射手座"
    elif (month == 12 and day >= 22) or (month == 1 and day <= 19):
        return "摩羯座"
    elif (month == 1 and day >= 20) or (month == 2 and day <= 18):
        return "水瓶座"
    else:
        return "双鱼座"


def get_zodiac_from_birthday(birthday_int: int) -> Optional[str]:
    """从生日整数格式计算星座
    
    Args:
        birthday_int: 生日整数格式，如 19981206
        
    Returns:
        星座名称，如果格式错误返回 None
    """
    try:
        # 解析生日格式：19981206
        birth_year = birthday_int // 10000
        birth_month = (birthday_int // 100) % 100
        birth_day = birthday_int % 100
        
        # 验证日期合理性
        if birth_month < 1 or birth_month > 12:
            return None
        if birth_day < 1 or birth_day > 31:
            return None
            
        return get_zodiac_sign(birth_month, birth_day)
    except Exception:
        return None


def get_age_from_birthday(birthday_int: int) -> Optional[int]:
    """从生日整数格式计算年龄
    
    Args:
        birthday_int: 生日整数格式，如 19981206
        
    Returns:
        年龄，如果格式错误返回 None
    """
    try:
        from datetime import datetime
        
        # 解析生日格式：19981206
        birth_year = birthday_int // 10000
        
        current_year = datetime.now().year
        age = current_year - birth_year
        
        return age
    except Exception:
        return None

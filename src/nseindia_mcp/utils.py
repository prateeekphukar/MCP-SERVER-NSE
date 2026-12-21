"""Utility functions for NSE India MCP Server"""

import re
import time
import asyncio
from typing import Optional, List, Dict, Any, Union
from datetime import datetime, date, timedelta
from decimal import Decimal
import json


def format_number(value: Any, decimals: int = 2) -> Optional[float]:
    """Format a number with specified decimals"""
    if value is None:
        return None
    try:
        return round(float(value), decimals)
    except (ValueError, TypeError):
        return None


def format_percentage(value: Any, decimals: int = 2) -> Optional[float]:
    """Format a percentage value"""
    if value is None:
        return None
    try:
        return round(float(value), decimals)
    except (ValueError, TypeError):
        return None


def format_volume(value: Any) -> Optional[int]:
    """Format volume value"""
    if value is None:
        return None
    try:
        if isinstance(value, str):
            # NSE sends some volumes as "98.47 K", "7,359.08 L" (lakh) or "1.2 Cr" (crore)
            number, _, unit = value.replace(",", "").strip().partition(" ")
            return round(float(number) * {"": 1, "K": 1e3, "L": 1e5, "Cr": 1e7}[unit])
        return int(float(value))
    except (ValueError, TypeError, KeyError):
        return None


def format_large_number(value: Any) -> Optional[str]:
    """Format large numbers with K, M, B suffixes"""
    if value is None:
        return None
    try:
        num = float(value)
        if num >= 1_000_000_000_000:
            return f"{num / 1_000_000_000_000:.2f}T"
        elif num >= 1_000_000_000:
            return f"{num / 1_000_000_000:.2f}B"
        elif num >= 1_000_000:
            return f"{num / 1_000_000:.2f}M"
        elif num >= 1_000:
            return f"{num / 1_000:.2f}K"
        return f"{num:.2f}"
    except (ValueError, TypeError):
        return None


def parse_date(date_str: Optional[str]) -> Optional[date]:
    """Parse date string to date object"""
    if not date_str:
        return None
    for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    return None


def parse_datetime(datetime_str: Optional[str]) -> Optional[datetime]:
    """Parse datetime string to datetime object"""
    if not datetime_str:
        return None
    formats = [
        "%d-%m-%Y %H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%d/%m/%Y %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%SZ",
        "%d-%m-%YT%H:%M:%S",
        "%d-%b-%Y %H:%M:%S",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(datetime_str, fmt)
        except ValueError:
            continue
    return None


def format_date(date_obj: Optional[date], fmt: str = "%d-%m-%Y") -> Optional[str]:
    """Format date object to string"""
    if not date_obj:
        return None
    return date_obj.strftime(fmt)


def format_datetime(datetime_obj: Optional[datetime], fmt: str = "%d-%m-%Y %H:%M:%S") -> Optional[str]:
    """Format datetime object to string"""
    if not datetime_obj:
        return None
    return datetime_obj.strftime(fmt)


def get_nse_time() -> datetime:
    """Get current time in NSE timezone (IST)"""
    import pytz
    ist = pytz.timezone("Asia/Kolkata")
    return datetime.now(ist)


def clean_symbol(symbol: Optional[str]) -> Optional[str]:
    """Clean and normalize stock symbol"""
    if not symbol:
        return None
    # Remove common suffixes
    symbol = re.sub(r"\s*[-–]\s*EQ$", "", symbol.strip())
    symbol = symbol.strip().upper()
    return symbol


def get_date_range(
    start_date: Optional[Union[str, date]] = None,
    end_date: Optional[Union[str, date]] = None,
    days: Optional[int] = None
) -> tuple[date, date]:
    """Get date range for historical data"""
    if days:
        end = date.today()
        start = end - timedelta(days=days)
        return start, end
    
    if isinstance(start_date, str):
        start_date = parse_date(start_date)
    if isinstance(end_date, str):
        end_date = parse_date(end_date)
    
    end = end_date or date.today()
    start = start_date or (end - timedelta(days=30))
    
    return start, end


def calculate_percentage_change(current: float, previous: float) -> float:
    """Calculate percentage change between two values"""
    if previous == 0:
        return 0.0
    return round(((current - previous) / previous) * 100, 2)


def calculate_change(current: float, previous: float) -> float:
    """Calculate absolute change between two values"""
    return round(current - previous, 2)


def batch_data(data: List[Any], batch_size: int = 50) -> List[List[Any]]:
    """Split data into batches"""
    return [data[i:i + batch_size] for i in range(0, len(data), batch_size)]


def retry_decorator(
    max_retries: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: tuple = (Exception,)
):
    """Retry decorator with exponential backoff"""
    from functools import wraps
    
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            current_delay = delay
            for attempt in range(max_retries):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    if attempt == max_retries - 1:
                        raise
                    await asyncio.sleep(current_delay)
                    current_delay *= backoff
        return wrapper
    return decorator


def to_snake_case(name: str) -> str:
    """Convert camelCase to snake_case"""
    s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', name)
    return re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()


def parse_json_safe(json_str: str) -> Optional[Dict]:
    """Safely parse JSON string"""
    try:
        return json.loads(json_str)
    except (json.JSONDecodeError, TypeError):
        return None


def format_response(data: Any, success: bool = True, error: Optional[str] = None) -> Dict:
    """Format standard API response"""
    return {
        "success": success,
        "data": data,
        "error": error,
        "timestamp": datetime.now().isoformat()
    }


# Export commonly used utilities
__all__ = [
    "format_number",
    "format_percentage",
    "format_volume",
    "format_large_number",
    "parse_date",
    "parse_datetime",
    "format_date",
    "format_datetime",
    "get_nse_time",
    "clean_symbol",
    "get_date_range",
    "calculate_percentage_change",
    "calculate_change",
    "batch_data",
    "format_response",
]

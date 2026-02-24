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
        return int(float(value))
    except (ValueError, TypeError):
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
    try:
        return datetime.strptime(date_str, "%d-%m-%Y").date()
    except ValueError:
        try:
            return datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            try:
                return datetime.strptime(date_str, "%d/%m/%Y").date()
            except ValueError:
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


def is_market_open() -> bool:
    """Check if NSE market is currently open"""
    now = get_nse_time()
    current_time = now.time()
    current_weekday = now.weekday()
    
    # NSE is closed on weekends
    if current_weekday >= 5:
        return False
    
    # Market hours: 9:15 AM to 3:30 PM IST
    from datetime import time
    market_open = time(9, 15)
    market_close = time(15, 30)
    
    return market_open <= current_time <= market_close


def get_market_session() -> str:
    """Get current market session"""
    now = get_nse_time()
    current_time = now.time()
    current_weekday = now.weekday()
    
    if current_weekday >= 5:
        return "closed"
    
    from datetime import time
    
    # Pre-market session: 9:00 AM to 9:15 AM
    pre_open_start = time(9, 0)
    pre_open_end = time(9, 15)
    
    # Market session: 9:15 AM to 3:30 PM
    market_start = time(9, 15)
    market_end = time(15, 30)
    
    # Post-market session: 3:40 PM to 4:00 PM
    post_close_start = time(15, 40)
    post_close_end = time(16, 0)
    
    if pre_open_start <= current_time < pre_open_end:
        return "pre_open"
    elif market_start <= current_time < market_end:
        return "open"
    elif post_close_start <= current_time < post_close_end:
        return "post_close"
    else:
        return "closed"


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
    "is_market_open",
    "get_market_session",
    "clean_symbol",
    "get_date_range",
    "calculate_percentage_change",
    "calculate_change",
    "batch_data",
    "format_response",
]

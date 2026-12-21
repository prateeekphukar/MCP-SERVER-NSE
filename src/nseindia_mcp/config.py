"""Configuration for NSE India MCP Server"""

from dataclasses import dataclass
from typing import Optional
import os


@dataclass
class ServerConfig:
    """Server configuration settings"""
    # NSE India API endpoints
    # nseindia.com answers every request with a redirect here (as of Dec 2026)
    NSE_BASE_URL: str = "https://www.nseindia.in"
    NSE_API_PATH: str = "/api"
    
    # Request settings
    REQUEST_TIMEOUT: float = 10.0
    MAX_CONCURRENT_REQUESTS: int = 10
    RETRY_DELAY: float = 1.0  # seconds before retrying a timeout or server error
    
    # Rate limiting
    RATE_LIMIT_REQUESTS: int = 50
    RATE_LIMIT_WINDOW: float = 60.0  # seconds
    
    # Caching
    CACHE_TTL_REALTIME: float = 1.0  # seconds
    CACHE_TTL_INDEX: float = 1.0
    CACHE_TTL_OPTION_CHAIN: float = 30.0
    CACHE_TTL_HISTORICAL: float = 300.0  # 5 minutes
    CACHE_TTL_FUNDAMENTAL: float = 3600.0  # 1 hour
    
    # Session settings
    COOKIE_REFRESH_INTERVAL: float = 300.0  # 5 minutes
    USER_AGENT: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    
    # Data settings
    MAX_HISTORICAL_DAYS: int = 365
    DEFAULT_HISTORICAL_DAYS: int = 30
    
    @classmethod
    def from_env(cls) -> "ServerConfig":
        """Create config from environment variables"""
        return cls(
            REQUEST_TIMEOUT=float(os.getenv("NSE_REQUEST_TIMEOUT", "10.0")),
            MAX_CONCURRENT_REQUESTS=int(os.getenv("NSE_MAX_CONCURRENT", "10")),
            RATE_LIMIT_REQUESTS=int(os.getenv("NSE_RATE_LIMIT", "50")),
            CACHE_TTL_REALTIME=float(os.getenv("NSE_CACHE_REALTIME", "1.0")),
            CACHE_TTL_INDEX=float(os.getenv("NSE_CACHE_INDEX", "1.0")),
            CACHE_TTL_HISTORICAL=float(os.getenv("NSE_CACHE_HISTORICAL", "300.0")),
            COOKIE_REFRESH_INTERVAL=float(os.getenv("NSE_COOKIE_REFRESH", "300.0")),
        )


@dataclass
class IndexConfig:
    """NSE Index configuration"""
    # Major indices
    NIFTY_50: str = "NIFTY 50"
    NIFTY_NEXT_50: str = "NIFTY NEXT 50"
    NIFTY_100: str = "NIFTY 100"
    NIFTY_200: str = "NIFTY 200"
    NIFTY_500: str = "NIFTY 500"
    NIFTY_MIDCAP_50: str = "NIFTY MIDCAP 50"
    NIFTY_MIDCAP_100: str = "NIFTY MIDCAP 100"
    NIFTY_MIDCAP_150: str = "NIFTY MIDCAP 150"
    NIFTY_SMALLCAP_50: str = "NIFTY SMALLCAP 50"
    NIFTY_SMALLCAP_100: str = "NIFTY SMALLCAP 100"
    NIFTY_SMALLCAP_250: str = "NIFTY SMALLCAP 250"
    NIFTY_MICROCAP250: str = "NIFTY MICROCAP250"
    NIFTY_LARGMIDCAP_250: str = "NIFTY LARGEMIDCAP 250"
    NIFTY_DIV_OPP_50: str = "NIFTY DIVIDEND OPPORTUNITIES 50"
    NIFTY_QUALITY: str = "NIFTY QUALITY 30"
    
    # Sector indices
    NIFTY_BANK: str = "NIFTY BANK"
    NIFTY_IT: str = "NIFTY IT"
    NIFTY_AUTO: str = "NIFTY AUTO"
    NIFTY_FIN_SERVICE: str = "NIFTY FINANCIAL SERVICES"
    NIFTY_FMCG: str = "NIFTY FMCG"
    NIFTY_METAL: str = "NIFTY METAL"
    NIFTY_PHARMA: str = "NIFTY PHARMA"
    NIFTY_PSU_BANK: str = "NIFTY PSU BANK"
    NIFTY_PRIVATE_BANK: str = "NIFTY PRIVATE BANK"
    NIFTY_REALTY: str = "NIFTY REALTY"
    NIFTY_INFRA: str = "NIFTY INFRA"
    NIFTY_ENERGY: str = "NIFTY ENERGY"
    NIFTY_MEDIA: str = "NIFTY MEDIA"
    NIFTY_CONSUMER_DURABLES: str = "NIFTY CONSUMER DURABLES"
    NIFTY_SERVICES_SECTOR: str = "NIFTY SERVICES SECTOR"
    
    # Strategy indices
    NIFTY_GROWTH_SECTOR_15: str = "NIFTY GROWTH SECTOR 15"
    NIFTY_50_VALUE_20: str = "NIFTY 50 VALUE 20"
    NIFTY_50_GROWTH_30: str = "NIFTY 50 GROWTH 30"
    NIFTY_ALPHA_50: str = "NIFTY ALPHA 50"
    NIFTY_100_QUALITY_30: str = "NIFTY 100 QUALITY 30"
    
    # Volatility index
    INDIA_VIX: str = "INDIA VIX"
    
    def get_all_indices(self) -> list:
        """Get list of all index names"""
        return [
            getattr(self, attr) for attr in dir(self)
            if not attr.startswith("_") and attr.isupper()
        ]

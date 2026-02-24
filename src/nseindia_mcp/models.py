"""Data models for NSE India MCP Server"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any, Union
from datetime import datetime, date
from enum import Enum
from decimal import Decimal
import json


class MarketStatus(Enum):
    """Market status enumeration"""
    PRE_OPEN = "pre_open"
    OPEN = "open"
    CLOSED = "closed"
    POST_CLOSE = "post_close"
    NO_DATA = "no_data"


class MarketSegment(Enum):
    """Market segment enumeration"""
    EQUITY = "equity"
    EQUITY_DELIVERY = "equity_delivery"
    EQUITY_INTRADAY = "equity_margin"
    FUTURES = "futures"
    OPTIONS = "options"
    CURRENCY = "currency"
    DEBT = "debt"
    MUTUAL_FUND = "mutual_fund"


class OrderType(Enum):
    """Order type enumeration"""
    LIMIT = "LIMIT"
    MARKET = "MARKET"
    STOP_LOSS = "STOP_LOSS"
    STOP_LOSS_MARKET = "STOP_LOSS_MARKET"


class OptionType(Enum):
    """Option type enumeration"""
    CALL = "CE"
    PUT = "PE"


@dataclass
class StockQuote:
    """Represents a stock quote from NSE India"""
    symbol: str
    last_price: float
    previous_close: float
    change: float
    percent_change: float
    volume: int
    
    # Extended fields
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    close: Optional[float] = None
    vwap: Optional[float] = None
    average_price: Optional[float] = None
    
    # Volume details
    total_traded_value: Optional[float] = None
    total_traded_quantity: Optional[int] = None
    delivery_quantity: Optional[int] = None
    delivery_percent: Optional[float] = None
    
    # Market depth
    best_5_buy: Optional[List[Dict]] = None
    best_5_sell: Optional[List[Dict]] = None
    
    # Additional info
    year_high: Optional[float] = None
    year_low: Optional[float] = None
    circuit_limit: Optional[float] = None
    tick_size: Optional[float] = None
    
    timestamp: Optional[datetime] = None
    last_update_time: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol,
            "last_price": self.last_price,
            "previous_close": self.previous_close,
            "change": self.change,
            "percent_change": self.percent_change,
            "volume": self.volume,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "vwap": self.vwap,
            "average_price": self.average_price,
            "total_traded_value": self.total_traded_value,
            "total_traded_quantity": self.total_traded_quantity,
            "delivery_quantity": self.delivery_quantity,
            "delivery_percent": self.delivery_percent,
            "best_5_buy": self.best_5_buy,
            "best_5_sell": self.best_5_sell,
            "year_high": self.year_high,
            "year_low": self.year_low,
            "circuit_limit": self.circuit_limit,
            "tick_size": self.tick_size,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "last_update_time": self.last_update_time,
        }


@dataclass
class IndexData:
    """Represents index data from NSE India"""
    name: str
    value: float
    change: float
    percent_change: float
    
    # Extended fields
    previous_close: Optional[float] = None
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    
    # Index-specific
    market_cap: Optional[float] = None
    dividend_yield: Optional[float] = None
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    turnover: Optional[float] = None
    
    # Historical data points
    historical_data: Optional[List[Dict]] = None
    
    timestamp: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "value": self.value,
            "change": self.change,
            "percent_change": self.percent_change,
            "previous_close": self.previous_close,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "market_cap": self.market_cap,
            "dividend_yield": self.dividend_yield,
            "pe_ratio": self.pe_ratio,
            "pb_ratio": self.pb_ratio,
            "turnover": self.turnover,
            "historical_data": self.historical_data,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
        }


@dataclass
class FuturesData:
    """Represents futures contract data"""
    symbol: str
    instrument_type: str  # FUTSTK, FUTIDX, etc.
    expiry_date: str
    last_price: float
    change: float
    percent_change: float
    previous_close: float
    open: float
    high: float
    low: float
    
    # Volume data
    volume: int
    oi: int  # Open Interest
    oi_change: int
    total_traded_value: float
    
    # Greeks (if available)
    implied_volatility: Optional[float] = None
    delta: Optional[float] = None
    gamma: Optional[float] = None
    theta: Optional[float] = None
    vega: Optional[float] = None
    
    # Additional
    best_5_buy: Optional[List[Dict]] = None
    best_5_sell: Optional[List[Dict]] = None
    
    timestamp: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol,
            "instrument_type": self.instrument_type,
            "expiry_date": self.expiry_date,
            "last_price": self.last_price,
            "change": self.change,
            "percent_change": self.percent_change,
            "previous_close": self.previous_close,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "volume": self.volume,
            "oi": self.oi,
            "oi_change": self.oi_change,
            "total_traded_value": self.total_traded_value,
            "implied_volatility": self.implied_volatility,
            "delta": self.delta,
            "gamma": self.gamma,
            "theta": self.theta,
            "vega": self.vega,
            "best_5_buy": self.best_5_buy,
            "best_5_sell": self.best_5_sell,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
        }


@dataclass
class OptionsData:
    """Represents options contract data"""
    symbol: str
    instrument_type: str  # OPTSTK, OPTIDX
    expiry_date: str
    strike_price: float
    option_type: str  # CE or PE
    last_price: float
    change: float
    percent_change: float
    previous_close: float
    open: float
    high: float
    low: float
    
    # Volume data
    volume: int
    oi: int
    oi_change: int
    total_traded_value: float
    
    # Greeks
    implied_volatility: Optional[float] = None
    delta: Optional[float] = None
    gamma: Optional[float] = None
    theta: Optional[float] = None
    vega: Optional[float] = None
    
    # Greeks from Black-Scholes
    intrinsic_value: Optional[float] = None
    extrinsic_value: Optional[float] = None
    
    # Market depth
    best_5_buy: Optional[List[Dict]] = None
    best_5_sell: Optional[List[Dict]] = None
    
    timestamp: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol,
            "instrument_type": self.instrument_type,
            "expiry_date": self.expiry_date,
            "strike_price": self.strike_price,
            "option_type": self.option_type,
            "last_price": self.last_price,
            "change": self.change,
            "percent_change": self.percent_change,
            "previous_close": self.previous_close,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "volume": self.volume,
            "oi": self.oi,
            "oi_change": self.oi_change,
            "total_traded_value": self.total_traded_value,
            "implied_volatility": self.implied_volatility,
            "delta": self.delta,
            "gamma": self.gamma,
            "theta": self.theta,
            "vega": self.vega,
            "intrinsic_value": self.intrinsic_value,
            "extrinsic_value": self.extrinsic_value,
            "best_5_buy": self.best_5_buy,
            "best_5_sell": self.best_5_sell,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
        }


@dataclass
class HistoricalData:
    """Represents historical price data"""
    symbol: str
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: int
    
    # Extended fields
    adjusted_close: Optional[float] = None
    vwap: Optional[float] = None
    total_traded_value: Optional[float] = None
    delivery_quantity: Optional[int] = None
    delivery_percent: Optional[float] = None
    number_of_trades: Optional[int] = None
    
    # Derivatives-specific
    oi: Optional[int] = None
    oi_change: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol,
            "date": self.date.isoformat(),
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "adjusted_close": self.adjusted_close,
            "vwap": self.vwap,
            "total_traded_value": self.total_traded_value,
            "delivery_quantity": self.delivery_quantity,
            "delivery_percent": self.delivery_percent,
            "number_of_trades": self.number_of_trades,
            "oi": self.oi,
            "oi_change": self.oi_change,
        }


@dataclass
class CompanyInfo:
    """Represents company information"""
    symbol: str
    company_name: str
    industry: str
    sector: str
    
    # Exchange info
    listing_date: Optional[str] = None
    isin: Optional[str] = None
    face_value: Optional[float] = None
    
    # Contact info
    address: Optional[str] = None
    website: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    
    # Management
    chairman: Optional[str] = None
    managing_director: Optional[str] = None
    company_secretary: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol,
            "company_name": self.company_name,
            "industry": self.industry,
            "sector": self.sector,
            "listing_date": self.listing_date,
            "isin": self.isin,
            "face_value": self.face_value,
            "address": self.address,
            "website": self.website,
            "email": self.email,
            "phone": self.phone,
            "chairman": self.chairman,
            "managing_director": self.managing_director,
            "company_secretary": self.company_secretary,
        }


@dataclass
class CorporateAction:
    """Represents corporate action data"""
    symbol: str
    company_name: str
    purpose: str
    ex_date: Optional[str] = None
    record_date: Optional[str] = None
    bc_start_date: Optional[str] = None
    bc_end_date: Optional[str] = None
    
    # Dividend info
    dividend_per_share: Optional[float] = None
    dividend_percent: Optional[float] = None
    dividend_type: Optional[str] = None
    
    # Stock split info
    face_value_before: Optional[float] = None
    face_value_after: Optional[float] = None
    split_ratio: Optional[str] = None
    
    # Bonus info
    bonus_ratio: Optional[str] = None
    
    # Rights info
    rights_ratio: Optional[str] = None
    rights_price: Optional[float] = None
    
    # Additional
    comments: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol,
            "company_name": self.company_name,
            "purpose": self.purpose,
            "ex_date": self.ex_date,
            "record_date": self.record_date,
            "bc_start_date": self.bc_start_date,
            "bc_end_date": self.bc_end_date,
            "dividend_per_share": self.dividend_per_share,
            "dividend_percent": self.dividend_percent,
            "dividend_type": self.dividend_type,
            "face_value_before": self.face_value_before,
            "face_value_after": self.face_value_after,
            "split_ratio": self.split_ratio,
            "bonus_ratio": self.bonus_ratio,
            "rights_ratio": self.rights_ratio,
            "rights_price": self.rights_price,
            "comments": self.comments,
        }


@dataclass
class MutualFundData:
    """Represents mutual fund data"""
    scheme_name: str
    scheme_code: str
    nav: float
    nav_date: str
    
    # Extended fields
    previous_nav: Optional[float] = None
    change: Optional[float] = None
    percent_change: Optional[float] = None
    
    # Fund details
    fund_house: Optional[str] = None
    scheme_type: Optional[str] = None
    scheme_category: Optional[str] = None
    fund_manager: Optional[str] = None
    
    # Performance
    aum: Optional[float] = None  # Assets Under Management
    expense_ratio: Optional[float] = None
    return_1d: Optional[float] = None
    return_7d: Optional[float] = None
    return_30d: Optional[float] = None
    return_1y: Optional[float] = None
    return_3y: Optional[float] = None
    return_5y: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scheme_name": self.scheme_name,
            "scheme_code": self.scheme_code,
            "nav": self.nav,
            "nav_date": self.nav_date,
            "previous_nav": self.previous_nav,
            "change": self.change,
            "percent_change": self.percent_change,
            "fund_house": self.fund_house,
            "scheme_type": self.scheme_type,
            "scheme_category": self.scheme_category,
            "fund_manager": self.fund_manager,
            "aum": self.aum,
            "expense_ratio": self.expense_ratio,
            "return_1d": self.return_1d,
            "return_7d": self.return_7d,
            "return_30d": self.return_30d,
            "return_1y": self.return_1y,
            "return_3y": self.return_3y,
            "return_5y": self.return_5y,
        }


@dataclass
class CurrencyData:
    """Represents currency data"""
    pair: str  # USDINR, EURINR, etc.
    bid: float
    ask: float
    last_price: float
    change: float
    percent_change: float
    
    previous_close: Optional[float] = None
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    
    timestamp: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "pair": self.pair,
            "bid": self.bid,
            "ask": self.ask,
            "last_price": self.last_price,
            "change": self.change,
            "percent_change": self.percent_change,
            "previous_close": self.previous_close,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
        }


@dataclass
class MarketStatusInfo:
    """Represents market status information"""
    market: str
    status: MarketStatus
    trading_time: Optional[str] = None
    next_session: Optional[str] = None
    remarks: Optional[str] = None
    
    # Session details
    pre_open_start: Optional[str] = None
    pre_open_end: Optional[str] = None
    market_open: Optional[str] = None
    market_close: Optional[str] = None
    post_close: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "market": self.market,
            "status": self.status.value,
            "trading_time": self.trading_time,
            "next_session": self.next_session,
            "remarks": self.remarks,
            "pre_open_start": self.pre_open_start,
            "pre_open_end": self.pre_open_end,
            "market_open": self.market_open,
            "market_close": self.market_close,
            "post_close": self.post_close,
        }


@dataclass
class APIResponse:
    """Generic API response wrapper"""
    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    cached: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "data": self.data,
            "error": self.error,
            "timestamp": self.timestamp.isoformat(),
            "cached": self.cached,
        }

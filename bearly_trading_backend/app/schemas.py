from pydantic import BaseModel
from decimal import Decimal
from pydantic import Field
from typing import List, Optional

class TokenData(BaseModel):
    email: str

class UserCreate(BaseModel):
    username: str
    email: str
    password: str

class UserLogin(BaseModel):
    email: str
    password: str

class GoogleLogin(BaseModel):
    credential: str  # Google OAuth token

class TradeCreate(BaseModel):
    symbol: str
    quantity: int
    trade_type: str  
    order_type: str = "market"
    limit_price: Optional[float] = None
    idempotency_key: Optional[str] = Field(default=None, min_length=8, max_length=128)

class TopUpCreate(BaseModel):
    amount: float

class PaymentOrderCreate(BaseModel):
    amount: Decimal = Field(gt=0, le=100000, decimal_places=2)

class PaymentVerify(BaseModel):
    order_id: str = Field(min_length=8, max_length=64)
    payment_id: str = Field(min_length=8, max_length=64)
    signature: str = Field(min_length=32, max_length=256)

class PaymentCancel(BaseModel):
    order_id: str = Field(min_length=8, max_length=64)

class WatchlistCreate(BaseModel):
    symbol: str

class PortfolioItem(BaseModel):
    symbol: str
    quantity: int
    current_price: float
    total_value: float
    cost_basis: float
    unrealized_profit_loss: float

class LeaderboardEntry(BaseModel):
    username: str
    net_worth: float

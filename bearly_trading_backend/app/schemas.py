from pydantic import BaseModel
from decimal import Decimal
from pydantic import ConfigDict, EmailStr, Field, model_validator
from typing import List, Optional

class AuthRegister(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str
    confirm_password: str
    terms_accepted: bool

    @model_validator(mode="after")
    def validate_registration(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        if len(self.password) < 8:
            raise ValueError("Password must contain at least 8 characters.")
        if not any(character.isupper() for character in self.password):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not any(not character.isalnum() and not character.isspace() for character in self.password):
            raise ValueError("Password must contain at least one special character.")
        if not self.terms_accepted:
            raise ValueError("You must accept the Terms and Conditions.")
        return self


class AuthLogin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str
    remember_me: bool = False


class ChangePassword(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str
    new_password: str
    confirm_password: str

    @model_validator(mode="after")
    def validate_new_password(self):
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        if len(self.new_password) < 8:
            raise ValueError("Password must contain at least 8 characters.")
        if not any(character.isupper() for character in self.new_password):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not any(not character.isalnum() and not character.isspace() for character in self.new_password):
            raise ValueError("Password must contain at least one special character.")
        if self.current_password == self.new_password:
            raise ValueError("Your new password must be different from your current password.")
        return self


class UserProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    display_name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    bio: Optional[str] = Field(default=None, max_length=500)


class AccountDeletionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm: bool


class EmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr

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

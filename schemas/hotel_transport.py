"""العقد (Contract) بين Hotel & Transport Agent وباقي الـ Agents.

كل التكاليف بالدولار (USD) للفرد الواحد، زي باقي الـ Agents.

الحدود (caps) بتيجي من الـ Budget Agent (Person 2) في `handoff`:
max_hotel_budget_total / max_hotel_budget_per_night /
max_transport_budget_total / max_transport_budget_per_day.
"""
from typing import List, Optional

from pydantic import BaseModel, Field


class Hotel(BaseModel):
    name: str
    area: str = Field(description="المنطقة اللي فيها الفندق")
    category: str = Field(description="budget | mid | luxury")
    price_per_night_usd: float = Field(ge=0)
    rating: float = Field(ge=0, le=10, description="تقييم من 10")
    nights: int = Field(gt=0)
    total_usd: float = Field(ge=0, description="price_per_night_usd * nights")
    notes: str = ""


class TransportOption(BaseModel):
    mode: str = Field(description="flight | train | bus | metro | taxi | car_rental | ferry | airport_transfer")
    from_place: str
    to_place: str
    price_usd: float = Field(ge=0)
    duration_hours: float = Field(gt=0)
    notes: str = ""


class HotelTransportData(BaseModel):
    city: str
    nights: int = Field(gt=0)
    hotels: List[Hotel]
    recommended_hotel: str = Field(description="الفندق المقترح اللي التكلفة اتحسبت عليه")
    transport: List[TransportOption]
    hotels_total_usd: float = Field(ge=0)
    transport_total_usd: float = Field(ge=0)
    grand_total_usd: float = Field(ge=0)
    hotel_budget_usd: Optional[float] = Field(
        default=None, ge=0, description="max_hotel_budget_total من الـ Budget Agent"
    )
    transport_budget_usd: Optional[float] = Field(
        default=None, ge=0, description="max_transport_budget_total من الـ Budget Agent"
    )
    budget_status: Optional[str] = Field(
        default=None, description="comfortable | tight | over_budget من الـ Budget Agent"
    )
    within_budget: Optional[bool] = Field(
        default=None, description="None لو الـ Budget Agent لسه ما اداش حدود"
    )
    needs_reallocation: bool = Field(
        default=False, description="True لو مفيش خيار جوه الحدود ولازم العودة للمستخدم/الأوركستريتور"
    )
    key_insights: List[str]

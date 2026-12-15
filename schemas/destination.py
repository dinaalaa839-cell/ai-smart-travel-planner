"""العقد (Contract) بين Destination Agent وباقي الـ Agents.

كل التكاليف بالدولار (USD) للفرد الواحد، عشان Budget Agent يجمعها بسهولة.
"""
from typing import List
from pydantic import BaseModel, Field


class Attraction(BaseModel):
    name: str
    category: str = Field(description="museum | landmark | nature | religious | food | shopping | other")
    description: str
    estimated_cost_usd: float = Field(ge=0, description="سعر الدخول/التجربة للفرد بالدولار (0 لو مجاني)")
    duration_hours: float = Field(gt=0, description="الوقت التقريبي للزيارة بالساعات")
    location: str = Field(description="المنطقة أو الإحداثيات")


class WeatherInfo(BaseModel):
    avg_temp_c: float
    condition: str
    best_clothes: str


class DestinationData(BaseModel):
    city: str
    country: str
    currency: str = Field(description="كود العملة المحلية، مثلا EUR")
    attractions: List[Attraction]
    activities: List[str]
    weather: WeatherInfo
    key_insights: List[str]

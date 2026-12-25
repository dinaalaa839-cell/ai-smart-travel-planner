"""Typed contracts for the AI Smart Travel Planner Budget Agent."""
from __future__ import annotations

from enum import Enum
from typing import Any
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class BudgetStatus(str, Enum):
    COMFORTABLE = "comfortable"
    TIGHT = "tight"
    OVER_BUDGET = "over_budget"


class AttractionInfo(StrictModel):
    name: str
    category: str | None = None
    description: str | None = None
    estimated_cost_usd: float = Field(default=0, ge=0)
    duration_hours: float | None = Field(default=None, ge=0)
    location: str | None = None


class WeatherInfo(StrictModel):
    avg_temp_c: float | None = None
    condition: str | None = None
    best_clothes: str | None = None


class DestinationInfo(StrictModel):
    city: str
    country: str
    currency: str | None = None
    attractions: list[AttractionInfo] = Field(default_factory=list)
    activities: list[str] = Field(default_factory=list)
    weather: WeatherInfo | None = None
    key_insights: list[str] = Field(default_factory=list)


class BudgetAgentInput(StrictModel):
    destination: str = Field(min_length=1)
    total_budget_usd: float
    days: int
    preferences: list[str] | dict[str, Any] | str = Field(default_factory=list)
    destination_info: DestinationInfo | dict[str, Any] | None = None

    @field_validator("total_budget_usd")
    @classmethod
    def budget_must_be_non_negative(cls, value: float) -> float:
        if value < 0:
            raise ValueError("total_budget_usd must be >= 0")
        return round(float(value), 2)

    @field_validator("days")
    @classmethod
    def days_must_be_positive(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("days must be a positive integer")
        return value

    @field_validator("destination")
    @classmethod
    def normalize_destination(cls, value: str) -> str:
        return value.strip().lower().replace(" ", "_")


class CategoryAllocation(StrictModel):
    category: str
    amount_usd: float = Field(ge=0)
    percentage: float = Field(ge=0, le=100)
    per_day_usd: float = Field(ge=0)
    purpose: str


class DailyBudgetSummary(StrictModel):
    day_number: int = Field(ge=1)
    total_budget_usd: float = Field(ge=0)
    hotel_usd: float = Field(ge=0)
    transport_usd: float = Field(ge=0)
    food_usd: float = Field(ge=0)
    attractions_activities_usd: float = Field(ge=0)
    contingency_usd: float = Field(ge=0)


class HandoffToTransportHotelAgent(StrictModel):
    destination: str
    days: int
    total_budget_usd: float
    max_hotel_budget_total: float
    max_hotel_budget_per_night: float
    max_transport_budget_total: float
    max_transport_budget_per_day: float
    food_budget_total: float
    food_budget_per_day: float
    attractions_activities_budget_total: float
    estimated_attractions_cost_usd: float
    remaining_or_deficit_usd: float
    budget_status: BudgetStatus
    allocation_percentages: dict[str, float]
    handoff_notes_for_person_3: list[str]


class BudgetAgentOutput(StrictModel):
    destination: str
    country: str | None = None
    currency: str | None = None
    days: int
    total_budget_usd: float
    allocations: list[CategoryAllocation]
    allocation_percentages: dict[str, float]
    daily_budget: DailyBudgetSummary
    daily_breakdown: list[DailyBudgetSummary]
    estimated_attractions_cost_usd: float
    remaining_or_deficit_usd: float
    budget_status: BudgetStatus
    money_saving_tips: list[str]
    handoff_notes_for_person_3: list[str]
    handoff: HandoffToTransportHotelAgent

    @model_validator(mode="after")
    def allocations_must_reconcile(self):
        allocated = round(sum(item.amount_usd for item in self.allocations), 2)
        if allocated != round(self.total_budget_usd, 2):
            raise ValueError(
                f"Category allocations ({allocated}) must equal total budget "
                f"({self.total_budget_usd})."
            )
        return self

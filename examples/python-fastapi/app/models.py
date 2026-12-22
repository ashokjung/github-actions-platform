from pydantic import BaseModel, Field


class CampaignIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    budget: float = Field(ge=0)


class Campaign(CampaignIn):
    id: int

from fastapi import FastAPI, HTTPException

from app.models import Campaign, CampaignIn

app = FastAPI(title="Campaign API", version="1.0.0")

_campaigns: dict[int, Campaign] = {}


def reset_store() -> None:
    """Clear the in-memory store (used by tests)."""
    _campaigns.clear()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/campaigns")
def list_campaigns() -> list[Campaign]:
    return list(_campaigns.values())


@app.post("/api/campaigns", status_code=201)
def create_campaign(payload: CampaignIn) -> Campaign:
    campaign = Campaign(id=len(_campaigns) + 1, **payload.model_dump())
    _campaigns[campaign.id] = campaign
    return campaign


@app.get("/api/campaigns/{campaign_id}")
def get_campaign(campaign_id: int) -> Campaign:
    campaign = _campaigns.get(campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="campaign not found")
    return campaign

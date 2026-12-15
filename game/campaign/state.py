"""Runtime campaign progress (MVP: current location + flags)."""

from __future__ import annotations

from dataclasses import dataclass, field

from game.campaign.loader import CampaignData, LocationDef, get_location, load_campaign


@dataclass
class CampaignState:
    campaign: CampaignData
    location_id: str
    hook_id: str
    flags: dict[str, bool] = field(default_factory=dict)
    found_artifacts: list[str] = field(default_factory=list)

    @classmethod
    def new_game(cls) -> "CampaignState":
        camp = load_campaign()
        in_village = camp.start_location_id == "village_barovia"
        return cls(
            campaign=camp,
            location_id=camp.start_location_id,
            hook_id=camp.start_hook_id,
            flags={
                "arrived_barovia": in_village,
                "prologue_active": bool(camp.use_prologue and not in_village),
            },
        )

    @property
    def location(self) -> LocationDef:
        return get_location(self.location_id)

    def summary_line(self) -> str:
        return f"{self.campaign.title} · {self.location.name}"

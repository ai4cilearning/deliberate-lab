from dataclasses import dataclass, field

from .agents import Agent
from .utils import new_id, timestamp


@dataclass
class Cohort:
    name: str
    agents: list[Agent] = field(default_factory=list)

    def to_config(self, participant_config: dict) -> dict:
        now = timestamp()
        return {
            "id": new_id(),
            "metadata": {
                "name": self.name,
                "publicName": "",
                "description": "",
                "tags": [],
                "creator": "",
                "starred": {},
                "dateCreated": now,
                "dateModified": now,
            },
            "participantConfig": participant_config,
            "stageUnlockMap": {},
            "variableMap": {},
        }

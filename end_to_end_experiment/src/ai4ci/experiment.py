"""Build `experimentTemplate` (create) and download an experiment's data (read);
subclasses define the stages and how results are built."""

import os
from abc import ABC, abstractmethod
from datetime import datetime

from .agents import Mediator
from .client import Client
from .utils import new_id, save_json, timestamp


def format_time(timestamp: dict | None) -> str:
    if not timestamp:
        return "--:--:--"
    return datetime.fromtimestamp(timestamp["seconds"]).strftime("%H:%M:%S")


class BaseExperiment(ABC):
    version_id = 19
    description = ""

    def __init__(self, include_mediator: bool = False, mediator: Mediator | None = None):
        self.include_mediator = include_mediator
        self.mediator = mediator or Mediator.default()

    @abstractmethod
    def build_stages(self, row: dict) -> list[dict]: ...

    @abstractmethod
    def build_results(
        self, sample: dict, participants: dict, cohorts: dict, stages: dict
    ) -> list[dict]: ...

    # ---- create: build the experiment template ----

    def metadata(self, name: str) -> dict:
        now = timestamp()
        return {
            "name": name,
            "publicName": "",
            "description": self.description,
            "tags": [],
            "creator": "",
            "starred": {},
            "dateCreated": now,
            "dateModified": now,
        }

    def permissions(self) -> dict:
        return {"visibility": "private", "readers": []}

    def default_cohort_config(self) -> dict:
        return {
            "minParticipantsPerCohort": None,
            "maxParticipantsPerCohort": None,
            "includeAllParticipantsInCohortCount": False,
            "botProtection": False,
        }

    def prolific_config(self) -> dict:
        return {
            "enableProlificIntegration": False,
            "defaultRedirectCode": "",
            "attentionFailRedirectCode": "",
            "bootedRedirectCode": "",
        }

    def agent_mediators(self, stages: list[dict]) -> list[dict]:
        if not self.include_mediator:
            return []
        chat = next(stage for stage in stages if stage["kind"] == "chat")
        return [self.mediator.agent_mediator(chat["id"])]

    def build_template(self, row: dict, name: str) -> dict:
        stages = self.build_stages(row)
        return {
            "id": "",
            "experiment": {
                "id": new_id(),
                "versionId": self.version_id,
                "metadata": self.metadata(name),
                "permissions": self.permissions(),
                "defaultCohortConfig": self.default_cohort_config(),
                "prolificConfig": self.prolific_config(),
                "stageIds": [],
                "cohortLockMap": {},
                "variableConfigs": [],
                "variableMap": {},
                "cohortDefinitions": None,
            },
            "stageConfigs": stages,
            "agentMediators": self.agent_mediators(stages),
            "agentParticipants": [],
        }

    # ---- read: download the experiment's data and build its results ----

    @staticmethod
    def is_done(participants: dict | None) -> bool:
        return bool(participants) and all(
            p["profile"]["currentStatus"] == "SUCCESS" for p in participants.values()
        )

    @staticmethod
    def count_usage(logs: list[dict]) -> dict:
        """Total LLM token usage for each cohort.

        Args:
            logs: Entries from logs.json; each model call has `cohortId` and `response.usage`.

        Returns:
            {cohortId: {"calls", "inputTokens", "outputTokens", "totalTokens"}}, where
            inputTokens = sum of promptTokens, outputTokens = sum of completionTokens,
            and calls = number of logs for that cohort. Missing usage counts as 0.
        """
        usage_by_cohort = {}
        for log in logs:
            usage = (log.get("response") or {}).get("usage") or {}
            cohort_id = log.get("cohortId")
            if cohort_id not in usage_by_cohort:
                usage_by_cohort[cohort_id] = {
                    "calls": 0,
                    "inputTokens": 0,
                    "outputTokens": 0,
                    "totalTokens": 0,
                }

            totals = usage_by_cohort[cohort_id]
            totals["calls"] += 1
            totals["inputTokens"] += usage.get("promptTokens") or 0
            totals["outputTokens"] += usage.get("completionTokens") or 0
            totals["totalTokens"] += usage.get("totalTokens") or 0
        return usage_by_cohort

    @staticmethod
    def build_chat_history(cohorts: dict) -> dict[str, str]:
        """Plain-text chat transcript for each cohort.

        Args:
            cohorts: Contents of cohorts.json ({cohortId: {"cohort", "chatMap", ...}}).

        Returns:
            {cohortId: transcript}. Each transcript starts with the cohort name, then
            each chat stage, with messages sorted by time as
            "[HH:MM:SS] <avatar> <name>: <message>" ("[System]" for system messages).
        """
        histories = {}
        for cohort_id, cohort_data in cohorts.items():
            name = cohort_data["cohort"]["metadata"]["name"]
            lines = [f"=== {name} ({cohort_id}) ==="]
            for stage_id, messages in cohort_data.get("chatMap", {}).items():
                lines.append(f"--- Chat stage {stage_id} ({len(messages)} messages) ---")
                for msg in sorted(messages, key=lambda m: (m["timestamp"] or {}).get("seconds", 0)):
                    if msg["type"] == "system":
                        speaker = "[System]"
                    else:
                        profile = msg.get("profile") or {}
                        speaker = f"{profile.get('avatar', '')} {profile.get('name', msg['senderId'])}".strip()
                    lines.append(f"[{format_time(msg['timestamp'])}] {speaker}: {msg['message']}")
            histories[cohort_id] = "\n".join(lines)
        return histories

    def download(self, client: Client, experiment_id: str, sample: dict, out_dir: str) -> bool:
        """Save participants, cohorts, stages, logs, usage, chat history and results into out_dir.

        Saves nothing and returns False until every participant has finished.
        """
        participants = client.download_participants(experiment_id)
        if not self.is_done(participants):
            return False

        os.makedirs(out_dir, exist_ok=True)
        cohorts = client.download_cohorts(experiment_id)
        stages = client.download_stages(experiment_id)
        logs = client.download_logs(experiment_id)

        save_json(os.path.join(out_dir, "participants.json"), participants)
        save_json(os.path.join(out_dir, "cohorts.json"), cohorts)
        save_json(os.path.join(out_dir, "stages.json"), stages)
        save_json(os.path.join(out_dir, "logs.json"), logs)

        usage = self.count_usage(logs)
        save_json(os.path.join(out_dir, "usage.json"), usage)
        chat_history = self.build_chat_history(cohorts or {})
        with open(os.path.join(out_dir, "chat_history.txt"), "w", encoding="utf-8") as f:
            f.write("\n\n".join(chat_history.values()) + "\n")
        results = self.build_results(sample, participants or {}, cohorts or {}, stages or {})
        save_json(os.path.join(out_dir, "result.json"), results)

        print(
            f"{experiment_id}: {len(participants or {})} participants, "
            f"{len(cohorts or {})} cohorts, {len(stages or {})} stages, {len(logs)} logs"
        )
        for cohort_id, totals in usage.items():
            print(f"  cohort {cohort_id}: {totals}")
        return True

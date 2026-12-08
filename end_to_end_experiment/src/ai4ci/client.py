"""Client for the Firebase Cloud Functions API.

Gets an access token from the experimenter's refresh token, then calls the endpoints that create
experiments, cohorts and agent participants and download their data.
"""

import requests

from .app import AppConfig


class ApiError(Exception):
    pass


class Client:
    def __init__(self, config: AppConfig):
        self.config = config
        self.access_token = ""

    @staticmethod
    def check(response: requests.Response) -> dict:
        if not response.ok:
            raise ApiError(
                f"{response.request.method} {response.url} failed "
                f"({response.status_code}): {response.text}"
            )
        return response.json()

    def refresh_access_token(self) -> None:
        response = self.check(
            requests.post(
                self.config.token_url,
                params={"key": self.config.firebase_web_api_key},
                data={"grant_type": "refresh_token", "refresh_token": self.config.refresh_token},
            )
        )
        self.access_token = response["access_token"]

    def call(self, function_name: str, data: dict) -> dict:
        """Call a Firebase callable; get a new access token and retry once on 401 Unauthorized."""
        if not self.access_token:
            self.refresh_access_token()

        def post() -> requests.Response:
            return requests.post(
                f"{self.config.functions_base_url}/{function_name}",
                headers={"Authorization": f"Bearer {self.access_token}"},
                json={"data": data},
            )

        response = post()
        if response.status_code == 401:
            self.refresh_access_token()
            response = post()
        return self.check(response)["result"]

    def create_experiment(self, template: dict) -> str:
        response = self.call(
            "writeExperiment",
            {"collectionName": "experiments", "experimentTemplate": template},
        )
        experiment_id = response["id"]
        if not experiment_id:
            raise ApiError("writeExperiment returned no ID (experiment ID already exists?)")
        return experiment_id

    def create_cohort(self, experiment_id: str, cohort_config: dict) -> str:
        response = self.call(
            "createCohort", {"experimentId": experiment_id, "cohortConfig": cohort_config}
        )
        return response["id"]

    def add_agent(self, experiment_id: str, cohort_id: str, agent_config: dict) -> str:
        response = self.call(
            "createParticipant",
            {
                "experimentId": experiment_id,
                "cohortId": cohort_id,
                "isAnonymous": True,
                "agentConfig": agent_config,
            },
        )
        return response["id"]

    def download_participants(self, experiment_id: str) -> dict | None:
        return self.call("downloadExperimentParticipants", {"experimentId": experiment_id})["data"]

    def download_cohorts(self, experiment_id: str) -> dict | None:
        return self.call("downloadExperimentCohorts", {"experimentId": experiment_id})["data"]

    def download_stages(self, experiment_id: str) -> dict | None:
        return self.call("downloadExperimentStages", {"experimentId": experiment_id})["data"]

    def download_logs(self, experiment_id: str, limit: int = 500) -> list[dict]:
        """All logs of an experiment, fetched page by page."""
        logs, cursor = [], None
        while True:
            page = self.call(
                "downloadExperimentLogs",
                {"experimentId": experiment_id, "cursor": cursor, "limit": limit},
            )["data"]
            if page is None:
                raise ApiError(
                    f"downloadExperimentLogs failed for {experiment_id} after {len(logs)} logs"
                )
            logs += page
            if len(page) < limit:
                return logs
            cursor = page[-1]["createdTimestamp"]

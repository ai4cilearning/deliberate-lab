"""Deliberate Lab Cloud Functions callables used by the end-to-end experiment scripts."""

import sys
import time
import uuid

import requests

import config

URL = config.FUNCTIONS_BASE_URL.rstrip("/")
TOKEN_URL = (
    "http://127.0.0.1:9099/securetoken.googleapis.com/v1/token"
    if config.ISLOCAL
    else "https://securetoken.googleapis.com/v1/token"
)

access_token = ""


def check(response: requests.Response) -> dict:
    if not response.ok:
        sys.exit(
            f"{response.request.method} {response.url} failed "
            f"({response.status_code}): {response.text}"
        )
    return response.json()


def refresh_access_token() -> None:
    global access_token
    response = check(
        requests.post(
            TOKEN_URL,
            params={"key": config.FIREBASE_WEB_API_KEY},
            data={"grant_type": "refresh_token", "refresh_token": config.REFRESH_TOKEN},
        )
    )
    access_token = response["access_token"]


def call(function_name: str, data: dict) -> dict:
    """Call a Firebase callable; get a new access token and retry once on 401 Unauthorized."""
    if not access_token:
        refresh_access_token()

    def post() -> requests.Response:
        return requests.post(
            f"{URL}/{function_name}",
            headers={"Authorization": f"Bearer {access_token}"},
            json={"data": data},
        )

    response = post()
    if response.status_code == 401:
        refresh_access_token()
        response = post()
    return check(response)["result"]


def create_experiment(template: dict) -> str:
    response = call(
        "writeExperiment",
        {"collectionName": "experiments", "experimentTemplate": template},
    )
    experiment_id = response["id"]
    if not experiment_id:
        sys.exit("writeExperiment returned no ID (experiment ID already exists?)")
    return experiment_id


def create_cohort(experiment_id: str, name: str, participant_config: dict) -> str:
    now = {"seconds": int(time.time()), "nanoseconds": 0}
    cohort_config = {
        "id": str(uuid.uuid4()),
        "metadata": {
            "name": name,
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
    response = call(
        "createCohort", {"experimentId": experiment_id, "cohortConfig": cohort_config}
    )
    return response["id"]


def add_agent(experiment_id: str, cohort_id: str, agent: dict) -> str:
    response = call(
        "createParticipant",
        {
            "experimentId": experiment_id,
            "cohortId": cohort_id,
            "isAnonymous": True,
            "agentConfig": {
                "agentId": "",
                "promptContext": agent["promptContext"],
                "modelSettings": {
                    "apiType": agent["apiType"],
                    "modelName": agent["modelName"],
                },
            },
        },
    )
    return response["id"]


def download_participants(experiment_id: str) -> dict | None:
    return call("downloadExperimentParticipants", {"experimentId": experiment_id})["data"]


def download_cohorts(experiment_id: str) -> dict | None:
    return call("downloadExperimentCohorts", {"experimentId": experiment_id})["data"]


def download_stages(experiment_id: str) -> dict | None:
    return call("downloadExperimentStages", {"experimentId": experiment_id})["data"]


def download_logs(experiment_id: str, limit: int = 500) -> list[dict]:
    """All logs of an experiment, fetched page by page."""
    logs, cursor = [], None
    while True:
        page = call(
            "downloadExperimentLogs",
            {"experimentId": experiment_id, "cursor": cursor, "limit": limit},
        )["data"]
        if page is None:
            sys.exit(f"downloadExperimentLogs failed for {experiment_id} after {len(logs)} logs")
        logs += page
        if len(page) < limit:
            return logs
        cursor = page[-1]["createdTimestamp"]

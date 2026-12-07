"""Run Deliberate Lab experiments with agent participants.

Steps (for each row of SAMPLES_CSV):
- Create experiment
- Create cohorts (defined in cohort_config.py)
- Add agent participants to each cohort
"""

import csv
import os
import sys
import time
from datetime import datetime

import config
from api import add_agent, create_cohort, create_experiment
from cohort_config import COHORTS
from experiment_template import build_experiment_template

CURRENT = os.path.dirname(os.path.abspath(__file__))
EXPERIMENTS_DIR = os.path.join(CURRENT, "experiments")
EXPERIMENTS_CSV = os.path.join(
    EXPERIMENTS_DIR, f"experiments_{datetime.now():%Y%m%d_%H%M%S}.csv"
)


def load_samples() -> list[dict]:
    with open(os.path.join(CURRENT, config.DATA_CSV), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def record_experiment(conversation_id: str, experiment_id: str) -> None:
    os.makedirs(EXPERIMENTS_DIR, exist_ok=True)
    is_new = not os.path.exists(EXPERIMENTS_CSV)
    with open(EXPERIMENTS_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(["conversation_id", "experiment_id", "status"])
        writer.writerow([conversation_id, experiment_id, "IN_PROGRESS"])


def main():
    if not (
        config.FUNCTIONS_BASE_URL
        and config.FIREBASE_WEB_API_KEY
        and config.REFRESH_TOKEN
    ):
        sys.exit("Set FUNCTIONS_BASE_URL, FIREBASE_WEB_API_KEY and REFRESH_TOKEN.")

    samples = load_samples()
    total_cohorts = len(samples) * len(COHORTS)
    created_cohorts = 0

    for row in samples:
        template = build_experiment_template(row)
        experiment_id = create_experiment(template)
        record_experiment(row["conversation_id"], experiment_id)
        print(f"{row['conversation_id']} -> experiment {experiment_id}")

        for cohort in COHORTS:
            cohort_id = create_cohort(
                experiment_id,
                cohort["team"],
                template["experiment"]["defaultCohortConfig"],
            )
            print(f"  {cohort['team']}: {cohort_id}")

            for i, agent in enumerate(cohort["agents"], start=1):
                participant_id = add_agent(experiment_id, cohort_id, agent)
                print(f"    Agent {i}: {participant_id}")

            created_cohorts += 1
            if created_cohorts % config.BATCH_SIZE == 0 and created_cohorts < total_cohorts:
                print(f"Created {created_cohorts}/{total_cohorts} cohorts, waiting {config.BATCH_WAIT_SECONDS}s")
                time.sleep(config.BATCH_WAIT_SECONDS)


if __name__ == "__main__":
    main()

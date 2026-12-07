"""Run a task end to end.

create: for each sample, create an experiment, its cohorts and their agent participants, and record
the experiment in data/<task>/runs/experiments_<time>.csv.

read: for each experiment in one run's CSV, download participants, cohorts, stages and logs. Rows whose
status is SUCCESS are skipped (unless force). For the others, the status becomes SUCCESS once every
participant's currentStatus is SUCCESS. Writes data/<task>/results/experiments_<time>/<experiment_id>/{participants,cohorts,stages,logs}.json
(the folder is named after the run's CSV), plus:
- usage.json: token usage per cohort, summed from logs.json
- chat_history.txt: readable chat of each cohort, from cohorts.json
- result.json: the experiment's build_results
Downloading one experiment is BaseExperiment.download; Task keeps the run's CSV.
"""

import csv
import glob
import os
from datetime import datetime

from .app import ROOT
from .client import Client
from .cohorts import Cohort
from .experiment import BaseExperiment
from .utils import countdown


class Task:
    name: str
    description: str
    id_column: str
    data_csv: str
    # Pause between batches to avoid LLM API rate limits
    batch_size: int = 7
    batch_wait_seconds: int = 70
    experiment: BaseExperiment
    cohorts: list[Cohort]

    @property
    def task_dir(self) -> str:
        return os.path.join(ROOT, "data", self.name)

    @property
    def input_dir(self) -> str:
        return os.path.join(self.task_dir, "input")

    @property
    def runs_dir(self) -> str:
        return os.path.join(self.task_dir, "runs")

    @property
    def results_dir(self) -> str:
        return os.path.join(self.task_dir, "results")

    @property
    def fieldnames(self) -> list[str]:
        return [self.id_column, "experiment_id", "status"]

    def load_samples(self) -> list[dict]:
        with open(os.path.join(self.input_dir, self.data_csv), encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    def record_run(self, path: str, sample_id: str, experiment_id: str) -> None:
        os.makedirs(self.runs_dir, exist_ok=True)
        is_new = not os.path.exists(path)
        with open(path, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if is_new:
                writer.writerow(self.fieldnames)
            writer.writerow([sample_id, experiment_id, "IN_PROGRESS"])

    def create(self, client: Client) -> None:
        path = os.path.join(self.runs_dir, f"experiments_{datetime.now():%Y%m%d_%H%M%S}.csv")
        samples = self.load_samples()
        total_cohorts = len(samples) * len(self.cohorts)
        created_cohorts = 0

        for row in samples:
            sample_id = row[self.id_column]
            template = self.experiment.build_template(row, sample_id)
            experiment_id = client.create_experiment(template)
            self.record_run(path, sample_id, experiment_id)
            print(f"{sample_id} -> experiment {experiment_id}")

            for cohort in self.cohorts:
                cohort_id = client.create_cohort(
                    experiment_id,
                    cohort.to_config(template["experiment"]["defaultCohortConfig"]),
                )
                print(f"  {cohort.name}: {cohort_id}")

                for i, agent in enumerate(cohort.agents, start=1):
                    participant_id = client.add_agent(experiment_id, cohort_id, agent.to_config())
                    print(f"    Agent {i}: {participant_id}")

                created_cohorts += 1
                if created_cohorts % self.batch_size == 0 and created_cohorts < total_cohorts:
                    message = f"Created {created_cohorts}/{total_cohorts} cohorts, next batch in {{left}}"
                    countdown(self.batch_wait_seconds, message)

    def list_runs(self) -> list[str]:
        """Run CSVs of this task, newest first."""
        runs = sorted(glob.glob(os.path.join(self.runs_dir, "experiments_*.csv")), reverse=True)
        if not runs:
            raise FileNotFoundError(f"No experiments_*.csv in {self.runs_dir}. Run create first.")
        return runs

    def read_run(self, path: str) -> list[dict]:
        with open(path, encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def write_run(self, path: str, experiments: list[dict]) -> None:
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self.fieldnames)
            writer.writeheader()
            writer.writerows(experiments)

    def read_all(self, client: Client, path: str, force: bool = False) -> int:
        """Returns how many experiments are still in progress."""
        experiments = self.read_run(path)
        run_name = os.path.splitext(os.path.basename(path))[0]
        run_results_dir = os.path.join(self.results_dir, run_name)
        samples = {sample[self.id_column]: sample for sample in self.load_samples()}
        for row in experiments:
            if row["status"] == "SUCCESS" and not force:
                continue
            experiment_id = row["experiment_id"]
            sample = samples[row[self.id_column]]
            out_dir = os.path.join(run_results_dir, experiment_id)
            if self.experiment.download(client, experiment_id, sample, out_dir):
                row["status"] = "SUCCESS"
            print(f"  experiment_id:{experiment_id} -> {row['status']}")
            self.write_run(path, experiments)
        return sum(row["status"] != "SUCCESS" for row in experiments)

    def read(
        self, client: Client, path: str, watch: float | None = None, force: bool = False
    ) -> None:
        while True:
            print(f"Reading {path}")
            remaining = self.read_all(client, path, force)
            force = False
            print(f"{remaining} experiment(s) still in progress")
            if not watch or remaining == 0:
                break
            countdown(watch * 60, "Checking again in {left} (Ctrl+C to stop)")

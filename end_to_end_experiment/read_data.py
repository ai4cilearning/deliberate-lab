"""Download participants, cohorts and logs for every experiment in one run's CSV.

Rows whose status is SUCCESS are skipped (unless --force). For the others, the data is downloaded and
the status becomes SUCCESS once every participant's currentStatus is SUCCESS.

Usage:
    python3 read_data.py                                   # newest file in experiments/
    python3 read_data.py experiments/experiments_<time>.csv
    python3 read_data.py --watch 5                         # repeat every 5 min until all SUCCESS
    python3 read_data.py --force                           # also re-download SUCCESS rows

Writes data/<experiment_id>/{participants,cohorts,stages,logs}.json, plus:
- usage.json: token usage per cohort, summed from logs.json
- chat_history.txt: readable chat of each cohort, from cohorts.json
- result.json: per cohort, each participant's answers (labels 0-2) and the group vote
"""

import argparse
import csv
import glob
import json
import os
import sys
import time
from collections import Counter
from datetime import datetime

from api import download_cohorts, download_logs, download_participants, download_stages
import config

CURRENT = os.path.dirname(os.path.abspath(__file__))
EXPERIMENTS_DIR = os.path.join(CURRENT, "experiments")
DATA_DIR = os.path.join(CURRENT, "data")


def load_samples() -> list[dict]:
    with open(os.path.join(CURRENT, config.DATA_CSV), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def save_json(path: str, data) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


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


def format_time(timestamp: dict | None) -> str:
    if not timestamp:
        return "--:--:--"
    return datetime.fromtimestamp(timestamp["seconds"]).strftime("%H:%M:%S")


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


OPTION_TO_LABEL = {text: int(label) for label, text in config.LABEL_TO_OPTION.items()}
TITLE_TO_COLUMN = {q["title"]: q["label_column"] for q in config.MCQ_QUESTIONS}


def survey_choices(stages: dict) -> dict:
    """{questionId: (column, {choiceId: label})} for every mc question of every survey stage.

    column is the question's label_column in config.MCQ_QUESTIONS, e.g. "Mistake_Identification".
    """
    choices = {}
    for stage in stages.values():
        if stage["kind"] != "survey":
            continue
        for question in stage["questions"]:
            if question["kind"] != "mc":
                continue
            dimension = TITLE_TO_COLUMN[question["questionTitle"]]
            labels = {option["id"]: OPTION_TO_LABEL[option["text"]] for option in question["options"]}
            choices[question["id"]] = (dimension, labels)
    return choices


def participant_answers(participant: dict, choices: dict) -> dict:
    """{column: label 0-2} for one participant; None for questions they did not answer."""
    answers = {column: None for column, _ in choices.values()}
    for stage_answer in participant["answerMap"].values():
        if stage_answer["kind"] != "survey":
            continue
        for question_id, answer in stage_answer["answerMap"].items():
            if answer["kind"] == "mc" and question_id in choices:
                column, labels = choices[question_id]
                answers[column] = labels[answer["choiceId"]]
    return answers


def group_vote(votes: list[int], gold: int) -> dict:
    """Majority vote of one cohort on one question; votes exclude unanswered (None)."""
    if votes:
        top, top_n = Counter(votes).most_common(1)[0]
        majority = top if top_n > len(votes) / 2 else None  # None = no strict majority
    else:
        majority = None
    return {
        "votes": votes,
        "majority": majority,
        "unanimous": len(set(votes)) == 1,
        "correct": majority == gold,
    }


def build_results(sample: dict, participants: dict, cohorts: dict, stages: dict) -> list[dict]:
    """One result per cohort: each participant's answers (labels 0-2) and the group vote per question."""
    choices = survey_choices(stages)
    columns = [column for column, _ in choices.values()]
    gold_labels = {column: int(sample[column]) for column in columns}

    results = {}
    for participant in participants.values():
        profile = participant["profile"]
        cohort_id = profile["currentCohortId"]
        if cohort_id not in results:
            results[cohort_id] = {
                "conversation_id": sample["conversation_id"],
                "conversation_history": sample["conversation_history"],
                "cohort_id": cohort_id,
                "team": cohorts[cohort_id]["cohort"]["metadata"]["name"],
                "gold_labels": gold_labels,
                "participants": {},
            }
        results[cohort_id]["participants"][profile["publicId"]] = {
            "answers": participant_answers(participant, choices)
        }

    for result in results.values():
        answered = result["participants"].values()
        result["group"] = {
            column: group_vote(
                [p["answers"][column] for p in answered if p["answers"][column] is not None],
                gold_labels[column],
            )
            for column in columns
        }
    return list(results.values())


def latest_experiments_csv() -> str:
    files = sorted(glob.glob(os.path.join(EXPERIMENTS_DIR, "experiments_*.csv")))
    if not files:
        sys.exit(f"No experiments_*.csv in {EXPERIMENTS_DIR}. Run run.py first.")
    return files[-1]


def all_participants_done(participants: dict | None) -> bool:
    return bool(participants) and all(
        p["profile"]["currentStatus"] == "SUCCESS" for p in participants.values()
    )


def update_status(row: dict, participants: dict | None) -> None:
    if all_participants_done(participants):
        row["status"] = "SUCCESS"
    print(f"  experiment_id:{row['experiment_id']} -> {row['status']}")


def read_experiments(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_experiments(path: str, experiments: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["conversation_id", "experiment_id", "status"])
        writer.writeheader()
        writer.writerows(experiments)


def download_experiment(row: dict, sample: dict) -> None:
    """Save participants, cohorts, stages, logs, usage, chat history and results into data/<experiment_id>/.

    Saves nothing until every participant has finished.
    """
    experiment_id = row["experiment_id"]
    participants = download_participants(experiment_id)
    update_status(row, participants)
    if row["status"] != "SUCCESS":
        return

    out_dir = os.path.join(DATA_DIR, experiment_id)
    os.makedirs(out_dir, exist_ok=True)
    cohorts = download_cohorts(experiment_id)
    stages = download_stages(experiment_id)
    logs = download_logs(experiment_id)

    save_json(os.path.join(out_dir, "participants.json"), participants)
    save_json(os.path.join(out_dir, "cohorts.json"), cohorts)
    save_json(os.path.join(out_dir, "stages.json"), stages)
    save_json(os.path.join(out_dir, "logs.json"), logs)

    usage = count_usage(logs)
    save_json(os.path.join(out_dir, "usage.json"), usage)
    with open(os.path.join(out_dir, "chat_history.txt"), "w", encoding="utf-8") as f:
        f.write("\n\n".join(build_chat_history(cohorts or {}).values()) + "\n")
    save_json(
        os.path.join(out_dir, "result.json"),
        build_results(sample, participants or {}, cohorts or {}, stages or {}),
    )

    print(
        f"{experiment_id}: {len(participants or {})} participants, "
        f"{len(cohorts or {})} cohorts, {len(stages or {})} stages, {len(logs)} logs"
    )
    for cohort_id, totals in usage.items():
        print(f"  cohort {cohort_id}: {totals}")


def read_all(path: str, force: bool = False) -> int:
    """Returns how many experiments are still in progress."""
    experiments = read_experiments(path)
    samples = {sample["conversation_id"]: sample for sample in load_samples()}
    for row in experiments:
        if row["status"] == "SUCCESS" and not force:
            continue
        download_experiment(row, samples[row["conversation_id"]])
        write_experiments(path, experiments)
    return sum(row["status"] != "SUCCESS" for row in experiments)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv", nargs="?", help="experiments CSV (default: newest in experiments/)")
    parser.add_argument("--watch", type=float, metavar="MINUTES",
                        help="repeat every MINUTES until every experiment is SUCCESS")
    parser.add_argument("--force", action="store_true",
                        help="re-download experiments already marked SUCCESS (first pass only)")
    args = parser.parse_args()

    path = args.csv or latest_experiments_csv()
    force = args.force
    while True:
        print(f"Reading {path}")
        remaining = read_all(path, force)
        force = False
        print(f"{remaining} experiment(s) still in progress")
        if not args.watch or remaining == 0:
            break
        print(f"Checking again in {args.watch:g} min (Ctrl+C to stop)")
        time.sleep(args.watch * 60)


if __name__ == "__main__":
    main()

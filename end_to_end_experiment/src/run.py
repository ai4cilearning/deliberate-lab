"""Run a task with agent participants.

Usage:
    python3 src/run.py

Asks which task and command to run:
- create: create experiments, cohorts and agent participants
- read: download the results of the experiments of one run; also asks which run, whether to repeat
  until every experiment is SUCCESS, and whether to re-download experiments already marked SUCCESS
"""

import os
import sys

from ai4ci.app import AppConfig, ConfigError
from ai4ci.client import ApiError, Client
from ai4ci.task import Task
from ai4ci.tasks import TASKS

COMMANDS = {
    "create": "create experiments, cohorts and agent participants",
    "read": "download the results of the experiments of one run",
}


def choose(title: str, labels: list[str]) -> int:
    """Index of the label the user picks from a numbered menu; Enter picks the first."""
    print(title)
    for i, label in enumerate(labels, start=1):
        print(f"  {i}. {label}")
    while True:
        choice = input("Select [1]: ").strip() or "1"
        if choice.isdigit() and 1 <= int(choice) <= len(labels):
            return int(choice) - 1
        print(f"Enter a number from 1 to {len(labels)}.")


def choose_task() -> Task:
    labels = [f"{task.name} – {task.description}" for task in TASKS]
    index = choose("Task:", labels)
    return TASKS[index]()


def choose_command() -> str:
    names = list(COMMANDS)
    labels = [f"{name} – {COMMANDS[name]}" for name in names]
    index = choose("Command:", labels)
    return names[index]


def choose_run(task: Task) -> str:
    runs = task.list_runs()
    labels = [os.path.basename(run) for run in runs]
    labels[0] += " (newest)"
    index = choose("Run:", labels)
    return runs[index]


def ask_watch() -> float | None:
    while True:
        answer = input("Repeat every how many minutes until every experiment is SUCCESS? [no repeat]: ").strip()
        if not answer:
            return None
        try:
            minutes = float(answer)
        except ValueError:
            minutes = 0
        if minutes > 0:
            return minutes
        print("Enter a number of minutes greater than 0, or press Enter for no repeat.")


def ask_yes_no(question: str) -> bool:
    while True:
        answer = input(f"{question} [y/N]: ").strip().lower()
        if answer in ("", "n", "no"):
            return False
        if answer in ("y", "yes"):
            return True
        print("Enter y or n.")


def main():
    try:
        task = choose_task()
        command = choose_command()
        config = AppConfig.from_env()
        config.validate()
        client = Client(config)
        if command == "create":
            task.create(client)
        else:
            path = choose_run(task)
            watch = ask_watch()
            force = ask_yes_no("Re-download experiments already marked SUCCESS?")
            task.read(client, path, watch, force)
    except (ConfigError, ApiError, FileNotFoundError) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()

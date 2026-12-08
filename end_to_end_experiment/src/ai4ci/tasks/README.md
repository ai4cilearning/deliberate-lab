# Adding a new task

A **task** is one kind of research run: a dataset, the experiment built for each sample, the agent teams that join it, and how its results are built after the run. `bea2025.py` is the reference implementation; read it before writing a new one.

## How the pieces fit

```
run.py ── menu picks a Task from TASKS
  │
  ├─ create → Task.create(client)
  │     for each sample row:
  │        experiment.build_template(row, name)  → client.create_experiment
  │        for each Cohort: cohort.to_config(...) → client.create_cohort
  │           for each Agent: agent.to_config()  → client.add_agent
  │
  └─ read   → Task.read(client, csv, watch, force)
        for each experiment in the run CSV:
           experiment.download(...) → saves JSON, usage, chat history,
                                      and experiment.build_results(...) as result.json
```

| Shared module | Owns | Change it for a new task? |
|---|---|---|
| `app.py` | `AppConfig` (env settings) | No |
| `client.py` | `Client` (API calls, token) | Only to add a new API endpoint |
| `utils.py` | `new_id`, `timestamp`, `save_json` | No |
| `stages.py` | `Stage` builders (profile, chat, survey, mc_question, reveal) | Only to add a new stage kind (see below) |
| `agents.py` | `Agent`, `Mediator(Agent)` | No |
| `cohorts.py` | `Cohort` | No |
| `experiment.py` | `BaseExperiment` | No; override in your subclass |
| `task.py` | `Task` (create/read loops, batching, run CSV) | No; override in your subclass |

**Rule: a new task is one new file in `tasks/` plus one line in `tasks/__init__.py`.** If you find yourself editing a shared module to make your task work, that change must stay task-neutral (no task names, no MCQ-only wording) and the BEA2025 equivalence tests must still pass.

## Steps

1. Put the dataset CSV in `data/<your_task>/input/` (paths start at `end_to_end_experiment/`). It needs one column that uniquely identifies each sample.
2. Create `tasks/<your_task>.py` with two classes:
   - `<YourTask>Experiment(BaseExperiment)`: what each experiment contains (descriptions, questions, labels, stage settings) and how its results are built.
   - `<YourTask>Task(Task)`: dataset, run settings, agents and teams.
3. Register it in `tasks/__init__.py`:
   ```python
   from .bea2025 import BEA2025Task
   from .your_task import YourTask

   TASKS = [BEA2025Task, YourTask]
   ```
4. Run `python3 src/run.py create` and pick your task from the menu, then `python3 src/run.py read`.

## The experiment class

You **must** implement:

| Method | Returns | Notes |
|---|---|---|
| `build_stages(self, row)` | `list[dict]` | The stage configs for one sample, in the order participants see them. Build them with `Stage`. |
| `build_results(self, sample, participants, cohorts, stages)` | JSON-serializable | Called by `download()` once every participant has finished. Saved as `result.json`. Shape is up to the task. |

You **may** override (defaults in `BaseExperiment`):

- Create side: `metadata`, `permissions`, `default_cohort_config`, `prolific_config`, `agent_mediators`, `build_template`.
- Read side: `is_done`, `count_usage`, `build_chat_history`, `download`.
- Class attributes: `description` (shown as the experiment description), `version_id`.
- Constructor: `include_mediator`, `mediator`.

Conventions:

- **Keep data next to the behaviour that uses it.** Descriptions, prompts, questions, options and label maps are used by `build_stages` and `build_results`, so they are class attributes of the experiment, together with its settings (`chat_min_participants`, `chat_is_turn_based`, ...). Don't pass them in as constructor parameters, and never put them in `config.py` or shared modules.
- **Data used by the task's own behaviour belongs on the task**: agent roles, models and teams are used by `agent()` and `__init__` of the task.
- **Group methods with section comments**, as in `bea2025.py`:
  ```python
  # ---- create: build the experiment template ----
  ...
  # ---- read: build the downloaded results ----
  ```
- **The mediator needs a chat stage.** `agent_mediators` binds the mediator to the first stage whose `kind` is `"chat"`. If `include_mediator` is true, `build_stages` must return a chat stage, or override `agent_mediators`.
- **Text that depends on the mediator** (like BEA2025's `chat_note`) must read `self.include_mediator`, never a global.
- **Stage IDs are generated when built.** If one stage refers to another (e.g. `Stage.reveal(survey["id"])`), build the referenced stage first and pass its ID.
- **Results must not depend on wording in another task.** `build_results` should only rely on what this experiment put into its own stages (e.g. matching question titles to its own class attributes).

## The task class

Set these class attributes:

| Attribute | Meaning |
|---|---|
| `name` | Short unique slug shown in the menu. Also the task's folder name, `data/<name>/`, so **do not rename it** once runs exist. |
| `description` | One line shown in the menu. |
| `id_column` | Dataset column that identifies a sample. Used as the experiment name and as the key in the run CSV. |
| `data_csv` | Dataset file name inside `data/<name>/input/`. |
| `batch_size`, `batch_wait_seconds` | Pause after every `batch_size` cohorts, to stay under LLM rate limits. |
| `include_mediator` | Passed to the experiment. |

Then in `__init__`, set `self.experiment` and `self.cohorts`. Follow the BEA2025 shape: model settings, role prompts and team compositions as class attributes, and an `agent(role)` method:

```python
from ..agents import Agent
from ..cohorts import Cohort
from ..experiment import BaseExperiment
from ..stages import Stage
from ..task import Task


class YourTask(Task):
    name = "your_task"
    description = "One line for the menu"
    id_column = "sample_id"
    data_csv = "your_samples.csv"
    batch_size = 7
    batch_wait_seconds = 70
    include_mediator = False

    api_type = "CLAUDE"
    model_name = "claude-haiku-5-5"
    agent_roles = {
        "guide": "Guide the discussion: ...",
        "challenge": "Challenge the group’s reasoning: ...",
    }
    team_roles = {
        "team1": ["guide", "challenge"],
    }

    def __init__(self):
        self.experiment = YourExperiment(include_mediator=self.include_mediator)
        self.cohorts = [
            Cohort(name=team, agents=[self.agent(role) for role in roles])
            for team, roles in self.team_roles.items()
        ]

    def agent(self, role: str) -> Agent:
        prompt_context = self.agent_roles[role]
        return Agent(
            prompt_context=prompt_context,
            api_type=self.api_type,
            model_name=self.model_name,
        )
```

For a custom mediator, pass one to the experiment: `YourExperiment(include_mediator=True, mediator=Mediator(...))`. Otherwise `Mediator.default()` is used.

Override `create()` or `read()` only if the task's flow really differs (e.g. no cohorts, or a different status rule). Keep `fieldnames`, `record_run`, `read_run`, `write_run` unless the run CSV needs extra columns.

## Variants of an existing task

To change one setting, subclass instead of copying:

```python
class BEA2025SonnetTask(BEA2025Task):
    name = "bea2025_sonnet"
    description = "BEA2025 with Sonnet agents"
    model_name = "claude-sonnet-5-5"
```

To change the experiment (e.g. different questions or turn-based chat), subclass `BEA2025Experiment`, override the attribute or method, and build it in the task's `__init__`.

## Adding a new stage kind

If no `Stage` builder fits, add a static method to `Stage` in `stages.py` that returns the exact dict the API expects for that kind (see `utils/src/stages/` in the main repo for the types). Keep it free of task content: take text and options as parameters.

## Code style

These rules come from code review of the existing modules:

- **No unnecessary comments.** Do not comment what the code already says. Comment only what is hard to understand (a non-obvious API rule, a rate limit, where a value comes from).
- **Readable calls.** Do not nest expressions inside call arguments. Name intermediate values and pass keyword arguments:
  ```python
  gold_label = row[question["label_column"]].strip()
  correct_text = self.label_to_option[gold_label]
  Stage.mc_question(title=question["title"], options=self.mcq_options, correct_text=correct_text)
  ```
  When a list is built inline inside a call, extract a small method (like `mc_questions(row)`).
- **Generic names in generic code.** Base classes and shared modules must not assume MCQ, scoring, or a particular column. Use words like "results", not "score".
- **No globals.** Settings and content are class attributes, not module-level variables.

## Checking your task

- **Preview the experiment before creating it.** Build the experiment JSON that `create` would send to `client.create_experiment(template)` and read it yourself. This needs no `.env`, token or network, so you can check the stages, chat text, questions and correct answers before creating real experiments and spending LLM calls. From `end_to_end_experiment/`:
  ```sh
  venv/bin/python -c "
  import sys, json; sys.path.insert(0, 'src')
  from ai4ci.tasks.bea2025 import BEA2025Task
  task = BEA2025Task()
  row = task.load_samples()[0]
  template = task.experiment.build_template(row, row[task.id_column])
  print(json.dumps(template, indent=2, ensure_ascii=False))
  "
  ```
  - `BEA2025Task()` builds the task: its experiment and cohorts. Use your own task class here.
  - `task.load_samples()[0]` reads the dataset CSV and takes the first sample.
  - `build_template(row, row[task.id_column])` builds the experiment JSON for that sample, named by its ID column.
- Test `build_results` on a saved `data/<task>/results/experiments_<time>/<experiment_id>/` folder (load `participants.json`, `cohorts.json`, `stages.json` and the sample row).
- Run `venv/bin/python -m pytest tests` to check BEA2025 still matches the old scripts.

## Known limitation

`read` does not yet check that the run CSV belongs to the chosen task. Picking the wrong task for a CSV fails with a `KeyError`, or, if two tasks share an ID column and dataset, builds results with the wrong task. Always pick the task that created the run.

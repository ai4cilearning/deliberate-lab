"""BEA 2025 shared task: evaluate AI tutor responses (Mistake Identification, Mistake Location,
Providing Guidance, Actionability)."""

import json
from collections import Counter

from ..agents import Agent
from ..cohorts import Cohort
from ..experiment import BaseExperiment
from ..stages import Stage
from ..task import Task


class BEA2025Experiment(BaseExperiment):
    description = """Based on the conversation history between the student and the tutor, evaluate the tutor's final response across our dimensions: Mistake Identification, Mistake Location, Providing Guidance, and Actionability.
Mistake Identification: Has the tutor identified/recognized a mistake in a student’s response?
Mistake Location: Does the tutor’s response accurately point to a genuine mistake and its location?
Providing guidance: Does the tutor offer correct and relevant guidance, such as an explanation, elaboration, hint, examples, and so on?
Actionability: Is it clear from the tutor’s feedback what the student should do next?
The group reads the entire conversation history and the final tutor response, then discusses, analyses, and assesses the response as Yes, To some extent, or No across all four assessment dimensions (Yes = Good, To some extent = Medium, No = Bad).
"""
    evaluation_text = description

    # Correct answer of each question comes from the sample's label_column
    mcq_primary_text = "Based on the previous group discussion, please answer following questions."
    mcq_options = ["Yes", "To some extent", "No"]
    label_to_option = {"2": "Yes", "1": "To some extent", "0": "No"}
    mcq_questions = [
        {
            "title": "Mistake Identification: Has the tutor identified/recognized a mistake in a student’s response?",
            "label_column": "Mistake_Identification",
        },
        {
            "title": "Mistake Location: Does the tutor’s response accurately point to a genuine mistake and its location?",
            "label_column": "Mistake_Location",
        },
        {
            "title": "Providing guidance: Does the tutor offer correct and relevant guidance, such as an explanation, elaboration, hint, examples, and so on?",
            "label_column": "Providing_Guidance",
        },
        {
            "title": "Actionability: Is it clear from the tutor’s feedback what the student should do next?",
            "label_column": "Actionability",
        },
    ]

    chat_note_with_mediator = (
        "\nNote: Do not leave the chat until the Mediator explicitly allows you to do so and "
        "instructs everyone to move to the next stage."
    )
    chat_note_without_mediator = (
        "\nNote: Do not leave the chat until everyone in the group has agreed to leave and proceed to the next stage."
    )
    chat_min_participants = 2
    chat_is_turn_based = False

    # ---- create: build the experiment template ----

    @property
    def chat_note(self) -> str:
        return self.chat_note_with_mediator if self.include_mediator else self.chat_note_without_mediator

    def chat_primary_text(self, row: dict) -> str:
        return (
            f'"conversation_history": {json.dumps(row["conversation_history"], ensure_ascii=False)},\n'
            f'"response": {json.dumps(row["tutor_response"], ensure_ascii=False)}\n\n'
            + self.evaluation_text
            + self.chat_note
        )

    def mc_questions(self, row: dict) -> list[dict]:
        questions = []
        for question in self.mcq_questions:
            gold_label = row[question["label_column"]].strip()
            correct_text = self.label_to_option[gold_label]
            questions.append(
                Stage.mc_question(
                    title=question["title"],
                    options=self.mcq_options,
                    correct_text=correct_text,
                )
            )
        return questions

    def build_stages(self, row: dict) -> list[dict]:
        chat = Stage.chat(
            primary_text=self.chat_primary_text(row),
            min_participants=self.chat_min_participants,
            is_turn_based=self.chat_is_turn_based,
        )
        survey = Stage.survey(
            name="MCQ",
            primary_text=self.mcq_primary_text,
            questions=self.mc_questions(row),
        )
        return [Stage.profile(), chat, survey, Stage.reveal(survey["id"])]

    # ---- read: build the downloaded results ----

    def survey_choices(self, stages: dict) -> dict:
        """{questionId: (column, {choiceId: label})} for every mc question of every survey stage.

        column is the question's label_column in mcq_questions, e.g. "Mistake_Identification".
        """
        option_to_label = {text: int(label) for label, text in self.label_to_option.items()}
        title_to_column = {q["title"]: q["label_column"] for q in self.mcq_questions}
        choices = {}
        for stage in stages.values():
            if stage["kind"] != "survey":
                continue
            for question in stage["questions"]:
                if question["kind"] != "mc":
                    continue
                dimension = title_to_column[question["questionTitle"]]
                labels = {option["id"]: option_to_label[option["text"]] for option in question["options"]}
                choices[question["id"]] = (dimension, labels)
        return choices

    @staticmethod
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

    @staticmethod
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

    def build_results(self, sample: dict, participants: dict, cohorts: dict, stages: dict) -> list[dict]:
        """One result per cohort: each participant's answers (labels 0-2) and the group vote per question."""
        choices = self.survey_choices(stages)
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
                "answers": self.participant_answers(participant, choices)
            }

        for result in results.values():
            answered = result["participants"].values()
            result["group"] = {
                column: self.group_vote(
                    [p["answers"][column] for p in answered if p["answers"][column] is not None],
                    gold_labels[column],
                )
                for column in columns
            }
        return list(results.values())


class BEA2025Task(Task):
    name = "bea2025"
    description = "Evaluate AI tutor responses (MI, ML, PG, ACT)"
    id_column = "conversation_id"
    data_csv = "experiment_test_samples.csv"
    batch_size = 7
    batch_wait_seconds = 70
    include_mediator = False

    api_type = "CLAUDE"
    model_name = "claude-haiku-5-5"
    agent_roles = {
        "guide": "Guide the discussion: Keep the conversation focused and help the group move to the next point when it is ready.",
        "resolve_disagreement": "Help resolve a disagreement: Clarify where members disagree and help them find common ground.",
        "suggest_ideas": "Suggest new ideas or perspectives: Bring up options or viewpoints the group has yet to consider.",
        "challenge": "Challenge the group’s reasoning: Question an assumption and ask members to explain or reconsider it.",
        "evaluate": "Evaluate ideas: Point out the strengths and weaknesses of the ideas or options being discussed, without choosing one for the group.",
        "summarise_encourage": "Offer encouragement: Acknowledge contributions and encourage members to build on each other’s ideas.\nSummarise the discussion: Give a short recap of key points, agreements, and unresolved questions so far.",
        "recommend": "Recommend an option: Point out which option is the best among those being discussed and explain why.",
        "drive": "Drive the group towards its goals: Takes initiative, motivates the team towards achieving its goals, and encourages members to take action to get things done.",
    }
    team_roles = {
        # 13 Executor, 1 Supporter, 3 Thinker, 4 Challenger, 2 Supporter
        "team1": ["drive", "guide", "suggest_ideas", "challenge", "resolve_disagreement"],
        # 13 Executor, 1 Supporter, 3 Thinker, 10 Challenger, 6&8 Supporter
        "team2": ["drive", "guide", "suggest_ideas", "recommend", "summarise_encourage"],
        # 13 Executor, 3 Thinker, 6&8 Supporter
        "team5": ["drive", "suggest_ideas", "summarise_encourage"],
        # 13 Executor, 3 Thinker
        "team6": ["drive", "suggest_ideas"],
        # 3 Thinker, 6&8 Supporter
        "team7": ["suggest_ideas", "summarise_encourage"],
    }

    def __init__(self):
        self.experiment = BEA2025Experiment(include_mediator=self.include_mediator)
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

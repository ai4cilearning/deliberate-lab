"""Builders for the stage configs of an experiment template."""

from .utils import new_id


class Stage:
    @staticmethod
    def descriptions(primary_text: str = "") -> dict:
        return {"primaryText": primary_text, "infoText": "", "helpText": ""}

    @staticmethod
    def progress(min_participants: int = 0, wait_for_all: bool = False) -> dict:
        return {
            "minParticipants": min_participants,
            "waitForAllParticipants": wait_for_all,
            "showParticipantProgress": True,
        }

    @staticmethod
    def profile() -> dict:
        return {
            "id": new_id(),
            "kind": "profile",
            "name": "View randomly assigned profile",
            "descriptions": Stage.descriptions(),
            "progress": Stage.progress(),
            "profileType": "ANONYMOUS_ANIMAL",
        }

    @staticmethod
    def chat(primary_text: str, min_participants: int = 0, is_turn_based: bool = False) -> dict:
        return {
            "id": new_id(),
            "kind": "chat",
            "name": "Group chat",
            "descriptions": Stage.descriptions(primary_text),
            "progress": Stage.progress(min_participants=min_participants),
            "discussions": [],
            "timeLimitInMinutes": None,
            "timeMinimumInMinutes": None,
            "isTurnBased": is_turn_based,
            "enableReactionsAndReplies": True,
        }

    @staticmethod
    def mc_question(title: str, options: list[str], correct_text: str) -> dict:
        option_configs = [{"id": new_id(), "imageId": "", "text": text} for text in options]
        correct_id = next(o["id"] for o in option_configs if o["text"] == correct_text)
        return {
            "id": new_id(),
            "kind": "mc",
            "questionTitle": title,
            "options": option_configs,
            "correctAnswerId": correct_id,
            "displayType": "radio",
            "condition": None,
        }

    @staticmethod
    def survey(name: str, primary_text: str, questions: list[dict]) -> dict:
        return {
            "id": new_id(),
            "kind": "survey",
            "name": name,
            "descriptions": Stage.descriptions(primary_text),
            "progress": Stage.progress(),
            "questions": questions,
            "timeLimitInMinutes": None,
            "timeMinimumInMinutes": None,
        }

    @staticmethod
    def reveal(survey_stage_id: str) -> dict:
        return {
            "id": new_id(),
            "kind": "reveal",
            "name": "Reveal",
            "descriptions": Stage.descriptions(),
            "progress": Stage.progress(wait_for_all=True),
            "items": [
                {
                    "id": survey_stage_id,
                    "kind": "survey",
                    "revealAudience": "ALL",
                    "revealScorableOnly": True,
                }
            ],
        }

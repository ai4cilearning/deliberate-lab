"""Settings for run.py. Edit these, not run.py."""

import json
import os

from dotenv import load_dotenv

# Load FUNCTIONS_BASE_URL, FIREBASE_WEB_API_KEY and REFRESH_TOKEN from .env next to this file
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# Base URL of the deployed Cloud Functions, e.g.
# "https://us-central1-<your-project-id>.cloudfunctions.net"
FUNCTIONS_BASE_URL = os.environ.get("FUNCTIONS_BASE_URL", "")

# Firebase web API key: `apiKey` in frontend/firebase_config.ts (public, not a secret)
FIREBASE_WEB_API_KEY = os.environ.get("FIREBASE_WEB_API_KEY", "")

# Firebase refresh token of the signed-in experimenter (keep it secret).
# DevTools > Application > IndexedDB > firebaseLocalStorageDb > firebaseLocalStorage
# > value.stsTokenManager.refreshToken
REFRESH_TOKEN = os.environ.get("REFRESH_TOKEN", "")

# Samples: one experiment per row, named by conversation_id
DATA_CSV = "experiment_test_samples.csv"

# True: call the localhost API. False: call the deployed API.
ISLOCAL = False

# Pause between batches to avoid LLM API rate limits
BATCH_SIZE = 7
BATCH_WAIT_SECONDS = 70
INCLUDE_MEDIATOR = False

EXPERIMENT_DESCRIPTION = """Based on the conversation history between the student and the tutor, evaluate the tutor's final response across our dimensions: Mistake Identification, Mistake Location, Providing Guidance, and Actionability.
Mistake Identification: Has the tutor identified/recognized a mistake in a student’s response?
Mistake Location: Does the tutor’s response accurately point to a genuine mistake and its location?
Providing guidance: Does the tutor offer correct and relevant guidance, such as an explanation, elaboration, hint, examples, and so on?
Actionability: Is it clear from the tutor’s feedback what the student should do next?
The group reads the entire conversation history and the final tutor response, then discusses, analyses, and assesses the response as Yes, To some extent, or No across all four assessment dimensions (Yes = Good, To some extent = Medium, No = Bad).
"""

EVALUATION_TEXT = EXPERIMENT_DESCRIPTION

CHAT_NOTE = (
    "\nNote: Do not leave the chat until the Mediator explicitly allows you to do so and "
    "instructs everyone to move to the next stage."
    if INCLUDE_MEDIATOR
    else "\nNote: Do not leave the chat until everyone in the group has agreed to leave and proceed to the next stage."
)


def chat_primary_text(row: dict) -> str:
    return (
        f'"conversation_history": {json.dumps(row["conversation_history"], ensure_ascii=False)},\n'
        f'"response": {json.dumps(row["tutor_response"], ensure_ascii=False)}\n\n'
        + EVALUATION_TEXT
        + CHAT_NOTE
    )


CHAT_MIN_PARTICIPANTS = 2
CHAT_IS_TURN_BASED = False

# MCQ survey stage (correct answer comes from each row's label_column)
MCQ_PRIMARY_TEXT = (
    "Based on the previous group discussion, please answer following questions."
)
MCQ_OPTIONS = ["Yes", "To some extent", "No"]
LABEL_TO_OPTION = {"2": "Yes", "1": "To some extent", "0": "No"}
MCQ_QUESTIONS = [
    {
        "title": "Mistake Identification: Has the tutor identified/recognized a mistake in a student’s response?",
        "options": MCQ_OPTIONS,
        "label_column": "Mistake_Identification",
    },
    {
        "title": "Mistake Location: Does the tutor’s response accurately point to a genuine mistake and its location?",
        "options": MCQ_OPTIONS,
        "label_column": "Mistake_Location",
    },
    {
        "title": "Providing guidance: Does the tutor offer correct and relevant guidance, such as an explanation, elaboration, hint, examples, and so on?",
        "options": MCQ_OPTIONS,
        "label_column": "Providing_Guidance",
    },
    {
        "title": "Actionability: Is it clear from the tutor’s feedback what the student should do next?",
        "options": MCQ_OPTIONS,
        "label_column": "Actionability",
    },
]

# Agent mediator
MEDIATOR = {
    "personaName": "Agent Mediator",
    "name": "Mediator",
    "avatar": "🤖",
    "description": "Helps group members clarify a specific disagreement, find common ground between their positions, and finalise the result.",
    "apiType": "CLAUDE",
    "modelName": "claude-haiku-5-5",
    "instructions": "Your instructions are to facilitate this group chat. Make sure all participants have a chance to speak and that everyone is polite to one another.",
}

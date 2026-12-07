"""Build `experimentTemplate`"""

import time
import uuid

import config


def new_id() -> str:
    return str(uuid.uuid4())


def timestamp() -> dict:
    return {"seconds": int(time.time()), "nanoseconds": 0}


def descriptions(primary_text: str = "") -> dict:
    return {"primaryText": primary_text, "infoText": "", "helpText": ""}


def progress(min_participants: int = 0, wait_for_all: bool = False) -> dict:
    return {
        "minParticipants": min_participants,
        "waitForAllParticipants": wait_for_all,
        "showParticipantProgress": True,
    }


def profile_stage() -> dict:
    return {
        "id": new_id(),
        "kind": "profile",
        "name": "View randomly assigned profile",
        "descriptions": descriptions(),
        "progress": progress(),
        "profileType": "ANONYMOUS_ANIMAL",
    }


def chat_stage(row: dict) -> dict:
    return {
        "id": new_id(),
        "kind": "chat",
        "name": "Group chat",
        "descriptions": descriptions(config.chat_primary_text(row)),
        "progress": progress(min_participants=config.CHAT_MIN_PARTICIPANTS),
        "discussions": [],
        "timeLimitInMinutes": None,
        "timeMinimumInMinutes": None,
        "isTurnBased": config.CHAT_IS_TURN_BASED,
        "enableReactionsAndReplies": True,
    }


def mc_question(question: dict, row: dict) -> dict:
    options = [
        {"id": new_id(), "imageId": "", "text": text} for text in question["options"]
    ]
    correct_text = config.LABEL_TO_OPTION[row[question["label_column"]].strip()]
    correct_id = next(o["id"] for o in options if o["text"] == correct_text)
    return {
        "id": new_id(),
        "kind": "mc",
        "questionTitle": question["title"],
        "options": options,
        "correctAnswerId": correct_id,
        "displayType": "radio",
        "condition": None,
    }


def survey_stage(row: dict) -> dict:
    return {
        "id": new_id(),
        "kind": "survey",
        "name": "MCQ",
        "descriptions": descriptions(config.MCQ_PRIMARY_TEXT),
        "progress": progress(),
        "questions": [mc_question(q, row) for q in config.MCQ_QUESTIONS],
        "timeLimitInMinutes": None,
        "timeMinimumInMinutes": None,
    }


def reveal_stage(survey_stage_id: str) -> dict:
    return {
        "id": new_id(),
        "kind": "reveal",
        "name": "Reveal",
        "descriptions": descriptions(),
        "progress": progress(wait_for_all=True),
        "items": [
            {
                "id": survey_stage_id,
                "kind": "survey",
                "revealAudience": "ALL",
                "revealScorableOnly": True,
            }
        ],
    }


def mediator_chat_prompt(chat_stage_id: str) -> dict:
    return {
        "id": chat_stage_id,
        "type": "chat",
        "prompt": [
            {
                "type": "TEXT",
                "text": "You are participating in a live conversation as the following online alias:",
            },
            {"type": "PROFILE_INFO"},
            {"type": "PROFILE_CONTEXT"},
            {"type": "CHAT_MEDIATOR_INSTRUCTIONS"},
            {
                "type": "STAGE_CONTEXT",
                "stageId": chat_stage_id,
                "includePrimaryText": True,
                "includeInfoText": False,
                "includeHelpText": False,
                "includeParticipantAnswers": True,
                "includeStageDisplay": True,
            },
            {"type": "TEXT", "text": config.MEDIATOR["instructions"]},
        ],
        "includeScaffoldingInPrompt": True,
        "numRetries": 0,
        "generationConfig": {
            "maxTokens": None,
            "stopSequences": None,
            "temperature": 0.5,
            "topP": 0.1,
            "frequencyPenalty": 0.1,
            "presencePenalty": 0.1,
            "reasoningLevel": None,
            "reasoningBudget": None,
            "includeReasoning": False,
            "disableSafetyFilters": False,
            "providerOptions": None,
            "customRequestBodyFields": [],
        },
        "structuredOutputConfig": {
            "enabled": True,
            "type": "JSON_SCHEMA",
            "schema": {
                "type": "OBJECT",
                "properties": [
                    {
                        "name": "explanation",
                        "schema": {
                            "type": "STRING",
                            "description": "1-2 sentences explaining why you are sending this message, or why you are staying silent, based on your persona and the chat context.",
                        },
                    },
                    {
                        "name": "shouldRespond",
                        "schema": {
                            "type": "BOOLEAN",
                            "description": "True if you will send a message, False if you prefer to stay silent.",
                        },
                    },
                    {
                        "name": "response",
                        "schema": {
                            "type": "STRING",
                            "description": "Your chat message (empty if you prefer to stay silent).",
                        },
                    },
                    {
                        "name": "readyToEndChat",
                        "schema": {
                            "type": "BOOLEAN",
                            "description": "Whether or not you completed your goals and are ready to end the conversation.",
                        },
                    },
                ],
            },
            "appendToPrompt": True,
            "shouldRespondField": "shouldRespond",
            "messageField": "response",
            "explanationField": "explanation",
            "readyToEndField": "readyToEndChat",
        },
        "chatSettings": {
            "wordsPerMinute": None,
            "minMessagesBeforeResponding": 0,
            "canSelfTriggerCalls": False,
            "maxResponses": 100,
            "initialMessage": "",
            "includeTimestampsPrivateChat": False,
        },
    }


def agent_mediator(chat_stage_id: str) -> dict:
    m = config.MEDIATOR
    return {
        "persona": {
            "id": new_id(),
            "name": m["personaName"],
            "description": m["description"],
            "type": "mediator",
            "isDefaultAddToCohort": True,
            "defaultProfile": {
                "name": m["name"],
                "avatar": m["avatar"],
                "pronouns": None,
            },
            "defaultModelSettings": {
                "apiType": m["apiType"],
                "modelName": m["modelName"],
            },
        },
        "promptMap": {chat_stage_id: mediator_chat_prompt(chat_stage_id)},
    }


def build_experiment_template(row: dict) -> dict:
    chat = chat_stage(row)
    survey = survey_stage(row)
    stages = [profile_stage(), chat, survey, reveal_stage(survey["id"])]
    now = timestamp()
    name = row["conversation_id"]

    return {
        "id": "",
        "experiment": {
            "id": new_id(),
            "versionId": 19,
            "metadata": {
                "name": name,
                "publicName": "",
                "description": config.EXPERIMENT_DESCRIPTION,
                "tags": [],
                "creator": "",
                "starred": {},
                "dateCreated": now,
                "dateModified": now,
            },
            "permissions": {"visibility": "private", "readers": []},
            "defaultCohortConfig": {
                "minParticipantsPerCohort": None,
                "maxParticipantsPerCohort": None,
                "includeAllParticipantsInCohortCount": False,
                "botProtection": False,
            },
            "prolificConfig": {
                "enableProlificIntegration": False,
                "defaultRedirectCode": "",
                "attentionFailRedirectCode": "",
                "bootedRedirectCode": "",
            },
            "stageIds": [],
            "cohortLockMap": {},
            "variableConfigs": [],
            "variableMap": {},
            "cohortDefinitions": None,
        },
        "stageConfigs": stages,
        "agentMediators": [agent_mediator(chat["id"])]
        if config.INCLUDE_MEDIATOR
        else [],
        "agentParticipants": [],
    }

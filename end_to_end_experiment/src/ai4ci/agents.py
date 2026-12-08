from dataclasses import dataclass

from .utils import new_id


@dataclass(kw_only=True)
class Agent:
    prompt_context: str = ""
    api_type: str
    model_name: str

    def model_settings(self) -> dict:
        return {"apiType": self.api_type, "modelName": self.model_name}

    def to_config(self) -> dict:
        return {
            "agentId": "",
            "promptContext": self.prompt_context,
            "modelSettings": self.model_settings(),
        }


@dataclass(kw_only=True)
class Mediator(Agent):
    persona_name: str
    name: str
    avatar: str
    description: str
    instructions: str

    @classmethod
    def default(cls) -> "Mediator":
        return cls(
            persona_name="Agent Mediator",
            name="Mediator",
            avatar="🤖",
            description="Helps group members clarify a specific disagreement, find common ground between their positions, and finalise the result.",
            api_type="CLAUDE",
            model_name="claude-haiku-5-5",
            instructions="Your instructions are to facilitate this group chat. Make sure all participants have a chance to speak and that everyone is polite to one another.",
        )

    def chat_prompt(self, chat_stage_id: str) -> dict:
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
                {"type": "TEXT", "text": self.instructions},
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

    def agent_mediator(self, chat_stage_id: str) -> dict:
        return {
            "persona": {
                "id": new_id(),
                "name": self.persona_name,
                "description": self.description,
                "type": "mediator",
                "isDefaultAddToCohort": True,
                "defaultProfile": {
                    "name": self.name,
                    "avatar": self.avatar,
                    "pronouns": None,
                },
                "defaultModelSettings": self.model_settings(),
            },
            "promptMap": {chat_stage_id: self.chat_prompt(chat_stage_id)},
        }

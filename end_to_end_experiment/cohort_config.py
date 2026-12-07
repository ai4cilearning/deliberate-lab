"""Cohorts created in every experiment: one list of agent participants per cohort."""

AGENT_ROLES = {
    "guide": "Guide the discussion: Keep the conversation focused and help the group move to the next point when it is ready.",
    "resolve_disagreement": "Help resolve a disagreement: Clarify where members disagree and help them find common ground.",
    "suggest_ideas": "Suggest new ideas or perspectives: Bring up options or viewpoints the group has yet to consider.",
    "challenge": "Challenge the group’s reasoning: Question an assumption and ask members to explain or reconsider it.",
    "evaluate": "Evaluate ideas: Point out the strengths and weaknesses of the ideas or options being discussed, without choosing one for the group.",
    "summarise_encourage": "Offer encouragement: Acknowledge contributions and encourage members to build on each other’s ideas.\nSummarise the discussion: Give a short recap of key points, agreements, and unresolved questions so far.",
    "recommend": "Recommend an option: Point out which option is the best among those being discussed and explain why.",
    "drive": "Drive the group towards its goals: Takes initiative, motivates the team towards achieving its goals, and encourages members to take action to get things done.",
}
MODELS = {"sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5"}

MODEL = {"apiType": "CLAUDE", "modelName": MODELS["haiku"]}


def agent(role):
    return {"promptContext": AGENT_ROLES[role], **MODEL}


COHORTS = [
    {
        "team": "team1",  # 13 Executor, 1 Supporter, 3 Thinker, 4 Challenger, 2 Supporter
        "agents": [
            agent("drive"),
            agent("guide"),
            agent("suggest_ideas"),
            agent("challenge"),
            agent("resolve_disagreement"),
        ],
    },
    {
        "team": "team2",  # 13 Executor, 1 Supporter, 3 Thinker, 10 Challenger, 6&8 Supporter
        "agents": [
            agent("drive"),
            agent("guide"),
            agent("suggest_ideas"),
            agent("recommend"),
            agent("summarise_encourage"),
        ],
    },
    {
        "team": "team5",  # 13 Executor, 3 Thinker, 6&8 Supporter
        "agents": [
            agent("drive"),
            agent("suggest_ideas"),
            agent("summarise_encourage"),
        ],
    },
    {
        "team": "team6",  # 13 Executor, 3 Thinker
        "agents": [
            agent("drive"),
            agent("suggest_ideas"),
        ],
    },
    {
        "team": "team7",  # 3 Thinker, 6&8 Supporter
        "agents": [
            agent("suggest_ideas"),
            agent("summarise_encourage"),
        ],
    },
]

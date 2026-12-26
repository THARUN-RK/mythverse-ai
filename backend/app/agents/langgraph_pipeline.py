"""LangGraph multi-agent orchestration graphs for Research -> Story and Character -> Scene."""

from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.base import (
    BaseCharacterProvider,
    BaseResearchProvider,
    BaseSceneBreakdownProvider,
    BaseStoryProvider,
    GeneratedCharactersResult,
    GeneratedScenesResult,
    GeneratedScreenplay,
    ResearchFindings,
)


class StoryGraphState(TypedDict, total=False):
    project_id: str
    topic_category: str
    topic_query: str
    language: str
    video_format: str
    target_duration_seconds: int
    director_notes: str | None
    use_web_grounding: bool
    research_findings: ResearchFindings
    screenplay: GeneratedScreenplay


class SceneCharacterGraphState(TypedDict, total=False):
    project_id: str
    topic_category: str
    screenplay_markdown: str
    video_format: str
    target_duration_seconds: int
    characters_result: GeneratedCharactersResult
    scenes_result: GeneratedScenesResult


def build_story_research_graph(
    *,
    research_provider: BaseResearchProvider,
    story_provider: BaseStoryProvider,
):
    """Compile a LangGraph workflow: START -> research_agent -> story_agent -> END."""

    async def research_node(state: StoryGraphState) -> dict:
        findings = await research_provider.research_topic(
            topic_query=state["topic_query"],
            category=state["topic_category"],
            use_web_grounding=state.get("use_web_grounding", True),
        )
        return {"research_findings": findings}

    async def story_node(state: StoryGraphState) -> dict:
        screenplay = await story_provider.write_screenplay(
            topic_query=state["topic_query"],
            category=state["topic_category"],
            language=state["language"],
            video_format=state["video_format"],
            target_duration_seconds=state["target_duration_seconds"],
            research=state["research_findings"],
            director_notes=state.get("director_notes"),
        )
        return {"screenplay": screenplay}

    graph = StateGraph(StoryGraphState)
    graph.add_node("research_agent", research_node)
    graph.add_node("story_agent", story_node)
    graph.add_edge(START, "research_agent")
    graph.add_edge("research_agent", "story_agent")
    graph.add_edge("story_agent", END)
    return graph.compile()


def build_scene_character_graph(
    *,
    character_provider: BaseCharacterProvider,
    scene_provider: BaseSceneBreakdownProvider,
):
    """Compile a LangGraph workflow: START -> character_agent -> scene_agent -> END."""

    async def character_node(state: SceneCharacterGraphState) -> dict:
        chars = await character_provider.extract_characters(
            screenplay_markdown=state["screenplay_markdown"],
            category=state["topic_category"],
        )
        return {"characters_result": chars}

    async def scene_node(state: SceneCharacterGraphState) -> dict:
        chars = state["characters_result"].characters
        scenes = await scene_provider.breakdown_scenes(
            screenplay_markdown=state["screenplay_markdown"],
            characters=chars,
            video_format=state["video_format"],
            target_duration_seconds=state["target_duration_seconds"],
        )
        return {"scenes_result": scenes}

    graph = StateGraph(SceneCharacterGraphState)
    graph.add_node("character_agent", character_node)
    graph.add_node("scene_agent", scene_node)
    graph.add_edge(START, "character_agent")
    graph.add_edge("character_agent", "scene_agent")
    graph.add_edge("scene_agent", END)
    return graph.compile()

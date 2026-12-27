"""Agent 1 (Research Planner) and Query Generator nodes."""

from app.agents.schemas import (
    QueryGeneratorOutput,
    ResearchGraphState,
    ResearchPlanOutput,
)
from app.services.llm.provider import (
    ProviderRuntimeConfig,
    TokenUsageRecord,
    invoke_structured,
)


async def run_research_planner(
    state: ResearchGraphState,
    *,
    runtime: ProviderRuntimeConfig,
    llm_override=None,  # type: ignore[no-untyped-def]
) -> dict:
    """Decompose the research question into objectives, subtopics, questions, and evidence criteria."""
    tracker = TokenUsageRecord()
    depth = state.get("depth", "standard")
    instructions = state.get("instructions") or "None provided."
    prefs = state.get("source_preferences") or {}

    system_prompt = (
        "You are Nyx Research Planner, a senior intelligence research strategist. "
        "Decompose the research question into structured objectives, subtopics, analytical sub-questions, "
        "search strategy, and strict evidence requirements. Return only structured data."
    )
    user_prompt = (
        f"Research question: {state['question']}\n"
        f"Requested depth: {depth}\n"
        f"Max target sources: {state.get('max_sources', 12)}\n"
        f"Date range: {state.get('date_range_start') or 'Any'} to {state.get('date_range_end') or 'Present'}\n"
        f"Source preferences: {prefs}\n"
        f"Additional analyst instructions: {instructions}\n"
    )

    plan = await invoke_structured(
        stage="planning",
        schema=ResearchPlanOutput,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        runtime=runtime,
        tracker=tracker,
        llm_override=llm_override,
    )

    return {
        "plan": plan.model_dump(),
        "current_node": "research_planner",
        "tokens_input": state.get("tokens_input", 0) + tracker.tokens_input,
        "tokens_output": state.get("tokens_output", 0) + tracker.tokens_output,
        "estimated_cost_usd": state.get("estimated_cost_usd", 0.0) + tracker.estimated_cost_usd,
    }


async def run_query_generator(
    state: ResearchGraphState,
    *,
    runtime: ProviderRuntimeConfig,
    llm_override=None,  # type: ignore[no-untyped-def]
) -> dict:
    """Generate targeted, non-redundant web search queries aligned with the research plan."""
    tracker = TokenUsageRecord()
    depth = state.get("depth", "standard")
    target_queries = {"quick": 3, "standard": 5, "deep": 8}.get(depth, 5)
    plan = state.get("plan") or {}

    system_prompt = (
        "You are Nyx Query Generator. Produce concise, high-signal search engine queries "
        "that cover primary reports, official statistics, independent journalism, and dissenting analyses. "
        f"Generate around {target_queries} distinct queries."
    )
    user_prompt = (
        f"Main question: {state['question']}\n"
        f"Subtopics: {plan.get('subtopics', [])}\n"
        f"Research questions: {plan.get('research_questions', [])}\n"
        f"Search strategy: {plan.get('search_strategy', {})}\n"
        f"Date constraints: {state.get('date_range_start') or 'Any'} to {state.get('date_range_end') or 'Present'}\n"
    )

    output = await invoke_structured(
        stage="query_generation",
        schema=QueryGeneratorOutput,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        runtime=runtime,
        tracker=tracker,
        llm_override=llm_override,
    )

    queries = [q.model_dump() for q in output.queries[:target_queries]]
    return {
        "queries": queries,
        "current_node": "query_generator",
        "tokens_input": state.get("tokens_input", 0) + tracker.tokens_input,
        "tokens_output": state.get("tokens_output", 0) + tracker.tokens_output,
        "estimated_cost_usd": state.get("estimated_cost_usd", 0.0) + tracker.estimated_cost_usd,
    }

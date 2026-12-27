"""Compiled LangGraph stateful research workflow with checkpointing and human-approval interrupts."""

import time
from collections.abc import Awaitable, Callable
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.collection_nodes import (
    run_evidence_deduplication,
    run_source_extraction,
    run_source_quality_evaluator,
    run_web_search,
)
from app.agents.planning_nodes import run_query_generator, run_research_planner
from app.agents.schemas import ResearchGraphState
from app.agents.synthesis_nodes import (
    run_citation_validator,
    run_report_generator,
    run_research_synthesis,
)
from app.agents.verification_nodes import (
    run_claim_extraction,
    run_conflict_detection,
    run_cross_verification,
)
from app.services.extractor import fetch_and_extract_source
from app.services.llm.provider import ProviderRuntimeConfig
from app.services.search.tavily import SearchProvider, TavilySearchProvider

NodeCallback = Callable[[str, str, dict[str, Any], int], Awaitable[None]]


class WorkflowPausedError(Exception):
    """Raised cleanly at node boundaries when a user requests pause or cancellation."""

    def __init__(self, target_status: str) -> None:
        super().__init__(f"Workflow stopped with status: {target_status}")
        self.target_status = target_status


def route_after_planner(state: ResearchGraphState) -> str:
    """Route to human approval stop or straight to query generation."""
    if state.get("require_plan_approval") and not state.get("plan_approved", False):
        return "await_approval"
    return "query_generator"


def route_after_citation_validator(state: ResearchGraphState) -> str:
    """Retry synthesis when citation validation fails, up to 2 synthesis attempts."""
    validation = state.get("citation_validation") or {}
    attempts = int(state.get("synthesis_attempts", 1))
    if not validation.get("passed", False) and attempts < 2:
        return "research_synthesis"
    return "report_generator"


def build_research_graph(
    *,
    runtime: ProviderRuntimeConfig,
    search_provider: SearchProvider | None = None,
    checkpointer: Any = None,
    llm_override: Any = None,
    fetch_fn: Any = fetch_and_extract_source,
    on_node_start: NodeCallback | None = None,
    on_node_complete: NodeCallback | None = None,
    control_check: Callable[[], Awaitable[str | None]] | None = None,
):
    """Construct and compile the 12-node LangGraph research StateGraph."""
    active_search = search_provider or TavilySearchProvider(
        api_key=runtime.api_keys.get("tavily") or None
    )
    active_checkpointer = checkpointer or MemorySaver()

    def _wrap(node_name: str, agent_label: str, fn: Callable[[ResearchGraphState], Awaitable[dict]]):
        async def _runner(state: ResearchGraphState) -> dict:
            if control_check is not None:
                signal = await control_check()
                if signal in {"paused", "cancelled"}:
                    raise WorkflowPausedError(signal)

            if on_node_start is not None:
                await on_node_start(node_name, agent_label, dict(state), 0)

            started = time.perf_counter()
            result = await fn(state)
            duration_ms = int((time.perf_counter() - started) * 1000)

            if on_node_complete is not None:
                await on_node_complete(node_name, agent_label, result, duration_ms)
            return result

        return _runner

    graph = StateGraph(ResearchGraphState)

    graph.add_node(
        "research_planner",
        _wrap(
            "research_planner",
            "Research Planner",
            lambda s: run_research_planner(s, runtime=runtime, llm_override=llm_override),
        ),
    )
    graph.add_node(
        "query_generator",
        _wrap(
            "query_generator",
            "Query Generator",
            lambda s: run_query_generator(s, runtime=runtime, llm_override=llm_override),
        ),
    )
    graph.add_node(
        "web_search",
        _wrap(
            "web_search",
            "Web Search Agent",
            lambda s: run_web_search(s, search_provider=active_search),
        ),
    )
    graph.add_node(
        "source_extraction",
        _wrap(
            "source_extraction",
            "Source Extraction Agent",
            lambda s: run_source_extraction(s, fetch_fn=fetch_fn),
        ),
    )
    graph.add_node(
        "source_quality_evaluator",
        _wrap(
            "source_quality_evaluator",
            "Source Quality Evaluator",
            lambda s: run_source_quality_evaluator(s, runtime=runtime, llm_override=llm_override),
        ),
    )
    graph.add_node(
        "evidence_deduplication",
        _wrap(
            "evidence_deduplication",
            "Evidence Deduplication",
            lambda s: run_evidence_deduplication(s, runtime=runtime),
        ),
    )
    graph.add_node(
        "claim_extraction",
        _wrap(
            "claim_extraction",
            "Claim Extraction Agent",
            lambda s: run_claim_extraction(s, runtime=runtime, llm_override=llm_override),
        ),
    )
    graph.add_node(
        "cross_verification",
        _wrap(
            "cross_verification",
            "Cross-Verification Agent",
            lambda s: run_cross_verification(
                s, runtime=runtime, search_provider=active_search, llm_override=llm_override
            ),
        ),
    )
    graph.add_node(
        "conflict_detection",
        _wrap(
            "conflict_detection",
            "Conflict Detection Agent",
            lambda s: run_conflict_detection(s, runtime=runtime, llm_override=llm_override),
        ),
    )
    graph.add_node(
        "research_synthesis",
        _wrap(
            "research_synthesis",
            "Research Synthesis Agent",
            lambda s: run_research_synthesis(s, runtime=runtime, llm_override=llm_override),
        ),
    )
    graph.add_node(
        "citation_validator",
        _wrap(
            "citation_validator",
            "Citation Validator",
            lambda s: run_citation_validator(s, runtime=runtime, llm_override=llm_override),
        ),
    )
    graph.add_node(
        "report_generator",
        _wrap("report_generator", "Report Generator", run_report_generator),
    )

    graph.add_edge(START, "research_planner")
    graph.add_conditional_edges(
        "research_planner",
        route_after_planner,
        {
            "await_approval": END,
            "query_generator": "query_generator",
        },
    )
    graph.add_edge("query_generator", "web_search")
    graph.add_edge("web_search", "source_extraction")
    graph.add_edge("source_extraction", "source_quality_evaluator")
    graph.add_edge("source_quality_evaluator", "evidence_deduplication")
    graph.add_edge("evidence_deduplication", "claim_extraction")
    graph.add_edge("claim_extraction", "cross_verification")
    graph.add_edge("cross_verification", "conflict_detection")
    graph.add_edge("conflict_detection", "research_synthesis")
    graph.add_edge("research_synthesis", "citation_validator")
    graph.add_conditional_edges(
        "citation_validator",
        route_after_citation_validator,
        {
            "research_synthesis": "research_synthesis",
            "report_generator": "report_generator",
        },
    )
    graph.add_edge("report_generator", END)

    return graph.compile(checkpointer=active_checkpointer)

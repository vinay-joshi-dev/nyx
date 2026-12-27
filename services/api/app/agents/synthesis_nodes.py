"""Agent 9 (Research Synthesis), Agent 10 (Citation Validator), and Report Generator nodes."""

import re
from datetime import UTC, datetime

from app.agents.schemas import (
    CitationJudgmentOutput,
    ResearchGraphState,
    ResearchSynthesisOutput,
)
from app.services.llm.provider import (
    ProviderRuntimeConfig,
    TokenUsageRecord,
    invoke_structured,
)

_CITATION_PATTERN = re.compile(r"\[src:([a-zA-Z0-9_\-]+)\]")


def extract_cited_source_ids(text: str) -> list[str]:
    """Extract ordered unique [src:<id>] references from markdown prose."""
    return list(dict.fromkeys(_CITATION_PATTERN.findall(text or "")))


async def run_research_synthesis(
    state: ResearchGraphState,
    *,
    runtime: ProviderRuntimeConfig,
    llm_override=None,  # type: ignore[no-untyped-def]
) -> dict:
    """Synthesize an evidence-backed 10-part research report with inline traceable citations."""
    tracker = TokenUsageRecord()
    sources = [s for s in (state.get("sources") or []) if not s.get("is_duplicate")]
    claims = list(state.get("claims") or [])
    conflicts = list(state.get("conflicts") or [])
    plan = state.get("plan") or {}
    attempts = int(state.get("synthesis_attempts", 0)) + 1
    feedback = state.get("validation_feedback") or ""
    report_language = state.get("report_language", "en")

    language_instruction = (
        "Write the entire report (title, executive_summary, methodology, all analysis sections, limitations, conclusions) "
        "in clear, formal Hindi (Devanagari script), while keeping every `[src:<source_id>]` citation tag, URLs, and numeric figures exact."
        if report_language == "hi"
        else "Write the report in clear, authoritative English."
    )

    source_catalog = "\n".join(
        f"- {s['source_id']} | {s['title']} | {s['domain']} | {s['url']} | type={s.get('source_type')} | quality={s.get('quality_score')}"
        for s in sources
    )
    claims_catalog = "\n".join(
        f"- {c['claim_code']} [{c['verification_status']}, conf={c['confidence']}]: {c['claim_text']} | cited_sources={c['source_ids']} | snippets={c['evidence_snippets'][:1]}"
        for c in claims
    )
    conflicts_catalog = (
        "\n".join(
            f"- Conflict on '{cf['topic']}': A ({cf['source_ids_a']}): {cf['statement_a']} VS B ({cf['source_ids_b']}): {cf['statement_b']} | Reason: {cf['possible_reasons']}"
            for cf in conflicts
        )
        if conflicts
        else "No major contradictions detected across collected sources."
    )

    revision_note = (
        f"\nCRITICAL REVISION FEEDBACK FROM CITATION VALIDATOR:\n{feedback}\n"
        "Fix every flagged citation or remove unsupported claims.\n"
        if feedback
        else ""
    )

    system_prompt = (
        "You are Nyx Research Synthesis Agent, an institutional research analyst. "
        "Synthesize an objective, rigorous, evidence-backed report using ONLY the verified sources and claims provided. "
        "Every factual claim requiring external evidence MUST include inline citations formatted strictly as `[src:<source_id>]` "
        "using exact `source_id` values from the Source Catalog. "
        "Never fabricate source IDs, URLs, or quantitative chart series. Only include `charts` when actual numbers appear in the evidence. "
        f"{language_instruction}"
    )
    user_prompt = (
        f"Research Question: {state['question']}\n"
        f"Plan Title: {plan.get('title', state['question'])}\n"
        f"Objectives: {plan.get('objectives', [])}\n"
        f"{revision_note}\n"
        f"SOURCE CATALOG:\n{source_catalog}\n\n"
        f"VERIFIED CLAIMS:\n{claims_catalog}\n\n"
        f"DETECTED CONFLICTS:\n{conflicts_catalog}\n"
    )

    draft = await invoke_structured(
        stage="synthesis",
        schema=ResearchSynthesisOutput,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        runtime=runtime,
        tracker=tracker,
        llm_override=llm_override,
        temperature=0.15,
    )

    return {
        "report_draft": draft.model_dump(),
        "synthesis_attempts": attempts,
        "validation_feedback": None,
        "current_node": "research_synthesis",
        "tokens_input": state.get("tokens_input", 0) + tracker.tokens_input,
        "tokens_output": state.get("tokens_output", 0) + tracker.tokens_output,
        "estimated_cost_usd": state.get("estimated_cost_usd", 0.0) + tracker.estimated_cost_usd,
    }


async def run_citation_validator(
    state: ResearchGraphState,
    *,
    runtime: ProviderRuntimeConfig,
    llm_override=None,  # type: ignore[no-untyped-def]
) -> dict:
    """Validate that every cited source exists, has valid URL metadata, and supports the associated claim."""
    draft = state.get("report_draft") or {}
    sources = list(state.get("sources") or [])
    valid_sources = {s["source_id"]: s for s in sources if s.get("url")}

    markdown_blobs = [
        draft.get("executive_summary", ""),
        draft.get("key_findings_markdown", ""),
        draft.get("detailed_analysis_markdown", ""),
        draft.get("supporting_evidence_markdown", ""),
        draft.get("contradictory_evidence_markdown", ""),
        draft.get("important_statistics_markdown", ""),
        draft.get("conclusions", ""),
    ]
    all_text = "\n\n".join(markdown_blobs)
    cited_ids = extract_cited_source_ids(all_text)

    invalid_ids = [sid for sid in cited_ids if sid not in valid_sources]

    # Collect sentence-level context for each citation to verify entailment via LLM-as-judge
    sentences = re.split(r"(?<=[.!?])\s+", all_text)
    citation_contexts: list[tuple[str, str]] = []
    for sent in sentences:
        ids_in_sent = extract_cited_source_ids(sent)
        for sid in ids_in_sent:
            if sid in valid_sources and len(citation_contexts) < 12:
                citation_contexts.append((sid, sent.strip()[:400]))

    unsupported_judgments: list[dict] = []
    tracker = TokenUsageRecord()
    if citation_contexts:
        context_block = "\n".join(
            f"- Citation {sid} in sentence: \"{excerpt}\" | Source snippet: \"{valid_sources[sid]['raw_excerpt'][:450]}\""
            for sid, excerpt in citation_contexts
        )
        system_prompt = (
            "You are Nyx Citation Validator (LLM-as-judge). Check whether each cited source snippet "
            "reasonably supports the statement where it is cited. Flag fabricated, irrelevant, or unsupported citations."
        )
        user_prompt = f"Audit these citation pairings:\n{context_block}"
        judgment = await invoke_structured(
            stage="verification",
            schema=CitationJudgmentOutput,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            runtime=runtime,
            tracker=tracker,
            llm_override=llm_override,
        )
        for j in judgment.judgments:
            if not j.is_supported:
                unsupported_judgments.append(j.model_dump())

    missing_citations = bool(valid_sources) and len(cited_ids) == 0
    passed = (not invalid_ids) and (not missing_citations) and (len(unsupported_judgments) == 0)

    feedback_parts: list[str] = []
    if invalid_ids:
        feedback_parts.append(f"Removed/invalid non-existent source IDs referenced: {invalid_ids}")
    if missing_citations:
        feedback_parts.append("Report contains zero [src:<id>] citations despite available sources.")
    if unsupported_judgments:
        feedback_parts.append(
            "Unsupported citations detected: "
            + "; ".join(f"{u['citation_source_id']}: {u['reason']}" for u in unsupported_judgments)
        )

    validation_summary = {
        "passed": passed,
        "total_citations_checked": len(cited_ids),
        "invalid_source_ids": invalid_ids,
        "unsupported_citations": unsupported_judgments,
        "missing_citations": missing_citations,
        "checked_at": datetime.now(UTC).isoformat(),
    }

    return {
        "citation_validation": validation_summary,
        "validation_feedback": " | ".join(feedback_parts) if not passed else None,
        "current_node": "citation_validator",
        "tokens_input": state.get("tokens_input", 0) + tracker.tokens_input,
        "tokens_output": state.get("tokens_output", 0) + tracker.tokens_output,
        "estimated_cost_usd": state.get("estimated_cost_usd", 0.0) + tracker.estimated_cost_usd,
    }


async def run_report_generator(state: ResearchGraphState) -> dict:
    """Assemble final 10-section structured report payload and full Markdown document."""
    draft = state.get("report_draft") or {}
    sources = [s for s in (state.get("sources") or []) if not s.get("is_duplicate")]
    validation = state.get("citation_validation") or {}
    lang = state.get("report_language", "en")

    titles_map = (
        {
            "key_findings": "मुख्य निष्कर्ष",
            "detailed_analysis": "विस्तृत विश्लेषण",
            "supporting_evidence": "सहायक प्रमाण",
            "contradictory_evidence": "परस्पर विरोधी प्रमाण एवं मतभेद",
            "important_statistics": "महत्वपूर्ण आँकड़े",
            "sources_references": "स्रोत एवं संदर्भ",
            "exec": "कार्यकारी सारांश",
            "method": "शोध पद्धति",
            "limits": "सीमाएँ",
            "concl": "निष्कर्ष",
        }
        if lang == "hi"
        else {
            "key_findings": "Key Findings",
            "detailed_analysis": "Detailed Analysis",
            "supporting_evidence": "Supporting Evidence",
            "contradictory_evidence": "Contradictory Evidence & Conflicts",
            "important_statistics": "Important Statistics",
            "sources_references": "Sources and References",
            "exec": "Executive Summary",
            "method": "Research Methodology",
            "limits": "Limitations",
            "concl": "Conclusions",
        }
    )

    limitations = draft.get("limitations", "")
    if not validation.get("passed", True):
        limitations = (
            f"{limitations}\n\n**Citation Audit Notice:** Automated validation flagged items requiring manual verification: "
            f"invalid_ids={validation.get('invalid_source_ids', [])}, "
            f"unsupported_count={len(validation.get('unsupported_citations', []))}."
        ).strip()

    references_lines = [
        f"- **[{s['source_id']}]** [{s['title']}]({s['url']}) — *{s['domain']}* "
        f"(Type: {s.get('source_type', 'unknown')}, Quality: {s.get('quality_score', 0):.2f})"
        for s in sources
    ]
    references_md = "\n".join(references_lines) if references_lines else "No external sources were retained."

    sections = [
        {
            "section_key": "key_findings",
            "title": titles_map["key_findings"],
            "order_index": 1,
            "content_markdown": draft.get("key_findings_markdown", ""),
            "citations": [
                {"source_id": sid}
                for sid in extract_cited_source_ids(draft.get("key_findings_markdown", ""))
            ],
        },
        {
            "section_key": "detailed_analysis",
            "title": titles_map["detailed_analysis"],
            "order_index": 2,
            "content_markdown": draft.get("detailed_analysis_markdown", ""),
            "citations": [
                {"source_id": sid}
                for sid in extract_cited_source_ids(draft.get("detailed_analysis_markdown", ""))
            ],
        },
        {
            "section_key": "supporting_evidence",
            "title": titles_map["supporting_evidence"],
            "order_index": 3,
            "content_markdown": draft.get("supporting_evidence_markdown", ""),
            "citations": [
                {"source_id": sid}
                for sid in extract_cited_source_ids(draft.get("supporting_evidence_markdown", ""))
            ],
        },
        {
            "section_key": "contradictory_evidence",
            "title": titles_map["contradictory_evidence"],
            "order_index": 4,
            "content_markdown": draft.get("contradictory_evidence_markdown", ""),
            "citations": [
                {"source_id": sid}
                for sid in extract_cited_source_ids(draft.get("contradictory_evidence_markdown", ""))
            ],
        },
        {
            "section_key": "important_statistics",
            "title": titles_map["important_statistics"],
            "order_index": 5,
            "content_markdown": draft.get("important_statistics_markdown", ""),
            "citations": [
                {"source_id": sid}
                for sid in extract_cited_source_ids(draft.get("important_statistics_markdown", ""))
            ],
        },
        {
            "section_key": "sources_references",
            "title": titles_map["sources_references"],
            "order_index": 6,
            "content_markdown": references_md,
            "citations": [{"source_id": s["source_id"]} for s in sources],
        },
    ]

    title = draft.get("report_title") or state.get("question", "Nyx Research Report")[:280]
    md_parts = [
        f"# {title}",
        "",
        f"## {titles_map['exec']}",
        draft.get("executive_summary", ""),
        "",
        f"## {titles_map['method']}",
        draft.get("methodology", ""),
        "",
    ]
    for sec in sections:
        md_parts.extend([f"## {sec['title']}", sec["content_markdown"], ""])
    md_parts.extend(
        [
            f"## {titles_map['limits']}",
            limitations,
            "",
            f"## {titles_map['concl']}",
            draft.get("conclusions", ""),
        ]
    )

    final_report = {
        "title": title,
        "language": lang,
        "executive_summary": draft.get("executive_summary", ""),
        "methodology": draft.get("methodology", ""),
        "limitations": limitations,
        "conclusions": draft.get("conclusions", ""),
        "charts_data": draft.get("charts", []),
        "citation_validation_summary": validation,
        "sections": sections,
        "markdown_content": "\n".join(md_parts),
    }

    return {
        "final_report": final_report,
        "status": "completed",
        "current_node": "report_generator",
    }

"""Bilingual report translation service preserving exact [src:<id>] citations."""

import json
import uuid
from typing import Any

from app.agents.schemas import TranslatedReportOutput
from app.models.report import ResearchReport
from app.services.llm.provider import ProviderRuntimeConfig, invoke_structured


def get_localized_report_view(report: ResearchReport, requested_lang: str | None) -> dict[str, Any]:
    """Return report content in requested language when cached, else primary report language."""
    target = requested_lang if requested_lang in {"en", "hi"} else report.language
    if target != report.language:
        cached = (report.translated_versions or {}).get(target)
        if isinstance(cached, dict) and cached.get("title"):
            return {
                "active_language": target,
                "title": cached["title"],
                "executive_summary": cached["executive_summary"],
                "methodology": cached["methodology"],
                "limitations": cached["limitations"],
                "conclusions": cached["conclusions"],
                "markdown_content": cached.get("markdown_content", ""),
                "sections": cached.get("sections", []),
            }

    return {
        "active_language": report.language,
        "title": report.title,
        "executive_summary": report.executive_summary,
        "methodology": report.methodology,
        "limitations": report.limitations,
        "conclusions": report.conclusions,
        "markdown_content": report.markdown_content,
        "sections": [
            {
                "id": s.id,
                "section_key": s.section_key,
                "title": s.title,
                "order_index": s.order_index,
                "content_markdown": s.content_markdown,
                "citations": s.citations,
            }
            for s in sorted(report.sections, key=lambda sec: sec.order_index)
        ],
    }


async def translate_report_payload(
    report: ResearchReport,
    *,
    target_language: str,
    runtime: ProviderRuntimeConfig,
    llm_override: Any = None,
) -> dict[str, Any]:
    """Translate a ResearchReport into Hindi or English while keeping every [src:<id>] tag intact."""
    lang_label = "Hindi (Devanagari script)" if target_language == "hi" else "English"
    source_sections = [
        {
            "section_key": s.section_key,
            "title": s.title,
            "content_markdown": s.content_markdown,
        }
        for s in sorted(report.sections, key=lambda sec: sec.order_index)
    ]

    system_prompt = (
        f"You are a senior research translator. Translate the provided intelligence report into {lang_label}. "
        "CRITICAL RULES:\n"
        "1. Preserve every inline citation marker formatted as `[src:<id>]` verbatim—do not translate, alter, or remove any `[src:...]` token.\n"
        "2. Preserve all URLs, numbers, dates, and source_key values exactly.\n"
        "3. Use natural, formal analytical prose in the target language."
    )
    payload = {
        "title": report.title,
        "executive_summary": report.executive_summary,
        "methodology": report.methodology,
        "limitations": report.limitations,
        "conclusions": report.conclusions,
        "sections": source_sections,
    }
    user_prompt = f"Translate this report JSON to {lang_label}:\n{json.dumps(payload, ensure_ascii=False)}"

    translated = await invoke_structured(
        stage="synthesis",
        schema=TranslatedReportOutput,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        runtime=runtime,
        llm_override=llm_override,
        temperature=0.1,
    )

    sec_meta_by_key = {s.section_key: s for s in report.sections}
    localized_sections: list[dict[str, Any]] = []
    for idx, t_sec in enumerate(translated.sections, start=1):
        orig = sec_meta_by_key.get(t_sec.section_key)
        localized_sections.append(
            {
                "id": str(orig.id) if orig else str(uuid.uuid4()),
                "section_key": t_sec.section_key,
                "title": t_sec.title,
                "order_index": orig.order_index if orig else idx,
                "content_markdown": t_sec.content_markdown,
                "citations": orig.citations if orig else [],
            }
        )

    headings = (
        {
            "exec": "कार्यकारी सारांश",
            "method": "शोध पद्धति",
            "limits": "सीमाएँ",
            "concl": "निष्कर्ष",
        }
        if target_language == "hi"
        else {
            "exec": "Executive Summary",
            "method": "Research Methodology",
            "limits": "Limitations",
            "concl": "Conclusions",
        }
    )

    md_parts = [
        f"# {translated.title}",
        "",
        f"## {headings['exec']}",
        translated.executive_summary,
        "",
        f"## {headings['method']}",
        translated.methodology,
        "",
    ]
    for sec in localized_sections:
        md_parts.extend([f"## {sec['title']}", sec["content_markdown"], ""])
    md_parts.extend(
        [
            f"## {headings['limits']}",
            translated.limitations,
            "",
            f"## {headings['concl']}",
            translated.conclusions,
        ]
    )

    return {
        "title": translated.title,
        "executive_summary": translated.executive_summary,
        "methodology": translated.methodology,
        "limitations": translated.limitations,
        "conclusions": translated.conclusions,
        "sections": localized_sections,
        "markdown_content": "\n".join(md_parts),
    }

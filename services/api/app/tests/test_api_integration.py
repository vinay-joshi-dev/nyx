"""API integration tests covering auth, RBAC, research lifecycle, reports, exports, and settings."""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.evidence import ResearchSource
from app.models.report import ReportSection, ResearchReport


async def _register_user(client: AsyncClient, email: str, password: str = "StrongPass!123") -> dict:
    resp = await client.post(
        "/api/auth/register",
        json={"email": email, "full_name": "Analyst User", "password": password},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.mark.asyncio
async def test_auth_lifecycle_and_token_rotation(client: AsyncClient) -> None:
    reg = await _register_user(client, "alice@nyx.dev")
    access = reg["access_token"]
    refresh = reg["refresh_token"]

    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "alice@nyx.dev"

    # Refresh rotates token and revokes previous refresh token
    refreshed = await client.post("/api/auth/refresh", json={"refresh_token": refresh})
    assert refreshed.status_code == 200
    reused = await client.post("/api/auth/refresh", json={"refresh_token": refresh})
    assert reused.status_code == 401


@pytest.mark.asyncio
async def test_research_crud_and_authorization_isolation(client: AsyncClient) -> None:
    alice = await _register_user(client, "alice2@nyx.dev")
    bob = await _register_user(client, "bob@nyx.dev")

    create_resp = await client.post(
        "/api/research",
        headers={"Authorization": f"Bearer {alice['access_token']}"},
        json={
            "question": "Compare the AI development ecosystems of India, USA and China.",
            "depth": "standard",
            "max_sources": 10,
            "auto_start": False,
        },
    )
    assert create_resp.status_code == 201
    session_id = create_resp.json()["id"]
    assert create_resp.json()["status"] == "draft"

    # Bob cannot access or start Alice's research session
    bob_headers = {"Authorization": f"Bearer {bob['access_token']}"}
    assert (await client.get(f"/api/research/{session_id}", headers=bob_headers)).status_code == 404
    assert (await client.post(f"/api/research/{session_id}/start", headers=bob_headers)).status_code == 404

    # Alice starts, pauses, and cancels
    alice_headers = {"Authorization": f"Bearer {alice['access_token']}"}
    started = await client.post(f"/api/research/{session_id}/start", headers=alice_headers)
    assert started.status_code == 202
    assert started.json()["status"] == "queued"

    paused = await client.post(f"/api/research/{session_id}/pause", headers=alice_headers)
    assert paused.status_code == 200
    assert paused.json()["status"] == "paused"

    cancelled = await client.post(f"/api/research/{session_id}/cancel", headers=alice_headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"


@pytest.mark.asyncio
async def test_reports_sharing_exports_and_unauthorized_access(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    alice = await _register_user(client, "alice3@nyx.dev")
    bob = await _register_user(client, "bob3@nyx.dev")
    alice_headers = {"Authorization": f"Bearer {alice['access_token']}"}
    bob_headers = {"Authorization": f"Bearer {bob['access_token']}"}

    sess = await client.post(
        "/api/research",
        headers=alice_headers,
        json={"question": "What are the major developments in humanoid robotics?", "auto_start": False},
    )
    session_id = uuid.UUID(sess.json()["id"])
    alice_id = uuid.UUID(alice["user"]["id"])

    report = ResearchReport(
        session_id=session_id,
        user_id=alice_id,
        title="Humanoid Robotics 2026 Briefing",
        executive_summary="Actuator cost fell 32% across leading platforms.",
        methodology="Multi-source verification.",
        limitations="Limited factory throughput disclosures.",
        conclusions="Commercial pilots expand in logistics.",
        charts_data=[],
        citation_validation_summary={"passed": True, "total_citations_checked": 1},
    )
    db_session.add(report)
    await db_session.flush()
    report_id = report.id
    db_session.add(
        ReportSection(
            report_id=report_id,
            section_key="key_findings",
            title="Key Findings",
            order_index=1,
            content_markdown="Actuator costs declined significantly.",
            citations=[],
        )
    )
    db_session.add(
        ResearchSource(
            session_id=session_id,
            user_id=alice_id,
            url="https://robotics.example.org/brief",
            canonical_url="https://robotics.example.org/brief",
            domain="robotics.example.org",
            title="Robotics Hardware Brief",
            content_hash="abc123",
            raw_excerpt="Actuator cost fell 32%.",
            clean_text="Actuator cost fell 32%.",
            quality_score=0.88,
            quality_factors={"authority": 0.9},
            quality_limitations="Industry self-reported figures.",
        )
    )
    await db_session.commit()

    # Unauthorized user cannot read or export
    assert (await client.get(f"/api/reports/{report_id}", headers=bob_headers)).status_code == 404
    assert (await client.get(f"/api/reports/{report_id}/export?format=pdf", headers=bob_headers)).status_code == 404

    # Alice enables controlled sharing
    share_resp = await client.post(
        f"/api/reports/{report_id}/share", headers=alice_headers, json={"is_shared": True}
    )
    assert share_resp.status_code == 200
    token = share_resp.json()["share_token"]
    assert token

    # Anonymous viewer with valid share_token can read
    shared_view = await client.get(f"/api/reports/{report_id}?share_token={token}")
    assert shared_view.status_code == 200
    assert shared_view.json()["title"] == "Humanoid Robotics 2026 Briefing"

    # Markdown and PDF exports work
    md_resp = await client.get(f"/api/reports/{report_id}/export?format=markdown", headers=alice_headers)
    assert md_resp.status_code == 200
    assert "Humanoid Robotics 2026 Briefing" in md_resp.text

    pdf_resp = await client.get(f"/api/reports/{report_id}/export?format=pdf", headers=alice_headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-")


@pytest.mark.asyncio
async def test_settings_api_key_never_leaks_secret(client: AsyncClient) -> None:
    alice = await _register_user(client, "alice4@nyx.dev")
    headers = {"Authorization": f"Bearer {alice['access_token']}"}
    secret = "tvly-super-secret-key-9876"

    saved = await client.post(
        "/api/settings/api-keys",
        headers=headers,
        json={"provider": "tavily", "label": "prod", "api_key": secret},
    )
    assert saved.status_code == 201
    assert secret not in saved.text
    assert saved.json()["key_fingerprint"] == "••••9876"

    overview = await client.get("/api/settings", headers=headers)
    assert overview.status_code == 200
    assert secret not in overview.text
    assert overview.json()["api_keys"][0]["key_fingerprint"] == "••••9876"


@pytest.mark.asyncio
async def test_sse_events_sources_filter_dashboard_and_retry(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    alice = await _register_user(client, "alice5@nyx.dev")
    headers = {"Authorization": f"Bearer {alice['access_token']}"}
    alice_id = uuid.UUID(alice["user"]["id"])

    sess = await client.post(
        "/api/research",
        headers=headers,
        json={"question": "Investigate the economic impact of AI automation.", "auto_start": False},
    )
    assert sess.status_code == 201
    session_id = uuid.UUID(sess.json()["id"])

    # Mark session as failed and add a source + completed status event to test retry, sources, dashboard, SSE
    from sqlalchemy import select

    from app.models.research import ResearchSession

    row = await db_session.scalar(select(ResearchSession).where(ResearchSession.id == session_id))
    assert row is not None
    row.status = "failed"
    row.error_message = "Simulated worker restart interruption"
    db_session.add(
        ResearchSource(
            session_id=session_id,
            user_id=alice_id,
            url="https://imf.example.org/ai-labor-2026",
            canonical_url="https://imf.example.org/ai-labor-2026",
            domain="imf.example.org",
            title="IMF AI Labor Exposure Analysis",
            source_type="official",
            content_hash="imf123",
            raw_excerpt="40% of global employment is exposed to AI.",
            clean_text="40% of global employment is exposed to AI.",
            quality_score=0.91,
            quality_factors={"authority": 0.95},
            quality_limitations="Cross-country projection uncertainty.",
        )
    )
    await db_session.commit()

    # Sources filtering
    filtered = await client.get("/api/sources?domain=imf.example.org&min_quality=0.8", headers=headers)
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["domain"] == "imf.example.org"

    # Dashboard telemetry
    dash = await client.get("/api/dashboard", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["total_sources_collected"] == 1
    assert len(dash.json()["recent_sessions"]) == 1

    # Retry failed session
    retried = await client.post(f"/api/research/{session_id}/retry", headers=headers)
    assert retried.status_code == 202
    assert retried.json()["status"] == "queued"

    # Mark completed so SSE replay closes cleanly after historical frames
    row2 = await db_session.scalar(select(ResearchSession).where(ResearchSession.id == session_id))
    assert row2 is not None
    row2.status = "completed"
    await db_session.commit()

    sse = await client.get(f"/api/research/{session_id}/events", headers=headers)
    assert sse.status_code == 200
    assert "event: session_status" in sse.text


@pytest.mark.asyncio
async def test_bilingual_hindi_report_translation_and_exports(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    alice = await _register_user(client, "bilingual@nyx.dev")
    headers = {"Authorization": f"Bearer {alice['access_token']}"}
    alice_id = uuid.UUID(alice["user"]["id"])

    sess = await client.post(
        "/api/research",
        headers=headers,
        json={
            "question": "Analyze the electric vehicle market in India.",
            "report_language": "en",
            "auto_start": False,
        },
    )
    assert sess.status_code == 201
    assert sess.json()["report_language"] == "en"
    session_id = uuid.UUID(sess.json()["id"])

    src_id = uuid.uuid4()
    db_session.add(
        ResearchSource(
            id=src_id,
            session_id=session_id,
            user_id=alice_id,
            url="https://ev.example.in/report",
            canonical_url="https://ev.example.in/report",
            domain="ev.example.in",
            title="India EV Briefing",
            content_hash="ev123",
            raw_excerpt="EV sales increased 25%.",
            clean_text="EV sales increased 25%.",
            quality_score=0.9,
            quality_factors={"authority": 0.9},
            quality_limitations="Provisional figures.",
        )
    )
    report = ResearchReport(
        session_id=session_id,
        user_id=alice_id,
        title="India EV Market Report",
        language="en",
        executive_summary=f"EV sales increased 25% [src:{src_id}].",
        methodology="Multi-query synthesis.",
        limitations="Regional lag.",
        conclusions=f"Strong growth continues [src:{src_id}].",
        charts_data=[],
        citation_validation_summary={"passed": True, "total_citations_checked": 1},
    )
    db_session.add(report)
    await db_session.flush()
    report_id = report.id
    db_session.add(
        ReportSection(
            report_id=report_id,
            section_key="key_findings",
            title="Key Findings",
            order_index=1,
            content_markdown=f"Two-wheeler adoption leads [src:{src_id}].",
            citations=[{"source_id": str(src_id)}],
        )
    )
    await db_session.commit()

    async def fake_translate(*args, **kwargs):
        return {
            "title": "भारत ईवी बाजार रिपोर्ट",
            "executive_summary": f"ईवी बिक्री में 25% की वृद्धि हुई [src:{src_id}].",
            "methodology": "बहु-स्रोत सत्यापन पद्धति।",
            "limitations": "क्षेत्रीय डेटा विलंब।",
            "conclusions": f"मजबूत विकास जारी है [src:{src_id}].",
            "sections": [
                {
                    "id": str(uuid.uuid4()),
                    "section_key": "key_findings",
                    "title": "मुख्य निष्कर्ष",
                    "order_index": 1,
                    "content_markdown": f"दोपहिया वाहन अपनाने में सबसे आगे हैं [src:{src_id}].",
                    "citations": [{"source_id": str(src_id)}],
                }
            ],
            "markdown_content": f"# भारत ईवी बाजार रिपोर्ट\n\nईवी बिक्री में 25% की वृद्धि हुई [src:{src_id}].",
        }

    monkeypatch.setattr("app.api.routes.reports.translate_report_payload", fake_translate)

    tr_resp = await client.post(
        f"/api/reports/{report_id}/translate",
        headers=headers,
        json={"target_language": "hi"},
    )
    assert tr_resp.status_code == 200
    body = tr_resp.json()
    assert body["active_language"] == "hi"
    assert body["title"] == "भारत ईवी बाजार रिपोर्ट"
    assert f"[src:{src_id}]" in body["executive_summary"]
    assert set(body["available_languages"]) == {"en", "hi"}

    hi_md = await client.get(f"/api/reports/{report_id}/export?format=markdown&lang=hi", headers=headers)
    assert hi_md.status_code == 200
    assert "भारत ईवी बाजार रिपोर्ट" in hi_md.text

    hi_pdf = await client.get(f"/api/reports/{report_id}/export?format=pdf&lang=hi", headers=headers)
    assert hi_pdf.status_code == 200
    assert hi_pdf.content.startswith(b"%PDF-")

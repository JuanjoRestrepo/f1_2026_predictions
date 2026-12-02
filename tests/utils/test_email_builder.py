"""Unit tests for email_builder and chart_exporter utilities.

Tests focus on pure logic (subject generation, template rendering,
base64 encoding) without hitting SMTP, disk IO for charts, or real APIs.
"""

from __future__ import annotations

import base64
import tempfile
from pathlib import Path

import pytest

from f1_predictions.evaluation.post_race_verdict import RaceVerdict
from f1_predictions.utils.email_builder import (
    MAX_BULLET_CHARS,
    MAX_BULLETS_PER_SECTION,
    MAX_SECTIONS,
    build_email_html,
    build_plaintext,
    build_subject,
    parse_narrative,
)


@pytest.fixture()
def excellent_verdict() -> RaceVerdict:
    """Verdict with excellent status (MAE < 0.2s)."""
    return RaceVerdict(
        round=8,
        gp_name="Monaco Grand Prix",
        mae_lap_time_s=0.178,
        mape_pct=0.21,
        winner_correct=True,
        podium_accuracy_pct=100.0,
        top10_accuracy_pct=90.0,
        key_misses=[],
    )


@pytest.fixture()
def poor_verdict() -> RaceVerdict:
    """Verdict with needs_improvement status (MAE > 0.35s)."""
    return RaceVerdict(
        round=3,
        gp_name="Australian Grand Prix",
        mae_lap_time_s=0.512,
        mape_pct=0.65,
        winner_correct=False,
        podium_accuracy_pct=33.3,
        top10_accuracy_pct=50.0,
        key_misses=["VER", "HAM", "ALO"],
    )


class TestBuildSubject:
    """Tests for the email subject builder."""

    def test_excellent_subject_has_checkmark(
        self, excellent_verdict: RaceVerdict
    ) -> None:
        subject = build_subject(excellent_verdict)
        assert "✅" in subject
        assert "Monaco Grand Prix" in subject
        assert "Winner ✓" in subject

    def test_poor_subject_has_warning(self, poor_verdict: RaceVerdict) -> None:
        subject = build_subject(poor_verdict)
        assert "⚠️" in subject
        assert "Winner ✗" in subject

    def test_subject_contains_mae(self, excellent_verdict: RaceVerdict) -> None:
        subject = build_subject(excellent_verdict)
        assert "0.1780s" in subject

    def test_good_status_subject(self) -> None:
        v = RaceVerdict(5, "Spanish GP", 0.25, 0.3, True, 66.7, 80.0)
        subject = build_subject(v)
        assert "📊" in subject

    def test_preview_subject_omits_accuracy_claims(self) -> None:
        """Preview verdicts carry no measured accuracy — the subject must not
        advertise an MAE or a winner outcome."""
        v = RaceVerdict(
            1,
            "Bahrain Grand Prix",
            0.0,
            0.0,
            False,
            0.0,
            0.0,
            status="preview",
        )
        subject = build_subject(v)
        assert "🔮" in subject
        assert "MAE" not in subject
        assert "Winner" not in subject
        assert "Bahrain Grand Prix" in subject

    def test_unavailable_subject_uses_pending_emoji(self) -> None:
        v = RaceVerdict(
            1, "Bahrain Grand Prix", 0.0, 0.0, False, 0.0, 0.0, status="unavailable"
        )
        subject = build_subject(v)
        assert "⏳" in subject
        assert "MAE" not in subject

    def test_partial_subject_reports_winner_without_mae(self) -> None:
        """A positional-only verdict shows the winner but no lap-time MAE."""
        v = RaceVerdict(
            16,
            "Bahrain Grand Prix",
            float("nan"),
            float("nan"),
            True,
            33.3,
            60.0,
            status="partial",
        )
        subject = build_subject(v)
        assert "🟡" in subject
        assert "Winner ✓" in subject
        assert "MAE" not in subject
        assert "nan" not in subject.lower()


class TestParseNarrative:
    """The Markdown report must become an ordered, email-sized digest."""

    def test_splits_headings_and_bullets(self) -> None:
        markdown = (
            "### 1. Stint Dynamics\n"
            "* **Thermal degradation:** The C3 compound overheated after ten laps.\n"
            "* **Undercut:** The pit loss was 19.5 seconds.\n"
            "\n"
            "### 2. Aerodynamics\n"
            "* **Balance:** The platform stayed stable through the complex.\n"
        )
        digest = parse_narrative(markdown)
        assert [s.title for s in digest.sections] == [
            "Stint Dynamics",
            "Aerodynamics",
        ]
        assert digest.sections[0].bullets[0].startswith("Thermal degradation:")
        assert "**" not in digest.sections[0].bullets[0]

    def test_limits_sections_and_bullets(self) -> None:
        markdown = "\n".join(
            f"### Section {index}\n"
            f"* bullet {index}a\n"
            f"* bullet {index}b\n"
            f"* bullet {index}c"
            for index in range(1, 6)
        )
        digest = parse_narrative(markdown)
        assert len(digest.sections) == MAX_SECTIONS
        assert all(
            len(section.bullets) == MAX_BULLETS_PER_SECTION
            for section in digest.sections
        )

    def test_truncates_long_bullets(self) -> None:
        digest = parse_narrative("### Section\n* " + ("word " * 200))
        bullet = digest.sections[0].bullets[0]
        assert len(bullet) <= MAX_BULLET_CHARS + 1
        assert bullet.endswith("…")

    def test_plain_sentence_becomes_intro(self) -> None:
        digest = parse_narrative("Antonelli managed the tyres better than Russell.")
        assert digest.sections == []
        assert digest.intro == "Antonelli managed the tyres better than Russell."

    def test_empty_narrative(self) -> None:
        assert parse_narrative(None).sections == []
        assert parse_narrative("   ").intro is None

    def test_strips_markdown_links_and_code(self) -> None:
        digest = parse_narrative(
            "### Report\n* See [the dashboard](https://example.com) for `full` data."
        )
        assert digest.sections[0].bullets[0] == "See the dashboard for full data."


class TestBuildEmailHtml:
    """Tests for the Jinja2 HTML email renderer."""

    def test_renders_gp_name(self, excellent_verdict: RaceVerdict) -> None:
        """GP name must appear in the rendered HTML."""
        html = build_email_html(excellent_verdict)
        assert "Monaco Grand Prix" in html

    def test_renders_round_number(self, excellent_verdict: RaceVerdict) -> None:
        """Round number must appear in the rendered HTML."""
        html = build_email_html(excellent_verdict)
        assert "8" in html

    def test_renders_mae_value(self, excellent_verdict: RaceVerdict) -> None:
        """MAE value should be formatted and present."""
        html = build_email_html(excellent_verdict)
        assert "0.1780" in html

    def test_no_chart_section_when_path_is_none(
        self, excellent_verdict: RaceVerdict
    ) -> None:
        """Chart section should not appear when chart_path is None."""
        html = build_email_html(excellent_verdict, chart_path=None)
        assert "data:image/png;base64," not in html

    def test_renders_ai_narrative_when_provided(
        self, excellent_verdict: RaceVerdict
    ) -> None:
        """AI narrative should appear in the HTML when provided."""
        narrative = "Antonelli dominated sector 2 with superior tyre management."
        html = build_email_html(excellent_verdict, ai_narrative=narrative)
        assert narrative in html

    def test_markdown_markup_is_digested(self, excellent_verdict: RaceVerdict) -> None:
        """Raw Markdown must never leak into the HTML email as literal text."""
        narrative = (
            "### 1. Strategy\n"
            "* **Tyre management:** The medium stint was extended.\n"
            "* **Undercut:** The pit loss was 19.5 seconds.\n"
            "\n"
            "### 2. Aerodynamics\n"
            "* **Balance:** Stable through the high-speed complex.\n"
        )
        html = build_email_html(excellent_verdict, ai_narrative=narrative)
        assert "###" not in html
        assert "**" not in html
        assert "Strategy" in html
        assert "Tyre management:" in html
        assert "Aerodynamics" in html

    def test_preview_shows_predicted_podium_without_accuracy(self) -> None:
        """A preview email shows the predicted podium but no fake metrics."""
        v = RaceVerdict(
            23, "Abu Dhabi Grand Prix", 0.0, 0.0, False, 0.0, 0.0, status="preview"
        )
        html = build_email_html(v, predicted_podium=["ANT", "NOR", "LEC"])
        assert "🔮 PREVIEW" in html
        assert "ANT" in html
        assert "pending" in html
        assert "N/A" in html
        assert "0.0000s" not in html

    def test_no_ai_section_when_narrative_is_none(
        self, excellent_verdict: RaceVerdict
    ) -> None:
        """AI section should not appear when narrative is None."""
        html = build_email_html(excellent_verdict, ai_narrative=None)
        assert "AI RACE ANALYSIS" not in html

    def test_renders_key_misses_when_present(self, poor_verdict: RaceVerdict) -> None:
        """Key misses section should be visible when there are misses."""
        html = build_email_html(poor_verdict)
        assert "VER" in html

    def test_renders_podium_comparison_when_provided(
        self, excellent_verdict: RaceVerdict
    ) -> None:
        """Podium section should show predicted and actual finishers."""
        html = build_email_html(
            excellent_verdict,
            predicted_podium=["ANT", "NOR", "LEC"],
            actual_podium=["ANT", "LEC", "NOR"],
        )
        assert "ANT" in html
        assert "Predicted" in html
        assert "Actual" in html

    def test_renders_valid_html_structure(self, excellent_verdict: RaceVerdict) -> None:
        """Rendered output must be a valid HTML document."""
        html = build_email_html(excellent_verdict)
        assert html.strip().startswith("<!DOCTYPE html>")
        assert "</html>" in html

    def test_graceful_degradation_missing_chart_file(
        self, excellent_verdict: RaceVerdict
    ) -> None:
        """Should render without chart section when chart file does not exist."""
        nonexistent_path = Path("/nonexistent/chart.png")
        html = build_email_html(excellent_verdict, chart_path=nonexistent_path)
        # Should still render — just without the chart
        assert "Monaco Grand Prix" in html
        assert "data:image/png;base64," not in html

    def test_chart_embedded_when_file_exists(
        self, excellent_verdict: RaceVerdict
    ) -> None:
        """Should embed chart as base64 data URI when PNG file exists."""
        # Create a minimal valid PNG (1x1 pixel) for testing.
        # This is a valid PNG header + IHDR + IDAT + IEND.
        minimal_png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9Q"
            "DwADhgGAWjR9awAAAABJRU5ErkJggg=="
        )
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(minimal_png)
            tmp_path = Path(f.name)

        try:
            html = build_email_html(excellent_verdict, chart_path=tmp_path)
            assert "data:image/png;base64," in html
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_preview_status_renders_preview_badge(self) -> None:
        """A preview verdict renders the neutral PREVIEW badge, not REVIEW."""
        v = RaceVerdict(
            1, "Bahrain Grand Prix", 0.0, 0.0, False, 0.0, 0.0, status="preview"
        )
        html = build_email_html(v)
        assert "🔮 PREVIEW" in html
        assert "✗ REVIEW" not in html

    def test_unavailable_status_renders_pending_badge(self) -> None:
        v = RaceVerdict(
            1, "Bahrain Grand Prix", 0.0, 0.0, False, 0.0, 0.0, status="unavailable"
        )
        html = build_email_html(v)
        assert "⏳ PENDING" in html
        assert "✗ REVIEW" not in html

    def test_partial_status_renders_positional_badge_and_na_metrics(self) -> None:
        """NaN lap-time metrics must render as N/A, never the literal 'nan'."""
        v = RaceVerdict(
            16,
            "Bahrain Grand Prix",
            float("nan"),
            float("nan"),
            False,
            33.3,
            60.0,
            status="partial",
        )
        html = build_email_html(v)
        assert "🟡 POSITIONAL" in html
        assert "N/A" in html
        assert "nan" not in html.lower()


class TestBuildPlaintext:
    """Plain-text fallback must report only what was actually measured."""

    def test_measured_verdict_reports_real_metrics(self) -> None:
        v = RaceVerdict(8, "Monaco Grand Prix", 0.178, 0.21, True, 100.0, 90.0)
        body = build_plaintext(v)
        assert "MAE: 0.1780s" in body
        assert "Winner Prediction: CORRECT" in body
        assert "Podium Accuracy: 100.0%" in body

    def test_preview_verdict_omits_accuracy_and_winner(self) -> None:
        v = RaceVerdict(
            1, "Bahrain Grand Prix", 0.0, 0.0, False, 0.0, 0.0, status="preview"
        )
        body = build_plaintext(v)
        assert "preview only" in body
        assert "MAE" not in body
        assert "Winner Prediction" not in body

    def test_partial_verdict_shows_na_mae_and_real_winner(self) -> None:
        v = RaceVerdict(
            16,
            "Bahrain Grand Prix",
            float("nan"),
            float("nan"),
            True,
            33.3,
            60.0,
            status="partial",
        )
        body = build_plaintext(v)
        assert "MAE: N/A" in body
        assert "Winner Prediction: CORRECT" in body
        assert "nan" not in body.lower()

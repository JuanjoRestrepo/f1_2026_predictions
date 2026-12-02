"""Email body builder — orchestrates Jinja2 rendering + narrative digestion.

Coordinates between the template engine (Jinja2), the chart exporter
(Plotly/Kaleido), and the post-race verdict to produce a complete,
ready-to-send HTML email body.

Design decisions:
    - Jinja2 over Python f-strings: supports conditional blocks, loops, and
      filters cleanly. Email templates need rich logic (if winner_correct,
      for driver in podium, etc.) that f-strings cannot express safely.
    - Chart embedding via base64 data URI: renders inline in Gmail/Outlook/
      Apple Mail without external image hosting or CID attachments. The
      base64 string adds ~30KB overhead per chart, acceptable for weekly emails.
    - Graceful degradation: if chart_path is None or chart export fails,
      the email renders without the chart section (template uses {% if %}).
    - Narrative digestion: the Gemini report is authored as Markdown with
      headings, bold text, and long bullets. Pasting that Markdown into an
      HTML email produced a wall of literal ``###`` and ``**`` characters.
      ``parse_narrative`` converts it into ordered sections and short bullets
      so the email reads like an executive brief, not a text dump.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from f1_predictions.evaluation.post_race_verdict import RaceVerdict
from f1_predictions.utils.chart_exporter import chart_to_base64
from f1_predictions.utils.logging_setup import get_logger

logger = get_logger(__name__)

# Path to the templates directory relative to this module's package root.
_TEMPLATES_DIR: Path = Path(__file__).parent.parent / "templates"
_BRIEFING_TEMPLATE: str = "race_briefing.html.j2"

# Executive-brief limits. The full Markdown report remains available on the
# dashboard; the email carries only the decision-grade summary.
MAX_SECTIONS: int = 3
MAX_BULLETS_PER_SECTION: int = 2
MAX_BULLET_CHARS: int = 210
MAX_INTRO_CHARS: int = 480

_DASHBOARD_BASE_URL: str = "https://f1-2026-predictions-beta.vercel.app"

# Markdown helpers. Reports use ATX headings, bullet markers, bold emphasis,
# inline code, and links — none of which belong verbatim in an HTML email.
_MD_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_MD_HEADING = re.compile(r"^#{1,6}\s*")
_MD_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
_MD_NUMBER_PREFIX = re.compile(r"^\d+[.)]\s*")
_MD_WHITESPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class NarrativeSection:
    """One digestible section of the AI race narrative."""

    title: str
    bullets: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class NarrativeDigest:
    """Structured, email-sized view of the Markdown race report."""

    intro: str | None = None
    sections: list[NarrativeSection] = field(default_factory=list)


def _clean_inline(text: str) -> str:
    """Strip Markdown emphasis, code ticks, and links from a single line."""
    text = _MD_LINK.sub(r"\1", text)
    text = text.replace("**", "").replace("__", "")
    text = text.replace("*", "").replace("`", "")
    return _MD_WHITESPACE.sub(" ", text).strip()


def _clean_title(text: str) -> str:
    """Normalise a Markdown heading into a short section title."""
    cleaned = _clean_inline(_MD_HEADING.sub("", text))
    cleaned = _MD_NUMBER_PREFIX.sub("", cleaned)
    return cleaned.strip(" .:-")


def _truncate(text: str, limit: int) -> str:
    """Truncate at a sentence boundary where possible, never mid-word."""
    text = text.strip()
    if len(text) <= limit:
        return text
    window = text[:limit]
    sentence_end = window.rfind(". ")
    if sentence_end >= int(limit * 0.55):
        return window[: sentence_end + 1].strip()
    last_space = window.rfind(" ")
    if last_space > 0:
        window = window[:last_space]
    return window.rstrip(" ,;:-") + "…"


def parse_narrative(markdown: str | None) -> NarrativeDigest:
    """Convert the Markdown race report into an email-sized digest.

    Args:
        markdown: Raw Gemini narrative, or None when no report was produced.

    Returns:
        A ``NarrativeDigest`` with a short intro, at most ``MAX_SECTIONS``
        sections, and at most ``MAX_BULLETS_PER_SECTION`` bullets per section.
    """
    if markdown is None or not markdown.strip():
        return NarrativeDigest()

    intro_parts: list[str] = []
    sections: list[NarrativeSection] = []
    current_title: str | None = None
    current_bullets: list[str] = []
    current_paragraphs: list[str] = []

    def flush() -> None:
        nonlocal current_title, current_bullets, current_paragraphs
        if current_title is not None:
            bullets = current_bullets or current_paragraphs
            if bullets:
                sections.append(NarrativeSection(title=current_title, bullets=bullets))
        current_title = None
        current_bullets = []
        current_paragraphs = []

    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#"):
            flush()
            current_title = _clean_title(line) or "Race summary"
            continue
        if _MD_BULLET.match(line):
            bullet = _clean_inline(_MD_BULLET.sub("", line))
            if not bullet:
                continue
            if current_title is None:
                intro_parts.append(bullet)
            else:
                current_bullets.append(bullet)
            continue
        paragraph = _clean_inline(line)
        if not paragraph:
            continue
        if current_title is None:
            intro_parts.append(paragraph)
        else:
            current_paragraphs.append(paragraph)
    flush()

    intro = _MD_WHITESPACE.sub(" ", " ".join(intro_parts)).strip() or None
    if intro is not None:
        intro = _truncate(intro, MAX_INTRO_CHARS)

    limited_sections = [
        NarrativeSection(
            title=section.title,
            bullets=[
                _truncate(bullet, MAX_BULLET_CHARS)
                for bullet in section.bullets[:MAX_BULLETS_PER_SECTION]
            ],
        )
        for section in sections[:MAX_SECTIONS]
    ]

    return NarrativeDigest(
        intro=intro,
        sections=limited_sections,
    )


# Status presentation: badge text, badge colours, and the semantic tone used
# for the verdict headline. Keys match ``RaceVerdict.status``.
_STATUS_META: dict[str, tuple[str, str, str, str]] = {
    "excellent": ("✓ EXCELLENT", "#00C853", "#062b12", "positive"),
    "good": ("▲ GOOD", "#FFD600", "#2b2500", "positive"),
    "needs_improvement": ("✗ REVIEW", "#FF5252", "#2b0a0a", "negative"),
    "preview": ("🔮 PREVIEW", "#29B6F6", "#04222f", "neutral"),
    "unavailable": ("⏳ PENDING", "#FF9800", "#2b1a00", "neutral"),
    "partial": ("🟡 POSITIONAL", "#F9A825", "#2b2200", "neutral"),
}

_TONE_COLORS: dict[str, str] = {
    "positive": "#22c55e",
    "negative": "#ef4444",
    "neutral": "#38bdf8",
}


def _accuracy_band(mae: float) -> tuple[str, str]:
    """Return the (label, colour) band for a lap-time MAE."""
    if math.isnan(mae):
        return ("Pending", "#8a8aa3")
    if mae < 0.200:
        return ("Excellent", "#22c55e")
    if mae < 0.350:
        return ("Good", "#f59e0b")
    return ("Needs review", "#ef4444")


def _podium_rows(
    predicted_podium: list[str], actual_podium: list[str]
) -> list[dict[str, object]]:
    """Build the P1-P3 comparison rows used by the email table."""
    rows: list[dict[str, object]] = []
    for index, label in enumerate(("P1", "P2", "P3")):
        predicted = predicted_podium[index] if index < len(predicted_podium) else "—"
        actual = actual_podium[index] if index < len(actual_podium) else "—"
        hit = predicted != "—" and predicted == actual
        rows.append(
            {
                "position": label,
                "predicted": predicted,
                "actual": actual,
                "hit": hit,
                "result": "✓" if hit else "✗",
            }
        )
    return rows


def _build_view(
    verdict: RaceVerdict,
    predicted_podium: list[str],
    actual_podium: list[str],
) -> dict[str, object]:
    """Derive every display value the template needs, keeping it logic-free."""
    badge, badge_bg, badge_fg, tone = _STATUS_META.get(
        verdict.status, ("🏁 BRIEFING", "#374151", "#ffffff", "neutral")
    )
    has_accuracy = verdict.status not in _NON_ACCURACY_STATUSES
    has_mae = has_accuracy and not math.isnan(verdict.mae_lap_time_s)
    if has_accuracy:
        band_label, band_color = _accuracy_band(verdict.mae_lap_time_s)
    else:
        band_label, band_color = ("Pending", "#8a8aa3")

    podium_pct = max(0.0, min(100.0, verdict.podium_accuracy_pct))
    top10_pct = max(0.0, min(100.0, verdict.top10_accuracy_pct))
    podium_hits = round(podium_pct / 100.0 * 3)
    top10_hits = round(top10_pct / 100.0 * 10)

    winner_called = "called correctly" if verdict.winner_correct else "missed"
    if verdict.status == "preview":
        headline = (
            f"Prediction preview for Round {verdict.round} — accuracy is "
            "measured after the chequered flag."
        )
    elif verdict.status == "unavailable":
        headline = "Awaiting official results — no measured accuracy yet."
    elif verdict.status == "partial":
        headline = (
            f"Positional verdict: the winner was {winner_called}. "
            "Lap-time accuracy is pending."
        )
    else:
        headline = (
            f"Model verdict: {band_label.lower()}. Winner {winner_called}, "
            f"{podium_hits}/3 podium finishers matched."
        )

    return {
        "status_badge": badge,
        "status_bg": badge_bg,
        "status_fg": badge_fg,
        "headline": headline,
        "headline_color": _TONE_COLORS.get(tone, "#e8e8f0"),
        "has_accuracy": has_accuracy,
        "has_mae": has_mae,
        "has_actual": bool(actual_podium),
        "mae_display": (f"{verdict.mae_lap_time_s:.4f}s" if has_mae else "N/A"),
        "mape_display": (
            f"{verdict.mape_pct:.2f}%"
            if has_accuracy and not math.isnan(verdict.mape_pct)
            else "N/A"
        ),
        "band_label": band_label,
        "band_color": band_color,
        "podium_display": f"{podium_pct:.0f}%",
        "podium_bar_pct": f"{podium_pct:.1f}",
        "podium_hits": podium_hits,
        "top10_display": f"{top10_pct:.0f}%",
        "top10_bar_pct": f"{top10_pct:.1f}",
        "top10_hits": top10_hits,
        "winner_display": "✓" if verdict.winner_correct else "✗",
        "winner_color": (
            ("#22c55e" if verdict.winner_correct else "#ef4444")
            if has_accuracy
            else "#5f5f78"
        ),
        "podium_rows": _podium_rows(predicted_podium, actual_podium),
        "dashboard_url": f"{_DASHBOARD_BASE_URL}/race/{verdict.round}",
    }


def build_plaintext(verdict: RaceVerdict) -> str:
    """Render the plain-text email fallback body.

    Reports only what was actually measured. Preview/pending verdicts carry no
    accuracy, and a positional-only (``partial``) verdict carries no lap-time
    MAE — the plain-text body must never present those as real numbers
    (previously it printed "MAE: nans" and a fabricated winner line).

    Args:
        verdict: The race accuracy verdict.

    Returns:
        Multi-line plain-text body.
    """
    lines: list[str] = [
        f"F1 Race Briefing: {verdict.gp_name}",
        f"Status: {verdict.status.upper()}",
    ]

    if verdict.status in _NON_ACCURACY_STATUSES:
        lines.append("Prediction preview only - no measured accuracy is available yet.")
        return "\n".join(lines)

    if math.isnan(verdict.mae_lap_time_s):
        lines.append("MAE: N/A (lap-timing data unavailable)")
    else:
        lines.append(f"MAE: {verdict.mae_lap_time_s:.4f}s")
    if not math.isnan(verdict.mape_pct):
        lines.append(f"MAPE: {verdict.mape_pct:.2f}%")

    lines.append(
        f"Winner Prediction: {'CORRECT' if verdict.winner_correct else 'INCORRECT'}"
    )
    lines.append(f"Podium Accuracy: {verdict.podium_accuracy_pct:.1f}%")
    lines.append(f"Top-10 Accuracy: {verdict.top10_accuracy_pct:.1f}%")
    return "\n".join(lines)


def build_email_html(
    verdict: RaceVerdict,
    predicted_podium: list[str] | None = None,
    actual_podium: list[str] | None = None,
    ai_narrative: str | None = None,
    chart_path: Path | None = None,
) -> str:
    """Render the race briefing HTML email body.

    Loads the Jinja2 template, injects verdict data, encodes the chart,
    and returns the complete HTML string ready for SMTP delivery.

    Args:
        verdict: The computed race accuracy verdict (post-race).
        predicted_podium: List of predicted driver abbreviations [P1, P2, P3].
        actual_podium: List of actual driver abbreviations [P1, P2, P3].
        ai_narrative: Optional Gemini-generated race narrative text (Markdown).
        chart_path: Optional path to a pre-rendered lap position PNG chart.

    Returns:
        Rendered HTML string for the email body.
    """
    env = Environment(
        loader=FileSystemLoader(str(_TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "j2"]),
    )
    template = env.get_template(_BRIEFING_TEMPLATE)

    # Encode chart if path provided and file exists.
    chart_base64: str | None = None
    if chart_path is not None:
        try:
            chart_base64 = chart_to_base64(chart_path)
        except FileNotFoundError:
            logger.warning(
                "Chart file not found at %s — email will render without chart.",
                chart_path,
            )

    digest = parse_narrative(ai_narrative)
    view = _build_view(verdict, predicted_podium or [], actual_podium or [])

    html: str = template.render(
        verdict=verdict,
        view=view,
        narrative=digest,
        predicted_podium=predicted_podium or [],
        actual_podium=actual_podium or [],
        chart_base64=chart_base64,
    )
    logger.debug("Email HTML rendered (%d chars)", len(html))
    return html


# Statuses that carry no measured accuracy — the subject must not advertise an
# MAE or a winner outcome for these, since none was computed.
_NON_ACCURACY_STATUSES: frozenset[str] = frozenset({"preview", "unavailable"})

_STATUS_EMOJI: dict[str, str] = {
    "excellent": "✅",
    "good": "📊",
    "needs_improvement": "⚠️",
    "preview": "🔮",
    "unavailable": "⏳",
    "partial": "🟡",
}


def build_subject(verdict: RaceVerdict) -> str:
    """Construct the email subject line from the verdict.

    Args:
        verdict: The race accuracy verdict.

    Returns:
        Formatted subject string with status emoji. Measured-accuracy verdicts
        include the MAE and winner outcome; preview/pending verdicts include
        neither, because no accuracy was computed.
    """
    emoji = _STATUS_EMOJI.get(verdict.status, "🏁")
    if verdict.status in _NON_ACCURACY_STATUSES:
        return f"{emoji} F1 Briefing: {verdict.gp_name}"
    if verdict.status == "partial":
        # Positional accuracy only — no lap-time MAE was computable.
        return (
            f"{emoji} F1 Verdict: {verdict.gp_name} "
            f"| {'Winner ✓' if verdict.winner_correct else 'Winner ✗'} "
            f"(lap-time accuracy pending)"
        )
    return (
        f"{emoji} F1 Verdict: {verdict.gp_name} "
        f"| MAE {verdict.mae_lap_time_s:.4f}s "
        f"| {'Winner ✓' if verdict.winner_correct else 'Winner ✗'}"
    )

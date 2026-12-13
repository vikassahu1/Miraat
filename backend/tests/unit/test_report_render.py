import pytest

from app.api.helplines import load_helplines
from app.instruments.registry import load_instruments
from app.instruments.scoring import ScoreResult
from app.reports.render import parse_sections, render_report

INSTRUMENTS = load_instruments()

NEXT_STEPS = {
    ("phq9", "minimal"): "does not point to a particular action",
    ("phq9", "mild"): "over the next few weeks",
    ("phq9", "moderate"): "Share this screening result with a doctor",
    ("phq9", "moderately severe"): "see a doctor or mental health professional soon",
    ("phq9", "severe"): "as soon as you can",
    ("gad7", "minimal"): "does not point to a particular action",
    ("gad7", "mild"): "over the next few weeks",
    ("gad7", "moderate"): "Share this screening result with a doctor",
    ("gad7", "severe"): "see a doctor or mental health professional soon",
    ("pcl5", "below the commonly used cut-off"): "memories of a past event still trouble you",
    ("pcl5", "may warrant further assessment"): "works with stressful experiences",
    ("audit", "low risk"): "how much and how often you drink",
    ("audit", "increasing risk"): "Think about cutting down",
    ("audit", "higher risk"): "alcohol support service",
    ("audit", "possible dependence"): "alcohol specialist soon",
}

BANDS = [(instrument, band) for instrument in INSTRUMENTS.values() for band in instrument.bands]


def _scored(band, flags=()):
    return ScoreResult(total=band.min, band=band, safety_flags=list(flags))


def _sections(report):
    return {section.heading: section.body for section in parse_sections(report)}


def test_every_band_has_expected_next_steps():
    assert set(NEXT_STEPS) == {(instrument.id, band.label) for instrument, band in BANDS}


@pytest.mark.parametrize(("instrument", "band"), BANDS, ids=[f"{i.id}-{b.label}" for i, b in BANDS])
def test_each_band_gets_its_own_text(instrument, band):
    report = render_report(instrument, _scored(band))

    sections = _sections(report)
    assert list(sections) == [
        "Your score",
        "What this means",
        "Suggested next steps",
        "About this result",
    ]
    assert sections["Your score"] == (
        f"{instrument.name}: {band.min} out of {instrument.max_score} ({band.label})."
    )
    assert sections["What this means"].startswith(band.summary)
    assert len(sections["What this means"]) > len(band.summary)
    assert NEXT_STEPS[instrument.id, band.label] in sections["Suggested next steps"]
    assert "screening result" in sections["About this result"]
    assert instrument.source_url in sections["About this result"]
    assert "diagnos" not in report.lower()


def test_optional_sections_appear_when_given():
    instrument = INSTRUMENTS["phq9"]

    sections = _sections(
        render_report(
            instrument,
            _scored(instrument.bands[0], ["self_harm_thoughts"]),
            helplines=load_helplines(),
            reflection="You described <two> & more.",
        )
    )

    assert sections["What you shared"] == "You described <two> & more."
    assert "Tele-MANAS: 14416" in sections["If you need help now"]
    assert "Find A Helpline: https://findahelpline.com" in sections["If you need help now"]

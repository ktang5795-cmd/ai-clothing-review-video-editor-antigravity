"""Data contracts for the local AI-assisted video editing workflow.

This file intentionally defines transport-neutral structures before API and model
implementations are selected.
"""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class MediaInfo:
    duration_seconds: float
    width: int | None
    height: int | None
    frame_rate: float | None
    has_audio: bool
    audio_codec: str | None = None


@dataclass
class ReferenceStyleAnalysis:
    average_shot_length_seconds: float | None = None
    shot_change_frequency_per_minute: float | None = None
    speech_pause_ranges: list[tuple[float, float]] = field(default_factory=list)
    subtitle_style: dict = field(default_factory=dict)
    background_music: dict = field(default_factory=dict)
    sound_effects: list[dict] = field(default_factory=list)
    transitions: list[dict] = field(default_factory=list)
    highlight_rules: list[dict] = field(default_factory=list)


@dataclass
class EditDecision:
    source_id: str
    source_file: str
    start_time: float
    end_time: float
    reason: str
    confidence: float
    transition: dict | None = None
    subtitle: dict | None = None
    audio_action: dict | None = None
    garment_id: str | None = None
    # Used by plan audits to apply duration and coverage rules appropriate to the item.
    garment_kind: Literal["single_item", "outfit_set", "multi_color"] | None = None
    product_category: Literal["top", "trousers", "skirt", "dress", "outfit_set"] | None = None
    # A set must reserve useful explanation footage for both its upper and lower parts.
    product_component: Literal["upper", "lower", "both"] | None = None
    # Stable result being demonstrated, such as stand_collar, open_front or tucked.
    # Preparation and completed states must use different labels when both are kept.
    wearing_state: str | None = None
    take_id: str | None = None
    visual_role: str | None = None
    # Framing is explicit so the per-garment hook can be checked separately from details.
    shot_scale: Literal["full_body", "half_body", "detail", "mixed_continuous"] | None = None
    # Manually assigned narrative stage; a plan audit can check ordering, not visual truth.
    editorial_stage: Literal["intro", "appearance_material", "fit_function", "side_back", "beauty_ending"] | None = None
    # Explicitly documented case-specific order, never inferred from a role label.
    sequence_exception: Literal["mobility_after_side_back"] | None = None
    suggested_voiceover_cue: str | None = None
    timeline_section: Literal["title", "opening_overview", "baseline", "garment_body", "ending"] = "garment_body"
    display_order: int | None = None
    # 1.0 = source speed; >1.0 compresses an action without discarding its result.
    playback_rate: float = 1.0
    # Exact [file, start, end, speed] binds observations to this selection.
    review_evidence: dict | None = None
    # Source-observed semantics; the renderer cannot verify these labels visually.
    topic_id: str | None = None
    action_phase: Literal["operation", "result", "demonstration", "beauty"] | None = None
    start_state: str | None = None
    end_state: str | None = None
    # Optional source-pixel reframe. This cannot create missing source detail.
    crop: dict | None = None


@dataclass
class OpeningOverviewPlan:
    """Editable hook montage shown before the first full garment segment."""

    enabled: bool = True
    order_source: Literal["user", "model", "reference_style"] = "reference_style"
    garment_order: list[str] = field(default_factory=list)
    target_total_seconds: tuple[float, float] = (7.0, 10.0)
    notes: str | None = None


@dataclass
class EditDecisionList:
    task_id: str
    status: Literal["draft", "approved", "rendered"]
    decisions: list[EditDecision]
    opening_overview: OpeningOverviewPlan | None = None
    version: int = 1
    episode_scope: dict | None = None


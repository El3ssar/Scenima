"""Colours, fonts and section names of the deck: the one source of truth for slides, figures and clips."""

# ── text and lines ───────────────────────────────────────────────────────────
INK = "#14213D"        # titles, axes, "ground truth"
TEXT = "#2B2D42"       # body text
MUTED = "#8D99AE"      # secondary annotations, thresholds
CAPTION = "#5C677D"    # captions, citations, slide numbers
LIGHT = "#C9CED8"      # faint reference curves
GRID = "#E6E8EE"
BG = "#FFFFFF"         # slide background (movies must use exactly this)

# ── sections (one accent per talk section) ───────────────────────────────────
SEC = {"intro": "#1D4E89", "transient": "#2A9D8F", "sagitta": "#E9822E", "efh": "#8E3B8E", "hpo": "#D1495B",
       "outro": "#1D4E89"}
TAG = {"intro": "MOTIVATION", "transient": "1 · TRANSIENTS & TOPOLOGY",
       "sagitta": "2 · GEOMETRIC TIME DISCRETIZATION", "efh": "3 · FORECAST EVALUATION",
       "hpo": "4 · HYPERPARAMETER OPTIMIZATION", "outro": "CONCLUSIONS"}
FOOTER = {"intro": "Motivation", "transient": "Transients", "sagitta": "Sagitta", "efh": "EFH",
          "hpo": "Optimization", "outro": "Conclusions"}

# ── data roles ───────────────────────────────────────────────────────────────
FIG_CORE, FIG_DENDRITE, FIG_QUIESCENT = "#2E9E5B", "#2F6DB5", "#A0A7B4"   # node roles in figures and equations
CLIP_CORE, CLIP_DRIVEN, CLIP_QUIESCENT = SEC["transient"], "#3D6FB6", "#9A9FA6"   # node roles in the Manim clips
TRUTH, FORECAST, ERROR = INK, "#E9822E", "#D1495B"
SYSTEM = {"Lorenz": "#2F6DB5", "Rössler": "#E9822E", "Chen": "#2E9E5B", "Hénon": "#8E3B8E"}
CYCLE = ["#2F6DB5", "#E9822E", "#2E9E5B", "#D1495B", "#8E3B8E", "#2A9D8F", "#B8860B", "#5C6B7A"]
CMAP_HOT = "magma"     # curvature / sagitta intensity

# ── fonts ────────────────────────────────────────────────────────────────────
FONT = "Avenir Next"
KEYNOTE_FONT = {"regular": "AvenirNext-Regular", "medium": "AvenirNext-Medium", "demi": "AvenirNext-DemiBold",
                "bold": "AvenirNext-Bold", "italic": "AvenirNext-Italic", "mono": "Menlo-Regular"}

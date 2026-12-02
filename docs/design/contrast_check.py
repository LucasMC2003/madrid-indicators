"""WCAG 2.x contrast check for the DESIGN.md tokens.

Run from Engine/: uv run python docs/design/contrast_check.py
Keep the hex values in sync with DESIGN.md; the measured ratios are summarised in DESIGN.md §11.
"""

TOKENS = {
    "ink": "#0B1F2A",
    "fg": "#0B1F2A",
    "bg": "#F7F8F8",
    "card": "#FFFFFF",
    "muted": "#EDF0F1",
    "muted_fg": "#4A5862",
    "border": "#D5DCDF",
    "border_strong": "#6B7880",
    "primary": "#0E5A72",
    "primary_hover": "#0A4659",
    "primary_fg": "#FFFFFF",
    "primary_soft": "#E3EEF2",
    "ring": "#0E5A72",
    "danger": "#B42318",
    "danger_soft": "#FDECEA",
    "warning_fg": "#7A4D00",
    "warning_soft": "#FFF3D6",
    "success": "#1E6B3A",
    "land": "#F2F1EE",
    "water": "#C9D6DD",
    "park": "#E3E9DF",
    "road": "#FFFFFF",
    "hatch_line": "#6B7880",
    "hatch_bg": "#ECEEEF",
    "white": "#FFFFFF",
    "d_bg": "#0C161C",
    "d_card": "#13212A",
    "d_fg": "#E8EEF0",
    "d_muted_fg": "#A9B6BD",
    "d_primary": "#6CC0D9",
    "d_border_strong": "#7E8E97",
    "d_ring": "#6CC0D9",
}
CIVIDIS = ["#FEE838", "#BCAE6C", "#7D7C78", "#434E6C", "#00224E"]
VIRIDIS = ["#FDE725", "#7AD151", "#22A884", "#2A788E", "#414487", "#440154"]

TEXT_PAIRS = [
    ("fg", "bg"), ("fg", "card"), ("fg", "muted"),
    ("muted_fg", "bg"), ("muted_fg", "card"), ("muted_fg", "muted"),
    ("primary", "bg"), ("primary", "card"), ("primary_fg", "primary"), ("primary_fg", "primary_hover"),
    ("fg", "primary_soft"), ("primary", "primary_soft"), ("danger", "card"), ("danger", "danger_soft"),
    ("warning_fg", "warning_soft"), ("success", "card"), ("fg", "land"),
    ("d_fg", "d_bg"), ("d_fg", "d_card"), ("d_muted_fg", "d_bg"), ("d_muted_fg", "d_card"),
    ("d_primary", "d_bg"), ("d_primary", "d_card"),
]  # fmt: skip
UI_PAIRS = [
    ("border_strong", "card"), ("border_strong", "bg"), ("border_strong", "land"),
    ("ring", "card"), ("ring", "bg"), ("ring", "muted"), ("ring", "primary_soft"),
    ("primary", "card"), ("hatch_line", "hatch_bg"),
    ("d_border_strong", "d_card"), ("d_ring", "d_bg"), ("d_ring", "d_card"),
]  # fmt: skip
TEXT_MIN = 4.5
NON_TEXT_MIN = 3.0


def relative_luminance(hex_colour: str) -> float:
    """Return the WCAG relative luminance of a #RRGGBB colour."""
    digits = hex_colour.lstrip("#")
    channels = []
    for i in (0, 2, 4):
        c = int(digits[i : i + 2], 16) / 255
        channels.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(a: str, b: str) -> float:
    """Return the WCAG contrast ratio between two colours (token names or hex)."""
    hi, lo = sorted(
        (relative_luminance(TOKENS.get(a, a)), relative_luminance(TOKENS.get(b, b))), reverse=True
    )
    return (hi + 0.05) / (lo + 0.05)


def two_stroke_worst(fills: list[str]) -> float:
    """Worst case over fills of the better of the ink core and the white casing."""
    return min(max(contrast("ink", f), contrast("white", f)) for f in fills)


def build_rows() -> list[tuple[str, float, float]]:
    """Return (label, ratio, required) rows; required 0 means informative."""
    rows = [(f"text `{a}` on `{b}`", contrast(a, b), TEXT_MIN) for a, b in TEXT_PAIRS]
    rows += [(f"UI `{a}` vs `{b}`", contrast(a, b), NON_TEXT_MIN) for a, b in UI_PAIRS]
    map_fills = CIVIDIS + VIRIDIS + [TOKENS[k] for k in ("land", "water", "park", "hatch_bg")]
    worst = two_stroke_worst(map_fills)
    for label in ("boundaries (municipio, ZBS, sección)", "hover / selected outline", "hospital marker"):
        rows.append((f"{label}: ink core + white casing, worst fill", worst, NON_TEXT_MIN))
    rows.append(
        ("legend swatch outline `border_strong` vs card", contrast("border_strong", "card"), NON_TEXT_MIN)
    )
    for i, colour in enumerate(CIVIDIS, start=1):
        rows.append((f"cividis class {i} {colour} vs best stroke", two_stroke_worst([colour]), NON_TEXT_MIN))
    for i, colour in enumerate(VIRIDIS, start=1):
        rows.append((f"viridis band {i} {colour} vs best stroke", two_stroke_worst([colour]), NON_TEXT_MIN))
    for i in range(len(CIVIDIS) - 1):
        rows.append(
            (f"cividis step {i + 1}->{i + 2} (informative)", contrast(CIVIDIS[i], CIVIDIS[i + 1]), 0.0)
        )
    return rows


def main() -> int:
    """Print a Markdown table and return the number of failures."""
    print("| Pair | Ratio | Required | Result |\n|---|---:|---:|---|")
    failures = 0
    for label, ratio, required in build_rows():
        if not required:
            print(f"| {label} | {ratio:.2f}:1 | — | info |")
            continue
        passed = ratio >= required
        failures += not passed
        print(f"| {label} | {ratio:.2f}:1 | {required}:1 | {'pass' if passed else 'FAIL'} |")
    print(f"\nfailures: {failures}")
    return failures


if __name__ == "__main__":
    raise SystemExit(main())

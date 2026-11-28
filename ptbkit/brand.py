"""Generate radar-style logos from a small JSON brand description.

    from ptbkit.brand import Brand, write_brand
    write_brand(Brand("GEO", icon="geo", tagline=("Maps and", "coordinates.")), Path("brand/geo"))

or from the shell: `python -m ptbkit.brand brand/geo.json brand/geo`. Built-in icons are `kit`,
`geo`, `charts`, `viz`, `docs`, `bot`, `game` and `brand`; SVG output has no dependencies.
"""

from __future__ import annotations

import html
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

STROKE = "#bdefff"
FILL = "#0d3768"


@dataclass(frozen=True)
class Brand:
    """The few pieces that change between app logos."""

    name: str
    icon: str = "kit"
    tagline: tuple[str, ...] = ()
    tags: str = ""
    accent: str = "#2ec5ff"
    background: str = "#1b1029"

    @classmethod
    def from_json(cls, path: str | Path) -> Brand:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        tagline = data.get("tagline", ())
        if isinstance(tagline, str):
            tagline = (tagline,)
        return cls(
            name=data["name"],
            icon=data.get("icon", "kit"),
            tagline=tuple(tagline),
            tags=data.get("tags", ""),
            accent=data.get("accent", cls.accent),
            background=data.get("background", cls.background),
        )

    def as_json(self) -> str:
        data: dict[str, Any] = {"name": self.name, "icon": self.icon}
        if self.tagline:
            data["tagline"] = list(self.tagline)
        if self.tags:
            data["tags"] = self.tags
        if self.accent != Brand.accent:
            data["accent"] = self.accent
        return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _icon_geo() -> str:
    return (
        '<g fill="none" stroke="' + STROKE + '" stroke-width="5" filter="url(#glow)">'
        '<path d="M256 130Q202 130 202 186Q202 246 256 322Q310 246 310 186Q310 130 256 130Z" fill="' + FILL + '"/>'
        '<circle cx="256" cy="188" r="32" fill="' + FILL + '"/>'
        '<path d="M150 344Q256 296 362 344M186 366Q256 334 326 366"/>'
        "</g>"
    )


def _icon_charts() -> str:
    bars = "".join(
        f'<rect x="{x}" y="{y}" width="50" height="{420 - y}" rx="6" fill="{FILL}" stroke="{STROKE}" stroke-width="4"/>'
        for x, y in ((156, 288), (232, 220), (308, 150))
    )
    return (
        '<g filter="url(#glow)">'
        + bars
        + f'<path d="M170 268 L256 196 L332 126" fill="none" stroke="#2ec5ff" stroke-width="6" stroke-linecap="round"/>'
        + '<path d="M148 420H364" stroke="' + STROKE + '" stroke-width="5" stroke-linecap="round"/>'
        + "</g>"
    )


def _icon_viz() -> str:
    return (
        '<g fill="none" stroke="' + STROKE + '" stroke-width="5" filter="url(#glow)">'
        '<rect x="150" y="160" width="212" height="168" rx="12" fill="' + FILL + '"/>'
        '<circle cx="320" cy="210" r="16" fill="' + STROKE + '"/>'
        '<path d="M150 300 L214 230 L270 292 L310 254 L362 310"/>'
        '<circle cx="298" cy="292" r="62" fill="' + FILL + '" fill-opacity=".85"/>'
        '<path d="M344 338 L382 376"/>'
        "</g>"
    )


def _icon_kit() -> str:
    return (
        '<g fill="none" stroke="' + STROKE + '" stroke-width="5" filter="url(#glow)">'
        '<rect x="150" y="220" width="212" height="160" rx="14" fill="' + FILL + '"/>'
        '<path d="M150 260H362"/>'
        '<path d="M216 220V188Q216 174 230 174H282Q296 174 296 188V220"/>'
        '<rect x="238" y="250" width="36" height="22" rx="4"/>'
        "</g>"
    )


def _icon_docs() -> str:
    return (
        '<g fill="none" stroke="' + STROKE + '" stroke-width="5" filter="url(#glow)">'
        '<path d="M150 164Q206 146 256 178Q306 146 362 164V344Q306 326 256 358Q206 326 150 344Z" fill="' + FILL + '"/>'
        '<path d="M256 178V358M180 212Q214 204 236 216M276 216Q308 204 336 212"/>'
        "</g>"
    )


def _icon_bot() -> str:
    return (
        '<g fill="none" stroke="' + STROKE + '" stroke-width="5" filter="url(#glow)">'
        '<rect x="160" y="180" width="192" height="170" rx="34" fill="' + FILL + '"/>'
        '<path d="M256 180V140"/><circle cx="256" cy="130" r="9" fill="' + STROKE + '"/>'
        '<circle cx="216" cy="252" r="14" fill="' + STROKE + '"/><circle cx="296" cy="252" r="14" fill="' + STROKE + '"/>'
        '<path d="M214 308Q256 336 298 308"/>'
        "</g>"
    )


def _icon_game() -> str:
    return (
        '<g fill="none" stroke="' + STROKE + '" stroke-width="5" filter="url(#glow)">'
        '<path d="M188 196H324Q356 196 362 228L376 330Q382 366 346 376L304 340H208L166 376Q130 366 136 330L150 228Q156 196 188 196Z" fill="' + FILL + '"/>'
        '<path d="M180 258H232M206 232V284"/><circle cx="302" cy="248" r="12" fill="' + STROKE + '"/><circle cx="334" cy="284" r="12" fill="' + STROKE + '"/>'
        "</g>"
    )


def _icon_brand() -> str:
    return (
        '<g fill="none" stroke="' + STROKE + '" stroke-width="5" filter="url(#glow)">'
        '<circle cx="256" cy="256" r="96" fill="' + FILL + '"/>'
        '<circle cx="256" cy="256" r="52"/><circle cx="256" cy="256" r="12" fill="' + STROKE + '"/>'
        '<path d="M256 256 L348 164 A130 130 0 0 1 348 348 Z" fill="#2ec5ff" fill-opacity=".22" stroke="none"/>'
        "</g>"
    )


ICONS = {
    "kit": _icon_kit,
    "geo": _icon_geo,
    "charts": _icon_charts,
    "viz": _icon_viz,
    "docs": _icon_docs,
    "bot": _icon_bot,
    "game": _icon_game,
    "brand": _icon_brand,
}


def _defs() -> str:
    return (
        "<defs>"
        '<radialGradient id="screen" cx=".45" cy=".4" r=".7">'
        '<stop offset="0" stop-color="#1f6fae"/><stop offset=".55" stop-color="#0c3a6b"/>'
        '<stop offset="1" stop-color="#061a36"/></radialGradient>'
        '<linearGradient id="sweep" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#2ec5ff" stop-opacity="0"/>'
        '<stop offset="1" stop-color="#2ec5ff" stop-opacity=".35"/></linearGradient>'
        '<filter id="glow" x="-50%" y="-50%" width="200%" height="200%">'
        '<feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/>'
        '<feMergeNode in="SourceGraphic"/></feMerge></filter></defs>'
    )


def _radar(cx: int, cy: int, radius: int) -> str:
    parts = [f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="url(#screen)"/>']
    for step in (0.25, 0.5, 0.75):
        parts.append(
            f'<circle cx="{cx}" cy="{cy}" r="{radius * step:.1f}" fill="none" stroke="#5fd0ff" stroke-opacity=".28" stroke-width="2"/>'
        )
    for index in range(72):
        angle = index * 2 * math.pi / 72
        inner = radius * 0.94
        outer = radius if index % 6 == 0 else radius * 0.975
        x1, y1 = cx + math.cos(angle) * inner, cy + math.sin(angle) * inner
        x2, y2 = cx + math.cos(angle) * outer, cy + math.sin(angle) * outer
        parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#5fd0ff" stroke-opacity=".45" stroke-width="2"/>'
        )
    parts.append(
        f'<path d="M{cx} {cy} L{cx} {cy - radius} A{radius} {radius} 0 0 1 {cx + radius * 0.7:.1f} {cy - radius * 0.7:.1f} Z" fill="url(#sweep)"/>'
    )
    parts.append(
        f'<line x1="{cx - radius}" y1="{cy}" x2="{cx + radius}" y2="{cy}" stroke="#5fd0ff" stroke-opacity=".22" stroke-width="2"/>'
        f'<line x1="{cx}" y1="{cy - radius}" x2="{cx}" y2="{cy + radius}" stroke="#5fd0ff" stroke-opacity=".22" stroke-width="2"/>'
    )
    return "".join(parts)


def render_icon(brand: Brand) -> str:
    """A 512×512 square app icon with the radar and the brand's glyph."""
    draw = ICONS.get(brand.icon, _icon_kit)()
    label = html.escape(brand.name.upper())
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">'
        + _defs()
        + f'<rect width="512" height="512" fill="{brand.background}"/>'
        + _radar(256, 246, 232)
        + draw
        + f'<text x="256" y="466" text-anchor="middle" font-family="Noto Sans, sans-serif" font-weight="700" font-size="30" fill="#cfefff" letter-spacing="3">{label}</text>'
        + "</svg>\n"
    )


def render_social(brand: Brand) -> str:
    """A 1280×640 banner: radar on the left, name and tagline on the right."""
    draw = ICONS.get(brand.icon, _icon_kit)().replace('filter="url(#glow)"', 'filter="url(#glow)" transform="translate(-128 -48) scale(0.8)"')
    label = html.escape(brand.name.upper())
    lines = "".join(
        f'<text x="662" y="{400 + index * 46}" font-family="Noto Sans, sans-serif" font-size="36" fill="#cfefff">{html.escape(line)}</text>'
        for index, line in enumerate(brand.tagline)
    )
    tags = (
        f'<text x="662" y="512" font-family="Noto Sans, sans-serif" font-weight="700" font-size="22" fill="{brand.accent}" letter-spacing="1">{html.escape(brand.tags)}</text>'
        if brand.tags
        else ""
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 640" width="1280" height="640">'
        + _defs()
        + f'<rect width="1280" height="640" fill="{brand.background}"/>'
        + _radar(320, 320, 300)
        + draw
        + f'<text x="662" y="316" font-family="Noto Sans, sans-serif" font-weight="800" font-size="72" fill="#f2fbff" letter-spacing="2">{label}</text>'
        + lines
        + tags
        + "</svg>\n"
    )


def write_brand(brand: Brand, directory: str | Path, *, social: bool = True) -> list[Path]:
    """Write `brand.json`, `logo.svg` and optionally `social.svg`; returns the files written."""
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)
    written = [folder / "brand.json", folder / "logo.svg"]
    written[0].write_text(brand.as_json(), encoding="utf-8")
    written[1].write_text(render_icon(brand), encoding="utf-8")
    if social:
        written.append(folder / "social.svg")
        written[-1].write_text(render_social(brand), encoding="utf-8")
    return written


def main(argv: list[str] | None = None) -> int:
    import sys

    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        print("usage: python -m ptbkit.brand <brand.json> <output directory>")
        return 2
    for path in write_brand(Brand.from_json(args[0]), args[1]):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

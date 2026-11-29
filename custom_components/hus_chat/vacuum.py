"""'Støvsug køkkenet' - the robot vacuum sent to the rooms named, from the chat (typed or said).

Nothing set up for it in Hus-chat: Home Assistant already knows which robot cleans which room. A robot vacuum that
can clean areas (vacuum.clean_area) has its own rooms matched to Home Assistant's areas under its settings ("area
mapping"). So:

- the rooms are found in the sentence by their names in Home Assistant (and aliases), also "køkkenet" for Køkken
  and a small slip of the pen; a floor's name ("kælderen", "stueetagen") is every room on it, "hele huset" all
- each room goes to the robot that has it in its mapping - two floors, two robots
- a room no robot knows is said, with where to fix it (the robot's settings in Home Assistant)
"""

from __future__ import annotations

from difflib import SequenceMatcher
import re
from typing import Any

VACUUM_WORDS = re.compile(r"\b(støvsug\w*|stovsug\w*|vacuum\w*|hoover\w*|dammsug\w*|staubsaug\w*|aspir\w*|stofzuig\w*)", re.I)
ALL_WORDS = re.compile(r"\b(hele\s+huset|alle\s+rum(?:mene)?|alt|everywhere|everything|whole\s+house|all\s+rooms)\b", re.I)
WORD = re.compile(r"[\wæøåäöüé'&-]+", re.I)
CLEAN_AREA = 16384  # VacuumEntityFeature.CLEAN_AREA
# Danish/Norwegian/Swedish definite and plural endings: "køkkenet" -> "køkken", "kælderen" -> "kælder"
ENDINGS = ("erne", "ene", "et", "en", "ne", "s", "t", "n", "e")  # (badeværelse+t, stue+n)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\wæøåäöüé&' ]", " ", s.lower())).strip()


def _stems(w: str) -> set[str]:
    out = {w}
    for e in ENDINGS:
        if len(w) > len(e) + 2 and w.endswith(e):
            out.add(w[: -len(e)])
    return out


def _named(text: str, name: str) -> bool:
    """The name is in the text - whole words, a definite ending allowed ("stuen" for Stue), or one small slip."""
    t, n = _norm(text), _norm(name)
    if not n:
        return False
    if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", t):
        return True
    words, parts = t.split(), n.split()
    if len(parts) == 1:
        target = parts[0]
        for w in words:
            if target in _stems(w) or any(SequenceMatcher(None, s, target).ratio() >= 0.85 for s in _stems(w) if len(target) >= 4):
                return True
        return False
    # several words ("Holly & Lilly", "gang stueetagen"): each in the text, in any form
    return all(any(p in _stems(w) for w in words) for p in parts if p not in ("&", "og", "and"))


def wanted(text: str, areas: list[dict[str, Any]], floors: list[dict[str, Any]]) -> set[str] | None:
    """The areas a vacuum sentence names. None: not a vacuum sentence. areas: {id, names, floor}; floors: {id, names}."""
    if not VACUUM_WORDS.search(text or ""):
        return None
    if ALL_WORDS.search(text):
        return {a["id"] for a in areas}
    hit = {a["id"]: max((n for n in a["names"] if _named(text, n)), key=lambda n: len(_norm(n).split()), default=None) for a in areas}
    hit = {k: v for k, v in hit.items() if v}
    # "gangen i stueetagen": Gang stueetagen, not also Gang - a room whose name is all in a longer one named too goes
    out = {k for k, v in hit.items()
           if not any(k2 != k and set(_norm(v).split()) < set(_norm(v2).split()) for k2, v2 in hit.items())}
    if out:
        return out  # "badeværelset i kælderen" is that room, not the whole floor
    for f in floors:
        if any(_named(text, n) for n in f["names"]):
            out |= {a["id"] for a in areas if a.get("floor") == f["id"]}
    return out


def maybe(text: str, areas: list[dict[str, Any]]) -> list[str]:
    """Nothing named exactly, but rooms whose first word is in the text ("gangen" - Gang stueetagen, Gang kælder):
    the ones to ask about."""
    words = _norm(text).split()
    return [a["id"] for a in areas
            if any(_norm(n).split() and any(_norm(n).split()[0] in _stems(w) for w in words) for n in a["names"])]


def plan(want: set[str], robots: dict[str, set[str]]) -> tuple[dict[str, list[str]], list[str]]:
    """robot -> the wanted areas it knows (each area to one robot), and the areas no robot knows."""
    out: dict[str, list[str]] = {}
    for a in sorted(want):
        robot = next((r for r, known in sorted(robots.items()) if a in known), None)
        if robot:
            out.setdefault(robot, []).append(a)
    return out, sorted(a for a in want if not any(a in k for k in robots.values()))


def robots(hass: Any) -> dict[str, set[str]]:
    """Each robot vacuum that can clean areas -> the Home Assistant areas its own rooms are matched to."""
    from homeassistant.helpers import entity_registry as er

    reg = er.async_get(hass)
    out: dict[str, set[str]] = {}
    for st in hass.states.async_all("vacuum"):
        if not int(st.attributes.get("supported_features") or 0) & CLEAN_AREA:
            continue
        ent = reg.async_get(st.entity_id)
        mapping = ((ent.options if ent else {}) or {}).get("vacuum", {}).get("area_mapping") or {}
        if mapping:
            out[st.entity_id] = {a for a, segs in mapping.items() if segs}
    return out


def rooms(hass: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Home Assistant's areas and floors with every name they go by."""
    from homeassistant.helpers import area_registry as ar, floor_registry as fr

    areas = [{"id": a.id, "names": [a.name, *(a.aliases or [])], "floor": a.floor_id} for a in ar.async_get(hass).async_list_areas()]
    floors = [{"id": f.floor_id, "names": [f.name, *(f.aliases or [])]} for f in fr.async_get(hass).async_list_floors()]
    return areas, floors

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from hermes_constants import get_hermes_home

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from", "got",
    "has", "have", "how", "i", "if", "in", "into", "is", "it", "its", "just", "me",
    "my", "of", "on", "or", "our", "so", "that", "the", "their", "them", "there",
    "these", "this", "to", "up", "was", "we", "were", "what", "when", "where",
    "which", "who", "will", "with", "you", "your",
}


def crew_root() -> Path:
    return get_hermes_home() / "workspace" / "crew"


def _frames_dir() -> Path:
    return crew_root() / "frames"


def _daily_dir() -> Path:
    return crew_root() / "daily"


def _inbox_dir() -> Path:
    return crew_root() / "inbox"


def _state_dir() -> Path:
    return crew_root() / "state"


def _index_path() -> Path:
    return _state_dir() / "index.json"


def _state_path(name: str) -> Path:
    return _state_dir() / f"{name}.json"


def _now() -> datetime:
    return datetime.now().astimezone()


def _now_iso() -> str:
    return _now().isoformat()


def _slugify(text: str, *, max_len: int = 48) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:max_len].strip("-") or "note"


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _tokenize(text: str) -> list[str]:
    return [
        t for t in re.findall(r"[a-z0-9]{3,}", (text or "").lower())
        if t not in _STOPWORDS
    ]


def _extract_tags(text: str, *, limit: int = 5) -> list[str]:
    counts = Counter(_tokenize(text))
    return [word for word, _ in counts.most_common(limit)]


def _derive_title(text: str) -> str:
    lines = [line.strip(" -*•\t") for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return "Untitled brain dump"
    first = lines[0]
    if len(first) <= 80:
        return first
    clipped = first[:77].rsplit(" ", 1)[0].strip()
    return (clipped or first[:77]).rstrip(" ,.-") + "..."


def _summarize(text: str, *, max_len: int = 220) -> str:
    compact = _normalize_ws(text)
    if len(compact) <= max_len:
        return compact
    clipped = compact[: max_len - 3].rsplit(" ", 1)[0].strip()
    return (clipped or compact[: max_len - 3]) + "..."


def _extract_action_items(text: str) -> list[str]:
    actions: list[str] = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        lower = line.lower()
        if line.startswith(("- ", "* ", "• ")) and any(k in lower for k in ("todo", "follow", "send", "draft", "build", "fix", "check", "ship", "call")):
            actions.append(line.lstrip("-*• "))
        elif lower.startswith(("todo:", "next:", "action:")):
            actions.append(line.split(":", 1)[1].strip())
    return actions[:5]


def _default_registry_md() -> str:
    return """# Crew Registry

This is the Hermes-native crew workspace.

Core roles:
- Dispatcher — routes incoming requests to the right crew behavior
- Scribe — captures messy brain dumps into structured frames
- Seeker — searches the crew workspace and daily notes
- Connector — finds likely links between related frames
- Librarian — audits duplicates, stale notes, and tag hygiene
- Architect — owns taxonomy and workspace structure
- Sorter — triages incoming information

Primary commands:
- /crew
- /scribe
- /seek
- /connect
- /audit

Storage:
- frames/ contains captured notes
- daily/ contains daily rollups
- inbox/ is reserved for future intake flows
- state/ contains machine-readable indexes and crew state
"""


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def ensure_workspace() -> dict[str, Any]:
    root = crew_root()
    for path in (root, _frames_dir(), _daily_dir(), _inbox_dir(), _state_dir()):
        path.mkdir(parents=True, exist_ok=True)
    registry = root / "CREW.md"
    if not registry.exists():
        registry.write_text(_default_registry_md(), encoding="utf-8")
    if not _index_path().exists():
        _write_json(_index_path(), {"frames": []})
    for state_name in ("dispatcher", "scribe", "seeker", "connector", "librarian", "architect", "sorter"):
        state_file = _state_path(state_name)
        if not state_file.exists():
            _write_json(state_file, {"name": state_name, "created_at": _now_iso(), "last_run_at": None})
    return {
        "root": str(root),
        "frames_dir": str(_frames_dir()),
        "daily_dir": str(_daily_dir()),
        "state_dir": str(_state_dir()),
    }


def _load_index() -> dict[str, Any]:
    ensure_workspace()
    data = _read_json(_index_path(), {"frames": []})
    if not isinstance(data, dict):
        data = {"frames": []}
    frames = data.get("frames")
    if not isinstance(frames, list):
        data["frames"] = []
    return data


def _save_index(index: dict[str, Any]) -> None:
    _write_json(_index_path(), index)


def _touch_state(name: str, **extra: Any) -> None:
    ensure_workspace()
    state = _read_json(_state_path(name), {"name": name, "created_at": _now_iso()})
    if not isinstance(state, dict):
        state = {"name": name, "created_at": _now_iso()}
    state["last_run_at"] = _now_iso()
    state.update(extra)
    _write_json(_state_path(name), state)


def _append_daily_capture(entry: dict[str, Any]) -> None:
    day_path = _daily_dir() / f"{_now().strftime('%Y-%m-%d')}.md"
    if not day_path.exists():
        day_path.write_text(f"# {_now().strftime('%Y-%m-%d')}\n\n", encoding="utf-8")
    with day_path.open("a", encoding="utf-8") as f:
        f.write(f"- {entry['created_at']}: {entry['title']} [{', '.join(entry['tags'])}]\n")


def capture_brain_dump(text: str, *, source: str = "manual") -> dict[str, Any]:
    ensure_workspace()
    cleaned = (text or "").strip()
    if not cleaned:
        raise ValueError("Brain dump is empty. Give me something to capture.")
    title = _derive_title(cleaned)
    tags = _extract_tags(cleaned)
    summary = _summarize(cleaned)
    action_items = _extract_action_items(cleaned)
    created_at = _now_iso()
    frame_id = _now().strftime('%Y%m%d_%H%M%S') + "_" + _slugify(title, max_len=32)
    frame_path = _frames_dir() / f"{frame_id}.md"
    frame_body = [
        f"# {title}",
        "",
        f"- Frame ID: {frame_id}",
        f"- Created: {created_at}",
        f"- Source: {source}",
        f"- Tags: {', '.join(tags) if tags else 'untagged'}",
        "",
        "## Summary",
        summary or "(empty)",
        "",
        "## Action Items",
    ]
    if action_items:
        frame_body.extend([f"- {item}" for item in action_items])
    else:
        frame_body.append("- None extracted yet")
    frame_body.extend([
        "",
        "## Raw Dump",
        cleaned,
        "",
    ])
    frame_path.write_text("\n".join(frame_body), encoding="utf-8")

    entry = {
        "id": frame_id,
        "title": title,
        "summary": summary,
        "tags": tags,
        "source": source,
        "created_at": created_at,
        "path": str(frame_path),
    }
    index = _load_index()
    index["frames"].append(entry)
    _save_index(index)
    _append_daily_capture(entry)
    _touch_state("scribe", last_frame_id=frame_id, frame_count=len(index["frames"]))
    return entry


def _search_frame_entries(query: str, *, limit: int = 5) -> list[dict[str, Any]]:
    tokens = _tokenize(query)
    if not tokens:
        return []
    index = _load_index()
    scored: list[dict[str, Any]] = []
    for entry in index.get("frames", []):
        frame_text = Path(entry["path"]).read_text(encoding="utf-8") if Path(entry["path"]).exists() else ""
        haystack = " ".join([
            entry.get("title", ""),
            entry.get("summary", ""),
            " ".join(entry.get("tags", [])),
            frame_text,
        ]).lower()
        score = 0
        for token in tokens:
            if token in (entry.get("title", "").lower()):
                score += 5
            if token in " ".join(entry.get("tags", [])).lower():
                score += 4
            if token in entry.get("summary", "").lower():
                score += 3
            if token in haystack:
                score += 1
        if score > 0:
            scored.append({"score": score, **entry})
    scored.sort(key=lambda item: (-item["score"], item.get("created_at", "")), reverse=False)
    return scored[:limit]


def seek(query: str, *, limit: int = 5) -> dict[str, Any]:
    ensure_workspace()
    cleaned = (query or "").strip()
    if not cleaned:
        raise ValueError("Search query is empty.")
    matches = _search_frame_entries(cleaned, limit=limit)

    daily_hits: list[str] = []
    q_lower = cleaned.lower()
    for path in sorted(_daily_dir().glob("*.md"), reverse=True):
        text = path.read_text(encoding="utf-8")
        if q_lower in text.lower():
            daily_hits.append(path.name)
        if len(daily_hits) >= 3:
            break

    _touch_state("seeker", last_query=cleaned, results=len(matches))
    return {"query": cleaned, "matches": matches, "daily_hits": daily_hits}


def _similarity(anchor: dict[str, Any], candidate: dict[str, Any]) -> int:
    anchor_tags = set(anchor.get("tags", []))
    candidate_tags = set(candidate.get("tags", []))
    shared_tags = anchor_tags & candidate_tags
    anchor_tokens = set(_tokenize(anchor.get("title", "") + " " + anchor.get("summary", "")))
    candidate_tokens = set(_tokenize(candidate.get("title", "") + " " + candidate.get("summary", "")))
    shared_tokens = anchor_tokens & candidate_tokens
    return len(shared_tags) * 4 + len(shared_tokens)


def connect(query: str = "", *, limit: int = 5) -> dict[str, Any]:
    ensure_workspace()
    index = _load_index()
    frames = list(index.get("frames", []))
    if len(frames) < 2:
        return {"anchor": None, "connections": []}

    cleaned = (query or "").strip()
    if cleaned:
        seed_matches = _search_frame_entries(cleaned, limit=1)
        anchor = seed_matches[0] if seed_matches else frames[-1]
    else:
        anchor = frames[-1]

    scored = []
    for candidate in frames:
        if candidate["id"] == anchor["id"]:
            continue
        score = _similarity(anchor, candidate)
        if score > 0:
            scored.append({"score": score, **candidate})
    scored.sort(key=lambda item: (-item["score"], item.get("created_at", "")), reverse=False)
    connections = scored[:limit]
    _touch_state("connector", last_anchor_id=anchor["id"], results=len(connections))
    return {"anchor": anchor, "connections": connections}


def audit() -> dict[str, Any]:
    ensure_workspace()
    index = _load_index()
    frames = list(index.get("frames", []))
    now = _now()
    duplicate_titles: list[str] = []
    stale: list[str] = []
    untagged: list[str] = []

    title_counts = Counter(_normalize_ws(item.get("title", "")).lower() for item in frames if item.get("title"))
    duplicate_titles = [title for title, count in title_counts.items() if count > 1]

    for item in frames:
        if not item.get("tags"):
            untagged.append(item["id"])
        try:
            created = datetime.fromisoformat(item.get("created_at", ""))
            if now - created > timedelta(days=30):
                stale.append(item["id"])
        except Exception:
            pass

    audit_data = {
        "frame_count": len(frames),
        "duplicate_titles": duplicate_titles,
        "untagged_frames": untagged,
        "stale_frames": stale,
        "daily_files": len(list(_daily_dir().glob("*.md"))),
    }
    _touch_state("librarian", last_report=audit_data)
    return audit_data


def crew_status() -> dict[str, Any]:
    ensure_workspace()
    index = _load_index()
    states = {}
    for state_file in sorted(_state_dir().glob("*.json")):
        states[state_file.stem] = _read_json(state_file, {})
    return {
        "root": str(crew_root()),
        "frame_count": len(index.get("frames", [])),
        "latest_frame": index.get("frames", [])[-1] if index.get("frames") else None,
        "states": states,
    }


def route_request(text: str) -> tuple[str, dict[str, Any]]:
    ensure_workspace()
    cleaned = (text or "").strip()
    if not cleaned:
        return "status", crew_status()

    lowered = cleaned.lower()
    if lowered.startswith(("seek ", "search ", "find ", "lookup ")):
        query = cleaned.split(" ", 1)[1].strip() if " " in cleaned else ""
        _touch_state("dispatcher", last_route="seek")
        return "seek", seek(query)
    if lowered.startswith(("connect ", "link ", "relate ")):
        query = cleaned.split(" ", 1)[1].strip() if " " in cleaned else ""
        _touch_state("dispatcher", last_route="connect")
        return "connect", connect(query)
    if lowered.startswith("audit"):
        _touch_state("dispatcher", last_route="audit")
        return "audit", audit()

    _touch_state("dispatcher", last_route="scribe")
    return "scribe", capture_brain_dump(cleaned, source="crew-router")


def format_status(data: dict[str, Any]) -> str:
    latest = data.get("latest_frame")
    lines = [
        "🧠 Crew workspace ready",
        f"Frames: {data.get('frame_count', 0)}",
        f"Root: {data.get('root')}",
    ]
    if latest:
        lines.append(f"Latest: {latest['title']} ({latest['id']})")
    lines.append("Commands: /crew, /scribe, /seek, /connect, /audit")
    return "\n".join(lines)


def format_capture(entry: dict[str, Any]) -> str:
    tags = ", ".join(entry.get("tags", [])) or "untagged"
    return "\n".join([
        f"✍️ Captured: {entry['title']}",
        f"Tags: {tags}",
        f"Frame ID: {entry['id']}",
        f"Saved: {entry['path']}",
    ])


def format_seek(result: dict[str, Any]) -> str:
    lines = [f"🔎 Search: {result['query']}"]
    matches = result.get("matches", [])
    if not matches:
        lines.append("No matching crew frames yet.")
    else:
        for item in matches:
            tags = ", ".join(item.get("tags", [])) or "untagged"
            lines.append(f"- {item['title']} | tags: {tags} | id: {item['id']}")
    if result.get("daily_hits"):
        lines.append("Daily hits: " + ", ".join(result["daily_hits"]))
    return "\n".join(lines)


def format_connect(result: dict[str, Any]) -> str:
    anchor = result.get("anchor")
    if not anchor:
        return "🔗 Need at least two crew frames before I can find connections."
    lines = [f"🔗 Anchor: {anchor['title']}"]
    connections = result.get("connections", [])
    if not connections:
        lines.append("No strong connections yet.")
    else:
        for item in connections:
            tags = ", ".join(item.get("tags", [])) or "untagged"
            lines.append(f"- {item['title']} | shared tags: {tags} | score: {item['score']}")
    return "\n".join(lines)


def format_audit(result: dict[str, Any]) -> str:
    lines = [
        "🏥 Crew audit",
        f"Frames: {result['frame_count']}",
        f"Daily files: {result['daily_files']}",
        f"Duplicate titles: {len(result['duplicate_titles'])}",
        f"Untagged frames: {len(result['untagged_frames'])}",
        f"Stale frames: {len(result['stale_frames'])}",
    ]
    if result["duplicate_titles"]:
        lines.append("Dupes: " + ", ".join(result["duplicate_titles"][:5]))
    return "\n".join(lines)


def handle_crew_command(command_name: str, args: str) -> str:
    ensure_workspace()
    name = command_name.lower().strip().lstrip("/")
    cleaned = (args or "").strip()
    if name == "crew":
        route, data = route_request(cleaned)
        if route == "status":
            return format_status(data)
        if route == "scribe":
            return "Crew routed this to Scribe.\n" + format_capture(data)
        if route == "seek":
            return "Crew routed this to Seeker.\n" + format_seek(data)
        if route == "connect":
            return "Crew routed this to Connector.\n" + format_connect(data)
        if route == "audit":
            return "Crew routed this to Librarian.\n" + format_audit(data)
    elif name == "scribe":
        return format_capture(capture_brain_dump(cleaned, source="slash-command"))
    elif name == "seek":
        return format_seek(seek(cleaned))
    elif name == "connect":
        return format_connect(connect(cleaned))
    elif name == "audit":
        return format_audit(audit())
    raise ValueError(f"Unknown crew command: {command_name}")

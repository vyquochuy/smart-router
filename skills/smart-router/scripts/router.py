#!/usr/bin/env python3
"""
Smart Router CLI — Unified Registry, Skill Ranking, MCP Governance & Multi-Agent Adapter Sync.
Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Ensure UTF-8 output on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HOME = Path(os.environ.get("SMART_ROUTER_HOME", str(Path.home()))).expanduser()
AGENTS_ROOT = HOME / ".agents"
CORE_DIR = Path(os.environ.get("SMART_ROUTER_CORE_DIR", str(AGENTS_ROOT / "skills"))).expanduser()
LIBRARY_DIR = Path(os.environ.get("SMART_ROUTER_LIBRARY_DIR", str(AGENTS_ROOT / "skills-library"))).expanduser()
PLUGIN_ROOT = Path(os.environ.get("SMART_ROUTER_PLUGIN_ROOT", str(HOME / ".gemini" / "config" / "plugins"))).expanduser()
MCP_ROOT = Path(os.environ.get("SMART_ROUTER_MCP_ROOT", str(HOME / ".gemini" / "antigravity" / "mcp"))).expanduser()

ROUTER_DIR = Path(__file__).resolve().parent.parent
ADAPTERS_DIR = ROUTER_DIR / "adapters"
REGISTRY_PATH = ROUTER_DIR / "registry.json"


def expand_path(raw: str) -> Path:
    if raw.startswith("~/") or raw.startswith("~\\"):
        return HOME / raw[2:]
    if raw == "~":
        return HOME
    return Path(os.path.expandvars(raw)).expanduser()

STOPWORDS = {
    "a", "an", "the", "and", "or", "for", "to", "of", "in", "on", "at", "by",
    "with", "from", "is", "are", "be", "this", "that", "it", "as", "when",
    "use", "using", "used", "you", "your", "can", "should", "need", "needs",
    "want", "wants", "how", "what", "which", "not", "do", "does", "will",
    "any", "all", "into", "about", "before", "after", "only", "also", "more",
    "cho", "cua", "va", "la", "de", "khi", "khong", "co", "can", "mot", "cac",
    "me", "my", "mine", "we", "our", "us", "they", "them", "their", "he",
    "she", "his", "her", "its", "i", "im", "was", "were", "am", "these",
    "those", "there", "here", "please", "tell", "give", "get", "just", "now",
    "today", "who", "where", "why", "did", "have", "has", "had",
}

MIN_SCORE = 20.0

MCP_HINTS = {
    "context7_context7": {
        "keywords": {"docs", "documentation", "api reference", "library", "nextjs", "react", "prisma", "supabase", "sdk", "version", "framework"},
        "why": "Fetches up-to-date, version-specific official library documentation.",
        "avoid_when": "Standard language syntax or code/types already present in the local repo.",
    },
    "chrome-devtools": {
        "keywords": {"dom", "console", "network", "devtools", "lighthouse", "lcp", "css", "layout", "screenshot", "browser", "cookie", "memory leak", "a11y", "accessibility", "frontend debug"},
        "why": "Inspects live browser runtime state (DOM, console errors, network, perf traces).",
        "avoid_when": "Static code review, backend logic, or unit tests that run via CLI.",
    },
    "scientific-literature_citations_viewer_mcp": {
        "keywords": {"citation", "citations", "audit", "literature", "paper", "bibliography"},
        "why": "Interactive sidecar viewer for scientific citation audits.",
        "avoid_when": "General software engineering tasks.",
    },
    "scientific-literature_dataset_viewer": {
        "keywords": {"curated dataset", "scientific dataset", "paper extraction"},
        "why": "Interactive table viewer for curated scientific datasets.",
        "avoid_when": "Standard CSV/JSON inspection (use local Python/CLI).",
    },
    "structural-biology_structure_viewer_mcp": {
        "keywords": {"protein", "pdb", "alphafold", "mmcif", "3d structure", "molecule", "pymol"},
        "why": "Interactive 3D biomolecular structure sidecar viewer.",
        "avoid_when": "Non-structural-biology tasks.",
    },
}


AUDIT_INTENT = {"audit", "review", "reviewing", "check", "inspect", "analyze", "analysis", "quality"}
TEST_INTENT = {"test", "tests", "testing", "tdd", "unit", "e2e", "coverage", "verification", "verify"}
DEBUG_INTENT = {"fix", "fixing", "bug", "bugs", "error", "errors", "crash", "debug", "debugging", "broken", "fail", "failing", "troubleshoot", "troubleshooting", "recovery"}

VI_HINTS: list[tuple[str, str]] = [
    ("sửa lỗi", "fix bug debugging error crash"),
    ("lỗi", "bug error crash debug debugging"),
    ("sửa", "fix repair debug"),
    ("hỏng", "broken bug error fix"),
    ("kiểm thử", "test testing unit tdd"),
    ("unit test", "test testing tdd"),
    ("viết test", "test testing tdd verification"),
    ("xác minh", "verify verification validation test"),
    ("kiểm tra", "check verify review audit"),
    ("triển khai", "deploy deployment release ship"),
    ("phát hành", "release deploy ship"),
    ("thiết kế", "design ui ux interface"),
    ("giao diện", "ui frontend interface component layout"),
    ("giao dien", "ui frontend interface component layout"),
    ("trang web", "web ui frontend page"),
    ("thành phần", "component"),
    ("bố cục", "layout"),
    ("bảo mật", "security audit hardening auth"),
    ("an toàn", "security safe hardening"),
    ("lỗ hổng", "vulnerability security audit"),
    ("xác thực", "auth authentication login security"),
    ("đăng nhập", "login auth authentication"),
    ("hiệu năng", "performance optimize latency load"),
    ("tối ưu", "optimize performance"),
    ("chậm", "slow latency performance optimize"),
    ("đánh giá", "review audit"),
    ("duyệt", "review code quality"),
    ("dọn dẹp", "refactor simplify clean"),
    ("đơn giản hóa", "simplify refactor clarity"),
    ("cải tiến", "improve refactor"),
    ("đặc tả", "spec requirements prd"),
    ("yêu cầu", "requirements spec"),
    ("kế hoạch", "plan planning breakdown tasks"),
    ("chia nhỏ", "breakdown plan tasks"),
    ("cơ sở dữ liệu", "database sql query storage"),
    ("tài liệu", "docs documentation reference"),
    ("tính năng", "feature implement build"),
    ("xây dựng", "build implement"),
    ("kiểm tra cuối", "verification verify complete"),
    ("phân tích", "analyze audit review"),
]

SYNONYMS: dict[str, tuple[str, ...]] = {
    "fix": ("bug", "error", "debug", "debugging", "troubleshoot"),
    "fixing": ("fix", "bug", "error", "debug", "debugging"),
    "bug": ("fix", "error", "debug", "debugging", "crash"),
    "error": ("bug", "fix", "debug", "debugging", "crash"),
    "crash": ("bug", "error", "debug", "debugging"),
    "broken": ("bug", "error", "debug", "debugging", "fail"),
    "fail": ("bug", "error", "debug", "debugging", "failing"),
    "debug": ("bug", "error", "root", "cause", "recovery"),
    "test": ("testing", "unit", "tdd", "verification"),
    "tests": ("test", "testing", "tdd", "verification"),
    "testing": ("test", "unit", "tdd", "verification"),
    "review": ("quality", "pr", "pull", "request", "diff"),
    "deploy": ("deployment", "release", "ship"),
    "deployment": ("deploy", "release", "ship"),
    "release": ("deploy", "ship", "versioning"),
    "ui": ("frontend", "interface", "component", "layout", "responsive"),
    "ux": ("ui", "interface", "accessibility", "design"),
    "frontend": ("ui", "interface", "component", "layout", "responsive"),
    "design": ("ui", "interface", "design", "system"),
    "interface": ("api", "ui", "component", "boundary"),
    "api": ("interface", "endpoint", "rest", "graphql"),
    "endpoint": ("api", "rest", "graphql", "interface"),
    "security": ("auth", "authentication", "vulnerability", "owasp", "hardening"),
    "auth": ("authentication", "login", "security"),
    "login": ("auth", "authentication", "security"),
    "refactor": ("simplify", "simplification", "clarity"),
    "simplify": ("refactor", "simplification", "clarity"),
    "spec": ("requirements", "prd", "specification"),
    "requirements": ("spec", "prd", "feature"),
    "plan": ("planning", "breakdown", "tasks", "scope"),
    "planning": ("plan", "breakdown", "tasks", "scope"),
    "perf": ("performance", "optimize", "latency", "load"),
    "performance": ("optimize", "latency", "bottleneck", "vitals"),
    "slow": ("performance", "optimize", "latency"),
    "optimize": ("performance", "optimization", "latency"),
    "git": ("commit", "branch", "merge", "versioning"),
    "commit": ("git", "branch", "versioning"),
    "branch": ("git", "merge", "commit"),
    "verify": ("verification", "validation", "test"),
    "verification": ("verify", "validation", "test"),
    "docs": ("documentation", "reference"),
    "documentation": ("docs", "reference"),
    "database": ("query", "sql", "schema", "storage"),
    "cloudflare": ("worker", "workers", "pages", "durable"),
    "worker": ("workers", "cloudflare"),
    "audit": ("security", "review", "hardening"),
    "accessibility": ("a11y", "wcag", "ui"),
    "responsive": ("layout", "ui", "frontend"),
}

def normalize_text(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold()


def fold_ascii(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", normalize_text(text))
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def tokenize(text: str) -> list[str]:
    """Unicode-aware tokenizer (keeps Vietnamese accented letters)."""
    text = normalize_text(text)
    raw = re.findall(r"[^\W_]+(?:[-_][^\W_]+)*", text, flags=re.UNICODE)
    out: list[str] = []
    for tok in raw:
        parts = re.split(r"[-_]+", tok) if ("-" in tok or "_" in tok) else []
        candidates = [tok] + parts
        for part in candidates:
            if len(part) <= 1 or part in STOPWORDS:
                continue
            out.append(part)
    return out


def expand_query_terms(query: str) -> dict[str, float]:
    """Base query tokens (weight 1.0) plus bilingual intent/synonym expansions (lower weight)."""
    folded = fold_ascii(query)
    terms: dict[str, float] = {}

    def add(term: str, weight: float) -> None:
        for tok in tokenize(term):
            if weight > terms.get(tok, 0.0):
                terms[tok] = weight

    for tok in tokenize(query):
        add(tok, 1.0)

    # Vietnamese intent hints (match on folded query so diacritics are optional)
    for phrase, english in VI_HINTS:
        if fold_ascii(phrase) in folded:
            for en in english.split():
                add(en, 0.8)

    # English synonyms/intents keyed on any base token
    for base in list(terms.keys()):
        if terms[base] >= 1.0:
            for syn in SYNONYMS.get(base, ()):
                add(syn, 0.85)

    return terms


def match_quality(term: str, tokens: set[str], single_term: bool = False) -> float:
    """1.0 for exact token match, 0.6 for a conservative prefix match (deploy/deployment)."""
    if term in tokens:
        return 1.0
    for t in tokens:
        if len(t) >= 4 and t.startswith(term) and (len(t) - len(term)) <= 4 and (len(term) >= 5 or single_term):
            return 0.6
        if len(t) >= 5 and term.startswith(t) and (len(term) - len(t)) <= 4:
            return 0.6
    return 0.0


def parse_frontmatter(skill_md: Path) -> dict[str, Any]:
    """Lightweight YAML frontmatter parser (no PyYAML required)."""
    try:
        content = skill_md.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}

    m = re.match(r"^---\s*\r?\n(.*?)\r?\n---", content, re.DOTALL)
    if not m:
        return {}

    fm_text = m.group(1)
    data: dict[str, Any] = {}
    lines = fm_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        kv = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if not kv:
            i += 1
            continue
        key, val = kv.group(1).strip(), kv.group(2).strip()
        if val in ("|", ">", "|-", ">-"):
            block: list[str] = []
            i += 1
            while i < len(lines) and (lines[i].startswith("  ") or lines[i].strip() == ""):
                block.append(lines[i].strip())
                i += 1
            data[key] = " ".join(x for x in block if x).strip()
            continue
        if val == "":
            items: list[str] = []
            i += 1
            while i < len(lines) and re.match(r"^\s+-\s+", lines[i]):
                items.append(re.sub(r"^\s+-\s+", "", lines[i]).strip().strip("'\""))
                i += 1
            if items:
                data[key] = items
            continue
        data[key] = val.strip("'\"")
        i += 1
    return data


def scan_skill_dir(root: Path, tier: str, source_label: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    if not root.exists():
        return entries

    for child in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or child.name.startswith(".") or child.name.startswith("_"):
            continue
        skill_md = child / "SKILL.md"
        if not skill_md.exists():
            continue
        fm = parse_frontmatter(skill_md)
        name = str(fm.get("name") or child.name).strip()
        desc = str(fm.get("description") or "").strip()
        triggers = fm.get("triggers") if isinstance(fm.get("triggers"), list) else []
        entries.append({
            "id": f"{tier}:{name}" if tier == "plugin" else name,
            "name": name,
            "dir_name": child.name,
            "tier": tier,
            "source": source_label,
            "description": desc,
            "triggers": triggers,
            "path": skill_md.as_posix(),
            "token_cost_estimate": max(150, len(skill_md.read_text(encoding="utf-8", errors="replace")) // 4),
        })
    return entries


def scan_plugin_skills() -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    if not PLUGIN_ROOT.exists():
        return entries
    for plugin_dir in sorted(PLUGIN_ROOT.iterdir(), key=lambda p: p.name.lower()):
        skills_dir = plugin_dir / "skills"
        if not skills_dir.is_dir():
            continue
        entries.extend(scan_skill_dir(skills_dir, tier="plugin", source_label=f"plugin:{plugin_dir.name}"))
    return entries


def scan_mcps() -> list[dict[str, Any]]:
    mcps: list[dict[str, Any]] = []
    if not MCP_ROOT.exists():
        return mcps
    for mcp_dir in sorted(MCP_ROOT.iterdir(), key=lambda p: p.name.lower()):
        if not mcp_dir.is_dir():
            continue
        tool_files = [f.stem for f in mcp_dir.glob("*.json")]
        hint = MCP_HINTS.get(mcp_dir.name, {})
        tool_count = len(tool_files)
        cost_class = "high" if tool_count >= 15 else ("medium" if tool_count >= 5 else "low")
        mcps.append({
            "name": mcp_dir.name,
            "tool_count": tool_count,
            "cost_class": cost_class,
            "keywords": sorted(hint.get("keywords", [])),
            "why": hint.get("why", "External MCP server capability."),
            "avoid_when": hint.get("avoid_when", "Native file/CLI tools can solve the task directly."),
            "path": mcp_dir.as_posix(),
        })
    return mcps


def build_index() -> dict[str, Any]:
    core_skills = scan_skill_dir(CORE_DIR, tier="core", source_label="global-core")
    library_skills = scan_skill_dir(LIBRARY_DIR, tier="library", source_label="skills-library")
    plugin_skills = scan_plugin_skills()
    mcps = scan_mcps()

    registry = {
        "schema_version": "1.0.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "counts": {
            "core": len(core_skills),
            "library": len(library_skills),
            "plugin": len(plugin_skills),
            "mcp": len(mcps),
        },
        "skills": core_skills + library_skills + plugin_skills,
        "mcps": mcps,
    }
    REGISTRY_PATH.write_text(json.dumps(registry, indent=2, ensure_ascii=False), encoding="utf-8")
    return registry


def load_registry() -> dict[str, Any]:
    if not REGISTRY_PATH.exists():
        return build_index()
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def recommend_tool_tier(query: str, mcps: list[dict[str, Any]]) -> dict[str, Any]:
    q_lower = normalize_text(query)
    q_folded = fold_ascii(query)
    expanded = expand_query_terms(query)
    q_tokens = set(expanded.keys())

    matched_mcps: list[dict[str, Any]] = []
    for mcp in mcps:
        score = 0
        for kw in mcp.get("keywords", []):
            kw_norm = kw.lower()
            if kw_norm in q_lower or kw_norm in q_folded:
                score += 2
            elif kw_norm in q_tokens:
                score += 1
        if mcp["name"].lower() in q_lower:
            score += 4
        if score >= 2:
            matched_mcps.append({"score": score, **mcp})

    matched_mcps.sort(key=lambda x: (-x["score"], x["tool_count"]))

    if matched_mcps:
        top = matched_mcps[0]
        return {
            "recommended_tier": "TIER_3_MCP",
            "mcp": top["name"],
            "cost_class": top["cost_class"],
            "why": top["why"],
            "avoid_when": top["avoid_when"],
        }

    cli_signals = {"test", "testing", "tdd", "build", "run", "git", "commit", "deploy", "deployment", "release", "lint", "benchmark", "docker", "npm", "pnpm", "pytest", "wrangler"}
    if q_tokens & cli_signals:
        return {
            "recommended_tier": "TIER_2_CLI",
            "why": "Local shell/CLI execution is faster, deterministic, and avoids MCP schema overhead.",
            "avoid_when": "No execution is needed (use native read/edit).",
        }

    file_signals = {"file", "refactor", "simplify", "edit", "bug", "fix", "error", "crash", "debug", "debugging", "code", "component", "function", "api", "schema", "review", "audit", "security", "ui", "frontend"}
    if q_tokens & file_signals:
        return {
            "recommended_tier": "TIER_1_NATIVE",
            "why": "Built-in read/edit/search tools are cheapest and sufficient.",
            "avoid_when": "Skip MCPs unless live browser or external docs are strictly required.",
        }

    return {
        "recommended_tier": "TIER_0_REASONING",
        "why": "Direct reasoning uses zero tool overhead.",
        "avoid_when": "Upgrade to Tier 1–2 only if repo files or command output must be verified.",
    }


def route_query(query: str, top_k: int = 5, include_plugins: bool = False) -> dict[str, Any]:
    reg = load_registry()
    skills = [
        s for s in reg["skills"]
        if s["name"] != "smart-router" and (include_plugins or s["tier"] != "plugin")
    ]

    q_norm = normalize_text(query).strip()
    q_terms = expand_query_terms(query)
    single_term = len([t for t, w in q_terms.items() if w >= 1.0]) <= 1

    docs: list[tuple[dict[str, Any], set[str], set[str], list[str], set[str]]] = []
    doc_freq: dict[str, int] = {}
    desc_lengths: list[int] = []
    for s in skills:
        name_toks = set(tokenize(f"{s['name']} {s.get('dir_name', '')}"))
        triggers = [normalize_text(t) for t in s.get("triggers", []) if t]
        trigger_toks = set(tokenize(" ".join(triggers)))
        desc_toks = set(tokenize(s.get("description", "")))
        docs.append((s, name_toks, trigger_toks, triggers, desc_toks))
        desc_lengths.append(len(desc_toks))
        for t in name_toks | trigger_toks | desc_toks:
            doc_freq[t] = doc_freq.get(t, 0) + 1

    total_docs = max(1, len(skills))
    avg_desc_len = max(10.0, sum(desc_lengths) / max(1, len(desc_lengths)))

    def idf(term: str) -> float:
        df = doc_freq.get(term, 0)
        return math.log(1.0 + (total_docs - df + 0.5) / (df + 0.5))

    if not q_terms:
        return {
            "query": query,
            "decision": "NO_ROUTE",
            "confidence": 0.0,
            "primary": None,
            "supporting": [],
            "candidates": [],
            "next_steps": ["Proceed with native tools; no skill signal in the query."],
            "tool_routing": recommend_tool_tier(query, reg.get("mcps", [])),
        }

    scored: list[dict[str, Any]] = []
    for s, name_toks, trigger_toks, triggers, desc_toks in docs:
        score = 0.0
        reasons: list[str] = []

        if s["name"].lower() in q_norm or (s.get("dir_name") or "").lower() in q_norm:
            score += 8.0
            reasons.append("exact-name")

        for trig in triggers:
            if trig in q_norm:
                score += 5.0
                reasons.append(f"trigger:{trig}")

        # BM25-style length normalization: long descriptions do not win on incidental words
        len_factor = 1.0 / (1.0 + 0.45 * max(0.0, (len(desc_toks) / avg_desc_len) - 1.0))

        name_hits: list[str] = []
        desc_hits: list[str] = []
        for term, qw in q_terms.items():
            idf_val = idf(term)
            if idf_val <= 0.05:
                continue

            nq = match_quality(term, name_toks, single_term)
            if nq:
                score += qw * idf_val * 6.0 * nq
                name_hits.append(term)

            tq = match_quality(term, trigger_toks, single_term)
            if tq:
                score += qw * idf_val * 4.0 * tq
                reasons.append(f"trigger-token:{term}")

            dq = match_quality(term, desc_toks, single_term)
            if dq:
                score += qw * idf_val * 1.6 * dq * len_factor
                desc_hits.append(term)

        if name_hits:
            reasons.insert(0, f"name-tokens:{','.join(sorted(name_hits)[:6])}")
        if desc_hits:
            reasons.append(f"desc-hits:{','.join(sorted(desc_hits)[:6])}")

        name_lower = s["name"].lower()
        # Intent guard: audit/review skills only lead when the task is actually about auditing/reviewing
        if ("audit" in name_lower or "review" in name_lower) and not (set(q_terms) & AUDIT_INTENT):
            score *= 0.5
            reasons.append("action-mismatch:audit")
        # Same for testing skills when the task never mentions testing/verification
        if ("test" in name_lower or "tdd" in name_lower) and not (set(q_terms) & TEST_INTENT):
            score *= 0.6
            reasons.append("action-mismatch:test")
        # Prefer a debugging skill when the user reports a problem (fix/bug/error/crash)
        if any(k in name_lower for k in ("debug", "error", "troubleshoot", "recovery")) and (set(q_terms) & DEBUG_INTENT):
            score *= 1.35
            reasons.append("intent-boost:debug")

        if score > 0 and s["tier"] == "core":
            score += 0.5
            reasons.append("core-bonus")

        if score >= MIN_SCORE:
            scored.append({
                "name": s["name"],
                "tier": s["tier"],
                "source": s["source"],
                "score": round(score, 2),
                "reasons": reasons,
                "path": s["path"],
                "token_cost_estimate": s.get("token_cost_estimate", 0),
                "description": s["description"][:200],
            })

    scored.sort(key=lambda x: (-x["score"], 0 if x["tier"] == "core" else 1, x["name"]))
    candidates = scored[: max(top_k, 1)]
    primary = candidates[0] if candidates else None

    decision = "NO_ROUTE"
    confidence = 0.0
    if primary:
        confidence = round(min(1.0, primary["score"] / 60.0), 2)
        if len(candidates) == 1:
            decision = "DIRECT_ROUTE"
        else:
            gap = primary["score"] - candidates[1]["score"]
            min_gap = max(2.5, primary["score"] * 0.12)
            decision = "DIRECT_ROUTE" if gap >= min_gap else "AMBIGUOUS"

    supporting: list[dict[str, Any]] = []
    if primary and decision != "NO_ROUTE":
        floor = max(MIN_SCORE, primary["score"] * 0.45)
        supporting = [c for c in candidates[1:] if c["score"] >= floor][:2]

    next_steps: list[str] = []
    if primary and decision == "DIRECT_ROUTE":
        next_steps.append(f"Read primary SKILL.md and follow it: {primary['path']}")
        if supporting:
            next_steps.append(
                "Open supporting skill(s) too when the task spans their domain: "
                + "; ".join(f"{c['name']} -> {c['path']}" for c in supporting)
            )
        next_steps.append("If the task has several distinct parts, route each part separately: router.py route \"part A\" \"part B\"")
    elif primary and decision == "AMBIGUOUS":
        next_steps.append("Top candidates are close: compare their descriptions and pick the narrowest match, or ask one short clarifying question.")
    else:
        next_steps.append("Proceed with native tools; no specialized skill matched above threshold.")

    return {
        "query": query,
        "decision": decision,
        "confidence": confidence,
        "primary": primary,
        "supporting": supporting,
        "candidates": candidates,
        "next_steps": next_steps,
        "tool_routing": recommend_tool_tier(query, reg.get("mcps", [])),
    }


def is_reparse_point(path: Path) -> bool:
    try:
        st = os.lstat(path)
        return bool(getattr(st, "st_file_attributes", 0) & 0x0400) or path.is_symlink()
    except OSError:
        return False


def remove_link_safely(path: Path) -> None:
    """Remove a junction/symlink without touching its target contents."""
    if not path.exists() and not is_reparse_point(path):
        return
    if path.is_symlink():
        path.unlink()
    elif os.name == "nt" and is_reparse_point(path):
        os.rmdir(path)


def create_junction(link_path: Path, target_path: Path) -> None:
    if os.name == "nt":
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)],
            check=True,
            capture_output=True,
            text=True,
        )
    else:
        os.symlink(target_path, link_path, target_is_directory=True)


def sync_adapters() -> list[dict[str, Any]]:
    core_names = sorted(
        p.name for p in CORE_DIR.iterdir()
        if p.is_dir() and (p / "SKILL.md").exists()
    )
    results: list[dict[str, Any]] = []

    for cfg_file in sorted(ADAPTERS_DIR.glob("*.json")):
        cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
        agent = cfg["agent"]
        mode = cfg["mode"]
        target_dir = expand_path(cfg["target_dir"])
        preserve = set(cfg.get("preserve", []))
        target_dir.mkdir(parents=True, exist_ok=True)

        created = 0
        removed = 0
        skipped = 0

        if mode == "deduplicate_secondary":
            for child in list(target_dir.iterdir()):
                if child.name in preserve:
                    continue
                if child.name in core_names or (LIBRARY_DIR / child.name).exists():
                    if is_reparse_point(child):
                        remove_link_safely(child)
                        removed += 1
                    else:
                        shutil.rmtree(child)
                        removed += 1
        elif mode == "junction_sync":
            # 1. Remove stale links not in core_names
            for child in list(target_dir.iterdir()):
                if child.name in preserve:
                    continue
                if child.name not in core_names:
                    if is_reparse_point(child):
                        remove_link_safely(child)
                        removed += 1
                    else:
                        skipped += 1
            # 2. Ensure every core skill is linked
            for name in core_names:
                link_path = target_dir / name
                src_path = CORE_DIR / name
                if link_path.exists() or is_reparse_point(link_path):
                    continue
                create_junction(link_path, src_path)
                created += 1

        results.append({
            "agent": agent,
            "mode": mode,
            "target_dir": target_dir.as_posix(),
            "core_count": len(core_names),
            "created": created,
            "removed": removed,
            "skipped_real_dirs": skipped,
        })

    return results


def promote_skill(name: str) -> str:
    src = LIBRARY_DIR / name
    dst = CORE_DIR / name
    if dst.exists():
        return f"'{name}' is already in Daily Core."
    if not src.exists():
        raise SystemExit(f"Skill '{name}' not found in {LIBRARY_DIR}")
    shutil.move(str(src), str(dst))
    build_index()
    sync_adapters()
    return f"Promoted '{name}' to Daily Core, rebuilt registry, and synced all adapters."


def demote_skill(name: str) -> str:
    if name == "smart-router":
        raise SystemExit("Cannot demote 'smart-router' (core router skill).")
    src = CORE_DIR / name
    dst = LIBRARY_DIR / name
    if dst.exists():
        return f"'{name}' is already in Library."
    if not src.exists():
        raise SystemExit(f"Skill '{name}' not found in {CORE_DIR}")
    shutil.move(str(src), str(dst))
    build_index()
    sync_adapters()
    return f"Demoted '{name}' to Library, rebuilt registry, and synced all adapters."


def print_status() -> None:
    reg = load_registry()
    print("=== Smart Router Status ===")
    print(f"Registry: {REGISTRY_PATH.as_posix()}")
    print(f"Counts  : {json.dumps(reg['counts'])}")
    print("\nAdapters:")
    for cfg_file in sorted(ADAPTERS_DIR.glob("*.json")):
        cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
        tdir = expand_path(cfg["target_dir"])
        count = len([p for p in tdir.iterdir() if p.is_dir()]) if tdir.exists() else 0
        print(f"  - {cfg['agent']:12s} ({cfg['mode']:21s}) -> {tdir.as_posix()} [{count} dirs]")


def format_route_text(res: dict[str, Any]) -> str:
    lines = [f"QUERY: {res['query']}"]
    lines.append(f"DECISION: {res['decision']} (confidence {res.get('confidence', 0)})")
    primary = res.get("primary")
    if primary:
        lines.append(f"PRIMARY: {primary['name']} [{primary['tier']}] score={primary['score']}")
        lines.append(f"  {primary['path']}")
        if primary.get("description"):
            lines.append(f"  {primary['description']}")
    else:
        lines.append("PRIMARY: none")
    if res.get("supporting"):
        lines.append("SUPPORTING:")
        for c in res["supporting"]:
            lines.append(f"  - {c['name']} [{c['tier']}] score={c['score']} -> {c['path']}")
    tr = res.get("tool_routing") or {}
    if tr:
        lines.append(f"TOOL TIER: {tr.get('recommended_tier')} - {tr.get('why', '')}")
    for step in res.get("next_steps", []):
        lines.append(f"NEXT: {step}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Smart Router CLI for Skills, Plugins & MCPs")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("index", help="Rebuild registry.json")
    p_route = sub.add_parser("route", help="Rank skills and recommend tool/MCP tier")
    p_route.add_argument("query", nargs="+", help="Task description or intent (pass several for a multi-part task)")
    p_route.add_argument("--top", type=int, default=5, help="Number of candidates")
    p_route.add_argument("--include-plugins", action="store_true", help="Include plugin skills in ranking")
    p_route.add_argument("--format", choices=["json", "text"], default="json", help="Output format")

    p_prom = sub.add_parser("promote", help="Move a skill from Library to Daily Core and sync")
    p_prom.add_argument("name", help="Skill directory name")

    p_dem = sub.add_parser("demote", help="Move a skill from Daily Core to Library and sync")
    p_dem.add_argument("name", help="Skill directory name")

    sub.add_parser("sync", help="Sync Daily Core skills across Antigravity, Claude Code, Codex, and OpenCode")
    sub.add_parser("status", help="Show registry and adapter status")

    args = parser.parse_args()
    if args.cmd == "index":
        reg = build_index()
        print(json.dumps(reg["counts"], indent=2))
    elif args.cmd == "route":
        queries = args.query if isinstance(args.query, list) else [args.query]
        results = [route_query(q, top_k=args.top, include_plugins=args.include_plugins) for q in queries]
        if len(results) == 1:
            out: dict[str, Any] = results[0]
        else:
            seen: dict[str, dict[str, Any]] = {}
            for r in results:
                picked = ([r["primary"]] if r.get("primary") else []) + r.get("supporting", [])
                for c in picked:
                    seen.setdefault(c["name"], c)
            out = {
                "queries": queries,
                "plan": results,
                "unique_skills": sorted(seen.values(), key=lambda c: -c["score"]),
            }
        if args.format == "text":
            if len(results) == 1:
                print(format_route_text(results[0]))
            else:
                for r in results:
                    print(format_route_text(r))
                    print()
                print("UNIQUE SKILLS TO LOAD:")
                for c in out["unique_skills"]:
                    print(f"  - {c['name']} [{c['tier']}] -> {c['path']}")
        else:
            print(json.dumps(out, indent=2, ensure_ascii=False))
    elif args.cmd == "promote":
        print(promote_skill(args.name))
    elif args.cmd == "demote":
        print(demote_skill(args.name))
    elif args.cmd == "sync":
        print(json.dumps(sync_adapters(), indent=2))
    elif args.cmd == "status":
        print_status()


if __name__ == "__main__":
    main()

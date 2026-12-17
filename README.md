# Smart Router

> **The goal is not to give an AI coding agent as many tools as possible — it is to help it know _which_ skill or tool to use, _why_ it is needed, and _when NOT to use it_.**

**Smart Router** is a zero-dependency meta-skill, deterministic local ranking CLI, and multi-agent sync system for **Antigravity**, **Claude Code**, **OpenAI Codex**, and **OpenCode**.

It solves two common problems when scaling AI agent setups beyond a dozen skills and MCP servers:
1. **Context bloat & quota burn**: Loading 100+ global skills and heavy MCP tool schemas into every turn wastes tokens and degrades selection accuracy.
2. **Multi-agent drift**: Maintaining separate, duplicated skill folders across Antigravity, Claude Code, Codex, and OpenCode quickly gets out of sync.

---

## Architecture

### Two-Tier Skill Storage
- **Tier 1 — Daily Core (`~/.agents/skills`)**: Keep only ~10–20 high-signal everyday skills active globally.
- **Tier 2 — On-Demand Library (`~/.agents/skills-library`)**: Archive hundreds of specialized domain skills (Cloudflare, Supabase, Google Cloud, PixiJS, etc.) at **zero global token cost**, indexed in a local `registry.json` and loaded just-in-time.

### Cheapest-First Tool & MCP Ladder
Every `route` call recommends the lowest-cost tool tier that solves the task:
- **`TIER_0_REASONING`**: Direct answer, zero tool overhead.
- **`TIER_1_NATIVE`**: Built-in file read/edit/search tools.
- **`TIER_2_CLI`**: Local shell, test runners, linters, git, build scripts.
- **`TIER_3_MCP`**: External MCP servers (e.g., `chrome-devtools`, `context7`) *only* when local tools cannot do the job.

### Ranking Engine
- Unicode-aware tokenizer with built-in **English + Vietnamese** intent hints and synonym expansion.
- **BM25-style description length normalization** so verbose descriptions do not beat focused skills.
- **Intent guards** so `audit-*` / `review` / `test` skills only take `#1` when the prompt actually asks to audit, review, or test, while debugging skills lead on bug/error/crash queries.
- **Three decision states**: `NO_ROUTE`, `DIRECT_ROUTE`, and `AMBIGUOUS`.
- **Single-call multi-intent routing**: Pass multiple intents in one command to get a per-intent plan plus a deduplicated `unique_skills` list.

---

## Quick Start

### Option 1: Install with `npx skills`
```bash
npx skills add vyquochuy/smart-router
```

### Option 2: Manual Install
Clone the repository and copy `skills/smart-router` into `~/.agents/skills/smart-router`:
```bash
git clone https://github.com/vyquochuy/smart-router.git
mkdir -p ~/.agents/skills ~/.agents/skills-library
cp -r smart-router/skills/smart-router ~/.agents/skills/smart-router
```

### Build the Local Registry & Sync Agents
```bash
# 1. Index Core skills, Library skills, Plugin skills, and MCP schemas
python ~/.agents/skills/smart-router/scripts/router.py index

# 2. Sync Core skills across Antigravity, Claude Code, Codex, and OpenCode
python ~/.agents/skills/smart-router/scripts/router.py sync

# 3. Inspect current status
python ~/.agents/skills/smart-router/scripts/router.py status
```

---

## CLI Usage

```bash
# Route a single intent (compact text output saves tokens)
python ~/.agents/skills/smart-router/scripts/router.py route "deploy cloudflare worker with durable objects" --format text

# Route a multi-part task in one call (English or Vietnamese)
python ~/.agents/skills/smart-router/scripts/router.py route "fix login crash" "add unit tests" "review login UI" --format text

# Include plugin skills in ranking
python ~/.agents/skills/smart-router/scripts/router.py route "inspect console errors" --include-plugins --format text

# Promote a Library skill to Daily Core (auto-rebuilds index and syncs all agents)
python ~/.agents/skills/smart-router/scripts/router.py promote cloudflare

# Demote a Core skill back to Library (saves global quota)
python ~/.agents/skills/smart-router/scripts/router.py demote frontend-ui-engineering
```

### Example Output (`--format text`)
```text
QUERY: fix login crash
DECISION: DIRECT_ROUTE (confidence 0.86)
PRIMARY: debugging-and-error-recovery [core] score=51.4
  ~/.agents/skills/debugging-and-error-recovery/SKILL.md
  Guides systematic root-cause debugging...
TOOL TIER: TIER_1_NATIVE - Built-in read/edit/search tools are cheapest and sufficient.
NEXT: Read primary SKILL.md and follow it: ...
```

---

## Multi-Agent Adapters

Adapters live in `skills/smart-router/adapters/*.json` and use portable `~/` paths:

| Agent | Mode | Target Directory | Behavior |
|---|---|---|---|
| **Antigravity** | `deduplicate_secondary` | `~/.gemini/antigravity/skills` | Removes duplicates already present in `~/.agents/skills` or Library |
| **Claude Code** | `junction_sync` | `~/.claude/skills` | Syncs Core skills via directory junctions (Windows) or symlinks (macOS/Linux) |
| **Codex** | `junction_sync` | `~/.codex/skills` | Syncs Core skills while preserving `.system` |
| **OpenCode** | `junction_sync` | `~/.config/opencode/skills` | Syncs Core skills while leaving existing non-link directories untouched |

### Environment Overrides
You can override default locations for custom setups or testing:
- `SMART_ROUTER_HOME` (default: user home `~`)
- `SMART_ROUTER_CORE_DIR` (default: `$SMART_ROUTER_HOME/.agents/skills`)
- `SMART_ROUTER_LIBRARY_DIR` (default: `$SMART_ROUTER_HOME/.agents/skills-library`)
- `SMART_ROUTER_PLUGIN_ROOT` (default: `$SMART_ROUTER_HOME/.gemini/config/plugins`)
- `SMART_ROUTER_MCP_ROOT` (default: `$SMART_ROUTER_HOME/.gemini/antigravity/mcp`)

---

## Running Tests

Requires Python 3.10+ (zero external dependencies):
```bash
python -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)

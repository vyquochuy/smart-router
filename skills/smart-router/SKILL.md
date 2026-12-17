---
name: smart-router
description: Unified meta-skill for discovering, ranking, and routing skills, plugins, and MCP tools across Antigravity, Claude Code, Codex, and OpenCode. Use at the start of any non-trivial task to decide WHICH skill/tool to use, WHY it is needed, and WHEN NOT to use it — saving quota and preventing context bloat.
triggers:
  - /route
  - smart-router
  - which skill
  - which tool
  - find skill
  - optimize quota
  - sync skills
  - chọn skill
  - dùng skill gì
---

# Smart Router (Skills + Plugins + MCP Governance)

> **Core Principle:** The goal is **not** to give the agent as many tools as possible. The goal is to know **which** tool/skill to use, **why** it is needed, and **when NOT to use it**.

This meta-skill unifies three patterns:
1. **Discipline (`using-agent-skills`)**: Non-negotiable engineering behaviors and phase awareness.
2. **Discovery & Ranking (`skill-router`)**: Tiered registry (`Core` vs `Library` vs `Plugin`) with deterministic ranking and just-in-time loading.
3. **MCP & Tool Governance (`agent-tool-routing`)**: Cheapest-first tool ladder so expensive MCPs and heavy skills are never loaded unnecessarily.

---

## 1. The 3-Question Gate (Before Loading Any Skill or MCP)

Before reading a `SKILL.md` or calling an MCP tool, answer:
1. **Which** exact skill or tool matches the task?
2. **Why** is native reasoning or a cheaper built-in tool insufficient?
3. **When NOT to use it?** (If the task is a quick question, typo fix, or 1–2 step edit → **NO_ROUTE**, do not load any skill or MCP.)

**Hard Budget Caps:**
- Load **0 skills** for trivial tasks (`NO_ROUTE`).
- Focused task: load **1 primary** skill (+ up to **2 supporting** skills when the task spans distinct phases).
- Never load more than **3** skills in one turn; never open a `SKILL.md` speculatively "just in case".

---

## 2. Tier 1: Daily Core Skills (Always Active, Zero Lookup Cost)

These Core skills live in `~/.agents/skills` and are synced across **Antigravity**, **Claude Code**, **Codex**, and **OpenCode**:

| Phase | Skill | Use When | Skip When |
|---|---|---|---|
| Route | `smart-router` | Choosing tools/skills or syncing agents | Task is trivial |
| Ecosystem | `agent-ecosystem-manager` | Inventory or health-check skills, plugins, MCPs | No ecosystem change |
| Define | `spec-driven-development` | New feature/system with unclear requirements | Bug fix or clear 1-file tweak |
| Plan | `planning-and-task-breakdown` | Multi-step task touching 3+ files | Single-step edit |
| Build | `incremental-implementation` | Implementing multi-file features in thin slices | Tiny patch |
| Build | `frontend-ui-engineering` | Production UI, layout, accessibility, CSS | Backend/CLI work |
| Build | `api-and-interface-design` | REST/GraphQL contracts, module boundaries | Internal helper function |
| Debug | `debugging-and-error-recovery` | Reproducing, isolating, and fixing bugs | Feature greenfield |
| Verify | `test-driven-development` | Writing failing tests first, unit/integration | Pure docs/config |
| Verify | `verification-loop` | Final pre-completion verification | Mid-exploration |
| Review | `code-review-and-quality` | Reviewing PRs, diffs, or risky changes | Trivial formatting |
| Refactor | `code-simplification` | Reducing nesting/complexity preserving behavior | New feature build |
| Security | `security-and-hardening` | Auth, input validation, secrets, OWASP | Static UI copy |
| Ship | `git-workflow-and-versioning` | Branching, rebase/merge, commit conventions | No git ops |
| Audit | `audit-codebase` | Full codebase health audit | Single-file tweak |
| Audit | `audit-security` | Security audit (code, API, auth, config) | Non-security code |
| Audit | `audit-ui-ux` | Reviewing UI/UX, accessibility, visual hierarchy | Backend/CLI work |
| Audit | `audit-performance` | Slow pages, Core Web Vitals, N+1, latency | Premature tuning |
| Audit | `audit-release-readiness` | Pre-launch / pre-production check | Mid-development |

> `performance-optimization` and `ui-ux-pro-max` were demoted to Library to save core token quota. Promote them back when a project needs them heavily: `router.py promote ui-ux-pro-max`.

---

## 3. Tier 2: On-Demand Discovery & Ranking (`Library` + `Plugins`)

Specialized skills (Cloudflare, Supabase, PixiJS, Slides, Science, etc.) are archived in `~/.agents/skills-library` and indexed in `registry.json` at **zero global token cost**.

When a task needs specialized domain knowledge not covered by the Core table, run the local router:

```bash
# Single intent (English or Vietnamese both work)
python ~/.agents/skills/smart-router/scripts/router.py route "fix login crash" --format text

# Multi-part task: pass every intent in ONE call -> router returns a per-intent plan + unique_skills to load
python ~/.agents/skills/smart-router/scripts/router.py route "fix login crash" "add unit tests" "review login UI" --format text
```

### How to get the RIGHT and ENOUGH skills
1. **Decompose first**: write the task as 1–3 concrete intents (problem-fix, feature-build, test, review, UI, deploy...).
2. **Route all intents in one call** (see above). Use `--format text` for compact output; default JSON still includes `primary`, `supporting`, `next_steps`, `unique_skills`.
3. **Read every DIRECT_ROUTE `primary` `SKILL.md`** before working, and follow its instructions.
4. **Add supporting skills** only when the task genuinely spans their domain (e.g. `frontend-ui-engineering` + `api-and-interface-design` + `test-driven-development`). Hard cap: 1 primary + up to 2 supporting.
5. **Sanity-check the ranking**: if the primary is obviously wrong, rerun with more concrete domain/tool names (e.g. "cloudflare durable objects", "pixijs v8", "prisma migration") or add `--include-plugins`. If still unclear, ask the user one short question.

### Decision States & Output
- **`NO_ROUTE`**: no skill passes the relevance threshold → proceed with native tools.
- **`DIRECT_ROUTE`**: clear primary match → read `primary.path` only, plus relevant `supporting` paths from `next_steps`.
- **`AMBIGUOUS`**: top candidates are close → compare their descriptions, pick the narrowest match or ask the user in 1 line.
- `confidence` (0–1) is `score / 60`, capped at 1; candidates below the threshold are filtered out.
- Router already handles: Vietnamese intent hints (e.g. "sửa lỗi", "kiểm thử", "triển khai", "giao diện"), English synonyms/prefix variants, description length normalization (BM25-style), and intent guards so audit/review or test skills only lead when the task actually asks for audit/review/test, while debugging leads on fix/bug/error/crash queries.
- `--include-plugins` adds plugin skills to ranking; `--top N` overrides candidate count (default 5).

---

## 4. MCP & Tool Routing Ladder (Cheapest First)

Always climb from bottom to top — stop at the lowest tier that solves the problem:

| Tier | Tool Class | Cost | Use When | Do NOT Use When |
|---|---|---|---|---|
| **0** | **Direct Reasoning** | Lowest | Conceptual Q&A, explanations, small snippets | Needs live repo or runtime state |
| **1** | **Native File/Search** | Low | Reading/editing/searching local files | Needs execution or live browser |
| **2** | **Local CLI / Scripts** | Low–Med | Tests, builds, git, linters, `router.py` | Needs live DOM or external SaaS API |
| **3** | **MCP (Lazy / Scoped)** | High | Live browser DevTools (`chrome-devtools`), version-accurate external docs (`context7`), interactive sidecar viewers | Repo already has the code/docs, or a CLI command suffices |

### Specific MCP Guardrails
- **`context7`**: Use **only** when checking version-specific APIs or unfamiliar library syntax. Do **not** use for standard JS/TS/Python idioms or code already visible in `node_modules`/repo.
- **`chrome-devtools`**: Use **only** for live DOM, console errors, network inspection, or visual/perf profiling. Do **not** use for static code review or unit tests.
- **Science / Android / Firebase / GDocs plugins**: Keep disabled globally unless actively working in that domain.

---

## 5. Core Operating Behaviors (Inherited from `using-agent-skills`)

Apply these on every non-trivial task regardless of which skill is loaded:
1. **Surface Assumptions**: State key assumptions before large changes; don't guess silently.
2. **Manage Confusion Actively**: Stop when specs conflict; ask a sharp clarifying question.
3. **Push Back When Warranted**: Call out concrete downsides and propose simpler alternatives.
4. **Enforce Simplicity**: Prefer the boring, minimal solution over clever abstractions.
5. **Maintain Scope Discipline**: Touch only what is requested; no drive-by refactors.
6. **Verify, Don't Assume**: Prove changes work with tests, build output, or runtime checks.

---

## 6. Registry & Multi-Agent Maintenance Commands

All 4 agents (**Antigravity**, **Claude Code**, **Codex**, **OpenCode**) share `~/.agents/skills` as the single source of truth via adapter configs in `adapters/`:

```bash
# Rebuild registry.json (scans core, library, plugins, and MCP schemas)
python ~/.agents/skills/smart-router/scripts/router.py index

# Route a task to the best skill + cheapest tool tier (single or multi-intent)
python ~/.agents/skills/smart-router/scripts/router.py route "deploy cloudflare worker with durable objects" --format text
python ~/.agents/skills/smart-router/scripts/router.py route "fix login crash" "add unit tests" --format text

# Promote a library skill to Daily Core (or demote a Core skill back to Library)
python ~/.agents/skills/smart-router/scripts/router.py promote ui-ux-pro-max
python ~/.agents/skills/smart-router/scripts/router.py demote audit-performance

# Sync active Core skills across all 4 agents
python ~/.agents/skills/smart-router/scripts/router.py sync
```

Health check across all agents (read-only): `python ~/.agents/skills/agent-ecosystem-manager/scripts/manager.py doctor`

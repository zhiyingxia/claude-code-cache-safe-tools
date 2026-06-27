---
name: claude-code-cache-safe-tools
description: Use when running long Claude Code tool chains, exploratory shell commands, large file reads, background jobs, commit/push workflows, or cache-sensitive sessions where tool failures and huge outputs should not break prompt-cache reuse.
---

# Claude Code Cache-Safe Tools

## Overview

Prevent avoidable prompt-cache misses during tool-heavy Claude Code sessions. This skill is for **before and during** long work. For post-mortem cache diagnosis, use `claude-code-cache-diagnostics` instead.

Core rule: keep message history boring. Short outputs, structured optional failures, no surprise notifications, and no long tool loop without checkpoints.

## Quick start

For exploratory commands where "not found" is not a real failure:

```bash
python C:/Users/Hi/.claude/skills/claude-code-cache-safe-tools/scripts/safe_cmd.py \
  --kind optional \
  --name "check git history" \
  --out .claude-safe/git-history.txt \
  -- git log --oneline -- path/that/may/not/exist
```

For verification gates where failure should stop the chain:

```bash
python C:/Users/Hi/.claude/skills/claude-code-cache-safe-tools/scripts/safe_cmd.py \
  --kind gate \
  --name "focused test" \
  --out .claude-safe/focused-test.txt \
  -- npm test -- --runInBand some.test.ts
```

## Cache-safe workflow

1. Do not change MCP/tool/model/settings mid-session.
2. Keep tool stdout/stderr under 2KB. Write full output to files.
3. Use `safe_cmd.py --kind optional` for exploratory checks, no-match probes, optional files, and data discovery.
4. Use `safe_cmd.py --kind gate` for build/test/typecheck/security gates. If it fails, stop the tool chain and summarize before continuing.
5. Avoid `run_in_background` for short jobs because `<task-notification>` can break message cache. Prefer tmux/log/poll for long jobs.
6. Avoid interrupting long-running tools. If interrupted, expect the next request to rebuild cache.
7. Insert a short no-tool checkpoint every 10-15 tool blocks.
8. Batch memory/handoff/docs edits and commit/push at the end. Do not continue high-cost analysis after them.

## When to use `safe_cmd.py`

| Situation | Kind | Why |
|---|---|---|
| grep/search may find zero matches | `optional` | No-match is data, not an error |
| `git log -- path` may have no commits | `optional` | Avoid error-shaped tool_result |
| probe may find missing file/artifact | `optional` | Missing optional artifact should be JSON, not failure |
| focused test/build/typecheck | `gate` | Real failure must stop work |
| commit/push status check | `optional` for discovery, `gate` for actual commit/push | Separate query from gate |

## Stop rules

- Tool fails under `gate`: stop immediately, report short summary and artifact path.
- Optional command returns non-zero: continue only if JSON says the condition was expected.
- Output would exceed 2KB: rerun through `safe_cmd.py --out <file>` or write a domain-specific summary file.
- More than 10-15 tool blocks since last prose checkpoint: send a short no-tool checkpoint.

## Common mistakes

- Do not use this skill to diagnose historical cache misses. Use `claude-code-cache-diagnostics`.
- Do not wrap real verification failures as `optional` to make work look green.
- Do not print full logs, JSONL files, diffs, or handoffs to stdout.
- Do not keep working after memory/handoff/docs edits plus commit/push if the next work is high-cost; start a new clean phase.

See `README.md` for command examples and wrapper output format.

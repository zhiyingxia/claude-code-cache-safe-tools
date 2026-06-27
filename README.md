# Claude Code Cache-Safe Tools

This skill prevents avoidable prompt-cache misses during long Claude Code tool chains. It is separate from `claude-code-cache-diagnostics`, which is only for diagnosing cache misses after they happen.

## Files

```text
C:/Users/Hi/.claude/skills/claude-code-cache-safe-tools/
├── SKILL.md
├── README.md
└── scripts/
    └── safe_cmd.py
```

## When to use

Use this before tool-heavy work:

- exploratory shell commands;
- grep/search-like probes that may find nothing;
- large file reads or log scans;
- long loops with many tool calls;
- background jobs;
- commit/push workflows;
- sessions where prompt-cache reuse matters.

Do not use this to investigate a historical cache break. Use `claude-code-cache-diagnostics` for that.

## Safe command wrapper

`safe_cmd.py` runs a command, writes full stdout/stderr to an artifact file, and prints a short JSON summary to stdout.

### Optional command

Use for probes where non-zero does not mean the task failed.

```powershell
python C:/Users/Hi/.claude/skills/claude-code-cache-safe-tools/scripts/safe_cmd.py `
  --kind optional `
  --name "no match probe" `
  --out .claude-safe/no-match.txt `
  -- python -c "import sys; print('no rows'); sys.exit(1)"
```

Expected wrapper exit: `0`.

### Gate command

Use for tests/build/typecheck/security checks where non-zero should stop the chain.

```powershell
python C:/Users/Hi/.claude/skills/claude-code-cache-safe-tools/scripts/safe_cmd.py `
  --kind gate `
  --name "failing gate" `
  --out .claude-safe/gate.txt `
  -- python -c "import sys; print('fail'); sys.exit(2)"
```

Expected wrapper exit: `2`.

### Big output

```powershell
python C:/Users/Hi/.claude/skills/claude-code-cache-safe-tools/scripts/safe_cmd.py `
  --kind optional `
  --name "big output" `
  --out .claude-safe/big.txt `
  -- python -c "print('x' * 10000)"
```

Expected: wrapper stdout stays short; full output is in `.claude-safe/big.txt`.

## Output format

Typical JSON summary:

```json
{
  "ok": true,
  "kind": "optional",
  "name": "no match probe",
  "exit_code": 1,
  "interpreted_as": "optional_nonzero",
  "stdout_bytes": 8,
  "stderr_bytes": 0,
  "artifact": ".claude-safe/no-match.txt",
  "stdout_preview": "no rows\n",
  "stderr_preview": ""
}
```

For `--kind gate`, `ok=false` when exit code is non-zero and the wrapper exits with the command's exit code.

## Rules for agents

- Keep tool stdout/stderr under 2KB.
- Write large logs, JSON, diffs, handoffs, and command output to files.
- Treat no-match and optional missing data as structured results, not failed tool calls.
- Stop after a real gate failure; summarize and inspect the artifact before continuing.
- Avoid short `run_in_background` jobs because `<task-notification>` can rewrite message history.
- Avoid interrupting long-running tools. If interrupted, expect a rebuild.
- Add a short no-tool checkpoint every 10-15 tool blocks.
- Batch memory/handoff/docs edits and commit/push at the end.

## Common command patterns

### Git history probe

```powershell
python C:/Users/Hi/.claude/skills/claude-code-cache-safe-tools/scripts/safe_cmd.py `
  --kind optional --name "git history for path" --out .claude-safe/git-history.txt `
  -- git log --oneline -- path/that/may/not/exist
```

### Search-like probe through Python

```powershell
python C:/Users/Hi/.claude/skills/claude-code-cache-safe-tools/scripts/safe_cmd.py `
  --kind optional --name "pattern probe" --out .claude-safe/pattern.txt `
  -- python scripts/probe.py --pattern something
```

### Commit/push gate

Use a short command that emits only the final status. Put verbose logs in an artifact.

```powershell
python C:/Users/Hi/.claude/skills/claude-code-cache-safe-tools/scripts/safe_cmd.py `
  --kind gate --name "commit and push" --out .claude-safe/commit-push.txt `
  -- git push
```

## Relationship to diagnostics

- Before/during tool chains: `claude-code-cache-safe-tools`.
- After cache drops: `claude-code-cache-diagnostics`.

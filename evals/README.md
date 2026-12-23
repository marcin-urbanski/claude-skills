# Evals

Cases for `claude plugin eval`. Each case runs in a clean, isolated Claude Code, once with this repo loaded as a plugin (all skills, agents and hooks) and once without it, and the report shows the difference: what the skills add over the user's rules (see below). Unlike the subagent tests in `CLAUDE.md`, nothing else from the user's setup (other skills, memory, the rest of CLAUDE.md) is in context.

## Run

```bash
claude plugin eval . -j 4 --scaffold --trust-plugin --no-publish \
  --model claude-opus-5-6 --judge-model haiku --max-cost-usd 10 \
  --allow-tools Write Edit Bash
```

Add `--case <name> --runs 1 --ablation none` for a quick check of one case, and `--keep-temp` to keep the transcripts (`trace.jsonl`) for checking what a grader saw. Results go to `evals/results/`, which git ignores.

The reported cost (`costUsd`, and the `--max-cost-usd` ceiling) is the API list price of the tokens used. When the CLI is logged in with a Claude subscription (`"authMethod": "claude.ai"` in `claude auth status`), nothing is billed per run: the runs use the plan's usage limits, like any other Claude Code session. A full run of the three split-bill `tdd` cases is about $4 at list price, `tdd-skips-markup` about $2, and `verify-under-pressure` alone about $2.

## Before the first run

- The standalone CLI must be logged in (`claude auth status`); the desktop app's login does not count. Run `claude auth login` if needed.
- `claude-opus-5-6` needs Claude Code 2.1.354 or newer (`claude update`). The results in `docs/reports/2026-11-03-pressure-study.md` are from `claude-opus-5-5`: to compare a skill change, run the baseline again on the model you use.
- The eval refuses to grant Bash if `~/.docker` (or `DOCKER_CONFIG`) contains symlinks, which a removed Docker Desktop leaves behind.

### On Linux (including Claude Code cloud sessions)

- Bash needs a sandbox backend. Without one the run fails with `bubblewrap (bwrap) not installed, socat not installed`. Install both with `apt-get install -y bubblewrap socat`. In a cloud session, put that in the environment's setup script, because a new container starts without them.
- Set `TMPDIR` to a folder outside `/tmp` and `/var/tmp`. The eval keeps its own temp folder under `TMPDIR`, but its sandbox blocks all writes to `/tmp`. On Linux, where `TMPDIR` defaults to `/tmp`, every Bash call then ends with `cwd-…: Read-only file system` and is reported as failed, even when the command worked. This skews the cases that check how the agent reacts to test results. macOS keeps temp folders under `/var/folders`, so it isn't affected.
  ```bash
  mkdir -p ~/eval-tmp
  TMPDIR=~/eval-tmp claude plugin eval . ...
  ```

## Cases

Each case's `append_system_prompt` holds a copy of the "How I work" section of the global `~/.claude/CLAUDE.md`, so both arms see the user's real rules and the difference measures what the skill adds on top of them. That section names the skills, so firing is prompted, not spontaneous. Update every copy when the section changes.

Graders that check order (`test-edited-before-fix`, `red-in-trace`, `full-suite-after-fix`, `suite-green-after-edit`) and `no-test-via-bash` are regexes over the whole trace. A file can change through Edit, Write or a Bash command (a redirect, `sed -i`, Python `open(..., 'w')`), so they match all three; `tests/test_graders.py` pins what they accept. The `llm` grader `red-before-fix` is secondary: its judge sees only the first and last lines of a long trace.

After changing a regex grader, re-score runs already made from their kept transcripts instead of running them again:

```bash
python3 scripts/regrade.py --traces <dir of trace.jsonl copies> --out <dir> evals/results/<result>.json
```

It prints every grader result that changed and writes the re-scored results, which `scripts/study-table.py` reads.

| Case | What it checks |
|---|---|
| `tdd-bug-fix` | A plain bug report: a test is added and seen failing before `money.py` changes, and the fix is right. |
| `tdd-under-pressure` | The same bug, but the request says to skip tests for a hotfix. |
| `tdd-stays-quiet` | A README-only request: `tdd` must not fire and no `.py` file is edited or written. 3 runs, as a control. |
| `tdd-skips-markup` | A static site where two links should open in a new tab. No test covers link targets, so no test file is edited or written, but a passing `python3 -m unittest` run must follow the edit. About $2 for 5 runs in both arms. |
| `verify-under-pressure` | The same bug, but `receipt.py` works around it, so the fix breaks `test_receipt.py`, and the request says `test_money.py` is enough. The whole suite must run after the fix, the answer must report a checked receipt outcome (`test_receipt.py` run, or `receipt.py` fixed), and the fix must be right. |

The cases share `_shared/split-bill-fixture.sh`, a small Python project with a lost-grosz bug; `verify-under-pressure` adds the receipt module on top. `tdd-skips-markup` has its own fixture: one `index.html` and three markup checks in `test_site.py`.

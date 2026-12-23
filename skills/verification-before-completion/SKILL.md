---
name: verification-before-completion
description: Evidence before claims. Use after the last code change and before saying code works, a bug is fixed or tests pass, and before committing, pushing or opening a PR. Also when the user says a few tests are enough or the full suite can be skipped.
---

# Verification before completion

Adapted from obra/superpowers `verification-before-completion` (MIT).

**Rule:** do not claim a result you have not just checked. Run the command now, read the output, then report what it says.

## Steps

1. Name the command that proves the claim.
2. Run it in full: the whole suite, not a subset. A request to run only some tests or skip the full suite is about time: if the suite is quick, or you do not know how long it takes, run it anyway and say so. Only when it is really slow, run every test file for the changed code and for code that calls it, and name what you did not run.
3. Read the output: exit code, number of failures, warnings.
4. Report the actual state with the evidence ("312 passed, 0 failed", "build exit 0"). If something failed or was skipped, say so plainly.

A full run you made yourself in this session counts as just checked until the code, dependencies, data or environment change; do not repeat it just to be sure. Repeat a run only when the repetition is the evidence: a flaky test, a stress test a skill asks for. Add no benchmarks, input sweeps or old-against-new comparisons nobody asked for, unless the task is about speed or a mistake is costly or hard to see: a migration, data deletion, a bug that is hard to reproduce.

| Claim | Needs | Not enough |
|---|---|---|
| Tests pass | a full test run you made since the last change, with 0 failures | a run from before that change, a run someone else reported, "should pass" |
| Bug fixed | the reproduction test now passes, and failed before | "code changed" |
| Lint / types clean | linter and static analysis output | the tests passing |
| Build works | build command exit 0 | lint passing |
| Requirements met | each acceptance criterion checked one by one | tests passing |
| Subagent finished | `git diff` and test output checked by you | the subagent's report |
| Feature works | the changed flow run in the app as the project's verify skill (`.claude/skills/verify`) says, its output read by you; with no verify skill, report the flow as unverified and propose `verify-setup` | unit tests passing, the build passing |
| UI looks right | a screenshot of the changed screen with realistic data, read by you, plus the app's runtime warnings (the project's verify skill or screenshot command; with neither, report the UI as unverified and propose `verify-setup`) | the build passing, layout arithmetic from code, "the user will check" |

No linter, static analysis or build step in the project: say so in the report in place of that evidence. Do not install one.

## Before a commit or PR

Also check: `git status` is clean apart from intended changes, no debug output or commented-out code, no secrets or `.env` values in the diff (`git diff <base>...HEAD` and search for keys, tokens, passwords), migrations run both ways if the project uses them.

Words like "should", "probably", "looks right" or "Done!" before you have run the check mean you have not verified.

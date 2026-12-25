# claude-skills

This repo is the public home of my Claude skills (`handoff`, `spec-first`, `design-check`, `tdd`, `systematic-debugging`, `verification-before-completion`, `verify-setup`, `ux-principles`, `pr`, `retro`, `playbook`), the subagents `spec-first` delegates to (`implementer`, `reviewer`), the `handoff` hooks (`handoff-load.sh`, `handoff-nudge.sh`) and the `verify-gate.sh` hook. It also holds two game development plugins, `plugins/game-dev` (any engine) and `plugins/game-dev-godot`. Files in this repo (skills, README, commits) are written in English.

## How the repo is wired to Claude

- Claude Code sessions on my Mac load their skills, agents and hooks from this repo: the links in `~/.claude/skills`, `~/.claude/agents` and `~/.claude/hooks` point at `~/Developer/claude-skills`. A change merged here is live there once `main` is pulled (`pr-done` does that). A new skill, subagent or hook also needs its link, and a hook its entry in `~/.claude/settings.json`. `ux-principles` has no link; it comes from a plugin.
- The game plugins are not linked: a game project turns them on in its own `.claude/settings.json`, so they stay out of other projects. A merged change reaches it after `claude plugin update`.
- Anyone else gets this repo as the `marcin-skills` plugin or by linking single skills from a clone (see `README.md`).
- `handoff` and `ux-principles` are also uploaded to claude.ai (see below).
- `~/.claude/skills/synced/` has not updated since 21.09 and has no effect on the app. Ignore it.

## Branches and worktrees

`~/Developer/claude-skills` always stays on `main`. Do all changes in a separate worktree:

```bash
git worktree add ../claude-skills-<name> -b feature/<name> main
```

Commit, push and open the PR from the worktree. After I merge the PR:

```bash
cd ~/Developer/claude-skills && scripts/pr-done.sh <PR number>
```

It updates `main`, removes the worktree and deletes the branch. GitHub deletes the remote branch on merge. If `pr-done` refuses (uncommitted changes, or commits on the branch that are not in the PR), stop and tell me instead of cleaning up by hand.

## After changing `handoff` or `ux-principles`

These two also live in claude.ai, so a change is not live there until re-uploaded.

1. Run `bash tests/skill-frontmatter.test.sh`: claude.ai rejects a description containing `<` or `>`, and Claude Code caps it at 1,024 characters. Then build a ZIP whose top-level folder is named after the skill, from the checkout that has the change (the worktree, or `~/Developer/claude-skills` after the pull):
   ```bash
   cd skills && zip -r ~/Downloads/<skill>.zip <skill> -x '*.DS_Store'
   ```
2. I delete the old skill in claude.ai (Customize → Skills) and upload the ZIP.
3. Check the app's copy matches the repo:
   ```bash
   ls -dt ~/Library/Application\ Support/Claude/local-agent-mode-sessions/skills-plugin/*/*/skills/<skill>
   diff -r <newest path from above> skills/<skill>
   ```
   There are several `skills-plugin/*/*` folders, so the skill can show up more than once. Check the newest.

`ux-principles/SKILL.md` ends with a `## Sources` section. Keep it: claude.ai gets the skill folder without the README, so the credits must live in the skill itself.

## Testing skill changes

For skills where firing or a measurable behaviour matters (`tdd`, `verification-before-completion`), use `claude plugin eval` first: add or reuse a case in `evals/` and follow `evals/README.md`. The no-plugin arm runs alongside, and the version on `main` is the baseline: run it before changing the skill, at least 5 runs per case. Before trusting a score, read a few kept traces (`--keep-temp`): a grader can be wrong too.

Skills that rest on judgment (`spec-first`, `pr`, `retro`) and changes no eval case covers are tested with subagents:

The skills installed on this Mac are the version on `main`, and they may also load in a test subagent. So every test prompt names the file to read and says it is the authoritative version.

1. Baseline first: run a subagent on each scenario the change targets with the current version, read from `~/Developer/claude-skills/skills/<skill>/SKILL.md` (on `main`), and record what it does.
2. Make the change in the worktree, and tell the test subagents to read the skill from the worktree path.
3. Run each scenario at least 2 times with the new version, or 5 times when the change is only rewording, and compare with the baseline.

When a skill misbehaves in real use but not in tests, read the real transcripts in `~/.claude/projects/<project>/*.jsonl` (the folder name is the project path with `/` replaced by `-`) to see what the model actually did.

## What stays out of this repo

- `humanize-text`: its sources' licences are unclear.
- Emil Kowalski's animation skills (`animate`, `find-animation-opportunities`, `improve-animations`, `mobile-native`, `review-animations` in `~/.claude/skills`): they are copies of [emilkowalski/skills](https://github.com/emilkowalski/skills).

If asked to publish all skills, list these exclusions with their reasons and ask before going further.

## Housekeeping

- When adding, renaming or removing a skill or hook, update the tables in `README.md`.
- The game plugins are copies of a third-party pack, pinned in `THIRD_PARTY_NOTICES.md`. When you change one, say so in that file and in the skill itself (Apache 2.0 asks for it).
- Adapted skills keep their credit in `README.md` and `THIRD_PARTY_NOTICES.md`.

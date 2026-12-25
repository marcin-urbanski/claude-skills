# Claude skills

My skills, subagents and hooks for [Claude Code](https://code.claude.com), shared publicly as the `marcin-skills` plugin.

They encode my way of working, and some are strict on purpose: `tdd` writes a failing test even when asked to skip it. Take what fits your workflow and [turn off the rest](#turning-parts-off).

## Skills

| Skill | What it's for |
|---|---|
| [handoff](skills/handoff/SKILL.md) | Writes one handoff per thread of work to `<slug>.md` in the repo's handoffs folder, `~/.claude/handoffs/<key>/` (the main checkout's path with every character other than a letter or digit replaced by `-`, for example `-Users-me-Developer-app`; `$CLAUDE_CONFIG_DIR` replaces `~/.claude` when set), when a session gets long or a task is finished, then gives you a prompt to paste into the next session. The folder is outside the repo, so the file survives the worktree being deleted and can be written from worktrees the Claude desktop app creates, which may not write into the main checkout. A session that coordinates parallel worktree sessions writes `_overview.md` there instead. Works with the two hooks below. |
| [spec-first](skills/spec-first/SKILL.md) | Plans a change before any code is written, scaled to its size: a small fix goes straight to tests, a feature gets a short spec, an epic gets a spec and a plan committed on its feature branch, an adversarial review of the plan before it is built, a review per task, and an adversarial review of the whole branch with a judge before the PR. In the Claude desktop app, an epic with several PRs gets a main session that writes no code and starts one worker session per part, each in its own worktree (auto-archived when its PR closes if that setting is on); elsewhere the parts are built one after another, with `handoff` between sessions. Feature and epic specs also say how success will be checked after release, and propose deeper work the user can pick. An epic in a project without `CODING_STANDARDS.md` starts one from [a template](skills/spec-first/coding-standards-template.md) with Core candidates for Swift/SwiftUI, Laravel, WordPress and Next.js. |
| [design-check](skills/design-check/SKILL.md) | Turns a design into work: a Claude Design handoff export, a Design artifact (pulled into `docs/design` with the session's artifact tools), a Figma link (read through the Figma plugin) or PNG/JPG mockups (values estimated). Writes a spec for a new project, reports what changed when the design changes, and checks the UI against it before a pull request. |
| [tdd](skills/tdd/SKILL.md) | Red, green, refactor for every change to production code. |
| [systematic-debugging](skills/systematic-debugging/SKILL.md) | Find the root cause before fixing anything. |
| [verification-before-completion](skills/verification-before-completion/SKILL.md) | Run the tests, linters and build before saying something works. |
| [verify-setup](skills/verify-setup/SKILL.md) | Gives a project its own `verify` skill in `.claude/skills/verify`, committed with the project: how to start the app with safe data, drive the flow that changed and read the result, a feature map of the main flows with their expected results, and `checks.sh`, the fast checks the `verify-gate` hook runs. It stress-tests the harness before calling it done: three identical runs, one in a fresh clone, then a deliberate break it has to catch. |
| [ux-principles](skills/ux-principles/SKILL.md) | My UI/UX rulebook: avoiding generic AI-looking design, conversion psychology within honest limits, visual craft, interaction and app patterns, e-commerce product pages and checkout, and native iPhone, iPad and Mac apps. |
| [pr](skills/pr/SKILL.md) | The format for a pull request body that a human can review fast: a small visual of the change (pseudocode, call tree, Mermaid, a diff of the shape), before-and-after evidence, and a merge danger call (one-way or two-way door, blast radius). `spec-first` uses it when it opens a PR. |
| [retro](skills/retro/SKILL.md) | `/retro` after a hard session or a PR review: reads a digest of the session transcript (`digest.py`) and the PR's review comments, then proposes, most severe first, the automated check, coding standard, reviewer rule, skill fix or `CLAUDE.md` pointer that stops the same mistake from happening again. It keeps `CODING_STANDARDS.md` within its template's limit by sharpening, merging or replacing rules. Only you can invoke it, and it changes nothing until you pick. |
| [playbook](skills/playbook/SKILL.md) | Keeps a project's playbook in that project's repo, so a teammate who has never seen it can take over: recurring tasks (a report a client asks for, a periodic data fix) and known failures (symptom, cause, fix) as project skills in `.claude/skills/playbook-*`, plus a short project map in `CLAUDE.md`. Anyone who clones the repo gets the playbook without installing this skill. It saves a procedure after a task, seeds a first playbook from git and from the owner's past conversations (`history.py` prints only prompts and commands, never output, and redacts obvious secrets), and summarises a project for whoever takes it over. It never writes real data or `allowed-tools` into the repo and marks every step that changes data. |

## Game development plugins

Two more plugins in this marketplace, separate from `marcin-skills` so they load only in game projects. Turn them on per project (see [Install](#game-plugins-per-project)).

| Plugin | What it's for |
|---|---|
| [game-dev](plugins/game-dev/skills) | 26 guides for any engine: 16 techniques (saves, sound, game feel, input, UI, cameras, levels, AI, physics, art, performance and more), 9 genres (puzzle, platformer, card game, roguelike and more) and `prototype-fast`. |
| [game-dev-godot](plugins/game-dev-godot/skills) | 16 guides for Godot 4, from GDScript and scenes to tests and exports. They point at `game-dev` for technique, so turn on both. Exporting for iPhone is only touched on. |

They are copies from [gamedev-skills/awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills) at commit `2edd54a`. Only `save-systems` is changed: its example no longer lets a damaged save replace the good backup, and it loads a save with no version as version 1. The guides also name skills of that pack that are not here (`unity-*`, `unreal-*`, `roblox-*`, web engines, store publishing). For Unity, use Unity's own [plugin](https://github.com/Unity-Technologies/unity-agent-plugin).

## Subagents

`spec-first` delegates each task of an epic to these two. Defining them as files, instead of writing the instructions into every delegation prompt, means the implementer always starts with the `tdd` and `verification-before-completion` skills loaded (the `skills` frontmatter field), whether or not it would have invoked them itself.

| Subagent | What it's for |
|---|---|
| [implementer](agents/implementer.md) | Builds one task from a plan test-first, following the project's `CODING_STANDARDS.md`, verifies, commits, and reports RED/GREEN output. Cannot spawn subagents. |
| [reviewer](agents/reviewer.md) | Read-only review of a diff for reuse, security, the project's own `CODING_STANDARDS.md`, tests that cannot fail, code smells and spec compliance, with a verdict and findings by severity. With [its own prompt](skills/spec-first/plan-review-prompt.md) it also reviews an epic's plan before any code is written, and with the [adversarial](skills/spec-first/adversarial-review-prompt.md) and [judge](skills/spec-first/judge-prompt.md) prompts it attacks an epic's whole branch from three angles and then sorts which findings stand. |

## Hooks

The first two hooks belong to `handoff`.

- [`handoff-load.sh`](hooks/handoff-load.sh) (SessionStart) loads the thread whose `Branch:` matches the current branch, from any worktree of the repo. Otherwise it lists the open threads (slug, branch, age, next step) so Claude can ask which one to continue, and warns when a thread's branch is checked out in another worktree. In the main checkout it also loads `_overview.md` for the orchestrator. It still reads thread files from the old `docs/handoffs/` folder in the main checkout (unless the handoffs folder has one with the same name) and an old `docs/handoff.md`, skips anything marked `done`, and after compaction loads only a branch match. When the handoff continues a plan in `docs/plans/`, it also tells Claude to invoke `spec-first` first.
- [`handoff-nudge.sh`](hooks/handoff-nudge.sh) (Stop) asks Claude to write this thread's handoff once the session transcript passes about 2.5 MB. Change the limit with `HANDOFF_NUDGE_BYTES`.

They need `jq`. The plugin registers them for you; for a manual install, register them in `~/.claude/settings.json`:

```json
{
  "hooks": {
    "SessionStart": [
      { "matcher": "startup|clear|compact",
        "hooks": [{ "type": "command", "command": "~/.claude/hooks/handoff-load.sh" }] }
    ],
    "Stop": [
      { "hooks": [{ "type": "command", "command": "~/.claude/hooks/handoff-nudge.sh" }] }
    ]
  }
}
```

To test them, run `bash tests/handoff-load.test.sh` and `bash tests/handoff-nudge.test.sh`. They build temporary repos with worktrees and need only bash, git and `jq`.

[`verify-gate.sh`](hooks/verify-gate.sh) (SessionStart and Stop) belongs to `verify-setup`. When Claude finishes a turn that changed the repo, it runs the project's `.claude/skills/verify/checks.sh` and sends Claude back with the failing output; a project without that file is left alone. It records the working tree at session start and after each green run, so a turn that changed nothing runs nothing; until the checks pass, every turn runs them again. It runs `checks.sh` as committed on the base branch, so a branch cannot weaken the check that judges it. A failure blocks the stop once; if the checks still fail on the next stop, that stop goes through with a warning, so Claude never gets stuck. For a manual install, register it for both events, with a timeout that fits the project's checks:

```json
{
  "hooks": {
    "SessionStart": [
      { "hooks": [{ "type": "command", "command": "~/.claude/hooks/verify-gate.sh" }] }
    ],
    "Stop": [
      { "hooks": [{ "type": "command", "command": "~/.claude/hooks/verify-gate.sh", "timeout": 600 }] }
    ]
  }
}
```

Tests: `bash tests/verify-gate.test.sh`.

### Seeing which skills Claude invoked

A skill call is easy to miss in the chat. This inline hook (no script needed) prints a line like `🔧 skill: tdd` each time Claude invokes a skill, marked `(subagent)` when a subagent did:

```json
{
  "hooks": {
    "PostToolUse": [
      { "matcher": "Skill",
        "hooks": [{ "type": "command", "command": "jq -c '{systemMessage: (\"🔧 skill: \" + (.tool_input.skill // \"?\") + (if .agent_id then \" (subagent)\" else \"\" end))}'" }] }
    ]
  }
}
```

## Scripts

- [`skill-usage.py`](scripts/skill-usage.py) reads the local transcripts in `~/.claude/projects` and reports, per session, which skills the main session and its subagents invoked, next to the number of code edits and commits. Bash commands that write code files (`>`, `tee`, `sed -i`, Python writes) count as edits. Use it to check whether the skills are actually used: `scripts/skill-usage.py TimeTracker --since 2026-10-05T07:31` (UTC; a plain date works too). Tests: `python3 -m unittest discover -s tests -p 'test_*.py'`.
- [`pr-done.sh`](scripts/pr-done.sh) cleans up after a pull request is merged on GitHub, in any repo: it removes the PR branch's worktree, brings the base branch up to date and deletes the local branch. Run `pr-done.sh` on the PR's branch, or `pr-done.sh <PR number>` from anywhere in the repo. It checks first and changes nothing when the PR is not merged, the worktree has uncommitted changes, or the local branch has commits that are not in the PR, so a squash-merged branch is deleted safely. A base branch with local commits, or local changes in the way, is left as is with a warning. Git-ignored files in the removed worktree (such as `.env`) are deleted with it. It needs `gh`. Tests: `bash tests/pr-done.test.sh`.

## Install

### As a plugin

Install every skill, both subagents and the hooks (`handoff` and `verify-gate`) in one step, from a Claude Code session (2.1.275 or later):

```
/plugin install marcin-skills --marketplace marcin-urbanski/claude-skills
```

Or from a terminal:

```bash
claude plugin marketplace add marcin-urbanski/claude-skills
claude plugin install marcin-skills@marcin-skills
```

Restart Claude Code afterwards. Plugin skills are namespaced, for example `/marcin-skills:tdd`. To get new commits, run `claude plugin update marcin-skills@marcin-skills`, or turn on auto-update for the marketplace under `/plugin` → Marketplaces. The hooks use `jq`: without it the nudge never fires, the load hook cannot tell a compaction from a fresh start, and `verify-gate` is off.

### Game plugins, per project

From the game's folder; this writes to the project's `.claude/settings.json`:

```bash
claude plugin marketplace add marcin-urbanski/claude-skills --scope project
claude plugin install game-dev@marcin-skills --scope project
claude plugin install game-dev-godot@marcin-skills --scope project
```

The last line is for Godot projects only.

### Turning parts off

Add deny rules to `~/.claude/settings.json` (or a project's `.claude/settings.json`) to keep the plugin but drop a piece of it:

```json
{
  "permissions": {
    "deny": ["Skill(marcin-skills:tdd)", "Agent(marcin-skills:reviewer)"]
  }
}
```

- **A skill:** `Skill(marcin-skills:<name>)`. Claude still sees it in its list but cannot run it.
- **A subagent:** `Agent(marcin-skills:<name>)`. It disappears from the list of agent types. `spec-first` needs both `implementer` and `reviewer` for epics.
- **The hooks:** a plugin's hooks cannot be turned off one by one. `"disableAllHooks": true` turns off every hook, your own included. To get the skills without the hooks, install single skills instead (below).
- **Everything:** `claude plugin disable marcin-skills@marcin-skills`, or `claude plugin uninstall marcin-skills@marcin-skills`.

### Single skills

Some skills lean on others: `spec-first` delegates to the `implementer` and `reviewer` subagents and points them at `tdd` and `verification-before-completion`, and `handoff` works best with its two hooks. Install those together.

Clone the repo and link the skills you want into your personal skills folder:

```bash
git clone https://github.com/marcin-urbanski/claude-skills.git ~/Developer/claude-skills
ln -sfn ~/Developer/claude-skills/skills/handoff ~/.claude/skills/handoff
```

Link the hooks the same way into `~/.claude/hooks/`, and the subagent files into `~/.claude/agents/`. Claude Code follows symlinked skill folders, so `git pull` is enough to update.

For claude.ai, zip a skill folder (for example `handoff/` with its `SKILL.md`) and upload it under Customize → Skills. claude.ai rejects a description with XML-like tags, so run `bash tests/skill-frontmatter.test.sh` first: it fails if any skill description contains `<` or `>` or is longer than 1,024 characters (Claude Code's limit), or if a skill's `name` differs from its folder.

## Credits

`tdd`, `systematic-debugging` and `verification-before-completion` are adapted from [obra/superpowers](https://github.com/obra/superpowers) by Jesse Vincent (MIT). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

`pr` and `retro` are adapted from [mattpocock/skills](https://github.com/mattpocock/skills) by Matt Pocock (MIT). The Summary visuals in `pr` come from Dex Horthy's [`show-me`](https://github.com/humanlayer/skills) (MIT), via Matt's skill. The test-smell and code-smell sections of the reviewer checklist follow Matt's `code-review` skill and his talk on the PR bottleneck. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

The adversarial plan review in `spec-first` is adapted from the `doubt-driven-development` skill in [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) by Addy Osmani (MIT). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

The guides in `game-dev` and `game-dev-godot` come from [gamedev-skills/awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills) by Abhishek Barali and contributors (Apache 2.0). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

`ux-principles` builds on uxpeak's [UI/UX Playbook](https://www.uxpeak.com) (free preview) and their video [The UX Psychology Behind Apps People Can't Stop Using](https://www.youtube.com/watch?v=2TlIg3VokY8), rewritten and extended in my own words. Its app-pattern and Apple-platform references are based on Apple's [Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/), paraphrased as rules.

For animation and motion work I also use [emilkowalski/skills](https://github.com/emilkowalski/skills).

## Licence

[MIT](LICENSE), except `plugins/game-dev` and `plugins/game-dev-godot`, which are [Apache 2.0](plugins/game-dev/LICENSE).

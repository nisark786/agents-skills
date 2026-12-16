# Agent installation and selective packages

Canonical sources live in skills/, frontend/, backend/, docs/ and AGENTS.md. Do not edit generated packages. The packager copies the explicit Markdown dependency graph only, flattens references and rewrites links. It does not install scripts, demo applications, credentials, environments or build artifacts. Read only the references matching the task; the presence of a document is not a directive to load it.

## Shared workspace for Codex or Antigravity

Run `python3 scripts/package_skills.py --workspace --output dist/workspace` in a clean staging location. Copy the staged `.agents/skills` folders and merge the staged root `AGENTS.md` into the target project. Hidden directories may need to be shown in your file manager. Check that `.agents/skills/fullstack/SKILL.md` and its adjacent references are present. Keep the root rules active once. Avoid a second copy under `.agents/rules`. Do not install the example apps or the source tree.

Reopen the target workspace and check that all 18 names are discoverable with no parsing errors. In Codex inspect the skills list and explicitly select `$fullstack`. In Antigravity inspect Skills & Rules. Check actual reference reads and test outputs separately. For an isolated UI change, verify the agent preserves existing dependencies and avoids backend edits. For a cross-layer change, check that ownership, failure paths and migrations are addressed.

References include [Codex skill discovery](https://developers.openai.com/codex/skills/) and [Antigravity rule locations](https://antigravity.google/docs/rules/).

## Alternative Antigravity rule layout

From the repository root run:

```sh
python3 scripts/package_skills.py --antigravity --output dist/antigravity
```

Review the staged .agents/skills and .agents/rules/principal-engineering.md. Copy the desired skill directories and reviewed rule into the target workspace's .agents directory. Do not overwrite existing project rules or skills; reconcile conflicts manually. The rule uses trigger: always_on. Alternatively merge the canonical AGENTS.md into the target workspace AGENTS.md (do not install both copies of the same rule). For global installation follow the current host documentation, not an assumed workspace path.

In Antigravity inspect Skills & Rules or run /agy-customizations where supported; confirm the rule is active and the 18 skill names are discoverable. Exercise explicit /frontend and /backend activation and automatic positive/negative trigger scenarios. Record observed activation, reference reads and outputs. Packaging CI cannot prove model routing or rule compliance.

Standalone bundles: python3 scripts/package_skills.py --output dist/skills. All staging commands refuse existing output; generate into a fresh staging directory. Do not blindly copy a staging directory over a live project.

References: [Antigravity skills](https://antigravity.google/docs/skills/), [Antigravity rules](https://antigravity.google/docs/rules/), [Agent Skills specification](https://agentskills.io/specification).

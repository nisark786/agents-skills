# Agent installation and selective packages

Canonical sources live in skills/, frontend/, backend/, docs/ and AGENTS.md. Do not edit generated packages. The packager copies the explicit Markdown dependency graph only, flattens references and rewrites links. It does not install scripts, demo applications, credentials, environments or build artifacts. Read only the references matching the task; the presence of a document is not a directive to load it.

## Antigravity workspace installation

From the repository root run:

```sh
python3 scripts/package_skills.py --antigravity --output dist/antigravity
```

Review the staged .agents/skills and .agents/rules/principal-engineering.md. Copy the desired skill directories and reviewed rule into the target workspace's .agents directory. Do not overwrite existing project rules or skills; reconcile conflicts manually. The rule uses trigger: always_on. Alternatively merge the canonical AGENTS.md into the target workspace AGENTS.md (do not install both copies of the same rule). For global installation follow the current host documentation, not an assumed workspace path.

In Antigravity inspect Skills & Rules or run /agy-customizations where supported; confirm the rule is active and the 15 skill names are discoverable. Exercise explicit /frontend and /backend activation and automatic positive/negative trigger scenarios. Record observed activation, reference reads and outputs. Packaging CI cannot prove model routing or rule compliance.

Standalone bundles: python3 scripts/package_skills.py --output dist/skills. Both commands refuse existing output; generate into a fresh staging directory. Do not blindly copy a staging directory over a live project.

References: [Antigravity skills](https://antigravity.google/docs/skills/), [Antigravity rules](https://antigravity.google/docs/rules/), [Agent Skills specification](https://agentskills.io/specification).

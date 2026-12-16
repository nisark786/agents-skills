# Agent engineering skills for Next.js and FastAPI

Use these 18 skills to plan, build, debug and review applications with a coding agent. [AGENTS.md](AGENTS.md) supplies project-wide rules. Each skill adds a workflow and references for a specific task. Start with one skill and bring in others only when the work crosses a boundary.

**New here?** [Install the skills](#install-the-skills) · [Try a first task](#try-a-first-task) · [Choose a skill](#choose-a-skill) · [Build a full-stack feature](#build-a-full-stack-feature) · [Troubleshoot](#troubleshoot)

## Install the skills

You need Python 3.12 to follow the commands below. The packager uses only the Python standard library. You can install the skills before setting up Node.js, FastAPI or PostgreSQL.

### 1. Get the skills repository

Download and extract the ZIP from the branch you want, or clone the verified development branch.

```sh
git clone --branch improvement/verified-fullstack-skills --single-branch https://github.com/nisark786/agents-skills.git
cd agents-skills
```

Keep this checkout separate from the application you are developing. Run the next command in the **skills repository**, where you see `scripts/package_skills.py`.

### 2. Generate the workspace package

**Windows PowerShell**

```powershell
py -3.12 scripts/package_skills.py --workspace --output dist/workspace
```

**macOS or Linux**

```sh
python3 scripts/package_skills.py --workspace --output dist/workspace
```

This creates `dist/workspace` inside the skills checkout. Your application is still unchanged. The packager copies the required references and rewrites their links, so use the generated folders. Copying the raw `skills/` directory breaks those links.

### 3. Add the package to your application

For a **new application**, copy the contents of `dist/workspace/` into the empty application root. For an **existing application**, review the two destinations below before copying anything.

| Generated source | Destination relative to the application root | If it already exists |
|---|---|---|
| `dist/workspace/AGENTS.md` | `AGENTS.md` | Merge the relevant rules. Preserve project commands, constraints and conventions. |
| `dist/workspace/.agents/skills/` | `.agents/skills/` | Add missing skill folders. Compare matching folders and keep local customizations. |

For example, if the application is `C:\work\school-app`, you should have `C:\work\school-app\AGENTS.md` and `C:\work\school-app\.agents\skills\fullstack\SKILL.md`. Keep each skill's `references/` folder beside its `SKILL.md`. In a shared Next.js and FastAPI repository, use the common root so both stacks see the rules.

The shared layout works with Codex and Antigravity. If your team already uses Antigravity's `.agents/rules/` convention, follow the [alternative installation guide](docs/packaging.md) and install the persistent rules only once. Leave the example apps and maintenance scripts in the skills checkout.

## Try a first task

Open the **application root** in your agent. Start a new session and check that `frontend`, `backend` and `fullstack` appear. A complete installation contains 18 skills from this repository.

| Agent | Find the installed skills | Explicit example |
|---|---|---|
| [Antigravity](https://antigravity.google/docs/skills/) | Open the `/` menu and look for `fullstack`. | `/fullstack` |
| [Codex CLI or IDE](https://developers.openai.com/codex/skills/) | Open `/skills` or type `$` to select a skill. | `$fullstack` |

Enter the following in the **agent chat**, using the prefix for your agent. This first check is read-only.

```text
/fullstack Inspect this project without editing files. Identify the frontend
and backend entry points, who owns the API contract, and the test commands
you found. Cite the files you used. If this is an empty project, say what
is missing and propose the smallest first feature.
```

For Codex, replace `/fullstack` with `$fullstack`. Check the cited files and commands against the project. A useful answer separates observed facts from proposed choices and leaves your files untouched.

Now try automatic selection without naming a skill. In a project with an existing dialog, ask “Review keyboard focus when the dialog closes. Identify the relevant component and test. Do not edit files.” Look for a focused frontend review. If your agent exposes its activity, check the selected skill and files it opened.

## Choose a skill

Describe the outcome in plain language for routine work. Name a skill explicitly when you want a specific workflow, such as a read-only review. You do not need to paste all 18 skills into a prompt.

| When you need to… | Start with | Example outcome |
|---|---|---|
| Clarify an ambiguous feature | [requirements-engineering](skills/requirements-engineering/SKILL.md) | Actors, edge cases and acceptance criteria |
| Choose a system design | [architecture](skills/architecture/SKILL.md) | An ownership decision with trade-offs and a rollback plan |
| Build across the UI, API and database | [fullstack](skills/fullstack/SKILL.md) | One working feature with a verified round trip |
| Change a Next.js page or component | [frontend](skills/frontend/SKILL.md) | Accessible loading, empty, error and success states |
| Implement FastAPI endpoints or workers | [backend](skills/backend/SKILL.md) | Validated inputs, transaction ownership and API tests |
| Change a request or response | [api-contracts](skills/api-contracts/SKILL.md) | OpenAPI changes and compatible TypeScript types |
| Control who can access a resource | [authorization](skills/authorization/SKILL.md) | Permission checks and cross-tenant denial tests |
| Review login, uploads or sensitive data | [security](skills/security/SKILL.md) | Threats, controls and negative tests |
| Change tables, indexes or data in place | [database-evolution](skills/database-evolution/SKILL.md) | Compatible migration, backfill and recovery steps |
| Import and reconcile external records | [data-engineering](skills/data-engineering/SKILL.md) | Traceable sources, duplicate handling and count checks |
| Recover from job or dependency failures | [reliability](skills/reliability/SKILL.md) | Safe retries and replay tests |
| Diagnose a defect | [debugging](skills/debugging/SKILL.md) | Reproduction, root cause and regression test |
| Investigate slow requests or pages | [performance-engineering](skills/performance-engineering/SKILL.md) | Comparable before-and-after measurements |
| Add logs, metrics, traces or alerts | [observability](skills/observability/SKILL.md) | A traceable failure with sensitive fields removed |
| Evaluate or update dependencies | [dependency-governance](skills/dependency-governance/SKILL.md) | Reviewed versions, lock changes and a clean build |
| Verify a completed change | [verification](skills/verification/SKILL.md) | Acceptance criteria mapped to actual test results |
| Review a diff | [code-review](skills/code-review/SKILL.md) | Prioritized findings with file locations and impact |
| Decide whether to release | [production-readiness](skills/production-readiness/SKILL.md) | Release recommendation, remaining risks and rollback criteria |

## Build a full-stack feature

Here is a complete example for a school application. Replace the roles, rules and acceptance criteria with your own. For a small UI fix, skip the planning exercise and give the agent the change and expected behavior directly.

### Plan the feature

> Use fullstack to plan seat availability by school, academic year and grade. Parents can see published availability. School editors can change only their own school's records. Inspect existing routes, models, permissions and tests. Identify what “available” means in this project and flag any unresolved business decision. Give me a short plan without editing files.

### Implement the agreed behavior

> Implement the agreed plan. Availability is a published non-negative count, with zero distinct from unknown. Keep FastAPI responsible for authorization and writes. Follow the existing migration workflow and update the typed Next.js client. Handle loading, empty, error and stale-edit states. Test two editors making concurrent changes and an editor attempting to change another school's records. Run relevant checks locally. Do not deploy or apply migrations to shared databases.

### Verify the result

> Use verification to trace one authorized update from the UI to the database and back. Confirm that another school's editor cannot change it, a stale edit cannot overwrite it, and a failed commit never shows success. Report the exact commands, results and any untested cases.

### Review before merging

> Use code-review to inspect the current diff without editing files. Check authorization, migration compatibility, cache freshness, error handling and accessibility. For each finding give the file, impact and a way to reproduce it. Separate confirmed defects from open questions.

Before accepting the change, inspect the diff and check the evidence for each requirement. A passing frontend build alone cannot prove database rollback or permission enforcement. Use [production-readiness](skills/production-readiness/SKILL.md) for a release decision. Deployment requires separate authorization.

## Troubleshoot

| Symptom | What to check |
|---|---|
| `FileExistsError` during packaging | The packager refuses to overwrite a directory. Choose a fresh output such as `dist/workspace-v2`. |
| The agent cannot find a skill | Show hidden folders. Check for `.agents/skills/frontend/SKILL.md` directly under the application root, without an extra `workspace/` or `skills/` directory. Reopen the project. |
| A skill opens but its references are missing | Regenerate the workspace and copy the entire generated skill directory, including `references/`. |
| The same rule or skill appears twice | Check project, parent and global installations. Reconcile duplicates before removing anything. |
| Skills work locally but are missing remotely | Ensure the remote workspace contains the reviewed rules and skill folders. Local files alone are unavailable to a remote session. |
| The agent chooses the wrong workflow | Invoke the primary skill explicitly and state what it may edit, the intended result and the checks you expect. |

To update, review the new revision in the skills checkout, generate into a fresh directory, compare it with the installed copy and merge intentionally. Repeat the read-only check. Keep the previous project revision available for rollback.

## Reference material and maintenance

- Browse the [frontend index](frontend/index.md), [backend index](backend/index.md), [full-stack workflow](docs/vertical-slice.md) and [API contract](docs/api-contract.md).
- See the [compatibility policy](docs/compatibility-policy.md), [technology radar](docs/technology-radar.md) and [historical audit](docs/audit-2026-12-14.md).
- Explore the [small FastAPI demo](examples/fullstack/README.md) or the [Next.js, FastAPI and PostgreSQL fixture](examples/postgres-stack/README.md). Both use local demonstration identities. Keep those identities out of deployed applications.

If you edit this skills library, run these checks in the **skills checkout**. On Windows substitute `py -3.12` for `python3`.

```sh
python3 scripts/validate_skills.py
python3 -m unittest discover -s tests -v
```

These checks cover the library's structure, packaging and selected regressions. Run the application's own checks for application changes. For real agent behavior, use the [activation evaluation](evaluations/activation.md) and [development scenarios](evaluations/scenarios.md).

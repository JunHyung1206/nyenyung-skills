---
name: create-verification-skill
description: Create a project-local skill that launches the project's app, drives it the way a user or API client does, and captures evidence of behavior, when the user asks for a verification skill, 검증 스킬, or a scripted way to prove that the app actually works. Exclude ordinary feature work, writing or running tests alone, and one-off manual checks.
---

# Create a Verification Skill

Generate `.claude/skills/verify-<app>/` in the project so that later sessions can prove a change by running the real app instead of stopping at "build passed". Write it for an agent that has never seen the app and reads it in the middle of a task.

## Investigate the repository

Answer these from the code, build files, README, and existing tests. Ask the user only what cannot be observed.

- Surface: what a user or client touches, such as HTTP API, web UI, CLI, or worker. Pick the primary one and note the others.
- Run: the project's own start command, ports, profiles, environment variables, migrations, and seed data.
- Drive: existing harnesses first (integration tests, HTTP files, scripts), then plain `curl` for APIs, a browser for web UI, and a PTY for CLIs.
- Observe: response status and body, persisted rows, logs, files, exit codes.
- Isolate: how a run gets its own port and data store, and every port it opens, including side servers such as an embedded database. Never target a shared, staging, or production database or service. If isolation is impossible, the generated skill must say so and refuse to drive an instance it did not start.

If the checkout does not build or start, fix that or report the exact failure before generating. Steps written against a broken base are wrong. When the project has no start command at all, add only the standard minimal tooling its build expects, such as a build wrapper, and report it as a change to the project.

## Write the skill

`SKILL.md` needs frontmatter with `name: verify-<app>` and a description naming the app, its surface, and when to use it. Fill each section with commands and names from this repository; leave no placeholders.

- Launch: the exact command, the signal that the app is usable (not merely that the process answers), and the startup that works from empty data, including migrations and seed data. Bind every port the run opens to localhost. When the app offers no way to create a precondition, such as reference data, ship verification-only seed data in the skill folder and load it at launch. Seed only preconditions, never the result of the flow under test. List every runtime setting that differs from the project's default, such as a file database to allow outside reads.
- Doctor: one read-only check that this instance is ours, on the expected port and build, and worth driving. Use what the app already exposes or the artifact itself, such as a version endpoint or a jar hash; do not add app code only for this check.
- Drive: real routes, request bodies, selectors, or commands. Credentials only from the project's seed, fixture, or example config.
- Evidence: what proves the behavior and where artifacts go, outside build output and ignored by version control. Exercise the real user path, not internal setters or test-only endpoints. Capture the request and the resulting state, and confirm side effects through a second read, using the app's own read path where one exposes the effect and the data store otherwise. Mock only at boundaries production already isolates.
- Cleanup: stop only processes this run started, confirm every port it opened is closed, remove scratch data, and keep the evidence at the named location. Run build tools without background daemons where possible, and never stop shared daemons or other users' processes.
- Keep it current: when a step fails because the app changed, fix this skill in the same change.

Ship a helper script only when a step is otherwise error-prone, make it executable, and show its invocation.

## Map the main features

Inside the skill folder, create `features/README.md` with the shared preconditions and one file for each of the 3 to 5 most important user-facing flows, found from routes, commands, or docs. Each file covers what the flow is, how a user reaches it, how to drive it, the observable end state that proves it, and gotchas. Never weaken a flow to make it pass. Record the app's current behavior, including error responses, as the expected result; report behavior that looks like a product defect separately instead of fixing it here.

## Prove it before handing it over

Run the generated skill once end to end: launch, doctor, drive at least one mapped flow, capture evidence, clean up. Confirm the evidence survives cleanup. After every failed attempt, run cleanup before retrying. A skill that has never run is a draft. If you proved it in a stand-in environment, list the steps the real environment will not repeat as unverified.

Report the generated files, the flow you proved with its evidence, and what remains unverified.

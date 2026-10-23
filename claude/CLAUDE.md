# Personal working instructions

@../AGENTS.md

## Shared harness

- Personal skills in `~/.claude/skills/` link to `skills/` in the agent-harness repository that holds this file, the source shared with Codex. Read a skill's `SKILL.md` and relevant supporting files when its description matches the request. Use `/skill-name` for explicit invocation.
- For Obsidian work, use `obsidian-save` or `obsidian-recall` and read the target vault's `AGENTS.md`. The default vault is `~/Obsidian Vault`. Learn-note composition uses `note`; experience writing uses `experience-writing`; structure and wording edits use `writing-tone` within the requested editing scope. Saving finished text does not imply rewriting it.
- `project-context` deliberately shares the existing external records under `~/.codex/project-context/`; use its resolver rather than creating separate Claude records.
- In a Termy-launched Obsidian session, use `termy-obsidian-context` when the current note or selection matters. Its shared source mentions Codex, but the same `TERMY_CONTEXT_PATH` snapshot contract applies to Claude when that environment variable is provided.
- Instructions and skills do not supply Codex-only tools or connectors. Use tools actually available in this Claude session. If an image-generation workflow lacks a connected image generator, state that limitation and do not claim to have generated an image or replace a requested image artifact with code.

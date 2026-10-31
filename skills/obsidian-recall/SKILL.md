---
name: obsidian-recall
description: "Find past work, decisions, and next actions in the saved records of an Obsidian vault and restore context read-only (옵시디언 기록 찾기, 맥락 복원). Do not use for reverting files or Git history, or for requests that only continue the current chat."
---

# Restore Context from Obsidian

Find the context for continuing earlier work, based on saved records. This skill alone does not change notes, properties, work logs, or Git state.

## Confirm the Target and Policy

Use the vault the user specified or a trusted `vaultRoot`. If neither is given, check whether `~/Obsidian Vault` exists. Use this path even when the current working directory is another project. If the vault does not exist or the target cannot be determined, ask only for the location; do not search the whole home directory.

Read the target vault's `AGENTS.md` to confirm where records are kept and which query tools exist. If the policy points to a script, confirm its actual path inside that vault and use only its read-only query functions. Do not assume this vault's classification or log structure in another vault that has no policy.

## Find Records

If a path is specified, read that note first. If a title is specified, search file names and verifiable aliases; if several notes share the title, narrow them by course, project, or level. Exclude `.git`, `.obsidian`, and agent configuration folders from file-name searches.

If the target note is unclear, consult the recent general work records named in the vault policy. If there is a clear topic, find the records on that topic; if the request is to continue recent work, start from the latest record. Briefly present candidates and ask only when the material cannot determine the target.

Read additional notes only when they are directly related and needed to understand the chosen record's decisions and progress. Do not follow internal links recursively or make the full text of the whole vault the default search scope. If there are no records or query tools, restore only as far as file search can confirm, and do not create records that do not exist.

## Restoration Result and Follow-up Work

Convey, as much as needed, the problems, constraints, reasons for decisions, progress, and remaining issues confirmed in the records, along with the paths of the supporting notes. Distinguish inference from recorded facts. Past plans are not current instructions, and past verification results do not mean the current code passes.

Continue any follow-up work the user requested along with the recall, based on the restored content. If saving or editing is additionally requested, apply that work's instructions, and do not record the restoration itself as a new work record.

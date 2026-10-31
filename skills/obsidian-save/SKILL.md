---
name: obsidian-save
description: "Save the requested conversation, material, or writing to a new or existing note in an Obsidian vault (옵시디언에 저장, 노트 저장). Do not use when only a chat draft, a general file save, or vault structure cleanup is requested."
---

# Save to Obsidian

Save the content the current request permits, following the target vault's policy. This skill owns the saving procedure and does not define its own classification tables, property rules, or writing standards.

## Confirm the Target and Policy

Use the vault the user specified or a trusted `vaultRoot`. If neither is given, check whether `~/Obsidian Vault` exists. Use this path even when the current working directory is another project. If the vault does not exist or the target cannot be determined, ask only for the location; do not search the whole home directory.

Read the target vault's `AGENTS.md`. If there is no policy, follow the user's instructions and the existing format of the target folder, and do not impose this vault's classification or logging scheme on other vaults. If the policy points to a script, confirm its actual path inside that vault and use it.

## Save

Check the note the user specified first. If none is specified, read the existing notes in folders directly related to the request, and update a note that covers the same context or topic while preserving its content. Save an independent record as a new note. Do not overwrite a record that shares only the topic but differs in process, period, or judgment.

Before writing, check the current content of the file to be saved and any additional instructions for that location. For a request to save finished text as is, do not rewrite the body. Only when writing or revising is also requested, read the shared writing skill suited to that work from its path in the current session and apply it. If no such skill exists, work within the vault policy and the provided material, and do not fill in missing facts.

Once the request, an existing agreement, or the material settles the target and scope, proceed through saving. Ask only when the material cannot settle a choice that changes the meaning or the scope of what is preserved. Do not expand a save request into permission to import separate external material or to reclassify in bulk.

## Verification and Log

Reread the saved file to check the body, properties, and related links, and the source's conditions, figures, and judgment status. If the target vault's policy has a log contract, update the log that way after the note is saved successfully. Do not overwrite the saved note again because of a log failure.

When done, briefly report the actual note path and the verification result, and distinguish partial success such as a log failure. Do not create new policies, reports, or learning notes as side effects.

---
name: deferred-code-inventory
description: "List deliberately deferred work recorded in ponytail: code comments when the user asks for Ponytail debt or those marked shortcuts. Exclude general technical-debt reviews and ordinary TODO searches."
---

# Deferred Code Inventory

Find `ponytail:` comments in the requested repository or files using `rg`, excluding generated and vendored output. Inspect each match in context so prose mentioning the convention is not counted as a code marker. Do not execute repository code to collect comments.

Report each marker's file and line, the stated limitation, and the stated condition for revisiting it. If either is missing, say it is unspecified; do not invent a ceiling or infer that the code is defective solely from the marker.

Keep the result proportional to the request. A marker count describes only the inspected scope, not the repository's total technical debt. If none are found, report that no `ponytail:` comments were found in that scope.

This is a read-only inventory. Do not add or rewrite markers, assign owners, or save a ledger unless the user requests that action. A request to list these comments does not authorize a broader code audit.

# Fix Review Findings

Fix only the `높음` and `중간` issues that `review` confirmed.

- Apply each issue's proposed fix as the smallest change within the existing design system. Fix issues grouped under the same cause in the one place where the cause lives (shared component, token, shared class).
- Create new features, components, or tokens only when the proposed fix requires them. Leave parts unrelated to the issues as they are.
- Do not fix issues that require data or backend changes or a design decision; write down the reason.
- Keep a list of the fixed issues and their locations, and pass it to the next `review`. The next `review` checks whether the issues on this list are resolved and whether the fixes introduced new issues.

# Playbook: unreleased work risks

A read-only check: does this ticket **depend on** work that is not released yet, or would it **overwrite or break** it? Read by Raynor (while planning, in a ticket briefing, in the Readiness Report) and by Artanis (affected work for an eval).

**Warn only.** The result is advice. It never blocks planning or implementation. Do not check out other branches, merge, cherry-pick, or review or approve other PRs.

## Branches

- **Integration branch:** `git.base_branch` from the config (`config.md`); when empty, the repo's default branch (`gh repo view --json defaultBranchRef`).
- **Release branch:** only when the repo has one. Detect it, never assume a name: look for merged PRs whose head is the integration branch (`gh pr list --state merged --head <base> --json baseRefName --limit 20`); their base is the release branch. None found → no release branch.
- **No release branch:** use the latest release tag on the integration branch (`git describe --tags --abbrev=0 origin/<base>`) as the released point. No tags either → only open PRs count as unreleased; lower the confidence.

Fetch each branch on its own (`git fetch origin <base>`, then `git fetch origin <release>`). One combined fetch fails when either branch is missing. Check each with `git rev-parse --verify --quiet origin/<branch>`. A missing branch: say so, lower the confidence, go on with what exists.

## Steps

1. **Ticket and plan.** The key comes from the plan, the branch name, or `brief.md`. Read what the plan touches: files, APIs, contracts, behaviour. No plan yet (briefing) → use the brief and the code areas it names; lower the confidence.
2. **The ticket branch.** `git log origin/<base>..HEAD --oneline`. Commits from other tickets in it raise the risk.
3. **Unreleased on the integration branch** (when a released point exists):
   ```bash
   git log <released>..origin/<base> --oneline
   git diff <released>...origin/<base> --stat
   ```
   Map commits to ticket keys from their messages (`PROJ-123`, `#42`).
4. **Open PRs.** `gh pr list --state open --json number,title,headRefName,baseRefName,isDraft,url --limit 100`. Keep drafts (they can still land). Leave out this ticket's own PR. For each one: `gh pr diff <n> --name-only`. Take the ticket key from the title, branch, or body. `gh` fails → lower the confidence and go on with git.
5. **One unreleased set.** The commits from step 3 plus the PRs from step 4. The same ticket in both places counts once, with its larger overlap. Tracker links ("blocked by", "depends on") add evidence; they never replace git and `gh`.
6. **Two factors**, each **yes** / **no** / **unclear**:

| Factor | Question |
|--------|----------|
| **A — dependency** | Does the plan need code or behaviour that exists only in the unreleased set? |
| **B — override** | Does the plan touch the same paths or contracts, so that both changes landing together could overwrite or break each other? |

## Scores (0–5, independent)

**Confidence** — how sure the check is:
- **0** — almost no evidence (no branches, no `gh`, no plan).
- **3** — partial (some files unknown, unclear commits, `gh` or one branch missing).
- **5** — branches and `gh` worked, the plan lists its files, the overlap (or its absence) is clear.

**Risk** — how bad A and B look:
- **0** — no overlap and no dependency.
- **3** — a possible overlap or a weak dependency.
- **5** — a strong need for unreleased code, or a likely clash with other work.

Confidence 5 with risk 0 is fine; so is confidence 1 with risk 4.

## Output

**Short table** (in chat, the report, or the page):

| Work | Where | Overlap (paths or contracts) | A | B |
|------|-------|------------------------------|---|---|
| PROJ-118 | on `<base>` | `orders/export.py` | yes | no |
| #57 (draft) | open PR → `<base>` | `export_report()` signature | no | yes |

Then: **Confidence: n/5** — one-line reason. **Risk: n/5** — one-line reason. "Warn only — not a block."

**Plan section** (Raynor adds it to the plan with a minor bump; never a second plan):

```markdown
## Unreleased work risks

- **A — dependency:** yes — needs `export_report()` paging from PROJ-118 (on `<base>`, not released).
- **B — override:** yes — PR #57 changes the same signature.
- **Confidence:** 4/5 — branches and PRs read; plan lists its files.
- **Risk:** 3/5 — one dependency, one overlapping PR.
- Warn only — not a block.
```

## Actions

- Every **unreleased dependency** (A = yes) becomes a **Follow** action in `actions.md`: what we wait on (ticket or PR), who owns it, the next check. Raynor writes it; Artanis lists it in its report for Raynor.
- A strong **overlap** (B = yes) goes into the plan's `## Risks` with how to handle it (rebase order, talk to the PR owner).

## Where each reader uses it

| Reader | Use |
|--------|-----|
| Raynor, planning | The table in chat, the plan section, the Follow actions. Shown on the Plan page under **Risks**. |
| Raynor, briefing | "Related work" on the Ticket Overview page. No plan section. |
| Raynor, Readiness Report | The **Risks and rollout** row. |
| Artanis | Affected work: the key behaviours of overlapping work become regression cases in the eval. |

Never paste secrets or env values from PR bodies or commits.

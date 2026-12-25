<p align="center">
  <img src="assets/banner.svg" width="960" alt="Xelnaga Squad: you lead an expert agent team for Claude Code">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-0.5.1-5b4bc4" alt="Version 0.5.1">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-f5c542" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Claude%20Code-plugin-8b7cf6" alt="Claude Code plugin">
  <img src="https://img.shields.io/badge/python-3.9%2B-3b5bdb" alt="Python 3.9+">
</p>

<p align="center">
  <a href="https://ykh.github.io/xelnaga-squad/"><b>Website</b></a> · see how Xel works in a short interactive intro
</p>

# Lead it like your own team

**Xel** is a team of AI agents for [Claude Code](https://claude.com/claude-code), each an expert in one job: product, development, QA, code review and delivery. Give them a ticket, and they take it to an opened pull request.

You lead them like your own team: set the direction, answer their questions, add context, give feedback, approve the plan and the code, and yes, try your worst jokes on them (maybe not on Nova, the QA: Nova will find a bug in the punchline).<br>
**They do the work. You make the calls.**

**They adapt to how your team works:** your tracker, your estimate scale, your branch and commit style, even what they call you. A short setup learns it once, and a correction in plain words is remembered.

## Meet Xel

Xel is short for Xelnaga. Raynor runs in your session and starts the others.

<table align="center">
<tbody>
  <tr>
    <td align="center" valign="top" width="25%"><img src="assets/avatar-raynor.svg" width="72" height="72" alt=""><br><b>Raynor</b><br><sub>Tech Lead · plans, owns the gates, the only one who commits</sub></td>
    <td align="center" valign="top" width="25%"><img src="assets/avatar-horner.svg" width="72" height="72" alt=""><br><b>Horner</b><br><sub>Product Owner · brief and acceptance criteria</sub></td>
    <td align="center" valign="top" width="25%"><img src="assets/avatar-tychus.svg" width="72" height="72" alt=""><br><b>Tychus</b><br><sub>Developer · the only one who edits code</sub></td>
    <td align="center" valign="top" width="25%"><img src="assets/avatar-nova.svg" width="72" height="72" alt=""><br><b>Nova</b><br><sub>QA · test design, test runs, test reports</sub></td>
  </tr>
  <tr>
    <td align="center" valign="top"><img src="assets/avatar-zeratul.svg" width="72" height="72" alt=""><br><b>Zeratul</b><br><sub>Code Reviewer · read-only review, six scores</sub></td>
    <td align="center" valign="top"><img src="assets/avatar-ada.svg" width="72" height="72" alt=""><br><b>Ada</b><br><sub>Delivery Manager · Raynor's right hand: digests every loop and keeps the status pages, so Raynor stays focused</sub></td>
    <td align="center" valign="top"><img src="assets/avatar-artanis.svg" width="72" height="72" alt=""><br><b>Artanis</b><br><sub>Evaluator (optional) · old vs new build on real cases</sub></td>
    <td align="center" valign="top"><img src="assets/avatar-izsha.svg" width="72" height="72" alt=""><br><b>Izsha</b><br><sub>Your assistant · one report across all tickets</sub></td>
  </tr>
</tbody>
</table>

## What Xel does

The main jobs, and there is more.

**Before any code**

| | Job | What you get |
|---|---|---|
| <img src="assets/avatar-horner.svg" width="32" height="32" alt="Horner"> | **Refine** | Gaps found, acceptance criteria proposed, a brief you can trust |
| <img src="assets/avatar-horner.svg" width="32" height="32" alt="Horner"> | **Estimate** | Dev and QA size on your scale, with a confidence score; sent to your tracker on your yes |
| <img src="assets/avatar-zeratul.svg" width="32" height="32" alt="Zeratul"> | **Spot&nbsp;risks** | Technical, security and testing risks, and unreleased work on the same code |
| <img src="assets/avatar-raynor.svg" width="32" height="32" alt="Raynor"> | **Plan** | One page with the approach, steps, tests and assumptions, for you to approve or change |

**While building**

| | Job | What you get |
|---|---|---|
| <img src="assets/avatar-tychus.svg" width="32" height="32" alt="Tychus"> | **Build** | Clean, simple code that fits your project's conventions, with unit tests |
| <img src="assets/avatar-nova.svg" width="32" height="32" alt="Nova"> | **Test** | Unit runs and your E2E suite, with a test report each loop |
| <img src="assets/avatar-zeratul.svg" width="32" height="32" alt="Zeratul"> | **Review** | Six scores and every changed line explained; one cleanup pass over the whole diff |
| <img src="assets/avatar-raynor.svg" width="32" height="32" alt="Raynor"> | **Save&nbsp;tokens** | Each member's model and effort fitted to the task, with your yes, so you spend tokens where they matter |
| <img src="assets/avatar-ada.svg" width="32" height="32" alt="Ada"> | **Keep&nbsp;you&nbsp;posted** | Status pages, quick answers to "status?", and one digest per loop, so Raynor's context stays lean |

**Shipping**

| | Job | What you get |
|---|---|---|
| <img src="assets/avatar-raynor.svg" width="32" height="32" alt="Raynor"> | **Ship** | Commit messages and PR text you approve before anything leaves your machine |
| <img src="assets/avatar-artanis.svg" width="32" height="32" alt="Artanis"> | **Eval&nbsp;(optional)** | Old vs new build on real cases, before release |
| <img src="assets/avatar-nova.svg" width="32" height="32" alt="Nova"> | **Deploy&nbsp;check&nbsp;(optional)** | A check after the merge, and a test report for your QA team |

**Across all your tickets**

| | Job | What you get |
|---|---|---|
| <img src="assets/avatar-izsha.svg" width="32" height="32" alt="Izsha"> | **Overview** | One page with what waits for you, where each ticket stands, and what is out of sync |

## From ticket to PR

<p align="center">
  <img src="assets/flow.svg" width="960" alt="How Xel works on a ticket: you give Raynor a ticket, approve the plan at Gate 1, the team builds, tests and reviews in loops, and you approve the commit and PR at Gate 2. Ada keeps your status pages; Izsha gives you one overview across all tickets.">
</p>

| Step | What happens | Your part |
|------|--------------|-----------|
| Start | Raynor starts the members in linked side-sessions (you see them in the sidebar) | — |
| Brief | Horner writes the brief and checks every source can be read; the members raise their questions | Answer them on the **Open Actions** page |
| Plan | Raynor writes the plan and shows it on the **Plan** page | **Gate 1:** approve or change it |
| Loops | Tychus builds, Nova tests, Zeratul reviews, Horner checks every acceptance criterion | Follow **Team Status** and **Code Changes** |
| Cleanup | One cleanup pass over the whole diff, then a regression run | — |
| PR | Raynor shows every commit message and the PR text | **Gate 2:** approve the commit and PR |

You follow the work on a few **private pages** (claude.ai Artifacts): Ticket Overview, Plan, Open Actions, Code Changes, Team Status, and test reports. On **Code Changes** you can ask or comment on any change and send everything to Raynor in one press.

## Quick start

1. **Install** the plugin, then start a new session:

   ```bash
   git clone https://github.com/ykh/xelnaga-squad.git ~/xelnaga-squad
   claude plugin marketplace add ~/xelnaga-squad
   claude plugin install xelnaga@xelnaga-squad
   ```

2. **Set up** each project once (up to 7 questions, each can be skipped):

   ```text
   /xelnaga:setup
   ```

3. **Start Raynor** in the desktop app, from your project folder. Give it a ticket in plain words, in any language:

   ```text
   /xelnaga:raynor PROJ-123
   /xelnaga:raynor #42
   /xelnaga:raynor the search page times out on long queries, please fix it
   ```

   From there, just talk to Raynor as you would to your tech lead.

<details>
<summary><b>More commands</b></summary>

```text
# A short readiness report, or a ticket briefing before work
/xelnaga:raynor explain

# An eval on real cases (needs the eval_data hook)
/xelnaga:raynor eval PROJ-123

# Deploy and check (needs the deploy hook; never production)
/xelnaga:raynor deploy PROJ-123

# One overview report across all your tickets
/xelnaga:izsha
```

Ask Raynor "pages?", "status?", "actions?", or "changes?" at any time.

</details>

<details>
<summary><b>Configuration</b></summary>

`/xelnaga:setup` writes up to three JSON files: private to this project, shared with the repo, and for all your projects. With no config, Xel works on pasted tickets with no hooks. Your project's own commands plug in as **hooks** (E2E tests, deploy, eval data); a hook left empty means that step is skipped, never improvised.

</details>

Keys, file order, merge rules, and how to run the tests: **[docs/configuration.md](docs/configuration.md)**.

## Safety

- Nothing is committed, pushed, posted, or written to your tracker without your yes on the exact content.
- Commands from a repo's shared config file run only after you approve their exact text (an approved command runs as written), and Xel never fills `${VAR}` values from that file.
- Shared environments are read-only; deploys run only through your `deploy` hook, never to production.
- No secrets, tokens, or customer data on pages, in reports, or in chat; secret-looking config values are hidden.
- Xel builds and tests the repo's own code, which runs it: use it on repos you would run yourself.

## Requirements

- **The Claude desktop app** (Code tab): the members run in linked side-sessions, which only the desktop app has today.
- **claude.ai Artifacts** turned on for your account (the private pages).
- **git** and the **GitHub CLI** (`gh`), logged in.
- For Jira: the Atlassian connector. For Linear: a Linear connector (writes it does not clearly offer are drafted for you to paste).
- **Python 3.9+**, standard library only, for Xel's own helper scripts (setup, config, page builders). Your project can use any language.

## Limits

- One ticket per Raynor session; run several sessions for several tickets.
- Not supported yet: the plain CLI (no linked sessions), other editors, production releases.

## License

[MIT](LICENSE)

## Names

Xelnaga Squad is a fan project: its name and its members' names are a tribute to StarCraft, from a long-time fan of Blizzard and its games. It is a non-commercial project and is not affiliated with, endorsed by, or sponsored by Blizzard Entertainment. StarCraft and the names of its characters and races are trademarks of Blizzard Entertainment.

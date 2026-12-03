# Skill Mesh plan

## Toolkit v4 first milestone — approved preparation, build pending

The reviewed [v3 close-out and stuck-lane plan](documentation/v3-closeout-and-stuck-lane-plan.md) is the execution source for releases v3.0.5, v3.1.0 and v3.1.1. The operator approved placing this plan in the repository on 2026-12-03; no build or installation has started from it. Its numbered steps and dependencies govern this workstream. Earlier v4-program and patch-list status below is historical where it conflicts with this plan.

## v4 program - started 2026-11-13

**Status: STARTED as a planning record. Nothing is built, and no v4 step can be dispatched until its
workstream has its own reviewed plan.** On 2026-11-13 the operator directed that the v3 follow-ups start
v4 work rather than form a v3.1 queue (relayed by the coding-root rollout window). This section owns v4
execution status, as the v3 program section below does for v3.

**Direction.** Approved work is queued and runs without the operator starting each stage. Route advice
and plan approval work today. An outcome queue and an isolated builder VM are being built now; the VM is
the current focus. A scheduler, a question-routing coordinator, automatic reporting and live dashboards
are planned. This is the public statement on github.com/aberson, "Where it's heading".

**Scope source:** `<coding-root>/docs/skill-mesh-3-review/v3-v4-split-proposal-2026-11-12.md`, section
"What moves to v4". The cross-project contracts are in `<coding-root>/documentation/system-workflow-plan.md`
(R21 to R25).

| ID | Workstream | Contract owner | Where it stands |
|---|---|---|---|
| V4-1 | The driver, which runs skill changes in rounds, and its pilot | skill-mesh | Plan drafted and reviewed: `<coding-root>/docs/skill-mesh-3-review/driver-plan-2026-11-12.md` (17 steps). The pilot must be picked again, because v3 did the user-fermize promotion and the shakedown fold by hand. The operator's answers to BQ3 (items 10 to 12) apply. |
| V4-2 | The optimization loop, measured model pins, and the tier skills folded into the pin path | switchboard and measure-twice; skill-mesh reads the pins | No plan yet. memory-distill stays the optimization pilot. |
| V4-3 | Hand approved plans to swarm-forge (R21 to R24): the execution queue formalized from you-asked-for-it's queue skills, and user-pm handing approved work on | swarm-forge, its own project, for admission and running (R03, R04, R23); Skill Mesh master for route policy and the hand-off (R21) | No plan yet. Operator, 2026-11-13: swarm-forge stays its own project. In the v4 pipeline it is the optimization and deployment step: it receives approved plans and works on them as time, credits and RAM allow. Skill Mesh's part is the hand-off, not absorbing Forge. |
| V4-4 | Firstmate-style central and per-project coordinators | workflow plan (a candidate, not adopted) | No plan yet. |
| V4-5 | Observatory's lane board (R25) and derived views, including dev-observatory reading user-pm `--json` | Observatory and Toolkit, outside skill-mesh | skill-mesh's part is to keep user-pm `--json` additive. |
| V4-6 | The catalog create-and-delete rail (`/skill-crud`) and the held catalog-safety issues | skill-mesh Phase CL ([master plan](docs/plans/master_plan.md), "Catalog lifecycle (CL)") | Started 2026-11-13 by the operator ("a solid activity to do; go for it"), as lane `catalog-safety`. Step 110 is DONE at `c350102`. Steps 111 to 117 (#169 to #175) and the attended Step 118 (#176) are open, as are #182, #192 and #193. The lane first re-checks the September plan against the v3 catalog. |
| V4-7 | Remove the GPT adapters | skill-mesh | Due one release after v3.0.0, which carried the deprecation note (D5). |
| V4-8 | v3 follow-ups folded into v4 | skill-mesh | Catalog gate Steps 1 to 7 and 9 to 11 (#245 to #255). user-pm Steps 17 and 18 (#242, #243): Step 17's second condition is met (user-fermize has a Claude adapter, `8b9b239`, and is installed); a real `user-dr` register is still missing. Phase WF (#196 to #204). |
| V4-9 | Codex host qualification findings (2026-11-13, from the coding-root system-revamp window; Q0 guest qualification, Codex 0.162 under MXC) | skill-mesh build-phase core and Codex provider docs | **F1:** build-phase's "Non-mutating host acceptance probe" assumes a temp folder shared across the parent's separate commands. Step 5 tampers with the sidecar and step 6 checks it is gone, but under Codex MXC each sandboxed command gets its own private temp, deleted at exit, so the probe cannot PASS. Q0 discloses a shared temp: decide whether that disclosure counts as substitution, and whether the Codex adapter names the requirement. **F3:** Codex 0.162 needs `multi_agent_v2`, and by default an app-server daemon can serve sessions from an unpinned, self-updating build. For pinned-builder qualification, name `--no-daemon`, `daemon_auto_start=false` and `check_for_update_on_startup=false` in the provider docs. |
| V4-10 | The core companion: one install brings Skill Mesh plus the utilities its skills and hooks actually call, each kept in its own repository and pinned to a tested tag | skill-mesh (manifest, installer, contract tests, README); each member repository for its own packaging, tag and hook; coding-root for the advisory-call convention | Plan: [`documentation/core-companion-plan.md`](documentation/core-companion-plan.md) (21 steps; drafted 2026-11-17, plan-review and plan-wrap READY 2026-11-18; operator approved the redline as written 2026-11-18). Operator decisions 2026-11-18: CC-D10..CC-D14. Operator decisions 2026-11-17 (relayed by central): companion is a distribution layer, not a merge (P-7 and D3 stand); membership rule; PATH-first tool resolution; P3 reworded; hooks ship in v1; switchboard moves to its own public repository. Research: `<coding-root>/docs/research/core-companion-2026-11-17.html`. This is a new workstream, not the re-entry of parked Phase PROD; PROD's surviving lessons apply, its old Steps 2-7 do not. |

**Done in this change:** the stale v2 and Copilot wording in `documentation/skill-reference.md` and
`documentation/v2-installation.md`, and `/user-dr` in the routing diagram's decide box.

**Open for the operator:**
- Choose the first v4 workstream to plan.

## Patch fix list - opened 2026-11-13

Fixes small or urgent enough for a patch release. v3.0.1 shipped P1 and v3.0.2 shipped F5. Open: F6 (safety, first), F4, F2, and the lane follow-ups P2 to P4 (added 2026-11-13 from Passing Notes requests). Findings F2, F4, F5 and F6 came from the coding-root
hook-enforcement and system-revamp windows. F1 and F3 are v4 work (V4-9).

| ID | Fix | Where | Why now |
|---|---|---|---|
| P1 | **DONE in v3.0.1.** Install the merged `user-pm --lanes` change (`43869be`) | release and install, Claude and Codex profiles | Shipped and installed 2026-11-13 |
| F6 | Add a SAFETY block to the build-step and review-deep agent prompts, including review-deep lenses that "may run experiments": no `-Credential`, `Read-Host` or other prompt sources; every configured path under Temp; nothing at a drive root | `skills/build-step/core.md`, `skills/review-deep/core.md` and its lens prompts | Seen live: a developer ran `Remove-Item -Credential`, which opened a desktop credential prompt, and a reviewer created a folder at a drive root |
| F4 | The build-step and build-phase Codex adapters cite `config/model-tier-map.json`, which the installed Codex profile does not ship. Checked 2026-11-13: no such file under the installed Codex skills | `skills/build-step/providers/codex.md:10`, `skills/build-phase/providers/codex.md:8` | A Codex session is told to resolve tiers from a file it cannot read. Related: #182 |
| F2 | Carry the earlier Windows finding into the Codex provider adapter: an `exec_command` service without a tty prints its ready line and then exits (codex-deep-review-bounded-resumption, 2026-09-23) | the Codex provider docs or adapter | A known failure mode is missing from the adapter that needs it |
| F5 | **DONE, shipped and installed in v3.0.2 (2026-11-13).** Operator decision: only a Block fails a review round, and Nits are advisory. Medium-severity bugs and missed implied edge cases moved up to Block. Applied to review-deep (core, aggregator, Codex adapter, evals, gold sample), review-gauntlet and build-step. Independent reviews of `4cdffa3` and `c088f4a` both APPROVED. | `skills/review-deep/**`, `skills/review-gauntlet/core.md`, `skills/build-step/core.md` | Unblocks hook-enforcement Phase HE Step 2 once v3.0.2 is installed |
| P2 | When `/user-pm --lanes` runs in the main lane's own window, end with one line (approve, and say which lanes to open) instead of the paste block meant for another window. Found on the first real `--lanes` run, in the coding root | `skills/user-pm/core.md` (`--lanes` close) and its lanes test | The operator was confused about where to paste the block |
| P3 | **REWORDED 2026-11-17 (operator, via central): no catalog CREATEs.** `lane-open`, `lane-close`, `lane-handoff` and `lane-status` stay in the passing-notes repository, which owns their source, build and ledgered installer (its README: "not part of the Skill Mesh catalog", operator decision 2026-11-13). Skill Mesh lists them in the core-companion manifest instead, and the companion installer runs passing-notes' own skill installer (V4-10, plan Step 7). | `config/companions.json` (V4-10), not `config/skill-manifest.json` | Settles the same-day conflict between passing-notes' README (2026-11-13 11:57) and this row's original text (2026-11-13 22:57). No lifecycle exception is needed. |
| P4 | In `session-wrap`, add a lane-scoped git step (clear-next and end-window) so other lanes' edits stop downgrading every close to ask-first. Add an advisory lane reminder in `session-wrap --end` and in `user-wrap`'s WRAP & CLOSE when the window has an active lane card. Design approved by the operator 2026-11-13, relayed by the passing-notes maintainer | `skills/session-wrap/core.md`, `skills/user-wrap/core.md` | `lane-close` calls `session-wrap --end`; in repositories with several active lanes, every close is downgraded today |

## Release v3.0.2 - reviews fail only on a Block (2026-11-13)

Released from `0872fb8`: tag `v3.0.2`, with `origin/main` fast-forwarded from `4744319`. The archive
`skill-mesh-v3.0.2.zip` holds 1,254 files and has SHA-256
`760dc21b8a5866754cee5593c13de0b82aab1510693fa144b01fe71a1b42a735`; a re-download from the GitHub release
matched it. Its `CHECKSUMS.txt` covers 407 `dist/` files (Claude 137, Codex 135, GPT 135). The catalog is
unchanged.

v3.0.2 carries the Nit policy (patch fix list F5, merge `2d334ae`). In review-deep, review-gauntlet and
build-step, only a Block fails a review round, and Nits are advisory. Medium-severity bugs and missed
implied edge cases are now Blocks.

Gate on `0872fb8`:

- `python tools/change_pack.py --rc-report`: 677 passed. `tests/router`: 66 passed, 1 skipped.
- The staged package-integrity run inside `release.ps1 -Provider all`: 654 passed, 3 skipped.
- The full repository-root sweep, run in the background after install on `0872fb8`: **2526 passed, 2 skipped in
  1 h 06 min 53 s, exit 0**. Its worktree was removed afterwards.

Installed from the downloaded zip, without `-Force`: Claude (137 files) and Codex (135 files). The
installed-equals-released check passed: 137 of 137 and 135 of 135 files are identical, with 0 missing, and
each ledger owns exactly the released set. Its planted-defect check went red as expected first. Evidence:
`<coding-root>/docs/skill-mesh-3-review/builds/release-v3.0.2/`.

## Release v3.0.1 - user-pm opens lanes (2026-11-13)

Released from `3b74b0a`: tag `v3.0.1`, with `origin/main` fast-forwarded from `5a6b088`. The archive
`skill-mesh-v3.0.1.zip` holds 1,254 files and has SHA-256
`8edf024cfa386805ea2d008ecb70e0fedf61e8a63628fa3b392ead41b26315a0`; a re-download from the GitHub release
matched it. Its `CHECKSUMS.txt` covers 407 `dist/` files (Claude 137, Codex 135, GPT 135). The catalog is
unchanged from v3.0.0.

v3.0.1 carries the `user-pm --lanes` close (`43869be`) and documentation. By operator decision
(2026-11-13), the GPT profile ships unchanged one more time, and its deprecation notice now says it is
removed in v4 (V4-7).

Gate, under the adopted testing rule, on `3b74b0a`:

- `python tools/change_pack.py --rc-report`: 677 passed. `tests/router`: 66 passed, 1 skipped.
- The staged package-integrity run inside `release.ps1 -Provider all`: 654 passed, 3 skipped.
- The full repository-root sweep, run in the background after install on `3b74b0a`: **2517 passed, 2 skipped in
  1 h 10 min 34 s, exit 0**. Its worktree was removed afterwards.

Installed from the downloaded zip, without `-Force`: Claude into the coding root (137 files) and Codex into
the user home (135 files). The installed-equals-released check passed: Claude 137 of 137 and Codex 135 of
135 files are identical to the released `dist/`, with 0 differing, 0 missing, and each ledger owning exactly
the released set. Its planted-defect check went red as expected first. Evidence:
`<coding-root>/docs/skill-mesh-3-review/builds/release-v3.0.1/`.

## Release v3.0.0 - catalog cleanup, user-pm revamp, tests sized to the change (2026-11-13)

Released from `b67ee86`: tag `v3.0.0`, with `origin/main` fast-forwarded from `1fecb8c`. The archive
`skill-mesh-v3.0.0.zip` holds 1,254 files and has SHA-256
`4ad16672dca9235bbcc140b952774fbc263c86426908a5c4869760434fa74a64`. Its `CHECKSUMS.txt` covers 407 `dist/` files
(Claude 137, Codex 135, GPT 135). Catalog: 50 skills, 48 portable and 2 Claude-only. GitHub Copilot (GPT) is
deprecated; this is the last release that ships the GPT profile.

Gate evidence, an operator-approved named set for this release (release plan Open item 1), on `b67ee86`:

- `python tools/change_pack.py --roster --rc-report`: 678 passed.
- `tests/package-integrity`: 657 passed. `tests/router`: 66 passed, 1 skipped.
- The staged package-integrity run inside `release.ps1 -Provider all`: 654 passed, 3 skipped.
- The full repository-root `python -m pytest` did not run before publication; it is INCOMPLETE. Catalog cleanup
  Step 19's full run was stopped by operator decision. Under the adopted testing rule the one full sweep runs on
  the release tree after install, in the background (guard plan Step 14).
- Independent reviews: the package (release Step 8) PASS, 0 blocking; every v3 row's review is listed in the
  release entry check.

Installed from the staged `dist/` into the coding root's Claude profile (137 files) and the user home's Codex
profile (135 files), without `-Force`. The GPT profile was not reinstalled. Installed-equals-released (release
Step 11): after the known-garbage anchors went red as expected, Claude 137 of 137 and Codex 135 of 135 files are
identical to an independent rebuild at the tag; 0 differ, 0 missing, 0 real extras, 0 retired-skill leftovers;
each ledger owns exactly the released set. Evidence: `<coding-root>/docs/skill-mesh-3-review/builds/release-v3.0.0/`.

## Maintenance - user-build-route rebased onto v2.0.4 (2026-11-12)

The `user-build-route` CREATE and `plan-expedite` UPDATE recorded below (2026-10-31
and 2026-11-01) were written in a checkout that predates v2.0.3 and v2.0.4 and were
never committed. As the operator directed, they were rebased onto `origin/main`
(`2f451d5`) in an isolated worktree. The original checkout was left untouched, and a
frozen copy of the work, with SHA-256 hashes, was kept outside the repository.

The hand-written sources applied unchanged; the three new provider adapters were
normalized to LF. The generator rosters gained `user-build-route` beside
`code-consigliere` and `user-dr`, and `python tools/gen_manifest.py` regenerated the
three catalog artifacts. The catalog is 60 skills: 57 portable and 3 provider-native.
Codex catalog headroom is 421 characters. The 2026-10-31 entry's statement that the
manifest writer now produces all three artifacts is superseded: v2.0.3 already
supplied that writer, and this change keeps only its own LF output.

Gate evidence, each suite run on its own:

- `tests/package-integrity`: 698 passed, 1 failed. The failure was an artifact of
  the rebase: unmerged index entries the source-authority check refuses. After the
  resolved files were staged, that test file passed (34 passed).
- `tests/router`: 63 passed, 1 skipped.
- `tests/distributions/test_distributions.py`: 176 passed.
- `tests/telemetry`: 5 passed.

`tests/smoke`, `tests/release` and `release.ps1`'s staged package checks were not run
before this record. The full repository-root suite was not run and is INCOMPLETE.
Which gate this content-only catalog change needs is the operator's choice. No
numbered step is advanced; nothing is installed, pushed or released.

## Maintenance - user-dr (2026-11-11)

The operator requested a new portable decision-register skill on 2026-11-09:
"let's make it a high level skill in dev/skill-mesh called "user-dr", it should
be general enough to use in all projects." On 2026-11-11 they authorized building
it in an isolated worktree from `origin/main` while the original checkout stays
dirty, shortening other portable skills' descriptions by about 300 characters to
restore Codex catalog headroom, and releasing and installing it as v2.0.4.

`user-dr` builds a plain-language register of open and decided items, groups it
by theme, analyses theme-answer consequences and conflicts, and records answers.
It has all three provider adapters, a workflow diagram, and no package resources.
Twenty-one other descriptions were shortened; none belongs to a provider-native
or release-report skill. Codex catalog headroom is 577 characters. This scoped
CREATE does not complete Phase CL Step 111 or authorize other catalog changes. No
numbered step is advanced.

## Release v2.0.4 - user-dr (2026-11-11)

Released from `2ae2661`: tag `v2.0.4`, with `origin/main` fast-forwarded from
`dcfe927`. The archive `skill-mesh-v2.0.4.zip` holds 1,324 files and has SHA-256
`d06fde86b7adff6b6a2e3c6ea5af8d1d0d44a288d96761c7d141fca471f9877d`. Its
`CHECKSUMS.txt` covers 455 `dist/` files.

Gate evidence, accepted by the operator for this release only:

- The repo-root `python -m pytest` was stopped by the operator after about 80
  minutes, at 690 passed, 1 skipped and 0 failed of 2,156 collected. It is
  recorded as incomplete.
- In its place the operator accepted three runs:
  - `tests/distributions/test_distributions.py`, `tests/smoke` and
    `tests/release`: 229 passed, in 5:02:06.
  - `tests/router` and `tests/telemetry`: 68 passed, 1 skipped.
  - The staged package-integrity run inside `release.ps1 -Provider all`: 696
    passed, 3 skipped.
- This is not a repository-wide gate change. Scoping the gate to the kind of
  change is captured as a seed, not decided.

Installed from the staged `dist/` into the coding root's Claude and GPT profiles
(161 and 147 files) and the user home's Codex profile (147 files). Every file in
each released profile is present and byte-identical after install. No
real-project trial of `user-dr` has run yet.
## Maintenance - capability-aware routing (2026-11-01)

The operator authorized the seed repair using Opus workers. `user-build-route`
now checks execution compatibility separately from workload fit; `plan-expedite`
checks constraints before mutations and emits destination-appropriate,
qualification-first continuations when runtime support is unknown. Recovery
preserves original deadlines, review obligations and the host's blocked audit;
stale saved or rendered continuations are explicitly invalidated.

The [repair record](documentation/capability-aware-routing-repair.md) owns the
scope, independent Opus review, generated-profile behavioral observations and
limitations. All three distributions built; 97 focused tests passed. Validation
uses a disposable installed profile. No numbered step is advanced, daily profile
updated, commit or push made, or full repository-root DONE gate claimed.

## Maintenance - user-build-route (2026-10-31)

Added a recommendation-only routing skill for the core pipeline, bounded goals
and direct tasks, with all three provider adapters. The operator authorized a
scoped catalog exception including inventory generation: the manifest writer now
reuses the existing pure inventory builder to produce all three artifacts. This
is not completion of Phase CL Step 111 and does not authorize other catalog changes.

The [validation record](documentation/user-build-route-validation.md) owns the
request, manual routing examples, checks and limitations. No numbered step is
advanced; no installed profile is changed. All three profiles built. The initial
catalog run had 693 passes and two failures; both repairs passed in the 117-test
focused rerun. Final lifecycle checks passed 44 tests and distribution checks
passed 3. The full repository-root suite was not run.

## Step 153 accepted under scoped closeout exception (2026-09-24)

Step 153/#219 is **DONE under operator-approved LH-E1**, recorded in the
[execution record](documentation/mistake-capture-step153-completion.md). The
[completion checkpoint](documentation/findings/mistake-capture-closure-2026-09-23.md)
preserves all historical results. Round 7 passed all six independent lenses. The
narrow stale Phase CD test repair at `6018cb1` then passed 35 contract tests in
2.09 seconds and one fresh Terra closing review. Executable feature logic and
packaged inputs remain unchanged from the reviewed candidate `ab8284c`.

The earlier 3-hour-10-minute root suite remains **failed/incomplete**: 1,657 pass
markers and two failures, not a completed suite summary. LH-E1 accepts the recorded
focused evidence and limitations for this landing; no root-suite retry or blanket
gate change occurred. The Git metadata trust boundary remains operator-controlled.
Step 154/#220 remains pending attended acceptance; no daily profile was changed.
The operator selected Baseline releases as the next track after this closeout;
its preserved candidate must be reconciled before any new release qualification.

## Revised proposal — context continuity and learning (2026-09-19)

**Objective:** reduce context loss and repeated mistakes, then automatically trial
candidate skill changes in isolation before review. The operator selected those
priorities and accepted the smaller-project/adversarial rescope.
The [revised plan](documentation/context-learning-plan.md) and
[proposal publication 2](documentation/context-learning-proposal.html) separate
existing M1 resume work, capture/harvest, qualified isolated trials, independent
Python tooling, and optional section history/Observatory visibility. First new
value is capture/harvest: an estimated 1–2 active workdays plus required gates.
The proposed queue preserves M1/AP; no implementation is started here. The old
Steps 132–138 and 9–17-day chain are withdrawn, not an execution reservation.
Prepare only the selected repository-scoped slice before issue synchronization.
Current gates, installations, issue dispositions and preserved builds are unchanged.

### Project 2 preparation — explicit mistake capture (2026-09-19)

The operator asked to get started with the accepted smaller plan. The
[Phase LH executable slice](documentation/mistake-capture-plan.md) reserves
Steps **153–154** after checking 29 worktrees and the existing BR 147–152 range.
One implementation step adds explicit capture and unchanged-HEAD harvesting;
one attended step observes the generated skill in Codex. The
[slice proposal](documentation/mistake-capture-proposal.html) records the new
implementation defaults. Preparation proceeds while the accepted M1/AP queue is
preserved. On 2026-09-21, the operator moved Step 153 forward on the
already-declared Claude Code deep-review route: a fresh Claude preflight must
qualify that route before implementation starts. Codex is not a fallback; its
separate Phase CD result below now qualifies one observed Codex nested route;
each consumer still needs its own capability preflight.
Plan-review and plan-wrap passed. Tracking is Phase LH #218, Step 153/#219 and
Step 154/#220, all open; see the
[preparation receipt](documentation/findings/mistake-capture-preparation-2026-09-19.md).

### Phase CD preparation — qualified Codex deep-review unblock (2026-09-19)

The operator requested a Codex-native route so Phase LH Step 153 can remain on its
required deep-review lane instead of waiting for the unavailable Claude quota. The
[Phase CD plan](documentation/codex-deep-review-unblock-plan.md) is the separate
reviewed restoration plan DS-D3 requires: it reserves Step **155** (source mapping,
#222) and Step **156** (disposable installed-host proof, #223), under umbrella #221.
Step **155 source is accepted under the scoped CD-D5 exception** at `2e7f325`.
Its 17 non-plan files match reviewed `4a967f0` exactly. This does not assert a
signed source-workflow PASS; the prior run's terminal receipt remains stopped.
The operator originally stopped this run on 2026-09-23 after
independent code review passed in amended round 2/3 and focused checks passed.
The single full-root test run was operator-stopped after **101.7 minutes**, with
27% last reported progress; the gate is **incomplete**, with no passing or failing
test verdict. Reviewed commit `4a967f0` is preserved on the
[paused candidate branch](https://github.com/aberson/skill-mesh/tree/paused/cd155-operator-stop-20260923) and in its local worktree.
The prior exhausted 3/3 attempt remains preserved. Step **156 is DONE** for the
observed code-only nested route on this Codex collaboration host. After the first
launch failed on closed stdin, the operator explicitly authorized Sol/Terra to
continue with `tty: true`. The corrected launch and native capability probes
passed; two fixture tests and all six fresh independent lenses passed; the
installed reducer passed and the actual parent authenticated ADVANCE. The real
profile now has 129 owned files matching the ledger and frozen qualified bytes.

The 22:14:30 UTC work deadline interrupted the combined installation command, so
its exit code is unknown. Post-interruption closeout independently verified all
129 files at 22:15:47 UTC and retired the completed transaction's duplicate
recovery record at 22:21:23 UTC, preserving a private copy. No installer rerun,
repository suite or new review cycle followed. Services and the disposable tree
were cleaned. The [receipt](documentation/findings/codex-deep-review-bounded-resumption-2026-09-23.md)
records the exact audit/manifest identities, deadline and later cleanup times.
The historical full suite remains INCOMPLETE/deferred. Agent Advocate's separately
authorized preserved-candidate resume is now underway with its own time bounds.

On 2026-09-23, the operator requested this recurring prerequisite
be fixed before continuing Agent Advocate. The Phase CD amendment also covers
the verified missing installed code-lane resources, capacity-aware batches of
six independent reviewers, and normal profile refresh after native proof. It
keeps the existing issue/step identities and does not start the broader backlog.
The amendment's [technical review](documentation/findings/codex-deep-review-unblock-plan-review-2026-09-23.md)
and [wrap](documentation/findings/codex-deep-review-unblock-plan-wrap-2026-09-23.md)
supersede the September 19 reports for future execution; those earlier receipts remain history.
This preparation does not alter the historical DS-D3 record, does not claim ordinary
Codex support, and does not change Phase LH's capture/harvest interface. Step 156
remains the required native proof before Phase LH may use the generated Codex
`build-phase -> build-step --reviewers deep -> review-deep` route. It is not a
dependency of the separately qualified Claude Code route selected for Step 153;
that route must perform its own fresh capability preflight and may not downgrade
or self-grade if the deep lane is unavailable.

## Maintenance — build retry budget (2026-09-14)

The operator requested more room for unattended repairs. The default in
`skills/build-step/core.md` is now ten total developer-reviewer rounds, including
the initial implementation. `skills/user-debug/core.md` delegates without a limit
unless the operator supplies one. The re-scope diagnosis applies to the next
available round, including patterns first encountered later in a run.

Explicit plan limits, enclosing deadlines, quality gates and repeated-defect audits
remain binding. Resume preserves the consumed rounds and resolved limit; changing
the default does not reopen an exhausted run or override a plan's `--max-iter 3`.

Validation: `python -m pytest tests/package-integrity` reported **420 passed in
73.74 seconds**, and `tools/build-distributions.ps1 -Provider all` built all three
profiles. Both updated Codex packages passed the skill validator. The normal
installer refreshed the Codex profile; all 125 installed files matched the generated
distribution, and both changed cores matched their recorded ownership hashes.
The full repository-root suite was not run for this maintenance change; no numbered
M1 or Phase CL step is advanced by this validation.

## Queued maintenance — user-afterparty effectiveness (2026-09-17)

**Objective:** report attributable hygiene outcomes, carry unresolved findings,
surface capability limits early, and size only plausible orphan worktrees.
The [feature plan](documentation/user-afterparty-effectiveness-plan.md) reserves
Steps **130–131**: implementation (#216), then installed Codex acceptance (#217),
under umbrella #215. Both are TODO. Issue synchronization is complete; execution
has not started. This is a separate queued feature and does not advance or resume
the M1 work below.

Planning checks: [technical review](documentation/findings/user-afterparty-effectiveness-plan-review-2026-09-17.md)
has no unresolved findings; [plan-wrap](documentation/findings/user-afterparty-effectiveness-plan-wrap-2026-09-17.md)
is READY. [Proposal publication 3](documentation/user-afterparty-effectiveness-proposal.html)
records operator choices and agent defaults.

The [preparation receipt](documentation/findings/user-afterparty-effectiveness-expedite-2026-09-17.md)
records issue mapping and the Step 130-only automated handoff. The implementation
and full test gate are pending; Step 131 remains attended acceptance.

## Codex ordinary build milestone (approved 2026-09-09; clarified 2026-09-10)

**Objective:** installed Codex completes a real ordinary full-review build with
runtime evidence, verified failure/correction handling and fresh-session resume.
The operator approved this smaller first milestone (P4). Deep review and Claude
acceptance are deferred; the broader two-host commitment remains unfinished.
The operator's P5 clarification requires shared workflow obligations and valid
outcomes, while allowing different model outputs and findings. Prescribed bug
discovery is removed as an M1 completion threshold; functional failures and
unresolved blocking findings still prevent advancement.

**Authority and tracking:** `documentation/codex-ordinary-build-milestone-plan.md`
controls M1, under Phase WF #196. Its order is 126 (#199), 127 (#204), 128 (#200),
then live Codex acceptance 129 (#201). The previous
`documentation/codex-deep-review-restoration-plan.md` is retained as the deferred
broader specification. Its old launch instructions and readiness reports are
superseded for M1. Steps 120/#197, 121/#198 and 125/#202 remain deferred.

**Status snapshot (2026-09-10 18:04 UTC):** Step 126 remains unfinished at iteration 3/3.
The previous native controller has stopped at its checkpoint reserve with
`window_ended_with_gate_preserved_and_checkpoint`; its eight-hour deadline was
not extended. The original candidate and detached test process are preserved.
No M1 implementation step is DONE. The repaired installed profile at `25b54a5`
remains certified; that certificate is not C1-C6 workflow acceptance.

**Plan readiness / adoption:** publication 4 is explicitly approved; final
plan-wrap is READY. This documentation publication adopts the reviewed amendment
after the old controller's terminal state, processes, checkpoint and Git were
reconciled. The approved controlling plan and HTML are unchanged from `62aa60a`.
The original publication-3 and publication-4 views remain immutable approval
records. See `documentation/findings/codex-m1-publication-4-approval-2026-09-10.md`,
`documentation/findings/codex-m1-approved-plan-wrap-2026-09-10.md` and the adoption
record `documentation/findings/codex-m1-coordinator-continuation-2026-09-10.md`.

**Current authorization:** the operator explicitly authorized
`plan-wrap -> repo-sync -> build-phase` as coordinator. This permits one fresh
bounded continuation after adoption and completion of the preserved gate. It
does not extend the old run, reset Step 126's iterations or authorize repeated
automatic restarts. Fresh native qualification must pass before implementation
continues; the old parent's private authority is never restored from a checkpoint.

**Issue mapping:** 126/#199, 127/#204, 128/#200 and 129/#201 under umbrella #196.
All five M1 issue links are refreshed to this adopted publication before dispatch.
#197/#198/#202 remain open and deferred; #203 covers completed planning only.

**Preserved execution evidence:** original M1 synchronization was `5bd5e57`,
followed by the reviewed main publication `b8acf82924cc3166a078cc50caa26b08d1135321`.
The old native parent was `01a08aca-d904-7d81-9d5a-ded248a8a719`; its durable
checkpoint remains in `.claude/task-state/sessions/` in the main checkout.
The preserved proposal-worktree run is
`.build-step/m1-private-reference-20260910T100700Z/`; its 143-input manifest SHA256
is `b69550499a74f567777c954dcc5a4aa56828a7fb45a8132621c4f120580b5871`.
`coordinator-run/qualification-result.json` records its actual passing native
qualification. Earlier failed diagnostics remain failures and historical evidence.

The original baseline root gate passed at `b8acf829`: 1636 passed, 1 skipped in
12612.58 seconds, exit 0. The original third candidate remains
`c2f4298a1d45a1356b77b6b81c62cc993347bf87`, tree
`c524da578d080d04571ce49bd6709063b0218175`. Its root gate started 16:29:37 UTC;
the measured gate phase at this snapshot is `running`. Gate receipts
are under `coordinator-run/gate-step-126-iteration-3-candidate/`. Read its actual
terminal sentinels before continuation; this dated snapshot is not a PASS.

**Next:** after the preserved gate finishes successfully, a separately reviewed,
single-use continuation performs fresh native qualification, then resumes 126 at
iteration 3. Integrate the unchanged candidate with the adopted documentation in
a new worktree, reconcile the sole `plan.md` status-note overlap and verify all
13 non-status candidate blobs are unchanged. Any required source fix leaves 126
BLOCKED; there is no fourth development iteration. New baseline/candidate trees
receive their own serial root gates, followed by five independent code reviews,
normal integration and distinct post-merge/after-step gates before DONE. Continue
127/128 only after genuine advancement. Step 129 remains pending live acceptance.

The deferred launch waits at most six hours for the old gate and launches once.
The new native invocation has its own finite eight-hour window, including a
qualification limited to 20 minutes. No model window runs while merely waiting
for the old gate. Exact launch, source, approval, process and checkpoint bindings
remain in private records; absolute local paths are not public documentation.

Claude Step 111, the unmerged Claude handoff and consumer builds remain parked.
Claude handoff reconciliation still gates Claude activation; it no longer gates
M1 Codex acceptance. No numbered workflow implementation is marked DONE here.

## Current state (descope-2026-09)

**Authority:** `documentation/descope-2026-09.md` (operator-approved 2026-09-05, landed on main
at `4fd75c7`) is the active execution authority; it supersedes
`documentation/phase-prod-rd-first-course-correction.md`. Where it is silent, standing repo rules
apply unchanged. Instruction prose elsewhere in this file predates the descope and is history —
see the superseded-instruction banner below the Progress table.

**Three tracks:**

- **Track A — codex adapter honesty.** #165 (the codex capability-claims honesty sweep) folds
  into Phase CL as one small batched step (DS-D7(e)); because review-gauntlet is a representative
  skill, the release-candidate report is regenerated in the same change that edits it.
- **Track B — RD-lite, then the CRUD rail.** RD-lite (DS-D3, tracked on the re-scoped #177)
  restores the review-deep calibration corpus and in-repo calibration in one build-step,
  DONE-gated by the full repo-root pytest. Then Phase CL Steps 110–117 (#168–#175) build the
  CRUD rail with `--reviewers code` per DS-D7(a). Codex review-deep stays a KNOWN GAP — an
  honest fail-closed `required_tool_missing` halt; see `documentation/troubleshooting.md`.
- **Track C — production/development split, parked (kept, not killed).** Per DS-D5 the Phase
  PROD MVP replan obligation is cut (#183 closed); the landed declarative Step 1 (#184 at
  `2e8e4f3`) stays on main as the seed and `tests/production-toolchain` runs in every DONE gate.
  Track C re-enters after S9 by a fresh operator decision.

**Descope execution status (S1–S9, as of 2026-09-06 00:20):** the freeze is lifted. S1 (record
landed, `4fd75c7`), S2 (freeze lift per DS-D2), S3 (worktree rescue: 6 rescue branches
local-only per DS-D11, 14 worktrees removed), S5 (the DS-D10 issue sweep — 41 closed, 3 parked
— plus the known-gap notes and this status rewrite), and S6 (Phase CL amendment per DS-D7,
plan-review + plan-wrap READY, landed `39b9f44`) are DONE. **S7 status (2026-09-08, updated 14:20):** pre-rail Step 119 (#165) is DONE at `a7055d2` (54-adapter
honesty sweep; certified gate 1593 passed / 1 skipped at `a0ec126`). **Step 110 (#168) is DONE at
`c350102`**: certified by the repo-root gate at that exact HEAD (1636 passed / 1 skipped, exit 0,
2:33:57 — see the baseline owner), `main` fast-forwarded to it, #168 closed with the evidence. It
landed under the two decisions recorded on that issue: LOCKED_CLAIMS verbatim pinning (2026-09-07)
and the operator-approved adoption of `markdown-it-py` as a test-only dependency on the PyYAML
precedent (2026-09-08; loud named failure when absent, never a skip), after ten review rounds
replaced the hand-rolled markdown scanner with a real CommonMark parser. Step 111 (#169) is next
and carries a plan-Files correction posted on its issue; Steps 112–117 queue behind it (linear
chain). Nothing merges except through green gates.

**S4 is DONE (2026-09-06):**
RD-lite merged at `8a1b501` and certified by the full repo-root DONE gate at `9983e3b` —
**1565 passed / 1 skipped in 2:27:15, exit 0** (`documentation/findings/rd-lite-gate-9983e3b.txt`);
review-deep calibrates in-repo from the canonical tree and pta_finance's deep lane resume
condition (DS-D8) is met. The S7 pre-flight issue-body sync (#168–#176, #165) is done; S7
(CRUD rail: `/build-phase --steps 119,110,111,112,113,114,115,116,117`), S8 (light proof per
DS-D9 — #131/#132/#133 close there), and S9 (closeout) follow.

**S7 in progress — Step 119 is DONE (2026-09-07):** the pre-rail codex capability-claims
honesty sweep merged at `a7055d2` and is certified by the full repo-root DONE gate —
**1593 passed / 1 skipped in 2:24:38, exit 0**, tree fingerprint `3dbc6f17` identical
before and after the run and carried unchanged by the merge commit. Baseline re-owned at
`a7055d2` in `documentation/phase-75-baseline.md` (+28 = +27 new gate tests, +1
distributions assertion; no existing test moved). #165 is CLOSED with its 54-row
per-adapter disposition table. **Remaining in S7: Steps 110–117 (#168–#175)**, which the
plan declares independent of 119 and which have not started.

**External consumer boundary (DS-D8):** `../pta_finance` Step 14 resumes when RD-lite lands on
main; its `--reviewers deep --isolation worktree` lane is not weakened. Non-deep lanes resumed
at the freeze lift (S2).

## Main execution plan

Publication 8 is one exact ten-file recovery approval bundle, in the launcher's required order:

- this `plan.md` — the publication-status and authority pointer;
- `documentation/native-claude-codex-skill-parity-plan.md` — the canonical executable Goal NP plan
  and source of truth;
- `documentation/native-claude-codex-skill-parity-terra-amendment.md` — the narrow controlling
  amendment for the Goal-NP administrative and numbered code-step executor;
- `documentation/native-claude-codex-skill-parity-proposal.html` — the operator-facing redline;
- `tools/run-goal-np-terra-bootstrap.ps1` — the precommitted, post-Approval direct Terra
  first-producer launcher;
- `schemas/terra-bootstrap-result-v1.schema.json` — its unchanged closed model-result contract;
- `experiments/recovery/cross-family-fixture/create_fixture.py` — the cross-platform LF-normalized
  cross-family candidate-copy and declared-inventory hash boundary;
- `experiments/recovery/cross-family-fixture/probe.py` — the matching LF-canonical source/sealing
  boundary and fail-closed fixture/receipt identity check;
- `tests/experiments/test_cross_family_probe.py` — the LF, CRLF, lone-CR, and identity-drift regression
  coverage for that sealed inventory; and
- `tests/distributions/test_path_choke_point.py` — the exact whole-file path-choke exemption for the
  one-off, fixed-boundary Publication-8 launcher.

The final four files are a bounded repair of failures reproduced at clean Publication-7 HEAD before any
Publication-8 request claim. The fixture builder normalizes CRLF and lone CR to LF at the candidate
copy/hash and declared-inventory hash boundaries. A later restarted plan-redline review then found that
the same unqualified `defect_inventory_sha256` still meant LF-normalized builder bytes, SHA-256
`98baaa178e41dc23e5de70e3161de78c66b9c91052c4d0d99295ae1a8928ed37`, in one place and raw CRLF
sealed-probe bytes, SHA-256
`24c336217fba1a6d1d177b754a34be77275e0c797a50d48ea0a7e5d9401c2752`, in another. Publication 8
therefore also LF-canonicalizes that inventory at the probe's source/sealing boundary, rejects a
fixture/canonical-source or fixture/receipt identity mismatch before use, and tests LF, CRLF, and lone-CR
source variants. The path-choke gate exempts exactly the one-off launcher, whose caller supplies no
consumer-home mutation target and whose repository, ADMIN, Evidence, and Staging boundaries are fixed
and independently checked; the written exemption must be removed if that boundary broadens. This does
not narrow, skip, xfail, or otherwise weaken the DONE gate: the exact bundle must pass the unchanged
repository-root `python -m pytest` before claim, and the launcher's full-root pytest gate remains
mandatory.
Abraham explicitly authorized this bounded baseline-gate repair and Publication-8 revision; that
revision authority is not Recovery Approval 1 and authorizes no `Preflight`, `Run`, model call,
implementation, or live mutation.

This root file is only the mutable publication-status and authority pointer. The detailed plan is the
canonical executable Goal NP plan and owns scope, the 41-step DAG, D01–D10, D08 evaluation roles, two
native-host qualification, two approval gates, migration, proof, and rollback. The standalone proposal
is an operator-facing view. Where—and only where—the Terra amendment names an orchestration,
administrative-executor, or Publication-8 review-attestation surface, the amendment controls.

`documentation/skill-mesh-recovery-plan.md` remains the historical authority for ended Goal A. Goal NP
does not reinterpret that evidence or revive its stopped experiment.

## Progress

| Unit | Status | Who or what unlocks it |
|---|---|---|
| Goal NP plan | CLOSED UNAPPROVED (course change 2026-08-16) | Nothing — closed by operator ratification; no further approval is sought |
| Goal NP implementation | SUPERSEDED — documentation/codex-parity-delivery-plan.md | Nothing — Phase CP owns delivery sequencing from 2026-08-16 |
| Phase CP pass 1 (Steps 1–5) | COMPLETE (2026-08-18) | Nothing — issues #118–#122 closed at `4bcbef5`; DONE gate green |
| Phase CP Step M1 (#130) | COMPLETE (2026-08-18) — passing verdict | Nothing — check rows, deltas, and verdict recorded in `documentation/parity-deltas.md`; codex-cli 0.147.0, Copilot 1.0.77 |
| Phase CP pass 2 (Steps 6–8) | COMPLETE (2026-08-19) | Nothing — issues #123/#124/#125 closed at `2ae2f69`; the codex adapter catalog is closed at 47/47 portable skills |
| Phase CP Step M2 (#131) | COMPLETE (2026-08-19) — PASS | Nothing — verdict and delta rows in `documentation/parity-deltas.md`; its findings file released Step 9 |
| Phase CP pass 3 (Steps 9–10) | COMPLETE (2026-08-20) | Nothing — issues #126/#127 closed at `c4a850c`; catalog now 57 skills / 54 portable. Ran as `--steps 9,10`, not 9–12 |
| Phase CP Step 11 (#128) | DROPPED (2026-08-20) — operator decision | Re-owned by `dev/documentation/utility-hookup-plan.md` Steps 6–23 (its D12 already assigned these edits). Premise disproven: no advisory-call wiring has ever existed in any skill core. Evidence: `documentation/parity-deltas.md` § Phase CP pass-3 blocker |
| Phase CP Step 12 (#129) | disposition follows Step 11 | See its block in the delivery plan; the observatory-visibility question is being resolved against `dev-observatory/plans/utility-project-surfaces-plan.md` |
| Phase CP Step M3 (#132) | PENDING (2026-08-20) — daily-use row only | The operator: a few genuine Codex-hosted sessions. Delta triage is DONE — 43 rows across 4 tables, 0 undisposed, 0 `fix-later` owed; the providers-doc gap was filed as #142 and is now CLOSED at `2462afd` (codex given first-class doc coverage; the host-discovery gate derives its provider set from `Get-SkillMeshDiscoveryRoots` instead of hand-listing two). Evidence: `documentation/parity-deltas.md` § M3 checks |
| Phase CP Step M4 (#133) | COMPLETE (2026-08-20) — PASS | Nothing — codex arm reinstalled clean (125 files; 0 stale, 0 unledgered) and all seven observatory locators verified `unwired` on the rendered surface, before and after. The claude and gpt `-Force` arms were deliberately not run. Evidence: `documentation/parity-deltas.md` § M4 checks and § Scope of the M4 PASS |
| Phase IS (#143) | TAIL PARKED per descope DS-D4 (2026-09-05) — Step 108P/#162, Step 109/#153, and stages C2E–C5 are parked indefinitely, terminal-unless-recertified; the frozen UAT blob and sealed C2V/C2A artifacts stay frozen and untouched. Historical status (2026-08-31): 9 of 11 landed, 9 certified DONE. Step 108/#152 is certified DONE at `472a62829fe355557584dbf11916e9b3a6958e45`. C2V is sealed at `09e7f4d0b740ddfb723dd77682108c3b4405d13e`; C2A is sealed at `2f6c7b87dbe68182d2c43c8b1e2faa0a9229817d` with `core-plan-amendment-not-required`. A read-only C2N prerequisite probe made no changes and stopped because this workstation has no qualifying WDK, signing identity, or demonstrated enforced admission policy. C2E source preparation is **AUTHORIZED**, but C2E.1 is serialized behind all four steps in `documentation/phase-rd-review-deep-restoration-plan.md`. Phase RD as written is **CUT per descope DS-D3** (the stale "RECOVERY READY / NOT DISPATCHED" prose is corrected by that record's section 4 — see the RD-lite row below); seven evidence worktrees are preserved and the ordinary package-asset and force boundaries remain decided history. Step 108P/#162 and Step 109/#153 are **PARKED per DS-D4** (PARK labels and comments on the issues; every behavioral cell blank). | Parked per DS-D4 — only a future recorded operator decision re-prices the tail, and DS-D4's accepted one-way door means the first Phase CL catalog change makes this parked certification uncertifiable unless redone from scratch. The historical unlock runbook is retained in `documentation/phase-is-completion-plan.md` and `documentation/phase-is-disposable-c2n-c4-environment-plan.md`. |
| Phase RD → RD-lite (#177) | CUT AS WRITTEN per descope DS-D3 (2026-09-05) — Steps 1–4 (#178–#181) closed as superseded; #177 is re-scoped to RD-lite: one build-step importing the 39 calibration-corpus paths from `aberson/coding-root` @ `3a7ae33d` (Git object bytes) into `skills/review-deep/**` and fixing `_shared/calibrate_judge.py` so review-deep calibrates from the canonical `skills/` tree in-repo. The four dirty Step-1 windows are ratified as evidence only (record section 4); the fifth window's final root gate was red (3 failed / 1656 passed / 1 skipped, exit 1) and is recorded on #177. Codex review-deep stays a KNOWN GAP (`documentation/troubleshooting.md`). | S4 build worker (in flight 2026-09-05); the DONE gate is the full repo-root pytest under the standing admission rules. #177 closes when RD-lite lands on main (also the DS-D8 pta_finance resume trigger). |
| Phase PROD — Stable production utility toolchain | TRACK C — PARKED per descope DS-D5 (2026-09-05); the MVP replan obligation is cut and #183 is closed. Step 1/#184 remains complete at `2e8e4f3e516c7069d07364ab5438e7f810675290` and stays on main as the seed; `tests/production-toolchain` runs in every DONE gate so the seed cannot rot silently. Two separate Step-2 3/3 windows produced no mergeable candidate; both are preserved read-only. No production directory, environment, selector, or active-profile mutation occurred. | Track C re-enters after S9 (closeout) by a fresh operator decision, seeded by `documentation/phase-prod-rd-first-course-correction.md` §7 plus the Step-1 declarative records. Do not resume old PROD Steps 2–7. |
| Phase CL — Skill catalog lifecycle safety (#167) | ACTIVE TRACK per descope DS-D7 — the main track once the S6 plan amendment lands; `documentation/skill-catalog-lifecycle-plan.md`; no implementation has started. The old prerequisite (Phase IS C5 + Phase CP M3) is retired per DS-D7(b), replaced by: descope record on main + freeze deleted + clean synchronized main. | S6 amends the plan per DS-D7 (Steps 110–117 run `--reviewers code`; gpt demoted to a mandatory build-only adapter; #192 and #165 fold in; shared-gate batching per DS-D7(f)), then plan-review/plan-wrap. After S4 (RD-lite) and S6, S7 builds Steps 110–117 (#168–#175); Step 118 (#176) attended acceptance narrows to claude+codex. Phase CL is not part of Phase IS's 11-unit count. |
| Installed tier-map resolution audit (#182) | DEFERRED / NON-BLOCKING — 145 non-`review-deep` canonical references require classification | Its own reviewed plan after Phase RD. Do not widen #178–#181: Phase RD's package-local tier-map snapshot is the narrow prerequisite repair and remains authoritative for its exact counts. |
| Forced stale-path identity hardening (#192) | DEFERRED / PRE-EXISTING — forced stale removal can waive final path identity after reparse substitution | Its own reviewed build after Phase RD restores `review-deep`, unless separately reprioritized. Phase RD Step 1 must keep force-dependent raw actions out of this path by refusing before mutation. |
| Legacy-migrator hardening (#138) | DEFERRED | Its own issue — Phase CP ships zero migrator delta by the option-3 decision of 2026-08-18 |
| Goal NP live cutover | LOCKED | Approval 2 on the immutable deliverable after disposable rehearsal |
| Provider expansion | PARKED | A later explicit Abraham decision must resume that track; Goal NP does not unlock it |
| Goal A execution | STOPPED | Gate A approved terminal action `stop` after the bounded follow-up failed |
| Historical Gate A | APPROVED | Terminal action `stop`; no architecture selected |
| Historical Goal B / Phase 2 / Step 4 | LOCKED | Goal NP may adopt the four preserved files only after Approval 1 and its own gates |
| Historical Goal P | LOCKED / NOT AUTHORIZED | Not part of Goal NP |
| Release v2.0.1 — document output contract | RELEASED (2026-10-26) at `cbd6544`; see the section at the end of this file | Nothing — tag `v2.0.1` and the GitHub release are published; live installs cut over |
| Release v2.0.2 — wrap clarity and safe build-worktree cleanup | RELEASED (2026-10-29) at `f6e6c62`; see the section at the end of this file | Nothing — tag `v2.0.2`, GitHub release, and all three live profiles are published |

## Superseded instruction record (history — do not execute)

> **SUPERSEDED 2026-09-05:** everything in this section predates
> `documentation/descope-2026-09.md` and is retained only as history and for its evidence
> citations and SHA/blob locators. It is not instruction. Current tracks and statuses live in
> "Current state (descope-2026-09)" at the top of this file; the descope record is the
> execution authority. In particular: Phase RD as written is cut (DS-D3), the Phase IS tail
> is parked (DS-D4), Phase CL's prerequisite is retired and replaced (DS-D7(b)), and the
> `../pta_finance` Step-14 resume condition stated below is amended to "RD-lite landed on
> main" (DS-D8) with its deep lane unweakened.

Execute Phase RD first under `documentation/phase-rd-review-deep-restoration-plan.md`, as recorded
by `documentation/phase-prod-rd-first-course-correction.md`. Step 1/#178 awaits separate execution
authorization. When authorized, run one fresh Claude Code Opus `build-step` from actual synchronized
main using both `documentation/phase-rd-package-asset-authority-decision.md` and
`documentation/phase-rd-force-boundary-decision.md`; use preserved branches only as diagnostic
evidence, do not reopen the proved pending-WAL junction, do not run the rejected candidate's root
gate, and never merge a donor wholesale. Stop after the reviewed Step 1 commit is pushed. Only then
may a fresh Opus `build-phase` run Phase RD Steps 2–3; stop at its attended Step 4. Do not run the
superseded Phase PROD Steps 2–7. After the Phase RD Step-4 attended
activation succeeds, create and review the MVP replacement PROD plan from the course-correction
seed. No current approval extends to certificates, policy, boot, SDK/WDK, drivers, frozen UAT,
Phase IS artifacts, or any active-profile mutation outside Phase RD Step 4's existing separate
approval boundary.

Execute Phase IS per `documentation/instruction-file-symmetry-plan.md`. That plan is the current
authority for the active build; `documentation/codex-parity-delivery-plan.md` remains the broader
parked delivery plan. Use `documentation/phase-is-completion-plan.md` for the dependency-ordered
remaining-work runbook; it introduces no new Phase IS unit. This file records status and history.

The approved C2E overlay is `documentation/phase-is-disposable-c2n-c4-environment-plan.md`. It adds no
Phase IS product unit. This workstation is limited to coordination plus the pinned unsigned user-mode
emergency-safety build: do not change its certificates, Code
Integrity/App Control/AppLocker policies, Secure Boot, BCD/boot configuration, SDK/WDK, driver state,
or real host profiles except through Phase RD Step 4's separate target-specific approval after its
disposable rehearsal. The operator authorized source preparation on 2026-08-31. C2E Steps 1–3 may
start only after `documentation/phase-rd-review-deep-restoration-plan.md` restores and activates
mandatory deep review; a provider/license/cost/retention choice remains required at Step 4, and provisioning
authorization at Step 29. Its v1 topology uses one execution guest plus a separate signer appliance;
the private publisher leaf never enters S1/R0 or a candidate-running descendant. Its safety contract
sets non-extendable active-lineage and key-lifetime maxima and, after an environment ID or provider resource exists, keeps a sealed
self-contained emergency-disposition path independent of repository, test, build-phase, GitHub,
control-signer, and wait-signer availability. C4 publication also keeps the real GitHub credential in
an external broker: each child process receives only a distinct five-minute exact-body/issue/ordinal
one-publication capability named `GH_TOKEN`, and direct guest GitHub API egress is denied.

External consumer boundary: sibling repository `../pta_finance` remains untouched and its issue #27 /
`../pta_finance/documentation/treasurer-slides-plan.md` Step 14 remains paused. It may resume at Step 14
only when all four Phase RD statuses and issues are `DONE`/closed, #177 is closed, #165 remains open
with the adapter progress recorded, `main` is clean and synchronized, the final root gate passes,
the sealed Phase IS artifacts remain byte-identical, and the linked Step 4 issue contains a remotely
reread `PhaseRdActivationSealV1` proving the reviewed active Codex closure, installed calibration,
three helper exit-0 checks, and fresh supported capability verdict. Its required `--reviewers deep
--isolation worktree` lane is not weakened, bypassed, or substituted.

Phase CL (`documentation/skill-catalog-lifecycle-plan.md`) is prepared as the next catalog-safety
track but has no build authority yet. Keep it parked until Phase IS C5 and Phase CP M3 closeout;
do not mix its 58/55 catalog change into the current frozen Phase IS candidate.

**Completion overlay status (2026-08-28):** C0 returned `CONTRACT_DRIFT`, not `UNSUPPORTED`:
the active host proved separate no-history producer/reviewer siblings, a caller-scoped parent
execution session, an opaque per-step HMAC service, an outside-worktree sidecar, and parent-only
authenticated classification. The stale provider-wide Codex rejection is now repaired in canonical
source with planted-negative coverage; focused tests report 86 passed, package integrity reports
302 passed, distribution parity reports 4 passed, both independent reviews report PASS, and the
Codex profile builds reproducibly as 54 skills / 125 files. C0R is DONE at repair commit `6d14626`:
the stable detached repo-root gate reports 1380 passed / 1 skipped in 2:30:30, with exact-HEAD and
clean-tree sentinels. C0A is DONE: the installed 125-file profile and ledger match the disposable
reviewed build exactly, and a fresh Terra context repeated C0=`SUPPORTED` with all five properties
proven independently. C1 is COMPLETE: `472a62829fe355557584dbf11916e9b3a6958e45` carries the
frozen UAT blob `c285605543f1c3ad02f8ceaf70dac5cb0af37b43` (raw SHA-256
`38A149808F5236D03FBDA41CDE1018A240FEC8E5CC3BF8AEC34BC1C7674A71E5`); two fresh reviews reported
zero High/Medium findings and the sentinel-first detached root gate returned `0` with `1380 passed,
1 skipped` in 2:28:06. Step 108/#152 is certified DONE. Follow-up issue #165 owns
the broader capability-conditioned audit so the same provider-wide assumption is not repeated in
the remaining Codex adapters.

C2V is DONE at `09e7f4d0b740ddfb723dd77682108c3b4405d13e` with #153 seal `5460494882`.
C2A is DONE at `2f6c7b87dbe68182d2c43c8b1e2faa0a9229817d` with route-resolution blob
`14482e5ac6ac550d1e65e511fcfe9b31a18385f6` and #153 seal `5464987667`; the accepted phase-plan blob
remained `6fb9f94f957fca5d3416ffd6dbe6a99ebe6a16e2`. A later read-only C2N prerequisite probe changed no
repository, issue, certificate, policy, boot, or tool state and returned STOP: the current workstation
lacks a qualifying WDK/signing/admission set. C2E now owns the planned disposable remediation; C2N
must consume the sealed guest facts and must not retry discovery here.

**Pass 1 (Steps 1–5) is complete as of 2026-08-18** at commit `4bcbef5`. **Step M1 (#130) is
complete as of 2026-08-18 with a passing verdict** — evidence, check rows, delta rows (one
`fix`-dispositioned: plan-review's autofix fix-count line), and the D-CP6 accept decision are
recorded in `documentation/parity-deltas.md`.

**Pass 2 (Steps 6–8) is complete as of 2026-08-19** at commit `2ae2f69`, issues #123/#124/#125
closed. The three cohorts carried the codex adapter catalog from the five-skill pilot to all 47
portable skills — Cohort B the pipeline family (12), Cohort C the build/review/skill/tier
families (16), Cohort D the remainder (14). Per-skill authoring deltas for each cohort are
recorded in `documentation/parity-deltas.md`; the pass-exit repo-root gate summary is
`documentation/findings/cp-step8-pass2-root-gate.txt`.

**Step M2 (#131) passed on 2026-08-19**, and its findings file released Step 9.

**Pass 3 is complete as of 2026-08-20**, and it ran as `--steps 9,10` rather than 9–12.
Step 9 (#126) closed at `b7b6fb5` with a full repo-root gate of **1320 passed / 1 skipped**;
Step 10 (#127) closed at `c4a850c` with **1322 passed / 1 skipped**, promoting the 7
workspace-custom skills and taking the catalog to **57 skills / 54 portable / 3
provider-native**.

**Steps 11 and 12 were not built.** Step 11's premise was disproven — the "16 modified
installed cores" it was to port advisory-call wiring from contain none, and an exhaustive
coding-root search finds `DEV_UTILITIES_ROOT` only in planning and convention documents,
never in a skill core. On 2026-08-20 the operator re-owned that work to
`dev/documentation/utility-hookup-plan.md` Steps 6–23, whose D12 had already assigned the
same edits, making it double-owned. Step 12's disposition follows from Step 11. Full evidence
and the cross-plan dependency: `documentation/parity-deltas.md` § *Phase CP pass-3 blocker*;
issues #128 and #129.

**Within parked Phase CP, the only remaining action after Phase IS completes is operator Step M3
(#132).** M4 (#133) is PASS as of 2026-08-20:
the codex profile reinstalls cleanly and all seven observatory locators render their true
`unwired` state. Its claude and gpt `-Force` arms were deliberately not run — that check row
is unsatisfiable as written (it requires "no foreign files touched" while the block mandates
`-Force`, whose documented purpose is taking ownership of foreign files), and their payoff is
provably zero while no wiring exists in any core on either side of the propagation.

M3 is `PENDING` on exactly one row — daily-use quality — which needs a few genuine
Codex-hosted sessions and cannot be satisfied by re-reading the M1/M2 milestone runs it exists
to backstop. Everything else M3 required is recorded and durable. Phase CP closes when that one
row is graded; then `/repo-update` runs and #132, #133 (and the stale-open #131) close.

**The active build is Phase IS (#143), not Phase CP.** Phase CP is parked on the single
operator row M3 (#132) described above and cannot close until it is graded. Phase IS
(`documentation/instruction-file-symmetry-plan.md`) is a **prerequisite**, not a follow-up: the
wider proposal's Phase 3 inverts instruction files across up to 32 repositories, and skills in this
catalog *write* those files — run one against an already-inverted project and it silently recreates
the duplication the inversion exists to remove. Nothing may migrate until Phase IS lands.

**Phase IS is 9 of 11 landed, 9 certified DONE, as of 2026-08-28.** Steps 100–106 are DONE and their
issues (#144–#150) closed. Step 107 (#151) is DONE: its named sentinel was `0`, the repo-root gate
reported `1341 passed, 1 skipped`, the baseline owner was updated only after comparison at
`719e622`, and #151 is closed. The four live documentation defects found by its concurrent session
are fixed at `52d44c9`. Step 108 (#152) was LANDED / CERTIFICATION PENDING: all-profile build,
scratch Claude install, inspector and whole-profile equality passed, but a post-merge audit found
fail-open replay instruments and incomplete preventive/core-delivery evidence in the transcript.
Fresh immutable-blob review refuted the prior high-0/medium-0 claim and checkout-dependent byte hash.
At checkpoint `bad6f77`, one immutable review passed and the second reported 0 high / 2 medium stale
prose contradictions. At `596af1b`, one passed and the other reported 0 high / 4 medium additional
stale-contract contradictions. At `e4cdad0`, one passed and the other reported 0 high / 2 medium
ordering cycles; at `6e71905`, one passed and the other reported 0 high / 1 medium on contradictory
real-profile transport writes. At `ed3cce0`, both independently reported the same sole 0 high / 1
medium defect: "54/54 files emitted" conflated skill and file counts. Those ten plus two pre-freeze
phase-plan ordering contradictions are repaired. The next candidate is Git blob
`bd1c9205b80c468dcbb4ef64da5b1532e1cfba06`, raw SHA-256
`15043DB9FFA0BAE7F5D8FC0B33A7F90964DBD72505FB035B219FC3BE0BC6D612` (140,728 bytes; 1,928
lines). The repaired bytes pass 24/24 PowerShell parses, 18/18 streamed nonzero blockers, the 107/107
credential check, unchanged manifest regeneration, and all 278 package-integrity tests. At immutable
commit `81e8062`, two fresh independent object-only reviews both report 0 high / 0 medium. C1 later
froze the UAT as Git blob `c285605543f1c3ad02f8ceaf70dac5cb0af37b43` at commit
`472a62829fe355557584dbf11916e9b3a6958e45`; two fresh no-history reviews reported zero High/Medium
findings and the sentinel-first detached root gate passed with `1380 passed, 1 skipped`. Step 108 is
certified DONE and #152 is closed. Its historical
OS-temp install is ineligible for Step 109, which must always create receipt-bound
project/config/build plus durable evidence-export roots outside the real profile, build once into a proven-empty output, and
install/reverify from those exact bytes. The install home and UAT project are one physical root. A
lifetime guardian must retain each root, their common creation-parent handle, and the real-profile handle
from creation through disposition, remeasuring both final paths, `FILE_ID_INFO`, and link count from
the same live objects; UNC/SUBST/8.3 aliases, nesting, and case-mismatched allowlist targets are rejected;
every read/mutation/snapshot/launch/parse/grade uses a fresh receipt-pinned self-contained bundle as
its actual executor, rooted in an OS-admitted static native launcher with a precompiled
hash/file-ID/MVID-bound helper, chained pre-build/launch/readiness receipts, strict JSON,
handle-coupled existing/absent reads, exact child environments, and no runtime compiler/temp-file or live-function-consumer
surface. Step 108P (#162) now owns every code/artifact obligation and is blocked before implementation.
C2V and C2A have sealed the selected `core-uat-mode`; C2E must now certify the disposable guest before
C2N can freeze its guest-local inputs. Step 109 (#153) remains operator-only and is **BLOCKED
BEFORE GRADING** because neither
named skill has a safe instruction-only UAT mode and normal `repo-update` cannot safely reach Step
7 in the outside-git fixture. After C2E, C2N and C2P must finish before #162 may supply tested
fail-closed host containment, pre-launch enumeration of every effective managed/plugin/session
hook and setting plus managed MCP, managed/ancestor instruction/rule/legacy-command/agent/skill,
process-spawning setting, plugin/background component, and dynamic-context configuration, proof that
managed policy cannot refresh before its exact startup-consumed snapshot is bound ahead of any
hook/process, contained trust and fail-closed mode-specific hook activation, a preventively
image/argv-gated descendant process tree, isolated config/auth and
background-lifecycle controls, complete native Base/Profile/attribution/core-read binding, and an
exact asynchronously captured Claude import event, portable redacted evidence, and no-follow
disposition-recording cleanup. No
behavioral row or delivery probe has run. Step 103 records the
authoritative WRITE/READ/REFERENCE classification in § 4 of the phase plan — `WRITE=5 READ=9
REFERENCE=13` over the 27 files under `skills/**` that name `CLAUDE.md`, against denominators of 54
cores and 165 provider files.

**Steps 104–106 flipped DONE together on one shared repo-root gate**: `1341 passed, 1 skipped` in
2:16:29, exit 0, run detached at `dc21c9e` — exactly `+6` against the 1335 recorded in
`documentation/phase-75-baseline.md`, which is Step 106's six new tests, with the skip count
unchanged. Summary retained at `documentation/findings/phase-is-shared-gate-dc21c9e.txt`. Available
memory sat between 1737 and 1864 MB for the whole run — continuously inside the band issue #156
associates with spurious subprocess reds — and the run produced zero failures regardless, so #156
remains a risk factor to check against, not a predictor.

Step 104 repointed ten sites across seven cores; Step 105 gave every one of context-slim's 20
`CLAUDE.md` occurrences an explicit keep-or-repoint verdict while preserving D9's `CLAUDE.md`-anchored
ancestor walk byte-for-byte; Step 106 added
`tests/package-integrity/test_instruction_contract_single_owner.py`, whose 21 assert lines were each
proven RED against a planted defect. Two findings that outlived the steps are tracked separately:
**#159** (the `goblin` and `citation-needed` CLIs hard-code `CLAUDE.md`, so two repointed skills
cannot yet act on `AGENTS.md`), and the fact that **review-deep's calibration gate could not run
inside this repository at the time** — `skill-mesh` then carried no `evals/` tree, so
`calibrate_judge.py` exited 1 here and the Step 106 deep review was run and reported as
uncalibrated. **Resolved 2026-09-06 by RD-lite (#177, merged `8a1b501`):** the canonical
`skills/review-deep/{evals,scripts}` corpus is in-repo and `calibrate_judge.py --skill review-deep`
exits 0 from the repository root.

**The two Step-106 carry-forwards are resolved — operator decisions of 2026-08-25**, recorded as
Round 5 in § 12 of the phase plan:

1. **Step 106 is trimmed to the single-owner gate.** The write-surface gate — unfalsifiable as
   specified (finding 10) and self-contradictory (finding 11) — is deferred to the phase plan's § 10
   with an explicit resurrection condition. Issue #150 stays open at the narrowed scope.
2. **Steps 104, 105, and 106 share one batched DONE gate**: iterate on `tests/package-integrity`,
   then a single repo-root `python -m pytest` after all three land flips all three DONE.
3. **Park-and-pivot — SUPERSEDED 2026-08-26 by an in-session operator instruction.** Round 5 had
   Phase IS park after the shared gate and the next window pivot to the utility track. The operator
   redirected on 2026-08-26, after the gate came back green: **the next step is Phase IS Step 107**,
   via `/build-phase --plan documentation/instruction-file-symmetry-plan.md --resume 107`. The
   utility track is deferred behind Steps 107–109, not cancelled.
   **Updated 2026-08-26 — the deferred track's two prerequisites are now BOTH already satisfied, so
   when it resumes it resumes further along than this row assumed:**
   - The **plan-review refresh has RUN.** `<dev-root>/documentation/utility-hookup-plan.md` went
     through plan-review + plan-wrap (verdict **READY**, 0 blockers / 0 gaps) and `/repo-sync`
     re-derived issues #399–#418 plus umbrella #395 in `aberson/coding-root`. Two blockers were
     found and fixed, and the codex-catalog staleness this row names is resolved (new D13/D14).
   - Its **Step 4 (installer current-byte authority) was already built** — closed as **#116** on
     2026-08-18. It is not pending and nothing is dispatched for it. Host-parity Step 70's stale
     `BLOCKED` precondition and the matching `OPEN BLOCKER` risk row were retired accordingly in
     `documentation/host-parity-repair-plan.md`, so **Step 70 (#101) is now unblocked** and is the
     remaining gate on that track.
   - That plan was also renumbered (a Step 4 was inserted): its wiring work is **Steps 6–24**, not
     6–23, and **Step 5 is a `Type: wait` operator-only gate** — a `DEV_UTILITIES_ROOT` bootstrap
     plus a full host restart, which cannot be dispatched. A resuming session picks up at
     `--resume 6` only after that is done by hand.

   Step 107 is well-placed to run next on its own merits: its `Done when` requires measuring the
   repo-root suite, comparing it against the count recorded *before* the step, and only then writing
   the new figure into `documentation/phase-75-baseline.md` — in that order, so the comparison is not
   circular. **Superseded 2026-08-26:** Step 107 did NOT inherit the 104–106 gate. That gate was
   measured at `dc21c9e`, before Step 107's own `documentation/**` edits — and Step 107 edits files
   the single-owner gate sweeps, so an inherited figure would not have covered the change it is
   meant to gate. The fresh detached run at `d4c88ee` completed with sentinel `0` and `1341 passed,
   1 skipped`; only after comparison against the captured **1335 passed / 1 skipped** figure was the
   count owner updated at `719e622` and #151 closed. Two later attempts to cover the Step-107
   follow-up corrections and Step-108 transcript were cancelled with sentinel `-1`—one after a
   concurrent `HEAD`/worktree change, one after the transcript audit found fail-open evidence—so
   neither is a gate result. C1 subsequently certified Step 108 at immutable commit
   `472a62829fe355557584dbf11916e9b3a6958e45`: the sentinel-first detached root gate passed with
   `1380 passed, 1 skipped`; see the current Phase IS status row and
   `documentation/instruction-file-symmetry-plan.md`.

The Goal NP recovery decision is **closed**. No Publication-8 approval is pending or will be sought.
Do not run any Publication-8 `Preflight` or `Run`, and do not invoke
`tools/run-goal-np-terra-bootstrap.ps1` — the launcher is **parked**, committed as historical record
and never executed. Publications 3, 4, and 5 remain terminal; Publications 6 and 7 remain approved
preclaim records without a request root or consumed Run lineage. None of those approvals authorizes a
retry, and none is needed.

Phase CP's own boundaries still hold and are the operative limits: writes are additive only — repo,
`dist/`, and disposable temp homes — with real consumer-home writes confined to its operator steps M1
and M4. Destructive legacy retirement, live Claude-home cutover, junction retargeting, and retiring
the Copilot-managed profile stay out of scope for a future plan carrying its own approval packet.

## Goal NP planning journal

**Status:** CLOSED UNAPPROVED (course change 2026-08-16) — superseded for delivery sequencing by
`documentation/codex-parity-delivery-plan.md` (Phase CP). Publications 3–5 remain terminal;
Publications 6–7 remain preflight-blocked with no request claim. Publication 8 was never approved and
now never will be: it is committed as historical record only. This journal is history, not authority.

**Planning authority:** On 2026-08-14 Abraham approved the full native Claude/Codex parity planning
direction, placement at the user `.agents/skills` scope, exhaustive per-skill tests, known utility and
Dev Observatory integration, a one-time migration, and exactly two approval gates: Approval 1 for the
final plan and Approval 2 for the final deliverable/live cutover. A superseding plan publication or
terminal bootstrap recovery requires a fresh exact Approval-1 sentence without creating a third gate.

**Publication-3 terminal record:** Abraham supplied the exact Publication-3 Approval-1 sentence on
2026-08-15 for commit `71a5aea3fd21320d2fbb3cb9228bc52e42cb3215`. Its canonical approval-file
SHA-256 is `33d3e1756ed2bfd661698da3dfdf85a921380efd87fe3d635b777dafe3c6e04b`, and its normalized
approval-text SHA-256 is `66df8cd413fddd097e80dc63ccfacab221e96c72c795345d14b72ae1ae3474ef`. The create-new request
`tba-b7e5898e6389ff19b3ce34738f16b47d0a832dfc4625789fbcf4308352f2b1a0` stopped while attesting the
live Codex home because `goals_1.sqlite` was locked by the active coordinator session. The durable
`blocked` state SHA-256 is `ae59a6ac7f512d2e399675fe541b916d1710c209a13b45433642cf019a07df97`.
Its canonical three-entry whole-root manifest SHA-256 is
`9b01de1f550019a8bf81c23431925b6f38a173ec1ce22023c765a2a8d290cdcf`. No prompt, model process, test,
Git mutation, or product mutation occurred. The request and its entire evidence root are immutable and
terminal: they must not be retried, deleted, altered, renamed, reused, or adopted.

**Publication-4 terminal record:** Abraham supplied the exact Publication-4 Approval-1 sentence on
2026-08-15 for commit `58223098887468953570ecf153494871c5404605`. Its canonical approval file
SHA-256 is `2f74ea66ac7bdac38b419fd24b7e6caa9479de007bc178e69acd54f9f8b42857`, and its
normalized approval-text SHA-256 is `1a7698085d7bc12e74d60874e0d64b4d069b039470ab17701541cfe6c77202fe`.
The create-new request
`tba-461c20be4d35c7255a83d05f91f16c5bccbdd5a36af738360bcedc330ab6b1e4` stopped at terminal phase
`blocked` because Windows PowerShell 5.1 exposed an empty `Process.ExitCode` after the successful
`implementation-prompt-input` child. The retained stdout is valid prompt-input JSON with SHA-256
`31757cf1c4ac11f2eb6f63880e92b3a036f82e0f185866edf9ae98619c5e7681`; stderr is the empty file.
The durable state SHA-256 is `4517ecd2d5ff948bbcf7763e32686797f65b5112ceb14e71c96c8222e6e12e05`,
and the canonical nine-entry whole-root manifest SHA-256 is
`893c099e299a5152f26edd912a5bfcdc75bd69e030dfd40653c0365ffe4d5e44`. No `codex exec`, Terra/model
process, result, test, ADMIN diff, commit, or product mutation occurred; the live Codex home and frozen
Publication-3 root remained unchanged. The Publication-4 request and its entire evidence root are
immutable and terminal: they must not be retried, deleted, altered, renamed, reused, or adopted.

**Publication-5 terminal record:** Abraham supplied the exact Publication-5 Approval-1 sentence on
2026-08-15 for commit `6d292bb37c37944c71ed8b18214fabb23f22869e`. Its canonical approval-file
SHA-256 is `5ad7472cb113d6965de18204dc1b7f860a0c2982ad1e8152e34547efa714a8e3`, and its normalized
approval-text SHA-256 is `2d19ad716f3179baf67c67c77d19dfb29697ea5b2e6f2b0a0d1fe87ee03d0f47`.
Its frozen 13,450-byte external handoff is
`%LOCALAPPDATA%\SkillMesh\Evidence\GoalNP\Publication5\terra-transition-handoff-6d292bb37c37944c71ed8b18214fabb23f22869e.txt`
with SHA-256 `ee92b0f882772af327d25d0bec82c9d381ff9e2f309611dd0856d0589c62030e`.
The create-new request
`tba-03e474757a5e0c92e8d3f0bd4c5a0731a742397a43c99d5e027016643fced916` passed the fixed exit-code
canary, claimed its root, and completed one real Codex implementation process requesting
`gpt-5.6-terra`/`xhigh`; Codex exposed no independent resolved-identity field.
The retained invocation requested `workspace-write`; `implementation.invocation.json` has SHA-256
`3752f8ea94fd57bb72d3d495d2ba88e8a6068d80552dc9ef9f0292714887ff36`. Its preceding prompt-input
proof had nevertheless been hard-coded to `read-only` and has SHA-256
`a50ad81bae6f73f5d85c369f5ebce0904a903a23ce90c6dced83a890d5b7ea8b`. The requested-Terra process
returned the schema-valid `BLOCKED` result “Implementation cannot proceed: this session grants
read-only filesystem access and rejects writes”; `implementation.result.json` has SHA-256
`2e56256153e3c50de8c981a1d13e53e1e18fb495276f3c34517a1ef8895c295c`. The launcher stored that
known model result as `UNEXPECTED_FAILURE` with exact error `implementation returned BLOCKED.` The
model never attempted a filesystem write: all 11 recorded command-execution starts were
inspection/read commands, with one bundled read declined. P5 therefore observed a model refusal, not
an operating-system write denial. The
durable `blocked` state SHA-256 is
`b0e9355ff3f39c1ccca196ae45ebe7c4f042c9fcd2587d84882c7d9af4724f50`; the canonical 17-entry
whole-root manifest SHA-256 is
`11f84ea3e5140a2832586f63fc362c97b92286b1663c91df2c80fb7784d6f700`. The repository remained clean
at the approved commit, all 15 ADMIN paths remained absent, the disposable Codex home was removed, and
the live Codex home plus Publication-3/4 roots remained unchanged. No test, ADMIN diff, commit, issue,
or product mutation occurred. The Publication-5 request and its entire evidence root are immutable and
terminal: they must not be retried, deleted, altered, renamed, reused, or adopted.

**Publication-6 preclaim record:** Abraham supplied the exact Publication-6 Approval-1 sentence on
2026-08-15 for commit `d0f83210e3092e18a28ee24db20a1af95887c31b`. Its canonical approval-file
SHA-256 is `064e50a53d93dc976cb98b87a5a49d0260d91f88aadddb23bcd8bf60d9be2add`, and its normalized
approval-text SHA-256 is `ad20542c0d5dc9b77fbab14413998f614ab178ca4949a1269f06c08f24b3407e`.
Its external handoff is
`%LOCALAPPDATA%\SkillMesh\Evidence\GoalNP\Publication6\terra-transition-handoff-d0f83210e3092e18a28ee24db20a1af95887c31b.txt`
with length 18,494 bytes and SHA-256
`ae085575b9441080ece62194cd4a3144df809eaa9d70b2ed2fcd76624d455b47`.
The derived create-new request would have been
`tba-cc76394efc1359d75b406ce5a2d2300d5ed41020b5cf7fc972ba3039dc3a6ab0`, but the operator's
standalone, non-consuming `Preflight` produced operator-reported terminal JSON with `verdict=BLOCKED`,
`error_code=PERMISSION_ATTESTATION_FAILED`, `error_label=preclaim-permission-attestation`, full error
`[PERMISSION_ATTESTATION_FAILED] [preclaim-permission-attestation] Permissions text differs from the complete closed permission grammar.`, and
`evidence_root_absent=true`. That receipt retained no expected/actual permission hashes, line counts, or
permission text, and the staging scratch was removed by design. The earlier claim that P6 proved only a
missing writable-root line was therefore an unsupported inference and is withdrawn; P7's later evidence
does not retroactively establish P6's exact actual text. Preflight created no request/evidence root and
made no model or `codex exec` call; `Run` was not started, the repository remained clean at the approved
commit, all 15 ADMIN paths remained absent, and staging scratch, including the exact staging request
root and complete Publication-6 staging publication root, was removed. The operator-reported failure
tuple is context, not a durable P6 launcher receipt. This is a preclaim readiness failure, not a claimed
or consumed Run lineage. The Publication-6 approval and handoff remain immutable exact-publication
inputs and cannot authorize later bytes; Publication 6 must not be rerun with a modified launcher.

**Publication-7 preclaim record:** Abraham supplied the exact Publication-7 Approval-1 sentence on
2026-08-15 for commit `40d671d75e1aa6c6b31eab70caa8f4d07ed51383`. Its canonical approval-file
SHA-256 is `a849c6f49c9557ee7e11bdc4c01f324e17fe260d5abdc648141715d22120f8a5`, and its normalized
approval-text SHA-256 is `fe5736f56b0edb305ef2e1632d5882a6d85d930c06862d9ec9ce26a28b9a23aa`.
Its external handoff SHA-256 is
`c0554be563284c8fe9eb2f4aa2985505c76d39eb17dd1aeb1313dd78f3b43f81`. The derived create-new
request was `tba-f3b13b6337e230003d8721ad759b398d31536eae9d9b2bdf0860ff8b1d849568`, but the standalone,
non-consuming `Preflight` returned `verdict=BLOCKED`, `error_code=PERMISSION_ATTESTATION_FAILED`,
`error_label=preclaim-permission-attestation`, and `evidence_root_absent=true`. The expected normalized
permission text was the complete five-line canonical `workspace-write` block, SHA-256
`aa613097ace0f175545df760139a7bbc9c505a0feb207dbc2552438ce70db03d`; the actual normalized text was
the complete four-line canonical `read-only` block, SHA-256
`29dad5ed6993c5e717376e0a1c84d54ab60ee593510916ac6cee4295e803315d`. The first differing line was
line 2, whose expected and actual SHA-256 values were respectively
`06c4b2fd6aab85ab9ea0e5598cbcdead5142d7cb56e851770163c1b9f480338b` and
`d9cebe887c2ee11798faa526216e1d4af5d90cd47231862b50eb60cc5ac76464`. Thus P7 disproves the prior
P6/P7 root-line-only inference: the observed mismatch began with Codex exposing `read-only`, so the
workspace-write-only writable-root line was not the first discrepancy. No durable request/evidence root
or state exists;
the exact transient staging request root and complete Publication-7 staging publication root were
removed. `Run` was not started, no model or `codex exec` call occurred, and no implementation was
attempted. This is another preclaim readiness failure, not a claimed or consumed Run lineage. The
Publication-7 approval and handoff remain immutable exact-publication inputs, while its failure tuple
remains operator-reported historical context rather than a fabricated receipt. None can authorize
Publication-8 bytes; Publication 7 must not be rerun with a modified launcher.

**Maintenance direction:** Either controlled production family may propose a core edit; both controlled
production hosts must veto regressions. `skill-ablation` is included after the common evaluation matrix
exists. Publication 8 preserves D01–D10 and D08's workload-role bindings without change:
Fable/Sol for seed planning; Opus/Terra for controlled production, proposal, challenge, and fresh strong
gates; Sonnet/Luna for parallel advisory judging; and deterministic Pareto code for final acceptance.
Native skills remain on the invoking session: initial qualification binds Claude config alias
`opus`/`xhigh` and Codex config exact Sol/`ultra` without changing live settings. The exact native
`/build-step` and controlled-production stuck scopes may each use one same-family, read-only Fable/Sol
phone-a-friend diagnosis per authorized parent context; Fable also requires the recorded retention
policy. Judges and gates cannot invoke it.

**Terra recovery amendment:** Abraham requested the executor change because the Claude quota needed for
the Publication-2 implementation path is unavailable. Publication 8 carries forward Publication 7's
replacement of only Goal-NP
`ADMIN-BOOTSTRAP` and all 39 numbered `Type: code` orchestration slots with the amendment's direct
Codex `gpt-5.6-terra`/`xhigh` envelope. ADMIN-SYNC itself becomes a committed zero-model deterministic
operation. Publication 8 retains Publication 7's repaired process recorder, fixed `cmd.exe`
exit-0/nonzero canary, strict permission parser, and writable-root renderer. P7 requested
`workspace-write`, but its disposable Codex home supplied no Windows sandbox level; in pinned Codex
0.147.0, an absent `[windows].sandbox` resolves to `WindowsSandboxLevel::Disabled`, and Windows
configuration normalization downgrades requested `WorkspaceWrite` to `ReadOnly`. Publication 8's one
narrow recovery change is a shared closed config containing the exact
`windows.sandbox="unelevated"` setting for both debug and exec. That setting selects
`WindowsSandboxLevel::RestrictedToken`, preventing the Disabled-level downgrade while leaving the
requested sandbox mode and the complete closed permission grammar unchanged. An explicitly authorized,
disposable pre-publication A/B `codex debug prompt-input` diagnostic against the pinned 0.147.0 binary
then proved that boundary on this host: the no-override case reproduced exact SHA-256
`29dad5ed6993c5e717376e0a1c84d54ab60ee593510916ac6cee4295e803315d`, four lines, and effective
`read-only`; one exact unelevated override produced SHA-256
`aa613097ace0f175545df760139a7bbc9c505a0feb207dbc2552438ce70db03d`, five lines,
effective `workspace-write`, and one managed/restricted write path. Both exited zero with empty stderr;
no model request or `codex exec` occurred, all scratch was removed, and repository, live-auth, prior-root,
and staging predicates remained unchanged. This diagnostic is pre-publication context, not a Terra
request, receipt, state, or digest input. The repeatable, non-consuming `Preflight` must prove a
quiescent standalone
PowerShell context, complete stable live-home attestation, and the implementation-shaped model-visible
`workspace-write` permission surface before `Run` may claim a new request root. That non-model proof's
only content-bearing write surface is the fresh contained
`%LOCALAPPDATA%\SkillMesh\Staging\GoalNP\Publication8\<request-id>\permission-attestation` subtree.
That subtree contains the disposable Codex home, output, and `temp` children; both process `TEMP` and
`TMP` are pinned to that normal `temp` child for the diagnostic and every Terra model process. Preflight
may create missing normal ancestors on that fixed staging route, records their ownership, and removes
only launcher-created ancestors after proving them empty. Before PASS, the request root and every such
ancestor must be absent; Preflight writes no repository, evidence, approval, or live-home path.
`Run` repeats the proof before claim, retains that exact staging layout through the proof/model sequence,
copies the proof into the claimed root, and cleans staging in its terminal boundary. The external
operator block treats a nonzero Run as recheckable only when its exact terminal JSON proves the expected
request root absent; a present root or unproven absence is terminal and must not be retried. The ADMIN
implementation and review calls use the approved repository as primary `--cd`, omit the redundant
repository `--add-dir`, and repeat the matching prompt-input proof immediately before each model call:
`workspace-write` for implementation and `read-only` for review. A mismatch stops before that model
call. Debug and exec both consume the shared closed config, including
`windows.sandbox="unelevated"`, `skills.bundled.enabled=false`, and
`skills.include_instructions=false`; the proof must show no skills block and zero skill locators, and an
unsupported or ignored setting fails preclaim. Debug and exec share every supported explicit
model/config/disable/sandbox/cd flag. Debug does not receive the exec-only authority/output closure;
`codex exec` adds `--skip-git-repo-check`, `--ephemeral`, `--ignore-user-config`, `--ignore-rules`,
`--strict-config`, and its schema/JSON/output flags. Pinned 0.147.0 specifically rejects
`--strict-config` on `codex debug`, while the proof parser rejects any resulting ambient project/rule
content. The parser also compares the complete normalized permission/environment texts: environment
siblings are cwd, PowerShell, local `yyyy-MM-dd`, `America/Los_Angeles`, then filesystem; workspace-write
filesystem entries are read `:root`, write repository, write `:slash_tmp`, write `:tmpdir`, then read
repository `.git`, `.agents`, and `.codex`, in that order; read-only has only read `:root`. No remainder
is accepted. Publication 7 corrected the workspace-write permissions renderer: after the approval
sentence and before `</permissions instructions>`, the strict grammar requires the exact leading-space
line `` The writable root is `<canonical-owner-root>`.`` The owner root is supplied by the canonical
workspace-root field. Publication 8 leaves that five-line grammar, normalization, and strict whole-text
equality unchanged. Independent parser canaries must
reject a missing annotation and a wrong-root annotation, so the accepted canary cannot reproduce the
same omission unnoticed. A mismatch reports only deterministic expected/actual whole-text SHA-256
values, line counts, the one-based first differing line number, booleans saying whether that line exists,
and nullable hashes for only those two lines—never raw permission text, path-bearing line content, or
other line-hash arrays—before scratch is removed. The fresh request digest binds exactly 22 LF-joined,
no-final-LF fields: P8 domain/commit/approval text; P7 commit/request/approval text/approval file/handoff;
the same five P6 fields; then the P5/P4/P3 request/state/root-manifest triples. P7 and P6 evidence-request,
staging-request, and staging-publication absences remain live predicates, not digest literals. The new
Windows proof and diagnostic metadata are launcher readiness/state fields, not additions to the
unchanged model-result schema. Before and after each ADMIN
exec, complete scratch manifests must show no
`codex-home\skills\.system`. After a zero exit, the JSONL transcript must be nonempty and every line
must be a nonempty, parseable single event object; executable request fields may not reference a
`.system/.../SKILL.md` path and no native skill event/type is allowed. Model/output text is not an
executable-request surface. Timeout, start/handle, and nonzero-exit failures preserve their terminal
process code after the scratch check and do not claim transcript acceptance. A detected transcript
violation is `MODEL_VERDICT_INVALID`. In those ADMIN calls, every Codex/model/CLI name and behavior is a frozen
approved input to generic local code/review, not authority to discover or validate current OpenAI/Codex
product facts. No skill or transitive skill-tree authority is available; if the model says one is
required, it returns schema-valid `BLOCKED` before mutation and never expands network access. Known
schema-valid
non-PASS model verdicts receive stable terminal failure codes rather than
`UNEXPECTED_FAILURE`, and the external operator block is one fail-stop script scope so a failed action
cannot fall through to later parsing or inspection commands.
This does not turn Terra into a
native-qualification session, change D08's controlled evaluation assignments, remove Claude from
NP-12/NP-40, add a router/fallback, authorize a live-home write, or create another approval gate.

**Redline feedback:** Abraham accepted D01–D07 and D09–D10 on 2026-08-14, pending Approval 1, and
requested investigation/revision of D08. The investigation found that publication 1 mixed an
unstated workload-role mapping with stale Opus 4.8 wording. Publication 2 makes the controlled-role
basis, native-session boundary, fresh-context grading cascade, and bounded two-scope phone-a-friend
exception explicit without inferring Claude's effective identity from its `opus` alias.
This feedback is not Approval 1.

**Review sequence:** Publication 8 must first pass the unchanged repository-root `python -m pytest`,
then complete plan-review, plan-redline, and plan-wrap with required verdicts PASS, PASS, and READY on
one stable ten-file bundle. Exact-byte verdicts are retained
outside the publication; any blocking verdict or hash drift
returns this status to revision. The standalone proposal maps P01–P10 to Abraham's choices and D01–D10
to the preserved agent defaults.

**Publication-8 review correction record:** This is a reconstructable chronology of superseded
planning candidates, not publication evidence:

- **A - initial six-file candidate:** plan-review returned `FAIL` because the launcher would claim a
  request root before running a baseline gate already known red at clean P7 and because documentation
  gaps remained. No approval, commit, request, or evidence resulted. Abraham then authorized only the
  bounded baseline-gate repair and this Publication-8 revision.
- **B - first eight-file candidate after that authorized repair:** plan-review returned `PASS`; the
  following plan-redline returned `FAIL` on the legacy review-order contradiction, incomplete operator
  chain, proposal order and source metadata, and revision grammar. Correcting those findings changed
  bytes and invalidated the preceding plan-review PASS.
- **C - corrected eight-file candidate:** plan-review returned `PASS`; the following plan-redline
  returned `FAIL` because the same unqualified `defect_inventory_sha256` named both LF-normalized
  builder bytes (`98baaa178e41dc23e5de70e3161de78c66b9c91052c4d0d99295ae1a8928ed37`) and raw CRLF sealed-probe
  bytes (`24c336217fba1a6d1d177b754a34be77275e0c797a50d48ea0a7e5d9401c2752`). Expanding the bundle to
  repair that boundary invalidated both verdicts.
- **D - first ten-file candidate:** its exact-byte tests passed, but fresh plan-review returned `FAIL`
  because monolithic `Run` bypassed `load_prepared` and post-host inventory-digest enforcement, the
  negative tamper regression was missing, and this review provenance was incomplete. Plan-redline and
  plan-wrap did not run. No approval, commit, request, or evidence resulted.
- **E - corrected ten-file candidate after the direct-Run boundary repair:** fresh plan-review returned
  `FAIL` because its negative regression called `execute_review` directly and the documents claimed
  inventory drift produced no report, while production `main()` intentionally publishes bounded
  `AMBIGUOUS` failure evidence for both `Run` and `InvokeSavedHandoff`. Plan-redline and plan-wrap did
  not run. No approval or commit resulted. That review is non-evidentiary, non-authorizing, and
  non-reusable; it created no durable launcher record, receipt, state, request root, or Publication-8
  evidence root.

The current narrow closure makes `Run` reopen its sealed handoff through `load_prepared`. After the
host returns and response-contract handling completes, `execute_review` performs one bounded inventory
read, hashes those bytes against the receipt immediately before inventory JSON parsing and grading, and
then parses those same bytes. Production-path negative tamper regressions drive both `Run` and
`InvokeSavedHandoff` through `main()` and prove that inventory drift fails before grading and before
normal-result reduction or publication. The only final publication is the bounded `AMBIGUOUS` failure
pair, `report.md` plus `MANIFEST.sha256`: it records the integrity failure, fixes
`detected_defect_count` at `0`, keeps uncertainty-bearing reviewer and resolution fields `UNCERTAIN` or
unavailable, and contains no grade or normal/conclusive result. This preserves the established status
contract: `COMPLETE` means bounded evidence publication completed, while `AMBIGUOUS` means the
experiment reached no conclusion. Every external reviewer output above is planning/review context only:
it is non-evidentiary, non-authorizing, non-reusable, and created no durable launcher record, receipt,
state, request root, or Publication-8 evidence root. The current revised ten-file bytes must restart and
complete plan-review `PASS` -> plan-redline `PASS` -> plan-wrap `READY` in that order.

**Revision grammar (not an approval):**

```text
REQUEST ANOTHER REVISION - NOT AN APPROVAL
D01|D02|D03|D04|D05|D06|D07|D08|D09|D10 -> <replacement choice>
Terra Windows sandbox-enforcement recovery -> <requested change>
NP-<NN> -> <requested change>, where <NN> is 01 through 41
Section <section name> -> <requested change>
```

**Implementation authority:** none until Abraham approves the exact reviewed Publication-8 bundle with
the exact recovery sentence. No Publication-8 `Preflight`, `Run`, model call, or implementation step is
authorized before that fresh approval. Publications 3, 4, and 5 supply terminal historical evidence;
Publications 6 and 7 supply immutable approved preclaim records without a request root or consumed Run
lineage.

**Required recovery Approval-1 sentence:**
`Approve Goal NP plan Publication 8 with D01-D10 and the Terra Windows sandbox-enforcement recovery amendment.`
*(Never given. Superseded 2026-08-16 — see the course-change entry below. Retained as history.)*

### Course change — 2026-08-16

Goal NP is **closed unapproved**. Four operator ratifications on 2026-08-16 ended the approval
treadmill and moved delivery to `documentation/codex-parity-delivery-plan.md` (Phase CP), where they
are recorded as P1–P4 in the Decision Inventory:

| # | Ratification | Consequence here |
|---|---|---|
| a | **Terra executor amendment reverted** — implementation is Claude-led | The `gpt-5.6-terra`/`xhigh` envelope above is history; no Codex executor is provisioned |
| b | **Publication 8 closed unapproved; launcher parked** | Its ten-file bundle is committed as historical record; `tools/run-goal-np-terra-bootstrap.ps1` is never invoked. Do not rename it — a path-choke exemption is keyed to that exact path |
| c | **The exhaustive 113-cell qualification matrix downgraded from gate to backlog** | Representative smokes plus a running parity delta log are the gates. Real-host evidence (Phase CP M1–M3) replaces the matrix |
| d | **Additive/destructive track separation** | Additive installs proceed under scoped approvals; destructive legacy retirement and live cutover leave scope entirely for a future plan with its own approval packet |

Why the change: Publications 3–7 consumed five review generations plus an independent boundary audit
without ever producing an approved, executable bundle. Each cycle re-litigated an approval envelope
rather than shipping a skill. Phase CP inverts the order — ship a five-skill pilot to a real host,
measure it, and let recorded deltas rather than a pre-agreed matrix decide what is worth fixing.

What survives from this journal: the format and placement research for Codex skill packages, the
proven `codex exec` + `--output-schema` cross-family result, and the preserved Step-4 work. What does
not survive: the two-approval publication gate, the Terra bootstrap execution path, and the exhaustive
per-skill × per-host matrix.

## Goal A journal

This section records status and evidence only. Acceptance remains in `documentation/skill-mesh-recovery-plan.md`.

**GoalAId:** `goala-20260814T021737Z-1b5ec416`

**Approved contract blob:** `d97b1960b01673ab8922adc806f7c0de76ba33a3`

**Approval:** Abraham approved continuation against this normalized blob in the Goal A session on 2026-08-13.

**Planned branch:** `recovery/goala-20260814T021737Z-1b5ec416`

**Planned worktree:** `%LOCALAPPDATA%\SkillMesh\Worktrees\goala-20260814T021737Z-1b5ec416`

### Step 72: Preserve the exact Step 4 work

**Status:** DONE

**Evidence:** `%LOCALAPPDATA%\SkillMesh\Recovery\skill-mesh-step-4-20260814T021546Z-73e9e215\manifest.json`

The manifest records 14 files, `apply_check=PASS`, `hash_match=PASS`, and the unchanged source index hash. A pre-destination PowerShell stderr failure is retained under `%LOCALAPPDATA%\SkillMesh\Recovery\skill-mesh-step-4-preflight-failure-20260814T021521Z-64adbbf1\`.

### Step 73: Establish canonical plan authority

**Status:** DONE

**Authority commit:** `8d8b57a`

**Issue notes:** [#70](https://github.com/aberson/skill-mesh/issues/70#issuecomment-5288812441), [#71](https://github.com/aberson/skill-mesh/issues/71#issuecomment-5288812561), [#72](https://github.com/aberson/skill-mesh/issues/72#issuecomment-5288812663), [#73](https://github.com/aberson/skill-mesh/issues/73#issuecomment-5288812790), [#74](https://github.com/aberson/skill-mesh/issues/74#issuecomment-5288812922), [#75](https://github.com/aberson/skill-mesh/issues/75#issuecomment-5288813029), [#76](https://github.com/aberson/skill-mesh/issues/76#issuecomment-5288813128), [#77](https://github.com/aberson/skill-mesh/issues/77#issuecomment-5288813238), [#78](https://github.com/aberson/skill-mesh/issues/78#issuecomment-5288813348), [#79](https://github.com/aberson/skill-mesh/issues/79#issuecomment-5288813499), [#80](https://github.com/aberson/skill-mesh/issues/80#issuecomment-5288813627), [#81](https://github.com/aberson/skill-mesh/issues/81#issuecomment-5288813730), [#82](https://github.com/aberson/skill-mesh/issues/82#issuecomment-5288813810), and [#116](https://github.com/aberson/skill-mesh/issues/116#issuecomment-5288813896).

**Bootstrap evidence:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\bootstrap.md`

### Step 74: Prepare the lifecycle fixture

**Status:** DONE

**Candidate commit:** `0c72392ec51da5201c4f3c17272e2b79a32a055d`

**Superseded candidates:** `3a17746fa1d04c24088effd8f3871afe10f1601f`,
`0d06c42916f8953ec37f1a96e89b8a37cf82a77b`

**Evidence:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\evidence-index.md`

**Preflight evidence:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\step75-preflight-timeout.md`

The first Step 75 command stopped before creating an evidence directory, disposable home, or host
process. A read-only diagnostic measured 141 seconds to hash 2.93 GB across 41,435 protected
records. Executed candidate `3a17746fa1d04c24088effd8f3871afe10f1601f` uses fixed 600-second
and 630-second bounds. It passed the exact 262-test focused and package-integrity gate plus three
independent reviews. After the Step 78 full gate exposed a structural mutation-containment gap, the
new candidate `0c72392ec51da5201c4f3c17272e2b79a32a055d` passed the 28-test lifecycle suite,
the 9-test path-choke suite, the ASCII and private-path gates, and two independent reviews. It has
not run against either live host. Full-root coverage and the 100,000-record limit remain unchanged.

### Step 75: Run the lifecycle experiment

**Status:** DONE — both host series returned `AMBIGUOUS` before host invocation

**Executed candidate:** `3a17746fa1d04c24088effd8f3871afe10f1601f`

**Claude evidence:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\lifecycle\lifecycle-claude-20260814T065643Z-e1ea3dd1\a0\report.md`

**Codex evidence:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\lifecycle\lifecycle-codex-20260814T065645Z-34c7074f\a0\report.md`

Protected Codex database files changed during both safety-preflight intervals; attribution is
unavailable. The runner retained valid reports and manifests, removed each disposable home, and
launched no host command. These runs do not support a native-lifecycle conclusion.

### Step 76: Prepare the cross-family fixture

**Status:** DONE

**Candidate commit:** `7b094897a0e7afc4ffecaeac15f20d2d875614c8`

**Superseded candidate:** `8db941720cccbdf28dc1eadb32d51bf3c8c91550`

**Evidence:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\evidence-index.md`

The fixture uses one deterministic synthetic candidate for both directions. This isolates the review handoff. It does not claim that a live Claude-family or GPT-family builder authored the candidate.

The exact final bytes passed 41 focused tests, the private-path gate, PowerShell parsing, and `git diff --check`. Three independent read-only reviews passed each bounded correction. No reviewer host, model, or protected live-home scan ran during candidate preparation.

The first Step 77 `a0` attempt stopped before reviewer launch because its complete 41,437-record snapshot was 19,750,121 bytes, above the 16 MiB general evidence cap. The retained report is `AMBIGUOUS`. The replacement candidate gives only raw snapshot files a separate 64 MiB cap. All other evidence keeps the 16 MiB cap. The 100,000-record and 600-second safety bounds do not change.

The two manual `a1` attempts both started exactly one contained host and cleaned the disposable fixture. Codex refused its intentionally empty working directory because `--skip-git-repo-check` was absent. Claude rejected the standard schema's draft declaration before review. Neither attempt produced a model review. The final correction is limited to those two native CLI preflight mismatches; isolation, model selection, fallback, evidence, and snapshot rules do not change.

### Step 77: Run the cross-family experiment

**Status:** DONE — all four final series returned `AMBIGUOUS`

**Evidence root:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\cross-family\`

**Retained `a0` report:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\cross-family\cross-claude-to-gpt-manual-saved-handoff-20260814T085608Z-cbbf95ed\a0\report.md`

**Retained Codex `a1` report, requested `gpt-5.6-terra`:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\cross-family\cross-claude-to-gpt-manual-saved-handoff-20260814T085608Z-cbbf95ed\a1\report.md`

**Retained Claude-host `a1` report, requested `sonnet`:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\cross-family\cross-gpt-to-claude-manual-saved-handoff-20260814T085608Z-ec7c31e9\a1\report.md`

**Final manual Codex report, requested `gpt-5.6-terra`:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\cross-family\cross-claude-to-gpt-manual-saved-handoff-20260814T085608Z-cbbf95ed\a2\report.md`

**Final manual Claude-host report, requested `sonnet`:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\cross-family\cross-gpt-to-claude-manual-saved-handoff-20260814T085608Z-ec7c31e9\a2\report.md`

**Final dispatcher Codex report, requested `gpt-5.6-terra`:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\cross-family\cross-claude-to-gpt-reviewer-only-dispatcher-20260814T085608Z-40b14e58\a0\report.md`

**Final dispatcher Claude-host report, requested `sonnet`:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\cross-family\cross-gpt-to-claude-reviewer-only-dispatcher-20260814T085608Z-c450d8b6\a0\report.md`

Both Codex runs requested `gpt-5.6-terra`, completed one real review, returned `NEEDS_WORK`, and
detected all three seeded defects. Codex exposed no allowlisted resolved-model field. Protected
database files changed during both intervals; attribution is unavailable. Both Claude-host runs
requested `sonnet` and returned `401` because the saved OAuth token had expired. All four attempts
proved Job Object containment and disposable cleanup. The correction-attempt budget is exhausted.

### Step 78: Prepare Gate A

**Status:** DONE

**Lifecycle summary:** `documentation/evidence/goal-a/goala-20260814T021737Z-1b5ec416/lifecycle-report.md`

**Cross-family summary:** `documentation/evidence/goal-a/goala-20260814T021737Z-1b5ec416/cross-family-report.md`

**Summary manifest:** `documentation/evidence/goal-a/goala-20260814T021737Z-1b5ec416/MANIFEST.sha256`

**Decision packet:** `documentation/decisions/gate-a.md`

**External full gate:** `%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\gate-a-full-gate.md`

The two committed summaries are bound by SHA-256. Every recommendation cites the raw reports and
manifests. Focused experiment and package-integrity tests passed. Both distributions built. The
repository-root full gate passed on the final Goal A candidate recorded in the external report.

## Gate A journal

**Status:** APPROVED

**Final gate action:** `stop`

**Execution status:** STOPPED — approved contract terminal action `stop`

**Proceed eligibility:** INVALID — no architecture is selected and Goal B authorization is `no`.

**Decision locator:** Abraham's 2026-08-14 direct conversation response supplying the exact three
terminal values below after the bounded follow-up result was reported.

| Terminal record field | Approved value |
|---|---|
| Gate action | `stop` |
| Goal B authorization | `no` |
| Live cutover | `not-authorized` |

**Bounded-follow-up outcome:** The exact experiment `goal-a-quiescent-qualification-v1` was invoked
once. Claude lifecycle `a1` returned `FAIL` before the explicit update command because a fresh
consumer returned the candidate v2 marker where the acceptance criterion required installed-v1.
The committed stop rule prevented Codex lifecycle `a1` and the Claude reviewer dispatcher `a0-r1`
from running.

**Claude `a1` evidence:**
`%LOCALAPPDATA%\SkillMesh\Evidence\goala-20260814T021737Z-1b5ec416\lifecycle\lifecycle-claude-20260814T065643Z-e1ea3dd1\a1\report.md`

**Raw evidence hashes:** report
`a3b2a90e4ac72b4964db1650cc4812a0646b9e98f78d178c591f912a36933d4f`; manifest
`33001429c8d2cdf5d22cf4c30fc4590a49a6376451401137b693b30dcc91ddd9`; final external index
`94d26b399bf700b66d986cde6973023eeaafc9325077621718e4ddbaccb7078f`.

**Committed summary hashes:** lifecycle
`64cbfb215d567113cb2b3f7ffef9b66e5883b556ee95568f8b26a3c07d2970b1`; cross-family
`847d58d0479f721d6cc1146ef945a53ee45c54640cbd4780076897790957bdac`; two-report manifest
`301cd34f4667dd56ed17827ea7658c6fba396531fb68f9064d8b12b86dc9be95`.

**Safety and cleanup:** Isolated copied-file authentication passed. All started processes were
Job-contained. Protected live state matched before and after. The disposable home was removed. The
raw provider output reported both Haiku and Sonnet usage, so one resolved model identity is not
established. Raw evidence remains sealed and unchanged.

### Historical bounded-follow-up approval — consumed

**Approval locator:** Abraham's 2026-08-14 conversation response containing `(3) Approve`, directly
answering the immediately preceding authorization prompt that named the exact experiment, commit,
scope, stop rules, and every field below.

**Approved experiment:** `goal-a-quiescent-qualification-v1` in the Gate A packet at commit
`215618be14bbba2aa3130a99dea3fffa96bed071`, with no argument, candidate, attempt, path, scope, or
stop-rule change.

| Approved field | Value |
|---|---|
| Gate action | `bounded-follow-up-experiment` |
| Lifecycle owner for Claude Code | `deferred-by-follow-up` |
| Lifecycle owner for Codex | `deferred-by-follow-up` |
| Step 4 disposition | `deferred-by-follow-up` |
| Cross-family mechanism | `deferred-by-follow-up` |
| Permitted cross-family direction | `deferred-by-follow-up` |
| Copilot disposition | `quarantine` |
| Resolved-identity waiver | `none` |
| Existing control branch | `reference-only` |
| Goal B authorization | `no` |
| Live cutover | `not-authorized` |

**Authentication evidence:** Abraham reported that normal Claude Code authentication was completed
and a 2026-08-14 Haiku smoke call returned the single word `ok`. The smoke ran with an ambient Claude
OAuth environment variable, so it does not independently prove the runner's isolated copied-file
credential path; the runner's disposable `auth status` check remains authoritative. The related
ignored outer-workspace settings correction is outside the Goal A worktree and is not an experiment
input.

**Quota decision:** Abraham reported Claude Max usage at 98 percent used and explicitly chose to run
the one authorized follow-up now rather than wait for reset. A quota or authentication failure is a
stop result. It does not authorize a retry, correction, fallback model, or changed argument.

**Offline handoff:** Abraham reported closing Claude Code, Codex CLI, ChatGPT desktop, VS Code, and
all agent sessions, then running the committed block once from Windows PowerShell 5.1. The resulting
stop condition consumed the authorization. The block must not run again.

Goal A is ended. Phase 2, Goal B, product implementation, Step 4 use, live-home writes, merge, and
live cutover remain locked. No retry, correction, fallback, or additional experiment is authorized.

## Codex checkpoint and freshness follow-up (2026-09-09)

**Status:** DONE at `25b54a5`; this exact root gate and routine Codex installation are
certified in `documentation/findings/codex-checkpoint-followup-gate-25b54a5.txt`. The
preceding `92f0821` root gate failed only its emitted isolation-contract substring assertion;
the follow-up preserves that history and restores the exact canonical sentence. Checkpoint
calls still load task-handoff in the parent; Conversation challenge v2 remains calibrated
and objective. This does not activate deep review. Its separate reviewed proposal remains
on `plan/codex-deep-review-restoration`; consumer deep flags remain unchanged.

## Release v2.0.1 — document output contract (2026-10-26)

**Patch release over v2.0.0; no plan steps, no issues closed. Gate: `tests/package-integrity`,
`tests/distributions`, `tests/release`, `tests/router`, `tests/smoke` — 1453 passed / 1 skipped
(4:41:47, exit 0) at `cbd6544`; the full repo-root suite was not re-run for this patch. Typecheck
and lint are not configured.**

### What was built

- `_shared/document-output.md` — the single owner of where a skill saves an operator-facing
  document and how it reports the location: `docs/<skill-name>/<document-slug>.html` in the target
  repository, repository-relative path as the locator, never a hosted Artifact, on every provider.
- `plan-redline` — the P/D proposal is `docs/plan-redline/<plan-slug>-proposal.html` on Claude,
  Codex and Copilot; `--local-only` is a compatibility no-op; locator gates keep a recorded path and
  replace a stale hosted URL.
- `repo-update` Step 12 — the guided tour is `docs/repo-update/<project-slug>-<phase-or-version>.html`,
  committed path-scoped only after a confirmed push; the `Tour:` line carries the path.
- `plan-expedite` success and halt criteria, provider docs, parity deltas, the model-mapping note,
  the plan-redline and repo-update workflow cards, and every version link follow the file-based
  proposal and v2.0.1.
- Tests: `document-output.md` pinned in `EXPECTED_SHARED_PAYLOAD`; new
  `tests/package-integrity/test_document_output_contract.py` (6 tests); the vendored-citation test
  now derives adapter citations and grades them against the emitted `SKILL.md`.

### Where it landed

Tag `v2.0.1` at `cbd6544` (main fast-forwarded from `ca7ab58`). GitHub release
`skill-mesh-v2.0.1.zip` (440 dist files), SHA-256
`44c92f74e6b8b2587ef9f66f275c0577ccaf8a183179b63f75f248d191ba23e5`. Live claude, gpt and codex
installs were cut over from the checksum-verified bundle; restart host sessions after upgrading.

### Fresh context notes

| Issue | Detail |
|---|---|
| Adapters may cite `<repo>/_shared/<leaf>` | The link gate accepts only that spelling from `skills/*/providers/*.md`; `../../../_shared/<leaf>` escapes the discovery root. `test_vendored_reference_citations_reach_the_payload` grades adapter citations against `dist/<profile>/<skill>/SKILL.md`. |
| Not converted | `judge-ui`, `tier-escalate`, `tier-offload`, `skill-iterate`, `skill-evolve`, `user-brainstorm` still write documents ad hoc; converting them means adding a row to `_shared/document-output.md` and citing it. |
| Pre-edit baselines of the slow suites are waste | The two heavy suites take ~3.5–4.5 h; for a doc-format patch run the post-change gate once. |

## Release v2.0.2 — wrap clarity and safe build-worktree cleanup (2026-10-29)

**Patch release over v2.0.1. Final staged package-integrity gate: 692 passed / 3 skipped;
440 distribution files checksummed. The broader root suite was stopped at 24% with no failures at
the operator's request to avoid over-testing.**

### What was built

- `repo-wrap` now reconciles redundant `build-step-*` worktrees only after a successful pushed
  closeout. It removes only clean, unlocked, stale worktrees with no unique patch, uses ordinary
  `git worktree remove`, preserves branches, and keeps/reports every uncertain case.
- The v2.0.2 wrap updates also make `session-wrap` and `user-wrap` surface open work more plainly.
- Provider packages, workflow artifacts, version references, and focused package-integrity coverage
  were updated together.

### Where it landed

Tag `v2.0.2` at `f6e6c62`. GitHub release `skill-mesh-v2.0.2.zip`, SHA-256
`19dd9649381f1ca5fad100b7a6d0455403f61707276687f76c9e53b24c2ae73a`. Live Claude, GPT, and
Codex installs were cut over from the staged bundle; the installed `repo-wrap/core.md` hashes match
their respective release payloads. Restart host sessions after upgrading.

## v3 program (2026-11-12)

- Execution status for skill-mesh v3 work is owned here, in this `plan.md` (v3 decision
  sheet item 1, approved 2026-11-11). The workspace Toolkit program keeps only cross-project
  selection and sequencing.
- The v3 program plan and its decisions live in the coding root's
  `docs/skill-mesh-3-review/` folder (decision sheet of 2026-11-11; the folder README is
  the decision notebook).
- v3 building started 2026-11-12. Each v3 plan records its own step status on its
  `**Status:**` lines; read those, not this section:
  `documentation/v3-user-pm-revamp-plan.md`, `documentation/v3-guard-plan.md`,
  `documentation/v3-catalog-gate-plan.md` (Step 8 only for v3; the rest moved to v4 on 2026-11-13, see the v4 program section, V4-8),
  `documentation/v3-catalog-cleanup-plan.md`, `documentation/v3-inbox-hooks-plan.md` and
  `documentation/v3-release-plan.md`.
- Issue hygiene 2026-11-13: step issues closed where the plan records DONE or MET; the
  deferred catalog-gate step issues carried the `deferred: v3.1` label; on 2026-11-13 they were relabelled `deferred: v4` (V4-8).

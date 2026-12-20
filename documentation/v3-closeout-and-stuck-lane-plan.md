# Skill Mesh: v3 close-out (v3.0.5) and stuck-lane behaviour

**State:** reviewed and wrapped 2026-12-02; placed in this repository 2026-12-03; implementation pending. **Placement:** this is `documentation/v3-closeout-and-stuck-lane-plan.md`, linked from
`plan.md` after the `kit-wording/no-automatic-fable` lane's source landed. Paths below are relative to
the Skill Mesh repository unless they start with `<coding-root>/`.

**Parent:** `plan.md`, sections "v4 program" and "Patch fix list". This plan closes the patch
list for v3, records what v3 actually shipped, and delivers park-and-continue as v3.1.0. It uses
plan-local step numbers, as `documentation/core-companion-plan.md` does. Two of its steps are
that plan's Steps 19 and 20 and keep their issues (#298, #299).

**Try-it point (one for the milestone):** the operator runs one "what is installed and is it
intact" check and sees both hosts report release v3.0.5; then blocks one step on purpose in a
throwaway project and sees the run park that step, skip what depends on it, finish the rest
and report what was parked.

**Retires (Part 3):** the companion pins at tripwire `v0.1.2` and Passing Notes `v0.1.0`.

**Retires:** the open patch-list rows F6, F4, F2, P2, P4 as a v3 queue; the "nothing is built"
status text; the rule that any blocked step ends the whole phase; the last automatic Fable
route; the v2.0.1 router target; ledger schema 1 as the current schema.

## 1. What This Feature Does

It lets v3 be called finished and makes an unattended build run survive a stuck step.

Proposal: docs/plan-redline/coding-root-skill-mesh-v3-closeout-and-stuck-lane-plan-proposal.html

- **Part 1, release v3.0.5 (the v3 close-out patch).** Safety wording in agent prompts, no
  automatic Fable anywhere, an install record that can prove which release is installed, a
  plan file that matches reality, and the core companion on by default.
- **Part 3, release v3.1.1 (added 2026-12-02).** The companion installer registers tripwire's
  guard hook and pins the new tripwire and Passing Notes releases. It waits on those two
  projects' tags and does not hold up Part 2.
- **Part 2, release v3.1.0.** When a step is blocked, when reviewers cannot be had,
  or when a guard denies an action, the run parks that item and continues with work that does
  not depend on it. When credits run out, the run stops cleanly with one note.

Beneficiary: the operator, who leaves builds running overnight on builder lanes (Claude windows in the first milestone).
Reason: 29 recorded stops of unattended work, of which a blocked step ending a whole phase
and reviewer or quota shortages are recurring causes
(`<coding-root>/docs/two-computers/away-check-findings.html`).

## 2. Existing Context

- **Released at drafting:** tags `v3.0.0` to `v3.0.4`; `main` then equalled `origin/main` at `98a4e67`. The no-automatic-Fable wording later landed at `6eb9d7c`, before this plan was placed. `plan.md`
  was last edited 2026-11-17 and has no record of v3.0.3 or v3.0.4.
- **A blocked step stops the phase.** `skills/build-phase/core.md` section 2c classifies
  everything except `PASS` / `DEFERRED-TO-UAT` with a null halt as BLOCKED (lines 655-679).
  Section 2g says "BLOCKED from build-step: update plan ..., post to issue, stop, wait for
  user" (line 1110). The BLOCKED issue comment says "Phase paused. Steps N+1 through
  <last> are pending" (line 1011).
- **The verdict classifier** is `_shared/build_step_verdict.py`, `classify_verdict(...)` (line
  164), default-deny. The verdict sidecar (the small signed JSON file build-step writes and
  build-phase reads) has a closed field list: `SIGNED_FIELDS` (lines 89-97: `schema_version`, `timestamp`, `run_id`, `writer`, `result`,
  `halt`, `summary`),
  `SCHEMA_VERSION = 2` (line 87), and lines 223-225 return BLOCKED when the file's keys are
  not exactly `SIGNED_FIELDS` plus `signature`. An extra field therefore reads as BLOCKED.
  Writers: `translate_build_step_verdict` / `write_verdict` (lines 263-386) and the service
  `write` request keys (line 108). Readers: `skills/build-phase/core.md` section 2c (lines
  655-679) and `skills/build-phase/providers/codex.md` (lines 9, 22, 25, 35). Tests that pin
  the field list: `tests/distributions/test_distributions.py`,
  `tests/package-integrity/test_codex_agent_isolation_contract.py`,
  `tests/package-integrity/test_codex_capability_claims_honesty.py`,
  `tests/distributions/test_lane_inbox_hooks.py` (the "Reason:" shape). Generated copies
  under `dist/` come from `tools/build-distributions.ps1`.
- **Halt contract.** `<coding-root>/.claude/rules/code-quality.md`, "Build-phase halt
  contract", is the one owner of the five halt classes. The wording is carried in this
  repository too: a search for `halt class|halt allowlist|Build-phase halt contract` under
  `skills/` finds 27 lines in 10 files (build-phase core and its Codex and GPT adapters,
  build-queue core, build-step core and its Codex and GPT adapters, review-deep core,
  skill-iterate core, task-handoff core). Search root: `skills/` only; `_shared/`, `tests/`
  and `documentation/` were not searched and Step 12 must search them.
- **Phone-a-friend.** The `kit-wording/no-automatic-fable` work landed on `main` at `6eb9d7c`.
  `skills/build-step/core.md` reads "Codex Astra only, at most once per run, advisory; unavailable on Claude".
  That lane's pack run
  ended `1 failed, 647 passed, 176 errors`; the errors are a Temp path the Codex sandbox could
  not reach, and one failure is unexplained
  (`<coding-root>/docs/two-computers/evidence/kit-wording/commands-and-status.txt`).
- **Install ledger.** `tools/install-skill-mesh.ps1`: `ledger_version = 1` (line 636), the
  version check (line 688), `Write-Ledger` (line 699), `New-InstallEntry` (line 1196),
  `-Companions` default `'none'` (lines 179-180). `tools/inspect-host-install.ps1` takes one
  `-TargetHome` (line 122, aliases `Home` and `Destination`) and checks
  `$LEDGER_VERSION_EXPECTED` (lines 178, 536-537); it does not compare owned-file hashes.
  `tools/release.ps1` writes `CHECKSUMS.txt` (line 286).
- **Four tools reject any ledger that is not schema 1** (a strict not-equal check, treated as
  corrupt): `tools/install-skill-mesh.ps1` (lines 636, 641, 688-692),
  `tools/inspect-host-install.ps1` (178, 536-537), `tools/probe-codex-skills.ps1` (121,
  494-498) and `tools/migrate-legacy-install.ps1` (183, 1255, 2707-2713; it also writes
  schema 1 at line 1361). Tests that pin version 1: `tests/distributions/test_distributions.py`
  (2539, 3151), `test_host_inspect.py` (671), `test_legacy_migration.py` (1642),
  `legacy_install_fixtures.py` (203, 330, 340). Docs that describe the ledger:
  `documentation/v2-installation.md`, `troubleshooting.md`, `host-discovery.md`. Tools that
  use the ledger by name without reading its version need no change:
  `tools/install-companions.ps1`, `tools/production_record_contract.py`.
- **Router shim.** `tools/gen-router-shim.ps1 -Destination <dir>` writes
  `<dir>/.claude/lib/skill-router.ps1`, a thin launcher that forwards to a runtime router.
  The installer does not call it. The coding root's copy still targets release v2.0.1.
  Tests: `tests/router/test_shim_parity.py`, `tests/package-integrity/test_cutover_handoff.py`.
- **Step 16 base after Step 5 (merge `73bfd71`).**
  `tools/skill-mesh-router-shim.ps1` owns the exact shim bytes; the generator uses it and
  `tools/inspect-host-install.ps1` compares those bytes using a verifier-trusted allowed
  shim home. The installer still writes ledger schema 2, has no `-RouterShimHome`, does
  not own `runtime/skill-router.ps1`, and has no `router_shims` or `shared_runtime`
  ledger fields. The verifier's temporary ledger- or entry-scoped shim-record reader
  is compatibility code, not Step 16 ownership.
- **Review-deep prompts.** There are no separate lens prompt files; the lens prompts are
  inline in `skills/review-deep/core.md` and `skills/review-deep/providers/{claude,codex,gpt}.md`.
- **Depends on.** The step field exists (`skills/plan-feature/core.md` lines 120, 124;
  `skills/plan-init/core.md` line 240), but build-phase uses it only as a hint for steps that
  could run in parallel (`skills/build-phase/core.md` line 212). Nothing parks or holds today.
- **Halt classes today** (`skills/build-phase/core.md` lines 47-51): (1) a conditional step's
  condition errored, (2) a quality-gate hard fail, (3) stop-and-audit (the same bug shape a
  third time), (4) a wait step, (5) a merge conflict; plus the Step 0 input defects. Other
  carriers of the "blocked ends the phase" wording: build-phase core lines 1011, 1114-1118
  and the `build-phase paused` report at 1184; `_shared/lane-inbox-hooks.md` line 190.
- **Measured today (read-only):** all 132 Claude and 130 Codex ledger-owned files match
  v3.0.4 bytes, but v3.0.3 and v3.0.4 shipped identical distributions, so the tag cannot be
  proven. The router shim in the consumer home targets release v2.0.1
  (`<coding-root>/docs/toolkit-v4/evidence/findings-m-installed-release-proof.md`).
- **Companion installer.** `config/companions.json` pins each member project at a tag:
  tripwire at `v0.1.2` (lines 138-170, with one hook record per host named `pretool`: Claude
  on `Bash|PowerShell`, Codex on `^Bash$`) and Passing Notes at `v0.1.0` (line 87).
  `tools/install-companions.ps1` mentions tripwire at lines 53, 172, 855-859 and 970-976, and
  its ledger check is hard-coded to the tripwire `pretool` destination. Other files that
  know about tripwire's hook: `tools/companions.py`, `tools/companion_settings.py`,
  `tests/companions/test_companions_install.py`, `test_companion_codex_hooks.py`,
  `test_companion_hooks.py`, `test_contracts.py`, `test_manifest.py`,
  `tests/distributions/test_path_choke_point.py`, `tests/behavioural/test_lesson_observations.py`.
- **Representative skills.** `plan-init` and `build-phase` are two of the four skills in
  `tests/fixtures/representative_skills.json`; editing their `core.md` requires regenerating
  `documentation/release-candidate-report.md` in the same change (repository `CLAUDE.md`).

### Terms

- **Coding root, `<coding-root>`:** the parent folder and repository that holds the nested project repositories. A path that starts with `<coding-root>/` is in that repository, not this one.
- **Lane, main:** a lane is one agent window working an assignment, registered with Passing Notes. A project's `main` lane coordinates its lanes and is the only one that carries the operator's word.
- **Advisor:** the window the operator talks to about plans and status. It is a lane like any other and carries no authority.
- **Fable, Astra:** Fable is the top Claude model and is never used automatically. Astra is the stronger model on the Codex host that a build step may ask once for a diagnosis.
- **Piece C, piece D, lettered and numbered decisions (J, P, Q, R, S, T, V, I-6, 8):** rows in the operator's decision log, `<coding-root>/docs/toolkit-v4/decisions.md`. Piece C is "what a stuck lane does"; piece D is "guards that deny". Each one this plan relies on is restated in section 6.
- **Patch-list rows F6, F4, F2, P2, P4:** named rows in the "Patch fix list" of this repository's `plan.md`. F6 is the SAFETY block of Step 2; the other four move to a v4 list in Step 6.
- **V4-6, V4-7, V4-10:** numbered phases of the v4 program in `plan.md`. V4-7 retires the GPT adapters; V4-10 is the core companion work whose Steps 19 and 20 are this plan's Steps 8 and 9.
- **The pack:** `python tools/change_pack.py`, this repository's per-change test set.
- **Representative skills:** the four skills listed in `tests/fixtures/representative_skills.json`; editing one of their `core.md` files means regenerating `documentation/release-candidate-report.md` in the same change.
- **Companion, member:** the companion is the set of separate utility projects (members), such as Passing Notes and tripwire, that this repository's installer can install beside the skills, each pinned at a tag in `config/companions.json`.
- **Host home, consumer home:** a host home is where a host keeps its installed skills (the user's `.claude` or `.codex` folder). A consumer home is a project folder that uses them and holds its own `.claude/lib`.
- **Verdict sidecar:** the small signed JSON file a build step writes with its result, which build-phase reads to decide ADVANCE or BLOCKED.

### What Step 8 checks

Step 8 is Step 19 of `documentation/core-companion-plan.md` (issue #298). On a disposable
Windows user profile that starts with only Python, uv and Git, the operator downloads the
release zip, verifies its SHA-256, runs the one documented install command with
`-Companions core`, and confirms: (1) each core member's health line; (2) the lane skills are
present; (3) the role files are present, if switchboard's row is `core` in the release under
test; (4) the tripwire hook adds a note on a known-bad command (`git add -A` at a coding
root) and does not block it; (5) the Passing Notes Stop hook is registered; (6) find-again is
not installed; (7) `plan-feature` reports find-again as absent and does not error; (8) a
skill that calls drift-ranger records an intent, not the fallback; (9) `-Uninstall` leaves a
clean profile.

## 3. Scope

**In:** the two parts above; the plan-format fields "Try-it point" and "Retires".

**Out:** accepting permission requests by default (waits for deny guards in tripwire); the
work queue (swarm-forge); skills reading model choices from Switchboard; removing the GPT
adapters (V4-7); the skill-optimization cycle; code cards in the repo-update tour; lane-rule
text (owned by Passing Notes, planned there); how running lanes move to a new install (the
operator handles that at install time).

## 4. Impact Analysis

| File or interface | Change | Reason | Verified evidence |
|---|---|---|---|
| `skills/build-step/core.md`, `providers/{claude,codex,gpt}.md` | Land the Astra-only diagnosis arm; add the SAFETY block; add the reviewer-shortage ladder and two outcome reasons | F6; no automatic Fable; piece C | Branch diff exists; lines 128, 715-723, 746 read |
| `skills/review-deep/core.md`, `skills/review-deep/providers/{claude,codex,gpt}.md` | SAFETY block | F6 | `plan.md` patch list row F6; no separate lens prompt files exist |
| `tools/release.ps1` | Write a release identity file beside `CHECKSUMS.txt` | Tag cannot be proven from bytes | Line 286 read |
| `tools/install-skill-mesh.ps1` | Ledger schema 2 with release identity and default `-Companions core`; Step 16 adds schema 3, shared runtime ownership and recorded shim regeneration | Provable installs; companion Step 20; redline D6; operator design A, 2026-12-19 | Schema 2 and absent Step 16 fields verified at merge `73bfd71` |
| Ledger schema (shared) | Step 4 moves `ledger_version` 1 to 2; Step 16 moves 2 to 3 for top-level shim and runtime ownership | Every reader must accept supported prior versions and the new one | Four readers at merge `73bfd71`: `install-skill-mesh.ps1`, `inspect-host-install.ps1`, `probe-codex-skills.ps1`, `migrate-legacy-install.ps1`; Step 16 updates all four and their tests |
| `tools/inspect-host-install.ps1` | Accepts schema 1 and 2 (Step 4); `-VerifyInstall`, several homes (Step 5) | One check for both hosts | Lines 117-127, 178, 536-537 read |
| `skills/build-phase/core.md`, `providers/{codex,gpt}.md` | Park and continue; closing report | A blocked step must not end the run | Lines 655-679, 989-1016, 1108-1118 read |
| `_shared/build_step_verdict.py` | Sidecar schema 3: `reason_class` joins the signed fields; the reader accepts schema 2 and 3; the ADVANCE / BLOCKED rule is unchanged; this file is the one owner of the five reason names | Keep default-deny intact; the closed field list rejects an unsigned extra field | Lines 87, 89-97, 108, 164, 223-225, 263-386 read |
| The 10 carrier files under `skills/` and `_shared/lane-inbox-hooks.md` | Halt contract gains "park" beside "stop" | Identical wording | Search above |
| `<coding-root>/.claude/rules/code-quality.md` (the owner; another repository) | Same text, applied by dev main from `documentation/halt-contract-owner-text.md` | A Skill Mesh build cannot commit a coding-root file | Heading at line 45; six more coding-root files mention the contract (`.claude/references/advisory-call-convention.md`, `model-mapping.md`, `model-tiering.md`, `plan-and-issue-flow.md`, `.claude/rules/advisory-calls.md`, `.claude/references/tests/test_advisory_convention_stub.py`) |
| `_shared/step-authoring.md`, `skills/plan-feature/core.md`, `skills/plan-init/core.md`, `skills/plan-review/core.md` | Required "Try-it point" and "Retires"; plan-review checks `Depends on` | Operator decisions J, Q, V; redline R7, R8 | plan-feature core read in full; neither field exists in any of the four today |
| `config/companions.json`, `tools/install-companions.ps1`, `tools/companions.py`, `tools/companion_settings.py` | Pins move to tripwire `v0.2.0` and Passing Notes `v0.2.0`; a second tripwire hook record (the guard hook) per host | The guard hook must be installed before it can watch; fresh installs must get the new lane rules | Lines listed in section 2 |
| `plan.md`, `CLAUDE.md` | Status brought up to date; "v2" boundary becomes "v3" | Stale | Read today |

## 5. New Components

- `RELEASE-IDENTITY.json` in the release stage, beside `CHECKSUMS.txt`.
- `documentation/halt-contract-owner-text.md`: the exact halt-contract text for the coding
  root's owner file (Step 12).
- A copyable four-step fixture plan for the try-it run (Step 13).
- No new module, service or dependency.

`RELEASE-IDENTITY.json` shape:

| field | type | note |
|---|---|---|
| `release_tag` | string or null | the tag on the source commit; null when untagged, never guessed |
| `source_commit` | string | full commit SHA |
| `dist_checksums_sha256` | string | SHA-256 of `CHECKSUMS.txt` |
| `file_counts` | object | provider name to file count |

Ledger schema 2 adds to each install entry: `release_tag`, `source_commit`,
`dist_checksums_sha256` (copied from the identity file, or the string `unknown`),
`installed_at_utc` (ISO 8601 UTC), and `installer_version`.

Step 16 advances the ledger to schema 3. At the top level, alongside `installs`, it
adds `router_shims` (sorted by canonical ordinal path) and `shared_runtime`.
Each shim record is `{path,target,sha256}`: the canonical
`<explicit-home>/.claude/lib/skill-router.ps1`, the canonical installed runtime
router target, and the SHA-256 of the last installer-authored shim bytes. The
single `shared_runtime:{path,sha256}` records the installer-owned
`<install-home>/runtime/skill-router.ps1` and its last installed bytes, independent
of any provider entry. A recorded shim path is never write authority by itself:
each write re-derives the allowed descendant from its explicit home, rejects
reparse paths, and checks an existing shim against its recorded prior digest.
Schema 1 and 2 ledgers remain readable for migration; an unknown version is refused.

Stop reasons (`reason_class` in the verdict sidecar, schema 3). Owner:
`_shared/build_step_verdict.py`; every other file cites these names, never redefines them.

| value | selected when | build-phase does |
|---|---|---|
| `findings` | reviewers returned blocking findings that the fix loop did not clear | park the step |
| `reviewers_unavailable` | reviewers could not be dispatched, or quota was used up, after the ladder in Step 11 | park the step |
| `guard_denied` | a guard hook's deny message stopped an action the step needed | park the step |
| `out_of_credits` | the host returned its credit or spend-limit error on a dispatch | stop the run cleanly |
| `run_state` | anything else: a dirty tree, a missing tool, invalid input, a failed quality gate, stop-and-audit, or a cause that matches none of the above | park the step |

A sidecar with no `reason_class` (schema 2) and a non-advancing result is treated as `run_state`.

## 6. Design Decisions

| Choice | Decision | Provenance | Rationale | Alternatives or unresolved state |
|---|---|---|---|---|
| What "v3 finished" means | F6 in v3.0.5; F4, F2, P2, P4 move to v4; `plan.md` updated; install record gains identity | operator, 2026-12-02 | Stated in the Advisor window | none |
| Stronger-model help | Astra only, Codex host only, once per run; on Claude report and move on; never Fable | operator | Budget blowouts from automatic Fable | none |
| Blocked step | Park it, never build a dependant, continue with independent steps | operator (piece C) | A blocked step must not end the run | none |
| Out of credits | Stop cleanly: one note, card update, nothing further | operator (piece C) | Avoid a retry storm | none |
| Reviewers unavailable or quota used up | Smaller batches where that fits, tell the coordinator, ask Astra once on a Codex host (none on Claude), then park. Smaller batches means running the same reviewers one at a time instead of together; it never means fewer reviewers. | operator (piece C) | As decided | none |
| Guard denied an action | Park the item; only the operator overrides | operator (decision S) | A false alarm must not stop a night | none |
| Name of the Part 2 release | `v3.1.0` | operator, 2026-12-02 (redline D1) | Chosen over the drafted `v4.0.0-alpha.1` | none |
| Steps without `Depends on` | Treated as depending on every earlier step | agent default, accepted by the operator 2026-12-02 | Never build on a parked step by accident | none |
| Red main after a merge, merge conflict, wait step, Step 0 input defects | Still stop the whole run | agent default, accepted by the operator 2026-12-02 | Building on a red or conflicted tree is unsafe | Park on merge conflict: not chosen; revisit after the first unattended night |
| A conditional step whose condition errors, a step's own failed quality gate, stop-and-audit | Park the step (stop-and-audit also sends the coordinator note); none stops the run | operator, 2026-12-02 (redline R3) | Nothing has been merged when these fire | none |
| Ledger with no identity (schema 1) | `-VerifyInstall` reports "identity unknown" as a warning, exit 0; a changed or missing owned file is a failure, exit non-zero | agent default, accepted by the operator 2026-12-02 | Today's installs are intact but unlabelled | none |
| Release identity contents | Tag, source commit, SHA-256 of `CHECKSUMS.txt`, file counts. No timestamp | inference, accepted by the operator 2026-12-02 | `release.ps1` must stay byte-identical across runs | none |
| Router shim | The installer regenerates it automatically (Step 16); `-VerifyInstall` reports its target | operator, 2026-12-02 (redline D6) | The shim must not lag the installed release | none |
| Which shims the installer regenerates | Every shim recorded in the ledger, on every install; a shim home is recorded the first time it is named with `-RouterShimHome <dir>`. Without a recorded home and without the flag, nothing is written | agent default | The shim lives in a consumer project, not a host home, so the installer must be told once where it is; never write into a tree it was not pointed at | Scan for shims: not chosen (writes outside the install target) |
| Shim and runtime ownership | Design A: top-level `router_shims` records `{path,target,sha256}` and top-level `shared_runtime:{path,sha256}`; one provider-shared router remains while any provider or recorded shim uses it | operator, 2026-12-19 (decision 6) | The prior digest distinguishes installer-authored bytes from foreign edits; provider uninstall cannot orphan a recorded shim | none |
| Which release carries the new pins and the guard hook | A third release, `v3.1.1`, after `v3.1.0` | agent default, accepted by the operator 2026-12-02 | The operator put stuck-lane rules before guards; `v3.1.0` must not wait for tripwire's probe and build | Put them in `v3.1.0`: one release fewer, but park-and-continue waits on tripwire |
| Verdict sidecar change | Schema 3 with `reason_class` signed; the reader accepts 2 and 3 | operator, 2026-12-02 (redline R1) | The closed, signed field list rejects an extra field | none |
| Who lands the Astra-only change | Lane `kit-wording` finishes it and main merges; Step 1 verifies | operator, 2026-12-02 (redline R6) | The lane already holds the work | none |
| New plan-review blocker for missing "Try-it point" / "Retires" | Blocker only for a plan with no built step; a reminder for a plan already under way; "Retires: nothing" needs a stated reason | operator, 2026-12-02 (redline R7) | Do not fail every existing plan | none |
| Coding-root half of the halt contract | Step 12 produces the text; dev main applies it in a coding-root commit before Step 15 | operator, 2026-12-02 (redline R4) | A Skill Mesh build cannot commit a coding-root file | none |

**Intent check (fallback).** No drift-ranger record exists for this work (`drift-ranger list`
shows `skill-mesh-v2-release` only). Saved intent used instead:
`<coding-root>/docs/toolkit-v4/decisions.md`. This closes: v3 can be called finished and
proven installed; a stuck step no longer ends a night. Done means: the try-it point above
passes on both hosts.

## 7. Build Steps

### Part 1: release v3.0.5

Order note: Step 8 is the operator's and is run before the Part 1 build starts. It tests
today's explicit `-Companions core` install and needs none of Steps 1 to 7. Steps 9 and 10
wait on its result. Step 16 is numbered out of sequence because it was added at redline; it
sits here, before Step 10, and other plans' references to Steps 1 to 15 stay valid.

### Step 1: Verify "no automatic Fable" landed
- **Problem:** The Astra-only diagnosis arm is being landed by lane `kit-wording` (merged by main); this plan must prove it landed and not rebuild it.
- **Type:** code
- **Issue:** #
- **Flags:** --reviewers code
- **Files:** `skills/build-step/core.md`, `skills/build-step/providers/claude.md`, `skills/build-step/providers/codex.md`, `skills/build-step/providers/gpt.md`
- **Produces:** a green pack record on `main` after the `kit-wording/no-automatic-fable` merge, and the Fable search result. No rebuild of the change. When the merge is not on `main`, the step ends blocked and names lane `kit-wording` as the owner.
- **Done when:** `git merge-base --is-ancestor` shows the lane's commit on `main`; `python tools/change_pack.py --evidence <file>` exits 0 with TEMP and TMP pointed at a folder the sandbox can write; the one earlier failure is explained in the evidence file; a search of `skills/` and `config/` for a model binding to Fable finds none, and the seven non-automatic mentions listed in `<coding-root>/docs/two-computers/evidence/kit-wording/other-fable-mentions.txt` are unchanged.
- **Depends on:** none

### Step 2: SAFETY block in build and review agent prompts (F6)
- **Problem:** A developer agent opened a desktop credential prompt and a reviewer created a folder at a drive root.
- **Type:** code
- **Issue:** #
- **Flags:** --reviewers code
- **Files:** `skills/build-step/core.md`, `skills/review-deep/core.md`, `skills/review-deep/providers/claude.md`, `skills/review-deep/providers/codex.md`, `skills/review-deep/providers/gpt.md`, one new test under `tests/package-integrity/`
- **Produces:** one SAFETY block (no `-Credential`, `Read-Host` or other prompt sources; every configured path under Temp; nothing at a drive root) present in each agent prompt the two skills dispatch.
- **Done when:** a package-integrity test fails if any dispatched prompt template lacks the block, and passes on the change; the pack is green.
- **Depends on:** 1

<!-- autofix-applied: 2026-12-02 -->
### Step 3: Release writes its identity
- **Problem:** Two releases shipped identical distributions, so bytes cannot say which is installed.
- **Type:** code
- **Issue:** #
- **Flags:** --reviewers deep
- **Files:** `tools/release.ps1`, `tools/release_checks.py`, tests under `tests/release/`
- **Produces:** `RELEASE-IDENTITY.json` beside `CHECKSUMS.txt`: tag, source commit, SHA-256 of `CHECKSUMS.txt`, file count per provider.
- **Done when:** two runs of `powershell -File tools/release.ps1` on the same commit produce byte-identical identity files; a run on an untagged commit records the tag as absent, not guessed; the release tests pass.
- **Depends on:** none

### Step 4: Ledger schema 2 records what was installed
- **Problem:** The install ledger has no release identity, install time or installer version.
- **Type:** code
- **Issue:** #
- **Flags:** --reviewers deep
- **Files:** `tools/install-skill-mesh.ps1`, `tools/inspect-host-install.ps1`, `tools/probe-codex-skills.ps1`, `tools/migrate-legacy-install.ps1`, `tests/distributions/test_distributions.py`, `tests/distributions/test_host_inspect.py`, `tests/distributions/test_legacy_migration.py`, `tests/distributions/legacy_install_fixtures.py`, `documentation/v2-installation.md`, `documentation/troubleshooting.md`, `documentation/host-discovery.md`
- **Produces:** ledger entries with `release_tag`, `source_commit`, `dist_checksums_sha256`, `installed_at_utc`, `installer_version`; schema 1 ledgers still read and are rewritten as schema 2 only by a real install, with unknown fields recorded as unknown. All four strict readers named in section 2 accept schema 1 and 2 in this same change (any other version is still corrupt); the migration tool keeps writing what it reads.
- **Done when:** the step's record holds a table of every reader of `ledger_version` in `tools/`, `runtime/` and `tests/` (a fresh search, compared with the list in section 2) with a verdict per site; each of the four tools is run against a schema 1 and a schema 2 fixture ledger and reports neither as corrupt, and a schema 99 ledger is still rejected; an integration test installs from a staged release through `install-skill-mesh.ps1` and reads the identity back; a schema 1 ledger survives install, uninstall and reinstall with no owned file lost; installing from a `dist` with no identity file records "unknown" and still installs.
- **Depends on:** 3

### Step 5: One check: what is installed, and is it intact
- **Problem:** No command answers "which release is on each host, and has anything changed".
- **Type:** code
- **Issue:** #
- **Flags:** --reviewers code
- **Files:** `tools/inspect-host-install.ps1`, tests beside its existing tests
- **Produces:** `-VerifyInstall` and an array-valued `-TargetHome`; per home: tag, commit, checksum, owned, missing, changed, extras, and the router shim's target.
- **Done when:** against a fixture home the check reports a changed owned file and exits non-zero; against an intact schema 2 home it prints the identity and exits 0; against a schema 1 home it prints "identity unknown" as a warning and exits 0; it writes nothing.
- **Depends on:** 4

### Step 6: Plan file and instructions match reality
- **Problem:** `plan.md` says nothing in v4 is built and omits two releases; `CLAUDE.md` says v2 is the only supported line.
- **Type:** code
- **Issue:** #
- **Flags:** --reviewers code
- **Files:** `plan.md`, `CLAUDE.md`, `documentation/core-companion-plan.md` (status lines only)
- **Produces:** release records for v3.0.3 and v3.0.4 taken from their tag messages; a corrected v4 table (V4-6 through Step 116, V4-10 at 19 of 21, Step 21 shipped in v3.0.4); F4, F2, P2 and P4 moved to a v4 list; the version boundary reading v3; a link to this plan.
- **Done when:** every status claim added cites a commit or tag that `git show` resolves; `tests/package-integrity` passes (it gates absolute user paths in committed files).
- **Depends on:** none

### Step 7: Plans must name a try-it point and what they retire
- **Problem:** Nothing makes a plan say how the operator will try the result or what it removes.
- **Type:** code
- **Issue:** #
- **Flags:** --reviewers code
- **Files:** `_shared/step-authoring.md`, `skills/plan-feature/core.md`, `skills/plan-init/core.md`, `skills/plan-review/core.md`, `documentation/release-candidate-report.md`, their package-integrity tests
- **Produces:** a required plan-level "Try-it point" (one per milestone: three to five things to do, what to expect) and a required "Retires" line; plan-review raises a Blocker when either is missing or empty in a plan with no built step (no step marked DONE), and a Reminder in a plan already under way; "Retires: nothing" passes only with a stated reason. plan-review also checks every `Depends on`: each number names a real step that comes earlier, else a Blocker.
- **Done when:** a fixture plan without the two fields and with no built step gets a Blocker from the plan-review check, the same plan with one DONE step gets a Reminder, and one with both fields gets neither; a fixture whose `Depends on` names a later or missing step gets a Blocker; `python tools/change_pack.py --rc-report` is green and the regenerated report is in the same change.
- **Depends on:** none

### Step 8: Fresh-user acceptance of the companion install
- **Problem:** A new user's one-command install has never been run (core-companion plan Step 19).
- **Type:** operator
- **Issue:** #298
- **Flags:** none
- **Files:** none
- **Produces:** PASS or FAIL per check in issue #298, as that step defines.
- **Done when:** the operator has recorded each check with command output.
- **Depends on:** none

### Step 9: Companions on by default, core only
- **Problem:** `-Companions` still defaults to `none` (core-companion plan Step 20).
- **Type:** code
- **Issue:** #299
- **Flags:** --reviewers deep
- **Files:** `tools/install-skill-mesh.ps1`, `documentation/v2-installation.md`, the companion install tests
- **Produces:** default `-Companions core`, with `all` and `none` documented.
- **Done when:** the default-install integration test installs the core members and their hooks and no optional member; `-Companions none` reproduces the skill-only install byte for byte.
- **Depends on:** 4, 8

### Step 16: The installer regenerates the router shim
- **Problem:** The router shim in a consumer project still targets release v2.0.1 because nothing regenerates it at install.
- **Type:** code
- **Issue:** #
- **Flags:** --reviewers deep
- **Files:** `tools/install-skill-mesh.ps1`, `tools/migrate-legacy-install.ps1`, `tools/inspect-host-install.ps1`, `tools/probe-codex-skills.ps1`, `tests/distributions/test_distributions.py`, `tests/distributions/test_legacy_migration.py`, `tests/distributions/legacy_install_fixtures.py`, `tests/distributions/test_host_inspect.py`, `tests/distributions/test_path_choke_point.py` if its writer inventory changes, `tests/router/test_shim_parity.py`, `documentation/v2-installation.md`, and `documentation/host-discovery.md` and `documentation/troubleshooting.md` where their ledger contract changes. Update `tests/package-integrity/test_cutover_handoff.py` and its handoff document if overwrite semantics change. Reuse Step 5's `tools/skill-mesh-router-shim.ps1` exact-byte renderer; change `tools/gen-router-shim.ps1` only if the installer integration requires it.
- **Produces:** Repeatable `-RouterShimHome <dir>` on the installer. An install puts one provider-shared `runtime/skill-router.ps1` under the install home, records it as top-level `shared_runtime:{path,sha256}`, then creates or regenerates each explicitly named or previously recorded `<dir>/.claude/lib/skill-router.ps1` targeting that installed runtime. Top-level `router_shims` records `{path,target,sha256}` in canonical ordinal path order; `sha256` is the last installer-authored file digest. No flag and no recorded shim means no external write. Every install checks and repairs the shared runtime under owned-file identity rules before shim regeneration. An existing shim is replaceable only when its bytes match its prior recorded digest; an unowned collision or edited shim is refused without baselining it. Each write re-derives the permitted path from the explicit home and rejects reparses.
- **Crash and rollback order:** Acquire the install-home operation lock, then external shim locks in canonical ordinal path order; resolve and validate all paths before staging. Stage the runtime and all shim bytes privately, compute postimage hashes and retain identity-checked preimages. Durably publish one cross-root journal under the install home's installer state before the first mutation; it binds canonical paths, pre/post hashes, preimage locations, intended ledger JSON/hash and stage. Atomically replace and verify the shared runtime first, commit provider files through the existing installer transaction, then replace and verify external shims. Publish and reread the final ledger only after all postimages verify; only then remove the journal and retained preimages. Before ledger publication, a failure restores changed shims and runtime from authenticated preimages in reverse order and reconciles provider files through existing recovery. Crash recovery may finish ledger publication only for an exact postimage set; if neither exact preimage nor postimage matches, it stops without baselining drift.
- **Last-provider uninstall:** Never mutate external shims. Remove only that provider's owned files and entry; retain top-level shim records. Keep the shared runtime and ledger while any provider entry or shim record remains, including when the last provider is removed but recorded shims still need the router. That uninstall explicitly reports the retained shim paths and that the shared runtime and shims remain usable and recorded. Only when both `installs` and `router_shims` are empty may uninstall identity-check and remove the shared runtime, then delete the empty ledger. A changed runtime is refused, not silently deleted.
- **Done when:** Add these named integration tests (the names are the Step 16 acceptance targets):
  - `tests/distributions/test_distributions.py`: `test_router_shim_install_records_exact_bytes_and_shared_runtime` covers an explicit Temp home, Step 5 byte parity, the installed target, top-level schema 3 fields, their SHA-256 values and canonical ordinal shim ordering; `test_router_shim_reinstall_uses_record_without_flag` covers safe automatic regeneration; `test_router_shared_runtime_repairs_missing_but_refuses_changed_file` covers owned-file identity on later install; `test_router_shim_no_flag_no_record_makes_no_external_write` covers the opt-in boundary; `test_router_shared_runtime_survives_other_provider_uninstall` covers one runtime shared by providers.
  - `tests/distributions/test_distributions.py`: `test_router_shim_refuses_foreign_or_edited_collision` covers an unowned file, edited owned bytes and wrong prior digest without baselining; `test_router_shim_refuses_outside_home_or_reparse` covers path derivation, containment and reparse refusal on every write; `test_router_shim_last_provider_uninstall_retains_usable_runtime` covers unchanged external shims, retained records and ledger, and explicit usable-runtime/shim reporting; `test_router_shared_runtime_final_cleanup_requires_empty_records_and_matching_hash` covers final deletion only with no installs or shims and refusal of a changed router.
  - `tests/distributions/test_distributions.py`: `test_router_shim_transaction_lock_and_journal_order` covers install-home lock then ordinal external locks, validated paths, staged bytes and durable cross-root journal before mutation; `test_router_shim_transaction_commit_order_and_ledger_last` covers runtime, provider, shim and final ledger order with postimage verification and reread; `test_router_shim_transaction_reverse_rollback` covers authenticated preimages and provider recovery; `test_router_shim_transaction_crash_recovery_requires_exact_state` covers exact preimage/postimage recovery and refusal to adopt drift.
  - `tests/distributions/test_legacy_migration.py`: `test_router_schema_three_migrates_one_and_two_without_losing_ownership` covers schema 1/2 migration and unknown-version refusal. `tests/distributions/test_host_inspect.py`: `test_router_schema_three_inspects_top_level_records` covers schema 3 reading. `tests/distributions/test_distributions.py`: extend `test_codex_probe_ledger_version_contract` to cover schema 3 and unknown-version refusal. `tests/distributions/test_path_choke_point.py`: `test_router_shim_writer_paths_use_choke_point` covers any new writer. `tests/router/test_shim_parity.py`: `test_router_installer_shim_bytes_match_renderer` covers emitted byte parity. The focused tests and per-change pack are green with saved evidence.
- **Depends on:** 4

### Step 10: Release v3.0.5 and install it
- **Problem:** The fixes are not released or installed, and the release sweep has not run.
- **Type:** operator
- **Issue:** #
- **Flags:** none
- **Files:** none
- **Produces:** the per-release sweep result; tag `v3.0.5` and its release archive; both host profiles installed at a quiet point, the Claude install run once with `-RouterShimHome <coding-root>` so the shim is regenerated and recorded.
- **Done when:** `python tools/gate_preflight.py` passed before the sweep and its line is recorded; `python -m pytest` from the repository root ends with 0 failed and 0 errors in its recorded summary line; `powershell -File tools/release.ps1` exits 0; after install, the Step 5 check prints `v3.0.5` for both homes with zero missing and zero changed files and a shim target that is not v2.0.1.
- **Depends on:** 1, 2, 5, 6, 7, 9, 16

### Part 2: release v3.1.0

### Step 11: build-step says why it stopped, and tries the ladder first
- **Problem:** A reviewer shortage, a used-up quota, a denied action and exhausted credits all surface as one undifferentiated BLOCKED.
- **Type:** code
- **Issue:** #
- **Flags:** --reviewers deep
- **Files:** `skills/build-step/core.md`, `skills/build-step/providers/claude.md`, `skills/build-step/providers/codex.md`, `_shared/build_step_verdict.py` (writer and reader), `skills/build-phase/core.md` (section 2c only), `skills/build-phase/providers/codex.md`, `tests/distributions/test_distributions.py`, `tests/distributions/test_lane_inbox_hooks.py`, `tests/package-integrity/test_codex_agent_isolation_contract.py`, `tests/package-integrity/test_codex_capability_claims_honesty.py`, `documentation/release-candidate-report.md`
- **Produces:** the ladder for reviewer or quota shortage (the same reviewers run one at a time instead of together, never fewer reviewers, one coordinator note, one Astra diagnosis on a Codex host (skipped on Claude, as build-step already says), then stop the step); verdict sidecar schema 3: `reason_class` joins `SIGNED_FIELDS`, with the closed values `findings`, `reviewers_unavailable`, `guard_denied`, `out_of_credits`, `run_state` defined in section 5 and owned by `_shared/build_step_verdict.py`; the writer sets it from the cause, using `run_state` for any cause it does not recognise; the reader accepts schema 2 (seven signed fields) and schema 3 (eight) and rejects every other shape; the ADVANCE or BLOCKED rule is unchanged. The workspace timeline reads this signed reason from the owner reader, not from a second classification.
- **Done when:** the step's record lists every reader of the sidecar found by a repository search (compared with the list in section 2), with a verdict per site; tests that pin the field list are updated to the schema 3 list and no other assertion in them changes; new tests show each reason class is written for its cause, that an unrecognised cause writes `run_state`, that a signed schema 2 sidecar classifies exactly as before, that a schema 3 sidecar with an unsigned or unknown `reason_class` is BLOCKED, and that the names are imported from the owner module, not redefined (an identity assertion); reviewer count and independence rules are unchanged in the diff; `python tools/change_pack.py --rc-report` is green with the regenerated report in the same change.
- **Depends on:** 10

### Step 19: Record each build stage for the workspace timeline
- **Status:** PENDING
- **Problem:** A finished build receipt does not show how long its build, small test, full pack, review round, landing, or check after landing took.
- **Type:** code
- **Issue:** #
- **Flags:** --reviewers code
- **Files:** the build-step run-record writer and reader, their tests, and the local record contract
- **Produces:** one durable stage receipt per transition in the existing build-step run folder, naming run id, plan step, candidate SHA when known, stage, review round when applicable, start and end UTC, outcome, and source receipt path. It references the signed Step 11 verdict rather than copying or re-signing it. A read-only owner command exposes these receipts to workspace monitoring. This step is scheduled after Step 11 and before the Step 15 release.
- **Done when:** a synthetic run shows ordered stage intervals for build, small test, full pack, two review rounds, landing, and check after landing; a retry has a distinct attempt id; an interrupted stage is reported as open or unknown, never as passed; the focused tests and per-change pack pass.
- **Depends on:** 11

### Step 12: Halt contract gains "park" beside "stop"
- **Problem:** The contract knows only whole-run halts, and its wording lives in eleven places.
- **Type:** code
- **Issue:** #
- **Flags:** --reviewers code
- **Files:** the 10 carrier files under `skills/` named in section 2, `_shared/lane-inbox-hooks.md`, `documentation/halt-contract-owner-text.md` (new), one new test under `tests/package-integrity/`. Not edited: the historical plan files under `documentation/` that quote the old wording, and every coding-root file
- **Produces:** one definition: a step-level block parks the step and its dependants, and that includes a conditional step whose condition errors, a step's own failed quality gate, and stop-and-audit; the whole run stops only for a red tree after a merge, a merge conflict, a wait step, exhausted credits, or a Step 0 input defect. Identical wording in every carrier in this repository. `documentation/halt-contract-owner-text.md` holds the exact replacement text for the coding root's `.claude/rules/code-quality.md` section "Build-phase halt contract" and lists the six other coding-root files that mention the contract; dev main applies it in a coding-root commit.
- **Done when:** the step's record lists every carrier found by searching the repository and the coding root's `.claude/rules` and `.claude/references`; a test asserts the carried sentences are identical across this repository's carriers and equal to the owner text file; no live carrier in this repository still says a blocked step pauses the phase (historical plans excepted and listed).
- **Depends on:** 11

### Step 13: build-phase parks a blocked step and continues
- **Problem:** One blocked step ends the phase and leaves independent steps unbuilt.
- **Type:** code
- **Issue:** #
- **Flags:** --reviewers deep
- **Files:** `skills/build-phase/core.md`, `skills/build-phase/providers/codex.md`, `skills/build-phase/providers/gpt.md`, `skills/build-queue/core.md`, `documentation/release-candidate-report.md`, build-phase tests and fixtures
- **Produces:** on a BLOCKED step: status `PARKED` with its reason in the plan (uncommitted, as today), an issue comment, the kept worktree path; every step that depends on it, directly or through other steps, marked `HELD (waits on Step N)` and not started; the run continues with the next step whose dependencies are all DONE; a closing report listing done, parked and held steps and the resume command. A step with no `Depends on` counts as depending on all earlier steps. `out_of_credits` stops the run at once with the same report. The park or hold record names its UTC time, run id, and blocking step so the timeline can show one stop without guessing its start. The four-step fixture plan is also shipped as a copyable file the operator uses in Step 15.
- **Done when:** the step's record lists every reader of step `Status` values (at least plan-wrap's completion gate, build-phase Step 0's already-done check, build-queue, lane-status, repo-update and dev-observatory's plan scraper) with a verdict per reader on `PARKED` and `HELD`, and none of them counts either as done; an integration test drives the production build-phase path over a four-step fixture plan (Step 2 blocked, Step 3 depends on 2, Step 4 independent) and ends with 1 DONE, 2 PARKED, 3 HELD, 4 DONE; a second fixture with `out_of_credits` on Step 2 starts no later step; a third with a red gate after a merge stops as today; `--resume 2` after the park is cleared builds 2 then 3; `python tools/change_pack.py --rc-report` is green with the regenerated report in the same change.
- **Depends on:** 11, 12

### Step 14: A parked step or a clean stop tells the coordinator
- **Problem:** A park that nobody hears about is a silent stall.
- **Type:** code
- **Issue:** #
- **Flags:** --reviewers code
- **Files:** `skills/build-phase/core.md`, `_shared/lane-inbox-hooks.md`, `_shared/lane_inbox.py`, their tests
- **Produces:** one Passing Notes blocker note per parked step to the lane's coordinator, and on `out_of_credits` one note plus a card update; both follow the advisory-call convention (fail open, never block, skipped silently when the tool is absent). Each posted note carries the run id and blocked step in its subject or reference, and the local park record retains the returned note id when delivery succeeds; the timeline joins them by that id rather than duplicating the notice.
- **Done when:** a test with a fake `passing-notes` on PATH shows exactly one note per park and one per clean stop; with the tool absent the run's result and exit are unchanged; no note body contains a prompt or a command line.
- **Depends on:** 13

### Step 15: Release v3.1.0, install it, and try it
- **Problem:** Park-and-continue is unproven on a real host.
- **Type:** operator
- **Issue:** #
- **Flags:** none
- **Files:** none
- **Produces:** tag `v3.1.0`; both profiles installed at a quiet point; the try-it point carried out; the operator's keep, change or drop answer per highlight.
- **Done when:** the Step 5 check prints `v3.1.0` on both homes; the coding root's `.claude/rules/code-quality.md` carries the owner text from `documentation/halt-contract-owner-text.md` (dev main's commit, see Step 12); in a throwaway project using a copy of Step 13's fixture plan (its second step cannot pass), a Claude builder lane's run (opened by lane-open on Opus) ends with that step parked, its dependant held, the independent step built, and one note in the coordinator's inbox; the stage receipt, park record and note id join to that one stop; the operator's answers are recorded in the step's issue.
- **Depends on:** 13, 14, 19

### Part 3: release v3.1.1

Added at redline of the tripwire plan (its R3) and the Passing Notes plan (its R8). These two
steps wait on tags made in other repositories: tripwire `v0.2.0` (tripwire plan Step 18) and
Passing Notes `v0.2.0` (Passing Notes plan Step 41).

### Step 17: The companion installs the guard hook; both pins move
- **Problem:** The companion installer registers only tripwire's advisory hook and pins tripwire and Passing Notes at their old tags.
- **Type:** code
- **Issue:** #
- **Flags:** --reviewers deep
- **Files:** `config/companions.json`, `tools/install-companions.ps1`, `tools/companions.py`, `tools/companion_settings.py`, `tests/companions/test_companions_install.py`, `tests/companions/test_companion_codex_hooks.py`, `tests/companions/test_companion_hooks.py`, `tests/companions/test_contracts.py`, `tests/companions/test_manifest.py`, `tests/distributions/test_path_choke_point.py`, `tests/behavioural/test_lesson_observations.py`
- **Produces:** tripwire pinned at `v0.2.0` and Passing Notes at `v0.2.0`; a second tripwire hook record per host, named `guard`, sourced from `tripwire hook path --kind guard`, registered only on the tool matchers tripwire's coverage table marks "seen and deny honoured" for that host, and removed on uninstall; the ledger check extended to the second destination. The advisory hook's registration is unchanged. Nothing sets a guard mode: every rule stays in tripwire's default, `watch`.
- **Done when:** `git ls-remote --tags` shows both `v0.2.0` tags, else the step ends blocked naming the missing tag; the companion contract tests pass against the new tags; an integration test installs through `tools/install-companions.ps1` into a fixture home and finds both tripwire hooks registered on the Claude host; on the Codex host, only the advisory hook, unless tripwire's coverage table marks a Codex path 'seen and deny honoured'; an uninstall removes exactly those entries and leaves every other hook entry byte-identical; `python tools/change_pack.py --evidence <file>` exits 0.
- **Depends on:** 15

### Step 18: Release v3.1.1 and install it
- **Problem:** The guard hook and the new pins are not released or installed.
- **Type:** operator
- **Issue:** #
- **Flags:** none
- **Files:** none
- **Produces:** the per-release sweep result; tag `v3.1.1`; both host profiles installed with companions at a quiet point.
- **Done when:** `python tools/gate_preflight.py` passed and its line is recorded; `python -m pytest` from the repository root ends with 0 failed and 0 errors in its recorded summary line; the Step 5 check prints `v3.1.1` on both homes; the Claude host's hook settings show the advisory hook and the guard hook; the Codex host's show the advisory hook; `tripwire guard mode` shows every rule in `watch`; the tripwire lane has been told with one note that watching can start.
- **Depends on:** 17

## 8. Risks and Open Questions

| Item | Consequence | Mitigation or owner | Blocking? |
|---|---|---|---|
| Memory on the build computer has been 2.8 to 4.6 GiB free; the pack and the sweep need more | Gates paused or untrustworthy | Run gates on computer 2, or at a quiet point; `tools/gate_preflight.py` already refuses under 2048 MB | No |
| The pack run in a Codex sandbox reported 176 Temp errors | A false red | Step 1 sets TEMP and TMP to a writable folder and records it | No |
| Ledger change touches the installer, which has a history of destructive paths | Lost or orphaned installed files | Step 4 uses the deep review lane; schema 1 is never rewritten except by a real install; uninstall test included | No |
| Halt wording diverges between carriers | Lanes follow different rules | Step 12 test asserts identical carried sentences | No |
| A dependant is built on a parked step | Wrong code merged | Conservative default for missing `Depends on`; Step 13 fixture proves the hold | No |
| Park hides a real problem all night | Wasted run | Step 14 note; closing report; the queue and monitoring are separate plans | No |
| "Smaller batches" could weaken review | A gate passes with fewer reviewers | Step 11 keeps reviewer count and independence; batches change concurrency only | No |
| Unknown identity treated as a warning | An unlabelled install looks acceptable | Accepted by the operator 2026-12-02; the warning is printed on every check | No |
| The installer writes a file outside the host home (the router shim) | A wrong path overwrites a project file | Step 16 re-derives and checks each explicit shim path, rejects reparses and foreign edits, journals cross-root mutations before writing, and proves rollback and recovery in named tests; deep review gates it | No |
| Steps 8 and 9 carry issues #298 and #299 | Plan edits to them need the issue bodies edited | Neither step's block was changed at redline; `/repo-sync` runs before any build | No |
| Guards do not exist yet | `guard_denied` has no producer | The reason class is defined now and produced when tripwire's deny guards land | No |
| Part 3 waits on two other projects | `v3.1.1` slips with them | It is its own release; `v3.1.0` does not depend on it | No |
| A new global hook breaks every window | All lanes stop | Step 17 registers it only on proven matchers; tripwire's hook fails open on its own errors; every rule starts in `watch` | No |
| Installing a new profile while lanes are running | Running lanes change behaviour mid-build | Operator decides the install moment (Steps 10 and 15) | No |

## 9. Testing Strategy

- **Per change:** `python tools/change_pack.py --evidence <file>`; add `--rc-report` for Steps
  7 and 13; `python tools/change_pack.py --focused` names the focused tests a change needs.
- **Representative cores:** `python tests/smoke/gen_release_candidate_report.py` in the same
  change as any edit to `skills/plan-init/core.md` or `skills/build-phase/core.md`.
- **Through the production caller:** Step 4 installs through `tools/install-skill-mesh.ps1`;
  Step 5 runs `tools/inspect-host-install.ps1` against fixture homes; Step 13 drives the
  build-phase path over fixture plans; Step 14 uses a fake tool on PATH.
- **Per release (Steps 10, 15 and 18):** `python tools/gate_preflight.py`, then the repository-root
  `python -m pytest` in the background, then `powershell -File tools/release.ps1`.
- **Live:** Step 10's installed check on both hosts; Step 15's throwaway-project run on a
  Claude builder lane.
- **Deployment seam:** installs are a deployment seam; Steps 10 and 15 observe the installed
  profiles, not the source checkout. No scheduled or always-on behaviour is added, so no soak
  is required.
- There is no lint or typecheck command in this repository, by design.

## Appendix

### Decision Inventory

| ID | P/D | choice | status |
|---|---|---|---|
| P1 | P | "v3 finished" means F6 in v3.0.5; F4, F2, P2, P4 move to v4; `plan.md` updated; install record gains identity | stands |
| P2 | P | Stronger-model help is Astra only, Codex host only, once per run; on Claude report and move on; never Fable | stands |
| P3 | P | A blocked step is parked, no dependant is built, independent steps continue | stands |
| P4 | P | Out of credits: stop cleanly with one note and a card update, nothing further | stands |
| P5 | P | Reviewers unavailable or quota used up: smaller batches where that fits, tell the coordinator, ask Astra once on a Codex host (none on Claude), then park | stands |
| P6 | P | A guard denial parks the item; only the operator overrides | stands |
| D1 | D | The Part 2 release is named `v3.1.0` (was `v4.0.0-alpha.1`) | changed 2026-12-02 |
| D2 | D | A step without `Depends on` is treated as depending on every earlier step | stands |
| D3 | D | Red main after a merge, a merge conflict, a wait step and Step 0 input defects still stop the whole run | stands |
| D4 | D | A schema 1 ledger (no identity) makes `-VerifyInstall` warn "identity unknown" and exit 0; a changed or missing owned file exits non-zero | stands |
| D5 | D | (inference) Release identity holds tag, source commit, SHA-256 of `CHECKSUMS.txt` and file counts, with no timestamp | stands |
| D6 | D | The installer regenerates the router shim automatically (Step 16); `-VerifyInstall` reports its target (was: regenerated by the operator at Step 10) | changed 2026-12-02 |
| D8 | D | The new pins and the guard hook ship in a third release, `v3.1.1`, so `v3.1.0` does not wait on tripwire | stands |
| P16 | P | The companion installer change and both pins are a Skill Mesh step: Step 17 (tripwire redline R3, Passing Notes redline R8) | stands |
| D7 | D | The installer regenerates every shim recorded in the ledger; a shim home is recorded the first time it is named with `-RouterShimHome`; with neither, nothing is written | stands |
| P7 | P | Verdict sidecar moves to schema 3 with the stop reason signed; the reader accepts 2 and 3 (redline R1) | stands |
| P8 | P | All four strict ledger readers accept schema 1 and 2 in Step 4 (redline R2) | stands |
| P9 | P | A condition error, a step's own failed gate and stop-and-audit park the step; only a red main after a merge stops the run for a gate (redline R3) | stands |
| P10 | P | Step 12 produces the halt-contract owner text; dev main applies it to the coding root (redline R4) | stands |
| P11 | P | The operator runs Step 8 before the Part 1 build starts (redline R5) | stands |
| P12 | P | Lane `kit-wording` lands the Astra-only change; Step 1 verifies (redline R6) | stands |
| P13 | P | The "Try-it point" / "Retires" blocker applies only to plans with no built step (redline R7) | stands |
| P14 | P | Step 13 lists every reader of step statuses; plan-review checks `Depends on` (redline R8) | stands |
| P15 | P | The five stop reasons are defined in section 5 and owned by `_shared/build_step_verdict.py` (redline R9) | stands |

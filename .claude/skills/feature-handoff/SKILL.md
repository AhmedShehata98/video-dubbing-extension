---
name: feature-handoff
description: Automatically create or update a feature-specific FEATURE_HANDOFF.md when planning, designing, implementing, reviewing, testing, or handing off a software feature or materially changing its scope, decisions, contracts, or delivery status. Use for new features, feature enhancements, SDLC stage transitions, interrupted feature work, and explicit handoff or resume requests. Skip unrelated questions, trivial fixes, and routine maintenance unless they materially affect a tracked feature.
---

# Feature Handoff

Maintain one concise, evidence-based handoff document per feature so another engineer or agent can resume work without reconstructing the conversation. This skill is documentation-only; it does not authorize implementation, deployment, or changes to product decisions.

## Detect when to run

Invoke when a task introduces an identifiable new feature or enhancement, resumes a tracked feature, changes an approved feature requirement or technical contract, completes an SDLC milestone, transfers ownership, or stops with unfinished feature work. A feature is an independently identifiable product capability, including developer-facing capabilities. Do not require the user to explicitly request a handoff. Do not invoke for conceptual questions, speculative brainstorming without a selected feature, formatting-only edits, or isolated routine fixes with no feature impact. If a fix materially changes a tracked feature, update its existing handoff.

## Workflow

1. Discover repository instructions, existing feature directories, naming conventions, relevant issue IDs, and handoff files. Respect existing conventions and permissions. Identify feature boundaries; do not merge unrelated features into one handoff.
2. Reuse the existing canonical handoff for the feature. Otherwise create `docs/features/<feature-slug>/FEATURE_HANDOFF.md` (prefer an established project convention if present). Use a stable lowercase kebab-case slug. If no writable workspace exists, return the proposed path and Markdown content; never claim it was saved.
3. At feature initiation, create a minimal handoff with known scope, current stage, sources, and unresolved decisions. Planning-only requests remain planning-only. At meaningful milestones, update the same file; before ending work or transferring responsibility, reconcile it with actual changes and observed verification. If nothing materially changed, avoid rewriting it.
4. Gather evidence from current user instructions, approved requirements, PRDs, designs, ADRs, implementation plans, repository changes, and actual test output. Read only relevant material. Link canonical documents and code paths rather than duplicating them. Distinguish confirmed decisions, proposals, assumptions, and unknowns. Surface conflicting sources and do not silently resolve consequential conflicts.
5. Use `references/handoff-template.md` as a guide, adapting to feature size. Preserve existing valid decisions, identifiers, and useful history; update stale progress. Never overwrite unrelated user changes. Never include secrets, credentials, personal data, or raw sensitive logs.
6. Record actual status, exact completed work, pending work, verification evidence, risks, blockers, and actionable next steps in priority/dependency order. Identify the next responsible role only when known or clearly label it suggested. If user approval is needed, record it as pending and do not proceed beyond the authorized scope.
7. Validate the handoff before reporting: one canonical file per feature; no invented requirements, test results, ownership, or completion; links and paths checked where accessible; next steps actionable; status consistent with evidence. Report the file path and a short summary of changes or explain any write blocker.

## Status vocabulary

Use a stage (`discovery`, `planning`, `design`, `implementation`, `review`, `testing`, `release`, `maintenance`) and a separate state (`not-started`, `in-progress`, `ready-for-handoff`, `blocked`, `completed`). Completed means the agreed feature scope and required acceptance/verification gates are satisfied; if not verified, state that explicitly. A stage may be complete while the feature is not.

## Coordination

Works with product, design, architecture, engineering, QA, and SDLC orchestrator skills. Do not invoke unrelated roles merely to fill documentation. When an orchestrator delegates feature work, recommend passing the handoff path and relevant canonical references to the next agent. This file is a continuity index, not a replacement for PRD, architecture, ADR, or test artifacts.

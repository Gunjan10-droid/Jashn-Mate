# Jashn-Mate development instructions

## Scope and ownership

- Work on the existing `main` branch and do only the explicitly requested work.
- Follow `frontend/AGENTS.md` for frontend work and respect `.github/CODEOWNERS` and the ownership rules in `backend/README.md`. Leave unrelated and teammate-owned files untouched.
- Do not automatically commit, push, deploy, or provision or modify AWS resources.

## Implementation

- Prioritize working functionality, speed, and token efficiency. Inspect only relevant files and reuse existing components, architecture, and dependencies.
- Avoid unnecessary refactoring, redesign, documentation, explanations, and dependency installs.
- Preserve essential security, authentication, input validation, performance, and error handling.
- Keep animations lightweight and UI consistent with the existing dashboard.
- Stop optimizing once the requested functionality works.

## Verification and handoff

- Run one targeted verification after completing each task. Attempt at most two correction rounds before reporting a blocker.
- Avoid repeated production builds, lint checks, and dev-server runs or restarts. Leave full production builds and browser testing to the user unless explicitly requested.
- End with a concise summary of changes, unresolved issues, and manual testing instructions.

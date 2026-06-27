---
name: athena-consult
description: Consult Athena for expert engineering advice on architecture, security, debugging, planning, review, optimization, and documentation.
---

# Athena Consultation Playbook

Use `Athena:consult` when you need expert advice beyond the current session context.

Required `session_context` fields:

- `goal`
- `current_plan`
- `relevant_files`
- `recent_errors`
- `attempts`

Advisor mapping:

- auth/security changes → `security`
- repeated test/build failures → `debugging`
- module or layer design → `architecture`
- task breakdown → `planning`

After major decisions, call `Athena:athena_remember`.

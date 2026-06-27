# Document 8 — Prompt Framework Specification

Prompts drive advisor behavior. Code paths remain identical across advisor types.

---

## Directory Layout

```text
prompts/
├── system/
│   ├── base.md                 # Shared system instructions
│   ├── output-schema.md        # Required response structure
│   └── safety.md               # Advisory-only constraints
├── advisors/
│   ├── architecture.md
│   ├── security.md
│   ├── debugging.md
│   ├── planning.md
│   ├── review.md
│   ├── optimization.md
│   └── documentation.md
├── capabilities/
│   ├── deep_reasoning.md       # Optional capability add-ons
│   ├── critical_reviewer.md
│   └── mentor.md
├── modes/
│   ├── consensus.md            # Phase 5 merge instructions
│   └── fast.md                 # Brevity instructions
└── user/
    └── packet_template.md      # Consultation packet layout
```

**Project overrides:**

```text
.athena/prompts/
├── advisors/architecture.md    # Overrides bundled
└── organization.yaml           # Org-wide pointer (Phase 5)
```

---

## Prompt Hierarchy

Composition order (later overrides earlier where marked):

```mermaid
flowchart BT
  base["system/base.md"]
  safety["system/safety.md"]
  output["system/output-schema.md"]
  cap1["capabilities/*.md"]
  advisor["advisors/{type}.md"]
  mode["modes/{mode}.md"]
  project[".athena/prompts override"]
  org["organization override"]

  base --> safety --> output --> cap1 --> advisor --> mode --> project --> org
```

Implemented in `PromptComposer.compose_system()`.

---

## Advisor Profiles → Prompts

`config/profiles.yaml` links advisor to template:

```yaml
advisors:
  architecture:
    prompt_template: advisors/architecture.md
    capability_profiles: [architecture, deep_reasoning, long_context]
    capability_addons: [critical_reviewer]
```

`capability_addons` append `prompts/capabilities/{name}.md`.

---

## Capability Profiles

Capability profiles in `config/capabilities.yaml` may include optional `prompt_addon`:

```yaml
capability_profiles:
  deep_reasoning:
    capabilities: [deep_reasoning, multi_step_planning]
    prompt_addon: capabilities/deep_reasoning.md
```

Advisor profile composition merges all addons without duplication (set union of files).

---

## Prompt Inheritance

Advisor profiles support `extends`:

```yaml
advisors:
  architecture_strict:
    extends: architecture
    prompt_template: advisors/architecture_strict.md
    capability_addons: [critical_reviewer]
```

Resolution:

1. Load parent profile recursively.
2. Merge capability_profiles (union).
3. Child prompt_template replaces parent template (not append) unless `prompt_mode: append` set.

---

## Prompt Overrides

| Level | Path | Precedence |
|-------|------|------------|
| Bundled | `prompts/` in package | 1 (lowest) |
| Project | `.athena/prompts/` | 2 |
| Organization | `$ATHENA_ORG_PROMPTS/` | 3 |
| User | `$ATHENA_USER_PROMPTS/` | 4 (highest) |

Override by relative path: `advisors/security.md` replaces bundled file.

---

## User Packet Template

`prompts/user/packet_template.md` — Jinja2 template:

```markdown
## Goal
{{ goal }}

## Question
{{ question }}

## Current Plan
{{ current_plan }}

## Relevant Files
{% for section in file_sections %}
### {{ section.name }}
{{ section.content }}
{% endfor %}

## Project Context
{{ memory_summary }}

## Recent Errors
{% for err in recent_errors %}
- {{ err }}
{% endfor %}
```

Rendered by `PromptComposer.compose_user_packet()`.

---

## Output Schema Requirements

All advisors must instruct model to return parseable structure. `system/output-schema.md`:

```markdown
Respond with a JSON block:
{
  "summary": "...",
  "reasoning": "...",
  "recommendations": ["..."],
  "risks": ["..."],
  "confidence": 0.0-1.0,
  "next_steps": ["..."]
}
```

`ResponseParser` validates against schema; advisor-specific schemas optional via `AdvisorProfile.output_schema`.

---

## Prompt Versioning

Each prompt file includes frontmatter:

```markdown
---
version: 1.2.0
advisor_types: [architecture]
---
```

Stored in consultation history metadata for reproducibility.

Breaking prompt change → bump minor profile version in `profiles.yaml`.

---

## Prompt Testing Strategy

| Test type | Location | Method |
|-----------|----------|--------|
| Snapshot | `tests/prompts/` | Compose prompt for fixture profile; compare golden file |
| Token budget | `tests/prompts/` | Assert composed system prompt < max for each advisor |
| Parser contract | `tests/core/test_response_parser.py` | Fixture provider outputs parse correctly |
| Live eval | manual / CI nightly | Optional LLM-as-judge on fixture scenarios |

No live API calls in default CI.

---

## Organization-Specific Prompts

Phase 5: `$ATHENA_ORG_PROMPTS/advisors/security.md` enforces org security review checklist.

Config in `.athena/config.yaml`:

```yaml
prompts:
  org_path: /shared/athena/prompts
```

---

## User-Defined Prompts

Users add advisor entirely via YAML + markdown without Python:

```yaml
# .athena/profiles.yaml (merged at load)
advisors:
  compliance:
    display_name: Compliance Review
    description: SOC2 compliance checks
    extends: review
    prompt_template: advisors/compliance.md  # in .athena/prompts/
    capability_profiles: [security, documentation]
```

`AdvisorProfileRegistry` merges bundled + project profiles at startup.

---

## Pitfalls

- Unbounded Jinja loops in packet template — cap file sections at 20.
- Prompt injection from user `question` — wrap in delimiters; instruct model to treat as data.
- Missing override validation — warn if override path missing at startup.

---

## Extension Points

- New advisor: markdown + YAML only.
- New capability addon: markdown + YAML entry.
- New mode instructions: `prompts/modes/{mode}.md` + `modes.yaml` reference.

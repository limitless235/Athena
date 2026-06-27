# Document 12 — Advisor Profile & Capability Framework

Declarative framework enabling new advisors **without Python code changes**.

---

## Concepts

```mermaid
flowchart TB
  AP["Advisor Profile\n(architecture)"]
  CP1["Capability Profile\n(architecture)"]
  CP2["Capability Profile\n(deep_reasoning)"]
  CP3["Capability Profile\n(long_context)"]
  CAP["Atomic Capabilities\n(architecture, deep_reasoning, ...)"]
  MOD["Model Registry\n(capability tags)"]

  AP --> CP1
  AP --> CP2
  AP --> CP3
  CP1 --> CAP
  CP2 --> CAP
  CP3 --> CAP
  CAP --> MOD
```

### Advisor Profile

User-facing consultation type selected via `consult(advisor_type=...)`.

### Capability Profile

Reusable bundle of atomic capabilities + optional prompt addon + minimum scores.

### Atomic Capability

Tag used for model matching (e.g. `deep_reasoning`, `security`, `long_context`).

---

## Configuration Files

| File | Contents |
|------|----------|
| `config/capabilities.yaml` | Atomic capabilities + capability profiles |
| `config/profiles.yaml` | Advisor profiles |
| `.athena/profiles.yaml` | Project overrides (merged) |
| `$ATHENA_ORG_PROFILES/` | Organization overrides (Phase 5) |

---

## Atomic Capabilities

`config/capabilities.yaml`:

```yaml
schema_version: "1.0.0"

capabilities:
  deep_reasoning:
    description: Multi-step logical analysis
  fast_reasoning:
    description: Quick heuristic analysis
  long_context:
    description: Large codebase context
  architecture:
    description: Software architecture expertise
  security:
    description: Security vulnerability analysis
  debugging:
    description: Root cause analysis
  documentation:
    description: Technical writing
  optimization:
    description: Performance and efficiency
  planning:
    description: Task decomposition
  review:
    description: Code correctness review
  lowest_latency:
    description: Prefer fast models
  lowest_cost:
    description: Prefer cheap models
  local_inference:
    description: Runs on local hardware
```

---

## Capability Profiles

```yaml
capability_profiles:
  architecture:
    capabilities: [architecture, multi_step_planning]
    min_scores:
      architecture: 0.8
    prompt_addon: capabilities/architecture.md

  deep_reasoning:
    capabilities: [deep_reasoning, multi_step_planning]
    prompt_addon: capabilities/deep_reasoning.md

  long_context:
    capabilities: [long_context, repository_understanding]

  critical_reviewer:
    capabilities: [review]
    prompt_addon: capabilities/critical_reviewer.md
```

---

## Advisor Profiles

```yaml
advisors:
  architecture:
    display_name: Architecture Advisor
    description: Module design, boundaries, refactors, system structure
    version: "1.0.0"
    prompt_template: advisors/architecture.md
    capability_profiles:
      - architecture
      - deep_reasoning
      - long_context
    capability_weights:
      architecture: 1.0
      deep_reasoning: 0.8
      long_context: 0.6
    default_mode: standard
    output_schema: default

  security:
    display_name: Security Advisor
    description: Auth, validation, secrets, OWASP risks
    version: "1.0.0"
    prompt_template: advisors/security.md
    capability_profiles:
      - security
      - deep_reasoning
    default_mode: security
```

---

## Profile Composition

### Expanding advisor → capabilities

```python
def expand(advisor: AdvisorProfile) -> CapabilityVector:
    caps: dict[str, float] = {}
    for cp_id in advisor.capability_profiles:
        cp = registry.get_capability_profile(cp_id)
        for cap in cp.capabilities:
            caps[cap] = max(caps.get(cap, 0), cp.min_scores.get(cap, 0.5))
    for cap, weight in advisor.capability_weights.items():
        caps[cap] = max(caps.get(cap, 0), weight)
    return CapabilityVector(required=caps, ...)
```

### Inheritance (`extends`)

Child profile:

- Unions `capability_profiles` with parent
- Child `capability_weights` override parent on conflict
- Child `prompt_template` replaces parent unless `prompt_mode: append`

```yaml
advisors:
  architecture_strict:
    extends: architecture
    capability_profiles: [critical_reviewer]
    capability_weights:
      review: 0.9
    prompt_template: advisors/architecture_strict.md
```

---

## Capability Weighting

Weights are 0.0–1.0 importance for routing scorer ([capabilities/scoring.py](../athena/capabilities/scoring.py)):

```python
score(model, vector) = sum(
    model.capability_score(cap) * vector.required.get(cap, 0)
    for cap in vector.required
) / sum(vector.required.values())
```

Optional capabilities in `CapabilityVector.optional` apply 0.5x weight.

---

## User-Defined Profiles

Add to `.athena/profiles.yaml`:

```yaml
advisors:
  api_design:
    display_name: API Design Advisor
    description: REST/gRPC API design review
    extends: architecture
    capability_profiles: [architecture, review]
    prompt_template: advisors/api_design.md
```

Place prompt at `.athena/prompts/advisors/api_design.md`.

`AdvisorProfileRegistry` merges at startup; validates no ID collisions with bundled profiles unless override intended.

---

## Organization Profiles

Phase 5: load from `$ATHENA_ORG_PROFILES/profiles.yaml`.

Precedence: bundled < project < organization < user (`$ATHENA_USER_PROFILES`).

---

## Validation

Startup validation (`AdvisorProfileRegistry.validate()`):

| Rule | Error if violated |
|------|-------------------|
| Unique advisor ids | ConfigurationError |
| All capability_profile refs exist | ConfigurationError |
| All prompt_template files exist | ConfigurationError |
| `extends` no cycles | ConfigurationError |
| Weights in [0, 1] | ConfigurationError |
| Unknown atomic capability in profile | Warning (not error) |

---

## Conflict Resolution

| Conflict | Resolution |
|----------|------------|
| Duplicate advisor id across layers | Higher precedence layer wins |
| Same capability from multiple profiles | Max weight retained |
| Contradictory default_mode in extends | Child wins |
| Missing prompt override file | Fall back to parent bundled prompt |

---

## Versioning

Each advisor profile has `version: semver`.

Consultation history stores `advisor_profile_version` for audit.

Breaking change (prompt rewrite): bump minor version.

Removing advisor: major config bump; keep history readable via archived profiles in `config/profiles.archive.yaml`.

---

## Migration

| Change | Migration |
|--------|-----------|
| Rename advisor id | Alias map in `config/profile_aliases.yaml` for 1 release |
| Split advisor | New id + `extends` old |
| Deprecate advisor | Mark `deprecated: true`; warning in `consult` response |

---

## MCP Exposure

`athena://profiles` resource returns:

```json
{
  "schema_version": "1.0.0",
  "advisors": [
    {
      "id": "architecture",
      "display_name": "Architecture Advisor",
      "description": "...",
      "default_mode": "standard",
      "version": "1.0.0"
    }
  ]
}
```

MCP Prompts map 1:1 to bundled advisor ids (see [mcp-tools.md](./mcp-tools.md)).

---

## Example: Custom Compliance Advisor

**No Python required.**

`.athena/profiles.yaml`:

```yaml
advisors:
  compliance:
    display_name: SOC2 Compliance Advisor
    description: SOC2 control mapping for code changes
    extends: security
    capability_profiles: [security, documentation]
    prompt_template: advisors/compliance.md
    default_mode: security
```

`.athena/prompts/advisors/compliance.md`:

```markdown
---
version: 1.0.0
---
You are a SOC2 compliance reviewer...
```

Invoke: `consult(advisor_type="compliance", question="...")`.

---

## Module Mapping

| Module | Role |
|--------|------|
| `capabilities/registry.py` | Load atomic capabilities |
| `capabilities/profiles.py` | AdvisorProfileRegistry |
| `capabilities/scoring.py` | Model scoring from CapabilityVector |
| `config/capabilities.yaml` | Capability profiles |
| `config/profiles.yaml` | Bundled advisors |

---

## Testing

| Test | Description |
|------|-------------|
| `test_profile_expansion` | architecture → expected capability set |
| `test_extends_merge` | child inherits parent profiles |
| `test_validation_errors` | missing ref raises |
| `test_custom_profile` | load from `.athena/profiles.yaml` |
| `test_scoring_rank` | security advisor prefers security-capable models |

---

## Pitfalls

- Typos in `advisor_type` — return helpful error with fuzzy match suggestions.
- Too many capabilities dilutes routing — cap merged required caps at 10; fold rest to optional.
- Org/project profile drift — include version in consult metadata.

---

## Extension Points

- New atomic capability: YAML + model registry tags
- New capability profile: YAML + optional prompt addon
- New advisor: YAML + prompt markdown
- Custom scoring: replace `CapabilityScorer` implementation via config flag (advanced)

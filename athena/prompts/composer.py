"""Prompt loading and composition."""

from __future__ import annotations

from pathlib import Path

from athena.contracts.memory import ProjectMemorySnapshot
from athena.contracts.profiles import AdvisorProfile
from athena.contracts.requests import ConsultationRequest


class PromptLoader:
    def __init__(self, prompts_dir: Path) -> None:
        self._prompts_dir = prompts_dir

    def load(self, relative_path: str) -> str:
        path = self._prompts_dir / relative_path
        if not path.exists():
            return ""
        content = path.read_text(encoding="utf-8")
        if content.startswith("---"):
            parts = content.split("---", 2)
            if len(parts) == 3:
                return parts[2].strip()
        return content.strip()


class PromptComposer:
    def __init__(self, loader: PromptLoader, project_prompts_dir: Path | None = None) -> None:
        self._loader = loader
        self._project_prompts_dir = project_prompts_dir

    def compose_system(
        self,
        advisor_profile: AdvisorProfile,
        *,
        capability_addons: list[str] | None = None,
    ) -> str:
        parts = [
            self._load_with_override("system/base.md"),
            self._load_with_override("system/safety.md"),
            self._load_with_override("system/output-schema.md"),
        ]
        for addon in capability_addons or advisor_profile.capability_addons:
            addon_path = addon if addon.endswith(".md") else f"capabilities/{addon}.md"
            parts.append(self._load_with_override(addon_path))
        parts.append(self._load_with_override(advisor_profile.prompt_template))
        mode_instructions = self._load_with_override(f"modes/{advisor_profile.default_mode}.md")
        if mode_instructions:
            parts.append(mode_instructions)
        return "\n\n".join(part for part in parts if part)

    def compose_user_packet(
        self,
        request: ConsultationRequest,
        memory_snapshot: ProjectMemorySnapshot,
        sections: list[str],
    ) -> str:
        template = self._load_with_override("user/packet_template.md")
        if not template:
            template = (
                "## Goal\n{goal}\n\n## Question\n{question}\n\n"
                "## Current Plan\n{current_plan}\n\n## Project Context\n{memory_summary}\n"
            )
        memory_summary = memory_snapshot.architecture_summary or "No project memory indexed yet."
        if memory_snapshot.recent_decisions:
            memory_summary += "\n\nRecent decisions:\n" + "\n".join(
                f"- {decision.decision}" for decision in memory_snapshot.recent_decisions
            )
        return template.format(
            goal=request.session_context.goal or "Not provided",
            question=request.question,
            current_plan=request.session_context.current_plan or "Not provided",
            memory_summary=memory_summary,
            recent_errors="\n".join(f"- {item}" for item in request.session_context.recent_errors),
            attempts="\n".join(f"- {item}" for item in request.session_context.attempts),
            extra_sections="\n\n".join(sections),
        )

    def _load_with_override(self, relative_path: str) -> str:
        if self._project_prompts_dir:
            override = self._project_prompts_dir / relative_path
            if override.exists():
                return self._read(override)
        return self._loader.load(relative_path)

    @staticmethod
    def _read(path: Path) -> str:
        content = path.read_text(encoding="utf-8")
        if content.startswith("---"):
            parts = content.split("---", 2)
            if len(parts) == 3:
                return parts[2].strip()
        return content.strip()

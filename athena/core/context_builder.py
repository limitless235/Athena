"""Context building for consultations."""

from __future__ import annotations

from pathlib import Path

from athena.contracts.context import ConsultationContext, ContextSection, Message
from athena.contracts.profiles import AdvisorProfile
from athena.contracts.requests import ConsultationRequest
from athena.core.token_budget import TokenBudgetManager
from athena.exceptions import ContextBuildError
from athena.memory.project_memory import ProjectMemory
from athena.prompts.composer import PromptComposer


class ContextBuilder:
    def __init__(
        self,
        project_memory: ProjectMemory,
        prompt_composer: PromptComposer,
        token_budget: TokenBudgetManager,
        workspace_root: Path,
    ) -> None:
        self._project_memory = project_memory
        self._prompt_composer = prompt_composer
        self._token_budget = token_budget
        self._workspace_root = workspace_root

    async def build(
        self,
        request: ConsultationRequest,
        advisor_profile: AdvisorProfile,
        *,
        skip_memory: bool = False,
    ) -> ConsultationContext:
        snapshot = await self._project_memory.snapshot(
            relevant_files=request.session_context.relevant_files,
            query=request.question,
            skip_enrichment=skip_memory,
            advisor_type=request.advisor_type,
        )
        file_sections = await self.enrich_files(
            request.session_context.relevant_files,
            budget_tokens=4000,
        )
        embedding_sections = self._embedding_sections(snapshot.embedding_hits)
        section_strings = [f"### {section.name}\n{section.content}" for section in file_sections]
        section_strings.extend(f"### {section.name}\n{section.content}" for section in embedding_sections)
        system_prompt = self._prompt_composer.compose_system(advisor_profile)
        user_message = self._prompt_composer.compose_user_packet(
            request,
            snapshot,
            section_strings,
        )
        sections = [
            ContextSection(
                name="question",
                priority=1,
                content=request.question,
                token_count=self._token_budget.estimate(request.question),
            ),
            ContextSection(
                name="memory",
                priority=4,
                content=snapshot.architecture_summary or "",
                token_count=self._token_budget.estimate(snapshot.architecture_summary or ""),
            ),
            *file_sections,
            *embedding_sections,
        ]
        if snapshot.prior_consultations_summary:
            sections.append(
                ContextSection(
                    name="prior_consultations",
                    priority=5,
                    content=snapshot.prior_consultations_summary,
                    token_count=self._token_budget.estimate(snapshot.prior_consultations_summary),
                )
            )
        allocated = self._token_budget.allocate(
            sections,
            priorities={
                "question": 1,
                "memory": 4,
                "files": 3,
                "embeddings": 3,
                "prior_consultations": 5,
            },
        )
        token_estimate = sum(section.token_count for section in allocated)
        git_commit = await self._project_memory.current_commit()
        return ConsultationContext(
            system_prompt=system_prompt,
            user_message=user_message,
            token_estimate=token_estimate,
            sections=allocated,
            memory_snapshot_id=snapshot.snapshot_id,
            git_commit=git_commit,
        )

    def _embedding_sections(self, hits) -> list[ContextSection]:
        sections: list[ContextSection] = []
        for hit in hits[:8]:
            content = f"{hit.file_path} (chunk {hit.chunk_index}, score {hit.score:.3f})\n{hit.snippet}"
            sections.append(
                ContextSection(
                    name=f"embedding:{hit.file_path}:{hit.chunk_index}",
                    priority=3,
                    content=content,
                    token_count=self._token_budget.estimate(content),
                )
            )
        return sections

    async def enrich_files(self, paths: list[str], budget_tokens: int) -> list[ContextSection]:
        sections: list[ContextSection] = []
        remaining = budget_tokens
        for path in paths[:20]:
            file_path = (self._workspace_root / path).resolve()
            if not str(file_path).startswith(str(self._workspace_root.resolve())):
                raise ContextBuildError(f"Path escapes workspace: {path}")
            if not file_path.exists() or not file_path.is_file():
                continue
            content = file_path.read_text(encoding="utf-8", errors="replace")
            tokens = self._token_budget.estimate(content)
            truncated = False
            if tokens > remaining:
                content = content[: max(remaining * 4, 0)]
                truncated = True
                tokens = self._token_budget.estimate(content)
            remaining -= tokens
            sections.append(
                ContextSection(
                    name=f"file:{path}",
                    priority=3,
                    content=content,
                    token_count=tokens,
                    truncated=truncated,
                )
            )
        return sections

    @staticmethod
    def to_messages(context: ConsultationContext) -> list[Message]:
        return [
            Message(role="system", content=context.system_prompt),
            Message(role="user", content=context.user_message),
        ]

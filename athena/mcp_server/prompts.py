"""MCP prompt templates."""

from __future__ import annotations

from mcp.types import Prompt, PromptArgument, PromptMessage, TextContent


def list_prompts() -> list[Prompt]:
    prompts = [
        ("architecture-review", "architecture", "Review the proposed architecture for: {{focus}}"),
        ("security-audit", "security", "Audit security implications of: {{focus}}"),
        ("debugging-assist", "debugging", "Diagnose root cause of: {{error}}"),
        ("planning-review", "planning", "Evaluate implementation plan for: {{goal}}"),
        ("code-review", "review", "Review code changes for: {{focus}}"),
        ("optimization-review", "optimization", "Identify optimization opportunities for: {{focus}}"),
        ("documentation-review", "documentation", "Improve documentation for: {{focus}}"),
    ]
    return [
        Prompt(
            name=name,
            description=f"Consult Athena advisor '{advisor_type}'",
            arguments=[PromptArgument(name="focus", description="Focus area", required=False)],
        )
        for name, advisor_type, _ in prompts
    ]


def get_prompt_messages(name: str, arguments: dict[str, str]) -> list[PromptMessage]:
    mapping = {
        "architecture-review": ("architecture", arguments.get("focus", "the current change")),
        "security-audit": ("security", arguments.get("focus", "the current change")),
        "debugging-assist": ("debugging", arguments.get("error", "the reported error")),
        "planning-review": ("planning", arguments.get("goal", "the current goal")),
        "code-review": ("review", arguments.get("focus", "the current change")),
        "optimization-review": ("optimization", arguments.get("focus", "the current change")),
        "documentation-review": ("documentation", arguments.get("focus", "the current documentation")),
    }
    advisor_type, question = mapping.get(name, ("architecture", "Review the current task"))
    text = (
        f"Call Athena:consult with advisor_type='{advisor_type}', "
        f"question='{question}', and include session_context with goal, relevant_files, "
        f"recent_errors, and attempts."
    )
    return [PromptMessage(role="user", content=TextContent(type="text", text=text))]

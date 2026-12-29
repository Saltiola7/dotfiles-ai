from pathlib import Path


SKILLS = Path(__file__).parents[1] / "dot_agents/skills"


def instruction(path: str) -> str:
    return " ".join((SKILLS / path).read_text(encoding="utf-8").split())


def test_primary_continuity_holds_only_bound_work():
    build = instruction("dbsctr/SKILL.md")
    heading = "### Primary model continuity"
    assert heading in build
    continuity = build.split(heading, 1)[1].split(" ## ", 1)[0]

    for clause in (
        "primary model changes or its binding cannot be verified",
        "model, provider, variant, original-session and role constraints",
        "Hold a mismatched or unverifiable model-bound step and work that depends on it",
        "Continue independently authorized work only after checking prerequisites, permissions, ownership and unresolved effects",
        "Keep session and worker settings, approvals, claims and existing grants unchanged",
        "No fallback, replay, new authority or automatic switch",
        "Keep exact batch and worker bindings and operator proof requirements",
        "revalidate identity and current state",
        "resume from verified evidence in place",
        "Report the precise blocked action, what is still proceeding, any decision needed and the next step",
        "If nothing eligible remains, say so",
    ):
        assert clause in continuity, clause


def test_discovery_keeps_its_original_conversation_and_restrictions():
    discovery = instruction("discovery/SKILL.md")
    assert (
        "[Primary model continuity](../dbsctr/SKILL.md#primary-model-continuity)"
        in discovery
    )
    assert "Keep the original Discovery conversation and its restrictions" in discovery
    assert "Plan is read-only" in discovery
    assert "General continuation and native shell permission are not plan-specific approval" in discovery


def test_delegation_keeps_exact_worker_binding():
    handoff = instruction("dbsctr/references/delegation-handoff.md")
    assert "[Primary model continuity](../SKILL.md#primary-model-continuity)" in handoff
    for clause in (
        "operator approves that exact digest",
        "reopen the original session by session ID",
        "use the exact worker route in the reviewed claim",
        "A different model or variant requires a fresh preview and approval",
        "Keep the primary's settings and existing grants unchanged",
        "`google-vertex/claude-sonnet-5-5@default` model override and medium variant",
        "the orchestrator keeps its Opus default",
        "`openai/gpt-6.2-sol` and medium variant",
        "Verify agent, provider, model and variant by session readback",
        "Do not invoke a model-pinned slash command that would override the worker selection",
    ):
        assert clause in handoff, clause

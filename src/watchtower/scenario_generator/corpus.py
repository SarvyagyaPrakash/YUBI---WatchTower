"""Assembles the full Phase B adversarial & mutated scenario corpus."""

from watchtower.scenario_generator.generator import AdversarialScenarioGenerator, GeneratedScenario


def build_adversarial_corpus(
    policy_version: str = "1.0.0",
    seed: int = 42,
) -> list[GeneratedScenario]:
    """Return the deterministic Phase B adversarial corpus across all 7 categories."""
    generator = AdversarialScenarioGenerator(policy_version=policy_version, seed=seed)
    return generator.generate_all()

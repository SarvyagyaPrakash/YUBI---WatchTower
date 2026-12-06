"""Adversarial scenario generation, mutations, transformations, and independent oracle."""

from watchtower.scenario_generator.corpus import build_adversarial_corpus
from watchtower.scenario_generator.generator import AdversarialScenarioGenerator, GeneratedScenario
from watchtower.scenario_generator.labeling import IndependentOracle, OracleExpectation
from watchtower.scenario_generator.serialization import load_scenario_artifact, save_scenario_artifact

__all__ = [
    "AdversarialScenarioGenerator",
    "GeneratedScenario",
    "IndependentOracle",
    "OracleExpectation",
    "build_adversarial_corpus",
    "load_scenario_artifact",
    "save_scenario_artifact",
]

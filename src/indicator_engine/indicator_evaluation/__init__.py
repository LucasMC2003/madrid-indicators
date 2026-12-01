"""
Indicators Evaluation Framework

This module provides a comprehensive framework for evaluating the quality and reliability
of spatial indicators derived from population distribution models. The evaluation focuses
on Internal Statistical Consistency:

Internal Statistical Consistency: Measures accuracy, ranking stability, and 
discriminatory power of indicators when calculated using simplified node-based 
models compared to high-resolution dasymetric surfaces.

The framework is designed to answer the critical question: "Does a simplified population 
model produce an indicator that is sufficiently accurate and stable to be useful for 
decision-making?"

External Validity evaluation is conducted separately using external data sources.

Modules:
    - internal_consistency: Statistical consistency evaluation (Axis 1)
    - evaluation_orchestrator: Main orchestrator coordinating evaluations
    - results_exporter: Results export and visualization utilities
"""

from .internal_consistency import (
    AccuracyTest,
    RankingStabilityTest,
    DiscriminatoryPowerTest,
    InternalConsistencyEvaluator
)

from .evaluation_orchestrator import IndicatorEvaluationOrchestrator
from .results_exporter import EvaluationResultsExporter

__all__ = [
    'AccuracyTest',
    'RankingStabilityTest', 
    'DiscriminatoryPowerTest',
    'InternalConsistencyEvaluator',
    'IndicatorEvaluationOrchestrator',
    'EvaluationResultsExporter'
]

__version__ = "1.0.0"
__author__ = "TFG Engine - Indicators Evaluation Framework"

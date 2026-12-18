"""Public package interface for prometheus_alert_burn_auditor.

Exposes configuration loading, deterministic 30-day banking trace synthesis,
static vs multi-window burn-rate evaluation, cardinality auditing, and
CloudWatch alarm translation.
"""

from prometheus_alert_burn_auditor.cardinality import (
    CardinalityAuditReport,
    audit_all_contracts,
    audit_cloudwatch_alarms,
    audit_java_filter,
    audit_logback_config,
    audit_prometheus_rules,
)
from prometheus_alert_burn_auditor.config import AuditPolicy, PolicyError, load_policy
from prometheus_alert_burn_auditor.evaluator import (
    AlertEpisode,
    PolicyEvaluationResult,
    ResolutionFloorReport,
    compute_resolution_floor,
    evaluate_mwmbr,
    evaluate_static_threshold,
)
from prometheus_alert_burn_auditor.trace_generator import (
    GeneratedTrace,
    InjectedEvent,
    MinuteSample,
    generate_banking_trace,
    generate_flapping_outage_trace,
)
from prometheus_alert_burn_auditor.translator import translate_prometheus_to_cloudwatch

__version__ = "1.0.0"

__all__ = [
    "AlertEpisode",
    "AuditPolicy",
    "CardinalityAuditReport",
    "GeneratedTrace",
    "InjectedEvent",
    "MinuteSample",
    "PolicyError",
    "PolicyEvaluationResult",
    "ResolutionFloorReport",
    "__version__",
    "audit_all_contracts",
    "audit_cloudwatch_alarms",
    "audit_java_filter",
    "audit_logback_config",
    "audit_prometheus_rules",
    "compute_resolution_floor",
    "evaluate_mwmbr",
    "evaluate_static_threshold",
    "generate_banking_trace",
    "generate_flapping_outage_trace",
    "load_policy",
    "translate_prometheus_to_cloudwatch",
]

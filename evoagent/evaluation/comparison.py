"""Compare already-generated scores without invoking a reviewer."""
from typing import Any, Dict


def comparison_summary(
    baseline: dict, candidate: dict, minimum_f1_improvement: float = 0.02,
    minimum_execution_success: float = 0.98, minimum_safe_fix_rate: float = 0.75,
    minimum_e2e_fix_rate: float = 0.60,
) -> Dict[str, Any]:
    metrics = (
        "precision", "recall", "f1", "severity_accuracy", "high_risk_recall",
        "clean_accuracy", "execution_success_rate", "safe_fix_rate",
        "e2e_security_fix_rate",
    )
    quantitative_gates = {
        "validation_f1_improvement": {
            "passed": (
                candidate["by_split"]["validation"]["f1"]
                >= baseline["by_split"]["validation"]["f1"] + minimum_f1_improvement
            ),
            "minimum_delta": minimum_f1_improvement,
        },
        "high_risk_recall_non_regression": {
            "passed": (
                candidate["metrics"]["high_risk_recall"]
                >= baseline["metrics"]["high_risk_recall"]
            ),
        },
        "clean_accuracy_non_regression": {
            "passed": (
                candidate["metrics"]["clean_accuracy"]
                >= baseline["metrics"]["clean_accuracy"]
            ),
        },
        "holdout_f1_non_regression": {
            "passed": (
                candidate["by_split"]["holdout"]["f1"]
                >= baseline["by_split"]["holdout"]["f1"]
            ),
        },
        "execution_success": {
            "passed": (
                candidate["metrics"]["execution_success_rate"]
                >= minimum_execution_success
            ),
            "minimum": minimum_execution_success,
        },
        "safe_fix_rate": {
            "passed": candidate["metrics"]["safe_fix_rate"] >= minimum_safe_fix_rate,
            "minimum": minimum_safe_fix_rate,
        },
        "e2e_security_fix_rate": {
            "passed": (
                candidate["metrics"]["e2e_security_fix_rate"] >= minimum_e2e_fix_rate
            ),
            "minimum": minimum_e2e_fix_rate,
        },
    }
    source_kinds = set(candidate["dataset"].get("source_kinds") or [])
    provenance_gate = {
        "passed": source_kinds == {"public-github-pr"},
        "required_source_kind": "public-github-pr",
        "actual_source_kinds": sorted(source_kinds),
    }
    gates = dict(quantitative_gates)
    gates["production_data_provenance"] = provenance_gate
    quantitative_passed = all(
        item["passed"] for item in quantitative_gates.values()
    )
    return {
        "dataset_sha256": candidate["dataset"]["sha256"],
        "baseline": baseline["name"],
        "candidate": candidate["name"],
        "deltas": {
            metric: round(
                candidate["metrics"][metric] - baseline["metrics"][metric], 4
            )
            for metric in metrics
        },
        "release_gate": {
            "passed": all(item["passed"] for item in gates.values()),
            "quantitative_passed": quantitative_passed,
            "production_activation_allowed": (
                quantitative_passed and provenance_gate["passed"]
            ),
            "gates": gates,
        },
    }

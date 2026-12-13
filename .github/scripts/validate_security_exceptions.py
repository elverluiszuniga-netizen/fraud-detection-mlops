"""Enforce exact, time-bounded vulnerability exceptions for the runtime image."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any


class SecurityPolicyError(ValueError):
    """Raised when a scan finding is not covered by a valid individual decision."""


def load_json(path: Path) -> dict[str, Any]:
    """Load a JSON object from a UTF-8 file."""
    content = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(content, dict):
        raise SecurityPolicyError(f"Expected a JSON object in {path}")
    return content


def high_critical_findings(report: dict[str, Any]) -> list[dict[str, str]]:
    """Return normalized High and Critical findings from a Trivy JSON report."""
    findings: list[dict[str, str]] = []
    for result in report.get("Results", []):
        for vulnerability in result.get("Vulnerabilities") or []:
            severity = str(vulnerability.get("Severity", ""))
            if severity not in {"HIGH", "CRITICAL"}:
                continue
            findings.append(
                {
                    "cve": str(vulnerability.get("VulnerabilityID", "")),
                    "package": str(vulnerability.get("PkgName", "")),
                    "version": str(vulnerability.get("InstalledVersion", "")),
                    "severity": severity,
                }
            )
    return findings


def finding_key(finding: dict[str, str]) -> tuple[str, str, str]:
    """Return the exact identifier for one affected installed component."""
    return finding["cve"], finding["package"], finding["version"]


def active_exceptions(
    policy: dict[str, Any], today: date
) -> dict[tuple[str, str, str], dict[str, Any]]:
    """Validate expiration and return only individually approved exceptions."""
    try:
        issued_on = date.fromisoformat(str(policy["issued_on"]))
    except (KeyError, ValueError) as error:
        raise SecurityPolicyError("Policy lacks a valid issued_on date") from error
    exceptions: dict[tuple[str, str, str], dict[str, Any]] = {}
    for exception in policy.get("exceptions", []):
        expires_on = date.fromisoformat(exception["expires_on"])
        key = (
            exception["cve"],
            exception["package"],
            exception["installed_version"],
        )
        if expires_on < today:
            raise SecurityPolicyError(f"Expired exception: {key}")
        if (expires_on - issued_on).days > 30:
            raise SecurityPolicyError(f"Exception exceeds 30 days: {key}")
        if exception.get("severity") != "HIGH":
            raise SecurityPolicyError(f"Only HIGH exceptions are permitted: {key}")
        if exception.get("residual_risk") != "low":
            raise SecurityPolicyError(f"Residual risk is not low: {key}")
        if not exception.get("approved_by") or not exception.get("controls"):
            raise SecurityPolicyError(f"Missing approval or controls: {key}")
        if key in exceptions:
            raise SecurityPolicyError(f"Duplicate exception: {key}")
        exceptions[key] = exception
    return exceptions


def vex_not_affected_keys(vex: dict[str, Any]) -> set[tuple[str, str, str]]:
    """Read exact non-affected component assertions from the project OpenVEX file."""
    keys: set[tuple[str, str, str]] = set()
    for statement in vex.get("statements", []):
        metadata = statement.get("x_fraud_runtime", {})
        vulnerability = statement.get("vulnerability", {})
        if statement.get("status") != "not_affected":
            continue
        key = (
            str(vulnerability.get("name", "")),
            str(metadata.get("package", "")),
            str(metadata.get("installed_version", "")),
        )
        if not all(key):
            raise SecurityPolicyError("VEX statement lacks an exact component identity")
        keys.add(key)
    return keys


def validate_report(
    report: dict[str, Any],
    policy: dict[str, Any],
    vex: dict[str, Any],
    today: date,
    inventory_sha256: str,
) -> None:
    """Fail closed for new, expired, changed, or insufficiently assessed findings."""
    expected_inventory = policy.get("artifact", {}).get("inventory_sha256")
    if inventory_sha256 != expected_inventory:
        raise SecurityPolicyError("Runtime component inventory changed")
    exceptions = active_exceptions(policy, today)
    vex_keys = vex_not_affected_keys(vex)
    for finding in high_critical_findings(report):
        key = finding_key(finding)
        if finding["severity"] == "HIGH" and key in exceptions:
            continue
        if finding["severity"] == "CRITICAL" and key in vex_keys:
            continue
        raise SecurityPolicyError(f"Unapproved finding: {key} ({finding['severity']})")


def parse_args() -> argparse.Namespace:
    """Parse command-line locations and allow deterministic test dates."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--exceptions", type=Path, required=True)
    parser.add_argument("--vex", type=Path, required=True)
    parser.add_argument("--today", type=date.fromisoformat, default=date.today())
    parser.add_argument("--inventory-sha256", required=True)
    return parser.parse_args()


def main() -> None:
    """Validate the scan report against the approved individual decisions."""
    arguments = parse_args()
    report = (
        json.loads(sys.stdin.read())
        if str(arguments.report) == "-"
        else load_json(arguments.report)
    )
    validate_report(
        report,
        load_json(arguments.exceptions),
        load_json(arguments.vex),
        arguments.today,
        arguments.inventory_sha256,
    )


if __name__ == "__main__":
    main()

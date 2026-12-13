# ruff: noqa: I001
"""Unit tests for exact, expiring runtime vulnerability decisions."""

from __future__ import annotations

import sys
from copy import deepcopy
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / ".github" / "scripts"))

from validate_security_exceptions import SecurityPolicyError, validate_report


INVENTORY_SHA256 = "inventory-sha256"
TODAY = date(2026, 12, 13)


def finding(cve: str, package: str, version: str, severity: str) -> dict[str, object]:
    """Create one minimal Trivy JSON finding."""
    return {
        "Results": [
            {
                "Vulnerabilities": [
                    {
                        "VulnerabilityID": cve,
                        "PkgName": package,
                        "InstalledVersion": version,
                        "Severity": severity,
                    }
                ]
            }
        ]
    }


def policy(expires_on: str = "2027-01-12") -> dict[str, object]:
    """Create an exact, active low-risk High exception policy."""
    return {
        "issued_on": "2026-12-13",
        "artifact": {"inventory_sha256": INVENTORY_SHA256},
        "exceptions": [
            {
                "cve": "CVE-2026-41992",
                "package": "gzip",
                "installed_version": "1.12-1",
                "severity": "HIGH",
                "residual_risk": "low",
                "approved_by": "project-owner",
                "expires_on": expires_on,
                "controls": ["non-root runtime"],
            }
        ],
    }


def vex() -> dict[str, object]:
    """Create the exact zlib not-affected assertion used by the gate."""
    return {
        "statements": [
            {
                "status": "not_affected",
                "vulnerability": {"name": "CVE-2023-45853"},
                "x_fraud_runtime": {
                    "package": "zlib1g",
                    "installed_version": "1:1.2.13.dfsg-1+deb12u1",
                },
            }
        ]
    }


def test_active_exact_exception_is_accepted() -> None:
    """The approved High finding passes only with its exact package version."""
    validate_report(
        finding("CVE-2026-41992", "gzip", "1.12-1", "HIGH"),
        policy(),
        vex(),
        TODAY,
        INVENTORY_SHA256,
    )


def test_zlib_vex_is_accepted_only_as_critical_exact_match() -> None:
    """The VEX covers one exact Critical component, not a severity class."""
    validate_report(
        finding("CVE-2023-45853", "zlib1g", "1:1.2.13.dfsg-1+deb12u1", "CRITICAL"),
        policy(),
        vex(),
        TODAY,
        INVENTORY_SHA256,
    )


def test_expired_exception_blocks_publication() -> None:
    """An exception expires automatically without a workflow edit."""
    with pytest.raises(SecurityPolicyError, match="Expired"):
        validate_report(
            finding("CVE-2026-41992", "gzip", "1.12-1", "HIGH"),
            policy("2026-12-12"),
            vex(),
            TODAY,
            INVENTORY_SHA256,
        )


def test_exception_longer_than_30_days_blocks_publication() -> None:
    """The policy cannot extend a residual-risk acceptance beyond 30 days."""
    with pytest.raises(SecurityPolicyError, match="30 days"):
        validate_report(
            finding("CVE-2026-41992", "gzip", "1.12-1", "HIGH"),
            policy("2027-01-13"),
            vex(),
            TODAY,
            INVENTORY_SHA256,
        )


def test_new_or_changed_component_blocks_publication() -> None:
    """A new CVE or changed affected package version fails closed."""
    with pytest.raises(SecurityPolicyError, match="Unapproved"):
        validate_report(
            finding("CVE-2099-0001", "new-package", "1.0", "HIGH"),
            policy(),
            vex(),
            TODAY,
            INVENTORY_SHA256,
        )
    with pytest.raises(SecurityPolicyError, match="Unapproved"):
        validate_report(
            finding("CVE-2026-41992", "gzip", "1.13-1", "HIGH"),
            policy(),
            vex(),
            TODAY,
            INVENTORY_SHA256,
        )


def test_inventory_change_blocks_publication() -> None:
    """A component inventory mutation requires an explicit reviewed update."""
    with pytest.raises(SecurityPolicyError, match="inventory"):
        validate_report(
            finding("CVE-2026-41992", "gzip", "1.12-1", "HIGH"),
            deepcopy(policy()),
            vex(),
            TODAY,
            "different-inventory",
        )

"""Unit tests bổ sung kiểm tra các trường hợp biên cho CP2 (bundle), CP3 (gate) và CP4 (release)."""

import json
import pytest

from lab.bundle import compute_digest
from lab.gate import QUALITY_CHECKS, decide
from lab.release import AUDIT_FIELDS, decide_and_record


BASE_BUNDLE = {
    "name": "logix-ops-triage",
    "description": "bản gốc",
    "commit_message": "init",
    "model": "logix-mini",
    "params": {"temperature": 0.2, "max_tokens": 256},
    "prompt": "Phân loại ticket và trả về JSON.",
    "tools": [
        {
            "name": "lookup_order",
            "description": "Tra đơn",
            "parameters": {"order_id": "string", "verbose": "boolean"},
        }
    ],
}


# ---------- CP2: compute_digest edge cases ----------
def test_digest_invariant_to_top_level_and_nested_key_order():
    reordered = {
        "tools": [
            {
                "parameters": {"verbose": "boolean", "order_id": "string"},
                "description": "Tra đơn",
                "name": "lookup_order",
            }
        ],
        "prompt": "Phân loại ticket và trả về JSON.",
        "params": {"max_tokens": 256, "temperature": 0.2},
        "model": "logix-mini",
    }
    assert compute_digest(reordered) == compute_digest(BASE_BUNDLE)


def test_digest_ignores_all_non_pinned_metadata():
    modified = {
        **BASE_BUNDLE,
        "name": "other-name",
        "description": "mô tả hoàn toàn khác",
        "commit_message": "hotfix message",
        "author": "alice",
    }
    assert compute_digest(modified) == compute_digest(BASE_BUNDLE)


@pytest.mark.parametrize(
    "mutator",
    [
        lambda d: d.__setitem__("model", "logix-pro"),
        lambda d: d.__setitem__("prompt", d["prompt"] + " "),
        lambda d: d["params"].__setitem__("max_tokens", 128),
        lambda d: d["tools"][0]["parameters"].__setitem__("orderId", "string"),
        lambda d: d.pop("tools"),
    ],
)
def test_digest_changes_when_any_pinned_field_changes(mutator):
    other = json.loads(json.dumps(BASE_BUNDLE))
    mutator(other)
    assert compute_digest(other) != compute_digest(BASE_BUNDLE)


# ---------- CP3: gate.decide edge cases ----------
def test_gate_inconclusive_when_metric_key_missing_or_none(policy, metrics):
    missing_cand = metrics()
    del missing_cand["score"]
    g1 = decide(metrics(), missing_cand, policy)
    assert g1["decision"] == "INCONCLUSIVE"
    assert g1["policy_version"] == policy["policy_version"]
    assert g1["reasons"]

    none_base = metrics(p95_latency_ms=None)
    g2 = decide(none_base, metrics(), policy)
    assert g2["decision"] == "INCONCLUSIVE"
    assert g2["reasons"]


def test_gate_inconclusive_when_baseline_low_samples_or_low_coverage(policy, metrics):
    g1 = decide(metrics(n=10), metrics(), policy)
    assert g1["decision"] == "INCONCLUSIVE"

    g2 = decide(metrics(), metrics(judge_coverage=0.85), policy)
    assert g2["decision"] == "INCONCLUSIVE"

    g3 = decide(metrics(judge_coverage=0.8), metrics(), policy)
    assert g3["decision"] == "INCONCLUSIVE"


def test_gate_inconclusive_when_baseline_latency_or_cost_non_positive(policy, metrics):
    assert decide(metrics(p95_latency_ms=0.0), metrics(), policy)["decision"] == "INCONCLUSIVE"
    assert decide(metrics(cost_per_item_usd=0.0), metrics(), policy)["decision"] == "INCONCLUSIVE"
    assert decide(metrics(cost_per_item_usd=-0.01), metrics(), policy)["decision"] == "INCONCLUSIVE"


def test_gate_inconclusive_takes_precedence_over_fail(policy, metrics):
    # Candidate fails every quality check, but coverage is below min_judge_coverage
    bad_cand = metrics(
        judge_coverage=0.5,
        json_valid_rate=0.1,
        tool_error_rate=0.9,
        score=0.1,
        p95_latency_ms=5000.0,
        cost_per_item_usd=1.0,
    )
    g = decide(metrics(), bad_cand, policy)
    assert g["decision"] == "INCONCLUSIVE"
    assert g["reasons"]


def test_gate_fails_on_subtle_score_drop_even_when_high_score(policy, metrics):
    # 0.95 -> 0.91 is still high overall, but drop 0.04 > score_drop_max (0.02)
    g = decide(metrics(score=0.95), metrics(score=0.91), policy)
    assert g["decision"] == "FAIL"
    assert [c["name"] for c in g["checks"]] == list(QUALITY_CHECKS)
    failed = [c["name"] for c in g["checks"] if not c["ok"]]
    assert failed == ["score_drop"]
    assert len(g["reasons"]) == 1


def test_gate_computes_all_five_checks_when_multiple_fail(policy, metrics):
    bad = metrics(
        json_valid_rate=0.8,
        tool_error_rate=0.2,
        score=0.7,
        p95_latency_ms=1500.0,
        cost_per_item_usd=0.0003,
    )
    g = decide(metrics(), bad, policy)
    assert g["decision"] == "FAIL"
    assert [c["name"] for c in g["checks"]] == list(QUALITY_CHECKS)
    assert all(not c["ok"] for c in g["checks"])
    assert len(g["reasons"]) == 5


def test_gate_passes_at_exact_policy_boundaries(policy, metrics):
    base = metrics(n=15, judge_coverage=0.9, score=0.80, p95_latency_ms=1000.0, cost_per_item_usd=0.0001)
    cand = metrics(
        n=15,
        judge_coverage=0.9,
        json_valid_rate=0.95,
        tool_error_rate=0.05,
        score=0.78,
        p95_latency_ms=1300.0,
        cost_per_item_usd=0.0002,
    )
    g = decide(base, cand, policy)
    assert g["decision"] == "PASS"
    assert all(c["ok"] for c in g["checks"])
    assert g["reasons"] == []


# ---------- CP4: release.decide_and_record edge cases ----------
class _DummyRegistry:
    def __init__(self):
        self.labels = {"production": 1}
        self.versions = {1: {"version": 1, "digest": "sha256:1111111111111111"}}
        self.label_calls = []

    def register(self, bundle):
        for e in self.versions.values():
            if e["digest"] == bundle.digest:
                return e
        v = max(self.versions) + 1
        self.versions[v] = {"version": v, "digest": bundle.digest}
        return self.versions[v]

    def set_label(self, version, label="production", reason=""):
        self.labels[label] = version
        self.label_calls.append((version, label, reason))
        return self.versions[version]

    def by_label(self, label="production"):
        return self.versions[self.labels[label]]


class _DummyBundle:
    def __init__(self, digest="sha256:2222222222222222"):
        self.digest = digest
        self.data = {}
        self.path = None


def test_release_inconclusive_pauses_without_moving_production(tmp_path, policy):
    reg = _DummyRegistry()
    audit = tmp_path / "audit.jsonl"
    rec = decide_and_record(
        release_id="rel-pause",
        gate_result={"decision": "INCONCLUSIVE"},
        candidate=_DummyBundle(),
        baseline_entry=reg.by_label(),
        registry=reg,
        audit_path=audit,
        policy=policy,
        dataset_version="ds-1234",
        evidence={"gate": "submission/reports/rel-pause-gate.json"},
        actor="student-2A202603495",
    )
    assert rec["action"] == "paused"
    assert rec["production_version_after"] == 1
    assert reg.labels["production"] == 1
    assert rec["candidate_version"] == 2  # candidate still registered
    assert set(AUDIT_FIELDS).issubset(rec.keys())
    assert len(audit.read_text(encoding="utf-8").splitlines()) == 1


def test_release_valid_override_promotes_on_fail_and_inconclusive(tmp_path, policy):
    for decision in ("FAIL", "INCONCLUSIVE"):
        reg = _DummyRegistry()
        audit = tmp_path / f"audit-{decision}.jsonl"
        ov = {"name": "emergency-promotion-v1", "reason": "Sales urgent", "ticket": "INC-101"}
        rec = decide_and_record(
            release_id=f"rel-ov-{decision}",
            gate_result={"decision": decision},
            candidate=_DummyBundle(),
            baseline_entry=reg.by_label(),
            registry=reg,
            audit_path=audit,
            policy=policy,
            dataset_version="ds-1234",
            evidence={},
            actor="student-2A202603495",
            override=ov,
        )
        assert rec["action"] == "override-promoted"
        assert rec["production_version_after"] == 2
        assert reg.labels["production"] == 2
        assert rec["override"] == ov
        assert set(AUDIT_FIELDS).issubset(rec.keys())


@pytest.mark.parametrize(
    "bad_override",
    [
        {},
        {"name": "unknown-override", "reason": "urgent", "ticket": "INC-1"},
        {"name": "emergency-promotion-v1", "reason": "   ", "ticket": "INC-1"},
        {"name": "emergency-promotion-v1", "reason": "urgent", "ticket": "  "},
        {"name": "emergency-promotion-v1", "reason": None, "ticket": "INC-1"},
    ],
)
def test_release_invalid_override_raises_without_audit_or_promotion(tmp_path, policy, bad_override):
    reg = _DummyRegistry()
    audit = tmp_path / "audit.jsonl"
    with pytest.raises(ValueError):
        decide_and_record(
            release_id="rel-bad-ov",
            gate_result={"decision": "FAIL"},
            candidate=_DummyBundle(),
            baseline_entry=reg.by_label(),
            registry=reg,
            audit_path=audit,
            policy=policy,
            dataset_version="ds-1234",
            evidence={},
            actor="student-2A202603495",
            override=bad_override,
        )
    assert reg.labels["production"] == 1
    assert not audit.exists()

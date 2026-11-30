#!/usr/bin/env python3
"""Negative tests for the EWPR scorer (scripts/agent-loop/run_eval.py).

Run:  python3 evals/world-model/tests/test_scorer.py

Every test builds a fresh throwaway workspace in a temp dir from the
synthetic fixtures in tests/fixtures/ (invented entities, invented
numbers, example.invalid URLs). No test reads, writes, or touches any
real case file, any real snapshot, or the real holdout directory.

Exit code is 0 only when every test passes.
"""

import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "fixtures")
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
RUN_EVAL = os.path.join(REPO_ROOT, "scripts", "agent-loop", "run_eval.py")
RUN_WRAPPER = os.path.join(REPO_ROOT, "scripts", "agent-loop", "run")

SNAPSHOT_ROLES = (
    ("capacity_map", "snapshots/capacity.json"),
    ("relations", "snapshots/relations.json"),
    ("actions", "snapshots/actions.json"),
    ("arena", "snapshots/arena.json"),
    ("history", "snapshots/history.json"),
)

AS_OF = "2026-11-26"


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def base_case(case_id, **overrides):
    """A valid capacity value case (100 MW, fake-plant-a)."""
    case = {
        "case_id": case_id,
        "set": "dev",
        "layer": "hardware_supply",
        "coverage_type": "plain_fact",
        "question": "虚构电厂A的容量是多少？",
        "check": {
            "type": "capacity_map_value",
            "ref": "projects:fake-plant-a",
            "field": "capacity",
            "expected": 100,
            "unit": "MW",
            "tolerance": 0,
        },
        "expected_kind": "value",
        "evidence": {
            "source_url": "https://example.invalid/fake-a",
            "publisher": "虚构来源",
            "published_at": "2026-11-20",
            "retrieved_at": "2026-11-26",
            "excerpt": "虚构来源称虚构电厂A容量 100MW。",
            "verification": "verified",
        },
        "as_of": AS_OF,
        "eval_version": "ewpr-v1",
        "notes": "SYNTHETIC test case.",
    }
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(case.get(key), dict):
            case[key].update(value)
        else:
            case[key] = value
    return case


def write_cases(path, cases):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        for case in cases:
            handle.write(json.dumps(case, ensure_ascii=False) + "\n")


class ScorerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ewpr-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for _role, rel in SNAPSHOT_ROLES:
            src = os.path.join(FIXTURES, rel)
            dst = os.path.join(self.tmp, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
        self.manifest_path = os.path.join(self.tmp, "manifest.json")
        self.write_manifest()

    def write_manifest(self, dev="cases/dev_cases.jsonl",
                       holdout="cases/holdout_cases.jsonl"):
        os.makedirs(os.path.join(self.tmp, "cases"), exist_ok=True)
        shutil.copyfile(os.path.join(FIXTURES, "cases", "dev_cases.jsonl"),
                        os.path.join(self.tmp, "cases", "dev_cases.jsonl"))
        shutil.copyfile(
            os.path.join(FIXTURES, "cases", "holdout_cases.jsonl"),
            os.path.join(self.tmp, "cases", "holdout_cases.jsonl"))
        manifest = {
            "manifest_version": "ewpr-manifest-v1",
            "eval_version": "ewpr-v1",
            "as_of": AS_OF,
            "cases": {"dev": dev, "holdout": holdout},
            "snapshots": [
                {"path": rel, "sha256": sha256_file(
                    os.path.join(self.tmp, rel)), "role": role}
                for role, rel in SNAPSHOT_ROLES
            ],
        }
        with open(self.manifest_path, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(manifest, sort_keys=True, indent=2,
                                    ensure_ascii=False) + "\n")
        # Also place a copy at the default location the `run` wrapper
        # reads (evals/world-model/manifest.json), mirroring the real
        # repo layout.
        default_dir = os.path.join(self.tmp, "evals", "world-model")
        os.makedirs(default_dir, exist_ok=True)
        shutil.copyfile(self.manifest_path,
                        os.path.join(default_dir, "manifest.json"))
        return manifest

    def write_custom_cases(self, cases, name="custom.jsonl"):
        path = os.path.join(self.tmp, "cases", name)
        write_cases(path, cases)
        return "cases/%s" % name

    def run_eval(self, extra_args=(), out_name="report.json"):
        out_path = os.path.join(self.tmp, out_name)
        proc = subprocess.run(
            [sys.executable, RUN_EVAL, "--root", self.tmp,
             "--manifest", "manifest.json", "--out", out_path] + list(extra_args),
            capture_output=True, text=True)
        report = None
        if os.path.isfile(out_path):
            with open(out_path, encoding="utf-8") as handle:
                report = json.load(handle)
        return proc, out_path, report

    def score(self, cases, extra_args=()):
        rel = self.write_custom_cases(cases)
        self.write_manifest(dev=rel)
        return self.run_eval(extra_args=extra_args)

    def verdict_of(self, report, case_id):
        for entry in report["cases"]:
            if entry["case_id"] == case_id:
                return entry
        self.fail("case %s missing from report" % case_id)

    # ------------------------------------------------------------ happy

    def test_fixture_dev_set_scores_100(self):
        proc, _path, report = self.run_eval()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(report["total"], 6)
        self.assertEqual(report["passed"], 6)
        self.assertEqual(report["failed"], 0)
        self.assertEqual(report["invalid"], [])
        self.assertEqual(report["ewpr"], 100.0)
        self.assertEqual(report["evaluator_version"], "ewpr-scorer-v1.3")
        self.assertEqual(report["per_layer"]["hardware_supply"],
                         {"total": 1, "passed": 1})

    def test_relation_action_arena_history_lookups_pass(self):
        proc, _path, report = self.run_eval()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for case_id in ("EWPR-T-003", "EWPR-T-004", "EWPR-T-005",
                        "EWPR-T-006"):
            entry = self.verdict_of(report, case_id)
            self.assertEqual(entry["verdict"], "PASS", entry)

    # ------------------------------------------- arena / ungeolocated
    # M2 scorer fix (ewpr-scorer-v1.1): locate_arena previously never
    # searched the "ungeolocated" list, so a record without a location
    # could never be found. These tests pin the fix and the
    # geo_nodes composite-id rule (bare record_id must NOT match).

    def arena_case(self, case_id, ref, expected, field="capacity",
                   unit="MW"):
        return base_case(case_id, check={
            "type": "arena_node", "ref": ref, "field": field,
            "expected": expected, "unit": unit, "tolerance": 0})

    def test_ungeolocated_prefixed_ref_passes(self):
        proc, _path, report = self.score(
            [self.arena_case("N-20", "ungeolocated:fake-unplaced", 5)])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.verdict_of(report, "N-20")["verdict"],
                         "PASS")

    def test_ungeolocated_bare_ref_passes(self):
        proc, _path, report = self.score(
            [self.arena_case("N-21", "fake-unplaced", 5)])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.verdict_of(report, "N-21")["verdict"],
                         "PASS")

    def test_ungeolocated_missing_ref_fails(self):
        proc, _path, report = self.score(
            [self.arena_case("N-22", "ungeolocated:no-such-record", 5)])
        entry = self.verdict_of(report, "N-22")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "missing_ref")

    def test_wrong_collection_does_not_find_ungeolocated(self):
        # An ungeolocated id must NOT be found through another
        # collection: collection scoping still applies after the fix.
        proc, _path, report = self.score(
            [self.arena_case("N-23", "players:fake-unplaced", 5)])
        entry = self.verdict_of(report, "N-23")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "missing_ref")

    def test_geo_nodes_composite_id_passes(self):
        proc, _path, report = self.score(
            [self.arena_case("N-24",
                             "geo_nodes:fake-plant-b#虚构地点B", 8)])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.verdict_of(report, "N-24")["verdict"],
                         "PASS")

    def test_geo_nodes_bare_record_id_fails(self):
        # Deliberate: geo_nodes match only on the composite
        # "record_id#location" id. A bare record_id must NOT match,
        # because three real record_ids map to more than one geo
        # node and first-match-wins would pick the wrong one.
        proc, _path, report = self.score(
            [self.arena_case("N-25", "geo_nodes:fake-plant-b", 8)])
        entry = self.verdict_of(report, "N-25")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "missing_ref")

    # ---------------------------------------------- arena / forecasts
    # M2 close-out (ewpr-scorer-v1.2): the arena "forecasts"
    # collection is a dict {"forecasts": [...]}, not a list, and its
    # entries carry "forecast_id", not "id". locate_arena previously
    # iterated the dict (string keys) and matched on "id", so no
    # forecast could ever be found. These tests pin the unwrap and
    # the forecast_id match. Fixture entries: SYNTH-FC-01 has no "id"
    # field; SYNTH-FC-02 carries a decoy "id" that must NOT match.

    def test_forecasts_prefixed_ref_passes(self):
        proc, _path, report = self.score(
            [self.arena_case("N-26", "forecasts:SYNTH-FC-01", 0.6,
                             field="probability", unit="")])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.verdict_of(report, "N-26")["verdict"],
                         "PASS")

    def test_forecasts_bare_ref_passes(self):
        proc, _path, report = self.score(
            [self.arena_case("N-27", "SYNTH-FC-01", 0.6,
                             field="probability", unit="")])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.verdict_of(report, "N-27")["verdict"],
                         "PASS")

    def test_forecasts_missing_id_fails(self):
        proc, _path, report = self.score(
            [self.arena_case("N-28", "forecasts:SYNTH-FC-99", 0.6,
                             field="probability", unit="")])
        entry = self.verdict_of(report, "N-28")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "missing_ref")

    def test_forecasts_id_field_is_not_used(self):
        # SYNTH-FC-02 carries a decoy "id" ("DECOY-ID"). Matching on
        # "id" would find it here; the fix matches on "forecast_id"
        # only, so this ref must NOT resolve.
        proc, _path, report = self.score(
            [self.arena_case("N-29", "forecasts:DECOY-ID", 0.7,
                             field="probability", unit="")])
        entry = self.verdict_of(report, "N-29")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "missing_ref")

    def test_forecasts_forecast_id_matches_with_decoy_id(self):
        proc, _path, report = self.score(
            [self.arena_case("N-30", "forecasts:SYNTH-FC-02", 0.7,
                             field="probability", unit="")])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.verdict_of(report, "N-30")["verdict"],
                         "PASS")

    def test_holdout_flag_reads_holdout_file(self):
        proc, _path, report = self.run_eval(extra_args=("--holdout",),
                                            out_name="holdout.json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(report["set"], "holdout")
        self.assertEqual(report["total"], 2)
        self.assertEqual(report["passed"], 1)
        self.assertEqual(report["failed"], 1)
        self.assertEqual(report["ewpr"], 50.0)
        self.assertEqual(self.verdict_of(report, "EWPR-H-002")["verdict"],
                         "FAIL")

    # ------------------------------------------------------- value FAILs

    def test_wrong_digit_fails_value_mismatch(self):
        proc, _path, report = self.score(
            [base_case("N-01", check={"expected": 101})])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        entry = self.verdict_of(report, "N-01")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "value_mismatch")
        self.assertEqual(report["ewpr"], 0.0)

    def test_missing_ref_fails(self):
        proc, _path, report = self.score(
            [base_case("N-02", check={"ref": "projects:no-such-plant"})])
        entry = self.verdict_of(report, "N-02")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "missing_ref")

    def test_unmatched_historical_ref_fails_without_crash(self):
        # Regression test: a historical_query ref with no "/" fell back
        # to locate_action, which called season_id.strip() on None and
        # crashed the whole run (exit 1, no report). It must now be a
        # clean FAIL/missing_ref with a report.
        case = base_case("N-02b", check={
            "type": "historical_query", "ref": "gpt1:No Such Event Title",
            "field": "title", "expected": "No Such Event Title"})
        proc, _path, report = self.score([case])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        entry = self.verdict_of(report, "N-02b")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "missing_ref")

    def test_tolerance_boundary(self):
        within = base_case("N-03a", check={"expected": 102, "tolerance": 5})
        outside = base_case("N-03b", check={"expected": 102, "tolerance": 1})
        proc, _path, report = self.score([within, outside])
        self.assertEqual(self.verdict_of(report, "N-03a")["verdict"], "PASS")
        entry = self.verdict_of(report, "N-03b")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "value_mismatch")

    # ------------------------------------------------------------- units

    def test_unit_conversion_gw_to_mw_passes(self):
        case = base_case("N-04", check={
            "type": "unit_conversion", "ref": "overview:fake_total",
            "field": "value", "expected": 2000, "unit": "MW",
            "tolerance": 0})
        proc, _path, report = self.score([case])
        self.assertEqual(self.verdict_of(report, "N-04")["verdict"], "PASS")

    def test_unit_mismatch_fails(self):
        case = base_case("N-05", check={"expected": 100, "unit": "亿元"})
        proc, _path, report = self.score([case])
        entry = self.verdict_of(report, "N-05")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "unit_mismatch")

    def test_yi_yuan_to_wan_yuan_conversion(self):
        # 3亿元 = 30000万元. Exact-factor conversion must PASS.
        case = base_case("N-06", check={
            "type": "unit_conversion", "ref": "overview:fake_spend",
            "field": "value", "expected": 30000, "unit": "万元",
            "tolerance": 0})
        proc, _path, report = self.score([case])
        self.assertEqual(self.verdict_of(report, "N-06")["verdict"], "PASS")
        # Wrong target unit (MW against a money value) must FAIL.
        money = base_case("N-06b", check={
            "type": "unit_conversion", "ref": "overview:fake_spend",
            "field": "value", "expected": 3, "unit": "MW"})
        proc, _path, report = self.score([money])
        entry = self.verdict_of(report, "N-06b")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "unit_mismatch")

    # --------------------------------------- numbers: any-match (v1.3)
    # M3 scorer fix (ewpr-scorer-v1.3, D-005): a gold number+unit
    # passes if it appears anywhere in the checked field, not only
    # as the first "<number><unit>" match; for capacity-map entries
    # the entry's "detail" field is also searched. The number AND
    # the unit must both match; a gold absent from both fields
    # still FAILs. Fixture entries: fake-plant-g (gold later in
    # value), fake-plant-h (gold only in detail, not first there),
    # fake-plant-i (gold in neither field).

    def value_case(self, case_id, ref, expected, field="value",
                   unit=""):
        return base_case(case_id, check={
            "type": "capacity_map_value", "ref": ref, "field": field,
            "expected": expected, "unit": unit, "tolerance": 0})

    def test_gold_later_in_value_field_passes(self):
        # D-005 regression (within-field): value leads with
        # 116.66 亿元, gold 26.3 亿元 appears later. v1.2 FAILed
        # on the first match; v1.3 must PASS.
        proc, _path, report = self.score(
            [self.value_case("N-31", "projects:fake-plant-g",
                             "虚构电厂G 二期中标约 26.3 亿元")])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.verdict_of(report, "N-31")["verdict"],
                         "PASS")

    def test_gold_only_in_detail_passes(self):
        # D-005 regression (detail fallback): value has no 26.3,
        # detail has it (not as its first number). v1.2 FAILed;
        # v1.3 must PASS.
        proc, _path, report = self.score(
            [self.value_case("N-32", "projects:fake-plant-h",
                             "虚构电厂H 中标约 26.3 亿元")])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.verdict_of(report, "N-32")["verdict"],
                         "PASS")

    def test_gold_absent_from_value_and_detail_fails(self):
        # Negative: gold 26.3 亿元 is in neither field. Must still
        # FAIL with value_mismatch, not pass on a nearby number.
        proc, _path, report = self.score(
            [self.value_case("N-33", "projects:fake-plant-i",
                             "虚构电厂I 中标约 26.3 亿元")])
        entry = self.verdict_of(report, "N-33")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "value_mismatch")

    def test_same_number_wrong_unit_still_fails(self):
        # Strictness: 116.66 appears in value, but with unit 亿元;
        # gold 116.66 MW cannot convert. Must FAIL unit_mismatch.
        proc, _path, report = self.score(
            [self.value_case("N-34", "projects:fake-plant-g",
                             116.66, unit="MW")])
        entry = self.verdict_of(report, "N-34")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "unit_mismatch")

    def test_numeric_gold_any_match_passes(self):
        # Direct numeric-gold path (not a string gold): 26.3 亿元
        # later in value must PASS.
        proc, _path, report = self.score(
            [self.value_case("N-35", "projects:fake-plant-g",
                             26.3, unit="亿元")])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.verdict_of(report, "N-35")["verdict"],
                         "PASS")

    # ----------------------------------------------------------- unknown

    def test_unknown_marked_passes(self):
        case = base_case("N-07", check={
            "type": "unknown_status", "ref": "projects:fake-plant-u",
            "field": "capacity", "expected": None, "unit": "",
            "tolerance": 0}, expected_kind="unknown")
        proc, _path, report = self.score([case])
        self.assertEqual(self.verdict_of(report, "N-07")["verdict"], "PASS")

    def test_unknown_with_definite_value_fails(self):
        case = base_case("N-08", check={
            "type": "unknown_status", "ref": "projects:fake-plant-a",
            "field": "capacity", "expected": None, "unit": "",
            "tolerance": 0}, expected_kind="unknown")
        proc, _path, report = self.score([case])
        entry = self.verdict_of(report, "N-08")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "unknown_not_marked")

    # ---------------------------------------------------------- conflict

    def test_conflict_both_sides_passes(self):
        # fake-plant-b has a dataset-level revision (old 50MW / new 80MW).
        case = base_case("N-09", check={
            "type": "conflict_recorded", "ref": "projects:fake-plant-b",
            "field": "capacity", "expected": None, "unit": "",
            "tolerance": 0}, expected_kind="conflict")
        proc, _path, report = self.score([case])
        self.assertEqual(self.verdict_of(report, "N-09")["verdict"], "PASS")

    def test_conflict_one_side_fails(self):
        case = base_case("N-10", check={
            "type": "conflict_recorded", "ref": "projects:fake-plant-a",
            "field": "capacity", "expected": None, "unit": "",
            "tolerance": 0}, expected_kind="conflict")
        proc, _path, report = self.score([case])
        entry = self.verdict_of(report, "N-10")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "conflict_not_recorded")

    # ----------------------------------------------------------- INVALID

    def test_future_leak_is_invalid_not_failed(self):
        case = base_case("N-11", evidence={"published_at": "2026-11-27"})
        proc, _path, report = self.score(
            [case, base_case("N-11b")])
        entry = self.verdict_of(report, "N-11")
        self.assertEqual(entry["verdict"], "INVALID")
        self.assertEqual(entry["reason"], "future_leak")
        # INVALID is excluded from the denominator: only N-11b counts.
        self.assertEqual(report["total"], 1)
        self.assertEqual(report["passed"], 1)
        self.assertEqual(report["ewpr"], 100.0)
        self.assertEqual(report["invalid"],
                         [{"case_id": "N-11", "reason": "future_leak"}])

    def test_as_of_mismatch_is_invalid(self):
        case = base_case("N-12", as_of="2026-11-25")
        proc, _path, report = self.score([case])
        entry = self.verdict_of(report, "N-12")
        self.assertEqual(entry["verdict"], "INVALID")
        self.assertEqual(entry["reason"], "as_of_mismatch")
        self.assertEqual(report["total"], 0)

    def test_missing_evidence_is_invalid(self):
        case = base_case("N-13")
        del case["evidence"]["source_url"]
        proc, _path, report = self.score([case])
        entry = self.verdict_of(report, "N-13")
        self.assertEqual(entry["verdict"], "INVALID")
        self.assertEqual(entry["reason"], "missing_evidence")

    def test_unconfirmed_evidence_cannot_support_value(self):
        case = base_case("N-14", evidence={"verification": "unconfirmed"})
        proc, _path, report = self.score([case])
        entry = self.verdict_of(report, "N-14")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "evidence_unsupported")

    # ------------------------------------------------------ time / hash

    def test_time_change_future_entry_fails(self):
        case = base_case("N-15", check={
            "type": "time_change", "ref": "projects:fake-plant-future",
            "field": "capacity", "expected": 50, "unit": "MW",
            "tolerance": 0})
        proc, _path, report = self.score([case])
        entry = self.verdict_of(report, "N-15")
        self.assertEqual(entry["verdict"], "FAIL")
        self.assertEqual(entry["reason"], "time_mismatch")

    def test_hash_mismatch_refuses_to_score(self):
        snapshot = os.path.join(self.tmp, "snapshots", "capacity.json")
        with open(snapshot, "a", encoding="utf-8") as handle:
            handle.write(" ")  # change one byte after the manifest was made
        proc, _path, report = self.run_eval()
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(proc.returncode, 3)
        self.assertIn("snapshots/capacity.json", proc.stderr)
        self.assertIn("hash mismatch", proc.stderr)
        self.assertIsNone(report)

    def test_missing_snapshot_file_refuses_to_score(self):
        os.remove(os.path.join(self.tmp, "snapshots", "arena.json"))
        proc, _path, report = self.run_eval()
        self.assertEqual(proc.returncode, 3)
        self.assertIn("snapshots/arena.json", proc.stderr)
        self.assertIsNone(report)

    # ------------------------------------------------------- determinism

    def test_same_input_twice_is_byte_identical(self):
        _p1, path1, report1 = self.run_eval(out_name="run1.json")
        _p2, path2, report2 = self.run_eval(out_name="run2.json")
        with open(path1, "rb") as handle:
            bytes1 = handle.read()
        with open(path2, "rb") as handle:
            bytes2 = handle.read()
        self.assertEqual(bytes1, bytes2)
        self.assertEqual(report1["run_id"], report2["run_id"])
        self.assertNotIn("2026-", json.dumps(report1["cases"]))
        self.assertNotIn("started_at", json.dumps(report1))
        self.assertNotIn("finished_at", json.dumps(report1))

    def test_run_wrapper_writes_named_report(self):
        env = dict(os.environ, EWPR_ROOT=self.tmp)
        proc = subprocess.run([RUN_WRAPPER], capture_output=True, text=True,
                              env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        reports = os.path.join(self.tmp, "evals", "world-model", "reports")
        files = sorted(os.listdir(reports))
        self.assertEqual(len(files), 1)
        self.assertTrue(files[0].startswith("baseline-dev-"))
        self.assertTrue(files[0].endswith(".json"))
        with open(os.path.join(reports, files[0]), "rb") as handle:
            first_bytes = handle.read()
        self.assertIn("EWPR: 100.00%", proc.stdout)
        proc2 = subprocess.run([RUN_WRAPPER], capture_output=True, text=True,
                               env=env)
        self.assertEqual(proc2.returncode, 0, proc2.stderr)
        self.assertEqual(sorted(os.listdir(reports)), files)
        with open(os.path.join(reports, files[0]), "rb") as handle:
            second_bytes = handle.read()
        self.assertEqual(first_bytes, second_bytes)


if __name__ == "__main__":
    unittest.main(verbosity=2)

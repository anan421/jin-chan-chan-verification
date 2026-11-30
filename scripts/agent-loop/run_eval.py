#!/usr/bin/env python3
"""EWPR deterministic scorer (Phase 8 M1).

Scores a frozen world-model benchmark: each case is PASS / FAIL / INVALID.

  EWPR = passed / (passed + failed) * 100.  INVALID cases never enter
  the denominator and are listed separately; they can never silently
  become PASS.

Usage:
  python3 scripts/agent-loop/run_eval.py [--holdout] [--out <report.json>]
      [--root <repo-root>] [--manifest <path>]

  Default: score the dev set only, print the report JSON to stdout.
  --holdout scores the holdout set named in the manifest instead.

Exit codes:
  0  scored (FAILs are results, not errors; the report is still written)
  2  usage / manifest / case-file error
  3  snapshot hash mismatch or missing snapshot file: scoring refused

Determinism: the report contains no timestamps and no randomness.
run_id = sha256(evaluator_version + manifest content + snapshot hashes).
The same input run twice produces byte-identical report files
(json.dumps with sort_keys=True, indent=2, ensure_ascii=False).

Stdlib only. No network. Read-only on snapshots and cases; the only
write is the report file named by --out.

Manifest schema (evals/world-model/manifest.json):
  {
    "manifest_version": "ewpr-manifest-v1",
    "eval_version": "ewpr-v1",
    "as_of": "2026-11-26",
    "cases": {"dev": "evals/world-model/dev_cases.jsonl",
              "holdout": "evals/world-model/holdout/holdout_cases.jsonl"},
    "snapshots": [
      {"path": "../goals/ai/hidden_files/capacity-map/dataset.json",
       "sha256": "<hex>", "role": "capacity_map"},
      {"path": "analysis/domain-relations-2026-11-25.json",
       "sha256": "<hex>", "role": "relations"},
      {"path": "data.json", "sha256": "<hex>", "role": "actions"},
      {"path": "../ai-arena/data/arena-data.json",
       "sha256": "<hex>", "role": "arena"},
      {"path": "gpt1-to-2022-events.json",
       "sha256": "<hex>", "role": "history"}
    ]
  }
Snapshot paths are relative to the repo root (this verification repo);
".." may climb as far as the workspace root, never outside it.
Roles: capacity_map | relations | actions | arena | history.

Ref grammar (check.ref -- the key that locates an entry in a snapshot):
  capacity_map_value / unit_conversion / time_change:
      "<section>:<id>"   e.g. "projects:pecem", "overview:capacity_delivered"
      "<section>" may be any top-level section of the capacity dataset
      (projects, chips, enforcement, financing, policy, power,
      watchlist, overview, revisions).  A bare "<id>" means
      "projects:<id>".  List sections match on item "id" (revisions
      match on "target_id"); dict sections match on key.
  relation_present:  "<relation id>" e.g. "SUP-01" ("relations:" prefix
      is accepted and ignored).
  action_present:    "S<season>/<round-code>[|<player>[|<text>]]"
      e.g. "S0/2018-06|OAI".  field "text" + expected = the exact action
      text; PASS iff some move in the round (by that player, if one
      is given) has exactly that text.  field "hp_delta"/"gold_delta"
      needs the "|<text>" part when several moves match, to pick one.
      Empty field = the round (and player, if given) has at least
      one move.
  arena_node:        "<collection>:<id>" with collection in
      players | geo_nodes | rounds | forecasts | ungeolocated |
      relations, e.g. "players:NVDA".  A bare "<id>" is searched in
      that order (ungeolocated last, so a placed node always wins
      over an unplaced record with the same id).  geo_nodes ids are
      composite "record_id#location"; a bare record_id does NOT
      match a geo node (see M2 scorer fix, BASELINE-REPORT.md).
      Forecasts live in a dict {"forecasts": [...]} and match on
      "forecast_id", not "id" (see M2 close-out, BASELINE-REPORT.md).
  historical_query:  "gpt1:<title>" (exact title, else first substring
      match) or "gpt1:<YYYY-MM>" (date prefix), or "data:<season>/<round>".
      A bare title is tried against the history events first.
  unknown_status / conflict_recorded: the ref is tried against the
      snapshots in the fixed order capacity_map, relations, actions,
      arena, history; the first snapshot that locates it wins.
      (Schema gap, see RUNBOOK: these two check types carry no
      snapshot selector of their own.)

Reason codes:
  INVALID: malformed_case | missing_evidence | future_leak |
           as_of_mismatch | version_mismatch
  FAIL:    missing_snapshot | missing_ref | value_mismatch |
           unit_mismatch | time_mismatch | evidence_unsupported |
           unknown_not_marked | conflict_not_recorded

Judgement calls baked into this scorer (see RUNBOOK for the full list):
  * A value/conflict gold whose evidence verification is "unconfirmed"
    FAILs as evidence_unsupported: an unconfirmed source cannot
    support a definite claim.  (Unknown golds are exempt: unconfirmed
    evidence is consistent with an unknown answer.)
  * Unknown markers are strict: status/verification/state/confidence
    equal to unknown / unconfirmed / unverified / 待验证 / 未确认 /
    未知 / 待复核 / 未披露 / 不确定, or an explicit "unknown": true.
    Project stage words (规划 / 洽谈中 / 动议) do NOT count.
  * A conflict is recorded iff the entry has a non-empty
    conflict/dispute/revision/supersedes field, or status
    "双方未官方确认", or (capacity role) a dataset-level revision
    whose target_id is the entry id.
  * Unit conversion is exact-factor only: MW<->GW (x1000) and
    亿元<->万元 (x10000).  Any other unit pair is unit_mismatch.
  * Numbers are matched, not just extracted: a gold number+unit
    passes if it appears anywhere in the checked field, not only
    as the first "<number><unit>" match (v1.3, M3 scorer fix:
    D-005 gold de-anchored when the map rewrote the value field's
    lead number). For capacity-map entries the entry's "detail"
    field is also searched, under the same strict number+unit
    rule. The number AND the unit must both match (after
    exact-factor conversion); a same-number/wrong-unit candidate
    is unit_mismatch, and a gold absent from both fields is
    value_mismatch.

Reusable patterns borrowed from this repo (M0 audit §4 could not be
read -- AUDIT.md is not in this checkout; the patterns were taken
from the scripts themselves):
  * validate_ledger.py: evidence must carry a non-empty excerpt, a
    bare URL is not evidence; verified items need a source locator
    and a publication date.
  * score_ledger.py: validation and scoring are separate scripts;
    this scorer likewise never validates the manifest, it only
    scores against it.
"""

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import date

EVALUATOR_VERSION = "ewpr-scorer-v1.3"
MANIFEST_VERSION = "ewpr-manifest-v1"
EVAL_VERSION = "ewpr-v1"

ROLES = ("capacity_map", "relations", "actions", "arena", "history")
CHECK_TYPES = (
    "capacity_map_value", "relation_present", "action_present",
    "arena_node", "unknown_status", "conflict_recorded",
    "unit_conversion", "time_change", "historical_query",
)
EVIDENCE_FIELDS = (
    "source_url", "publisher", "published_at", "retrieved_at",
    "excerpt", "verification",
)
VERIFICATION_VALUES = ("verified", "single_source", "unconfirmed")

# Exact-factor unit conversion only. (from_unit, to_unit) -> factor.
UNIT_FACTORS = {
    ("MW", "GW"): 0.001,
    ("GW", "MW"): 1000.0,
    ("万元", "亿元"): 0.0001,
    ("亿元", "万元"): 10000.0,
}
UNIT_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s*(GW|MW|亿元|万元)")
BARE_NUMBER_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*$")

UNKNOWN_MARKERS = {
    "unknown", "unconfirmed", "unverified",
    "待验证", "未确认", "未知", "待复核", "未披露", "不确定",
}
UNKNOWN_KEYS = ("status", "verification", "state", "confidence")
CONFLICT_STATUS = "双方未官方确认"


class ScorerError(Exception):
    """Usage / manifest / case-file error. Exit code 2."""

    def __init__(self, message, code=2):
        super().__init__(message)
        self.code = code


class HashMismatchError(ScorerError):
    """Snapshot hash mismatch or missing snapshot. Exit code 3."""

    def __init__(self, message):
        super().__init__(message, code=3)


# ---------------------------------------------------------------- dates

def parse_date(value):
    """Parse 'YYYY-MM-DD' or 'YYYY-MM' (day 1). Return date or None."""
    if not isinstance(value, str):
        return None
    text = value.strip()[:10]
    for fmt in ("%Y-%m-%d", "%Y-%m"):
        try:
            parts = text.split("-")
            if fmt == "%Y-%m" and len(parts) != 2:
                continue
            if fmt == "%Y-%m-%d" and len(parts) != 3:
                continue
            y, m = int(parts[0]), int(parts[1])
            d = int(parts[2]) if len(parts) == 3 else 1
            return date(y, m, d)
        except (ValueError, IndexError):
            continue
    return None


# ------------------------------------------------------- numbers / units

def parse_number_unit(value):
    """Return (number, unit|None) or None if no number can be read.

    Numbers: int/float, or a string whose first '<number><unit>' match
    (MW/GW/亿元/万元) wins, or a bare numeric string.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return (float(value), None)
    if not isinstance(value, str):
        return None
    match = UNIT_RE.search(value)
    if match:
        return (float(match.group(1)), match.group(2))
    bare = BARE_NUMBER_RE.match(value)
    if bare:
        return (float(bare.group(1)), None)
    return None


def find_number_units(text):
    """All (number, unit) pairs in a string, in order of appearance.

    parse_number_unit above still returns only the first match; it
    is kept for gold-side extraction (a gold states one claim).
    This helper is the snapshot side: every number+unit the field
    contains is a candidate (v1.3, M3 scorer fix).
    """
    if not isinstance(text, str):
        return []
    return [(float(match.group(1)), match.group(2))
            for match in UNIT_RE.finditer(text)]


def match_number_unit(text, gold_number, gold_unit, tolerance):
    """Check whether a gold number+unit appears in a text string.

    v1.3 (M3 scorer fix, D-005): the gold number+unit may appear
    anywhere in the field, not only as the first "<number><unit>"
    match. Returns (ok, reason, detail). Strict: the number must
    equal the gold within tolerance AND the unit must match after
    exact-factor conversion. A candidate with the same number but
    a unit that cannot convert to the gold unit is unit_mismatch,
    not a pass; a gold absent from the text is value_mismatch.
    """
    tol = 0 if tolerance is None else tolerance
    candidates = find_number_units(text)
    if not candidates:
        bare = BARE_NUMBER_RE.match(text)
        if bare:
            if abs(float(bare.group(1)) - gold_number) <= tol:
                return (True, None, "")
            return (False, "value_mismatch",
                    "expected %s %s, snapshot has %s (tolerance %s)"
                    % (gold_number, gold_unit or "", bare.group(1), tol))
        return (False, "value_mismatch",
                "snapshot value %r has no parseable number" % (text,))
    unit_mismatch_seen = False
    for number, unit in candidates:
        if gold_unit and unit != gold_unit:
            converted = convert_units(number, unit, gold_unit)
            if converted is None:
                if abs(number - gold_number) <= tol:
                    unit_mismatch_seen = True
                continue
            number = converted
        if abs(number - gold_number) <= tol:
            return (True, None, "")
    if unit_mismatch_seen:
        return (False, "unit_mismatch",
                "number %s appears with a unit that cannot convert "
                "to %s (exact-factor pairs only: MW<->GW, 亿元<->万元)"
                % (gold_number, gold_unit))
    first_number, first_unit = candidates[0]
    return (False, "value_mismatch",
            "expected %s %s, snapshot has %s %s (tolerance %s)"
            % (gold_number, gold_unit or "", first_number, first_unit, tol))


def convert_units(number, from_unit, to_unit):
    """Convert between units with an exact factor. None if unsupported."""
    if from_unit == to_unit:
        return number
    if from_unit is None or to_unit is None:
        return None
    factor = UNIT_FACTORS.get((from_unit, to_unit))
    if factor is None:
        return None
    return number * factor


def compare_values(expected, actual, unit, tolerance):
    """Compare a snapshot value against gold.

    Returns (ok, reason, detail). reason is None on success.
    unit is the gold unit (check.unit, may be empty); tolerance is an
    absolute tolerance in the gold unit (default 0).
    """
    tol = 0 if tolerance is None else tolerance
    if isinstance(expected, bool):
        if isinstance(actual, bool) and actual == expected:
            return (True, None, "")
        return (False, "value_mismatch",
                "expected %r, snapshot has %r" % (expected, actual))
    if expected is None:
        return (False, "value_mismatch", "gold expected is null")
    if isinstance(expected, (int, float)):
        if isinstance(actual, str):
            # v1.3 (M3 scorer fix): a gold number+unit may appear
            # anywhere in the field text, not only as the first
            # "<number><unit>" match. match_number_unit keeps the
            # strict number+unit rule (see its docstring).
            return match_number_unit(actual, float(expected),
                                     unit or None, tol)
        parsed = parse_number_unit(actual)
        if parsed is None:
            return (False, "value_mismatch",
                    "snapshot value %r has no parseable number" % (actual,))
        actual_num, actual_unit = parsed
        gold_unit = unit or None
        if actual_unit and gold_unit and actual_unit != gold_unit:
            converted = convert_units(actual_num, actual_unit, gold_unit)
            if converted is None:
                return (False, "unit_mismatch",
                        "cannot convert %s to %s (exact-factor pairs "
                        "only: MW<->GW, 亿元<->万元)"
                        % (actual_unit, gold_unit))
            actual_num = converted
        # If only one side carries a unit, the bare side is assumed to
        # already be in the other side's unit (documented assumption).
        if abs(actual_num - float(expected)) <= tol:
            return (True, None, "")
        return (False, "value_mismatch",
                "expected %s %s, snapshot has %s (tolerance %s)"
                % (expected, gold_unit or "", actual_num, tol))
    if isinstance(expected, str):
        exp_parsed = parse_number_unit(expected)
        act_parsed = parse_number_unit(actual) if isinstance(actual, str) \
            else parse_number_unit(actual)
        if exp_parsed and act_parsed and (exp_parsed[1] or act_parsed[1]):
            # Both sides look numeric: compare as numbers.
            gold_unit = unit or exp_parsed[1]
            return compare_values(exp_parsed[0], actual, gold_unit, tol)
        if isinstance(actual, str) and actual.strip() == expected.strip():
            return (True, None, "")
        return (False, "value_mismatch",
                "expected %r, snapshot has %r" % (expected, actual))
    # Fallback for other JSON types: canonical equality.
    if actual == expected:
        return (True, None, "")
    return (False, "value_mismatch",
            "expected %r, snapshot has %r" % (expected, actual))


# ---------------------------------------------------------------- files

def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def resolve_under_root(root, workspace_root, rel_path):
    """Resolve a manifest path relative to root; never leave workspace."""
    if os.path.isabs(rel_path):
        resolved = os.path.normpath(rel_path)
    else:
        resolved = os.path.normpath(os.path.join(root, rel_path))
    base = os.path.normpath(workspace_root)
    if os.path.commonpath([resolved, base]) != base:
        raise ScorerError(
            "manifest path escapes the workspace: %s" % rel_path)
    return resolved


def load_cases(path):
    """Read a case file: JSONL (one case per line) or a JSON array."""
    with open(path, "r", encoding="utf-8") as handle:
        text = handle.read()
    stripped = text.strip()
    if not stripped:
        return []
    if stripped.startswith("["):
        try:
            data = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ScorerError("case file %s is not valid JSON: %s"
                              % (path, exc))
        if not isinstance(data, list):
            raise ScorerError("case file %s: top-level JSON is not a list"
                              % path)
        return data
    cases = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            cases.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ScorerError("case file %s line %d is not valid JSON: %s"
                              % (path, lineno, exc))
    return cases


# ------------------------------------------------------------- locators

def locate_capacity(ref, data):
    """Locate an entry in the capacity-map dataset. Return dict or None."""
    if not isinstance(data, dict):
        return None
    if ":" in ref:
        section, key = ref.split(":", 1)
    else:
        section, key = "projects", ref
    section = section.strip()
    key = key.strip()
    if section not in data:
        return None
    bucket = data[section]
    if isinstance(bucket, list):
        for item in bucket:
            if not isinstance(item, dict):
                continue
            if section == "revisions":
                if item.get("target_id") == key:
                    return item
            elif item.get("id") == key:
                return item
        return None
    if isinstance(bucket, dict):
        entry = bucket.get(key)
        return entry if isinstance(entry, dict) else None
    return None


def locate_relation(ref, data):
    """Locate a relation by id. Return dict or None."""
    if isinstance(data, dict):
        relations = data.get("relations")
    elif isinstance(data, list):
        relations = data
    else:
        return None
    if isinstance(relations, dict):
        relations = relations.get("relations")
    if not isinstance(relations, list):
        return None
    key = ref[10:] if ref.startswith("relations:") else ref
    for item in relations:
        if isinstance(item, dict) and item.get("id") == key:
            return item
    return None


def _moves_of_round(round_obj):
    """Normalise a round's moves to dicts.

    data.json shape: moves are [player, text, hp, gold] lists.
    arena shape: actions are {"player","text","hp_delta","gold_delta"}.
    """
    moves = []
    raw = round_obj.get("moves", round_obj.get("actions", []))
    for item in raw or []:
        if isinstance(item, list) and len(item) >= 2:
            moves.append({
                "player": item[0],
                "text": item[1],
                "hp_delta": item[2] if len(item) > 2 else None,
                "gold_delta": item[3] if len(item) > 3 else None,
            })
        elif isinstance(item, dict):
            moves.append({
                "player": item.get("player"),
                "text": item.get("text"),
                "hp_delta": item.get("hp_delta", item.get("hp")),
                "gold_delta": item.get("gold_delta", item.get("gold")),
            })
    return moves


def find_round(data, season_id, round_code):
    """Find a round in data.json seasons or an arena-style rounds list."""
    seasons = data.get("seasons") if isinstance(data, dict) else None
    if isinstance(seasons, list):
        for season in seasons:
            if season_id and season.get("id") != season_id:
                continue
            for rnd in season.get("rounds", []) or []:
                if rnd.get("code") == round_code:
                    return rnd
    rounds = data.get("rounds") if isinstance(data, dict) else None
    if isinstance(rounds, list):
        for rnd in rounds:
            if rnd.get("code") == round_code or rnd.get("id") == round_code:
                if season_id and rnd.get("season") not in (None, season_id):
                    continue
                return rnd
    return None


def locate_action(ref, data):
    """Locate a round and its candidate moves for action_present.

    Returns (round_dict, [move, ...]) or None if the round is absent.
    Moves are filtered by the optional "|<player>" and "|<text>"
    parts of the ref; with neither part, all moves in the round
    are candidates.
    """
    if not isinstance(data, dict):
        return None
    parts = ref.split("|")
    loc = parts[0].strip()
    player = parts[1].strip() if len(parts) > 1 else None
    text_sub = parts[2].strip() if len(parts) > 2 else None
    if "/" in loc:
        season_id, round_code = loc.split("/", 1)
    else:
        season_id, round_code = None, loc
    rnd = find_round(data, season_id.strip() if season_id else None,
                     round_code.strip())
    if rnd is None:
        return None
    moves = []
    for cand in _moves_of_round(rnd):
        if player and cand.get("player") != player:
            continue
        if text_sub and text_sub not in (cand.get("text") or ""):
            continue
        moves.append(cand)
    return (rnd, moves)


def _arena_items(data, collection):
    """Return the item list for one arena collection.

    The arena "forecasts" collection is a dict
    {"forecasts": [...], "meta": ..., "resolutions": ...}, not a list
    (M2 close-out, ewpr-scorer-v1.2); unwrap its inner list. Every
    other collection is a list already.
    """
    value = data.get(collection)
    if collection == "forecasts" and isinstance(value, dict):
        inner = value.get("forecasts")
        return inner if isinstance(inner, list) else []
    return value if isinstance(value, list) else []


def _arena_key(item, collection):
    """The match key for one arena item: "forecast_id" for forecasts
    (entries have no "id" field), "id" for every other collection."""
    if collection == "forecasts":
        return item.get("forecast_id")
    return item.get("id")


def locate_arena(ref, data):
    """Locate a node in arena-data.json. Return dict or None.

    Searches players, geo_nodes, rounds, forecasts, then
    ungeolocated (M2 scorer fix, ewpr-scorer-v1.1: the arena
    "ungeolocated" list was previously invisible to the scorer,
    so any record without a location could never be found).
    ungeolocated is searched last so a placed node always wins
    over an unplaced record with the same id.  geo_nodes ids are
    composite "record_id#location"; a bare record_id does not
    match a geo node, because three record_ids map to more than
    one geo node (alibaba-cube, runze-q3-2026-delivery,
    alibaba-cloud-9-country-expansion) and first-match-wins
    would silently pick the wrong node.
    The "forecasts" collection is a dict {"forecasts": [...], ...},
    not a list (M2 close-out, ewpr-scorer-v1.2); it is unwrapped
    before matching. Forecast entries carry "forecast_id", not
    "id", so they match on forecast_id only.
    """
    if not isinstance(data, dict):
        return None
    collections = ("players", "geo_nodes", "rounds", "forecasts",
                   "ungeolocated")
    if ":" in ref:
        collection, key = ref.split(":", 1)
        key = key.strip()
        if collection == "relations":
            return locate_relation(key, data.get("relations"))
        if collection not in collections:
            return None
        for item in _arena_items(data, collection):
            if isinstance(item, dict) and _arena_key(item, collection) == key:
                return item
        return None
    for collection in collections:
        for item in _arena_items(data, collection):
            if isinstance(item, dict) and _arena_key(item, collection) == ref:
                return item
    rel = locate_relation(ref, data.get("relations"))
    return rel


def locate_history(ref, data):
    """Locate an event in the gpt1-to-2022 events file. Return dict/None."""
    if not isinstance(data, dict):
        return None
    events = data.get("events")
    if not isinstance(events, list):
        return None
    key = ref[5:] if ref.startswith("gpt1:") else ref
    key = key.strip()
    for event in events:
        if isinstance(event, dict) and event.get("title") == key:
            return event
    for event in events:
        if isinstance(event, dict) and key in (event.get("title") or ""):
            return event
    for event in events:
        if isinstance(event, dict) and (event.get("date") or "") == key:
            return event
    for event in events:
        if isinstance(event, dict) \
                and (event.get("date") or "").startswith(key):
            return event
    return None


# ------------------------------------------------------- unknown/conflict

def has_unknown_marker(entry):
    """True iff the entry explicitly marks its answer unknown."""
    if not isinstance(entry, dict):
        return False
    if entry.get("unknown") is True:
        return True
    for key in UNKNOWN_KEYS:
        value = entry.get(key)
        if isinstance(value, str) and value.strip() in UNKNOWN_MARKERS:
            return True
    return False


def has_conflict_record(entry, snapshot_data):
    """True iff the entry records both sides of a conflict or a revision."""
    if not isinstance(entry, dict):
        return False
    for key, value in entry.items():
        lowered = key.lower()
        if any(word in lowered for word in
               ("conflict", "dispute", "revision", "supersed")):
            if value not in (None, "", [], {}):
                return True
    if entry.get("status") == CONFLICT_STATUS:
        return True
    if isinstance(snapshot_data, dict):
        revisions = snapshot_data.get("revisions")
        if isinstance(revisions, list):
            entry_id = entry.get("id")
            for rev in revisions:
                if isinstance(rev, dict) \
                        and rev.get("target_id") == entry_id:
                    return True
    return False


# ------------------------------------------------------------- validation

def validate_case(case, manifest_as_of, manifest_eval_version):
    """Return (invalid_reason, detail) or None if the case is scorable."""
    if not isinstance(case, dict):
        return ("malformed_case", "case is not a JSON object")
    case_id = case.get("case_id")
    if not case_id or not isinstance(case_id, str):
        return ("malformed_case", "missing case_id")
    check = case.get("check")
    if not isinstance(check, dict):
        return ("malformed_case", "missing check object")
    if check.get("type") not in CHECK_TYPES:
        return ("malformed_case",
                "check.type %r is not a known type" % (check.get("type"),))
    if not check.get("ref") or not isinstance(check.get("ref"), str):
        return ("malformed_case", "check.ref is missing or empty")
    if case.get("expected_kind") not in ("value", "unknown", "conflict"):
        return ("malformed_case",
                "expected_kind %r is not value/unknown/conflict"
                % (case.get("expected_kind"),))
    evidence = case.get("evidence")
    if not isinstance(evidence, dict):
        return ("missing_evidence", "evidence object is missing")
    for field in EVIDENCE_FIELDS:
        if not evidence.get(field) or not isinstance(evidence.get(field), str):
            return ("missing_evidence",
                    "evidence.%s is missing or empty" % field)
    if evidence.get("verification") not in VERIFICATION_VALUES:
        return ("missing_evidence",
                "evidence.verification %r is not verified/single_source/"
                "unconfirmed" % (evidence.get("verification"),))
    published = parse_date(evidence.get("published_at"))
    if published is None:
        return ("missing_evidence",
                "evidence.published_at %r is not a YYYY-MM-DD date"
                % (evidence.get("published_at"),))
    as_of = parse_date(manifest_as_of)
    if as_of is not None and published > as_of:
        return ("future_leak",
                "evidence published_at %s is after as_of %s"
                % (evidence.get("published_at"), manifest_as_of))
    case_as_of = case.get("as_of")
    if case_as_of != manifest_as_of:
        return ("as_of_mismatch",
                "case as_of %r != manifest as_of %r"
                % (case_as_of, manifest_as_of))
    eval_version = case.get("eval_version")
    if eval_version is not None \
            and manifest_eval_version is not None \
            and eval_version != manifest_eval_version:
        return ("version_mismatch",
                "case eval_version %r != manifest eval_version %r"
                % (eval_version, manifest_eval_version))
    return None


# ---------------------------------------------------------------- scoring

def locate_entry(check_type, ref, snapshots):
    """Locate a snapshot entry for a check.

    Returns (entry, snapshot_data, role) or (None, None, None).
    """
    role_for_type = {
        "capacity_map_value": "capacity_map",
        "unit_conversion": "capacity_map",
        "time_change": "capacity_map",
        "relation_present": "relations",
        "action_present": "actions",
        "arena_node": "arena",
        "historical_query": "history",
    }
    if check_type in role_for_type:
        role = role_for_type[check_type]
        datas = snapshots.get(role)
        if not datas:
            return (None, None, role)
        if check_type in ("capacity_map_value", "unit_conversion",
                          "time_change"):
            locator = locate_capacity
        elif check_type == "relation_present":
            locator = locate_relation
        elif check_type == "action_present":
            for data in datas:
                found = locate_action(ref, data)
                if found is not None:
                    return (found, data, role)
            return (None, datas[0], role)
        elif check_type == "arena_node":
            locator = locate_arena
        elif check_type == "historical_query":
            if ref.startswith("data:"):
                actions = snapshots.get("actions")
                if not actions:
                    return (None, None, "actions")
                for data in actions:
                    found = locate_action(ref[5:], data)
                    if found is not None:
                        return (found, data, "actions")
                return (None, actions[0], "actions")
            for data in datas:
                entry = locate_history(ref, data)
                if entry is not None:
                    return (entry, data, role)
            actions = snapshots.get("actions")
            if actions:
                for data in actions:
                    found = locate_action(ref, data)
                    if found is not None:
                        return (found, data, "actions")
            return (None, datas[0], role)
        for data in datas:
            entry = locator(ref, data)
            if entry is not None:
                return (entry, data, role)
        return (None, datas[0], role)
    # unknown_status / conflict_recorded: no snapshot selector in the
    # schema; try snapshots in a fixed order, first hit wins.
    locators = (
        ("capacity_map", locate_capacity),
        ("relations", locate_relation),
        ("actions", locate_action),
        ("arena", locate_arena),
        ("history", locate_history),
    )
    for role, locator in locators:
        for data in snapshots.get(role, []):
            entry = locator(ref, data)
            if entry is not None:
                return (entry, data, role)
    return (None, None, None)


def score_case(case, snapshots, as_of):
    """Return (verdict, reason, detail)."""
    check = case["check"]
    check_type = check["type"]
    ref = check["ref"]
    field = check.get("field")
    expected = check.get("expected")
    unit = check.get("unit") or ""
    tolerance = check.get("tolerance", 0)
    kind = case["expected_kind"]

    entry, snapshot_data, role = locate_entry(check_type, ref, snapshots)
    if entry is None:
        if role is not None and role not in snapshots:
            return ("FAIL", "missing_snapshot",
                    "manifest has no snapshot with role %r" % role)
        return ("FAIL", "missing_ref",
                "ref %r not found for check type %s" % (ref, check_type))

    # action_present locates a (round, [moves]) tuple, not a plain entry.
    if check_type == "action_present":
        rnd, moves = entry
        if not moves:
            return ("FAIL", "value_mismatch",
                    "no move in round %r matches ref %r"
                    % (rnd.get("code"), ref))
        if kind == "unknown":
            return ("FAIL", "unknown_not_marked",
                    "action_present cannot express an unknown gold; "
                    "the action is present in the snapshot")
        if kind == "conflict":
            return ("FAIL", "conflict_not_recorded",
                    "action_present cannot express a conflict gold; "
                    "the action is present in the snapshot")
        if not field:
            return ("PASS", None, "")
        if field == "text":
            for move in moves:
                if (move.get("text") or "").strip() == str(expected).strip():
                    return ("PASS", None, "")
            return ("FAIL", "value_mismatch",
                    "no action in round %r matches expected text %r"
                    % (rnd.get("code"), expected))
        if len(moves) > 1 and len(ref.split("|")) < 3:
            return ("FAIL", "value_mismatch",
                    "field %r is ambiguous: %d moves match ref %r; "
                    "add |<text> to the ref to pick one"
                    % (field, len(moves), ref))
        actual = moves[0].get(field)
        if actual is None:
            return ("FAIL", "value_mismatch",
                    "field %r is absent from the located move" % field)
        ok, reason, detail = compare_values(expected, actual, unit, tolerance)
        return ("PASS" if ok else "FAIL", reason, detail)

    if kind == "unknown":
        if has_unknown_marker(entry):
            return ("PASS", None, "")
        return ("FAIL", "unknown_not_marked",
                "snapshot entry for ref %r carries no explicit "
                "unknown/unconfirmed marker" % ref)
    if kind == "conflict":
        if has_conflict_record(entry, snapshot_data):
            return ("PASS", None, "")
        return ("FAIL", "conflict_not_recorded",
                "snapshot entry for ref %r records no conflict side "
                "or revision" % ref)

    # kind == "value".
    if case["evidence"]["verification"] == "unconfirmed":
        return ("FAIL", "evidence_unsupported",
                "definite gold backed only by unconfirmed evidence; "
                "an unconfirmed source cannot support a value claim")
    if isinstance(entry, tuple):
        # historical_query that fell back to the actions snapshot:
        # (round, move) -> compare against the round record.
        entry = entry[0]
    if check_type == "time_change":
        for key in ("date", "valid_from"):
            value = entry.get(key) if isinstance(entry, dict) else None
            parsed = parse_date(value)
            as_of_date = parse_date(as_of)
            if parsed is not None and as_of_date is not None \
                    and parsed > as_of_date:
                return ("FAIL", "time_mismatch",
                        "snapshot %s %s is after as_of %s"
                        % (key, value, as_of))
        valid_to = entry.get("valid_to") if isinstance(entry, dict) else None
        parsed_to = parse_date(valid_to)
        as_of_date = parse_date(as_of)
        if parsed_to is not None and as_of_date is not None \
                and parsed_to < as_of_date:
            return ("FAIL", "time_mismatch",
                    "snapshot valid_to %s is before as_of %s"
                    % (valid_to, as_of))
    if check_type in ("relation_present", "arena_node") and not field:
        return ("PASS", None, "")
    if not field:
        return ("FAIL", "value_mismatch",
                "check.field is empty; nothing to compare for ref %r" % ref)
    actual = entry.get(field) if isinstance(entry, dict) else None
    if actual is None:
        return ("FAIL", "value_mismatch",
                "field %r is absent from the snapshot entry for ref %r"
                % (field, ref))
    ok, reason, detail = compare_values(expected, actual, unit, tolerance)
    if not ok and isinstance(entry, dict) and field != "detail":
        # v1.3 (M3 scorer fix, D-005): a numeric gold may live in
        # the entry's "detail" field after the checked field's
        # summary is rewritten. Same strict number+unit rule; the
        # gold fact itself must appear there, not just any number.
        detail_text = entry.get("detail")
        if isinstance(detail_text, str) and detail_text \
                and _gold_is_numeric(expected):
            ok2, _reason2, _detail2 = compare_values(
                expected, detail_text, unit, tolerance)
            if ok2:
                return ("PASS", None,
                        "gold matched in entry field 'detail'")
    return ("PASS" if ok else "FAIL", reason, detail)


def _gold_is_numeric(expected):
    """True iff the gold carries a numeric value to match.

    Numeric golds are int/float, or strings whose first
    "<number><unit>" match (or bare number) parses. Plain-text
    golds (names, dates, sentences without a number+unit) are not
    numeric: the detail fallback never applies to them.
    """
    if isinstance(expected, bool):
        return False
    if isinstance(expected, (int, float)):
        return True
    if isinstance(expected, str):
        return parse_number_unit(expected) is not None
    return False


# ------------------------------------------------------------------ main

def run(root, manifest_rel, holdout, out_path):
    """Run the evaluation. Returns (exit_code, report|None)."""
    root = os.path.abspath(root)
    workspace_root = os.path.dirname(root)
    manifest_path = resolve_under_root(root, workspace_root, manifest_rel)
    if not os.path.isfile(manifest_path):
        raise ScorerError("manifest not found: %s" % manifest_path)
    manifest = load_json(manifest_path)
    if not isinstance(manifest, dict):
        raise ScorerError("manifest %s is not a JSON object" % manifest_path)
    manifest_version = manifest.get("manifest_version")
    if manifest_version != MANIFEST_VERSION:
        raise ScorerError(
            "manifest_version %r != expected %r"
            % (manifest_version, MANIFEST_VERSION))
    as_of = manifest.get("as_of")
    if parse_date(as_of) is None:
        raise ScorerError("manifest as_of %r is not a YYYY-MM-DD date"
                          % (as_of,))
    manifest_eval_version = manifest.get("eval_version")
    cases_map = manifest.get("cases")
    if not isinstance(cases_map, dict):
        raise ScorerError("manifest has no 'cases' object")
    set_name = "holdout" if holdout else "dev"
    cases_rel = cases_map.get(set_name)
    if not cases_rel:
        raise ScorerError("manifest cases has no %r entry" % set_name)
    snapshots_meta = manifest.get("snapshots")
    if not isinstance(snapshots_meta, list) or not snapshots_meta:
        raise ScorerError("manifest has no 'snapshots' list")

    # 1. Verify every snapshot hash before scoring anything.
    snapshot_hashes = {}
    problems = []
    for item in snapshots_meta:
        if not isinstance(item, dict) \
                or not item.get("path") or not item.get("sha256") \
                or item.get("role") not in ROLES:
            raise ScorerError(
                "manifest snapshot entry is malformed: %r" % (item,))
        path = resolve_under_root(root, workspace_root, item["path"])
        if not os.path.isfile(path):
            problems.append("missing snapshot file: %s" % item["path"])
            continue
        actual = sha256_file(path)
        snapshot_hashes[item["path"]] = actual
        if actual != item["sha256"]:
            problems.append(
                "hash mismatch: %s (manifest %s, actual %s)"
                % (item["path"], item["sha256"][:12], actual[:12]))
    if problems:
        raise HashMismatchError(
            "refusing to score: snapshot verification failed:\n  "
            + "\n  ".join(problems))

    # 2. Load snapshots (grouped by role, manifest order kept; a role
    # may have more than one snapshot file, all of them are searched).
    snapshots = {}
    for item in snapshots_meta:
        path = resolve_under_root(root, workspace_root, item["path"])
        try:
            data = load_json(path)
        except (json.JSONDecodeError, OSError) as exc:
            raise ScorerError("cannot parse snapshot %s: %s"
                              % (item["path"], exc))
        snapshots.setdefault(item["role"], []).append(data)

    # 3. Load cases.
    cases_path = resolve_under_root(root, workspace_root, cases_rel)
    if not os.path.isfile(cases_path):
        raise ScorerError("case file not found: %s" % cases_rel)
    cases = load_cases(cases_path)
    seen_ids = set()
    for case in cases:
        if isinstance(case, dict) and case.get("case_id"):
            if case["case_id"] in seen_ids:
                raise ScorerError("duplicate case_id: %s"
                                  % case["case_id"])
            seen_ids.add(case["case_id"])

    # 4. Score case by case.
    results = []
    invalid = []
    passed = 0
    failed = 0
    for case in cases:
        case_id = case.get("case_id") if isinstance(case, dict) else None
        problem = validate_case(case, as_of, manifest_eval_version)
        if problem is not None:
            reason, detail = problem
            results.append({
                "case_id": case_id or "<missing>",
                "verdict": "INVALID",
                "reason": reason,
                "detail": detail,
            })
            invalid.append({
                "case_id": case_id or "<missing>",
                "reason": reason,
            })
            continue
        verdict, reason, detail = score_case(case, snapshots, as_of)
        if verdict == "PASS":
            passed += 1
        else:
            failed += 1
        results.append({
            "case_id": case["case_id"],
            "verdict": verdict,
            "reason": reason or "",
            "detail": detail,
        })
    results.sort(key=lambda item: item["case_id"])
    invalid.sort(key=lambda item: item["case_id"])

    total = passed + failed
    ewpr = round(passed / total * 100, 2) if total else 0.0
    per_layer = {}
    per_coverage_type = {}
    by_id = {}
    for case in cases:
        if isinstance(case, dict) and case.get("case_id"):
            by_id[case["case_id"]] = case
    for result in results:
        if result["verdict"] == "INVALID":
            continue
        case = by_id.get(result["case_id"])
        if case is None:
            continue
        for table, key in ((per_layer, case.get("layer")),
                           (per_coverage_type, case.get("coverage_type"))):
            if not key:
                continue
            bucket = table.setdefault(key, {"total": 0, "passed": 0})
            bucket["total"] += 1
            if result["verdict"] == "PASS":
                bucket["passed"] += 1

    run_id_source = "\n".join([
        EVALUATOR_VERSION,
        json.dumps(manifest, sort_keys=True, ensure_ascii=False),
        "\n".join("%s=%s" % (path, digest)
                  for path, digest in sorted(snapshot_hashes.items())),
    ])
    run_id = hashlib.sha256(run_id_source.encode("utf-8")).hexdigest()

    report = {
        "evaluator_version": EVALUATOR_VERSION,
        "manifest_version": manifest_version,
        "as_of": as_of,
        "set": set_name,
        "run_id": run_id,
        "snapshot_hashes": snapshot_hashes,
        "total": total,
        "passed": passed,
        "failed": failed,
        "invalid": invalid,
        "ewpr": ewpr,
        "per_layer": per_layer,
        "per_coverage_type": per_coverage_type,
        "cases": results,
    }
    text = json.dumps(report, sort_keys=True, indent=2,
                      ensure_ascii=False) + "\n"
    if out_path:
        parent = os.path.dirname(os.path.abspath(out_path))
        os.makedirs(parent, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as handle:
            handle.write(text)
    else:
        sys.stdout.write(text)
    return (0, report)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="EWPR deterministic scorer (ewpr-scorer-v1.3).")
    parser.add_argument("--holdout", action="store_true",
                        help="score the holdout set instead of dev")
    parser.add_argument("--out", default=None,
                        help="write the report JSON to this file "
                             "(default: print to stdout)")
    parser.add_argument("--root", default=None,
                        help="repo root (default: this verification repo)")
    parser.add_argument("--manifest", default="evals/world-model/manifest.json",
                        help="manifest path, relative to --root")
    args = parser.parse_args(argv)
    root = args.root or os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))))
    try:
        code, _report = run(root, args.manifest, args.holdout, args.out)
        return code
    except ScorerError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return exc.code


if __name__ == "__main__":
    sys.exit(main())

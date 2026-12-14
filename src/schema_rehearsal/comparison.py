"""Compare settled scenario results without serializing application data."""

from collections import Counter


def _difference(before, after, columns_changed, order):
    """Describe an unequal pair without retaining any cell contents."""
    if columns_changed:
        return {"kind": "columns"}
    if order == "multiset":
        common = (before & after).total()
        return {
            "kind": "multiset",
            "before_only": before.total() - common,
            "after_only": after.total() - common,
        }
    for row, (left, right) in enumerate(zip(before, after), 1):
        if left == right:
            continue
        if len(before) == len(after) and Counter(before) == Counter(after):
            return {"kind": "order", "row": row}
        column = next(i for i, (a, b) in enumerate(zip(left, right)) if a != b)
        return {
            "kind": "cell",
            "row": row,
            "column": column + 1,
            "before_type": left[column][0],
            "after_type": right[column][0],
        }
    return {"kind": "length", "row": min(len(before), len(after)) + 1}


def _observation(obs, left, right, explain, capture):
    cols_a, a = left
    cols_b, b = right
    order = obs.get("order", "ordered")
    before, after = (a, b) if order == "ordered" else (Counter(a), Counter(b))
    if capture is not None and obs["name"] == capture["observation"]:
        capture["pair"] = (
            cols_a,
            tuple(before) if order == "ordered" else before,
            cols_b,
            tuple(after) if order == "ordered" else after,
        )
    result = {
        "name": obs["name"],
        "order": order,
        "equal": cols_a == cols_b and before == after,
        "before_rows": len(a),
        "after_rows": len(b),
        "before_columns": cols_a,
        "after_columns": cols_b,
    }
    if explain and not result["equal"]:
        result["difference"] = _difference(before, after, cols_a != cols_b, order)
    return result


def baseline_issue(case, baseline):
    """Report a failed expectation before comparing with the migrated copy."""
    steps, _, commit = baseline
    expected = [step.get("expect_error", "ok") for step in case["steps"]]
    transactional = case.get("transaction") == "commit"
    expected_commit = case.get("expect_commit_error", "ok")
    if steps == expected and (not transactional or commit == expected_commit):
        return None
    issue = {
        "scenario": case["name"],
        "diagnostic": "Baseline did not meet declared step outcomes.",
    }
    if transactional:
        issue.update(
            diagnostic="Baseline did not meet declared step or commit outcomes.",
            transaction="commit",
            commit={"before": commit, "expected": expected_commit},
            steps=[
                {"number": number, "actual": actual, "expected": wanted}
                for number, (actual, wanted) in enumerate(zip(steps, expected), 1)
            ],
        )
    return issue


def _outcome(before, after, **identity):
    return {**identity, "before": before, "after": after, "equal": before == after}


def compare_scenario(case, baseline, migrated, *, explain, indexes, capture):
    """Return only descriptive metadata. The minimizer keeps its exact pair privately."""
    left_steps, left_rows, left_commit = baseline
    right_steps, right_rows, right_commit = migrated
    if capture is not None and capture["scenario"] != case["name"]:
        capture = None
    steps = [
        _outcome(a, b, number=i)
        for i, (a, b) in enumerate(zip(left_steps, right_steps), 1)
    ]
    observations = [
        _observation(obs, a, b, explain, capture)
        for obs, a, b in zip(case["observations"], left_rows, right_rows)
    ]
    report = {"name": case["name"], "steps": steps, "observations": observations}
    outcomes = steps + observations
    if case.get("transaction") == "commit":
        report["transaction"] = "commit"
        report["commit"] = _outcome(left_commit, right_commit)
        outcomes.append(report["commit"])
    if indexes:
        # Each requested baseline index already passed on the left copy.
        report["fts5_checks"] = [
            _outcome("ok", state, table=name) for name, state in indexes.items()
        ]
        outcomes.extend(report["fts5_checks"])
    report["status"] = "matched" if all(x["equal"] for x in outcomes) else "changed"
    return report

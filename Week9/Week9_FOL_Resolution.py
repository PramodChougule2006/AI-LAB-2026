from copy import deepcopy
from itertools import product
import re


def is_var(term: str) -> bool:
    """Variables start with a lowercase letter (including standardized vars like v_x_4)."""
    return bool(term) and term[0].islower()


def is_opposite(lit1: tuple, lit2: tuple) -> bool:
    pred1, args1, neg1 = lit1
    pred2, args2, neg2 = lit2
    return pred1 == pred2 and len(args1) == len(args2) and neg1 != neg2


def substitute_term(term: str, subst: dict[str, str]) -> str:
    visited = set()
    while term in subst and subst[term] != term and term not in visited:
        visited.add(term)
        term = subst[term]
    return term


def substitute_clause(clause: frozenset, subst: dict[str, str]) -> frozenset:
    new_lits = set()
    for pred, args, neg in clause:
        new_args = tuple(substitute_term(a, subst) for a in args)
        new_lits.add((pred, new_args, neg))
    return frozenset(new_lits)


def unify_terms(t1: str, t2: str, subst: dict[str, str]) -> dict[str, str] | None:
    t1 = substitute_term(t1, subst)
    t2 = substitute_term(t2, subst)

    if t1 == t2:
        return subst
    if is_var(t1):
        new_subst = dict(subst)
        new_subst[t1] = t2
        return new_subst
    if is_var(t2):
        new_subst = dict(subst)
        new_subst[t2] = t1
        return new_subst
    return None


def unify_literals(lit1: tuple, lit2: tuple) -> dict[str, str] | None:
    if not is_opposite(lit1, lit2):
        return None
    _, args1, _ = lit1
    _, args2, _ = lit2
    subst: dict[str, str] = {}
    for a1, a2 in zip(args1, args2):
        subst = unify_terms(a1, a2, subst)
        if subst is None:
            return None
    return subst


def standardize_clause(clause: frozenset, step_id: int) -> frozenset:
    """Rename variables with a lowercase prefix so is_var() still treats them as variables."""
    var_map: dict[str, str] = {}
    for _, args, _ in clause:
        for arg in args:
            if is_var(arg) and arg not in var_map:
                var_map[arg] = f"v_{arg}_{step_id}"
    if not var_map:
        return clause
    return substitute_clause(clause, var_map)


def resolve_pair(c1: frozenset, c2: frozenset) -> list[tuple[frozenset, dict[str, str]]]:
    results = []
    for l1, l2 in product(c1, c2):
        subst = unify_literals(l1, l2)
        if subst is not None:
            rem1 = substitute_clause(frozenset(x for x in c1 if x != l1), subst)
            rem2 = substitute_clause(frozenset(x for x in c2 if x != l2), subst)
            resolvent = rem1 | rem2
            results.append((resolvent, subst))
    return results


def format_clause(clause: frozenset) -> str:
    if not clause:
        return "{ } (Empty Clause)"
    parts = []
    for pred, args, neg in sorted(clause, key=lambda x: (x[2], x[0], x[1])):
        prefix = "¬" if neg else ""
        parts.append(f"{prefix}{pred}({', '.join(args)})")
    return " ∨ ".join(parts)


def format_subst(subst: dict[str, str]) -> str:
    cleaned = []
    for k, v in subst.items():
        if k.startswith("v_") and "_" in k[2:]:
            orig_var = k.split("_")[1]
        else:
            orig_var = k
        cleaned.append(f"{{{v}/{orig_var}}}")
    return ", ".join(cleaned) if cleaned else "{}"


# --- Custom String Parser ---
LITERAL_PATTERN = re.compile(r"^\s*([~!¬]?)\s*([A-Za-z_][A-Za-z0-9_]*)\s*\(\s*([^()]+)\s*\)\s*$")


def parse_literal(raw_lit: str) -> tuple[str, tuple[str, ...], bool]:
    match = LITERAL_PATTERN.match(raw_lit)
    if not match:
        raise ValueError(
            f"Invalid literal '{raw_lit}'. Expected format like 'food(x)' or '~likes(John, Peanuts)'."
        )
    neg_symbol, pred, raw_args = match.groups()
    negated = bool(neg_symbol)
    args = tuple(arg.strip() for arg in raw_args.split(",") if arg.strip())
    if not args:
        raise ValueError(f"Literal '{raw_lit}' must have at least one argument.")
    return (pred, args, negated)


def parse_clause(line: str) -> frozenset:
    tokens = re.split(r"\s+(?:v|V|∨|or)\s+", line.strip())
    literals = {parse_literal(tok) for tok in tokens if tok.strip()}
    if not literals:
        raise ValueError(f"Could not parse clause from '{line}'.")
    return frozenset(literals)


def negate_clause(clause: frozenset) -> list[frozenset]:
    negated_clauses = []
    for pred, args, neg in clause:
        negated_clauses.append(frozenset({(pred, args, not neg)}))
    return negated_clauses


def fol_resolution(kb_clauses: list[frozenset], negated_goal_clauses: list[frozenset], max_steps: int = 300):
    known: dict[frozenset, str] = {}
    active_clauses: list[frozenset] = []
    counter = 1

    for idx, c in enumerate(kb_clauses, start=1):
        if c not in known:
            known[c] = f"KB-{idx}"
            active_clauses.append(c)
            counter += 1

    for idx, nc in enumerate(negated_goal_clauses, start=1):
        if nc not in known:
            known[nc] = f"NegGoal-{idx}"
            active_clauses.append(nc)
            counter += 1

    tried_pairs: set[tuple[frozenset, frozenset]] = set()
    steps_taken = 0

    while active_clauses and steps_taken < max_steps:
        curr = active_clauses.pop()
        curr_std = standardize_clause(curr, counter)

        for other in list(known.keys()):
            if other == curr:
                continue
            pair_key = (curr, other)
            if pair_key in tried_pairs:
                continue
            tried_pairs.add(pair_key)

            other_std = standardize_clause(other, counter + 1000)
            for resolvent, subst in resolve_pair(curr_std, other_std):
                steps_taken += 1
                desc = (
                    f"Step {steps_taken}: Resolve [{format_clause(curr)}] "
                    f"with [{format_clause(other)}] using {format_subst(subst)} "
                    f"==> {format_clause(resolvent)}"
                )
                if not resolvent:
                    print(desc)
                    return True

                if resolvent not in known:
                    known[resolvent] = desc
                    print(desc)
                    active_clauses.append(resolvent)

                if steps_taken >= max_steps:
                    break
            if steps_taken >= max_steps:
                break

    return False


def get_default_kb() -> list[frozenset]:
    sample_lines = [
        "~food(x) v likes(John, x)",
        "food(Apple)",
        "food(vegetables)",
        "~eats(y, z) v killed(y) v food(z)",
        "eats(Anil, Peanuts)",
        "alive(Anil)",
        "~eats(Anil, w) v eats(Harry, w)",
        "killed(g) v alive(g)",
        "~alive(k) v ~killed(k)",
    ]
    return [parse_clause(line) for line in sample_lines]


def run_interactive():
    print("=== FOL Resolution Prover (Custom Input) ===")
    print("Enter CNF clauses one per line (use 'v' for OR, '~' for NOT).")
    print("Press Enter on an empty line to finish entering clauses.\n")

    kb_clauses: list[frozenset] = []
    while True:
        try:
            line = input(f"Clause {len(kb_clauses) + 1} (or Enter to finish): ").strip()
        except EOFError:
            break

        if not line:
            if not kb_clauses:
                print("No custom clauses entered. Loading default 'John likes peanuts' KB...")
                kb_clauses = get_default_kb()
            break

        try:
            clause = parse_clause(line)
            kb_clauses.append(clause)
            print(f"  Added: {format_clause(clause)}")
        except ValueError as err:
            print(f"  Error: {err}")

    while True:
        try:
            goal_str = input("\nEnter goal to prove (e.g., likes(John, Peanuts)), or 'q' to quit: ").strip()
        except EOFError:
            break

        if goal_str.lower() in {"q", "quit", "exit"}:
            break
        if not goal_str:
            goal_str = "likes(John, Peanuts)"

        try:
            goal_clause = parse_clause(goal_str)
            negated_goals = negate_clause(goal_clause)
            print(f"\nNegated Goal Clause(s): {', '.join(format_clause(c) for c in negated_goals)}")
            print("--- Resolution Trace ---")
            proved = fol_resolution(deepcopy(kb_clauses), negated_goals)
            print("\nResult:", "PROVED (Empty clause derived)" if proved else "NOT PROVED within step limit")
        except ValueError as err:
            print(f"Error: {err}")


if __name__ == "__main__":
    run_interactive()
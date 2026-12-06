import math


class Node:
    def __init__(self, name: str, player: str | None = None, children: list["Node"] | None = None, value: float | None = None):
        self.name = name
        self.player = player
        self.children = children or []
        self.value = value


def build_tree_from_leaves(root_player: str, branching: int, depth: int, leaf_values: list[float]) -> Node:
    expected_leaves = branching ** depth
    if len(leaf_values) != expected_leaves:
        raise ValueError(
            f"Expected {expected_leaves} leaf values for branching={branching} and depth={depth}, "
            f"but got {len(leaf_values)}."
        )

    idx = 0

    def helper(current_depth: int, player: str, path_label: str) -> Node:
        nonlocal idx
        if current_depth == depth:
            val = leaf_values[idx]
            idx += 1
            return Node(name=f"Leaf({path_label}={val:g})", player=None, value=val)

        next_player = "MIN" if player == "MAX" else "MAX"
        children = []
        for i in range(branching):
            child_label = f"{path_label}.{i + 1}" if path_label else f"{i + 1}"
            children.append(helper(current_depth + 1, next_player, child_label))
        return Node(name=f"{player}[{path_label or 'Root'}]", player=player, children=children)

    return helper(0, root_player, "")


def format_bound(val: float) -> str:
    if math.isinf(val):
        return "-∞" if val < 0 else "+∞"
    return f"{val:g}"


class AlphaBetaSearcher:
    def __init__(self, trace: bool = True):
        self.trace = trace
        self.visited_leaves = 0
        self.pruned_branches = 0
        self.logs: list[str] = []

    def log(self, msg: str):
        if self.trace:
            self.logs.append(msg)

    def max_value(self, node: Node, alpha: float, beta: float) -> float:
        if not node.children:
            self.visited_leaves += 1
            val = float(node.value)
            self.log(f"  [MAX] Terminal {node.name} returns {val:g} (α={format_bound(alpha)}, β={format_bound(beta)})")
            return val

        v = -math.inf
        for idx, child in enumerate(node.children):
            child_val = self.min_value(child, alpha, beta)
            v = max(v, child_val)
            self.log(f"  [MAX] {node.name} sees {child.name}={child_val:g} -> v={format_bound(v)}, α={format_bound(alpha)}, β={format_bound(beta)}")

            if v >= beta:
                pruned_count = len(node.children) - (idx + 1)
                if pruned_count > 0:
                    self.pruned_branches += pruned_count
                    skipped = ", ".join(c.name for c in node.children[idx + 1 :])
                    self.log(f"  [PRUNE @ {node.name}] v ({format_bound(v)}) >= β ({format_bound(beta)}) -> skipping [{skipped}]")
                return v

            alpha = max(alpha, v)

        return v

    def min_value(self, node: Node, alpha: float, beta: float) -> float:
        if not node.children:
            self.visited_leaves += 1
            val = float(node.value)
            self.log(f"  [MIN] Terminal {node.name} returns {val:g} (α={format_bound(alpha)}, β={format_bound(beta)})")
            return val

        v = math.inf
        for idx, child in enumerate(node.children):
            child_val = self.max_value(child, alpha, beta)
            v = min(v, child_val)
            self.log(f"  [MIN] {node.name} sees {child.name}={child_val:g} -> v={format_bound(v)}, α={format_bound(alpha)}, β={format_bound(beta)}")

            if v <= alpha:
                pruned_count = len(node.children) - (idx + 1)
                if pruned_count > 0:
                    self.pruned_branches += pruned_count
                    skipped = ", ".join(c.name for c in node.children[idx + 1 :])
                    self.log(f"  [PRUNE @ {node.name}] v ({format_bound(v)}) <= α ({format_bound(alpha)}) -> skipping [{skipped}]")
                return v

            beta = min(beta, v)

        return v

    def alpha_beta_search(self, root: Node) -> tuple[float, Node | None]:
        self.visited_leaves = 0
        self.pruned_branches = 0
        self.logs = []

        if not root.children:
            return float(root.value), None

        alpha = -math.inf
        beta = math.inf
        best_val = -math.inf if root.player == "MAX" else math.inf
        best_action: Node | None = None

        self.log(f"ALPHA-BETA-SEARCH({root.name}, α=-∞, β=+∞)")

        for child in root.children:
            if root.player == "MAX":
                val = self.min_value(child, alpha, beta)
                if val > best_val:
                    best_val = val
                    best_action = child
                alpha = max(alpha, best_val)
            else:
                val = self.max_value(child, alpha, beta)
                if val < best_val:
                    best_val = val
                    best_action = child
                beta = min(beta, best_val)

        return best_val, best_action


def safe_input(prompt: str, default: str = "") -> str:
    try:
        return input(prompt)
    except EOFError:
        print(f"{prompt}{default} [EOF -> using default]")
        return default


def get_default_tree() -> Node:
    leaves = [3.0, 12.0, 8.0, 2.0, 4.0, 6.0, 14.0, 5.0]
    return build_tree_from_leaves(root_player="MAX", branching=2, depth=3, leaf_values=leaves)


def run_search(custom_config: dict | None = None):
    print("=== Alpha-Beta Pruning Search ===", flush=True)

    if custom_config is not None:
        root = build_tree_from_leaves(
            root_player=custom_config.get("root_player", "MAX").upper(),
            branching=int(custom_config.get("branching", 2)),
            depth=int(custom_config.get("depth", 3)),
            leaf_values=[float(x) for x in custom_config["leaves"]],
        )
    else:
        mode = safe_input("Choice [Enter=Default, c=Custom]: ", default="").strip().lower()
        if mode in {"c", "custom"}:
            while True:
                try:
                    root_player = safe_input("Root player (MAX or MIN) [default MAX]: ", default="MAX").strip().upper() or "MAX"
                    if root_player not in {"MAX", "MIN"}:
                        raise ValueError("Root player must be MAX or MIN.")

                    branching = int(safe_input("Branching factor [default 2]: ", default="2").strip() or "2")
                    depth = int(safe_input("Tree depth from root to leaves [default 3]: ", default="3").strip() or "3")
                    if branching < 1 or depth < 0:
                        raise ValueError("Branching must be >= 1 and depth must be >= 0.")

                    expected = branching ** depth
                    default_leaves = " ".join(str(i + 1) for i in range(expected))
                    raw_leaves = safe_input(f"Enter {expected} leaf utility values: ", default=default_leaves).strip()
                    leaf_values = [float(x) for x in raw_leaves.replace(",", " ").split()]

                    root = build_tree_from_leaves(root_player, branching, depth, leaf_values)
                    break
                except (ValueError, EOFError) as err:
                    print(f"Input error: {err}\nUsing default tree instead.", flush=True)
                    root = get_default_tree()
                    break
        else:
            print("Loading default MAX-MIN-MAX tree with leaves: 3, 12, 8, 2, 4, 6, 14, 5", flush=True)
            root = get_default_tree()

    searcher = AlphaBetaSearcher(trace=True)
    best_value, best_action = searcher.alpha_beta_search(root)

    print("\n--- Step-by-Step Trace ---")
    for line in searcher.logs:
        print(line)

    print("\n--- Summary ---")
    print(f"Optimal Root Value: {format_bound(best_value)}")
    print(f"Best Action / Branch: {best_action.name if best_action else 'None'}")
    print(f"Evaluated Leaves: {searcher.visited_leaves}")
    print(f"Pruned Child Branches: {searcher.pruned_branches}", flush=True)


if __name__ == "__main__":
    # If your runner has no interactive stdin, set CUSTOM_CONFIG here instead:
    # CUSTOM_CONFIG = {"root_player": "MAX", "branching": 2, "depth": 3, "leaves": [3, 12, 8, 2, 4, 6, 14, 5]}
    run_search(custom_config=None)
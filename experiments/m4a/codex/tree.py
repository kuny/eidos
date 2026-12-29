"""Target program: count distinct reachable nodes and list those lacking a left link."""
from dataclasses import dataclass


@dataclass(eq=False)
class Node:
    name: str
    left: "Node | None" = None
    right: "Node | None" = None


def summarize(root):
    seen, stack = set(), [root]
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        stack.extend(child for child in (node.left, node.right) if child)
    return len(seen), {node.name for node in seen if node.left is None}


def buggy(root):
    # Mistake: assumes left and right subtrees are always disjoint.
    count = 1
    missing = set() if root.left else {root.name}
    for child in (root.left, root.right):
        if child:
            size, names = buggy(child)
            count += size
            missing.update(names)
    return count, missing

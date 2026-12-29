// Program under test: a small binary-tree helper library, written by the "user".
// One correct implementation and three intentionally wrong ones.

// Build an in-memory tree from a v0.2 case. Every atom becomes a node, even with no edges.
function fromCase(c) {
  const nodes = new Map(c.atoms.map(a => [a.id, { id: a.id, left: null, right: null }]));
  for (const r of c.relations) {
    const side = r.field === "Node.left" ? "left" : r.field === "Node.right" ? "right" : null;
    if (!side) throw new Error("unknown field " + r.field);
    for (const [from, to] of r.tuples) {
      if (nodes.get(from)[side] !== null) throw new Error("two " + side + " children");
      nodes.get(from)[side] = nodes.get(to);
    }
  }
  return nodes;
}

const correct = {
  name: "correct",
  fromCase,
  nodesWithoutLeft: t => [...t.values()].filter(n => n.left === null).map(n => n.id),
  everyNodeHasLeft: t => [...t.values()].every(n => n.left !== null),
};

// Bug 1: looks at the wrong child.
const wrongChild = {
  ...correct, name: "wrongChild",
  nodesWithoutLeft: t => [...t.values()].filter(n => n.right === null).map(n => n.id),
  everyNodeHasLeft: t => [...t.values()].every(n => n.right !== null),
};

// Bug 2: "some" instead of "every".
const someInsteadOfEvery = {
  ...correct, name: "someInsteadOfEvery",
  everyNodeHasLeft: t => t.size === 0 || [...t.values()].some(n => n.left !== null),
};

// Bug 3: builds nodes only from edges, so a node without any edge is lost.
const dropsIsolated = {
  ...correct, name: "dropsIsolated",
  fromCase: c => {
    const t = fromCase(c);
    for (const [id, n] of t)
      if (n.left === null && n.right === null && ![...t.values()].some(m => m.left === n || m.right === n)) t.delete(id);
    return t;
  },
};

export const implementations = [correct, wrongChild, someInsteadOfEvery, dropsIsolated];

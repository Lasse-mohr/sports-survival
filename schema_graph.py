"""
Schema graph: visualize which columns appear in which metadata files.

Nodes:
  - FILE nodes  (one per .csv)
  - COLUMN nodes (one per unique column name)

Edges:
  - file → column if that column appears in that file

Columns shared across multiple files are the entity keys
(person_id, decision_id, org_id, party_id, …) and will stand out
visually because they have high degree.
"""

import re
import networkx as nx
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import pandas as pd

# ---------------------------------------------------------------------------
# 1. Parse overview.md
# ---------------------------------------------------------------------------

OVERVIEW = "data/overview.md"

def parse_overview(path: str) -> dict[str, list[str]]:
    """Return {filename: [col, col, ...]} from the overview."""
    schema: dict[str, list[str]] = {}
    current_file = None
    with open(path) as f:
        for line in f:
            line = line.strip()
            m = re.match(r"==>\s+metadata/(\S+)\s+<==", line)
            if m:
                current_file = m.group(1).replace(".csv", "")
            elif current_file and line:
                cols = [c.strip() for c in line.split(",") if c.strip()]
                schema[current_file] = cols
                current_file = None
    return schema

schema = parse_overview(OVERVIEW)

# ---------------------------------------------------------------------------
# 2. Build bipartite graph
# ---------------------------------------------------------------------------

G = nx.Graph()

file_nodes = list(schema.keys())
all_cols = [col for cols in schema.values() for col in cols]
col_counts = pd.Series(all_cols).value_counts()

for f in file_nodes:
    G.add_node(f, kind="file")

for col in col_counts.index:
    G.add_node(col, kind="column", count=int(col_counts[col]))

for f, cols in schema.items():
    for col in cols:
        G.add_edge(f, col)

print(f"Graph: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
print(f"\nShared entity columns (appear in ≥2 files):")
shared = col_counts[col_counts >= 2].sort_values(ascending=False)
for col, n in shared.items():
    files = [f for f in file_nodes if col in schema[f]]
    print(f"  {col:35s} in {n} files: {', '.join(files)}")

# ---------------------------------------------------------------------------
# 3. Matplotlib — spring layout, colored by role
# ---------------------------------------------------------------------------

SHARED_THRESHOLD = 2

def node_color(node):
    if G.nodes[node]["kind"] == "file":
        return "#4C72B0"
    return "#DD8452" if G.nodes[node].get("count", 1) >= SHARED_THRESHOLD else "#C7C7C7"

def node_size(node):
    if G.nodes[node]["kind"] == "file":
        return 2200
    return 300 + 300 * G.nodes[node].get("count", 1)

colors = [node_color(n) for n in G.nodes]
sizes  = [node_size(n)  for n in G.nodes]

fig, ax = plt.subplots(figsize=(26, 18))

pos = nx.spring_layout(G, k=2.5, seed=42)

nx.draw_networkx_edges(G, pos, ax=ax, alpha=0.20, edge_color="#888")
nx.draw_networkx_nodes(G, pos, ax=ax, node_color=colors, node_size=sizes, alpha=0.90)

# File nodes: larger bold labels
file_labels = {n: n for n in G.nodes if G.nodes[n]["kind"] == "file"}
nx.draw_networkx_labels(G, pos, file_labels, ax=ax, font_size=9, font_weight="bold", font_color="white")

# Shared column nodes: medium labels outside the node
shared_labels = {
    n: n for n in G.nodes
    if G.nodes[n]["kind"] == "column" and G.nodes[n].get("count", 1) >= SHARED_THRESHOLD
}
nx.draw_networkx_labels(G, pos, shared_labels, ax=ax, font_size=7.5, font_weight="bold", font_color="#222")

# Local column nodes: small grey labels
local_labels = {
    n: n for n in G.nodes
    if G.nodes[n]["kind"] == "column" and G.nodes[n].get("count", 1) < SHARED_THRESHOLD
}
nx.draw_networkx_labels(G, pos, local_labels, ax=ax, font_size=6, font_color="#555")

legend_handles = [
    mpatches.Patch(color="#4C72B0", label="File (table)"),
    mpatches.Patch(color="#DD8452", label=f"Shared column (≥{SHARED_THRESHOLD} files)"),
    mpatches.Patch(color="#C7C7C7", label="Local column (1 file)"),
]
ax.legend(handles=legend_handles, loc="upper left", fontsize=11)
ax.set_title("ICAS metadata schema — files ↔ columns", fontsize=15)
ax.axis("off")
plt.tight_layout()
plt.savefig("schema_graph.png", dpi=150, bbox_inches="tight")

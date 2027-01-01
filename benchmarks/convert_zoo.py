"""Extract simplified undirected links from trusted Topology Zoo GraphML."""
import sys
import xml.etree.ElementTree as ET


def convert(path):
    graph = ET.parse(path)
    nodes = {n.get("id") for n in graph.findall(".//{*}node")}
    ids = {v: i for i, v in enumerate(sorted(nodes, key=int), 1)}
    edges = {(ids[e.get("source")], ids[e.get("target")]) for e in graph.findall(".//{*}edge")}
    simple = sorted({tuple(sorted((a, b))) for a, b in edges if a != b})
    if len({n for edge in simple for n in edge}) != len(nodes):
        raise ValueError("isolated nodes")
    return simple


if __name__ == "__main__":
    print("a,b")
    for a, b in convert(sys.argv[1]):
        print(f"{a},{b}")

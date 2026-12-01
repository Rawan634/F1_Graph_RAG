import os
from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()
_driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI"),
    auth=(os.getenv("NEO4J_USER"), os.getenv("NEO4J_PASSWORD")),
)

def run_query(cypher, params=None):
    with _driver.session(database=os.getenv("NEO4J_DATABASE")) as s:
        return [r.data() for r in s.run(cypher, params or {})]

def run_graph(cypher, params=None):
    """Run a query that returns nodes and relationships; return {'nodes': [...], 'edges': [...]}."""
    nodes, edges = {}, {}
    with _driver.session(database=os.getenv("NEO4J_DATABASE")) as s:
        for rec in s.run(cypher, params or {}):
            for v in rec.values():
                if hasattr(v, "labels"):
                    nodes[v.element_id] = {"id": v.element_id, "label": next(iter(v.labels)), "props": dict(v)}
                elif hasattr(v, "type"):
                    edges[v.element_id] = {"from": v.start_node.element_id, "to": v.end_node.element_id, "type": v.type}
    return {"nodes": list(nodes.values()), "edges": list(edges.values())}
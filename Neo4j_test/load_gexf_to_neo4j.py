"""
Neo4j Optimized Loader

Loads 'Trump_GreenLand' GEXF graph into Neo4j using efficient BATCH processing.
Features:
- Bulk Node/Edge Import (UNWIND) for speed.
- Dynamic Relationship Types.
- Safe Credential Loading from .env.
"""

import os
import sys
import json
import re
import networkx as nx
from neo4j import GraphDatabase
from rich.console import Console
from rich.progress import track
from dotenv import load_dotenv

load_dotenv()
console = Console()

# --- Configuration ---
GEXF_PATH = "data/Trump_GreenLand/graph/knowledge_graph.gexf"

# Neo4j Credentials (from .env or defaults)
URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
USER = os.getenv("NEO4J_USER", "neo4j")
PASSWORD = os.getenv("NEO4J_PASSWORD", "password123")

class Neo4jLoader:
    def __init__(self, uri, user, password):
        try:
            self.driver = GraphDatabase.driver(uri, auth=(user, password))
            self.driver.verify_connectivity()
            console.print(f"[green]✅ Connected to Neo4j at {uri}[/green]")
        except Exception as e:
            console.print(f"[red]❌ Connection Failed: {e}[/red]")
            sys.exit(1)

    def close(self):
        self.driver.close()

    def clear_database(self):
        """Wipes the database."""
        console.print("[yellow]🧹 Clearing Database...[/yellow]")
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
        console.print("[green]   Database cleared.[/green]")

    def sanitize_type(self, label):
        """Converts 'invested in' -> 'INVESTED_IN' safely."""
        if not label: return "RELATED_TO"
        clean = re.sub(r'[^a-zA-Z0-9]', '_', label).upper()
        return clean if clean else "RELATED_TO"

    def load_graph(self, gexf_path):
        if not os.path.exists(gexf_path):
            console.print(f"[red]❌ File not found: {gexf_path}[/red]")
            return

        console.print(f"📂 Reading GEXF: {gexf_path}")
        G = nx.read_gexf(gexf_path)
        console.print(f"   Nodes: {G.number_of_nodes()} | Edges: {G.number_of_edges()}")

        with self.driver.session() as session:
            # 1. BATCH CREATE NODES
            # We map list of dicts -> UNWIND in Cypher
            nodes_data = [{"id": n, "label": attrs.get("label", n)} for n, attrs in G.nodes(data=True)]
            
            console.print(f"🚀 Batch Importing {len(nodes_data)} Nodes...")
            session.run("""
                UNWIND $batch AS row
                MERGE (n:Entity {name: row.id})
                SET n.label = row.label
            """, batch=nodes_data)

            # 2. GROUP EDGES BY TYPE (For Dynamic Batching)
            # Cypher can't parameterize Relationship Types, so we must group them in Python
            edges_by_type = {}
            
            for u, v, data in G.edges(data=True):
                rel_type = self.sanitize_type(data.get("label"))
                
                # Prepare clean properties
                props = {
                    "source": u,
                    "target": v,
                    "original_label": data.get("label", ""),
                    "confidence": float(data.get("confidence", 0.0)),
                    "status": data.get("status", "Unverified"),
                    "verified": str(data.get("verified", "False")),
                    "evidence_snippet": data.get("title", ""), 
                    "evidence_json": data.get("evidence_list", "[]")
                }
                
                if rel_type not in edges_by_type:
                    edges_by_type[rel_type] = []
                edges_by_type[rel_type].append(props)

            # 3. BATCH IMPORT RELATIONSHIPS
            console.print(f"🚀 Importing Relationships ({len(edges_by_type)} types)...")
            
            for r_type, batch in track(edges_by_type.items(), description="Processing Types..."):
                # Safe injection of r_type because we sanitized it
                query = f"""
                UNWIND $batch AS row
                MATCH (a:Entity {{name: row.source}})
                MATCH (b:Entity {{name: row.target}})
                MERGE (a)-[r:`{r_type}`]->(b)
                SET r += row
                """
                session.run(query, batch=batch)

    def add_indices(self):
        """Adds generic indices for performance."""
        with self.driver.session() as session:
            session.run("CREATE INDEX entity_name IF NOT EXISTS FOR (n:Entity) ON (n.name)")
        console.print("[blue]   Indexes created.[/blue]")

if __name__ == "__main__":
    loader = Neo4jLoader(URI, USER, PASSWORD)
    loader.clear_database()
    loader.add_indices()
    loader.load_graph(GEXF_PATH)
    loader.close()
    console.print("\n[bold green]✨ Data Load Complete![/bold green]")

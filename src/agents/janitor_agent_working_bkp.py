"""
Janitor Agent - Entity Resolution (Pass 1, 2, & 4: Safe Semantic Logic).
"""
import json
import os
import re
import networkx as nx
import torch
from typing import List, Dict, Set
from collections import defaultdict
from sentence_transformers import SentenceTransformer, util
from rich.console import Console
from src.agents.judge import JudgeAgent
from src.config import CONFIG

class JanitorAgent:
    def __init__(self, backend="gemini"):
        self.console = Console()
        self.judge = JudgeAgent()
        
        # Load embedding model
        model_name = CONFIG.get("analysis", {}).get("embedding_model", "all-mpnet-base-v2")
        try:
            self.model = SentenceTransformer(model_name, device="cpu")
        except:
            self.model = None

    def clean_graph(self, graph: nx.DiGraph, project_context: str) -> nx.DiGraph:
        """
        Executes Safe Entity Resolution.
        Pass 1 & 2: Normalization
        Pass 4: High-Confidence Semantic (Threshold 0.92)
        """
        if graph.number_of_nodes() < 2:
            return graph

        self.console.print("[cyan]Janitor: Starting Cleanup (Normalization & Semantic)...[/cyan]")
        nodes = list(graph.nodes())
        merge_graph = nx.Graph()
        merge_graph.add_nodes_from(nodes)

        # --- PASS 1 & 2: Normalization & Exact Match ---
        norm_map = defaultdict(list)
        for n in nodes:
            norm = self._normalize_entity(n)
            if norm: norm_map[norm].append(n)
        
        for group in norm_map.values():
            if len(group) > 1:
                pivot = group[0]
                for other in group[1:]:
                    merge_graph.add_edge(pivot, other)

        # --- PASS 4: Semantic Clustering (Threshold 0.92) ---
        if self.model:
            # Only compare representatives to keep it fast
            components = list(nx.connected_components(merge_graph))
            representatives = [list(c)[0] for c in components]
            
            if len(representatives) > 1:
                embeddings = self.model.encode(representatives, convert_to_tensor=True)
                cosine_scores = util.cos_sim(embeddings, embeddings)
                
                # High threshold for safety
                mask = torch.triu(cosine_scores >= 0.92, diagonal=1)
                pairs = torch.nonzero(mask)
                
                for i, j in pairs:
                    rep_a, rep_b = representatives[i.item()], representatives[j.item()]
                    
                    # Structural Safety Check
                    nbrs_a = set(graph.neighbors(rep_a))
                    nbrs_b = set(graph.neighbors(rep_b))
                    jaccard = 0
                    if nbrs_a or nbrs_b:
                        jaccard = len(nbrs_a & nbrs_b) / len(nbrs_a | nbrs_b)
                    
                    # Merge if very similar OR somewhat similar with shared neighbors
                    if cosine_scores[i.item()][j.item()] > 0.96 or jaccard > 0.1:
                        merge_graph.add_edge(rep_a, rep_b)

        # --- EXECUTE MERGES ---
        final_clusters = [list(c) for c in nx.connected_components(merge_graph) if len(c) > 1]
        if final_clusters:
            self.console.print(f"[cyan]Janitor: Found {len(final_clusters)} clusters to merge.[/cyan]")
            graph = self._apply_merges(graph, final_clusters)
            
        return graph

    def _normalize_entity(self, name: str) -> str:
        s = str(name).lower().strip()
        s = re.sub(r'^(the|a|an)\s+', '', s)
        s = re.sub(r'^(president|senator|secretary|director|minister|dr\.?|mr\.?|mrs\.?|ms\.?|ceo)\s+', '', s)
        s = re.sub(r"['']s?\b", "", s)
        s = re.sub(r'\s+', ' ', s)
        if ' and ' in s:
            parts = [p.strip() for p in s.split(' and ')]
            s = ' and '.join(sorted(parts))
        return s.strip()

    def _apply_merges(self, graph: nx.DiGraph, clusters: List[List[str]]) -> nx.DiGraph:
        merges_made = 0
        for cluster_list in clusters:
            canonical = self._pick_canonical(cluster_list, graph)
            aliases = [n for n in cluster_list if n != canonical and n in graph]
            if aliases:
                self.console.print(f"   > Merging {aliases} -> [bold green]{canonical}[/bold green]")
            for alias in aliases:
                if alias not in graph or canonical not in graph: continue
                # Merge Outgoing
                for target in list(graph.successors(alias)):
                    if target != canonical: 
                        self._merge_edge_evidence(graph, canonical, target, graph[alias][target])
                # Merge Incoming
                for source in list(graph.predecessors(alias)):
                    if source != canonical: 
                        self._merge_edge_evidence(graph, source, canonical, graph[source][alias])
                graph.remove_node(alias)
                merges_made += 1
        return graph

    def _pick_canonical(self, candidates: List[str], graph: nx.DiGraph) -> str:
        def score(name: str) -> float:
            s = 0
            if str(name)[0].isupper(): s += 10
            if name in graph: s += graph.degree(name) * 2
            return s - (len(str(name)) * 0.1)
        return max(candidates, key=score)

    def _merge_edge_evidence(self, graph: nx.DiGraph, u, v, new_edge_data):
        if u == v: return 
        new_ev_list = json.loads(new_edge_data.get("evidence_list", "[]"))
        if graph.has_edge(u, v):
            existing_ev = json.loads(graph[u][v].get("evidence_list", "[]"))
            hashes = {hash(e.get('snippet','')) for e in existing_ev}
            for item in new_ev_list:
                if hash(item.get('snippet','')) not in hashes: existing_ev.append(item)
            graph[u][v]["evidence_list"] = json.dumps(existing_ev)
        else:
            graph.add_edge(u, v, **new_edge_data)
        
        # Re-score the merged edge
        ev_raw = graph[u][v].get("evidence_list", "[]")
        ev_list = json.loads(ev_raw) if isinstance(ev_raw, str) else ev_raw
        v_results = self.judge.verify_connection(u, v, graph[u][v].get("label", ""), ev_list)
        graph[u][v].update({
            "confidence": v_results["confidence"], 
            "verified": str(v_results["verified"]), 
            "status": v_results.get("status", "Unverified")
        })

    # Legacy Stubs
    def classify_entities(self, entities): return {}
    def _should_merge_by_tokens(self, a, b): return False
    def _verify_with_llm(self, name1, name2, context): return False
"""
Multi-Hop Connection Paths & Temporal Pattern Analysis
Advanced analysis engine for Deep Connection Finder.
"""

import networkx as nx
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime
import re
from collections import defaultdict
import json
import os
import sys

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.config import CONFIG

# ============================================================================ 
# DATA CLASSES
# ============================================================================ 

@dataclass
class PathInsight:
    """Represents a discovered multi-hop connection"""
    question: str
    path: List[str]
    relations: List[str]
    confidences: List[float]
    evidence_snippets: List[str]
    insight: str
    novelty: str  # HIGH, MEDIUM, LOW
    total_confidence: float

@dataclass
class TemporalEvent:
    """Represents an event extracted from the graph"""
    year: str
    event: str
    context: str
    entities: List[str]
    source: str

# ============================================================================ 
# MULTI-HOP PATH DISCOVERY
# ============================================================================ 

class MultiHopAnalyzer:
    """
    Discovers non-obvious connections through multi-hop reasoning
    """
    
    def __init__(self, project_name="default"):
        self.project_name = project_name
        self.graph_path = Path(os.path.join("data", project_name, "graph", "knowledge_graph.gexf"))
        
        if not self.graph_path.exists():
            print(f"⚠️  Graph not found: {self.graph_path}")
            self.G = nx.DiGraph()
        else:
            self.G = nx.read_gexf(str(self.graph_path))
            print(f"📊 Loaded graph: {self.G.number_of_nodes()} nodes, {self.G.number_of_edges()} edges")
    
    def find_interesting_paths(
        self,
        predefined_queries: List[Tuple[str, str]] = None
    ) -> List[PathInsight]:
        """
        Find interesting multi-hop paths between key entities
        """
        
        if predefined_queries is None:
            predefined_queries = self._generate_interesting_queries()
        
        insights = []
        
        for source, target in predefined_queries:
            print(f"\n🔍 Finding paths: {source} → {target}")
            
            # Find all paths up to length 5
            paths = self._find_all_paths(source, target, max_length=5)
            
            if not paths:
                # Try undirected if directed fails
                paths = self._find_all_paths(source, target, max_length=5, directed=False)
                if not paths:
                    print(f"   No paths found")
                    continue
            
            # Score and rank paths
            scored_paths = [self._score_path(p) for p in paths]
            scored_paths.sort(key=lambda x: x['total_confidence'], reverse=True)
            
            # Take the best path
            best_path = scored_paths[0]
            
            # Generate insight narrative
            insight = self._generate_insight_narrative(source, target, best_path)
            
            # Assess novelty
            novelty = self._assess_novelty(best_path)
            
            path_insight = PathInsight(
                question=f"How does {source} connect to {target}?",
                path=best_path['nodes'],
                relations=best_path['relations'],
                confidences=best_path['confidences'],
                evidence_snippets=best_path['evidence'],
                insight=insight,
                novelty=novelty,
                total_confidence=best_path['total_confidence']
            )
            
            insights.append(path_insight)
            print(f"   ✓ Found path (confidence: {path_insight.total_confidence:.2f}, novelty: {novelty})")
        
        return insights
    
    def _find_all_paths(
        self,
        source: str,
        target: str,
        max_length: int = 5,
        directed: bool = True
    ) -> List[List[str]]:
        """Find all simple paths between source and target"""
        
        graph = self.G if directed else self.G.to_undirected()
        
        if source not in graph.nodes() or target not in graph.nodes():
            return []
        
        try:
            # NetworkX finds all simple paths (no loops)
            # Use islice or limit to avoid explosion on dense graphs? 
            # For now, strict cutoff helps.
            paths = list(nx.all_simple_paths(graph, source, target, cutoff=max_length))
            return paths
        except nx.NetworkXNoPath:
            return []
    
    def _score_path(self, path: List[str]) -> Dict:
        """
        Score a path based on edge quality and evidence
        """
        
        nodes = path
        relations = []
        confidences = []
        evidence = []
        
        for i in range(len(nodes) - 1):
            u, v = nodes[i], nodes[i+1]
            if self.G.has_edge(u, v):
                edge = self.G[u][v]
            else:
                edge = self.G[v][u] # Undirected fallback
            
            relations.append(edge.get('label', 'UNKNOWN'))
            evidence.append(edge.get('title', ''))
            
            # Use pre-calculated Judge confidence if available
            if 'confidence' in edge:
                try:
                    conf = float(edge['confidence'])
                except:
                    conf = 0.5
            else:
                # Fallback to heuristic calculation
                conf = self._calculate_edge_confidence(
                    edge.get('label', 'UNKNOWN'),
                    edge.get('title', ''),
                    u, v
                )
            confidences.append(conf)
            
        # Total confidence is product of individual confidences (chain rule)
        # or average, depending on philosophy. Average is safer for noise.
        if confidences:
            total_confidence = sum(confidences) / len(confidences)
        else:
            total_confidence = 0.0
        
        return {
            'nodes': nodes,
            'relations': relations,
            'confidences': confidences,
            'evidence': evidence,
            'total_confidence': total_confidence
        }
    
    def _calculate_edge_confidence(
        self,
        relation: str,
        evidence: str,
        source: str,
        target: str
    ) -> float:
        
        confidence = 0.5  # Base confidence
        
        # Strong relation types get higher scores
        strong_relations = ['CAUSAL', 'STRUCTURAL', 'TEMPORAL', 'COMPETITIVE']
        if relation in strong_relations:
            confidence += 0.2
        elif relation == 'UNKNOWN':
            confidence -= 0.2
        
        # Evidence quality
        if evidence and len(evidence) > 50:
            confidence += 0.15  # Substantial evidence
        
        # Check if both entities mentioned in evidence
        evidence_lower = str(evidence).lower()
        source_mentioned = source.lower() in evidence_lower
        target_mentioned = target.lower() in evidence_lower
        
        if source_mentioned and target_mentioned:
            confidence += 0.15  # Strong evidence
        elif source_mentioned or target_mentioned:
            confidence += 0.05  # Weak evidence
        else:
            confidence -= 0.1  # Evidence doesn't support claim
        
        return max(0.0, min(1.0, confidence))  # Clamp to [0, 1]
    
    def _generate_interesting_queries(self) -> List[Tuple[str, str]]:
        """
        Automatically generate interesting queries based on graph structure
        """
        
        # Get high-centrality nodes
        try:
            pagerank = nx.pagerank(self.G)
            top_nodes = sorted(pagerank.items(), key=lambda x: x[1], reverse=True)[:20]
        except:
            # Fallback for empty/disconnected graphs
            top_nodes = [(n, 1) for n in list(self.G.nodes())[:20]]
        
        queries = []
        node_names = [n for n, _ in top_nodes]
        
        # Simple heuristic: Connect top nodes that aren't directly connected
        for i in range(min(len(node_names), 5)):
            for j in range(i+1, min(len(node_names), 5)):
                source = node_names[i]
                target = node_names[j]
                if not self.G.has_edge(source, target):
                    queries.append((source, target))
        
        return queries
    
    def _generate_insight_narrative(
        self,
        source: str,
        target: str,
        path_data: Dict
    ) -> str:
        
        nodes = path_data['nodes']
        relations = path_data['relations']
        
        # Build narrative
        narrative_parts = [
            f"{source} is connected to {target} through a {len(nodes)-1}-hop chain:"
        ]
        
        for i in range(len(relations)):
            from_node = nodes[i]
            to_node = nodes[i + 1]
            relation = relations[i]
            relation_text = self._humanize_relation(relation)
            
            narrative_parts.append(f"{from_node} {relation_text} {to_node}")
        
        interpretation = self._interpret_path_meaning(source, target, nodes)
        full_narrative = ". ".join(narrative_parts) + f". {interpretation}"
        
        return full_narrative
    
    def _humanize_relation(self, relation: str) -> str:
        relation_map = {
            'CAUSAL': 'causes',
            'TEMPORAL': 'occurs before',
            'STRUCTURAL': 'is part of',
            'COMPETITIVE': 'competes with',
            'LINKED_TO': 'is linked to'
        }
        return relation_map.get(relation, f'is related via {relation}')
    
    def _interpret_path_meaning(
        self,
        source: str,
        target: str,
        path: List[str]
    ) -> str:
        path_length = len(path)
        
        if path_length <= 3:
            return f"This is a direct relationship showing how {source} immediately influences {target}."
        elif path_length == 4:
            middle = path[1:-1]
            return f"This connection reveals that {source} affects {target} indirectly through {', '.join(middle)}, suggesting a multi-stage causal chain."
        else:
            return f"This is a complex, non-obvious connection spanning {path_length-1} degrees of separation. The intermediate factors reveal how seemingly unrelated domains interact."
    
    def _assess_novelty(self, path_data: Dict) -> str:
        path_length = len(path_data['nodes'])
        confidence = path_data['total_confidence']
        
        if path_length >= 5 and confidence > 0.6:
            return "HIGH"
        elif path_length >= 4:
            return "MEDIUM"
        else:
            return "LOW"
    
    def export_path_report(self, insights: List[PathInsight], output_path: str):
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        report = f"""# Multi-Hop Connection Analysis

**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Paths Analyzed:** {len(insights)}

---

"""
        
        for i, insight in enumerate(insights, 1):
            report += f"""
## Path {i}: {insight.question}

**Novelty:** {insight.novelty}  
**Confidence:** {insight.total_confidence:.2f}

### Connection Chain

"""
            
            for j, (node, relation) in enumerate(zip(insight.path[:-1], insight.relations)):
                next_node = insight.path[j + 1]
                conf = insight.confidences[j]
                evidence = insight.evidence_snippets[j]
                
                report += f"""
**{node}** --[{relation}]--> **{next_node}**  
*Confidence: {conf:.2f}*  
*Evidence: {evidence}...*

"""
            
            report += f"""
### Deep Insight

{insight.insight}

---

"""
        
        Path(output_path).write_text(report, encoding='utf-8')
        print(f"\n✅ Multi-hop report saved: {output_path}")


# ============================================================================ 
# TEMPORAL PATTERN ANALYSIS
# ============================================================================ 

class TemporalAnalyzer:
    """
    Discovers temporal patterns and historical sequences
    """
    
    def __init__(self, project_name="default"):
        self.project_name = project_name
        self.graph_path = Path(os.path.join("data", project_name, "graph", "knowledge_graph.gexf"))
        
        if self.graph_path.exists():
            self.G = nx.read_gexf(str(self.graph_path))
        else:
            self.G = nx.DiGraph()
    
    def extract_temporal_patterns(self) -> Dict[str, List[TemporalEvent]]:
        print("\n🕒 Extracting temporal patterns...")
        events = []
        events.extend(self._extract_from_node_names())
        events.extend(self._extract_from_edge_evidence())
        events.extend(self._extract_from_timestamps())
        print(f"   Found {len(events)} temporal events")
        return self._group_into_timelines(events)
    
    def _extract_from_node_names(self) -> List[TemporalEvent]:
        events = []
        year_pattern = r'\b(?:19|20)\d{2}\b'
        
        for node in self.G.nodes():
            node_str = str(node)
            years = re.findall(year_pattern, node_str)
            if years:
                # Use the first year found
                year = years[0]
                
                events.append(TemporalEvent(
                    year=year,
                    event=node_str,
                    context="Entity from this time period",
                    entities=[node_str],
                    source="node_name"
                ))
        return events
    
    def _extract_from_edge_evidence(self) -> List[TemporalEvent]:
        events = []
        year_pattern = r'\b(?:19|20)\d{2}\b'
        
        for source, target, data in self.G.edges(data=True):
            evidence = data.get('title', '')
            if not evidence: continue
            
            years = re.findall(year_pattern, str(evidence))
            if years:
                sentences = str(evidence).split('.')
                for year in years:
                    relevant_sentence = next(
                        (s for s in sentences if year in s),
                        str(evidence)[:200]
                    )
                    events.append(TemporalEvent(
                        year=year,
                        event=f"{source} → {target}",
                        context=relevant_sentence.strip(),
                        entities=[source, target],
                        source=data.get('source_id', 'unknown')
                    ))
        return events
    
    def _extract_from_timestamps(self) -> List[TemporalEvent]:
        events = []
        for source, target, data in self.G.edges(data=True):
            timestamp = data.get('timestamp')
            if timestamp:
                try:
                    dt = datetime.fromisoformat(timestamp)
                    year = str(dt.year)
                    events.append(TemporalEvent(
                        year=year,
                        event=f"Relation Identified: {source} → {target}",
                        context="Graph construction timestamp",
                        entities=[source, target],
                        source="graph_metadata"
                    ))
                except:
                    pass
        return events
    
    def _group_into_timelines(
        self,
        events: List[TemporalEvent]
    ) -> Dict[str, List[TemporalEvent]]:
        
        events.sort(key=lambda e: int(e.year) if e.year.isdigit() else 0)
        timelines = defaultdict(list)
        
        for event in events:
            theme = self._classify_event_theme(event)
            timelines[theme].append(event)
        
        return dict(timelines)
    
    def _classify_event_theme(self, event: TemporalEvent) -> str:
        event_text = f"{event.event} {event.context}".lower()
        themes = {
            'Politics & Strategy': ['trump', 'biden', 'putin', 'policy', 'strategy', 'election'],
            'Military & Conflict': ['military', 'war', 'army', 'base', 'attack', 'defense', 'nato'],
            'Economics & Trade': ['trade', 'money', 'buy', 'purchase', 'economy', 'market'],
            'Environment': ['climate', 'ice', 'warming', 'arctic']
        }
        
        theme_scores = {}
        for theme, keywords in themes.items():
            score = sum(1 for keyword in keywords if keyword in event_text)
            theme_scores[theme] = score
        
        if max(theme_scores.values()) > 0:
            return max(theme_scores.items(), key=lambda x: x[1])[0]
        else:
            return 'General Events'
    
    def generate_timeline_insights(
        self,
        timelines: Dict[str, List[TemporalEvent]]
    ) -> List[Dict]:
        
        insights = []
        for theme, events in timelines.items():
            if len(events) < 2: continue
            
            years = [int(e.year) for e in events if e.year.isdigit()]
            if not years: continue
            
            year_span = max(years) - min(years)
            event_count = len(events)
            
            if year_span <= 5:
                pattern_type = "Rapid acceleration"
                interpretation = f"Concentrated activity ({event_count} events) in just {year_span} years."
            elif event_count > 5:
                pattern_type = "Long-term trend"
                interpretation = f"Sustained activity over {year_span} years suggests strategic importance."
            else:
                pattern_type = "Gradual evolution"
                interpretation = f"Events spanning {year_span} years."
            
            insights.append({
                'theme': theme,
                'pattern_type': pattern_type,
                'event_count': event_count,
                'year_span': year_span,
                'first_event': min(years),
                'last_event': max(years),
                'interpretation': interpretation,
                'events': events
            })
        
        return insights
    
    def export_temporal_report(
        self,
        timelines: Dict[str, List[TemporalEvent]],
        output_path: str
    ):
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        insights = self.generate_timeline_insights(timelines)
        
        report = f"""# Temporal Pattern Analysis

**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Timelines:** {len(timelines)}

---

"""
        for insight in insights:
            report += f"""

## {insight['theme']}

**Pattern:** {insight['pattern_type']} ({insight['year_span']} years)

### Timeline
"""
            for event in insight['events']:
                report += f"**{event.year}** - {event.event}  \n*{event.context}*\n\n"
            
            report += f"\n*Insight: {insight['interpretation']}*\n\n---\n"
        
        Path(output_path).write_text(report, encoding='utf-8')
        print(f"✅ Temporal report saved: {output_path}")


# ============================================================================ 
# MAIN CLI
# ============================================================================ 

if __name__ == "__main__":
    import questionary
    
    existing_projects = [d for d in os.listdir("data") if os.path.isdir(os.path.join("data", d))] if os.path.exists("data") else []
    
    if not existing_projects:
        print("No projects found.")
    else:
        project_name = questionary.select(
            "Select Project to Analyze:",
            choices=existing_projects
        ).ask()
        
        if project_name:
            print("="*60)
            print(f"🔬 DEEP ANALYSIS: {project_name}")
            print("="*60)
            
            # 1. Multi-Hop
            mh = MultiHopAnalyzer(project_name)
            insights = mh.find_interesting_paths()
            mh.export_path_report(insights, os.path.join("data", project_name, "reports", "multihop_analysis.md"))
            
            # 2. Temporal
            ta = TemporalAnalyzer(project_name)
            timelines = ta.extract_temporal_patterns()
            ta.export_temporal_report(timelines, os.path.join("data", project_name, "reports", "temporal_analysis.md"))
            
            print("\n✅ Analysis Complete. Check the 'reports' folder.")
"""
Judge Agent - Responsible for fact verification, source credibility scoring, and consensus building.
"""
import logging
from typing import List, Dict, Optional
from urllib.parse import urlparse

class JudgeAgent:
    """
    The Judge:
    1. Scores source credibility (Reuters vs. Blog).
    2. Finds corroborating evidence across different files.
    3. Calculates a confidence score for every 'triple' found.
    """

    # Source credibility tiers
    TIERS = {
        "high": 0.9,    # Reuters, AP, Bloomberg, Government sites, Wikipedia
        "medium": 0.6,  # Established news sites, industry journals
        "low": 0.3,     # Blogs, Social Media, Unknown sites
    }

    # High-credibility domains
    HIGH_CRED_DOMAINS = frozenset([
        "reuters.com", "apnews.com", "bloomberg.com", "nytimes.com", 
        "wsj.com", "wikipedia.org", "bbc.com", "theguardian.com",
        "washingtonpost.com", "ft.com", "economist.com", "nature.com"
    ])
    
    HIGH_CRED_SUFFIXES = (".gov", ".edu", ".mil")

    def __init__(self, console=None):
        self.console = console

    def get_source_score(self, url: str) -> float:
        """Determines the credibility score of a URL."""
        if not url:
            return self.TIERS["low"]
            
        domain = urlparse(url).netloc.lower()
        if domain.startswith("www."):
            domain = domain[4:]
        
        # O(1) Exact Match
        if domain in self.HIGH_CRED_DOMAINS:
            return self.TIERS["high"]
            
        # Suffix Check
        if domain.endswith(self.HIGH_CRED_SUFFIXES):
            return self.TIERS["high"]
        
        # Medium list can be expanded or handled via config
        if any(d in domain for d in ["techcrunch.com", "verge.com", "wired.com", "forbes.com"]):
            return self.TIERS["medium"]
            
        return self.TIERS["low"]

    def check_synonym_match(self, rel1: str, rel2: str) -> bool:
        """Fast, non-LLM check for similar relationships to save tokens."""
        rel1, rel2 = rel1.lower(), rel2.lower()
        if rel1 == rel2: return True
        
        synonym_groups = [
            {"owns", "acquired", "bought", "purchased", "parent"},
            {"invested", "funded", "backed", "financed"},
            {"partnered", "collaborated", "works with"},
            {"fired", "laid off", "dismissed", "cut"},
            {"led by", "managed by", "ceo", "founder"}
        ]
        
        for group in synonym_groups:
            if rel1 in group and rel2 in group:
                return True
        return False

    def verify_connection(self, source_node: str, target_node: str, relation: str, evidence_list: List[Dict]) -> Dict:
        """
        Calculates a final verification status and confidence score for a connection.
        
        evidence_list: List of dicts with {"url": str, "snippet": str, "relation": str}
        """
        if not evidence_list:
            return {"verified": False, "confidence": 0, "sources": 0}

        unique_domains = set()
        total_credibility = 0
        corroboration_bonus = 0
        
        for ev in evidence_list:
            domain = urlparse(ev.get("url", "")).netloc.lower()
            unique_domains.add(domain)
            
            # Base credibility of this source
            total_credibility += self.get_source_score(ev.get("url"))
            
            # Corroboration bonus if the relation matches or is a synonym
            if self.check_synonym_match(relation, ev.get("relation", "")):
                corroboration_bonus += 0.1

        # Final Score Calculation
        # Base: Average credibility of sources
        avg_cred = total_credibility / len(evidence_list)
        
        # Boost: More unique independent domains = much higher confidence
        domain_multiplier = min(1.5, 1.0 + (len(unique_domains) - 1) * 0.2)
        
        confidence = (avg_cred + corroboration_bonus) * domain_multiplier
        confidence = min(1.0, confidence) # Cap at 1.0

        is_verified = len(unique_domains) >= 2 or (len(unique_domains) == 1 and avg_cred >= 0.8)

        return {
            "verified": is_verified,
            "confidence": round(confidence, 2),
            "source_count": len(evidence_list),
            "domain_count": len(unique_domains),
            "status": "Verified" if is_verified else "Unverified/Single Source"
        }

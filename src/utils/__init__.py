import unidecode
import re

def remove_accented_chars(text: str) -> str:
    """Standardizes text by removing accents (e.g. café -> cafe)"""
    if not text: return ""
    return unidecode.unidecode(text)

def clean_text_minimal(text: str) -> str:
    """Minimal cleaning for entity names: ASCII only, trimmed, no double spaces"""
    if not text: return ""
    
    # 1. Remove accents
    text = remove_accented_chars(text)
    
    # 2. ASCII only (remove exotic symbols)
    text = text.encode('ascii', 'replace').decode('utf-8').replace('?', '')
    
    # 3. Double spaces and trimming
    text = re.sub(' +', ' ', text)
    return text.strip()

def extract_contextual_snippet(text: str, keywords: list[str], window_size: int = 1) -> str:
    """
    Extracts sentences containing keywords, plus surrounding context.
    Acts as a 'Smart Snippet' generator.
    """
    if not text or not keywords:
        return ""
        
    # Simple sentence splitting (can be improved with nltk if needed)
    # Handle common abbreviations to avoid false splits (mr., dr., u.s.)
    text = re.sub(r'(?<!\w)([A-Z][a-z]+)\.', r'\1_DOT_', text) 
    sentences = re.split(r'(?<=[.!?])\s+', text)
    sentences = [s.replace('_DOT_', '.') for s in sentences]
    
    relevant_indices = set()
    keywords_lower = [k.lower() for k in keywords]
    
    # 1. Find hits
    for i, sent in enumerate(sentences):
        if any(k in sent.lower() for k in keywords_lower):
            # Add window
            start = max(0, i - window_size)
            end = min(len(sentences), i + window_size + 1)
            relevant_indices.update(range(start, end))
            
    if not relevant_indices:
        return text[:500] + "..." # Fallback to first 500 chars
        
    # 2. Reconstruct text
    sorted_indices = sorted(list(relevant_indices))
    snippet = []
    last_idx = -1
    
    for idx in sorted_indices:
        if last_idx != -1 and idx > last_idx + 1:
            snippet.append(" [...] ") # Visual separator for jumps
        snippet.append(sentences[idx])
        last_idx = idx
        
    return " ".join(snippet)

def estimate_tokens(text: str) -> int:
    """Rough token count estimation (1 token ≈ 4 chars for English)."""
    return len(text) // 4

def chunk_text(text: str, max_tokens: int = 4000, overlap_tokens: int = 200) -> list[str]:
    """
    Splits text into overlapping chunks for LLM processing.
    Short-circuits if text fits within max_tokens.
    """
    if estimate_tokens(text) <= max_tokens:
        return [text]

    # Convert to character limits
    max_chars = max_tokens * 4
    overlap_chars = overlap_tokens * 4

    chunks = []
    start = 0

    while start < len(text):
        end = start + max_chars

        # Try to break at sentence boundary
        if end < len(text):
            # Look for sentence end within last 20% of chunk
            search_start = max(start, end - (max_chars // 5))
            last_period = text.rfind('. ', search_start, end)
            if last_period > search_start:
                end = last_period + 1

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        # Move start with overlap (prevent infinite loop if overlap >= chunk size)
        step = max_chars - overlap_chars
        if step <= 0: step = max_chars // 2 
        
        start += step
        
        # Break if we've reached the end
        if start >= len(text):
            break

    return chunks

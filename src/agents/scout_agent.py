import os
import re
import json
import time
import requests
import wikipedia
import feedparser
import yaml
from ddgs import DDGS
from gnews import GNews
from googlenewsdecoder import new_decoderv1
from fake_useragent import UserAgent
from curl_cffi import requests as crequests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
import trafilatura
from rich.console import Console
from rich.table import Table
import questionary
from src.config import get_llm_config, CONFIG
from src.utils import extract_contextual_snippet
from src.models import SearchPlan
from src.utils.rate_limiter import rate_limiter
from google import genai

class ScoutAgent:
    def __init__(self, project_name="default", backend=None, llm_model=None):
        cfg = get_llm_config()
        self.project_name = project_name
        self.output_dir = os.path.join("data", project_name, "raw")
        self.backend = backend or cfg["backend"]
        self.llm_model = llm_model or cfg["model"]
        self.api_key = os.getenv("GOOGLE_API_KEY")
        self.console = Console()
        
        # Get search config
        self.search_config = CONFIG.get("search", {})
        # Default providers now include GDELT
        self.providers = self.search_config.get("providers", ["gdelt", "duckduckgo"])
        
        # Auto-enable Brave if key exists
        if os.getenv("BRAVE_API_KEY") and "brave" not in self.providers:
            self.providers.insert(0, "brave") # Prioritize Brave
            
        # Auto-enable Serper if key exists
        if os.getenv("SERPER_API_KEY") and "serper" not in self.providers:
            self.providers.insert(0, "serper") # Prioritize Serper
        
        # Ensure output directory exists
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

    def search(self, query, max_results=5):
        """
        Dispatches search to enabled providers.
        Returns aggregated list of results.
        """
        all_results = []
        
        for provider in self.providers:
            self.console.print(f"   > Querying provider: [bold cyan]{provider}[/bold cyan]...")
            try:
                if provider == "serper":
                    all_results.extend(self._search_serper(query, max_results))
                elif provider == "brave":
                    all_results.extend(self._search_brave(query, max_results))
                elif provider == "gdelt":
                    all_results.extend(self._search_gdelt(query, max_results))
                elif provider == "duckduckgo":
                    all_results.extend(self._search_duckduckgo(query, max_results))
                elif provider == "wikipedia":
                    all_results.extend(self._search_wikipedia(query, max_results))
                elif provider == "gnews":
                    all_results.extend(self._search_gnews(query, max_results))
                elif provider == "rss":
                    all_results.extend(self._search_rss(query, max_results))
                elif provider == "google":
                    all_results.extend(self._search_google(query, max_results))
            except Exception as e:
                self.console.print(f"[red]Error with {provider}: {e}[/red]")
        
        return all_results

    def _search_serper(self, query, max_results):
        """
        Searches using Serper.dev (Google Search API).
        """
        api_key = os.getenv("SERPER_API_KEY")
        if not api_key:
            return []
            
        results = []
        try:
            url = "https://google.serper.dev/search"
            headers = {
                "X-API-KEY": api_key,
                "Content-Type": "application/json"
            }
            payload = {
                "q": query,
                "num": max_results
            }
            
            # Rate limit: Serper is generous, but let's be safe
            rate_limiter.acquire_sync("default")
            
            resp = requests.post(url, headers=headers, json=payload, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            
            for item in data.get("organic", []):
                results.append({
                    "title": item.get("title"),
                    "href": item.get("link"),
                    "body": item.get("snippet", "")
                })
                
        except Exception as e:
            self.console.print(f"[red]Serper Error: {e}[/red]")
            
        return results

    def _search_rss(self, query, max_results):
        """
        Scans local feeds.yaml for articles matching the query.
        """
        results = []
        feed_path = "feeds.yaml"
        if not os.path.exists(feed_path):
            self.console.print("[yellow]No feeds.yaml found. Skipping RSS.[/yellow]")
            return []
            
        with open(feed_path, 'r') as f:
            data = yaml.safe_load(f) or {}
            
        feeds = data.get("feeds", [])
        query_terms = query.lower().split()
        
        for feed in feeds:
            try:
                parsed = feedparser.parse(feed['url'])
                for entry in parsed.entries:
                    # Check if all query terms exist in title or summary
                    text = (entry.title + " " + entry.get('summary', '')).lower()
                    if all(term in text for term in query_terms):
                        results.append({
                            "title": entry.title,
                            "href": entry.link,
                            "body": entry.get('summary', '')[:200] + "..."
                        })
                        if len(results) >= max_results:
                            return results
            except Exception:
                continue
                
        return results

    def _search_gnews(self, query, max_results):
        results = []
        try:
            google_news = GNews(max_results=max_results, period='1y', exclude_websites=[]) 
            # period='1y' gets decent history. default is None (any time).
            
            news = google_news.get_news(query)
            
            for item in news:
                results.append({
                    "title": item.get("title"),
                    "href": item.get("url"),
                    "body": item.get("description", "") + f" (Published: {item.get('published date')})"
                })
        except Exception as e:
            self.console.print(f"[red]GNews Error: {e}[/red]")
        return results

    def _search_duckduckgo(self, query, max_results):
        results = []
        try:
            rate_limiter.acquire_sync("duckduckgo")
            with DDGS() as ddgs:
                raw_res = list(ddgs.text(query, max_results=max_results))
                results = raw_res
        except Exception as e:
            self.console.print(f"[red]DDG Error: {e}[/red]")
        return results

    def _search_wikipedia(self, query, max_results):
        results = []
        try:
            # 1. Search for page titles
            titles = wikipedia.search(query, results=max_results)
            
            for title in titles:
                try:
                    # Get page summary and URL
                    page = wikipedia.page(title, auto_suggest=False)
                    results.append({
                        "title": page.title,
                        "href": page.url,
                        "body": page.summary[:200] + "..."
                    })
                except (wikipedia.DisambiguationError, wikipedia.PageError):
                    continue
        except Exception as e:
            self.console.print(f"[red]Wiki Error: {e}[/red]")
        return results

    def _search_google(self, query, max_results):
        # Implementation depends on Environment variables
        api_key = os.getenv("GOOGLE_SEARCH_API_KEY")
        cse_id = os.getenv("GOOGLE_CSE_ID")
        
        if not api_key or not cse_id:
            self.console.print("[yellow]Skipping Google: Missing API Key or CSE ID.[/yellow]")
            return []

        results = []
        try:
            url = "https://www.googleapis.com/customsearch/v1"
            params = {
                'q': query,
                'key': api_key,
                'cx': cse_id,
                'num': max_results
            }
            resp = requests.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            
            for item in data.get("items", []):
                results.append({
                    "title": item.get("title"),
                    "href": item.get("link"),
                    "body": item.get("snippet", "")
                })
        except Exception as e:
            self.console.print(f"[red]Google Search Error: {e}[/red]")
            
        return results

    def _search_gdelt(self, query, max_results):
        """
        Queries GDELT DOC 2.0 API.
        Includes retry logic for 429 errors.
        """
        results = []
        base_url = "https://api.gdeltproject.org/api/v2/doc/doc"
        clean_query = query.replace('"', '').strip()
        formatted_query = f'sourcelang:eng "{clean_query}"'
        
        params = {
            "query": formatted_query,
            "mode": "ArtList",
            "maxrecords": min(max_results, 50),
            "format": "json",
            "sort": "DateDesc"
        }

        for attempt in range(3):
            try:
                # Use rate limiter for GDELT
                rate_limiter.acquire_sync("gdelt")
                
                resp = requests.get(base_url, params=params, timeout=15)
                resp.raise_for_status()
                data = resp.json()
                
                articles = data.get("articles", [])
                for art in articles:
                    results.append({
                        "title": art.get("title"),
                        "href": art.get("url"),
                        "body": f"[GDELT] Source: {art.get('domain')} (Date: {art.get('seendate')})"
                    })
                
                # Success - break loop
                return results
                
            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 429:
                    self.console.print(f"[yellow]GDELT 429 (Too Many Requests). Retrying...[/yellow]")
                    time.sleep(5) # Extra wait before next loop iteration on failure
                    continue
                else:
                    self.console.print(f"[red]GDELT Error: {e}[/red]")
                    break
            except Exception as e:
                self.console.print(f"[red]GDELT Error: {e}[/red]")
                break
            
        return results

    def _search_brave(self, query, max_results):
        """
        Searches using Brave Search API (1 request/sec limit).
        """
        api_key = os.getenv("BRAVE_API_KEY")
        if not api_key:
            self.console.print("[yellow]Skipping Brave: Missing BRAVE_API_KEY.[/yellow]")
            return []

        results = []
        try:
            url = "https://api.search.brave.com/res/v1/web/search"
            headers = {
                "Accept": "application/json",
                "Accept-Encoding": "gzip",
                "X-Subscription-Token": api_key
            }
            params = {
                "q": query,
                "count": min(max_results, 20) # Brave max is 20
            }
            
            # Rate limit: 1 request per second
            rate_limiter.acquire_sync("brave")
            
            resp = requests.get(url, headers=headers, params=params)
            resp.raise_for_status()
            data = resp.json()
            
            # Parse 'web' results
            web_results = data.get("web", {}).get("results", [])
            for item in web_results:
                # Use 'extra_snippets' if available for better context
                snippet = item.get("description", "")
                if item.get("extra_snippets"):
                    snippet += " " + " ".join(item["extra_snippets"])
                    
                results.append({
                    "title": item.get("title"),
                    "href": item.get("url"),
                    "body": snippet[:300] + "..."
                })
                
            # Parse 'news' results if available (Brave often bundles them)
            news_results = data.get("news", {}).get("results", [])
            for item in news_results:
                results.append({
                    "title": item.get("title"),
                    "href": item.get("url"),
                    "body": f"[News] {item.get('description', '')}"
                })
                
        except Exception as e:
            self.console.print(f"[red]Brave Search Error: {e}[/red]")
            
        return results

    def generate_investigation_plan(self, object_a, object_b):
        """
        Asks the LLM to brainstorm search queries to find deep connections.
        Returns a list of query strings.
        """
        self.console.print(f"[bold cyan]Brainstorming investigation plan for {object_a} + {object_b}...[/bold cyan]")
        
        prompt = f"""
        You are a senior researcher.
        Goal: Find deep, non-obvious connections between "{object_a}" and "{object_b}".
        
        Task: Select the 6 most relevant domains from the list below and generate specific search queries for each to uncover deep connections.
        
        Domains:
        - Politics & Governance (policy, diplomacy, elections)
        - Security & Military (defense, intelligence, crime, terrorism)
        - Economy & Business (markets, companies, labor, supply chain)
        - Law & Justice (investigations, corruption, regulation, rights)
        - Science & Technology (AI, biotech, R&D, cybersecurity)
        - Health & Medicine (public health, healthcare systems)
        - Environment & Climate (energy transition, disasters, conservation)
        - Society & Culture (social movements, media, education)
        - International Relations (alliances, sanctions, treaties)
        - Sports & Entertainment (events, leagues, celebrities)
        
        Format: Return ONLY a JSON list of strings. Example: ["query 1", "query 2", "query 3", "query 4", "query 5", "query 6"]
        """
        
        try:
            if self.backend == "gemini" and self.api_key:
                # Rate Limit Protection
                rate_limiter.acquire_sync("gemini_free")
                
                client = genai.Client(api_key=self.api_key)
                response = client.models.generate_content(
                    model=self.llm_model,
                    contents=prompt,
                    config={
                        'response_mime_type': 'application/json',
                        'response_schema': SearchPlan
                    }
                )
                plan = SearchPlan.model_validate_json(response.text)
                queries = plan.queries
                
                # Add Baselines
                queries.insert(0, f"{object_a} {object_b}")
                queries.insert(1, f"{object_a}")
                queries.insert(2, f"{object_b}")
                
                self.console.print(f"[green]Generated Plan:[/green] {queries}")
                return queries

            elif self.backend == "ollama":
                rate_limiter.acquire_sync("ollama")
                payload = {
                    "model": self.llm_model,
                    "prompt": prompt + '\nReturn JSON format: {"queries": ["q1", "q2"]}',
                    "stream": False,
                    "format": "json"
                }
                resp = requests.post("http://localhost:11434/api/generate", json=payload)
                if resp.status_code == 200:
                    data = resp.json().get("response", "")
                    import json
                    json_data = json.loads(data)
                    queries = json_data.get("queries", [])
                    # Add Baselines
                    queries.insert(0, f"{object_a} {object_b}")
                    queries.insert(1, f"{object_a}")
                    queries.insert(2, f"{object_b}")
                    return queries

            # Fallback if no backend matched or failed
            raise Exception("No valid backend configured")

        except Exception as e:
            self.console.print(f"[red]Error generating plan: {e}[/red]")
            return [f"{object_a} {object_b}", f"{object_a}", f"{object_b}"]

    def enrich_investigation_plan(self, current_results, object_a, object_b):
        """
        Analyzes initial search snippets to generate deeper, follow-up queries.
        Uses 'Light Fetch' to get real context from top results.
        """
        self.console.print(f"[bold cyan]Enriching investigation... Performing Light Fetch on top results...[/bold cyan]")
        
        # 1. Pick Top 5 candidates for deep context
        candidates = current_results[:5]
        keywords = [object_a, object_b]
        
        snippets = []
        for res in candidates:
            url = res.get('href')
            original_snippet = res.get('body', '')
            
            # Light Fetch (Download text without saving)
            raw_html, _ = self._download_content(url)
            
            if raw_html:
                text = trafilatura.extract(raw_html)
                if text:
                    # Generate Smart Snippet
                    smart_snippet = extract_contextual_snippet(text, keywords, window_size=2)
                    if len(smart_snippet) > 50:
                        snippets.append(f"- [Source: {res.get('title')}]: {smart_snippet[:800]}...")
                        continue
            
            # Fallback to original if fetch failed or text was empty
            snippets.append(f"- [Source: {res.get('title')}]: {original_snippet}")

        context = "\n".join(snippets)
        
        prompt = f"""
        You are a senior detective.
        Goal: Deep investigation into "{object_a}" and "{object_b}".
        
        Initial Findings (Context from Top Sources):
        {context}
        
        Task: Identify 3 NEW, specific search queries to uncover missing links, hidden entities, or specific events mentioned above that need explaining.
        Do NOT repeat previous queries. Focus on "bridge entities" or specific dates/locations.
        
        Format: Return ONLY a JSON list of strings. Example: ["query 1", "query 2", "query 3"]
        """
        
        try:
            response_text = ""
            if self.backend == "ollama":
                payload = {
                    "model": self.llm_model,
                    "prompt": prompt,
                    "stream": False
                }
                resp = requests.post("http://localhost:11434/api/generate", json=payload)
                if resp.status_code == 200:
                    response_text = resp.json().get("response", "").strip()
            # Add Gemini support if needed
            
            # Extract JSON
            start = response_text.find('[')
            end = response_text.rfind(']')
            if start != -1 and end != -1:
                json_str = response_text[start:end+1]
                queries = json.loads(json_str)
                self.console.print(f"[green]Enriched Plan:[/green] {queries}")
                return queries
            else:
                return []
        except Exception as e:
            self.console.print(f"[red]Error enriching plan: {e}[/red]")
            return []

    def filter_results(self, results, object_a, object_b):
        """
        Filters search results based on relevance to the investigation topics.
        """
        self.console.print(f"[bold cyan]Filtering {len(results)} results for relevance...[/bold cyan]")
        
        # Simple heuristic first: Keyword density
        relevant_results = []
        keywords = set((object_a + " " + object_b).lower().split())
        
        for res in results:
            text = (res.get('title', '') + " " + res.get('body', '')).lower()
            # Score: +1 for each unique keyword present
            score = sum(1 for k in keywords if k in text)
            
            # Bonus: "connection", "link", "relation", "vs", "and"
            if any(x in text for x in ["connection", "link", "relationship", "conflict", "deal"]):
                score += 1
                
            res['score'] = score
            if score >= 1: # Weak filter, just ensures AT LEAST something is mentioned
                relevant_results.append(res)
        
        # Sort by score descending
        relevant_results.sort(key=lambda x: x['score'], reverse=True)
        
        # Keep top 20 (Targeting "High Value")
        final_set = relevant_results[:20]
        self.console.print(f"[green]Kept {len(final_set)} high-relevance results.[/green]")
        return final_set

    def display_results(self, results):
        """
        Prints search results in a pretty table.
        """
        if not results:
            self.console.print("[yellow]No results found.[/yellow]")
            return

        table = Table(title="Search Results")
        table.add_column("Index", style="cyan", no_wrap=True)
        table.add_column("Title", style="magenta")
        table.add_column("Source", style="green")
        table.add_column("Snippet", style="white")

        for idx, res in enumerate(results):
            # Parse domain for display
            snippet = res.get('body', '')[:100] + "..."
            table.add_row(str(idx + 1), res.get('title', 'No Title'), res.get('href', ''), snippet)

        self.console.print(table)

    def select_results(self, results):
        """
        Interactive prompt to let the user select which URLs to process.
        Returns a list of the selected result objects.
        """
        if not results:
            return []

        choices = []
        for idx, res in enumerate(results):
            # Create a label like "1. Title (domain.com)"
            label = f"{idx + 1}. {res.get('title', 'Unknown')} ({res.get('href', '')})"
            choices.append(questionary.Choice(label, value=idx))

        selected_indices = questionary.checkbox(
            "Select which results to download and read:",
            choices=choices
        ).ask()

        if not selected_indices:
            return []

        return [results[i] for i in selected_indices]

    def _download_content(self, url):
        """
        Robust download with 3-tier fallback. Returns raw HTML/text or None.
        """
        try:
            # 1. Resolve Redirects
            final_url = url
            if "news.google.com" in url:
                try:
                    decoded = new_decoderv1(url)
                    if decoded.get("status"):
                        final_url = decoded["decoded_url"]
                except Exception:
                    pass

            # Standard check
            if final_url == url:
                try:
                    response = requests.head(url, allow_redirects=True, timeout=5)
                    if response.url != url:
                        final_url = response.url
                except:
                    final_url = url

            # 2. Tier 1: Trafilatura (Fast)
            downloaded = trafilatura.fetch_url(final_url)
            
            # 3. Tier 2: curl_cffi (TLS Impersonation)
            if downloaded is None:
                try:
                    resp = crequests.get(
                        final_url, 
                        impersonate="chrome120", 
                        headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en-US"},
                        timeout=15
                    )
                    if resp.status_code == 200:
                        downloaded = resp.text
                except Exception:
                    pass

            # 4. Tier 3: Selenium (Headless Browser)
            if downloaded is None:
                try:
                    options = Options()
                    options.add_argument("--headless")
                    options.add_argument("--no-sandbox")
                    options.add_argument("--disable-dev-shm-usage")
                    options.add_argument("--disable-blink-features=AutomationControlled")
                    
                    driver = webdriver.Chrome(options=options)
                    driver.set_page_load_timeout(30)
                    try:
                        driver.get(final_url)
                        import time
                        time.sleep(3)
                        downloaded = driver.page_source
                    finally:
                        driver.quit()
                except Exception:
                    pass

            return downloaded, final_url

        except Exception as e:
            self.console.print(f"[red]Download error: {e}[/red]")
            return None, url

    def fetch_and_save(self, url, title):
        """
        Downloads the URL, extracts main text, and saves to a file.
        """
        self.console.print(f"Fetching: {url[:60]}...")
        
        downloaded, final_url = self._download_content(url)
        
        if downloaded is None:
            self.console.print(f"[red]Failed to download {final_url}[/red]")
            return None
        
        text = trafilatura.extract(downloaded)
        if not text:
            self.console.print(f"[yellow]No extractable text found for {final_url}[/yellow]")
            return None
        
        # Sanitize filename
        safe_title = re.sub(r'[^\w\s-]', '', title).strip().replace(' ', '_')
        safe_title = safe_title[:50]
        
        filename = f"{safe_title}.txt"
        file_path = os.path.join(self.output_dir, filename)
        
        # Prepend Metadata for ExtractorAgent
        file_content = f"Source: {url}\nDate: {time.strftime('%Y-%m-%d')}\n---\n{text}"
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(file_content)
            
        return file_path

if __name__ == "__main__":
    # Simple test execution if run directly
    scout = Scout()
    query = questionary.text("Enter a test search query:").ask()
    if query:
        res = scout.search(query)
        scout.display_results(res)
        selected = scout.select_results(res)
        for item in selected:
            scout.fetch_and_save(item['href'], item['title'])

"""
Fetch Serper search results and save full content to serper/ directory.
Usage: uv run python save_serper_results.py
"""
import os
import re
import time
import json
import requests
import trafilatura
from dotenv import load_dotenv
from rich.console import Console

load_dotenv()
console = Console()

SERPER_API_KEY = os.getenv("SERPER_API_KEY")
OUTPUT_DIR = "serper"


def search_serper(query: str, num_results: int = 10) -> list:
    url = "https://google.serper.dev/search"
    headers = {
        "X-API-KEY": SERPER_API_KEY,
        "Content-Type": "application/json"
    }
    payload = {"q": query, "num": num_results}
    resp = requests.post(url, headers=headers, json=payload)
    resp.raise_for_status()
    data = resp.json()

    results = []
    for item in data.get("organic", []):
        results.append({
            "title": item.get("title", ""),
            "url": item.get("link", ""),
            "snippet": item.get("snippet", ""),
            "position": item.get("position", 0)
        })
    return results


def fetch_content(url: str) -> str:
    try:
        downloaded = trafilatura.fetch_url(url)
        if downloaded:
            text = trafilatura.extract(downloaded)
            if text:
                return text
        return None
    except Exception as e:
        console.print(f"[red]Error fetching {url}: {e}[/red]")
        return None


def safe_filename(title: str, position: int) -> str:
    clean = re.sub(r'[^\w\s-]', '', title).strip().replace(' ', '_')
    clean = clean[:60]
    return f"{position:02d}_{clean}.txt"


def main():
    if not SERPER_API_KEY:
        console.print("[red]SERPER_API_KEY not found in .env[/red]")
        return

    query = "trump greenland mining company"
    console.print(f"[bold cyan]Searching: '{query}'[/bold cyan]")

    results = search_serper(query, num_results=10)
    console.print(f"[green]Got {len(results)} results[/green]\n")

    saved = 0
    for r in results:
        pos = r["position"]
        title = r["title"]
        url = r["url"]

        console.print(f"[yellow]{pos}. {title}[/yellow]")
        console.print(f"   [dim]{url}[/dim]")

        content = fetch_content(url)

        if content:
            filename = safe_filename(title, pos)
            filepath = os.path.join(OUTPUT_DIR, filename)

            file_content = f"Source: {url}\nTitle: {title}\nSnippet: {r['snippet']}\nDate: {time.strftime('%Y-%m-%d')}\n---\n{content}"

            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(file_content)

            console.print(f"   [green]Saved: {filename} ({len(content)} chars)[/green]")
            saved += 1
        else:
            console.print(f"   [red]Skipped (no content)[/red]")

    console.print(f"\n[bold green]Done. Saved {saved}/{len(results)} files to {OUTPUT_DIR}/[/bold green]")


if __name__ == "__main__":
    main()

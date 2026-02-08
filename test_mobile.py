from curl_cffi import requests
from rich.console import Console

console = Console()
url = "https://www.reuters.com/business/world-at-work/amazon-bungles-wednesday-layoff-plan-with-misfired-internal-email-2026-01-28/"

console.print(f"Testing Mobile Safari Impersonation for: {url}")
try:
    resp = requests.get(
        url, 
        impersonate="safari15_5",
        headers={
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 15_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.5 Mobile/15E148 Safari/604.1",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
        timeout=15
    )
    console.print(f"Status: {resp.status_code}")
    if resp.status_code == 200:
         console.print(f"[green]Success! Length: {len(resp.text)}[/green]")
    else:
         console.print(f"[red]Failed: {resp.status_code}[/red]")
except Exception as e:
    console.print(f"[red]Error: {e}[/red]")

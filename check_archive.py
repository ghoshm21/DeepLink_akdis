import requests
from rich.console import Console

console = Console()
url = "https://www.reuters.com/business/world-at-work/amazon-bungles-wednesday-layoff-plan-with-misfired-internal-email-2026-01-28/"
api_url = f"http://archive.org/wayback/available?url={url}"

console.print(f"Checking Wayback Machine for: {url}")
try:
    resp = requests.get(api_url, timeout=10)
    data = resp.json()
    if data.get("archived_snapshots"):
        snapshot = data["archived_snapshots"].get("closest")
        if snapshot:
            console.print(f"[green]Snapshot found![/green] URL: {snapshot['url']}")
        else:
            console.print("[yellow]No snapshot found.[/yellow]")
    else:
        console.print("[yellow]No snapshots available.[/yellow]")
except Exception as e:
    console.print(f"[red]Error: {e}[/red]")

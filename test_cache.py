from curl_cffi import requests
from rich.console import Console

console = Console()

target_url = "https://www.reuters.com/business/world-at-work/amazon-bungles-wednesday-layoff-plan-with-misfired-internal-email-2026-01-28/"
cache_url = f"http://webcache.googleusercontent.com/search?q=cache:{target_url}"

console.print(f"[bold cyan]Fetching Google Cache for Reuters:[/bold cyan]")
try:
    response = requests.get(
        cache_url, 
        impersonate="chrome120",
        timeout=15
    )
    
    if response.status_code == 200:
        console.print(f"[green]Success![/green] Length: {len(response.text)}")
        with open("cache_debug.html", "w") as f:
            f.write(response.text)
    else:
        console.print(f"[red]Failed ({response.status_code})[/red]")
        
except Exception as e:
    console.print(f"[red]Error: {e}[/red]")

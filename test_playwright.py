from playwright.sync_api import sync_playwright
from rich.console import Console

console = Console()
url = "https://www.reuters.com/business/world-at-work/amazon-bungles-wednesday-layoff-plan-with-misfired-internal-email-2026-01-28/"

console.print(f"Testing Playwright (Stealth Mode) for: {url}")

with sync_playwright() as p:
    # Launch with anti-detect args
    browser = p.chromium.launch(
        headless=True,
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
            "--disable-setuid-sandbox"
        ]
    )
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        viewport={"width": 1920, "height": 1080},
        locale="en-US",
        timezone_id="America/New_York"
    )
    
    # Inject stealth scripts
    page = context.new_page()
    page.add_init_script(r"""
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined
        });
    """ )
    
    try:
        console.print("Navigating...")
        response = page.goto(url, timeout=30000, wait_until="networkidle")
        console.print(f"Status: {response.status}")
        console.print(f"Title: {page.title()}")
        
        content = page.content()
        if "Amazon" in content:
             console.print(f"[green]Success![/green] Content length: {len(content)}")
        else:
             console.print(f"[yellow]Failed. Content snippet:[/yellow]\n{content[:500]}")
             
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        
    browser.close()
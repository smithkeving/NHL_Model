"""
Fast scraper for starting goalies from Rotowire.com

Uses Selenium to handle JavaScript-rendered content, then BeautifulSoup for parsing.
"""

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime
import re
import time
import os
import sys
import requests

# Force unbuffered output for Cloud Run
sys.stdout.reconfigure(line_buffering=True) if hasattr(sys.stdout, 'reconfigure') else None
try:
    import pytz
    HAS_PYTZ = True
except ImportError:
    HAS_PYTZ = False
    print("Warning: pytz not available, using system timezone")


def _get_today_date() -> str:
    """
    Get today's date in Eastern timezone (Rotowire's timezone).
    Falls back to system timezone if pytz is not available.
    """
    if HAS_PYTZ:
        try:
            eastern = pytz.timezone('US/Eastern')
            today_eastern = datetime.now(eastern).strftime('%Y-%m-%d')
            return today_eastern
        except Exception as e:
            print(f"Warning: Could not use Eastern timezone: {e}")
    
    # Fallback to system timezone
    return datetime.now().strftime('%Y-%m-%d')


def scrape_starting_goalies_json(target_date: str = None) -> pd.DataFrame:
    """
    Fetch starting goalies from Rotowire JSON API endpoint.
    Much faster and more reliable than Selenium scraping.
    
    Args:
        target_date: Date in YYYY-MM-DD format (defaults to today)
    
    Returns:
        DataFrame with starting goalie data
    """
    # Get target date
    if target_date is None:
        target_date = _get_today_date()
    
    # Construct JSON endpoint URL
    url = f"https://www.rotowire.com/hockey/tables/projected-goalies.php?date={target_date}"
    
    print(f"Fetching starting goalies from JSON API: {url}", flush=True)
    
    try:
        # Simple HTTP GET request - no browser needed!
        response = requests.get(url, timeout=10, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        response.raise_for_status()
        
        # Parse JSON response
        data = response.json()
        print(f"Received {len(data)} games from JSON API", flush=True)
        
        # Convert to DataFrame format
        games = []
        for game in data:
            games.append({
                'game_time': game.get('gamedate', ''),
                'away_team': game.get('visitteam', ''),
                'away_goalie': remove_middle_initial(game.get('visitPlayer', '')),
                'away_status': game.get('visitStatus', ''),
                'home_team': game.get('hometeam', ''),
                'home_goalie': remove_middle_initial(game.get('homePlayer', '')),
                'home_status': game.get('homeStatus', ''),
                'game_date': target_date
            })
        
        if games:
            print(f"Found {len(games)} games from Rotowire JSON API:")
            for game in games:
                print(f"  {game['away_team']} @ {game['home_team']} at {game['game_time']} (Status: {game['away_status']}/{game['home_status']})")
        
        return pd.DataFrame(games)
        
    except requests.exceptions.RequestException as e:
        print(f"ERROR: Failed to fetch from JSON API: {e}", flush=True)
        return pd.DataFrame()
    except (ValueError, KeyError) as e:
        print(f"ERROR: Failed to parse JSON response: {e}", flush=True)
        return pd.DataFrame()
    except Exception as e:
        print(f"ERROR: Unexpected error: {e}", flush=True)
        import traceback
        traceback.print_exc()
        return pd.DataFrame()


def remove_middle_initial(name: str) -> str:
    """
    Remove middle initials from a name, keeping only first and last name.
    
    Examples:
        "John M Smith" -> "John Smith"
        "Connor Hellebuyck" -> "Connor Hellebuyck" (no middle initial)
        "Igor I Shesterkin" -> "Igor Shesterkin"
    """
    if not name:
        return name
    
    parts = name.strip().split()
    if len(parts) <= 2:
        return " ".join(parts)
    
    # Remove single-letter middle initials (but keep multi-part last names)
    filtered_parts = [parts[0]]  # Always keep first name
    for part in parts[1:-1]:  # Check middle parts
        if len(part) > 1:  # Keep if it's more than one character
            filtered_parts.append(part)
    filtered_parts.append(parts[-1])  # Always keep last name
    
    return " ".join(filtered_parts)


def scrape_starting_goalies(url: str = "https://www.rotowire.com/hockey/starting-goalies.php") -> pd.DataFrame:
    """
    Fast scrape starting goalies from Rotowire.
    Tries JSON API first (fast, reliable), falls back to Selenium if needed.
    """
    # Immediate logging to confirm script started
    print("=== SCRAPING SCRIPT STARTED ===", flush=True)
    import time as time_module
    script_start = time_module.time()
    
    # Try JSON API first (much faster and more reliable!)
    print("Attempting to fetch from JSON API...", flush=True)
    target_date = _get_today_date()
    json_result = scrape_starting_goalies_json(target_date=target_date)
    
    if not json_result.empty:
        json_time = time_module.time() - script_start
        print(f"✓ Successfully fetched from JSON API in {json_time:.2f}s", flush=True)
        return json_result
    
    # Fallback to Selenium scraping if JSON fails
    print("JSON API failed or returned no data, falling back to Selenium scraping...", flush=True)
    
    # Clean up any existing Chrome processes before starting
    print("Cleaning up any existing Chrome processes...", flush=True)
    try:
        import subprocess as sp
        # Kill any existing chrome/chromedriver processes
        sp.run(['pkill', '-f', 'chrome'], stderr=sp.DEVNULL, stdout=sp.DEVNULL, timeout=5)
        sp.run(['pkill', '-f', 'chromedriver'], stderr=sp.DEVNULL, stdout=sp.DEVNULL, timeout=5)
        time_module.sleep(1)  # Give processes time to die
        print("Cleanup complete", flush=True)
    except Exception as e:
        print(f"Note: Could not cleanup processes: {e}", flush=True)
    
    driver = None
    try:
        # Quick setup - optimized for Cloud Run
        chrome_options = Options()
        chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--disable-software-rasterizer')
        chrome_options.add_argument('--disable-extensions')
        chrome_options.add_argument('--window-size=1280,720')
        # Removed --disable-background-networking as it may prevent JS from loading resources
        # Removed --disable-background-timer-throttling as it may interfere with JS timers
        # Removed --disable-renderer-backgrounding as it may prevent JS execution
        chrome_options.add_argument('--disable-features=TranslateUI')
        chrome_options.add_argument('--disable-ipc-flooding-protection')
        # Removed --single-process as it can cause session instability
        chrome_options.add_experimental_option('excludeSwitches', ['enable-logging'])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        
        # Use system ChromeDriver if available (for Cloud Run), otherwise use ChromeDriverManager
        chromedriver_path = os.getenv('CHROMEDRIVER_PATH')
        if chromedriver_path and os.path.exists(chromedriver_path):
            print(f"Using ChromeDriver at: {chromedriver_path}")
            service = Service(chromedriver_path)
        else:
            print("WARNING: ChromeDriver not found at CHROMEDRIVER_PATH, attempting to use ChromeDriverManager (may be slow in Cloud Run)...")
            try:
                service = Service(ChromeDriverManager().install())
            except Exception as e:
                print(f"ERROR: Failed to install ChromeDriver via ChromeDriverManager: {e}")
                raise Exception(f"ChromeDriver not available and ChromeDriverManager failed: {e}")
        
        # Add detailed timing to identify bottlenecks
        import time as time_module
        start_time = time_module.time()
        
        # Initialize timing variables
        chrome_init_time = 0
        page_load_time = 0
        js_wait_time = 0
        sleep_time = 0
        datatable_wait_time = 0
        content_wait_time = 0
        page_source_time = 0
        
        print("Initializing Chrome driver...", flush=True)
        try:
            chrome_init_start = time_module.time()
            # Add timeout wrapper for Chrome initialization
            import signal
            
            def timeout_handler(signum, frame):
                raise TimeoutError("Chrome initialization timed out after 30 seconds")
            
            # Set alarm for 30 seconds
            signal.signal(signal.SIGALRM, timeout_handler)
            signal.alarm(30)
            
            try:
                driver = webdriver.Chrome(service=service, options=chrome_options)
                signal.alarm(0)  # Cancel alarm
            except TimeoutError:
                signal.alarm(0)
                raise Exception("Chrome initialization timed out after 30 seconds")
            
            chrome_init_time = time_module.time() - chrome_init_start
            print(f"Chrome driver initialized successfully in {chrome_init_time:.2f}s", flush=True)
        except Exception as e:
            print(f"ERROR: Failed to initialize Chrome driver: {e}", flush=True)
            # Try to cleanup on failure
            try:
                if driver:
                    driver.quit()
            except:
                pass
            raise
        
        print(f"Loading page: {url}", flush=True)
        try:
            page_load_start = time_module.time()
            driver.set_page_load_timeout(30)  # 30 second timeout for page load
            driver.get(url)
            page_load_time = time_module.time() - page_load_start
            print(f"Page loaded successfully in {page_load_time:.2f}s", flush=True)
        except Exception as e:
            print(f"ERROR: Failed to load page: {e}", flush=True)
            driver.quit()
            raise
        
        # Wait for page to be fully loaded (JavaScript executed)
        print("Waiting for page to fully load...", flush=True)
        js_wait_start = time_module.time()
        wait = WebDriverWait(driver, 10)  # Reduced from 20 to 10
        try:
            # Quick check - don't wait long
            wait.until(lambda d: d.execute_script('return document.readyState') == 'complete')
            js_wait_time = time_module.time() - js_wait_start
            print(f"Page fully loaded (document.readyState = complete) in {js_wait_time:.2f}s", flush=True)
        except Exception as e:
            js_wait_time = time_module.time() - js_wait_start
            print(f"Note: Could not confirm page fully loaded after {js_wait_time:.2f}s: {e}", flush=True)
        
        # Give JavaScript a moment to execute (but not too long)
        sleep_start = time_module.time()
        time.sleep(2)  # Reduced from 3 to 2 seconds
        sleep_time = time_module.time() - sleep_start
        print(f"Sleep completed in {sleep_time:.2f}s", flush=True)
        
        # Wait for the specific datatable to appear
        print("Waiting for datatable to load...", flush=True)
        datatable_wait_start = time_module.time()
        
        # Wait for datatable element to be present (with shorter timeout)
        try:
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "div[id^='datatable']")))
            datatable_wait_time = time_module.time() - datatable_wait_start
            print(f"Datatable container found in {datatable_wait_time:.2f}s", flush=True)
        except Exception as e:
            datatable_wait_time = time_module.time() - datatable_wait_start
            print(f"Warning: Could not find datatable container after {datatable_wait_time:.2f}s: {e}", flush=True)
            # Continue anyway - might still work
        
        # Wait for actual content (grid cells) to appear, not just the container
        print("Waiting for content to populate...", flush=True)
        content_wait_start = time_module.time()
        content_loaded = False
        
        # Wait for grid cells - this is the most reliable indicator
        # Use a shorter timeout and check immediately
        print("Checking for grid cells...", flush=True)
        max_wait_time = 10  # Total max wait time
        start_time = time_module.time()
        content_loaded = False
        
        while (time_module.time() - start_time) < max_wait_time and not content_loaded:
            try:
                grid_cells = driver.find_elements(By.CSS_SELECTOR, "div[role='gridcell'][aria-rowindex]")
                if len(grid_cells) >= 10:  # Expect at least 10 cells for a game
                    print(f"Content detected: Found {len(grid_cells)} grid cells")
                    content_loaded = True
                    time.sleep(1)  # Brief pause to ensure fully loaded
                    break
                else:
                    if len(grid_cells) > 0:
                        print(f"Found {len(grid_cells)} grid cells (need 10+), waiting...")
            except Exception as e:
                print(f"Error checking for grid cells: {e}")
            
            # Wait a bit before checking again
            time.sleep(1)
        
        content_wait_time = time_module.time() - content_wait_start
        if not content_loaded:
            # Get count separately to avoid backslash in f-string
            final_count = len(driver.find_elements(By.CSS_SELECTOR, "div[role='gridcell'][aria-rowindex]"))
            print(f"Warning: Only found {final_count} grid cells after {content_wait_time:.2f}s wait", flush=True)
            print("Continuing anyway - will check page source...", flush=True)
        else:
            print(f"Content loaded successfully in {content_wait_time:.2f}s", flush=True)
        
        # Get page source after content should be loaded
        print("Getting page source...", flush=True)
        page_source_start = time_module.time()
        page_source = None
        max_retries = 3
        for attempt in range(max_retries):
            try:
                page_source = driver.page_source
                if page_source:
                    break
            except Exception as e:
                print(f"Attempt {attempt + 1} failed to get page source: {e}", flush=True)
                if attempt < max_retries - 1:
                    time.sleep(2)
                else:
                    raise
        
        page_source_time = time_module.time() - page_source_start
        print(f"Page source retrieved in {page_source_time:.2f}s", flush=True)
        
        total_time = time_module.time() - start_time
        script_total = time_module.time() - script_start
        print(f"\n=== TIMING SUMMARY ===", flush=True)
        print(f"Total scraping time: {total_time:.2f}s", flush=True)
        print(f"Total script time: {script_total:.2f}s", flush=True)
        print(f"  Chrome init: {chrome_init_time:.2f}s", flush=True)
        print(f"  Page load: {page_load_time:.2f}s", flush=True)
        print(f"  JS wait: {js_wait_time:.2f}s", flush=True)
        print(f"  Content wait: {content_wait_time:.2f}s", flush=True)
        print(f"  Page source: {page_source_time:.2f}s", flush=True)
        
        if not page_source:
            print("Error: Could not get page source after retries")
            return pd.DataFrame()
        
        # Debug: Check if JavaScript has executed
        if "Loading NHL Games" in page_source:
            print("WARNING: Page still shows 'Loading NHL Games' - JavaScript may not have executed")
        if "datatable" in page_source.lower():
            print("Datatable found in page source")
            # Count how many gridcell divs are actually in the HTML
            gridcell_count = page_source.count('role="gridcell"')
            print(f"Found {gridcell_count} 'gridcell' strings in page source HTML")
            if gridcell_count == 0:
                print("WARNING: No gridcell elements found in page source - JavaScript likely didn't execute")
        
        # Parse with BeautifulSoup
        print("Parsing data...")
        soup = BeautifulSoup(page_source, 'html.parser')
        
        # Find the Webix datatable
        table = soup.find('div', id=re.compile(r'datatable\d+'))
        if not table:
            print("Warning: Could not find datatable")
            return pd.DataFrame()
        
        # Extract all grid cells with row/column indices
        cells = table.find_all('div', {'role': 'gridcell', 'aria-rowindex': True, 'aria-colindex': True})
        
        print(f"Found {len(cells)} grid cells")
        
        # Organize cells by row
        rows_data = {}
        for cell in cells:
            try:
                row_idx = int(cell.get('aria-rowindex', 0))
                col_idx = int(cell.get('aria-colindex', 0))
                
                # Skip header rows
                if row_idx == 0:
                    continue
                
                # Get text content
                text = cell.get_text(separator=' ', strip=True)
                
                # Clean up goalie names
                if col_idx in [3, 6]:  # Goalie columns
                    text = re.sub(r'\s+', ' ', text)
                    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
                    text = re.sub(r'\.', '', text)
                
                if row_idx not in rows_data:
                    rows_data[row_idx] = {}
                rows_data[row_idx][col_idx] = text
            except (ValueError, AttributeError):
                continue
        
        print(f"Organized into {len(rows_data)} rows")
        
        # Convert to list of games
        games = []
        valid_teams = ['ANA', 'ARI', 'BOS', 'BUF', 'CGY', 'CAR', 'CHI', 'COL', 'CBJ', 
                      'DAL', 'DET', 'EDM', 'FLA', 'LAK', 'MIN', 'MTL', 'NSH', 'NJD',
                      'NYI', 'NYR', 'OTT', 'PHI', 'PIT', 'SJS', 'SEA', 'STL', 'TBL',
                      'TOR', 'UTA', 'VAN', 'VGK', 'WSH', 'WPG']
        
        for row_idx in sorted(rows_data.keys()):
            row = rows_data[row_idx]
            
            # Expected columns: 1=Time, 2=Away Team, 3=Away Goalie, 4=Away Status,
            #                   5=Home Team, 6=Home Goalie, 7=Home Status
            if not all(col in row for col in [1, 2, 3, 4, 5, 6, 7]):
                continue
            
            away_team = row[2].strip()
            home_team = row[5].strip()
            
            # Extract team abbreviation (might have logo text)
            away_team = re.sub(r'\s+.*', '', away_team).strip()
            home_team = re.sub(r'\s+.*', '', home_team).strip()
            
            # Validate teams
            if away_team in valid_teams and home_team in valid_teams:
                games.append({
                    'game_time': row[1].strip(),
                    'away_team': away_team,
                    'away_goalie': remove_middle_initial(row[3].strip()),
                    'away_status': row[4].strip(),
                    'home_team': home_team,
                    'home_goalie': remove_middle_initial(row[6].strip()),
                    'home_status': row[7].strip(),
                    'game_date': _get_today_date()
                })
        
        if games:
            print(f"Found {len(games)} games from Rotowire:")
            for game in games:
                print(f"  {game['away_team']} @ {game['home_team']} at {game['game_time']} (Status: {game['away_status']}/{game['home_status']})")
        else:
            print("No games found on Rotowire page")
            print(f"  Rows processed: {len(rows_data)}")
            if rows_data:
                print(f"  Sample row data: {list(rows_data.values())[0]}")
        
        return pd.DataFrame(games)
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return pd.DataFrame()
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass  # Ignore errors when closing driver


def save_to_csv(df: pd.DataFrame, filename: str = "starting_goalies.csv"):
    """Save results to CSV."""
    if not df.empty:
        df.to_csv(filename, index=False)
        print(f"Saved {len(df)} games to {filename}")
    else:
        print("No data found")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Fast scraper for starting goalies")
    parser.add_argument("--output", default="starting_goalies.csv", help="Output CSV")
    parser.add_argument("--print", action="store_true", help="Print results")
    
    args = parser.parse_args()
    
    df = scrape_starting_goalies()
    
    if args.print and not df.empty:
        print("\n" + "="*60)
        print("STARTING GOALIES")
        print("="*60)
        print(df.to_string(index=False))
    
    if not df.empty:
        save_to_csv(df, args.output)
    else:
        print("No games found")

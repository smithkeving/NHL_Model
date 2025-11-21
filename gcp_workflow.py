"""
GCP Cloud Run entry point for NHL betting workflow.

This module orchestrates the entire workflow:
1. Update outcomes from yesterday's games
2. Fetch goalie statistics
3. Scrape today's starting goalies
4. Merge data with betting odds
5. Write to Google Sheets
"""
import os
import sys
import logging
import subprocess
from datetime import date, timedelta
from pathlib import Path

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(__file__))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Use /tmp for temporary files in Cloud Run
TMP_DIR = Path('/tmp')
TMP_DIR.mkdir(exist_ok=True)


def run_workflow():
    """
    Run the complete NHL betting workflow.
    
    Returns:
        dict: Summary of workflow execution
    """
    results = {
        'status': 'success',
        'steps_completed': [],
        'errors': [],
        'recommendations_count': 0,
        'recommendations': []
    }
    
    try:
        # Step 0: Update outcomes from yesterday
        logger.info("Step 0: Updating outcomes from previous day's games...")
        try:
            from update_game_outcomes import auto_update_outcomes
            yesterday = date.today() - timedelta(days=1)
            auto_update_outcomes(yesterday)
            results['steps_completed'].append('update_outcomes')
            logger.info("✓ Outcomes updated")
        except Exception as e:
            error_msg = f"Could not update outcomes: {str(e)}"
            logger.warning(error_msg)
            results['errors'].append(error_msg)
        
        # Step 1: Fetch goalie statistics
        logger.info("Step 1: Fetching goalie statistics...")
        try:
            stats_output = str(TMP_DIR / 'all_goalies_last4.csv')
            result = subprocess.run(
                [
                    sys.executable,
                    'nhl_goalie_automated.py',
                    '--all-goalies',
                    '--output', stats_output
                ],
                capture_output=True,
                text=True,
                cwd=os.path.dirname(__file__),
                timeout=300  # 5 minute timeout
            )
            if result.returncode == 0:
                results['steps_completed'].append('fetch_goalie_stats')
                logger.info("✓ Goalie statistics fetched")
            else:
                raise Exception(f"Script failed: {result.stderr}")
        except subprocess.TimeoutExpired:
            error_msg = "Timeout fetching goalie statistics"
            logger.error(error_msg)
            results['errors'].append(error_msg)
            results['status'] = 'partial'
        except Exception as e:
            error_msg = f"Error fetching goalie statistics: {str(e)}"
            logger.error(error_msg)
            results['errors'].append(error_msg)
            results['status'] = 'partial'
        
        # Step 2: Scrape starting goalies
        logger.info("Step 2: Scraping today's starting goalies...")
        starting_output = str(TMP_DIR / 'starting_goalies.csv')
        scraping_succeeded = False
        
        # Pre-check: Verify ChromeDriver exists before attempting scrape
        chromedriver_path = os.getenv('CHROMEDRIVER_PATH', '/usr/local/bin/chromedriver')
        if os.path.exists(chromedriver_path):
            logger.info(f"ChromeDriver found at: {chromedriver_path}")
        else:
            logger.warning(f"ChromeDriver not found at: {chromedriver_path} - scrape may fail or be slow")
        
        try:
            # Increased timeout to allow Chrome/Selenium to complete scraping
            # Chrome initialization + page load + JS execution can take 60-120 seconds
            logger.info("About to start scraping subprocess...")
            logger.info(f"Python executable: {sys.executable}")
            logger.info(f"Working directory: {os.path.dirname(__file__)}")
            logger.info(f"Script path: {os.path.join(os.path.dirname(__file__), 'scrape_starting_goalies.py')}")
            
            result = subprocess.run(
                [
                    sys.executable,
                    '-u',  # Unbuffered output
                    'scrape_starting_goalies.py',
                    '--output', starting_output
                ],
                capture_output=True,
                text=True,
                cwd=os.path.dirname(__file__),
                timeout=180,  # 3 minute timeout - allows full scraping process to complete
                env=dict(os.environ, PYTHONUNBUFFERED='1')  # Force unbuffered output
            )
            logger.info(f"Subprocess completed with return code: {result.returncode}")
            # Log subprocess output for debugging
            if result.stdout:
                logger.info(f"Scrape script stdout: {result.stdout}")
            if result.stderr:
                logger.warning(f"Scrape script stderr: {result.stderr}")
            
            if result.returncode == 0:
                # Verify file was created
                if os.path.exists(starting_output):
                    results['steps_completed'].append('scrape_starting_goalies')
                    logger.info("✓ Starting goalies scraped")
                    scraping_succeeded = True
                else:
                    logger.warning(f"Scrape script succeeded but file not found: {starting_output}")
                    logger.warning("This may indicate no games were found for today")
                    results['steps_completed'].append('scrape_starting_goalies')
                    results['errors'].append("No starting goalies file created (possibly no games today)")
            else:
                error_msg = f"Scrape script failed with return code {result.returncode}: {result.stderr}"
                logger.error(error_msg)
                results['errors'].append(error_msg)
        except subprocess.TimeoutExpired:
            error_msg = "Timeout scraping starting goalies (exceeded 180 second limit)"
            logger.error(error_msg)
            results['errors'].append(error_msg)
            # Try to kill any hanging Chrome processes (optional cleanup)
            try:
                import psutil
                for proc in psutil.process_iter(['pid', 'name']):
                    try:
                        proc_name = proc.info.get('name', '').lower()
                        if 'chrome' in proc_name or 'chromedriver' in proc_name:
                            proc.kill()
                            logger.info(f"Killed hanging process: {proc_name}")
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
            except ImportError:
                logger.debug("psutil not available, skipping process cleanup")
            except Exception as e:
                logger.debug(f"Error during process cleanup: {e}")
        except Exception as e:
            error_msg = f"Error scraping starting goalies: {str(e)}"
            logger.error(error_msg, exc_info=True)
            results['errors'].append(error_msg)
        
        # Continue to Step 3 even if scraping failed - we'll handle missing file there
        if not scraping_succeeded:
            logger.warning("Scraping failed, but continuing to merge step (may use empty or previous data)")
        
        # Step 3: Merge data with betting odds
        logger.info("Step 3: Merging goalie stats with betting odds...")
        try:
            matchups_output = str(TMP_DIR / 'goalie_matchups.csv')
            
            # Set Google Sheets config from environment or config
            # These will be read by merge_goalie_matchups.py
            google_sheets_spreadsheet_id = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID", "1c9UovYjai7fH25FxRZ_qw0Q4B8Td6JRl0aI9BAhjeNU")
            google_sheets_worksheet_name = os.getenv("GOOGLE_SHEETS_WORKSHEET_NAME", "NHL_Current")
            
            # Set environment variables for the subprocess
            env = os.environ.copy()
            env["GOOGLE_SHEETS_SPREADSHEET_ID"] = google_sheets_spreadsheet_id
            env["GOOGLE_SHEETS_WORKSHEET_NAME"] = google_sheets_worksheet_name
            
            # Check if input files exist before running merge
            starting_file = str(TMP_DIR / 'starting_goalies.csv')
            stats_file = str(TMP_DIR / 'all_goalies_last4.csv')
            
            # Create empty starting goalies file if scraping failed
            if not os.path.exists(starting_file):
                logger.warning(f"Starting goalies file not found: {starting_file}")
                logger.warning("Creating empty file to allow merge to proceed (will result in empty matchups)")
                import pandas as pd
                empty_df = pd.DataFrame(columns=['game_time', 'away_team', 'away_goalie', 'away_status', 
                                                  'home_team', 'home_goalie', 'home_status', 'game_date'])
                empty_df.to_csv(starting_file, index=False)
            
            if not os.path.exists(stats_file):
                logger.error(f"Stats file not found: {stats_file}")
                raise FileNotFoundError(f"Stats file not found: {stats_file} - Step 1 must succeed")
            
            logger.info(f"Running merge with {starting_file} and {stats_file}")
            result = subprocess.run(
                [
                    sys.executable,
                    'merge_goalie_matchups.py',
                    '--starting-goalies', starting_file,
                    '--stats', stats_file,
                    '--output', matchups_output,
                    '--odds-source', 'theoddsapi',
                    '--google-sheets'
                ],
                capture_output=True,
                text=True,
                cwd=os.path.dirname(__file__),
                env=env,
                timeout=300  # 5 minute timeout
            )
            
            # Log subprocess output for debugging
            if result.stdout:
                logger.info(f"Merge script stdout: {result.stdout}")
            if result.stderr:
                logger.warning(f"Merge script stderr: {result.stderr}")
            
            if result.returncode == 0:
                results['steps_completed'].append('merge_matchups')
                logger.info("✓ Matchups merged and written to Google Sheets")
                
                # Parse recommendations from output
                try:
                    import pandas as pd
                    if os.path.exists(matchups_output):
                        df = pd.read_csv(matchups_output)
                        recommendations = df[
                            df['betting_action'].notna() & 
                            (df['betting_action'] != '') &
                            (df['betting_action'] != 'nan')
                        ]
                        results['recommendations_count'] = len(recommendations)
                        
                        # Store recommendation details
                        for _, row in recommendations.iterrows():
                            results['recommendations'].append({
                                'game': f"{row.get('away_team', '')} @ {row.get('home_team', '')}",
                                'recommendation': row.get('betting_action', ''),
                                'away_goalie': row.get('away_goalie', ''),
                                'home_goalie': row.get('home_goalie', ''),
                                'away_last4': row.get('away_last4', ''),
                                'home_last4': row.get('home_last4', ''),
                                'odds': f"{row.get('away_ml', '')} / {row.get('home_ml', '')}"
                            })
                except Exception as e:
                    logger.warning(f"Could not parse recommendations: {e}")
            else:
                raise Exception(f"Script failed: {result.stderr}")
        except subprocess.TimeoutExpired:
            error_msg = "Timeout merging matchups"
            logger.error(error_msg)
            results['errors'].append(error_msg)
            results['status'] = 'partial'
        except Exception as e:
            error_msg = f"Error merging matchups: {str(e)}"
            logger.error(error_msg)
            results['errors'].append(error_msg)
            results['status'] = 'partial'
        
        # Determine final status
        if results['errors'] and len(results['steps_completed']) < 3:
            results['status'] = 'error'
        elif results['errors']:
            results['status'] = 'partial'
        
        logger.info(f"Workflow completed with status: {results['status']}")
        return results
        
    except Exception as e:
        logger.error(f"Fatal error in workflow: {e}", exc_info=True)
        results['status'] = 'error'
        results['errors'].append(f"Fatal error: {str(e)}")
        return results


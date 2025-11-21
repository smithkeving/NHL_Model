"""
Google Sheets integration for NHL goalie matchups.

Handles writing data to Google Sheets using the gspread library.
"""

import pandas as pd
from typing import Optional, Dict
import os


def get_google_sheets_client():
    """
    Initialize and return a Google Sheets client.
    
    Requires:
    - gspread library: pip install gspread
    - Google service account credentials JSON file
    - Or OAuth2 credentials
    
    Returns:
        gspread Client or None if not configured
    """
    try:
        import gspread
        from google.oauth2.service_account import Credentials
    except ImportError:
        print("Warning: gspread not installed. Install with: pip install gspread google-auth")
        return None
    
    # Try to get credentials from multiple sources
    creds_data = None
    creds_file = None
    
    # Priority 1: Check if credentials are provided as JSON string (from Secret Manager)
    creds_json = os.getenv('GOOGLE_SHEETS_CREDENTIALS')
    if creds_json:
        try:
            import json
            # Try to parse as JSON string
            creds_data = json.loads(creds_json)
        except (json.JSONDecodeError, TypeError):
            # If not JSON, treat as file path
            creds_file = creds_json
    
    # Priority 2: Check for file path in environment variable
    if not creds_file and not creds_data:
        creds_file = os.getenv('GOOGLE_SHEETS_CREDENTIALS_FILE')
    
    # Priority 3: Check common credential file locations
    if not creds_file and not creds_data:
        possible_paths = [
            'google_credentials.json',
            'credentials.json',
            os.path.expanduser('~/.config/google_sheets_credentials.json')
        ]
        for path in possible_paths:
            if os.path.exists(path):
                creds_file = path
                break
    
    # Priority 4: Try GCP Secret Manager
    if not creds_file and not creds_data:
        try:
            from config import get_gcp_secret
            creds_json = get_gcp_secret('google-sheets-credentials')
            if creds_json:
                import json
                creds_data = json.loads(creds_json)
        except Exception:
            pass  # Secret Manager not available or secret not found
    
    if not creds_file and not creds_data:
        print("Warning: Google Sheets credentials not found.")
        print("Set GOOGLE_SHEETS_CREDENTIALS environment variable (JSON string or file path)")
        print("or place credentials.json in the project directory.")
        return None
    
    try:
        scopes = ['https://www.googleapis.com/auth/spreadsheets']
        
        # Use credentials from JSON data (Secret Manager or env var)
        if creds_data:
            creds = Credentials.from_service_account_info(creds_data, scopes=scopes)
        # Use credentials from file
        else:
            creds = Credentials.from_service_account_file(creds_file, scopes=scopes)
        
        client = gspread.authorize(creds)
        return client
    except Exception as e:
        print(f"Error initializing Google Sheets client: {e}")
        return None


def write_to_google_sheet(
    df: pd.DataFrame,
    spreadsheet_id: str,
    worksheet_name: str = "Matchups",
    clear_first: bool = True
) -> bool:
    """
    Write DataFrame to Google Sheets.
    
    Args:
        df: DataFrame to write
        spreadsheet_id: Google Sheets spreadsheet ID (from URL)
        worksheet_name: Name of the worksheet/tab
        clear_first: Whether to clear existing data first
    
    Returns:
        True if successful, False otherwise
    """
    # Even if empty, we'll write headers to show the system ran
    # if df.empty:
    #     print("No data to write to Google Sheets")
    #     return False
    
    client = get_google_sheets_client()
    if not client:
        return False
    
    try:
        # Open the spreadsheet
        spreadsheet = client.open_by_key(spreadsheet_id)
        
        # Get or create the worksheet
        try:
            import gspread
            worksheet = spreadsheet.worksheet(worksheet_name)
        except gspread.exceptions.WorksheetNotFound:
            worksheet = spreadsheet.add_worksheet(title=worksheet_name, rows=1000, cols=20)
        
        # Clear existing data if requested
        if clear_first:
            worksheet.clear()
        
        # Write headers (even if DataFrame is empty, we still write headers)
        if df.empty:
            # If empty, create a DataFrame with just headers to write structure
            headers = ["away_team", "away_goalie", "away_last4", "home_team", "home_goalie", "home_last4", 
                      "away_ml", "home_ml", "total", "betting_action", "notes"]
            worksheet.append_row(headers)
            print("No data to write, but wrote headers to Google Sheets")
        else:
            headers = df.columns.tolist()
            
            # Prepare all data at once for batch writing
            all_rows = [headers]  # Start with headers
            
            for _, row in df.iterrows():
                # Convert row to list, handling NaN values
                row_data = []
                for val in row:
                    if pd.isna(val):
                        row_data.append('')
                    else:
                        row_data.append(str(val))
                all_rows.append(row_data)
            
            # Write all rows in a single batch operation
            worksheet.update('A1', all_rows, value_input_option='USER_ENTERED')
            
            print(f"Successfully wrote {len(df)} rows to Google Sheets")
        
        print(f"Spreadsheet: {spreadsheet.title}")
        print(f"Worksheet: {worksheet_name}")
        return True
        
    except Exception as e:
        print(f"Error writing to Google Sheets: {e}")
        return False


def update_google_sheet(
    df: pd.DataFrame,
    spreadsheet_id: str,
    worksheet_name: str = "Matchups",
    clear_first: bool = True
) -> bool:
    """
    Update Google Sheet with new data (clears and rewrites by default).
    
    Args:
        df: DataFrame to write
        spreadsheet_id: Google Sheets spreadsheet ID
        worksheet_name: Name of the worksheet/tab
        clear_first: Whether to clear existing data first (default: True)
    
    Returns:
        True if successful, False otherwise
    """
    return write_to_google_sheet(df, spreadsheet_id, worksheet_name, clear_first=clear_first)


def append_to_google_sheet(
    df: pd.DataFrame,
    spreadsheet_id: str,
    worksheet_name: str = "Matchups"
) -> bool:
    """
    Append new rows to Google Sheet without clearing existing data.
    Reads existing data, merges with new data, and writes back.
    
    Args:
        df: DataFrame to append
        spreadsheet_id: Google Sheets spreadsheet ID
        worksheet_name: Name of the worksheet/tab
    
    Returns:
        True if successful, False otherwise
    """
    if df.empty:
        print("No data to append to Google Sheets")
        return False
    
    client = get_google_sheets_client()
    if not client:
        return False
    
    try:
        import gspread
        # Open the spreadsheet
        spreadsheet = client.open_by_key(spreadsheet_id)
        
        # Get or create the worksheet
        try:
            worksheet = spreadsheet.worksheet(worksheet_name)
            # Read existing data
            existing_data = worksheet.get_all_records()
            if existing_data:
                existing_df = pd.DataFrame(existing_data)
                # Merge with new data, removing duplicates
                # Use a combination of game_date, away_team, home_team, recommended_team as unique key
                key_cols = ['game_date', 'away_team', 'home_team', 'recommended_team']
                if all(col in existing_df.columns for col in key_cols) and all(col in df.columns for col in key_cols):
                    # Convert dates to strings for comparison
                    for col in key_cols:
                        if col == 'game_date':
                            existing_df[col] = pd.to_datetime(existing_df[col], errors='coerce').dt.strftime('%Y-%m-%d')
                            df[col] = pd.to_datetime(df[col], errors='coerce').dt.strftime('%Y-%m-%d')
                    
                    # Remove duplicates from existing data that match new data
                    existing_df = existing_df[~existing_df.set_index(key_cols).index.isin(df.set_index(key_cols).index)]
                    # Combine
                    combined_df = pd.concat([existing_df, df], ignore_index=True)
                else:
                    # Fallback: just append if we can't match
                    combined_df = pd.concat([existing_df, df], ignore_index=True)
            else:
                combined_df = df
        except gspread.exceptions.WorksheetNotFound:
            # Worksheet doesn't exist, create it with new data
            worksheet = spreadsheet.add_worksheet(title=worksheet_name, rows=1000, cols=20)
            combined_df = df
        
        # Clear and write combined data
        worksheet.clear()
        
        # Prepare all data at once for batch writing
        headers = combined_df.columns.tolist()
        all_rows = [headers]  # Start with headers
        
        for _, row in combined_df.iterrows():
            row_data = []
            for val in row:
                if pd.isna(val):
                    row_data.append('')
                else:
                    row_data.append(str(val))
            all_rows.append(row_data)
        
        # Write all rows in a single batch operation
        worksheet.update('A1', all_rows, value_input_option='USER_ENTERED')
        
        new_rows = len(df)
        total_rows = len(combined_df)
        print(f"Successfully appended {new_rows} new rows to Google Sheets (total: {total_rows} rows)")
        print(f"Spreadsheet: {spreadsheet.title}")
        print(f"Worksheet: {worksheet_name}")
        return True
        
    except Exception as e:
        print(f"Error appending to Google Sheets: {e}")
        import traceback
        traceback.print_exc()
        return False


def get_spreadsheet_url(spreadsheet_id: str) -> str:
    """Get the URL for a Google Sheets spreadsheet."""
    return f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}"


if __name__ == "__main__":
    # Test the Google Sheets connection
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python google_sheets.py <spreadsheet_id>")
        print("\nTo get spreadsheet ID:")
        print("1. Open your Google Sheet")
        print("2. Look at the URL: https://docs.google.com/spreadsheets/d/SPREADSHEET_ID/edit")
        print("3. Copy the SPREADSHEET_ID part")
        sys.exit(1)
    
    spreadsheet_id = sys.argv[1]
    
    # Test with a simple DataFrame
    test_df = pd.DataFrame({
        'test_column': ['Test 1', 'Test 2', 'Test 3']
    })
    
    print(f"Testing Google Sheets connection...")
    print(f"Spreadsheet ID: {spreadsheet_id}")
    
    if write_to_google_sheet(test_df, spreadsheet_id, "Test", clear_first=True):
        print(f"\n✓ Success! Check your sheet: {get_spreadsheet_url(spreadsheet_id)}")
    else:
        print("\n✗ Failed to write to Google Sheets")


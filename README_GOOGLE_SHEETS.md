# Google Sheets Integration Setup

This guide will help you set up Google Sheets integration to automatically write your NHL matchup data to a Google Sheet.

## Prerequisites

1. **Install required libraries:**
   ```bash
   pip install gspread google-auth
   ```

2. **Create a Google Cloud Project:**
   - Go to https://console.cloud.google.com/
   - Create a new project (or use existing)
   - Enable the Google Sheets API

3. **Create Service Account:**
   - In Google Cloud Console, go to "IAM & Admin" > "Service Accounts"
   - Click "Create Service Account"
   - Give it a name (e.g., "nhl-sheets-writer")
   - Grant it "Editor" role (or create custom role with Sheets write access)
   - Click "Done"

4. **Create and Download Credentials:**
   - Click on the service account you just created
   - Go to "Keys" tab
   - Click "Add Key" > "Create new key"
   - Choose "JSON" format
   - Download the JSON file
   - Save it as `google_credentials.json` in your NHL project directory

5. **Share Your Google Sheet:**
   - Open your Google Sheet (or create a new one)
   - Click "Share" button
   - Add the service account email (found in the JSON file, looks like: `name@project.iam.gserviceaccount.com`)
   - Give it "Editor" access
   - Click "Done"

6. **Get Your Spreadsheet ID:**
   - Open your Google Sheet
   - Look at the URL: `https://docs.google.com/spreadsheets/d/SPREADSHEET_ID/edit`
   - Copy the `SPREADSHEET_ID` part

## Configuration

Edit your `config.json` file:

```json
{
  "output": {
    "google_sheets": {
      "enabled": true,
      "spreadsheet_id": "YOUR_SPREADSHEET_ID_HERE",
      "worksheet_name": "Matchups"
    }
  }
}
```

Replace `YOUR_SPREADSHEET_ID_HERE` with your actual spreadsheet ID.

## Usage

### Automatic (via config.json)

If `enabled: true` in config.json, the script will automatically write to Google Sheets:

```bash
python merge_goalie_matchups.py --odds-source theoddsapi --print
```

### Manual (via command line)

You can also enable it temporarily with the `--google-sheets` flag:

```bash
python merge_goalie_matchups.py --odds-source theoddsapi --google-sheets --print
```

## File Locations

The script looks for credentials in this order:
1. `GOOGLE_SHEETS_CREDENTIALS` environment variable (path to JSON file)
2. `google_credentials.json` in project directory
3. `credentials.json` in project directory
4. `~/.config/google_sheets_credentials.json`

## Security

- **Never commit** `google_credentials.json` to git (it's already in `.gitignore`)
- Keep your credentials file secure
- The service account only has access to sheets you explicitly share with it

## Troubleshooting

**Error: "Google Sheets credentials file not found"**
- Make sure `google_credentials.json` is in the project directory
- Or set `GOOGLE_SHEETS_CREDENTIALS` environment variable

**Error: "Permission denied"**
- Make sure you shared the Google Sheet with the service account email
- Check that the service account has "Editor" access

**Error: "Spreadsheet not found"**
- Verify the spreadsheet_id in config.json is correct
- Make sure the sheet is shared with the service account

## Testing

Test your setup:

```bash
python google_sheets.py YOUR_SPREADSHEET_ID
```

This will write a test row to verify everything is working.


# Configuration System

The NHL scripts now use a flexible configuration system that supports multiple ways to provide settings.

## Configuration Priority Order

The system checks for configuration in this order (highest to lowest priority):

1. **Command-line arguments** (highest priority)
2. **Environment variables**
3. **config.json file**
4. **Default values** (lowest priority)

## Setup Options

### Option 1: Interactive Setup (Recommended)

Run the interactive setup:

```bash
python config.py setup
```

This will:
- Prompt you for your API key
- Ask for your preferred odds source
- Save everything to `config.json`

### Option 2: Manual Setup

1. Copy the template:
   ```bash
   cp config.json.template config.json
   ```

2. Edit `config.json` and replace `YOUR_API_KEY_HERE` with your actual API key:
   ```json
   {
     "odds_api": {
       "api_key": "your_actual_api_key_here",
       "source": "theoddsapi"
     }
   }
   ```

### Option 3: Environment Variable

Set the environment variable:
```bash
export THE_ODDS_API_KEY=your_api_key_here
```

### Option 4: Command-Line (One-time use)

Pass it directly when running:
```bash
python merge_goalie_matchups.py --odds-source theoddsapi --odds-api-key your_key
```

## Using the Scripts

Once configured, you can simply run:

```bash
python merge_goalie_matchups.py --odds-source theoddsapi --print
```

The script will automatically:
- Check for API key in command-line args
- If not found, check environment variable
- If not found, check config.json
- Use defaults if nothing is found

## Sharing Your Code

- ✅ **Safe to commit**: `config.json.template` (no real keys)
- ✅ **Safe to commit**: All Python scripts
- ❌ **Don't commit**: `config.json` (contains your API key)
- ✅ **Safe to commit**: `.gitignore` (already excludes config.json)

## File Structure

```
NHL/
├── config.py                 # Configuration management
├── config.json.template      # Template (safe to share)
├── config.json              # Your config (NOT in git)
├── merge_goalie_matchups.py # Main script
└── fetch_odds.py            # Odds fetching
```

## Benefits

- **Portable**: Works on any computer with config.json
- **Flexible**: Can override with command-line or env vars
- **Secure**: config.json is in .gitignore
- **Shareable**: Template file can be shared safely


"""
Configuration management for NHL scripts.

Supports multiple configuration sources with fallback order:
1. Command-line arguments
2. Environment variables
3. Config file (config.json)
4. Default values
"""

import json
import os
import logging
from typing import Optional, Dict, Any
from pathlib import Path

logger = logging.getLogger(__name__)


CONFIG_FILE = Path(__file__).parent / "config.json"
CONFIG_TEMPLATE = Path(__file__).parent / "config.json.template"


def load_config() -> Dict[str, Any]:
    """
    Load configuration from config.json file.
    
    Returns:
        Dictionary with configuration values
    """
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, 'r') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            print(f"Warning: Could not load config file: {e}")
            return {}
    return {}


def save_config(config: Dict[str, Any]) -> None:
    """
    Save configuration to config.json file.
    
    Args:
        config: Dictionary with configuration values
    """
    try:
        with open(CONFIG_FILE, 'w') as f:
            json.dump(config, f, indent=2)
        print(f"Configuration saved to {CONFIG_FILE}")
    except IOError as e:
        print(f"Error saving config file: {e}")


def create_config_template() -> None:
    """
    Create a config.json.template file with example values.
    This file can be checked into version control.
    """
    template = {
        "odds_api": {
            "api_key": "YOUR_API_KEY_HERE",
            "source": "theoddsapi",
            "regions": ["us"],
            "markets": ["h2h", "spreads", "totals"]
        },
        "nhl_api": {
            "season": None,
            "game_type": 2
        },
        "output": {
            "default_csv": "goalie_matchups.csv",
            "starting_goalies_csv": "starting_goalies.csv",
            "goalie_stats_csv": "all_goalies_last4.csv",
            "google_sheets": {
                "enabled": False,
                "spreadsheet_id": "",
                "worksheet_name": "Matchups",
                "tracking_worksheet": "NHL_Graded"
            }
        }
    }
    
    try:
        with open(CONFIG_TEMPLATE, 'w') as f:
            json.dump(template, f, indent=2)
        print(f"Created config template at {CONFIG_TEMPLATE}")
        print("Copy this to config.json and fill in your values:")
        print(f"  cp {CONFIG_TEMPLATE} {CONFIG_FILE}")
    except IOError as e:
        print(f"Error creating config template: {e}")


def get_gcp_secret(secret_name: str, project_id: Optional[str] = None) -> Optional[str]:
    """
    Get secret from GCP Secret Manager.
    
    Args:
        secret_name: Name of the secret
        project_id: GCP project ID (defaults to GCP_PROJECT_ID env var)
    
    Returns:
        Secret value or None if not found/not available
    """
    try:
        from google.cloud import secretmanager
        
        if not project_id:
            project_id = os.getenv('GCP_PROJECT_ID')
        
        if not project_id:
            return None
        
        client = secretmanager.SecretManagerServiceClient()
        name = f"projects/{project_id}/secrets/{secret_name}/versions/latest"
        response = client.access_secret_version(request={"name": name})
        return response.payload.data.decode("UTF-8")
    except ImportError:
        # Secret Manager library not available
        return None
    except Exception as e:
        logger.debug(f"Could not get secret {secret_name} from GCP: {e}")
        return None


def get_odds_api_key(
    cli_key: Optional[str] = None,
    env_var: str = "THE_ODDS_API_KEY"
) -> Optional[str]:
    """
    Get The Odds API key from various sources with fallback order.
    
    Priority:
    1. Command-line argument
    2. Environment variable (ODDS_API_KEY or THE_ODDS_API_KEY)
    3. GCP Secret Manager (odds-api-key)
    4. Config file
    
    Args:
        cli_key: API key from command-line argument
        env_var: Environment variable name to check
    
    Returns:
        API key or None if not found
    """
    # Priority 1: Command-line argument
    if cli_key:
        return cli_key
    
    # Priority 2: Environment variable (check both names)
    env_key = os.getenv(env_var) or os.getenv("ODDS_API_KEY")
    if env_key:
        return env_key
    
    # Priority 3: GCP Secret Manager
    gcp_key = get_gcp_secret("odds-api-key")
    if gcp_key:
        return gcp_key
    
    # Priority 4: Config file
    config = load_config()
    api_key = config.get("odds_api", {}).get("api_key")
    if api_key and api_key != "YOUR_API_KEY_HERE":
        return api_key
    
    return None


def get_odds_source(
    cli_source: Optional[str] = None
) -> str:
    """
    Get odds source preference.
    
    Args:
        cli_source: Source from command-line argument
    
    Returns:
        Odds source (default: "manual")
    """
    if cli_source:
        return cli_source
    
    config = load_config()
    return config.get("odds_api", {}).get("source", "manual")


def get_config_value(
    section: str,
    key: str,
    default: Any = None,
    cli_override: Any = None
) -> Any:
    """
    Get a configuration value with fallback order.
    
    Args:
        section: Configuration section (e.g., "odds_api")
        key: Configuration key (e.g., "api_key")
        default: Default value if not found
        cli_override: Command-line override value
    
    Returns:
        Configuration value
    """
    # Priority 1: Command-line override
    if cli_override is not None:
        return cli_override
    
    # Priority 2: Config file
    config = load_config()
    value = config.get(section, {}).get(key)
    if value is not None:
        return value
    
    # Priority 3: Default
    return default


def setup_config_interactive() -> None:
    """
    Interactive setup to create config.json file.
    """
    print("NHL Scripts Configuration Setup")
    print("=" * 40)
    
    config = load_config()
    
    # Odds API setup
    print("\nThe Odds API Configuration:")
    current_key = config.get("odds_api", {}).get("api_key", "")
    if current_key and current_key != "YOUR_API_KEY_HERE":
        print(f"Current API key: {current_key[:10]}...")
        use_current = input("Use current key? (y/n): ").lower().strip()
        if use_current != 'y':
            api_key = input("Enter your The Odds API key: ").strip()
        else:
            api_key = current_key
    else:
        api_key = input("Enter your The Odds API key (or press Enter to skip): ").strip()
    
    odds_source = input("Default odds source (manual/theoddsapi/scrape) [manual]: ").strip() or "manual"
    
    # Save configuration
    if "odds_api" not in config:
        config["odds_api"] = {}
    
    if api_key:
        config["odds_api"]["api_key"] = api_key
    config["odds_api"]["source"] = odds_source
    
    save_config(config)
    print("\nConfiguration saved!")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "setup":
        setup_config_interactive()
    elif len(sys.argv) > 1 and sys.argv[1] == "template":
        create_config_template()
    else:
        print("Usage:")
        print("  python config.py setup      - Interactive configuration setup")
        print("  python config.py template  - Create config.json.template")


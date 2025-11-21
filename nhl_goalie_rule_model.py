
import pandas as pd
import numpy as np
from datetime import datetime

# ------------------------------------------------------------
# NHL Goalie 4-Start Model
#   - For each confirmed starting goalie, sum goals-against (GA)
#     across their last 4 STARTS (strictly starts), capping each
#     game's GA at 4.
#   - Compare the two totals.
#   - If diff >= 3: bet the team with the lower total ONLY if ML >= -159
#   - If diff <= 2: bet the team with the lower total ONLY if that team is a dog (ML > 0)
#   - If a goalie has fewer than 4 recorded starts -> no play.
# Inputs:
#   starters_csv: columns = [game_date, game_time_ct, away_team, home_team,
#                            away_goalie, home_goalie, away_ml, home_ml]
#   goalie_logs_csv: columns = [goalie_name, game_date, started, goals_against]
# Output:
#   dataframe with per-game recommendation + CSV if requested.
# ------------------------------------------------------------

REQUIRED_STARTS = 4
FAV_LIMIT = -159  # "up to -159" means favorite must be -159 or better (e.g., -150, -120, +100)

def _norm_name(s):
    return (s or "").strip().lower()

def _parse_date(d):
    if isinstance(d, datetime):
        return d.date()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d", "%d-%b-%Y"):
        try:
            return datetime.strptime(str(d), fmt).date()
        except Exception:
            pass
    # last resort: try pandas
    try:
        return pd.to_datetime(d).date()
    except Exception:
        return None

def _last4_sum_capped(logs_df, goalie_name, cutoff_date):
    """Return sum of capped GA (max 4) over last 4 starts before cutoff_date (inclusive of previous days, exclusive of today's game)."""
    gkey = _norm_name(goalie_name)
    df = logs_df.copy()
    df = df[df["started"].astype(bool)]
    df = df[_norm_name_col(df["goalie_name"]) == gkey]
    df["game_date_parsed"] = df["game_date"].apply(_parse_date)
    # Only prior starts strictly before today's game date:
    df = df[df["game_date_parsed"] < cutoff_date]
    df = df.sort_values("game_date_parsed", ascending=False).head(4)
    if len(df) < 4:
        return None  # not enough starts
    capped = df["goals_against"].clip(upper=4)
    return float(capped.sum())

def _norm_name_col(series):
    return series.astype(str).str.strip().str.lower()

def apply_rules(starters_df, logs_df):
    out_rows = []
    for _, r in starters_df.iterrows():
        game_date = _parse_date(r.get("game_date"))
        if game_date is None:
            # try fallback: if missing date, skip
            continue

        away_team = r.get("away_team")
        home_team = r.get("home_team")
        away_g = r.get("away_goalie")
        home_g = r.get("home_goalie")
        away_ml = r.get("away_ml")
        home_ml = r.get("home_ml")

        # Coerce MLs to numeric if possible
        try:
            away_ml = float(away_ml)
        except Exception:
            away_ml = np.nan
        try:
            home_ml = float(home_ml)
        except Exception:
            home_ml = np.nan

        away_sum = _last4_sum_capped(logs_df, away_g, game_date)
        home_sum = _last4_sum_capped(logs_df, home_g, game_date)

        pick_team = ""
        play_flag = False
        reason = ""

        if away_sum is None or home_sum is None:
            reason = "Insufficient last-4 starts for one or both goalies."
        else:
            # Identify the 'better' goalie (lower sum)
            if away_sum < home_sum:
                pick_team = "Away"
                pick_ml = away_ml
                lesser_sum, greater_sum = away_sum, home_sum
            elif home_sum < away_sum:
                pick_team = "Home"
                pick_ml = home_ml
                lesser_sum, greater_sum = home_sum, away_sum
            else:
                pick_team = ""  # tie
                pick_ml = np.nan
                lesser_sum = greater_sum = away_sum

            diff = abs(home_sum - away_sum)

            if pick_team == "":
                play_flag = False
                reason = "Sums equal; no edge by rule."
            else:
                # Rule branches
                if diff >= 3:
                    # Bet the team with fewer GA, only if ML >= -159 (i.e., not worse than -159)
                    if pd.notna(pick_ml) and pick_ml >= FAV_LIMIT:
                        play_flag = True
                        reason = f"Diff {diff} ≥ 3; {pick_team} ML {pick_ml} within limit (≥ {FAV_LIMIT})."
                    else:
                        play_flag = False
                        reason = f"Diff {diff} ≥ 3; price too steep (ML {pick_ml} < {FAV_LIMIT})."
                elif diff <= 2:
                    # Bet same team only if dog
                    if pd.notna(pick_ml) and pick_ml > 0:
                        play_flag = True
                        reason = f"Diff {diff} ≤ 2; {pick_team} is a dog (ML {pick_ml})."
                    else:
                        play_flag = False
                        reason = f"Diff {diff} ≤ 2; {pick_team} not a dog (ML {pick_ml})."
                else:
                    # (This else won't trigger because the two branches cover all integers, but left for clarity)
                    play_flag = False
                    reason = f"No rule matched; diff={diff}."

        out_rows.append({
            "game_date": game_date.isoformat(),
            "away_team": away_team,
            "home_team": home_team,
            "away_goalie": away_g,
            "home_goalie": home_g,
            "away_ml": away_ml,
            "home_ml": home_ml,
            "away_last4_ga_capped_sum": away_sum,
            "home_last4_ga_capped_sum": home_sum,
            "diff": (abs(home_sum - away_sum) if (away_sum is not None and home_sum is not None) else np.nan),
            "recommended_side": pick_team,          # "Home" or "Away" or ""
            "recommended_team": (home_team if pick_team=="Home" else (away_team if pick_team=="Away" else "")),
            "recommended_ml": (home_ml if pick_team=="Home" else (away_ml if pick_team=="Away" else np.nan)),
            "play": bool(play_flag),
            "reason": reason
        })
    return pd.DataFrame(out_rows)

def run(starters_csv, goalie_logs_csv, output_csv=None):
    starters = pd.read_csv(starters_csv)
    logs = pd.read_csv(goalie_logs_csv)
    # Basic validation
    need_starters_cols = {"game_date","away_team","home_team","away_goalie","home_goalie","away_ml","home_ml"}
    need_logs_cols = {"goalie_name","game_date","started","goals_against"}
    if not need_starters_cols.issubset(set(map(str.lower, starters.columns.str.lower()))):
        raise ValueError(f"Starters CSV missing required columns: {need_starters_cols}")
    if not need_logs_cols.issubset(set(map(str.lower, logs.columns.str.lower()))):
        raise ValueError(f"Goalie logs CSV missing required columns: {need_logs_cols}")

    # Normalize columns to expected names
    starters = starters.rename(columns={c: c.lower() for c in starters.columns})
    logs = logs.rename(columns={c: c.lower() for c in logs.columns})

    result = apply_rules(starters, logs)
    if output_csv:
        result.to_csv(output_csv, index=False)
    return result

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="NHL Goalie 4-Start Rule Model")
    p.add_argument("--starters", required=True, help="Path to starters CSV")
    p.add_argument("--logs", required=True, help="Path to goalie logs CSV")
    p.add_argument("--out", required=False, help="Optional output CSV path")
    args = p.parse_args()
    df = run(args.starters, args.logs, args.out)
    print(df.to_string(index=False))

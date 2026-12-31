import os
from datetime import date
import pandas as pd
from tavily import TavilyClient
from dotenv import load_dotenv

load_dotenv()

# Update this path if your sports-ev-scanner folder lives somewhere else
EV_REPORT_PATH = r"C:\Users\Raphael D\OneDrive\Desktop\sports-ev-scanner\reports\sports_ev_report.xlsx"


def load_top_ev_picks(
    report_path: str = EV_REPORT_PATH,
    tiers: tuple[str, ...] = ("A", "B"),
    max_picks: int = 5,
) -> pd.DataFrame:
    """Loads the top ranked EV picks from the sports-ev-scanner Excel report."""
    if not os.path.exists(report_path):
        print(f"EV report not found at: {report_path}")
        return pd.DataFrame()

    df = pd.read_excel(report_path, sheet_name="EV Report")
    if df.empty:
        return df

    if "tier" in df.columns:
        df = df[df["tier"].isin(tiers)]

    if "quality_score" in df.columns:
        df = df.sort_values(by=["tier", "quality_score"], ascending=[True, False])

    return df.head(max_picks).reset_index(drop=True)


def fetch_player_news(player_name: str, tavily_client: TavilyClient) -> str:
    """Runs a quick Tavily search for today's injury/lineup status."""
    today_str = date.today().strftime("%B %d, %Y")
    query = f"{player_name} NBA injury status lineup news {today_str}"
    try:
        res = tavily_client.search(query=query, max_results=2, search_depth="basic")
        snippets = [
            f"- {r.get('title', '')}: {r.get('content', '')[:200]}"
            for r in res.get("results", [])
        ]
        return "\n".join(snippets) if snippets else "No recent injury news found."
    except Exception as e:
        return f"Search error: {e}"


def build_midna_ev_prompt(max_picks: int = 5, use_tavily: bool = True) -> str:
    """Builds a structured prompt combining EV picks with live injury context."""
    df = load_top_ev_picks(max_picks=max_picks)
    if df.empty:
        return "No Tier A or B EV picks are currently available in sports_ev_report.xlsx."

    tavily_key = os.getenv("TAVILY_API_KEY")
    tavily_client = TavilyClient(api_key=tavily_key) if (use_tavily and tavily_key) else None

    lines = [
        f"Analyze these top NBA +EV player prop picks for {date.today().isoformat()}.",
        "Flag any injury, minutes-limit, or scratch risk from the news snippets, then give your top 3 final plays with brief reasoning.\n",
    ]

    for _, row in df.iterrows():
        player = row.get("player_name", "Unknown")
        market = row.get("market_type", "")
        side = row.get("side", "")
        line = row.get("target_line", "")
        ev_pct = row.get("ev_percent", 0)
        fair_prob = row.get("consensus_fair_prob", 0)
        tier = row.get("tier", "?")
        l5 = row.get("l5_avg", "N/A")
        l10 = row.get("l10_avg", "N/A")

        lines.append(
            f"[Tier {tier}] {player} | {market} {side} {line} | "
            f"EV: {ev_pct:.2%} | Fair Prob: {fair_prob:.1%} | L5: {l5} | L10: {l10}"
        )

        if tavily_client:
            news = fetch_player_news(str(player), tavily_client)
            lines.append(f"  News:\n{news}")
        lines.append("")

    return "\n".join(lines)


if __name__ == "__main__":
    # Quick local test (set use_tavily=False if you don't want to spend search credits)
    print(build_midna_ev_prompt(max_picks=5, use_tavily=False))
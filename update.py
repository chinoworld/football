"""Build the Chinoworld Premier League panel. Publish only the credited image."""

from datetime import datetime, timedelta, timezone
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import struct
import time
import unicodedata

from render import draw

ROOT = Path(__file__).resolve().parent
BKK = timezone(timedelta(hours=7))
HOST = "api.football-data.org"
BASE = "/v4/competitions/PL/"
ALIASES = {
    "Manchester City": "Man City", "Man United": "Man Utd",
    "Manchester United": "Man Utd", "Tottenham Hotspur": "Spurs",
    "Tottenham": "Spurs", "Brighton & Hove Albion": "Brighton",
    "Nottingham Forest": "Nottm Forest", "AFC Bournemouth": "Bournemouth",
    "Newcastle United": "Newcastle", "Newcastle Utd": "Newcastle",
    "Hull City": "Hull", "Leeds United": "Leeds", "Crystal Palace": "Palace",
    "Coventry City": "Coventry", "Wolverhampton Wanderers": "Wolves",
    "West Ham United": "West Ham",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fetch(path, token):
    # Only the API host receives credentials. No redirect or response body is logged.
    for attempt in range(3):
        conn = HTTPSConnection(HOST, timeout=25)
        try:
            conn.request("GET", BASE + path, headers={
                "X-Auth-Token": token, "Accept": "application/json",
                "User-Agent": "ChinoworldStandings/1.0",
            })
            response = conn.getresponse()
            if response.status == 200:
                raw = response.read(5_000_001)
                require(len(raw) <= 5_000_000, "Unexpectedly large data set")
                return json.loads(raw)
            if response.status not in (429, 500, 502, 503, 504):
                raise RuntimeError(f"Football-Data returned HTTP {response.status}")
        except (OSError, HTTPException):
            pass
        finally:
            conn.close()
        if attempt < 2:
            time.sleep((15, 60)[attempt])
    raise RuntimeError("Football-Data unavailable after retries")


def season_year(table):
    require(table["competition"]["code"] == "PL", "Unexpected competition")
    return datetime.fromisoformat(table["season"]["startDate"]).year


def club_name(team):
    name = team.get("shortName") or team["name"].removesuffix(" FC")
    name = " ".join(unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().split())
    require(0 < len(name) <= 80, "Invalid club name")
    return ALIASES.get(name, name)


def form_by_team(fixtures, year, teams):
    require(fixtures["competition"]["code"] == "PL", "Unexpected fixtures")
    history = {team: [] for team in teams}
    seen = set()
    for game in fixtures["matches"]:
        if game["status"] not in ("FINISHED", "AWARDED"):
            continue
        require(game["id"] not in seen, "Duplicate result")
        seen.add(game["id"])
        if game.get("season", {}).get("startDate"):
            require(datetime.fromisoformat(game["season"]["startDate"]).year == year, "Wrong season")
        date = datetime.fromisoformat(game["utcDate"].replace("Z", "+00:00"))
        home, away = game["homeTeam"]["id"], game["awayTeam"]["id"]
        require(home != away and home in teams and away in teams, "Unknown club")
        score = game["score"]
        winner = score.get("winner")
        if not winner:
            full = score["fullTime"]
            h, a = full["home"], full["away"]
            require(type(h) is int and type(a) is int and min(h, a) >= 0, "Missing full-time result")
            winner = "HOME_TEAM" if h > a else "AWAY_TEAM" if a > h else "DRAW"
        pair = {"HOME_TEAM": "WL", "AWAY_TEAM": "LW", "DRAW": "DD"}[winner]
        history[home].append((date, pair[0]))
        history[away].append((date, pair[1]))
    return {k: "".join(x[1] for x in sorted(v)) for k, v in history.items()}


def build_data(standing, fixtures, now):
    year = season_year(standing)
    day = standing["season"].get("currentMatchday") or 0
    require(type(day) is int and 0 <= day <= 38, "Invalid matchday")
    totals = [row["table"] for row in standing["standings"] if row["type"] == "TOTAL"]
    require(len(totals) == 1 and len(totals[0]) == 20, "Incomplete PL table")
    rows = sorted(totals[0], key=lambda row: row["position"])
    teams = {row["team"]["id"] for row in rows}
    require(len(teams) == 20, "Duplicate club")
    results = form_by_team(fixtures, year, teams)
    clubs = []
    for rank, row in enumerate(rows, start=1):
        require(row["position"] == rank, "Misnumbered table")
        team = row["team"]
        w, d, l, gf, ga, points, played = (row[k] for k in
            ("won", "draw", "lost", "goalsFor", "goalsAgainst", "points", "playedGames"))
        require(all(type(v) is int for v in (w, d, l, gf, ga, points, played)), "Missing statistic")
        require(min(w, d, l, gf, ga) >= 0 and w+d+l == played <= 38, "Inconsistent game count")
        require(gf-ga == row["goalDifference"], "Inconsistent goal difference")
        form = results[team["id"]]
        # Around full time the two feeds may roll over independently. Keep the last good board.
        require((form.count("W"), form.count("D"), form.count("L")) == (w, d, l),
                "Completed matches and standings not yet consistent")
        # API points and order include league deductions. Latest result goes on the far right.
        clubs.append([club_name(team), w, d, l, gf, ga, points, form[-5:].rjust(5, "O")])
    return dict(season=year, day=day or "-", clubs=clubs,
                updated=now.astimezone(BKK).strftime("%d/%m/%Y   %H:%M"))


def generate_live(token):
    if not token:
        raise RuntimeError("Missing FOOTBALL_DATA_TOKEN")
    for attempt in range(2):
        table = fetch("standings", token)
        fixtures = fetch(f"matches?season={season_year(table)}", token)
        try:
            return build_data(table, fixtures, datetime.now(BKK))
        except ValueError:
            if attempt:
                raise
            time.sleep(90)


def save_image(destination, png):
    require(png.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", png[16:24]) == (1520, 1957)
            and len(png) < 32_000_000, "Invalid board PNG")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".part")
    temporary.write_bytes(png)
    temporary.replace(destination)


def main():
    data = generate_live(os.getenv("FOOTBALL_DATA_TOKEN", "").strip())
    target = ROOT / "public" / "board.png"
    save_image(target, draw(data, False))
    print("Generated board.png for", data["updated"], "Bangkok time")


if __name__ == "__main__":
    main()

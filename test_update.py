"""Offline regression tests. All fixtures are synthetic."""
from datetime import datetime, timezone
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import update as u


def fixtures(rounds=6):
    rows, games = [], []
    for i in range(20):
        name = "Manchester United" if i == 0 else f"Test club {i}"
        rows.append(dict(team={"shortName": name, "id": i + 1}, position=i+1,
                         playedGames=rounds, won=0, draw=0, lost=0, goalsFor=0, goalsAgainst=0,
                         goalDifference=0, points=0, form=None))
    for j, result in enumerate("DLWDWL"[:rounds]):
        for a in range(10):
            h, v = a+1, 11+(a+j)%10
            f, g = {"W": (2, 1), "D": (1, 1), "L": (0, 1)}[result]
            games.append(dict(id=100*j+a, status="FINISHED", utcDate=f"2026-08-{j+1:02d}T13:00:00Z",
                              homeTeam={"id": h}, awayTeam={"id": v},
                              score={"fullTime": {"home": f, "away": g}}))
            for idx, gf, ga in [(h, f, g), (v, g, f)]:
                row = rows[idx-1]
                row["won" if gf>ga else "draw" if gf==ga else "lost"] += 1
                row["points"] += 3 if gf>ga else 1 if gf==ga else 0
                row["goalsFor"] += gf
                row["goalsAgainst"] += ga
                row["goalDifference"] += gf-ga
    rows[0]["points"] -= 1
    games.append({"status":"IN_PLAY"})
    league = dict(code="PL")
    return (dict(competition=league, season=dict(startDate="2026-08-01", currentMatchday=rounds),
                 standings=[dict(type="HOME", table=[]), dict(type="TOTAL", table=rows[::-1])]),
            dict(competition=league, matches=games[::-1]))


now = datetime(2026,12,31,17,0,tzinfo=timezone.utc)


class TestBoard(unittest.TestCase):
    def test_midnight_and_five_most_recent(self):
        data = u.build_data(*fixtures(), now)
        self.assertEqual(data["updated"], "01/01/2027   00:00")
        self.assertEqual(data["season"], 2026)
        self.assertEqual(data["clubs"][0], ["Man Utd",2,2,2,6,6,7,"LWDWL"])
        self.assertEqual(data["clubs"][10][-1], "WLDLW")
        self.assertEqual(len(data["clubs"]), 20)

    def test_first_round(self):
        table, results = fixtures(1)
        results["matches"][1]["score"] = {"winner": "DRAW"}
        self.assertEqual(u.build_data(table, results, now)["clubs"][0][-1], "OOOOD")
        self.assertEqual(u.build_data(*fixtures(0), now)["clubs"][0][-1], "OOOOO")

    def test_incomplete_table(self):
        table, games = fixtures()
        table["standings"][1]["table"].pop()
        with self.assertRaises(ValueError):
            u.build_data(table, games, now)

    def test_late_results(self):
        table, games = fixtures()
        games["matches"].pop()
        with self.assertRaises(ValueError):
            u.build_data(table, games, now)

    def test_duplicate_match(self):
        table, games = fixtures()
        games["matches"].append(games["matches"][-1])
        with self.assertRaises(ValueError):
            u.build_data(table, games, now)

    def test_render_and_preserve(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "football" / "board.png"
            png = u.draw(u.build_data(*fixtures(), now), False)
            u.save_image(out, png)
            with self.assertRaises(ValueError):
                u.save_image(out, b"incomplete")
            self.assertEqual(out.read_bytes(), png)

    def test_no_key_no_network(self):
        with patch.object(u, "fetch") as f:
            with self.assertRaises(RuntimeError):
                u.generate_live("")
            f.assert_not_called()

    def test_live_flow_offline(self):
        with patch.object(u, "fetch", side_effect=fixtures()) as f:
            result = u.generate_live("offline-test")
            self.assertEqual(f.call_count, 2)
            self.assertEqual(f.call_args_list[1].args[0], "matches?season=2026")
            self.assertEqual(result["day"], 6)


if __name__ == "__main__":
    unittest.main()

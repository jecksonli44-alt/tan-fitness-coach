import json, subprocess, sys, pathlib
SCRIPT = pathlib.Path(__file__).parent.parent / "scripts" / "macro_calc.py"
def run(*args):
    out = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)
def test_demo_85kg():
    r = run("plan","--weight","85","--height","178","--sex","m","--sessions","4","--goal","cut")
    assert r["daily_g"] == {"carb":255,"protein":144,"fat":85} and r["kcal"] == 2361
def test_calorie_floor_warns():
    r = run("plan","--weight","45","--height","160","--sex","f","--sessions","3","--goal","cut")
    assert r["kcal"] < 1200 and any("低于粗略下限" in w for w in r["warnings"])
def test_heavy_maintain_and_bulk_corrected():
    for goal in ("maintain","bulk"):
        r = run("plan","--weight","110","--height","175","--sex","m","--sessions","4","--goal",goal)
        assert r["factors_g_per_kg"]["carb"] <= 2.5 and r["factors_g_per_kg"]["fat"] == 0.65
def test_adjust_holds_when_on_track():
    r = run("adjust","--weight-start","85","--weight-end","84.4","--days","10","--carbs","255","--hunger","slight")
    assert r["carb_change_g"] == 0
if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"): fn(); print("ok", name)

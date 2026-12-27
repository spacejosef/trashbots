"""Builds report/index.html: one file with everything inside, so it opens by double-clicking.

    npm install && python3 build_report.py
"""
import base64
import html
import json
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
R = {k: json.loads((ROOT / f"results/{k}.json").read_text()) for k in ("pickup", "scenes", "patrol", "cost")}
MODELS, REPLAYS = (json.loads((HERE / f"src/{k}.json").read_text()) for k in ("models", "replays"))

pc = lambda v: f"{round(v * 100)}%"            # noqa: E731
usd = lambda v: f"${round(v)}"                 # noqa: E731
lane, single, cost, g = R["scenes"]["lane"], R["pickup"]["designs"], R["cost"]["designs"], R["cost"]["grant"]
walk, park = lane["reel"]["worn sidewalk"], lane["wheels back"]["bumpy park ground"]
SOURCES = [line.split(" | ") for line in (ROOT / "docs/sources.txt").read_text().splitlines() if line.strip()]
FILL = {
    "lane_walk": pc(walk["collected"]), "lane_park": pc(park["collected"]), "needle_walk": pc(walk["by_item"]["syringe"]), "glass_walk": pc(walk["by_item"]["glass shard"]),
    "needle_park": pc(park["by_item"]["syringe"]), "glass_park": pc(park["by_item"]["glass shard"]), "jams": f"{walk['jams_per_lane']:.0f}", "lanes": R["scenes"]["lanes_per_cell"],
    "one": usd(cost["reel"]["one"]), "bulk": usd(cost["reel"]["bulk"]), "parts_bulk": usd(cost["reel"]["parts_bulk"]), "two": usd(2 * cost["reel"]["one"]), "seen": pc(cost["reel"]["bulk_share_seen"]),
    "plow_bulk": usd(cost["plow"]["bulk"]), "bots": f"{g['bots'] // 10 * 10}", "g_bot": usd(g["bot"]), "g_spares": usd(g["spares"]), "g_charger": usd(g["charger"]), "g_station": usd(g["station_share"]),
    "g_all": usd(g["all_in"]), "station": usd(R["cost"]["station"]), "scout_walk": pc(R["patrol"]["cells"]["sidewalk"]["scout"]["collected"]), "patrol_runs": R["patrol"]["runs"],
    "trials": R["pickup"]["trials_per_item"], "first": pc(single["first paddle"]["mix"]), "first_jams": round(single["first paddle"]["jams_per_100"]),
    "open_park": pc(single["open reel"]["mix_by_surface"]["bumpy park ground"]), "reel_park1": pc(single["wheels back"]["mix_by_surface"]["bumpy park ground"]),
    "haz1": pc(single["reel"]["hazard"]), "dumps": R["scenes"]["dump"]["runs"], "emptied": pc(R["scenes"]["dump"]["emptied"]),
    "sources": "".join(f'<li><a href="{html.escape(u)}">{html.escape(t)}</a></li>' for t, u in SOURCES),
}


def main():
    subprocess.run(["npx", "esbuild", "src/app.js", "--bundle", "--minify", "--format=iife", "--outfile=.build/app.js", "--log-level=warning"], cwd=HERE, check=True)
    page = (HERE / "src/index.html").read_text()
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: str(FILL[m[1]]), page)
    fonts = ""
    for family, slug in (("Space Grotesk", "space-grotesk"), ("Inter", "inter")):
        data = base64.b64encode((HERE / f"node_modules/@fontsource-variable/{slug}/files/{slug}-latin-wght-normal.woff2").read_bytes()).decode()
        fonts += f'@font-face{{font-family:"{family}";src:url(data:font/woff2;base64,{data}) format("woff2");font-weight:300 700;font-display:swap}}'
    data = "window.DATA=" + json.dumps({**R, "models": MODELS, "replays": REPLAYS}, separators=(",", ":")).replace("</", "<\\/") + ";"
    app = (HERE / ".build/app.js").read_text().replace("</script", "<\\/script")
    page = page.replace("/*FONTS*/", fonts).replace("/*DATA*/", data).replace("/*APP*/", app)
    (HERE / "index.html").write_text(page)
    print("report/index.html", round(len(page) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()

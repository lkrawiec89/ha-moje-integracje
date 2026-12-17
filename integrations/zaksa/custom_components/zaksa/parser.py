"""Parsowanie danych PlusLigi i zaksa.pl oraz budowa atrybutów czujnika (bez I/O)."""
from __future__ import annotations

import datetime as dt
import re
from zoneinfo import ZoneInfo

BASE = "https://www.plusliga.pl"
TZ = ZoneInfo("Europe/Warsaw")
MATCH_LEN = 3 * 3600 + 1800  # po tylu sekundach od startu uznajemy mecz za zakończony, jeśli brak danych

PL_DAYS = ["Poniedziałek", "Wtorek", "Środa", "Czwartek", "Piątek", "Sobota", "Niedziela"]
PL_MONTHS = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca",
             "sierpnia", "września", "października", "listopada", "grudnia"]
MONTH_ABBR = {"sty": 1, "lut": 2, "mar": 3, "kwi": 4, "maj": 5, "cze": 6, "lip": 7,
              "sie": 8, "wrz": 9, "paź": 10, "lis": 11, "gru": 12}

VENUES = {
    "zaksa": "Hala Azoty, Kędzierzyn-Koźle",
    "stilon": "Arena Gorzów, Gorzów Wielkopolski",
    "resovia": "Hala Podpromie, Rzeszów",
    "aluron": "Hala Orła, Zawiercie",
    "zawiercie": "Hala Orła, Zawiercie",
    "bogdanka": "Hala Globus, Lublin",
    "lublin": "Hala Globus, Lublin",
    "projekt": "Arena Ursynów, Warszawa",
    "skra": "Hala MOSiR, Bełchatów",
    "bełchatów": "Hala MOSiR, Bełchatów",
    "barkom": "Hala Widowiskowo-Sportowa, Jastrzębie-Zdrój",
    "jastrzęb": "Hala Widowiskowo-Sportowa, Jastrzębie-Zdrój",
    "trefl": "Ergo Arena, Gdańsk/Sopot",
    "olsztyn": "Urania, Olsztyn",
    "indykpol": "Urania, Olsztyn",
    "ślepsk": "Suwałki Arena, Suwałki",
    "norwid": "Hala Częstochowa, Częstochowa",
    "częstochow": "Hala Częstochowa, Częstochowa",
    "katowice": "Spodek, Katowice",
    "chełm": "Hala Chełm, Chełm",
}


def venue_for(host):
    h = host.lower()
    for key, val in VENUES.items():
        if key in h:
            return val
    return ""


def is_zaksa(name):
    return "zaksa" in (name or "").lower()


def fmt_date(d, no_time=False):
    day = f"{PL_DAYS[d.weekday()]}, {d.day} {PL_MONTHS[d.month - 1]} {d.year}"
    return f"{day} (godzina do potwierdzenia)" if no_time else f"{day}, {d.strftime('%H:%M')}"


def short_name(name):
    return (name or "").replace("Kędzierzyn-Koźle", "").strip()


def countdown(start, now, no_time=False):
    if no_time:
        days = (start.date() - now.date()).days
        return "Dzisiaj" if days == 0 else ("Jutro" if days == 1 else f"Za {days} dni")
    sec = int((start - now).total_seconds())
    if sec <= 0:
        return "Trwa"
    days = (start.date() - now.date()).days
    h, m = sec // 3600, (sec % 3600) // 60
    if days == 0:
        return f"Dzisiaj o {start:%H:%M}" + (f" (za {h} h {m} min)" if h else f" (za {m} min)")
    if days == 1:
        return f"Jutro o {start:%H:%M}"
    if days < 7:
        return f"Za {days} dni ({PL_DAYS[start.weekday()]} {start:%H:%M})"
    return f"Za {days} dni"


def season_year(month, now):
    start_year = now.year if now.month >= 7 else now.year - 1
    return start_year if month >= 7 else start_year + 1


def parse_games(html, now):
    """Zwraca wszystkie mecze ZAKSY z games.html (cały sezon)."""
    games = []
    for part in re.split(r'(?=<section class="filterable-content)', html)[1:]:
        m = re.search(r'data-game-id="(\d+)"\s+data-game-source="(\w)"', part)
        if not m or "ZAKSA" not in part:
            continue
        gid, src = m.groups()
        names = [re.sub(r"\s+", " ", n).strip()
                 for n in re.findall(r'<div class="notranslate game-team (?:left|right)[^>]*>\s*([^<]+?)\s*</div>', part)]
        if len(names) < 2 or not any(is_zaksa(n) for n in names[:2]):
            continue
        host, guest = names[0], names[1]
        logos = [BASE + l if l.startswith("/") else l
                 for l in re.findall(r'<div class="game-logo (?:left|right)[^>]*>\s*<span><img[^>]*src="([^"]+)"', part)]
        dm = re.search(r'<div class="game-date">\s*<span>(\d{2})\.(\d{2})\.(\d{4})(?:,\s*(\d{2}):(\d{2}))?</span>', part)
        if not dm:
            continue
        d, mo, y, hh, mm = dm.groups()
        start = dt.datetime(int(y), int(mo), int(d), int(hh or 0), int(mm or 0), tzinfo=TZ)
        tv = re.search(r'<div class="game-tv"><img[^>]*title="([^"]+)"', part)
        rnd = re.search(r'<span class="game-stage">([^<]+)</span>', part)

        def val(field):
            v = re.search(rf'data-synced-games-content="{field}"[^>]*>([^<]*)<', part)
            return v.group(1).strip() if v else ""

        sets = (val("setsTeamA"), val("setsTeamB"))
        done = sets[0].isdigit() and sets[1].isdigit() and (int(sets[0]) == 3 or int(sets[1]) == 3)
        games.append({
            "key": f"{src}-{gid}", "start": start, "no_time": hh is None, "host": host, "guest": guest,
            "logo_host": logos[0] if logos else "", "logo_guest": logos[1] if len(logos) > 1 else "",
            "tv": tv.group(1).strip() if tv else "", "round": rnd.group(1).strip() if rnd else "",
            "status": "complete" if done else "planned",
            "sets": sets, "points": [], "source": "plusliga",
        })
    return games


def norm_team(name):
    n = re.sub(r"[^a-ząćęłńóśźż ]", "", (name or "").lower())
    for junk in ("jsw", "inpost", "podziemia kredowe", "steam", "energa", "neonet", "pge giek", "pge"):
        n = n.replace(junk, "")
    return n.split()[-1] if n.split() else n


def merge_schedule(pls, zk, now):
    games = list(pls)
    for z in zk:
        dup = False
        for g in pls:
            if abs((g["start"] - z["start"]).total_seconds()) < 36 * 3600 and (
                    norm_team(g["host"]) == norm_team(z["host"]) and norm_team(g["guest"]) == norm_team(z["guest"])):
                dup = True
                if g.get("no_time"):
                    g["start"], g["no_time"] = z["start"], False
                break
        if not dup and z["start"] > now - dt.timedelta(days=1):
            games.append(z)
    games.sort(key=lambda g: g["start"])
    return games


def apply_live(games, live):
    for g in games:
        d = live.get(g["key"])
        if not d:
            continue
        flags, content = d.get("flags", {}), d.get("content", {})
        if flags.get("live"):
            g["status"] = "live"
        elif flags.get("complete"):
            g["status"] = "complete"
        elif flags.get("planned"):
            g["status"] = "planned"
        g["sets"] = (str(content.get("setsTeamA", "")), str(content.get("setsTeamB", "")))
        g["points"] = [(str(content.get(f"set{i}pointsTeamA", "")), str(content.get(f"set{i}pointsTeamB", "")))
                       for i in range(1, 6)]
        g["live_flags"] = {i: (flags.get(f"set{i}Live"), flags.get(f"set{i}Complete")) for i in range(1, 6)}


def parse_table(html):
    best = {}
    for row in re.findall(r"<tr.*?</tr>", html, re.S):
        cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
        cells = [c for c in cells if c != ""]
        if len(cells) < 12 or not cells[0].isdigit():
            continue
        try:
            rec = {"poz": int(cells[0]), "druzyna": cells[1], "pkt": int(cells[2]), "rozegrane": int(cells[3]),
                   "wygrane": int(cells[4]), "przegrane": int(cells[5]),
                   "sety": f"{cells[6]}:{cells[7]}", "male_pkt": f"{cells[8]}:{cells[9]}"}
        except ValueError:
            continue
        prev = best.get(rec["druzyna"])
        if prev is None or rec["rozegrane"] > prev["rozegrane"]:
            best[rec["druzyna"]] = rec
    def ratio(r):
        w, l = (int(x) for x in r["sety"].split(":"))
        return w / l if l else float("inf")

    ranked = sorted(best.values(), key=lambda r: (-r["pkt"], -r["wygrane"], -ratio(r)))
    for i, r in enumerate(ranked, 1):
        r["poz"] = i
    return ranked


# ---------- model ----------

def zaksa_sets(g):
    a, b = g["sets"]
    try:
        a, b = int(a), int(b)
    except ValueError:
        return None
    return (a, b) if is_zaksa(g["host"]) else (b, a)


def result_view(g):
    z = zaksa_sets(g)
    won = z is not None and z[0] > z[1]
    sets_txt = ", ".join(f"{a}:{b}" for a, b in g["points"] if a not in ("", "0") or b not in ("", "0")) \
        if g["points"] else ""
    home = is_zaksa(g["host"])
    return {
        "data": g["start"].strftime("%d.%m"), "gospodarz": g["host"], "gosc": g["guest"],
        "herb_gospodarz": g["logo_host"], "herb_gosc": g["logo_guest"],
        "wynik": f"{g['sets'][0]} : {g['sets'][1]}", "sety": sets_txt,
        "wygrana": bool(won), "miejsce": "Dom" if home else "Wyjazd",
        "rywal": short_name(g["guest"] if home else g["host"]),
    }


def build(games, table, now):
    live = next((g for g in games if g["status"] == "live"), None)
    finished = [g for g in games if g["status"] == "complete"]
    # mecz bez danych o statusie, który dawno się skończył
    for g in games:
        if g["status"] == "planned" and (now - g["start"]).total_seconds() > MATCH_LEN:
            finished.append(g)
    finished = sorted({g["key"]: g for g in finished}.values(), key=lambda g: g["start"])
    upcoming = [g for g in games if g["status"] == "planned" and g not in finished and g["start"] > now - dt.timedelta(minutes=5)]
    # mecz wyznaczony na teraz, a PlusLiga jeszcze nie oznaczyła go jako live
    pending = next((g for g in upcoming if g["start"] <= now), None)
    current = live or pending
    nxt = None if current else (upcoming[0] if upcoming else None)
    future = [g for g in upcoming if g is not current and g is not nxt]

    z_row = next((r for r in table if is_zaksa(r["druzyna"])), None)
    form = "".join("W" if (zaksa_sets(g) or (0, 0))[0] > (zaksa_sets(g) or (0, 0))[1] else "P"
                   for g in finished[-5:] if zaksa_sets(g) is not None)

    def upcoming_view(g):
        home = is_zaksa(g["host"])
        return {
            "data": fmt_date(g["start"], g.get("no_time")), "data_iso": g["start"].isoformat(),
            "odliczanie": countdown(g["start"], now, g.get("no_time")),
            "rywal": short_name(g["guest"] if home else g["host"]),
            "herb_rywal": g["logo_guest"] if home else g["logo_host"],
            "miejsce": "Dom" if home else "Wyjazd", "hala": venue_for(g["host"]),
            "transmisja": g["tv"], "rozgrywki": g["round"],
        }

    attrs = {
        "status": "Na żywo" if live else ("Mecz trwa" if pending else ("Zaplanowany" if nxt else "Brak meczów")),
        "na_zywo": bool(live or pending),
        "kolejne_mecze": [upcoming_view(g) for g in future[:4]],
        "ostatnie_wyniki": [result_view(g) for g in reversed(finished[-5:])],
        "forma": form,
        "tabela": z_row or {},
        "tabela_liga": [{"poz": r["poz"], "druzyna": short_name(r["druzyna"]), "pkt": r["pkt"],
                         "rozegrane": r["rozegrane"], "zaksa": is_zaksa(r["druzyna"])} for r in table[:16]],
    }

    focus = current or nxt
    if focus:
        home = is_zaksa(focus["host"])
        attrs.update({
            "gospodarz": focus["host"], "gosc": focus["guest"],
            "herb_gospodarz": focus["logo_host"], "herb_gosc": focus["logo_guest"],
            "przeciwnik": short_name(focus["guest"] if home else focus["host"]),
            "miejsce": "Dom" if home else "Wyjazd", "hala": venue_for(focus["host"]),
            "nastepny_mecz": fmt_date(focus["start"], focus.get("no_time")), "data_iso": focus["start"].isoformat(),
            "odliczanie": countdown(focus["start"], now, focus.get("no_time")), "transmisja": focus["tv"] or "Brak danych",
            "rozgrywki": focus["round"],
        })
    if current:
        zs = zaksa_sets(current)
        attrs["wynik"] = f"{current['sets'][0] or 0} : {current['sets'][1] or 0}"
        pts = [p for p in current["points"] if p[0] not in ("", "0") or p[1] not in ("", "0")]
        attrs["sety_szczegoly"] = ", ".join(f"{a}:{b}" for a, b in pts)
        attrs["biezacy_set"] = f"{pts[-1][0]}:{pts[-1][1]}" if pts else ""
        attrs["nr_seta"] = len(pts)
        attrs["zaksa_sety"] = zs[0] if zs else 0
        attrs["rywal_sety"] = zs[1] if zs else 0
        state = f"Na żywo: ZAKSA {zs[0]}:{zs[1]}" if (live and zs) else ("Na żywo" if live else "Mecz trwa")
    elif nxt:
        state = f"{short_name(attrs['przeciwnik'])} — {attrs['odliczanie']}"[:250]
    else:
        state = "Brak zaplanowanych meczów"
    if finished:
        attrs["ostatni_mecz"] = " ".join([result_view(finished[-1])[k] for k in ("data", "rywal", "wynik")])
    return state, attrs, bool(current), focus


def near_window(games, now):
    for g in games:
        d = (g["start"] - now).total_seconds()
        if g["status"] == "live" or -MATCH_LEN <= d <= 45 * 60:
            return True
    return False


def parse_zaksa_pl(events):
    """Terminarz z zaksa.pl (wpisy wp-json): uzupełnia mecze, których PlusLiga jeszcze nie ma."""
    out = []
    for ev in events:
        title = ev.get("title", {}).get("rendered", "")
        m = re.match(r"^(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2}):\d{2}\s+(.*?)\s+vs\.?\s+(.*)$", title)
        if not m:
            continue
        d, t, a, b = m.groups()
        start = dt.datetime.strptime(f"{d} {t}", "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
        out.append({"key": f"z-{ev.get('id')}", "start": start, "host": a.strip(), "guest": b.strip(),
                    "logo_host": "", "logo_guest": "", "tv": "", "round": "", "status": "planned",
                    "sets": ("", ""), "points": [], "source": "zaksa.pl"})
    return out

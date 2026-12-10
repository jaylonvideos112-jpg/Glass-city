"""Sign names for real businesses in the photoreal map.

sign_name(real, category) -> the in-game sign text, or None when the owner still has to pick one.
Order: source_data/name_picks.json picks (owner's one-by-one picks win) -> sign_pool.json 'chains' (his November names
for chains) -> rule swaps (Ohio -> Glassilion, real town names -> game names, place_names.json) -> a November name
from the category pool, picked by a stable hash of the real name (owner, 2026-12-09: "Keep all the names for the signs").

usage: python3 tools/photoreal/sign_name.py SURVEY.json   (prints coverage and the names still unpicked)
"""
import json, os, re, sys, zlib
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "source_data")
PICKS = {k.lower(): v for k, v in json.load(open(os.path.join(SRC, "name_picks.json")))["picks"].items()}
POOL = json.load(open(os.path.join(SRC, "sign_pool.json")))
CHAINS = {k.lower(): v for k, v in POOL["chains"].items()}
TOWNS = {k: v for k, v in json.load(open(os.path.join(SRC, "place_names.json"))).items() if not k.startswith("_")}
TOWNS["Ohio"] = "Glassilion"
BRANDS = [("Mercy Health", "Mercer Health"), ("ProMedica", "MediPro"), ("Promedica", "MediPro"), ("Mercy", "Mercer"),
          ("Tony Packo's", "Tommy Paprika's"), ("Packo's", "Tommy Paprika's"), ("Park Inn", "Bark Inn"),
          ("Toledo Blade", "Glass City Razor"), ("Avis", "Lease-It-Easy"), ("Toledo Zoo", "Glass City Zoo")]   # from the owner's picks
try:                                              # car makes: the fleet's parody makes (toledo_fleet.json, owner-named)
    BRANDS += sorted({(v["make"], v["parody_make"]) for v in json.load(open(os.path.join(SRC, "toledo_fleet.json")))["vehicles"]
                      if v.get("make") and v.get("parody_make")}, key=lambda t: -len(t[0]))
except Exception:
    pass
MAKES = [b for b, _ in BRANDS[10:]]
# hotel and other national brands that only show up with a town after them: the owner picks these
CHAIN_WORDS = ("Holiday Inn", "Radisson", "Renaissance", "Red Roof", "Americas Best Value", "TownePlace", "Wingate", "Wyndham",
               "Hilton", "Marriott", "Comfort Suites", "La Quinta", "Motel 6", "Super 8", "Baymont")
GENERIC = re.compile(r"^(band room|choir room|weight room|cafeteria|leasing office|east lab|west lab|.* room)$", re.I)


def swap_places(name):
    out = name
    for real, game in sorted(TOWNS.items(), key=lambda kv: -len(kv[0])):
        out = re.sub(r"\b%s\b" % re.escape(real), game, out)
    return out if out != name else None


_BANK = open(os.path.join(SRC, "name_bank.txt")).read().split("\n")
SURNAMES, CRAFTY = _BANK[0].split(), _BANK[2].split()
# owner, 2026-12-10: a local shop with no pool name keeps its trade words, and the person's or brand's own name in it is
# swapped from the street-name bank ("Brodie Optometry" -> "Ashby Optometry"); purely descriptive names stay
PERSON = set("""Alice Anderson Bard Bassett Bella Bentley Boyd Brodie Bruce Butz Cliff Coleman Collingwood Cooper Cory David
Doane Dustin Georgette Graber Josey Keyes Kime Louise Maddie May Meyers Modene Rick Ritter Rodgers Rowe Salgau Sarah Scott Shay
Sheri Talbot Smith Roberts Sylvan Shoreland Northgate Frogtown Ace Yark Baumann Dunn Grogan Brondes Ruff Taylor Kistler Mathews Thayer""".split())
BRANDWORD = set("""All-Phase Beltone Braniacs Buckeye Crave Interrupt Lifecare Nemsys QuikFix RiverFront Rocket Samitary Spacebar
Tin-Man TitleMax Upside Vault Towers Miracle Sunshine Carpe Diem Oza OZA""".split())
ACRO = re.compile(r"^(?:[A-Z]{2,4}|[A-Z]&[A-Z]|LBs)$")


def local_swap(real):
    h = zlib.crc32(real.lower().encode()); n = [0]
    def rep(m):
        n[0] += 1
        w = m.group(0); base, poss = (w[:-2], "'s") if w.endswith("'s") or w.endswith("\u2019s") else (w, "")
        parts = base.split("-")
        if parts[0] in PERSON:
            sn = SURNAMES[(h + 97 * n[0]) % len(SURNAMES)]
            return sn + ("'" if poss and sn.endswith("s") else poss)
        if base in BRANDWORD: return CRAFTY[(h + 97 * n[0]) % len(CRAFTY)] + poss
        if ACRO.match(base) and base not in ("ENT", "MBA", "HVAC", "PT", "LTD", "Inc"): return "".join(chr(65 + (h >> (5 * i)) % 26) for i in range(len(base))) + poss
        return w
    out = re.sub(r"[A-Za-z][A-Za-z&-]*(?:['\u2019]s)?", rep, real)
    return out


def sign_name(real, category=None, cuisine=None, chain=False):
    k = real.strip().lower().replace("’", "'")
    if GENERIC.match(real.strip()): return real            # a room name, not a business sign
    if k in PICKS: return PICKS[k]
    if k in CHAINS: return CHAINS[k]
    for ck, cv in CHAINS.items():                 # "Speedway #1234", "KeyBank - Westgate"
        if k.startswith(ck + " ") or k.startswith(ck + " -") or k.startswith(ck + " #"): return cv
    for cw in CHAIN_WORDS:
        if cw.lower() in k: return None
    if (category in ("shop:car", "shop:motorcycle") or any(re.search(r"\b%s\b" % re.escape(m_), real) for m_ in MAKES)) and not chain:     # dealers: the owner's own dealer names (2026-12-10:
        return POOL["pools"]["shop:car"][zlib.crc32(k.encode()) % len(POOL["pools"]["shop:car"])]  # "Use names I already gave you")
    out = real
    for bk, bv in BRANDS:                         # brand inside a longer name: "ProMedica Bay Park Hospital"
        out = re.sub(r"\b%s\b" % re.escape(bk), bv, out)
    out = swap_places(out) or out
    if out != real: return local_swap(out)
    if chain: return None                         # a chain: the owner picks it
    pool = POOL["cuisine"].get((cuisine or "").split(";")[0]) if category in ("amenity:restaurant", "amenity:fast_food", "amenity:cafe") else None
    pool = pool or POOL["pools"].get(category or "")
    if pool: return pool[zlib.crc32(k.encode()) % len(pool)]
    return local_swap(real)


if __name__ == "__main__":
    S = json.load(open(sys.argv[1]))
    miss = [v for v in S if not sign_name(v["name"], v.get("cat"), v.get("cuisine"), v.get("count", 1) >= 3 or v.get("brand", False))]
    print("businesses", len(S), "named", len(S) - len(miss), "still to pick", len(miss))
    json.dump(miss, open("/tmp/sign_unpicked.json", "w"), indent=0)
    for v in miss[:400]: print("  %-40s %s" % (v["name"], v.get("cat")))

#!/usr/bin/env python3
"""Bouwt boeken/index.html: één zelfstandig bestand (data + covers ingebakken),
zodat het ook lokaal op de telefoon werkt (file://, zonder server).

Gebruik:  python3 boeken/build.py

- Nederland: top 10 van De Bestseller 60 (live opgehaald, hergebruikt toptien/update.py).
- Wereldwijd: boeken/wereld.json (handmatig bij te werken; lijst + Nederlandse samenvatting).
  Covers voor de wereldlijst komen van Open Library (op ISBN).
Cijfers en extra omschrijvingen haalt de pagina zelf live op (Google Books + Open Library).

Vereist: Python 3 + Pillow.
"""
import base64, datetime, io, json, os, sys, tempfile, urllib.parse

sys.dont_write_bytecode = True  # geen __pycache__ in toptien/ achterlaten

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "toptien"))
import update  # noqa: E402  (toptien/update.py: get, save_img, bestseller)
from PIL import Image  # noqa: E402


def data_uri(path, width=240):
    """Verklein naar `width` px breed en geef een base64 data-URI terug."""
    try:
        im = Image.open(path).convert("RGB")
    except Exception:
        return ""
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=78, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def ol_cover(isbn, path):
    """Cover via Open Library: eerst direct op ISBN, anders via de zoek-API (cover_i)."""
    if update.save_img(f"https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg?default=false", path, 440):
        return True
    try:
        d = json.loads(update.get("https://openlibrary.org/search.json?" + urllib.parse.urlencode(
            dict(isbn=isbn, limit=1, fields="cover_i"))))
        cid = d["docs"][0].get("cover_i") if d.get("docs") else None
    except Exception:
        cid = None
    return bool(cid and update.save_img(f"https://covers.openlibrary.org/b/id/{cid}-L.jpg", path, 440))


def main():
    tmp = tempfile.mkdtemp(prefix="boeken-")
    week, items = update.bestseller(tmp, n=10)
    nl = []
    for x in items:
        if not x.get("img") and x.get("isbn"):
            rel = f"img/book-{x['r']:02d}.jpg"
            if ol_cover(x["isbn"], os.path.join(tmp, rel)):
                x["img"] = rel
        x["img"] = data_uri(os.path.join(tmp, x["img"])) if x.get("img") else ""
        nl.append(x)

    with open(os.path.join(HERE, "wereld.json"), encoding="utf8") as f:
        world = json.load(f)
    for x in world["items"]:
        p = os.path.join(tmp, f"w-{x['r']:02d}.jpg")
        x["img"] = data_uri(p) if x.get("isbn") and ol_cover(x["isbn"], p) else ""

    data = dict(updated=datetime.date.today().isoformat(),
                nl=dict(week=week, bron="De Bestseller 60 (CPNB)", items=nl),
                world=dict(week=world["week"], bron=world["bron"], items=world["items"]))
    with open(os.path.join(HERE, "template.html"), encoding="utf8") as f:
        page = f.read()
    js = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    page = page.replace("/*DATA*/null", js)
    with open(os.path.join(HERE, "index.html"), "w", encoding="utf8") as f:
        f.write(page)
    miss = [x["t"] for x in nl + world["items"] if not x["img"]]
    print(f"NL {week}: {len(nl)} boeken · Wereld {world['week']}: {len(world['items'])} boeken")
    print(f"index.html: {len(page)//1024} kB" + (f" · zonder cover (pagina zoekt live): {', '.join(miss)}" if miss else ""))


if __name__ == "__main__":
    main()

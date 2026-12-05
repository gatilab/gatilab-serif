"""Render the two-family proof locally. The fonts are embedded in the print PDF."""

from base64 import b64encode
from pathlib import Path
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
sans = root.parent / "gatilab-sans/dist/web"
serif = root / "dist/web"
faces = []
for family, folder in [("Gatilab Serif", serif), ("Gatilab Sans", sans)]:
    for name, style in [("Variable", "normal"), ("Italic-Variable", "italic")]:
        f = folder / (family.replace(" ", "") + "-" + name + ".woff2")
        data = b64encode(f.read_bytes()).decode("ascii")
        faces.append(
            f'@font-face{{font-family:"{family}";font-weight:300 900;font-style:{style};src:url(data:font/woff2;base64,{data}) format("woff2")}}'
        )
with ZipFile(root / "dist/Gatilab-Serif-0.100.zip") as previous:
    for name, slant in [("Variable", "normal"), ("Italic-Variable", "italic")]:
        data = b64encode(previous.read("web/GatilabSerif-" + name + ".woff2")).decode(
            "ascii"
        )
        faces.append(
            f'@font-face{{font-family:"Earlier";font-weight:300 900;font-style:{slant};src:url(data:font/woff2;base64,{data}) format("woff2")}}'
        )

style = """
@page{size:A4;margin:0}*{box-sizing:border-box}html,body{margin:0;background:#ede9dd;color:#222a27;font-synthesis:none;font-kerning:normal;-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{font-family:"Gatilab Serif",serif}h1,h2,h3,p,figure{margin:0}
.sheet{width:210mm;height:297mm;background:#faf7ec;padding:13mm 14mm 12mm;display:flex;flex-direction:column;break-after:page}.sheet:last-child{break-after:auto}
.running,footer,.small,.caption,.colhead,.weight-label{font-family:"Gatilab Sans",sans-serif}.running,footer{display:flex;justify-content:space-between;align-items:baseline;border-bottom:1px solid #89908a;font-size:13px;font-weight:540;padding-bottom:8px}
footer{margin-top:auto;border-top:1px solid #89908a;border-bottom:0;padding:9px 0 0;color:#424d47;font-size:12px}
h1{font-size:95px;line-height:1.03;font-weight:630;margin-top:24px}.subtitle{font-style:italic;font-weight:430;font-size:31px;color:#8a402d;margin-top:2px}
.poster{display:flex;align-items:center;justify-content:space-around;gap:12px;background:#27483e;color:#f6e5bb;margin:25px 0 28px;padding:19px 15px 14px;min-height:205px}.poster span,.poster i{font-size:115px;line-height:1.2}.poster span{font-weight:720}.poster i{font-weight:400}
.caption,.small{color:#4d5a50;font-size:12px;font-weight:570;line-height:1.4}.article h2{font:760 40px/1.08 "Gatilab Sans",sans-serif;margin:6px 0 10px}.article p{font-size:20px;line-height:1.47;max-width:55ch;margin-top:9px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:24px;border-top:1px solid #aaa99a;padding-top:14px;margin-top:23px}.pair strong,.pair i{display:block;font-size:36px;line-height:1.24;font-weight:400}.sans{font-family:"Gatilab Sans",sans-serif}
h2{font-size:50px;line-height:1.07;font-weight:670;margin-top:20px}.intro{font-size:18px;line-height:1.4;margin:8px 0 20px}.row{display:grid;grid-template-columns:90px 1fr 1fr;gap:12px;border-bottom:1px solid #c5c1b2;align-items:baseline;padding:5px 0}.row span,.row i{font-size:34px;font-weight:var(--w);line-height:1.22}.weight-label b,.weight-label small{display:block;font-size:11px}.weight-label small{color:#556057}.colhead{font-size:12px;color:#565d54}
.alts{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin:22px 0 14px}.alts figure{padding:9px 15px;background:#eee7d6}.alts .word{font-size:39px;font-weight:530;line-height:1.25}.alts figcaption{margin-top:4px}
.scripts{font-size:22px;line-height:1.4;margin-top:4px}.last{font-size:14px;line-height:1.38;margin-top:13px}
.compare-head{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:26px}.compare-head b{background:#25453a;color:#f5ebd1;padding:10px 13px;font:580 16px "Gatilab Sans"}.compare-head b:first-child{background:#e6e2d5;color:#222a27}
.comprow{display:grid;grid-template-columns:1fr 1fr;gap:20px;border-bottom:1px solid #bab8a9;padding:6px 0 12px}.comprow div{white-space:nowrap;line-height:1.18}.comprow div:first-child{font-family:Earlier}.complabel{margin-top:14px}
.comparetext{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:7px;font-size:18px;line-height:1.38}.comparetext p:first-child{font-family:Earlier}
"""
labels = ["Light", "Regular", "Medium", "SemiBold", "Bold", "ExtraBold", "Black"]
rows = "".join(
    f'<div class="row" style="--w:{w}"><div class="weight-label"><b>{w}</b><small>{l}</small></div><span>Reading</span><i>Reading</i></div>'
    for w, l in zip(range(300, 901, 100), labels)
)
doc = (
    """<!doctype html><html lang="en"><meta charset="utf-8"><title>Gatilab Serif — companion specimen</title><style>"""
    + "".join(faces)
    + style
    + """</style>
<section class="sheet"><header class="running"><span>Gatilab Type</span><span>Companion specimen · 0.200</span></header><h1>Gatilab Serif</h1>
<p class="subtitle">Upright &amp; italic, Light to Black.</p>
<div class="poster"><span>Qe</span><i>gr</i><span style="font-weight:350">Co</span></div>
<div class="article"><span class="small">Gatilab Sans heading · Gatilab Serif text</span><h2>Along the Strandline</h2>
<p>At low tide, a line of shells and seaweed curves across the sand. From the harbour wall it looks like a pencil stroke. Down on the beach, every few steps bring a change of colour.</p>
<p>On a sketchbook page headed <em>Things the sea left behind</em>, there is room for three small drawings. A ribbon of seaweed, two pieces of sea glass and a white spiral shell the size of a shirt button.</p></div>
<div class="pair"><div><div class="caption">Gatilab Sans · 400</div><strong class="sans">Agate R 27</strong><i class="sans">Along the shore</i></div><div><div class="caption">Gatilab Serif · 400</div><strong>Agate R 27</strong><i>Along the shore</i></div></div>
<footer><span>Gatilab Serif + Gatilab Sans</span><span>1 / 3</span></footer></section>
<section class="sheet"><header class="running"><span>Gatilab Type</span><span>Gatilab Serif · 0.200</span></header><h2>Weights &amp; letterforms</h2><p class="intro">The same word in seven named weights. Both faces also support values between these stops.</p>
<div class="row colhead"><b>Weight</b><b>Upright</b><b>Italic</b></div>"""
    + rows
    + """<div class="alts"><figure><div class="word">g ğ ģ <i>g</i></div><figcaption class="caption">Single-storey g · default</figcaption></figure><figure><div class="word" style="font-feature-settings:'ss03'">g ğ ģ <i>g</i></div><figcaption class="caption">Double-storey g · ss03</figcaption></figure></div>
<div class="small">Text figures, fractions &amp; accents</div><div class="scripts"><span style="font-variant-numeric:oldstyle-nums">0123456789</span> &nbsp; <span style="font-variant-numeric:diagonal-fractions">1/2 3/4</span> &nbsp; Łódź · São Tomé · Ānanda</div>
<div class="scripts">Αλφάβητο · Вечерний свет</div>
<p class="last">Gatilab’s single-storey g, cut-leg R and faceted dots sit beside round bowls and rising crossbars. The text design is adapted from Adobe’s Source Serif 4 and distributed under the SIL Open Font License 1.1.</p>
<footer><span>Gatilab Serif</span><span>2 / 3</span></footer></section></html>"""
)
examples = [
    ("Round and tail · 500", "Qe", 100, 500, "normal"),
    ("Open strokes · 400", "Gorge", 52, 400, "normal"),
    ("Cursive forms · 550", "A quiet arc", 43, 550, "italic"),
    ("Counters at Black · 900", "Good paper", 37, 900, "normal"),
]
comparison = '<section class="sheet" id="compare"><header class="running"><span>Gatilab Type</span><span>Drawing comparison</span></header><h2>Rounds &amp; terminals</h2><p class="intro">Compare the tail of the Q, the eye of the e and the pen-cut endings on the r and c. Each pair uses the same size, weight and spacing.</p><div class="compare-head"><b>0.100</b><b>0.200</b></div>'
for label, text, size, weight, slant in examples:
    comparison += f'<div class="small complabel">{label}</div><div class="comprow" style="font-size:{size}px;font-weight:{weight};font-style:{slant}"><div>{text}</div><div>{text}</div></div>'
phrase = "<p>The tide uncovers a crescent of sand. On the wet stones, a single green frond curls into the shape of a question mark.</p>"
comparison += (
    '<div class="small complabel">Reading size · 400</div><div class="comparetext">'
    + phrase
    + phrase
    + "</div><footer><span>Gatilab Serif</span><span>3 / 3</span></footer></section>"
)
doc = doc.replace("</html>", comparison + "</html>")
with sync_playwright() as pw:
    b = pw.chromium.launch()
    page = b.new_page(viewport={"width": 794, "height": 1123}, device_scale_factor=1.5)
    page.set_content(doc)
    page.evaluate("document.fonts.ready")
    for section in page.locator(".sheet").all():
        assert section.evaluate("e=>e.scrollHeight<=e.clientHeight+1")
    client = page.context.new_cdp_session(page)
    client.send("DOM.enable")
    client.send("CSS.enable")
    node = client.send("DOM.getDocument")["root"]["nodeId"]
    for selector, family in [
        ("h1", "Gatilab Serif"),
        (".subtitle", "Gatilab Serif"),
        (".article h2", "Gatilab Sans"),
        (".article em", "Gatilab Serif"),
    ]:
        child = client.send(
            "DOM.querySelector", {"nodeId": node, "selector": selector}
        )["nodeId"]
        rendered = client.send("CSS.getPlatformFontsForNode", {"nodeId": child})[
            "fonts"
        ]
        assert rendered and all(
            f["familyName"] == family and f["isCustomFont"] for f in rendered
        ), (selector, rendered)
    page.locator(".sheet").first.screenshot(
        path=root / "proof/Gatilab-Serif-Pairing.png"
    )
    page.locator("#compare").screenshot(
        path=root / "proof/Gatilab-Serif-0.100-vs-0.200.png"
    )
    page.pdf(
        path=root / "proof/Gatilab-Serif-Specimen.pdf",
        print_background=True,
        prefer_css_page_size=True,
    )
    b.close()

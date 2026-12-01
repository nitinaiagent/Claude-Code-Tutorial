"""AI Agent Café brand PDF builder.
Usage: python brand_pdf.py content.html "Document Title" "Eyebrow · Subtitle line" out_basename
Writes out_basename_light.pdf and out_basename_dark.pdf.
"""
import sys, base64, io, asyncio
from pathlib import Path
from bs4 import BeautifulSoup
from PIL import Image
from pygments import highlight
from pygments.lexers import PythonLexer, get_lexer_by_name
from pygments.formatters import HtmlFormatter
from playwright.async_api import async_playwright
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.pagesizes import A4
import cairosvg

HERE = Path(__file__).parent
src, TITLE, TAGLINE, OUT = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
AUTHOR_ROLE = "Founder, AI Agent Café · Instructor, Agentic AI Bootcamp"
U = "utf-8"

if not (HERE/"logo_2048.png").exists():
    cairosvg.svg2png(url=str(HERE/"logo.svg"), write_to=str(HERE/"logo_2048.png"), output_width=2048)
def logo_uri(w):
    im = Image.open(HERE/"logo_2048.png"); im = im.resize((w, round(w*im.height/im.width)), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "PNG", optimize=True); return "data:image/png;base64,"+base64.b64encode(b.getvalue()).decode()
LOGO_SM, LOGO_LG = logo_uri(220), logo_uri(900)

F = HERE/"node_modules/@fontsource"; faces=[]
for fam,pkg,ws,it in [("Plex Sans","ibm-plex-sans",[400,500,600],True),("Plex Mono","ibm-plex-mono",[400,500],False),("Bricolage","bricolage-grotesque",[500,700],False)]:
    for sub in ("latin","latin-ext"):
        for w in ws:
            for st in (["normal","italic"] if it else ["normal"]):
                p=F/pkg/"files"/f"{pkg}-{sub}-{w}-{st}.woff2"
                if p.exists(): faces.append(f"@font-face{{font-family:'{fam}';src:url('{p.as_uri()}') format('woff2');font-weight:{w};font-style:{st};}}")
FONT_CSS="\n".join(faces)

src_path = Path(src).resolve()
soup = BeautifulSoup(src_path.read_text(encoding=U), "html.parser")
# make relative image paths absolute file URIs
for img in soup.select("img[src]"):
    s = img["src"]
    if not s.startswith(("data:", "http", "file:")):
        img["src"] = (src_path.parent / s).resolve().as_uri()
fmt = HtmlFormatter(nowrap=True)
for code in soup.select("pre > code"):
    cls=" ".join(code.get("class",[])); lang=cls.replace("language-","").strip() or "python"
    try: lx=get_lexer_by_name(lang)
    except Exception: lx=PythonLexer()
    t=code.get_text(); code.clear(); code.append(BeautifulSoup(highlight(t,lx,fmt),"html.parser"))
def _toc_title(h2):
    h = BeautifulSoup(str(h2), "html.parser")
    for x in h.select(".num, .lvlbadge"): x.decompose()
    return h.get_text(" ", strip=True)
toc = [_toc_title(s.select_one("h2")) for s in soup.select("section[id]")]
toc_html = "".join(f'<li><span class="n">{i+1:02d}</span><span class="t">{t}</span></li>' for i,t in enumerate(toc))
cover = f"""<div class="cover"><img class="cover-logo" src="{LOGO_LG}"><div class="cover-brand">AI Agent Café</div><div class="gradbar"></div>
<div class="eyebrow">{TAGLINE}</div><h1>{TITLE}</h1>
<div class="author"><div class="who">Nitin Monga</div><div class="role">{AUTHOR_ROLE}</div></div></div>
""" + (f'<div class="contents"><div class="eyebrow">Contents</div><h2 class="contents-h">What this covers</h2><ol class="toc">{toc_html}</ol></div>' if len(toc)>2 else "")

CSS = (HERE/"theme.css").read_text(encoding=U)
DARK_CSS = (HERE/"theme_dark.css").read_text(encoding=U)
GRAD="linear-gradient(90deg,#FE7813,#D04881 35%,#8863FC 65%,#51A7FD)"
THEMES={"light":dict(css="",page="#FFFFFF",ink="#1A1514",muted="#6E6461",faint="#A39A96"),
        "dark":dict(css=DARK_CSS,page="#141010",ink="#F4EEEB",muted="#B3A8A3",faint="#8A7F7A")}
def header(t): return f"""<div style="width:100%;padding:0 22mm;font-family:'DejaVu Sans',sans-serif;-webkit-print-color-adjust:exact;">
<div style="display:flex;align-items:center;justify-content:space-between;padding-top:8mm;padding-bottom:3mm;">
<div style="display:flex;align-items:center;gap:8px;"><img src="{LOGO_SM}" style="height:9mm;width:auto;">
<span style="font-size:11px;font-weight:bold;color:{t['ink']};letter-spacing:.3px;">AI Agent Café</span></div>
<span style="font-size:8.5px;color:{t['faint']};letter-spacing:.8px;text-transform:uppercase;">{TITLE}</span></div>
<div style="height:1.5px;background:{GRAD};"></div></div>"""
def footer(t): return f"""<div style="width:100%;padding:0 22mm 6mm;font-family:'DejaVu Sans',sans-serif;-webkit-print-color-adjust:exact;">
<div style="height:1.5px;background:{GRAD};margin-bottom:3mm;opacity:.9;"></div>
<div style="display:flex;justify-content:space-between;align-items:center;font-size:10.5px;color:{t['muted']};">
<span><b style="color:{t['ink']};font-size:11.5px;">Nitin Monga</b> &nbsp;·&nbsp; Founder, AI Agent Café &nbsp;·&nbsp; Agentic AI Bootcamp &nbsp;·&nbsp; aiagentcafe.com</span>
<span style="color:{t['faint']};"><span class="pageNumber"></span> / <span class="totalPages"></span></span></div></div>"""

async def render(name,t):
    html=f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{TITLE}</title><style>{FONT_CSS}{CSS}{t['css']}</style></head><body>{cover}{soup}</body></html>"
    hp=HERE/f"_print_{name}.html"; hp.write_text(html, encoding=U)
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page()
        await pg.goto(hp.as_uri(),wait_until="load"); await pg.evaluate("document.fonts.ready")
        raw=HERE/f"_raw_{name}.pdf"
        await pg.pdf(path=str(raw),format="A4",print_background=True,display_header_footer=True,
                     header_template=header(t),footer_template=footer(t),prefer_css_page_size=True)
        await b.close()
    bgp=HERE/f"_bg_{name}.pdf"; c=rl_canvas.Canvas(str(bgp),pagesize=A4); c.setFillColor(t["page"]); c.rect(0,0,*A4,stroke=0,fill=1); c.save()
    w=PdfWriter()
    for page in PdfReader(str(raw)).pages:
        bg=w.add_page(PdfReader(str(bgp)).pages[0]); bg.merge_page(page)
    w.add_metadata({"/Title":TITLE,"/Author":"Nitin Monga, AI Agent Café"})
    with open(f"{OUT}_{name}.pdf","wb") as f: w.write(f)
for n,t in THEMES.items(): asyncio.run(render(n,t))
print("wrote", f"{OUT}_light.pdf", f"{OUT}_dark.pdf")

# Claude Code: The Complete Tutorial — AI Agent Café

| File | What it is |
|---|---|
| `Claude_Code_Complete_Tutorial_light.pdf` / `_dark.pdf` | Main brand-template tutorial (43 pages, 13 sections, 11 diagrams) |
| `Claude_Code_Cheat_Sheet_light.pdf` / `_dark.pdf` | Standalone printable cheat sheet |
| `claude_code_tutorial.ipynb` | Jupyter notebook: theory + embedded diagrams + runnable code (already executed) |
| `claude_code_tutorial.py` | Companion CLI: `simulate`, `permissions`, `context`, `scaffold`, `lab --check`, `headless`, `sdk-demo`, `cheatsheet`, `quiz` |
| `claude_code_overview.excalidraw` | Editable one-page overview (open at excalidraw.com → Open) |
| `claude_code_overview.png` | One-page overview image (3600×2524) |
| `images/` | All diagrams (PNG + SVG) |
| `src/` | Sources: `content.html`, `diagrams.py`, `overview.py`, `build_notebook.py` |
| `brand/` | Brand builder (`brand_pdf.py`, themes, logo, fonts) |

## Rebuild
```
python src/diagrams.py
python src/overview.py
python brand/brand_pdf.py src/content.html "Claude Code: The Complete Tutorial" "Beginner → Advanced · Theory, code, case studies, cheat sheet" Claude_Code_Complete_Tutorial
python src/build_notebook.py
```

"""Copy data/experiments.json and its CSVs into index.html as a built-in fallback.

The page reads data/ first. If it can't (opened from disk, or data/ not uploaded),
it shows these built-in surveys instead, so it never comes up empty.

    python3 tools/embed_builtin.py
"""
import json, re
from pathlib import Path

root = Path(__file__).resolve().parent.parent
man = json.loads((root / "data/experiments.json").read_text())
for e in man["experiments"]:
    e["csv"] = (root / e["file"]).read_text()
blob = json.dumps(man, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
html = (root / "index.html").read_text()
block = f'<script type="application/json" id="builtin">{blob}</script>'
if 'id="builtin"' in html:
    html = re.sub(r'<script type="application/json" id="builtin">.*?</script>', lambda m: block, html, count=1, flags=re.S)
else:
    html = html.replace('<!-- Gaussian process', block + '\n\n<!-- Gaussian process', 1)
(root / "index.html").write_text(html)
print("embedded", len(man["experiments"]), "surveys,", len(blob) // 1024, "KB")

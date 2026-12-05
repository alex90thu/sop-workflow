"""Render the publication figure from replayed node tables and the Fig. 3b reference."""
from pathlib import Path
import csv, sys, io, re, subprocess, os
from itertools import groupby
from xml.etree import ElementTree as ET
from pypdf import PdfReader, PdfWriter, Transformation
here = Path(__file__).resolve().parent
d = Path(os.environ.get('SATO_OUTPUT', here / 'results'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family': 'Arial', 'font.size': 8, 'svg.fonttype': 'none', 'pdf.fonttype': 42})
fig, axes = plt.subplots(2, 2, figsize=(6.8, 4.55))
fig.subplots_adjust(left=0.09, right=0.98, top=0.93, bottom=0.11, wspace=0.25, hspace=0.65)
models = ['deepseek-chat', 'deepseek-reasoner', 'qwen3.8-27b']
names = ['DeepSeek Chat', 'DeepSeek Reasoner', 'Qwen3.8-27B']
with (here / 'reference.csv').open(encoding='utf-8-sig') as f:
    series = [list(map(int, [r['labor_min'] for r in csv.DictReader(f)]))]
for ax, model, name, panel in zip(axes.flat, models, names, 'bcd'):
    totals = [0] * 5
    with (d / (model + '-nodes.csv')).open(encoding='utf-8-sig') as f:
        for (day, batch, t), it in groupby(csv.DictReader(f), lambda r: (int(r['day']), r['batch'], r['segment'])):
            rows = list(it)
            lo = int(rows[0]['start_min']) / 60
            hi = int(rows[-1]['end_min']) / 60
            totals[day - 1] += sum((int(r['labor_min']) for r in rows))
            ax.barh(day, hi - lo, left=lo, height=0.68, color={'A': '#51527b', 'B': '#909dbd', 'C': '#decdd8'}[batch[0]], edgecolor='white', linewidth=0.5)
            ax.text((lo + hi) / 2, day, batch + {'H': 'a', 'T': 'b'}.get(t, ''), ha='center', va='center', fontsize=8, color='white' if batch[0] == 'A' else '#232331')
    series.append(totals)
    ax.set(xlim=(0, 9), xticks=[0, 2, 4, 6, 8, 9], yticks=range(1, 6), yticklabels=['Mon', 'Tue', 'Wed', 'Thu', 'Fri'], xlabel='Hours from shift start', title=name)
    ax.invert_yaxis()
for panel, ax in zip('bcde', axes.flat):
    ax.text(-0.16, 1.1, panel, transform=ax.transAxes, weight='bold', fontsize=10)
    ax.spines[['right', 'top']].set_visible(False)
ax = axes.flat[-1]
with (d / 'daily_labor.csv').open('w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['schedule','Mon_min','Tue_min','Wed_min','Thu_min','Fri_min','week_min'])
    for name, values in zip(['Figure 3b'] + names, series):
        writer.writerow([name, *values, sum(values)])
for i, (name, vals, color, marker) in enumerate(zip(['Fig. 3b'] + names, series, ['#262638', '#676799', '#aa6672', '#659790'], ['s', 'o', '^', 'D'])):
    ax.plot([k + (i - 1.5) * 0.045 for k in range(5)], [v / 60 for v in vals], color=color, marker=marker, markersize=3, linewidth=0.9, label=name)
ax.set(xticks=range(5), xticklabels=['Mon', 'Tue', 'Wed', 'Thu', 'Fri'], ylabel='Hands-on labor (h)', ylim=(6.8, 9.1), yticks=[7, 8, 9])
ax.legend(ncol=2, loc='upper center', bbox_to_anchor=(0.5, 1.4), frameon=False, fontsize=8, columnspacing=0.6)
from tempfile import TemporaryDirectory
with TemporaryDirectory(dir=d) as tmp:
    p = Path(tmp) / 'b'
    for ext in ['svg', 'pdf', 'png']:
        fig.savefig(p.with_suffix('.' + ext), dpi=240)
    a = Path(os.environ.get('SATO_LINEAGE', here / 'lineage'))
    pages = [PdfReader(t.with_suffix('.pdf')).pages[0] for t in (a, p)]
    w, h = map(float, [pages[0].mediabox.width, pages[0].mediabox.height])
    bh = float(pages[1].mediabox.height)
    from reportlab.pdfgen.canvas import Canvas
    buf = io.BytesIO()
    can = Canvas(buf, pagesize=(w, h + bh))
    can.setFont('Helvetica-Bold', 10)
    can.drawString(9, h + bh - 13, 'a')
    can.save()
    buf.seek(0)
    wr = PdfWriter()
    page = wr.add_blank_page(width=w, height=h + bh)
    page.merge_transformed_page(pages[0], Transformation().translate(0, bh))
    page.merge_page(pages[1])
    page.merge_page(PdfReader(buf).pages[0])
    wr.write(d / 'Figure_4.pdf')
    ns = 'http://www.w3.org/2000/svg'
    ET.register_namespace('', ns)
    root = ET.Element('{%s}svg' % ns, {'width': f'{w}pt', 'height': f'{h + bh}pt', 'viewBox': f'0 0 {w} {h + bh}'})
    for idx, (t, y) in enumerate([(a, 0), (p, h)]):
        sub = ET.parse(t.with_suffix('.svg')).getroot()
        ids = {e.get('id'): f"p{idx}_{e.get('id')}" for e in sub.iter() if e.get('id')}
        for e in sub.iter():
            for k, s in list(e.attrib.items()):
                if k == 'id':
                    e.set(k, ids[s])
                elif s.startswith('#') and s[1:] in ids:
                    e.set(k, '#' + ids[s[1:]])
                else:
                    e.set(k, re.sub('url\\(#([^)]+)\\)', lambda m: 'url(#' + ids.get(m[1], m[1]) + ')', s))
        g = ET.SubElement(root, '{%s}g' % ns, transform=f'translate(0 {y})')
        g.extend(sub)
    ET.SubElement(root, '{%s}text' % ns, x='9', y='13', style='font: bold 10px Arial').text = 'a'
    ET.ElementTree(root).write(d / 'Figure_4.svg', encoding='utf-8', xml_declaration=True)
subprocess.run(['pdftoppm', '-png', '-singlefile', '-r', '220', str(d / 'Figure_4.pdf'), str(d / 'Figure_4')], check=True)

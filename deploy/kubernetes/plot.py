"""Read summary.py CSV from stdin and write a standalone SVG to stdout."""
import csv, sys
from itertools import groupby

rows=list(csv.DictReader(sys.stdin))
groups=[(int(n),list(g)) for n,g in groupby(rows,key=lambda r:r['series'])]
if any([r['engine'] for r in group]!=['Prometheus','VictoriaMetrics'] for n,group in groups):
    sys.exit('Expected one complete pair per cardinality')
height=215+len(groups)*84
print(f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 {height}" width="1120" height="{height}" role="img" aria-labelledby="title desc">
<title id="title">Cardinality pilot at 100,000 samples per second</title>
<desc id="desc">Paired bars show median container RSS and mean CPU cores for each engine. Each bar begins at zero. One early observation window per workload.</desc>
<rect width="100%" height="100%" fill="#f6f8fc"/>
<g font-family="DejaVu Sans, sans-serif" fill="#17283e" font-size="16">
<text x="32" y="45" font-size="29" font-weight="bold">Fixed ingestion rate, growing series count</text>
<text x="32" y="79">100,000 samples/s   ·   12 cores and 48 GiB per engine   ·   One pilot per workload</text>
<g font-weight="bold"><text x="32" y="126">Series</text><text x="144" y="126">Engine</text><text x="310" y="126">Median RSS (MiB)</text><text x="774" y="126">Mean CPU (cores)</text></g>''')
for i,(n,group) in enumerate(groups):
    y=142+i*84
    label=f'{n/1e6:g}M' if n>=1e6 else f'{n//1000}k'
    print(f'<path d="M32 {y}H1088" stroke="#cfd8e4"/><text x="32" y="{y+47}" font-weight="bold">{label}</text>')
    for j,r in enumerate(group):
        color=['#ac451c','#076a76'][j]
        cy=y+29+30*j
        print(f'<text x="144" y="{cy}" fill="{color}">{r["engine"]}</text>')
        for key,x,scale,fmt in [('median_rss_mib',310,340/32000,',.1f'),('mean_cores',774,245,'.3f')]:
            val=float(r[key])
            width=val*scale
            print(f'<rect x="{x}" y="{cy-14}" width="{width:.2f}" height="15" rx="1" fill="{color}"/><text x="{x+width+8:.2f}" y="{cy}">{val:{fmt}}</text>')
print(f'''<text x="32" y="{height-36}" font-size="15">Early observations only. Warm-up and window length vary. At 20M, both engines used 200 targets instead of 100.</text>
</g></svg>''')

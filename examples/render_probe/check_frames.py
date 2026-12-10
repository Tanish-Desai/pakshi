import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
r = Path(__file__).resolve().parent
frames = {i: sorted((r / f'variant-{i}').rglob('*.png')) for i in range(8)}
results = {}
for i in (1,3,5):
    diff = [int(np.count_nonzero(np.asarray(Image.open(a)) != np.asarray(Image.open(b)))) for a,b in zip(frames[i],frames[7])]
    results[f'{i}_vs_7'] = {'different_frames': sum(x>0 for x in diff), 'max_different_channels': max(diff)}
# Same view and state must stay byte-identical through each explicit hold.
for i in (1,3,5,7):
    holds = [(0,15),(30,60),(75,90),(105,120)]
    results[f'holds_{i}'] = [all(Path(p).read_bytes()==Path(frames[i][a]).read_bytes() for p in frames[i][a:b]) for a,b in holds]
# Label bands remain populated at all frames, including changing camera view.
for i in range(8):
    counts = []
    for p in frames[i]:
        rgb = np.asarray(Image.open(p).convert('RGB'))
        counts.append([int(np.count_nonzero(np.max(rgb[25:150],axis=2)>100)), int(np.count_nonzero(np.max(rgb[330:460],axis=2)>100))])
    results[f'label_bands_{i}'] = {'min_bright_pixels_top_bottom': np.min(counts,axis=0).tolist()}
sheet = Image.new('RGB', (854*2, (240+25)*6), '#222222')
draw = ImageDraw.Draw(sheet)
for row, idx in enumerate([0,14,29,59,89,119]):
    for col, variant in enumerate([1,7]):
        im = Image.open(frames[variant][idx]).convert('RGB').resize((854,240))
        sheet.paste(im, (col*854,row*265+25))
        draw.text((col*854+10,row*265+5), f'variant {variant}, frame {idx}', fill='white')
sheet.save(r/'comparison.png')
(r/'raw-checks.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps(results,indent=2))

import glob, sys, os
from PIL import Image, ImageDraw
fs = sorted(glob.glob(sys.argv[1] + '/still_*.png')); cols = 3; w, h = 640, 360
rows = (len(fs) + cols - 1) // cols
sh = Image.new('RGB', (cols*w, rows*h), (0, 0, 0)); d = ImageDraw.Draw(sh)
for i, p in enumerate(fs):
    x, y = (i % cols)*w, (i // cols)*h
    sh.paste(Image.open(p).convert('RGB').resize((w, h)), (x, y))
    t = os.path.basename(p)[:-4].split('_')
    d.text((x+8, y+6), f'shot {int(t[1])}  t={t[2]}s', fill=(255, 255, 255))
sh.save(sys.argv[2]); print(sys.argv[2], sh.size)

import os
import sys

from PIL import Image, ImageDraw

DIRP = r"C:\Users\BH20250611\Desktop\Houdini_flash_files"
TAG = sys.argv[1]
FRAMES = [int(x) for x in sys.argv[2].split(",")]
CAM = sys.argv[3] if len(sys.argv) > 3 else "side"
OUT = os.path.join(DIRP, "arc_sheet_%s.png" % TAG)

CW, CH = 640, 360
COLS = 2
ROWS = (len(FRAMES) + COLS - 1) // COLS
sheet = Image.new("RGB", (CW * COLS, CH * ROWS), (16, 16, 18))

placed = 0
for f in FRAMES:
    p = os.path.join(DIRP, "arc_%s_%s_f%03d.png" % (CAM, TAG, f))
    if not os.path.exists(p):
        print("missing", p)
        continue
    im = Image.open(p).convert("RGB").resize((CW, CH), Image.LANCZOS)
    x = (placed % COLS) * CW
    y = (placed // COLS) * CH
    sheet.paste(im, (x, y))
    d = ImageDraw.Draw(sheet)
    d.rectangle([x + 6, y + 6, x + 80, y + 30], fill=(0, 0, 0))
    d.text((x + 14, y + 12), "f%03d" % f, fill=(140, 210, 255))
    placed += 1

sheet.save(OUT)
print("sheet", OUT, sheet.size, os.path.getsize(OUT))

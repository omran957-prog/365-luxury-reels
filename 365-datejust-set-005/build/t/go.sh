P=/tmp/claude-0/s/669533948878/scratchpad/dj/venv/bin/python
for w in 41 31; do $P src/watch3d.py --watch $w --out build/t/a$w.png --width 1000 --samples 16 2>&1 | grep -iE "error|Trace|line" ; done; $P - <<'E2'
from PIL import Image
s=Image.new('RGB',(2000,1500),(236,231,222))
for i,w in enumerate((41,31)):
    im=Image.open(f'build/t/a{w}.png'); y=(im.height-1500)//2; s.paste(im.crop((0,y,1000,y+1500)),(i*1000,0),im.crop((0,y,1000,y+1500)))
s.save('build/t/pair.png')
E2

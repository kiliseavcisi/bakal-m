import sys,glob
from PIL import Image,ImageDraw
d,out,cols=sys.argv[1],sys.argv[2],int(sys.argv[3]); w=int(sys.argv[4]) if len(sys.argv)>4 else 320
fs=sorted(glob.glob(d+'/*.png')); h=w*9//16; rows=(len(fs)+cols-1)//cols
c=Image.new('RGB',(cols*w,rows*(h+18)),'white'); dr=ImageDraw.Draw(c)
for i,f in enumerate(fs):
  im=Image.open(f).convert('RGB').resize((w,h)); x,y=(i%cols)*w,(i//cols)*(h+18); c.paste(im,(x,y+18)); dr.text((x+4,y+3),f.split('/')[-1][1:-4],fill='black')
c.save(out)

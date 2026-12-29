"""Temiz sayfaları telefon fotoğrafına benzetir. Kullanım: python boz.py <klasör>. Her belge bir zorluk alır: temiz, tarama, foto, zor."""
import sys, glob, os, zlib
import numpy as np, cv2
HAL = ['temiz', 'tarama', 'foto', 'zor']
def persp(im, r, k, bg):
    h, w = im.shape[:2]; m = int(max(h, w) * .06); H, W = h + 2*m, w + 2*m
    s = np.float32([[0,0],[w,0],[w,h],[0,h]]); d = s + m + r.uniform(-k, k, (4,2)).astype(np.float32) * min(h, w)
    a = np.deg2rad(r.uniform(-1, 1) * (k * 100)); c = np.float32([W/2, H/2]); R = np.float32([[np.cos(a), -np.sin(a)],[np.sin(a), np.cos(a)]]); d = ((d - c) @ R.T + c).astype(np.float32)
    M = cv2.getPerspectiveTransform(s, d); mask = cv2.warpPerspective(np.full((h, w), 255, np.uint8), M, (W, H))
    o = cv2.warpPerspective(im, M, (W, H), flags=cv2.INTER_AREA); b = np.zeros((H, W, 3), np.float32) + np.float32(bg); b += cv2.GaussianBlur(r.normal(0, 25, (H, W, 1)).astype(np.float32), (0, 0), 4)[..., None]
    f = (mask / 255.)[..., None]; return (o * f + b * (1 - f)).clip(0, 255).astype(np.uint8)
def dalga(im, r, amp):
    h, w = im.shape[:2]; y, x = np.mgrid[0:h, 0:w].astype(np.float32); f = r.uniform(.6, 1.4)
    return cv2.remap(im, x + amp * .5 * np.sin(y / h * 6.28 * f), y + amp * np.sin(x / w * 6.28 * f + r.uniform(0, 6)), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
def isik(im, r, lo):
    h, w = im.shape[:2]; y, x = np.mgrid[0:h, 0:w] / np.float32([h, w]).reshape(2, 1, 1); a = r.uniform(0, 6.28); t = (np.cos(a) * (x - .5) + np.sin(a) * (y - .5)) + .5
    g = lo + (1 - lo) * t.clip(0, 1)
    if lo < .6: g = g * np.where(np.cos(a + 1.2) * (x - .5) + np.sin(a + 1.2) * (y - .5) > r.uniform(-.1, .3), .72, 1); g = cv2.GaussianBlur(g.astype(np.float32), (0, 0), 25)
    return (im * g[..., None] * np.float32([r.uniform(.85, 1), .97, 1])).clip(0, 255).astype(np.uint8)
def boy(im, uzun): s = uzun / max(im.shape[:2]); return cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else im
for f in sorted(glob.glob(sys.argv[1] + '/*/*.png')):
    ad = os.path.basename(f)[:-4]; hal = HAL[int(ad[-2:]) % 4]; r = np.random.default_rng(zlib.crc32((sys.argv[1] and f.split('/')[-2] + ad).encode())); im = cv2.imread(f); q = 92
    if hal == 'tarama': im = cv2.warpAffine(im, cv2.getRotationMatrix2D((im.shape[1]/2, im.shape[0]/2), r.uniform(-1.5, 1.5), 1), im.shape[1::-1], borderValue=(255,)*3); im = cv2.GaussianBlur(boy(im, 1700), (0,0), .7); im = (im * .75 + 55 + r.normal(0, 5, im.shape)).clip(0,255).astype(np.uint8); q = 75
    if hal == 'foto': im = persp(im, r, .025, [70, 90, 110]); im = isik(im, r, .7); im = cv2.GaussianBlur(boy(im, 2000), (0,0), .7); im = (im + r.normal(0, 6, im.shape)).clip(0,255).astype(np.uint8); q = 80
    if hal == 'zor': im = persp(dalga(im, r, 10), r, .055, [60, 70, 80]); im = isik(im, r, .42); im = boy(im, 1500); k = np.zeros((5,5), np.float32); k[2, :3+r.integers(0,2)] = 1; im = cv2.GaussianBlur(cv2.filter2D(im, -1, k/k.sum()), (0,0), .8); im = (im + r.normal(0, 9, im.shape)).clip(0,255).astype(np.uint8); q = 60
    cv2.imwrite(f[:-4] + f'.{hal}.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, q]); os.remove(f)

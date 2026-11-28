"""Download CC0 drum samples and open-licence fonts at run time. Nothing here is committed to the repo."""
import os, subprocess, sys, urllib.request, urllib.parse
A = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets')
VCSL = 'https://raw.githubusercontent.com/sgossner/VCSL/master/Membranophones/Struck%20Membranophones/Frame%20Drum/'
DRUMS = ['HDrumS_Hit_v3_rr1', 'HDrumS_Hit_v2_rr2', 'HDrumS_HitMuted_v3_rr1', 'HDrumS_HitMuted_v2_rr1']
GF = 'https://raw.githubusercontent.com/google/fonts/main/ofl/'
FONTS = {'Lexend%5Bwght%5D.ttf': 'lexend', 'Manrope%5Bwght%5D.ttf': 'manrope', 'Sora%5Bwght%5D.ttf': 'sora',
         'Outfit%5Bwght%5D.ttf': 'outfit', 'Rubik%5Bwght%5D.ttf': 'rubik', 'Figtree%5Bwght%5D.ttf': 'figtree',
         'Poppins-Bold.ttf': 'poppins'}
def get(url, dst):
    if os.path.exists(dst) and os.path.getsize(dst) > 1000: return
    req = urllib.request.Request(url, headers={'User-Agent': 'ai-reels-shorts-pipeline'})
    with urllib.request.urlopen(req, timeout=60) as r, open(dst, 'wb') as f: f.write(r.read())
def main():
    os.makedirs(A + '/fd', exist_ok=True); os.makedirs(A + '/fonts', exist_ok=True)
    for n in DRUMS:
        raw = '%s/fd/%s_raw.wav' % (A, n); out = '%s/fd/%s.wav' % (A, n)
        if os.path.exists(out): continue
        get(VCSL + n + '_Sum.wav', raw)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', raw, '-ac', '1', '-ar', '44100', '-c:a', 'pcm_s16le', out], check=True)
        os.remove(raw)
    for f, d in FONTS.items(): get(GF + d + '/' + f, A + '/fonts/' + f)
    print('assets ok')
if __name__ == '__main__': main()

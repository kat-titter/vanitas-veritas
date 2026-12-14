#!/usr/bin/env python3
# Publish the pages to their own address, kat-titter.github.io/veritas/: veritas (sync.html) as index.html
# and at its own name, with the black paper beside it. The earlier web pieces (i, ii, iii, the macroverse and
# the basalt sink page) are retired: kept locally in verse/_archive/, never published; any left there are removed.
#   python3 verse/deploy_verse.py                 every page as it is on disk
#   python3 verse/deploy_verse.py --committed     every page as last committed here (while the working tree is being edited;
#                                                 it reads HEAD:verse/, so it works only once the move to verse/ is committed)
# The link preview (og.jpg, 1200x630, about 60 KB: an image from iii on ink) lives only in the published repo, never here
# (no binaries in the source repo); the meta tags that point at it are added at publish time.
# Run it after every merge to main that touches verse/: this repository's own Pages copy hands its visitors on to the published
# site (each page's canonical link), so the site must hold what main holds.
#   add --push to commit and push (otherwise it only writes the files); --dest=<folder> writes to another checkout of the site (never with --push)
import json, pathlib, re, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
args = set(sys.argv[1:])
unknown = sorted(x for x in args if x not in ('--committed', '--push') and not x.startswith('--dest='))
if unknown: sys.exit(f'unknown option(s): {" ".join(unknown)} (the folder goes as --dest=<folder>); nothing written')
dest = next((x.split('=', 1)[1] for x in args if x.startswith('--dest=')), '')
if dest and '--push' in args: sys.exit('--push publishes to the site\'s main: use it from the main checkout only, never with --dest (open a pull request from that branch instead); nothing written')
DEST = pathlib.Path(dest or HERE.parent.parent / 'veritas').expanduser()   # the site's checkout beside this repo; --dest=<folder>: another checkout, e.g. a branch for a pull request (never pushed from here)

FRAME = re.compile(r'^[\w.-]+\.jpg$')                 # the page's own rule for a stored frame (verse/sync.html, the reservoir section)
def reservoir():                                      # the stored dreams the web basin pours while the spring sleeps: checked here, never built here.
    res = DEST / 'reservoir'                          # The frames are [syn[k]]hole's reservoir (kat-titter/currents-2027, synkhole/reservoir/, made by
    try: runs = json.loads((res / 'index.json').read_text())['runs']   # its src/reservoir.py from a banked walk of code/spring.py), copied into the site repo by hand, as og.jpg is
    except (OSError, KeyError, ValueError): sys.exit(f'no readable reservoir/index.json with "runs" in {DEST}: without it the web basin is dry; nothing written')
    runs = [[f for f in r if isinstance(f, str) and FRAME.match(f)] for r in runs if isinstance(r, list)]; runs = [r for r in runs if r]
    missing = [f for r in runs for f in r if not (res / f).exists()]; total = sum(f.stat().st_size for f in res.iterdir())
    if not runs or missing or total > 6_000_000: sys.exit(f'reservoir: {sum(map(len, runs))} frames the page would pour, {len(missing)} missing, {total} bytes (6,000,000 at most); nothing written')
    return f'reservoir: {len(runs)} dreams, {sum(len(r) for r in runs)} frames, {total} bytes'
print(reservoir())

def read(name, committed=False):
    if committed:
        return subprocess.run(['git', 'show', f'HEAD:verse/{name}'], cwd=HERE, capture_output=True, text=True, check=True).stdout
    return (HERE / name).read_text()

C = '--committed' in args
pages = {'index.html': read('sync.html', C), 'blackpaper.html': read('blackpaper.html', C)}
stills = set(re.findall(r'https://kat-titter\.github\.io/vanitas-veritas/documents/assets/([\w./-]+)', pages['blackpaper.html']))   # the paper is published to another site than the one that holds its pictures, so it loads them by absolute address
def held(f):                                          # is the picture where the paper will load it from: in the commit when the pages are read from it (what main serves), else on disk
    if C: return subprocess.run(['git', 'cat-file', '-e', f'HEAD:documents/assets/{f}'], cwd=HERE, capture_output=True).returncode == 0
    return (HERE.parent / 'documents' / 'assets' / f).is_file()
lost = sorted(f for f in stills if not held(f))
if lost: sys.exit(f'blackpaper.html names {len(lost)} picture(s) that documents/assets/ does not hold{" at HEAD" if C else ""}: {" ".join(lost)}; nothing written')
print(f'stills: blackpaper.html names {len(stills)}, all in documents/assets/' + (' at HEAD' if C else ''))
for old in ['macroverse.html', 'veritas.html', 'veritas2.html', 'veritas3.html', 'sink.html', 'pitch.html']:    # retired pieces: never left on the site
    if (DEST / old).exists(): (DEST / old).unlink()
if (HERE / 'sync.html').exists(): pages['sync.html'] = read('sync.html', C)     # veritas: one water with vanitas

NEW = 'https://kat-titter.github.io/veritas/'
def preview(html, name):                      # the picture a shared link unfurls with, on every page
    url = NEW + ('' if name in ('index.html', 'sync.html') else name)   # the water has one address: sync.html, kept for old links, hands on to it
    if f'<link rel="canonical" href="{url}">' not in html: sys.exit(f'{name}: no canonical link naming {url}, the address it is published at; nothing written')
    tags = (f'<meta property="og:url" content="{url}">\n<meta property="og:image" content="{NEW}og.jpg">\n'
            '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
            f'<meta name="twitter:image" content="{NEW}og.jpg">\n')
    html = re.sub(r'<meta name="twitter:card" content="[^"]*">\n?', '', html)
    if 'property="og:title"' not in html:
        title = re.search(r'<title>(.*?)</title>', html)
        desc = re.search(r'<meta name="description" content="([^"]*)">', html)
        tags = (f'<meta property="og:title" content="{title.group(1) if title else "vanitas_veritas"}">\n'
                + (f'<meta property="og:description" content="{desc.group(1)}">\n' if desc else '') + '<meta property="og:type" content="website">\n' + tags)
    tags += '<meta name="twitter:card" content="summary_large_image">\n'
    return html.replace('<meta charset="utf-8">\n', '<meta charset="utf-8">\n' + tags, 1)

hand = [re.search(r'<script>/\* one address.*?</script>', pages[n], re.S) for n in ('index.html', 'blackpaper.html')]   # the script that hands a visitor on to the one address: the same in both pages
if not all(hand) or hand[0].group(0) != hand[1].group(0): sys.exit('the hand-on script is missing from verse/sync.html or verse/blackpaper.html, or the two copies differ; nothing written')
built = {name: preview(html, name) for name, html in pages.items()}   # every page checked before any is written
for name, html in built.items():
    (DEST / name).write_text(html)
(DEST / '.nojekyll').write_text('')
(DEST / 'README.md').write_text("""# vanitas_veritas

A sink you cannot wash your hands in. The water is a machine dreaming: reach in, and it slips away. No water, no dream.
It stands in two places with one water: vanitas, the sink, proposed, and veritas, the same basin on the web.

- veritas: https://kat-titter.github.io/veritas/
- vanitas (proposed): https://kat-titter.github.io/vanitas-veritas/documents/Vanitas%20Veritas%20-%20Web.dc.html
- the black paper: https://kat-titter.github.io/veritas/blackpaper.html

By Kat Titterton (macrofluidic). These are built pages; the sources live in https://github.com/kat-titter/vanitas-veritas.
""")
print('wrote', ', '.join(sorted(pages)), 'to', DEST)
if '--push' in args:
    subprocess.run(['git', 'add', '-A'], cwd=DEST, check=True)
    if subprocess.run(['git', 'diff', '--cached', '--quiet'], cwd=DEST).returncode:
        subprocess.run(['git', 'commit', '-q', '-m', 'publish the piece\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'], cwd=DEST, check=True)
        subprocess.run(['git', 'push', '-q', '-u', 'origin', 'HEAD:main'], cwd=DEST, check=True)
        print('pushed')
    else:
        print('nothing changed')

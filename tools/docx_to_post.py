"""Turn a Word draft into a blog post page.

python tools/docx_to_post.py DRAFT.docx SLUG CATEGORY "TITLE" YYYY-MM "CARD TEXT"

The date may also be "Updated YYYY-MM" or YYYY-MM-DD.
Writes blog/posts/SLUG.html and blog/images/SLUG-N.webp. Running it again replaces them.
The post card in blog/index.html is added by hand; its image is updated by this script.
The draft starts with the title line, the thumbnail image and the word "Thumbnail": these go to
the card (blog/images/SLUG-thumbnail.jpg), not into the post.
Expects: bold paragraphs as headings, "Figure N." or "Note:" below an image, "Table N." above a table,
"Note." below it, bullets typed as "•", and a "References" heading at the end, in APA style.
Figures captioned "Figure 1a.", "Figure 1b." and so on, one after the other, share one place on
the page and slide. A "Note." right after a figure caption stays with that figure.
Images that follow each other with no text between them slide too, above one shared
caption. Images may also have no caption. A photo right after a
"Note:" joins the photos above that note, and images right after the caption of a numbered
figure join that figure, above its caption. In a slider, the
first photo is as wide as the text and the others take its height. In fieldnotes, photos are
collapsed under a "photos" line until the reader opens them. A section headed
"Read the ... in English" is collapsed under its heading in the same way. Photos are saved as JPG, figures as lossless WebP.
Phrases in POST_LINKS link to another post of the blog.
Citations in the text, such as Spence (1973), (Spence, 1973) or Ian Shapiro (2004), scroll to
their reference. A Word link in the text to a work in the references is not kept there: it moves to
the reference, unless the reference already has a link. Other Word links stay.
"""
import datetime, html, io, pathlib, re, sys, unicodedata
import docx
from docx.table import Table
from docx.text.hyperlink import Hyperlink
from docx.text.paragraph import Paragraph
from PIL import Image
import related, version_assets, share_tags

# Links in the drafts that donkee replaced on the website
REPLACED_LINKS = {
    'https://www.themarginalian.org/2012/11/19/joan-didion-on-keeping-a-notebook/': 'https://www.amazon.com/dp/0374531382',
}

# Phrases in the drafts that link to another post: phrase -> slug
POST_LINKS = {
    'my trip to Kuwait': 'stranded-in-kuwait',
}

src, slug, category, title, date, summary = sys.argv[1:7]
blog = pathlib.Path(__file__).resolve().parent.parent / 'blog'
d = docx.Document(src)


def style(runs, skip_bold, find_urls=True):
    parts = []
    for r in runs:
        t = r.text
        if not t:
            continue
        tags = tuple(k for k, on in (('strong', r.bold and not skip_bold), ('em', r.italic),
                                     ('sup', r.font.superscript), ('sub', r.font.subscript)) if on and t.strip())
        if parts and parts[-1][0] == tags:
            parts[-1][1] += t
        else:
            parts.append([tags, t])
    out = ''
    for tags, t in parts:
        t = html.escape(t, quote=False).replace('\n', '<br>')
        if find_urls:
            t = re.sub(r'https?://[^\s<]*[^\s<.,;)]', lambda m: f'<a href="{m[0]}" target="_blank" rel="noopener noreferrer">{m[0]}</a>', t)
        lead, core, tail = re.match(r'(\s*)(.*?)(\s*)$', t, re.S).groups()
        out += lead + ''.join(f'<{k}>' for k in tags) + core + ''.join(f'</{k}>' for k in reversed(tags)) + tail
    return out


def inline(p, skip_bold=False):
    out, runs = '', []
    for piece in p.iter_inner_content():
        if isinstance(piece, Hyperlink):  # a link made in Word
            out += style(runs, skip_bold)
            runs = []
            url = re.sub(r'[?&]utm_source=[^&#]*$', '', piece.url)  # drop the tracking tag
            url = REPLACED_LINKS.get(url, url)
            text = style(piece.runs, skip_bold, False)
            out += f'<a href="{html.escape(url)}" target="_blank" rel="noopener noreferrer">{text}</a>' if url else text
        else:
            runs.append(piece)
    return (out + style(runs, skip_bold)).strip()


out, items, images, refs, pending = [], [], 0, False, []


def flush():
    if items:
        out.append('<ul>\n' + '\n'.join(f'        <li>{i}</li>' for i in items) + '\n      </ul>')
        items.clear()


def save_image(drawing):
    """Save one image as Word shows it (cropped, rotated) and return its tag."""
    im = Image.open(io.BytesIO(d.part.related_parts[drawing.xpath('.//a:blip/@r:embed')[0]].blob)).convert('RGB')
    crop = drawing.xpath('.//a:blip/../*[local-name()="srcRect"]')
    if crop:
        l, t, r, b = (int(crop[0].get(k, 0)) / 100000 for k in 'ltrb')
        im = im.crop((round(im.width * l), round(im.height * t), round(im.width * (1 - r)), round(im.height * (1 - b))))
    turn = drawing.xpath('.//*[local-name()="spPr"]/*[local-name()="xfrm"]/@rot')
    if turn:
        im = im.rotate(-int(turn[0]) / 60000, expand=True, fillcolor='white')
    small = im.copy()
    small.thumbnail((1000, 1000), Image.NEAREST)
    photo = len(small.getcolors(1000000)) > 10000
    limit = 2000 if photo else 2700
    if im.width > limit:
        im = im.resize((limit, round(im.height * limit / im.width)), Image.LANCZOS)
    name = f'{slug}-{images}.' + ('jpg' if photo else 'webp')
    if photo:
        im.save(blog / 'images' / name, quality=85, optimize=True, progressive=True)
    else:
        im.quantize(256, dither=Image.Dither.NONE).convert('RGB').save(blog / 'images' / name, lossless=True, quality=100, method=6)
    alt = html.escape((drawing.xpath('.//wp:docPr/@descr') or [''])[0])
    return f'<img src="../images/{name}" width="{im.width}" height="{im.height}" alt="{alt}">'


def place_images(caption=''):
    """Put the waiting images on the page: one as a figure, several as a slider."""
    numbered = pending and not caption and out and re.match(r'<figure>.*?<figcaption><strong>Figure \d+\.', out[-1], re.S)
    if numbered or pending and not caption and out and out[-1].startswith('<figure class="photo-group"') and '<figcaption>' in out[-1]:
        # photos right after a captioned photo, with no text between, join it above its caption
        before = out.pop()
        pending[:0] = re.findall(r'<img [^>]*>', before)
        caption = re.search(r'<figcaption>(.*)</figcaption>', before, re.S)[1]
    if caption:
        caption = f'\n        <figcaption>{caption}</figcaption>'
    if len(pending) == 1 and '.jpg"' in pending[0]:
        out.append(f'<figure class="photo-group">\n        <div class="slide">{pending[0]}</div>{caption}\n      </figure>')
    elif len(pending) == 1:
        out.append(f'<figure>\n        {pending[0]}{caption}\n      </figure>')
    elif pending:
        slides = '\n        '.join(f'<div class="slide">{tag}</div>' for tag in pending)
        # the first photo is as wide as the text; the others take its height
        width, height = map(int, re.search(r'width="(\d+)" height="(\d+)"', pending[0]).groups())
        out.append(f'<figure class="photo-group{" figure-group" if numbered else ""}" style="--frame: {width} / {min(height, width)}">\n        <div class="figure-slider"><div class="figure-track">\n        {slides}\n        </div></div>{caption}\n      </figure>')
    pending.clear()


# Thumbnail block at the top: title line, image, "Thumbnail"
body = list(d.element.body)
pictures = [i for i, el in enumerate(body) if el.xpath('.//a:blip/@r:embed')]
thumbnail = False
if pictures:
    first = pictures[0]
    before = [Paragraph(el, d).text.strip() for el in body[:first] if el.tag.endswith('}p')]
    label = next((i for i in range(first, len(body)) if body[i].tag.endswith('}p') and Paragraph(body[i], d).text.strip()), None)
    if label is not None and Paragraph(body[label], d).text.strip().rstrip('.:').lower() == 'thumbnail':
        assert len([b for b in before if b]) <= 1, 'only the title may come before the thumbnail'
        im = Image.open(io.BytesIO(d.part.related_parts[body[first].xpath('.//a:blip/@r:embed')[0]].blob)).convert('RGB')
        im.thumbnail((1200, 1200), Image.LANCZOS)
        im.save(blog / 'images' / f'{slug}-thumbnail.jpg', quality=88, optimize=True)
        body = body[label + 1:]
        thumbnail = True

for el in body:
    if el.tag.endswith('}tbl'):
        flush()
        place_images()
        rows = [[c for c in r.cells] for r in Table(el, d).rows]
        cell = lambda c: ' '.join(inline(p, True) for p in c.paragraphs)
        head = ''.join(f'<th scope="col">{cell(c)}</th>' for c in rows[0])
        body = '\n'.join('          <tr><th scope="row">' + cell(r[0]) + '</th>' + ''.join(f'<td>{cell(c)}</td>' for c in r[1:]) + '</tr>' for r in rows[1:])
        out.append(f'<div class="post-table"><table>\n        <thead><tr>{head}</tr></thead>\n        <tbody>\n{body}\n        </tbody>\n      </table></div>')
        continue
    if not el.tag.endswith('}p'):
        continue
    p = Paragraph(el, d)
    text = p.text.strip()
    for drawing in el.xpath('.//w:drawing[.//a:blip/@r:embed]'):
        flush()
        images += 1
        pending.append(save_image(drawing))
    if not text:
        continue
    if pending:
        captioned = re.match(r'Figure \d+[a-z]?[.:]|Notes?[.:]', text)
        place_images(inline(p) if captioned else '')
        if captioned:
            continue
    if text.startswith('•'):
        items.append(re.sub(r'^•\s*', '', inline(p)))
        continue
    flush()
    runs = [r for r in p.runs if r.text.strip()]
    if re.match(r'Table \d+\.', text):
        out.append(f'<p class="table-caption">{inline(p)}</p>')
    elif re.match(r'Notes?\.', text) and out and out[-1].startswith('<figure'):
        out[-1] = out[-1].replace('</figcaption>', f'<span class="figure-note">{inline(p)}</span></figcaption>')
    elif re.match(r'Notes?\.', text):
        out.append(f'<p class="table-note">{inline(p)}</p>')
    elif runs and runs[0].bold and re.match(r'References?:?\s*(\n|$)', text):  # the first entry may follow in the same paragraph
        refs = True
        out += ['<section class="references">', '<h2>References</h2>']
        first = re.sub(r'^References?:?(\s|<br>)*', '', inline(p, True))
        if first:
            out.append(f'<p class="reference">{first}</p>')
    elif runs and all(r.bold for r in runs) and not p.hyperlinks:
        out.append(f'<h2>{inline(p, True)}</h2>')
    else:
        out.append(f'<p class="reference">{inline(p, True)}</p>' if refs else f'<p>{inline(p)}</p>')
flush()
place_images()

# Fieldnote photos are personal: collapsed, and not loaded, until the reader opens them
if category == 'fieldnotes':
    for i, o in enumerate(out):
        if o.startswith('<figure class="photo-group"'):
            out[i] = '<details class="photos">\n      <summary>photos</summary>\n      ' + o.replace('<img ', '<img loading="lazy" ') + '\n      </details>'

# A section headed "Read the ... in English" is collapsed the same way, up to the next heading
for i, o in enumerate(out):
    if re.match(r'<h2>Read the [^<]* in English</h2>$', o):
        j = next((k for k in range(i + 1, len(out)) if out[k].startswith(('<h2', '<section'))), len(out))
        out[i:j] = ['<details class="photos">\n      <summary>' + o[4:-5] + '</summary>\n      ' + '\n      '.join(out[i + 1:j]) + '\n      </details>']
        break

# Figures 1a, 1b, ... in a row become one slider
part = lambda o: re.match(r'<figure>.*?<figcaption><strong>Figure (\d+)([a-z])\b', o, re.S)
i = 0
while i < len(out):
    j = i + 1
    if part(out[i]):
        while j < len(out) and part(out[j]) and part(out[j])[1] == part(out[i])[1]:
            j += 1
    if j - i > 1:
        out[i:j] = ['<div class="figure-slider"><div class="figure-track">\n      ' + '\n      '.join(out[i:j]) + '\n      </div></div>']
    i += 1

# A references heading with nothing under it yet is left out
if refs and out[-1] == '<h2>References</h2>':
    del out[-2:]
    refs = False

# Give each reference an id and link its citations in the text to it
if refs:
    start = out.index('<section class="references">')
    for i in range(start + 1, len(out)):
        m = (re.match(r'<p class="reference">([^,(<]+?)\.? \((\d{4}[a-z]?|n\.d\.)', out[i])  # an organisation
             or re.match(r'<p class="reference">(.+?),.*?\((\d{4}[a-z]?)', out[i]))
        if not m:
            if out[i].startswith('<p class="reference">'):
                print('WARNING, no author and year found:', out[i][21:90])
            continue
        name, year = m.groups()
        plain = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().lower()
        ref_id = 'ref-' + re.sub(r'[^a-z0-9]+', '-', plain).strip('-') + '-' + year.replace('.', '')
        year = re.escape(year)
        while any(f'id="{ref_id}"' in o for o in out):
            ref_id += '-2'
        out[i] = out[i].replace('<p class="reference">', f'<p class="reference" id="{ref_id}">', 1)
        given = re.match(re.escape(name) + r',\s*([^\W\d_])([^\W\d_]*)', out[i].split('>', 1)[1])
        first = (given[1] + given[2] if given[2] else given[1] + r'[^\W\d_]*\.?') if given else None
        full_name = re.compile(r'(?<![\w-])' + first + r'(?: [A-Z]\.)* ' + re.escape(name) + r'(?!\w)(?: \(' + year + r'\))?(?![^<]*</a>)') if first else None
        entry = re.sub(r'<[^>]+>', '', out[i]).lower()

        def move_link(m):
            words = re.sub(r'<[^>]+>', '', m[2])
            if m[1] not in out[i] and words.lower() not in entry and not (full_name and full_name.search(words)):
                return m[0]
            if '<a ' not in out[i]:
                out[i] = out[i].replace('</p>', f' <a href="{m[1]}" target="_blank" rel="noopener noreferrer">{m[1]}</a></p>')
            return m[2]
        for j in range(start):
            out[j] = re.sub(r'<a href="(http[^"]*)"[^>]*>(.*?)</a>', move_link, out[j])
        # an organisation may be cited by its initials, e.g. (UN, 2026) for United Nations
        initials = ''.join(w[0] for w in name.split() if w[0].isupper()) if not given and ' ' in name else ''
        names = '(?:' + '|'.join(re.escape(n) for n in (name, initials) if n) + ')'
        cite = re.compile(r'(?:(?<=<p>)|(?<![\w>-]))' + names + r'(?: et al\.| (?:and|&amp;) [^\s(,<]+(?: (?:of|[A-Z])[^\s(,<]*)*)?(?: \(' + year + r'(?:, [^)<]*)?\)|, ' + year + r'(?!\w))(?![^<]*</a>)')
        # several years of one author, e.g. Hankook Research (2025, 2026): each year links to its own reference
        several = re.compile(r'(' + names + r' \()(' + year + r')(?=(?:, \d{4}[a-z]?)+\))')
        later = re.compile(r'(' + names + r' \(\d{4}[a-z]?</a>(?:, <a [^>]*>\d{4}[a-z]?</a>)*, )(' + year + r')(?=[,)])')
        found = 0
        for j in range(start):
            if not out[j].startswith('<h2'):
                out[j], n = several.subn(lambda c: f'<a class="cite" href="#{ref_id}">{c[1]}{c[2]}</a>', out[j])
                out[j], k = later.subn(lambda c: f'{c[1]}<a class="cite" href="#{ref_id}">{c[2]}</a>', out[j])
                found += n + k
            for pattern in (full_name, cite):
                if pattern and not out[j].startswith('<h2'):
                    out[j], n = pattern.subn(lambda c: f'<a class="cite" href="#{ref_id}">{c[0]}</a>', out[j])
                    found += n
        print(f'{found} citation(s) linked: {name} {year}' if found else f'WARNING, never cited in the text: {name} {year}')
    out.append('</section>')

for phrase, target in POST_LINKS.items():
    for i, o in enumerate(out):
        if phrase in o and target != slug and 'class="reference"' not in o:
            out[i] = o.replace(phrase, f'<a href="{target}.html">{phrase}</a>', 1)
            print('linked to another post:', phrase)

label, iso = re.fullmatch(r'(Updated )?(\d{4}-\d\d(?:-\d\d)?)', date).groups()
day = datetime.date.fromisoformat(iso if len(iso) == 10 else iso + '-01')
shown = f'{day:%B} {day.day}, {day.year}' if len(iso) == 10 else f'{day:%B %Y}'
page = (blog / 'posts' / 'why-i-keep-a-blog.html').read_text(encoding='utf-8')  # navbar and frame
page = re.sub(r'<title>.*?</title>', lambda m: f'<title>{html.escape(title)} - donkee&#39;s Blog</title>', page)
page = re.sub(r'<meta name="description"[^>]*>', lambda m: f'<meta name="description" content="{html.escape(summary)}">', page)
page = re.sub(r'  <meta name="robots"[^\n]*\n', '', page)
page = re.sub(r'(index\.html#\w+") class="active"', r'\1', page)
page = page.replace(f'index.html#{category}"', f'index.html#{category}" class="active"')
page = re.sub(r'<main.*?</main>', lambda m: f'''<main class="blog-container post">
    <a class="back-link" href="../index.html">&larr; All posts</a>
    <h1>{html.escape(title)}</h1>
    <div class="post-meta">{label or ""}<time datetime="{iso}">{shown}</time> &middot; {category.capitalize()}</div>
    <div class="post-body">
''' + '\n'.join('      ' + o for o in out) + '\n    </div>\n  </main>', page, flags=re.S)
(blog / 'posts' / f'{slug}.html').write_text(page, encoding='utf-8', newline='\r\n')
if thumbnail:
    index = blog / 'index.html'
    listing, n = re.subn(rf'(href="posts/{slug}\.html"[^>]*><img src=")[^"]*', rf'\1images/{slug}-thumbnail.jpg', index.read_text(encoding='utf-8'))
    if n:
        index.write_text(listing, encoding='utf-8', newline='\r\n')
    print('thumbnail set on the card' if n else 'WARNING, thumbnail saved but there is no card yet in blog/index.html')
related.main()
share_tags.main()
version_assets.main()
print(f'{slug}: {images} images, {sum(o.startswith("<h2") for o in out)} headings, {len(out)} blocks')

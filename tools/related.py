"""Write the "Related readings" row at the bottom of every blog post.

python tools/related.py

Reads the post cards in blog/index.html (in the order shown). Each post shows up to four other posts:
its own category first, then the first of the rest. docx_to_post.py runs this by itself;
run it by hand after adding, removing or reordering cards.
"""
import pathlib, re

LIMIT = 4
blog = pathlib.Path(__file__).resolve().parent.parent / 'blog'


def main():
    listing = (blog / 'index.html').read_text(encoding='utf-8')
    cards = []
    for category, card in re.findall(r'<article class="post-card" data-category="([^"]+)">(.*?)</article>', listing, re.S):
        slug, image = re.search(r'href="posts/([^"]+)\.html".*?<img src="([^"]+)"', card, re.S).groups()
        title = re.search(r'<h2><a [^>]*>(.*?)</a></h2>', card, re.S)[1]
        cards.append((slug, category, image, title))
    for path in sorted((blog / 'posts').glob('*.html')):
        page = path.read_text(encoding='utf-8')
        own = re.search(r'index\.html#(\w+)" class="active"', page)[1]
        others = [c for c in cards if c[0] != path.stem]
        chosen = sorted(others, key=lambda c: c[1] != own)[:LIMIT]  # stable: keeps the listing order
        boxes = '\n'.join(f'''        <a class="related-box" href="{slug}.html">
          <img src="../{image}" alt="">
          <span class="related-title">{title}</span>
          <span class="related-category">{category.capitalize()}</span>
        </a>''' for slug, category, image, title in chosen)
        section = f'''    <section class="related">
      <h2>Related readings</h2>
      <div class="related-row">
{boxes}
      </div>
    </section>
''' if chosen else ''
        page = re.sub(r'    <section class="related">.*?</section>\n', '', page, flags=re.S)
        page = page.replace('  </main>', section + '  </main>')
        path.write_text(page, encoding='utf-8', newline='\r\n')
    print(f'related readings written, {len(cards)} posts in the listing')


if __name__ == '__main__':
    main()

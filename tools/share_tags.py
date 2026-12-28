"""Write the link preview tags (title, text and thumbnail shown when a post is shared) on every blog post.

python tools/share_tags.py

Reads the post cards in blog/index.html. Without these tags, apps pick an image from the page themselves,
often the newest post's thumbnail in "Related readings". docx_to_post.py runs this by itself;
run it by hand after changing a card's title, text or thumbnail.
"""
import hashlib, pathlib, re
from PIL import Image

SITE = 'https://tongkyu-kim.github.io'
blog = pathlib.Path(__file__).resolve().parent.parent / 'blog'


def main():
    listing = (blog / 'index.html').read_text(encoding='utf-8')
    written = 0
    for card in re.findall(r'<article class="post-card" data-category.*?</article>', listing, re.S):
        slug, image = re.search(r'href="posts/([^"]+)\.html".*?<img src="([^"]+)"', card, re.S).groups()
        path = blog / 'posts' / f'{slug}.html'
        if not path.exists():
            print(f'WARNING, no page for the card {slug}')
            continue
        # card text is already escaped for HTML; only quotation marks can still break an attribute
        title = re.search(r'<h2><a [^>]*>(.*?)</a>', card, re.S)[1].replace('"', '&quot;')
        text = re.search(r'<p>(.*?)</p>', card, re.S)[1].replace('"', '&quot;')
        width, height = Image.open(blog / image).size
        version = hashlib.sha256((blog / image).read_bytes()).hexdigest()[:8]  # apps fetch a changed thumbnail again
        tags = [('property', 'og:type', 'article'), ('property', 'og:site_name', 'donkee&#39;s Blog'),
                ('property', 'og:title', title), ('property', 'og:description', text),
                ('property', 'og:url', f'{SITE}/blog/posts/{slug}.html'),
                ('property', 'og:image', f'{SITE}/blog/{image}?v={version}'),
                ('property', 'og:image:width', width), ('property', 'og:image:height', height),
                ('name', 'twitter:card', 'summary_large_image')]
        block = ''.join(f'  <meta {kind}="{name}" content="{value}">\n' for kind, name, value in tags)
        page = path.read_text(encoding='utf-8')
        page = re.sub(r'  <meta (?:property="og:|name="twitter:)[^\n]*\n', '', page)
        page, n = re.subn(r'(  <meta name="description"[^\n]*\n)', lambda m: m[1] + block, page, count=1)
        if not n:
            print(f'WARNING, no description line in {slug}.html')
            continue
        path.write_text(page, encoding='utf-8', newline='\r\n')
        written += 1
    print(f'link preview tags written, {written} post(s)')


if __name__ == '__main__':
    main()

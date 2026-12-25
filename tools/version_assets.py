"""Tag the style and script links on every page with a version, e.g. nav.css?v=1a2b3c4d.

python tools/version_assets.py

The version comes from the file's content, so browsers fetch a changed file at once instead of
combining a new page with an old style file they saved. Run it before every publish.
docx_to_post.py runs it by itself.
"""
import hashlib, pathlib, re

root = pathlib.Path(__file__).resolve().parent.parent


def main():
    changed = 0
    for page in [root / 'index.html', *sorted((root / 'blog').rglob('*.html'))]:
        old = page.read_bytes().decode('utf-8')

        def tag(m):
            content = (page.parent / m[2]).read_bytes().replace(b'\r\n', b'\n')
            return f'{m[1]}{m[2]}?v={hashlib.sha256(content).hexdigest()[:8]}"'
        new = re.sub(r'((?:href|src)=")((?:\.\./)*src/(?:css|js)/[\w.-]+\.(?:css|js))(?:\?v=\w+)?"', tag, old)
        if new != old:
            page.write_bytes(new.encode('utf-8'))
            changed += 1
    print(f'style and script versions checked, {changed} page(s) updated')


if __name__ == '__main__':
    main()

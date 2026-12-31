// Blog posts: sliding figures, and images that enlarge on click.

// Citations scroll smoothly to their reference, also in browsers without :has() (see blog.css)
document.documentElement.style.scrollBehavior = 'smooth';

// Figures 1a, 1b, ...: a triangle on the right goes to the next one, a triangle on the left goes back
document.querySelectorAll('.figure-slider').forEach(slider => {
  const track = slider.querySelector('.figure-track');
  const figures = [...track.children];
  let current = 0;

  function makeArrow(name, step) {
    const arrow = document.createElement('button');
    arrow.type = 'button';
    arrow.className = 'figure-arrow ' + name;
    arrow.setAttribute('aria-label', (step > 0 ? 'Next' : 'Previous') + ' figure');
    arrow.addEventListener('click', () => {
      track.scrollTo({ left: (current + step) * track.clientWidth, behavior: 'smooth' });
    });
    slider.append(arrow);
    return arrow;
  }
  const previous = makeArrow('previous', -1);
  const next = makeArrow('next', 1);

  function update() {
    current = Math.round(track.scrollLeft / track.clientWidth);
    previous.hidden = current === 0;
    next.hidden = current === figures.length - 1;
    slider.style.setProperty('--middle', figures[current].querySelector('img').offsetHeight / 2 + 'px');
  }
  track.addEventListener('scroll', update, { passive: true });
  new ResizeObserver(update).observe(figures[0]);
  figures.forEach(figure => figure.querySelector('img').addEventListener('load', update));
  update();
});

// Fieldnote photos load when the reader opens them: the whole stack at once, so that none slides in blank
document.querySelectorAll('.photos').forEach(photos => photos.addEventListener('toggle', () => {
  photos.querySelectorAll('img').forEach(image => { image.loading = 'eager'; });
}, { once: true }));

// Click an image to enlarge it over the page. Click again or press Esc to close.
(function () {
  const viewer = document.createElement('dialog');
  viewer.className = 'image-viewer';
  viewer.setAttribute('aria-label', 'Enlarged image');
  const large = document.createElement('img');
  viewer.append(large);
  document.body.append(viewer);
  viewer.addEventListener('click', () => viewer.close());

  document.querySelectorAll('.post-body img, .post-hero').forEach(image => {
    const enlarge = () => {
      large.src = image.currentSrc || image.src;
      large.alt = image.alt;
      large.style.setProperty('--ratio', image.naturalWidth / image.naturalHeight || 1.6);
      viewer.showModal();
    };
    image.tabIndex = 0;
    image.setAttribute('role', 'button');
    image.title = 'Click to enlarge';
    image.addEventListener('click', enlarge);
    image.addEventListener('keydown', event => {
      if (event.key !== 'Enter' && event.key !== ' ') return;
      event.preventDefault();
      enlarge();
    });
  });
})();

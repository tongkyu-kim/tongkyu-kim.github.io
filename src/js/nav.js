// Navbar behaviour, shared by every page: slides the ABOUT and BLOG subtabs open or closed
// before changing page, and highlights the section being read on index.html.
(function () {
  const navbar = document.querySelector('.navbar');
  const tabs = [...navbar.querySelectorAll('.navbar-content > ul > li > a')];
  const groups = [...navbar.querySelectorAll('.has-sections')];
  const openGroup = groups.find(group => group.classList.contains('open')); // this page's own tab
  const activeLinks = () => [...navbar.querySelectorAll('a.active')];
  let before = null; // links highlighted before a slide
  let slides = [];

  // --- Slide this page's subtabs closed and the clicked tab's open, then change page ---
  function slideTo(link) {
    const side = matchMedia('(max-width: 1250px)').matches ? 'height' : 'width';
    before = activeLinks();
    before.forEach(active => active.classList.remove('active'));
    link.classList.add('active');
    slides = groups.filter(group => group === openGroup || group === link.parentElement).map(group => {
      const opening = group !== openGroup;
      const panel = group.querySelector('.tab-sections');
      group.classList.add('open');
      const full = panel.getBoundingClientRect()[side] + 'px';
      return { panel, opening, full };
    }).map(({ panel, opening, full }) => panel.animate(
      [{ [side]: opening ? '0px' : full }, { [side]: opening ? full : '0px' }],
      { duration: 320, easing: 'cubic-bezier(0.4, 0, 0.2, 1)', fill: 'forwards' }
    ));
    Promise.all(slides.map(slide => slide.finished)).then(() => { location.href = link.href; }, () => {});
  }

  tabs.forEach(link => link.addEventListener('click', event => {
    if (event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    if (slides.length) { event.preventDefault(); return; }
    if (link.parentElement === openGroup) return;
    event.preventDefault();
    slideTo(link);
  }));

  // The Back button can restore this page as it was left, after the slide: undo it
  window.addEventListener('pageshow', event => {
    if (!event.persisted || !slides.length) return;
    slides.forEach(slide => slide.cancel());
    slides = [];
    groups.forEach(group => group.classList.toggle('open', group === openGroup));
    activeLinks().forEach(link => link.classList.remove('active'));
    before.forEach(link => link.classList.add('active'));
  });

  // --- Phones: the BLOG subtab row folds away when it is not being used ---
  // It shows when the page opens, folds after a few seconds untouched or when the page scrolls,
  // and comes back with a light tap anywhere on the navbar (or on the small arrow).
  const phone = matchMedia('(max-width: 640px)');
  const subtabRow = openGroup && openGroup.querySelector('.tab-sections');
  if (subtabRow && getComputedStyle(subtabRow).display !== 'none') {
    const toggle = document.createElement('button');
    toggle.type = 'button';
    toggle.className = 'nav-fold';
    toggle.setAttribute('aria-label', 'Show or hide the blog categories');
    const item = document.createElement('li');
    item.className = 'nav-fold-item';
    item.append(toggle);
    navbar.querySelector('.navbar-content > ul').append(item);
    const WAIT = 3000;
    let timer = 0;
    let lastY = window.scrollY;
    const fold = () => {
      clearTimeout(timer);
      navbar.classList.add('folded');
      toggle.setAttribute('aria-expanded', 'false');
    };
    const unfold = () => {
      navbar.classList.remove('folded');
      toggle.setAttribute('aria-expanded', 'true');
      clearTimeout(timer);
      timer = setTimeout(fold, WAIT);
    };
    navbar.addEventListener('click', event => {
      if (!phone.matches) return;
      if (event.target.closest('.nav-fold')) { navbar.classList.contains('folded') ? unfold() : fold(); return; }
      if (navbar.classList.contains('folded') && !event.target.closest('a')) unfold();
    });
    ['pointerdown', 'touchstart', 'scroll'].forEach(type => subtabRow.addEventListener(type, () => {
      if (phone.matches && !navbar.classList.contains('folded')) unfold(); // using the row keeps it open
    }, { passive: true, capture: true }));
    window.addEventListener('scroll', () => {
      if (phone.matches && Math.abs(window.scrollY - lastY) > 8 && !navbar.classList.contains('folded')) fold();
      lastY = window.scrollY;
    }, { passive: true });
    // Choosing a category keeps the row open a moment; other # links (citations in a post) do not open it
    window.addEventListener('hashchange', () => {
      if (phone.matches && [...subtabRow.querySelectorAll('a')].some(link => link.hash === location.hash)) unfold();
    });
    phone.addEventListener('change', () => { if (phone.matches) unfold(); else { clearTimeout(timer); navbar.classList.remove('folded'); } });
    if (phone.matches) unfold();
  }

  if (!document.getElementById('profile')) return; // the rest is for index.html only

  // --- Section links and highlight (index.html) ---
  const sections = [...document.querySelectorAll('section[id]')];
  const row = openGroup.querySelector('.tab-sections ul');
  const links = [...row.querySelectorAll('a')];
  const topOf = section => section.getBoundingClientRect().top + window.scrollY;

  // Animated here rather than with behavior: 'smooth', which Chrome and Edge on Windows
  // turn into a jump when Windows "Animation effects" is off (common on work PCs and remote desktops)
  let scrollFrame = 0;
  function glideTo(top) {
    const start = window.scrollY;
    const end = Math.max(0, Math.min(top, document.documentElement.scrollHeight - window.innerHeight));
    const distance = end - start;
    if (Math.abs(distance) < 2) return;
    const duration = Math.min(900, Math.max(350, Math.abs(distance) * 0.4));
    const ease = p => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);
    let began = null;
    cancelAnimationFrame(scrollFrame);
    const step = now => {
      if (began === null) began = now;
      const p = Math.min(1, (now - began) / duration);
      window.scrollTo(0, start + distance * ease(p));
      if (p < 1) scrollFrame = requestAnimationFrame(step);
    };
    scrollFrame = requestAnimationFrame(step);
  }
  // The reader's own wheel, touch or key stops the glide
  ['wheel', 'touchstart', 'keydown'].forEach(type =>
    window.addEventListener(type, () => cancelAnimationFrame(scrollFrame), { passive: true }));

  navbar.querySelectorAll('a[href^="#"]').forEach(link => link.addEventListener('click', event => {
    event.preventDefault();
    const id = link.getAttribute('href').slice(1);
    const top = id === 'profile' ? 0 : topOf(document.getElementById(id)) - navbar.offsetHeight - 20;
    glideTo(top);
  }));

  function highlight() {
    if (slides.length) return;
    // The section being read is the last one that starts above a line in the upper part of the window
    const line = window.scrollY + navbar.offsetHeight + window.innerHeight * 0.25;
    let current = sections[0];
    sections.forEach(section => { if (topOf(section) <= line) current = section; });
    if (window.scrollY > 0 && window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2) {
      current = sections[sections.length - 1];
    }
    // The profile at the top has no subtab: only ABOUT is highlighted there
    if (current.id === 'profile' && links.some(link => link.classList.contains('active'))) {
      row.scrollTo({ left: 0, behavior: 'smooth' });
    }
    links.forEach(link => {
      const isCurrent = link.getAttribute('href') === '#' + current.id;
      if (isCurrent && !link.classList.contains('active')) {
        // Keep the highlighted link visible when the row scrolls sideways
        row.scrollTo({ left: link.offsetLeft - row.offsetLeft - 24, behavior: 'smooth' });
      }
      link.classList.toggle('active', isCurrent);
    });
  }
  window.addEventListener('scroll', highlight, { passive: true });
  window.addEventListener('resize', highlight);
  window.addEventListener('load', highlight);
  highlight();
})();

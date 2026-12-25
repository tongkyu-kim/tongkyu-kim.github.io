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
    if (link.parentElement === openGroup || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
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

  if (!document.getElementById('profile')) return; // the rest is for index.html only

  // --- Section links and highlight (index.html) ---
  const sections = [...document.querySelectorAll('section[id]')];
  const row = openGroup.querySelector('.tab-sections ul');
  const links = [...row.querySelectorAll('a')];
  const topOf = section => section.getBoundingClientRect().top + window.scrollY;

  navbar.querySelectorAll('a[href^="#"]').forEach(link => link.addEventListener('click', event => {
    event.preventDefault();
    const id = link.getAttribute('href').slice(1);
    const top = id === 'profile' ? 0 : topOf(document.getElementById(id)) - navbar.offsetHeight - 20;
    window.scrollTo({ top, behavior: 'smooth' });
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

const research = document.querySelector('#research');
const views = document.querySelectorAll('.paper-views a');
for (const view of views) {
  view.addEventListener('click', event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    research.dataset.view = view.dataset.view;
    views.forEach(link => link.removeAttribute('aria-current'));
    view.setAttribute('aria-current', 'true');
  });
}

const navLinks = [...document.querySelectorAll('.folio-nav')];
const toggle = document.querySelector('.nav-toggle');
if (toggle) {
  toggle.hidden = false;
  const closeMenu = () => toggle.setAttribute('aria-expanded', 'false');
  toggle.addEventListener('click', () => {
    toggle.setAttribute('aria-expanded', toggle.getAttribute('aria-expanded') !== 'true');
  });
  document.addEventListener('click', event => {
    if (!toggle.contains(event.target)) closeMenu();
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && toggle.getAttribute('aria-expanded') === 'true') {
      closeMenu();
      toggle.focus();
    }
  });
  document.addEventListener('focusin', event => {
    if (!event.target.closest('.main-links, .nav-toggle')) closeMenu();
  });
}
const sections = navLinks.filter(link => link.hash && document.querySelector(link.hash));
if (document.querySelector('.folio-home')) {
  const highlight = () => {
    const atBottom = window.scrollY > 0 && window.scrollY + innerHeight >= document.documentElement.scrollHeight - 3;
    let current = sections[0];
    if (window.scrollY > 0) {
      for (const link of sections) {
        if (atBottom || document.querySelector(link.hash).getBoundingClientRect().top <= 116) current = link;
      }
      if (atBottom) {
        // On tall screens the last two sections can share the same scroll position.
        const target = sections.find(link => link.hash === location.hash);
        if (target && document.querySelector(target.hash).getBoundingClientRect().top >= 60) current = target;
      }
    } else {
      current = sections.find(link => link.hash === location.hash) || current;
    }
    for (const link of sections) {
      if (link === current) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    }
  };
  highlight();
  window.addEventListener('scroll', highlight, { passive: true });
  window.addEventListener('resize', highlight);
  window.addEventListener('hashchange', highlight);
}

if (!matchMedia('(prefers-reduced-motion: reduce)').matches && 'IntersectionObserver' in window) {
  const reveal = new IntersectionObserver(entries => {
    for (const { target, isIntersecting } of entries) {
      if (!isIntersecting) continue;
      target.animate([{opacity: 0, transform: 'translateY(10px)'}, {opacity: 1, transform: 'translateY(0)'}],
        { duration: 360, easing: 'ease-out' });
      reveal.unobserve(target);
    }
  });
  document.querySelectorAll('.selected-paper, #personal-projects article, .project-list article').forEach(target => {
    if (target.getBoundingClientRect().top > innerHeight) reveal.observe(target);
  });
}

// Keep native swipe and trackpad scrolling in sync with the slider and buttons.
for (const track of document.querySelectorAll('.slider-track')) {
  if (track.children.length < 2) continue;
  const controls = track.closest('section').querySelector('.slider-controls');
  const [back, next] = controls.querySelectorAll('button');
  const range = controls.querySelector('input');
  const count = controls.querySelector('output');
  const cards = track.children;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  let step, visible, last, first;
  function sync() {
    first = Math.min(last, Math.max(0, Math.round(track.scrollLeft / step)));
    const end = first + visible;
    const label = (visible === 1 ? end : (first + 1) + '–' + end) + ' / ' + cards.length;
    if (count.value !== label) {
      count.value = label;
      range.value = first + 1;
      range.setAttribute('aria-valuetext', label);
      back.disabled = first === 0;
      next.disabled = first === last;
    }
  }
  function measure() {
    step = cards[1].getBoundingClientRect().left - cards[0].getBoundingClientRect().left;
    visible = Math.min(cards.length, Number(getComputedStyle(track).getPropertyValue('--visible')));
    last = cards.length - visible;
    controls.hidden = last === 0;
    range.max = last + 1;
    sync();
  }
  function slide(index, animate = true) {
    track.scrollTo({ left: step * Math.max(0, Math.min(index, last)), behavior: animate && !reduce.matches ? 'smooth' : 'instant' });
  }
  back.onclick = () => slide(first - 1);
  next.onclick = () => slide(first + 1);
  range.oninput = () => slide(range.valueAsNumber - 1, false);
  track.addEventListener('scroll', sync, { passive: true });

  // Phones and trackpads scroll natively. Mouse users can drag cards.
  let drag;
  track.addEventListener('dragstart', event => {
    if (drag) event.preventDefault();
  });
  track.addEventListener('pointerdown', event => {
    if (event.pointerType !== 'mouse' || event.button !== 0 || !last ||
        event.ctrlKey || event.metaKey || event.shiftKey || event.altKey ||
        !event.target.closest('.talk-cover, .project-list article')) return;
    drag = { id: event.pointerId, x: event.clientX, left: track.scrollLeft };
  });
  track.addEventListener('pointermove', event => {
    if (drag?.id !== event.pointerId) return;
    const distance = drag.x - event.clientX;
    if (!drag.active) {
      if (Math.abs(distance) < 6) return;
      drag.active = true;
      // Capture on the row so releasing a drag doesn't follow a link.
      track.setPointerCapture(event.pointerId);
      track.classList.add('dragging');
    }
    track.scrollLeft = drag.left + distance;
  });
  function finishDrag(event) {
    if (drag?.id !== event.pointerId) return;
    if (drag.active) {
      const index = Math.round(track.scrollLeft / step);
      track.classList.remove('dragging');
      slide(index);
    }
    drag = null;
  }
  track.addEventListener('pointerup', finishDrag);
  track.addEventListener('pointercancel', finishDrag);
  track.addEventListener('lostpointercapture', finishDrag);
  track.addEventListener('pointerleave', finishDrag);

  track.addEventListener('keydown', event => {
    if (event.target !== track) return;
    const positions = { ArrowLeft: first - 1, ArrowRight: first + 1, Home: 0, End: last };
    if (!Object.hasOwn(positions, event.key)) return;
    event.preventDefault();
    slide(positions[event.key], event.key === 'ArrowLeft' || event.key === 'ArrowRight');
  });
  measure();
  new ResizeObserver(measure).observe(track);
}

// Keep off-screen media idle and respect explicit pause and motion preferences.
for (const preview of document.querySelectorAll('.project-preview')) {
  const video = preview.querySelector('video');
  const control = preview.querySelector('button');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  let visible = false;
  let enabled = !motion.matches && !navigator.connection?.saveData;
  function update() {
    if (visible && !document.hidden && enabled) video.play().catch(() => {});
    else video.pause();
  }
  function reflect() {
    control.classList.toggle('playing', !video.paused);
    control.setAttribute('aria-label', video.paused ? 'Play preview' : 'Pause preview');
  }
  if (!('IntersectionObserver' in window)) continue;
  video.controls = false;
  control.hidden = false;
  control.addEventListener('click', () => { enabled = video.paused; update(); });
  video.addEventListener('play', reflect);
  video.addEventListener('pause', reflect);
  motion.addEventListener('change', () => { enabled = !motion.matches; update(); });
  document.addEventListener('visibilitychange', update);
  new IntersectionObserver(([entry]) => {
    visible = entry.intersectionRatio >= 0.25;
    update();
  }, { threshold: 0.25 }).observe(preview);
}

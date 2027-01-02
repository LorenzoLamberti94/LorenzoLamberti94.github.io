const player = document.querySelector('#song-player');
const dismiss = player.querySelector('button');
const watch = player.querySelector('a');
let activeSong;

function closeSong() {
  player.hidden = true;
  player.querySelector('iframe')?.remove();
  activeSong?.removeAttribute('aria-current');
  activeSong?.focus({ preventScroll: true });
  activeSong = null;
}

dismiss.addEventListener('click', closeSong);
document.addEventListener('keydown', event => {
  if (activeSong && event.key === 'Escape') closeSong();
});

for (const song of document.querySelectorAll('[data-song]')) {
  song.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (activeSong === song) return closeSong();
    activeSong?.removeAttribute('aria-current');
    activeSong = song;
    song.setAttribute('aria-current', 'true');
    const video = document.createElement('iframe');
    video.title = song.querySelector('span').textContent;
    video.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    video.allowFullscreen = true;
    video.referrerPolicy = 'strict-origin-when-cross-origin';
    video.src = 'https://www.youtube-nocookie.com/embed/' + song.dataset.song + '?autoplay=1&playsinline=1';
    watch.textContent = video.title + ' ↗';
    watch.href = song.href;
    player.querySelector('iframe')?.remove();
    player.append(video);
    player.hidden = false;
    dismiss.focus({ preventScroll: true });
  });
}

// Une seule piste par article. Les contrôles natifs restent utilisables sans script.
(() => {
  'use strict';
  const player = document.querySelector('.listen');
  if (!player) return;
  const find = selector => player.querySelector(selector);
  const audio = find('audio');
  const deck = find('.deck');
  const toggle = find('#toggle');
  const time = find('#stamp');
  const slider = find('#position');
  const speed = find('#rate');
  const track = find('.seek');
  const cursor = find('#cursor');
  const fault = find('.fault');
  const peaks = player.dataset.peaks ? player.dataset.peaks.split(',').map(Number) : [];
  let duration = Number(slider.max);

  // L’enveloppe est calculée hors ligne. Le navigateur n’a pas à décoder
  // l’intégralité du MP3 pour afficher la position de lecture.
  function draw() {
    if (!peaks.length) {
      track.classList.add('simple');
      return;
    }
    const svg = find('#wave');
    const width = svg.getBoundingClientRect().width;
    if (!width) return;
    const count = Math.min(peaks.length, Math.max(8, Math.floor(width / (width > 190 ? 4.25 : 3.5))));
    const levels = Array.from({length: count}, (_, i) => {
      const start = Math.floor(i * peaks.length / count);
      const stop = Math.floor((i + 1) * peaks.length / count);
      return peaks.slice(start, stop).reduce((sum, n) => sum + n, 0) / (stop - start);
    });
    const ordered = [...levels].sort((a, b) => a - b);
    const low = ordered[Math.floor(count * .03)];
    const high = ordered[Math.floor(count * .97)];
    const height = window.matchMedia('(max-width: 540px)').matches ? 11 : 14.5;
    const shape = levels.map((value, i) => {
      const amplitude = Math.min(1, Math.max(0, (value - low) / (high - low || 1)));
      const half = 1.5 + height * amplitude ** 1.32;
      const x = ((i + .5) * width / count).toFixed(2);
      return 'M' + x + ' ' + (19 - half).toFixed(1) + 'V' + (19 + half).toFixed(1);
    }).join(' ');
    svg.setAttribute('viewBox', '0 0 ' + width + ' 38');
    find('#sound').setAttribute('d', shape);
    find('#played').setAttribute('d', shape);
  }

  const clock = t => Math.floor(t / 60) + ':' + String(t % 60).padStart(2, '0');
  const spoken = t => Math.floor(t / 60) + ' min ' + (t % 60) + ' s';

  function sync() {
    const current = audio.currentTime || 0;
    const playing = !audio.paused && !audio.ended;
    const label = playing ? 'Mettre en pause' : audio.ended ? 'Réécouter' :
      current > 0 ? 'Reprendre' : 'Écouter l’article';
    if (toggle.getAttribute('aria-label') !== label) {
      toggle.setAttribute('aria-label', label);
      find('#action').textContent = label;
    }
    deck.classList.toggle('running', playing);
    slider.disabled = !duration;
    if (!duration) return;
    const total = Math.round(duration);
    const seconds = Math.min(Math.floor(current), total);
    time.textContent = (!current && !playing) || audio.ended ?
      spoken(total) : clock(seconds) + ' / ' + clock(total);
    slider.value = current;
    slider.setAttribute('aria-valuetext', spoken(seconds) + ' sur ' + spoken(total));
    const pct = Math.min(100, 100 * current / duration) + '%';
    find('#amount').setAttribute('width', pct);
    track.style.setProperty('--pct', pct);
    cursor.hidden = !current || current >= duration - .1;
  }

  function updateDuration() {
    if (Number.isFinite(audio.duration) && audio.duration > 0) {
      duration = audio.duration;
      slider.max = duration;
    }
    sync();
  }

  function seek(target) {
    audio.currentTime = Math.max(0, Math.min(duration, target));
    sync();
  }

  function changeRate() {
    audio.playbackRate = Number(speed.value);
    find('#speedTitle').textContent = speed.selectedOptions[0].textContent;
  }

  toggle.addEventListener('click', async () => {
    if (!audio.paused) {
      audio.pause();
      return;
    }
    fault.hidden = true;
    if (audio.error) audio.load();
    if (audio.ended) audio.currentTime = 0;
    try {
      await audio.play();
    } catch (error) {
      if (error.name !== 'AbortError') fault.hidden = false;
    }
  });
  speed.addEventListener('change', changeRate);
  slider.addEventListener('input', () => seek(Number(slider.value)));
  slider.addEventListener('keydown', event => {
    const delta = {ArrowLeft: -5, ArrowDown: -5, ArrowRight: 5, ArrowUp: 5, PageUp: 15, PageDown: -15};
    if (Object.hasOwn(delta, event.key)) {
      event.preventDefault();
      seek(audio.currentTime + delta[event.key]);
    } else if (event.code === 'Space') {
      event.preventDefault();
      toggle.click();
    }
  });
  for (const event of ['play', 'pause', 'timeupdate', 'seeked', 'ended']) audio.addEventListener(event, sync);
  for (const event of ['loadedmetadata', 'durationchange']) audio.addEventListener(event, updateDuration);
  audio.addEventListener('error', () => { fault.hidden = false; });
  if (audio.error) fault.hidden = false;
  updateDuration();
  changeRate();
  deck.hidden = false;
  audio.controls = false;
  draw();
  if (window.ResizeObserver) new ResizeObserver(draw).observe(track);
  else window.addEventListener('resize', draw);
})();

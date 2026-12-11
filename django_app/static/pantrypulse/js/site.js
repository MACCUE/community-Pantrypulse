document.querySelectorAll('input[type="datetime-local"]').forEach((input) => {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  input.min = now.toISOString().slice(0, 16);
});

document.querySelectorAll('.status-update-form').forEach((form) => {
  const status = form.querySelector('select[name="status"]');
  const pickupCode = form.querySelector('input[name="pickup_code"]');
  const updatePickupCodeRequirement = () => {
    pickupCode.required = status.value === 'PICKED_UP';
  };
  status.addEventListener('change', updatePickupCodeRequirement);
  updatePickupCodeRequirement();
});

const backgroundPhotos = Array.from(
  document.querySelectorAll('.site-background img'),
);
const backgroundToggle = document.querySelector('.background-toggle');
const prefersReducedMotion = window.matchMedia(
  '(prefers-reduced-motion: reduce)',
);

if (backgroundPhotos.length > 1 && backgroundToggle && !prefersReducedMotion.matches) {
  let activePhoto = backgroundPhotos.findIndex((photo) =>
    photo.classList.contains('is-active'),
  );
  let slideshowTimer;
  let paused = false;

  const showNextPhoto = () => {
    backgroundPhotos[activePhoto].classList.remove('is-active');
    activePhoto = (activePhoto + 1) % backgroundPhotos.length;
    backgroundPhotos[activePhoto].classList.add('is-active');
  };

  const setPaused = (shouldPause) => {
    paused = shouldPause;
    backgroundToggle.setAttribute(
      'aria-label',
      paused ? 'Play background slideshow' : 'Pause background slideshow',
    );
    backgroundToggle.title = paused
      ? 'Play background slideshow'
      : 'Pause background slideshow';
    backgroundToggle.firstElementChild.textContent = paused ? '▶' : 'Ⅱ';

    if (paused) {
      window.clearInterval(slideshowTimer);
    } else {
      slideshowTimer = window.setInterval(showNextPhoto, 6000);
    }
  };

  backgroundToggle.classList.add('is-visible');
  backgroundToggle.addEventListener('click', () => setPaused(!paused));
  setPaused(false);
}

const welcomeModalElement = document.querySelector('#welcomeModal');
if (welcomeModalElement && window.location.pathname === '/') {
  bootstrap.Modal.getOrCreateInstance(welcomeModalElement).show();
}

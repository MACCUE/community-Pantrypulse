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

const manageSectionLinks = Array.from(
  document.querySelectorAll('.manage-sidebar-link'),
);

if (manageSectionLinks.length) {
  const setActiveManageLink = (sectionId) => {
    manageSectionLinks.forEach((link) => {
      const active = link.hash === `#${sectionId}`;
      link.classList.toggle('is-active', active);
      if (active) {
        link.setAttribute('aria-current', 'location');
      } else {
        link.removeAttribute('aria-current');
      }
    });
  };

  const initialSection = window.location.hash.slice(1);
  setActiveManageLink(
    manageSectionLinks.some((link) => link.hash === `#${initialSection}`)
      ? initialSection
      : manageSectionLinks[0].hash.slice(1),
  );

  manageSectionLinks.forEach((link) => {
    link.addEventListener('click', () => {
      setActiveManageLink(link.hash.slice(1));
    });
  });

  window.addEventListener('hashchange', () => {
    const sectionId = window.location.hash.slice(1);
    if (manageSectionLinks.some((link) => link.hash === `#${sectionId}`)) {
      setActiveManageLink(sectionId);
    }
  });
}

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
  const welcomeSeenKey = 'pantrypulse-welcome-seen';
  try {
    if (!window.sessionStorage.getItem(welcomeSeenKey)) {
      window.sessionStorage.setItem(welcomeSeenKey, 'true');
      bootstrap.Modal.getOrCreateInstance(welcomeModalElement).show();
    }
  } catch {
    bootstrap.Modal.getOrCreateInstance(welcomeModalElement).show();
  }
}

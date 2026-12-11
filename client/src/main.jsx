import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';

const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:3000').replace(/\/$/, '');
const PROFILE_STORAGE_KEYS = {
  DONOR: 'pantrypulse.donor-profile',
  RECIPIENT: 'pantrypulse.recipient-profile',
};
const HERO_TITLE = 'Good food is better shared.';
const HERO_TITLE_WORDS = HERO_TITLE.split(' ');
const HERO_TITLE_WORD_OFFSETS = HERO_TITLE_WORDS.map((_, wordIndex) =>
  HERO_TITLE_WORDS.slice(0, wordIndex).reduce((offset, word) => offset + word.length + 1, 0),
);
const BACKGROUND_IMAGES = [
  '/grocery-assortment.jpg',
  '/produce-crates.jpg',
  '/grain-flour.jpg',
  '/cooking-oil.jpg',
  '/beans-legumes.jpg',
  '/fresh-fish.jpg',
  '/community-sharing.jpg',
  '/food-box.png',
  '/community-pantry-shelves.png',
];

function readProfile(role) {
  const key = PROFILE_STORAGE_KEYS[role];
  const value = localStorage.getItem(key);
  if (!value) return null;

  try {
    const profile = JSON.parse(value);
    if (profile?.role === role && typeof profile.id === 'string' && typeof profile.name === 'string') {
      return profile;
    }
  } catch (err) {
    console.error(`Could not read the saved ${role.toLowerCase()} profile`, err);
  }

  localStorage.removeItem(key);
  return null;
}

function listingArtwork(listing) {
  const food = [listing.title, listing.category, listing.description].filter(Boolean).join(' ').toLowerCase();
  if (/\b(fish|seafood|tilapia|salmon|sardine)\b/.test(food)) return '/fresh-fish.jpg';
  if (/\b(flour|baking)\b/.test(food)) return '/grain-flour.jpg';
  if (/\b(oil|sunflower)\b/.test(food)) return '/cooking-oil.jpg';
  if (/\b(cereal|cereals)\b/.test(food)) return '/grocery-assortment.jpg';
  if (/\b(bean|beans|lentil|lentils|legume|legumes|pulse|pulses|pea|peas|chickpea|chickpeas|rice|maize|corn|grain|grains|millet|millets|milet|milets|sorghum|oat|oats|wheat|barley)\b/.test(food)) {
    return '/beans-legumes.jpg';
  }
  if (/\b(fruit|fruits|apple|apples|banana|bananas|orange|oranges|mango|mangoes|vegetable|vegetables|produce)\b/.test(food)) {
    return '/produce-crates.jpg';
  }
  if (/\b(grocery|groceries|meat|dairy|milk|egg|eggs|mixed|assorted|pantry|canned)\b/.test(food)) {
    return '/grocery-assortment.jpg';
  }
  if (/\bbakery\b/.test(food)) return '/food-box.png';
  return '/food-box.png';
}

function App() {
  const [listings, setListings] = useState([]);
  const [summary, setSummary] = useState({ completedPickups: 0, estimatedKgSaved: 0, estimatedMealsEquiv: 0 });
  const [query, setQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [listingSort, setListingSort] = useState('pickup');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showReserve, setShowReserve] = useState(null);
  const [showPublish, setShowPublish] = useState(false);
  const [showProfile, setShowProfile] = useState(false);
  const [profileRole, setProfileRole] = useState('DONOR');
  const [profileAction, setProfileAction] = useState(null);
  const [profileError, setProfileError] = useState('');
  const [pendingListing, setPendingListing] = useState(null);
  const [profiles, setProfiles] = useState(() => ({
    DONOR: readProfile('DONOR'),
    RECIPIENT: readProfile('RECIPIENT'),
  }));
  const [reservations, setReservations] = useState([]);
  const [actionMessage, setActionMessage] = useState('');

  async function loadData() {
    setLoading(true);
    setError('');
    try {
      const [listingResponse, summaryResponse, reservationResponse] = await Promise.all([
        fetch(`${API_URL}/listings`),
        fetch(`${API_URL}/impact-logs/summary`),
        fetch(`${API_URL}/reservations`),
      ]);
      if (!listingResponse.ok || !summaryResponse.ok || !reservationResponse.ok) {
        throw new Error('The API is unavailable');
      }
      setListings(await listingResponse.json());
      setSummary(await summaryResponse.json());
      setReservations(await reservationResponse.json());
    } catch (err) {
      setError(err.message || 'Could not load PantryPulse data');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  const categories = useMemo(
    () => [...new Set(listings.map((listing) => listing.category).filter(Boolean))].sort((a, b) => a.localeCompare(b)),
    [listings],
  );

  const visibleListings = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return listings
      .filter((listing) => categoryFilter === 'all' || listing.category === categoryFilter)
      .filter((listing) =>
        !needle || [listing.title, listing.category, listing.description]
        .filter(Boolean)
        .some((value) => value.toLowerCase().includes(needle)),
      )
      .sort((first, second) => {
        if (listingSort === 'newest') return Date.parse(second.createdAt) - Date.parse(first.createdAt);
        const dateField = listingSort === 'expiry' ? 'expiresAt' : 'pickupEnd';
        return Date.parse(first[dateField]) - Date.parse(second[dateField]);
      });
  }, [listings, query, categoryFilter, listingSort]);

  const donorListings = useMemo(
    () => profiles.DONOR
      ? listings
        .filter((listing) => listing.donorId === profiles.DONOR.id)
        .sort((first, second) => Date.parse(second.createdAt) - Date.parse(first.createdAt))
      : [],
    [listings, profiles.DONOR],
  );

  function startProfileSetup(role, action = null, listing = null) {
    setProfileRole(role);
    setProfileAction(action);
    setPendingListing(listing);
    setProfileError('');
    setShowProfile(true);
  }

  function closeProfileSetup() {
    setShowProfile(false);
    setProfileAction(null);
    setPendingListing(null);
    setProfileError('');
  }

  function openPublish() {
    if (!profiles.DONOR) {
      startProfileSetup('DONOR', 'publish');
      return;
    }
    setShowPublish(true);
  }

  function openReservation(listing) {
    if (!profiles.RECIPIENT) {
      startProfileSetup('RECIPIENT', 'reserve', listing);
      return;
    }
    setShowReserve(listing);
  }

  async function registerProfile(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setProfileError('');
    try {
      const response = await fetch(`${API_URL}/users`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: form.get('name'),
          email: form.get('email'),
          role: profileRole,
          location: form.get('location') || undefined,
        }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.message || 'Could not create profile');

      const profile = { id: body.id, name: body.name, role: body.role };
      localStorage.setItem(PROFILE_STORAGE_KEYS[profileRole], JSON.stringify(profile));
      setProfiles((current) => ({ ...current, [profileRole]: profile }));
      setShowProfile(false);
      setActionMessage(`${profileRole === 'DONOR' ? 'Donor' : 'Recipient'} profile created on this device.`);

      if (profileAction === 'publish' && profileRole === 'DONOR') setShowPublish(true);
      if (profileAction === 'reserve' && profileRole === 'RECIPIENT' && pendingListing) {
        setShowReserve(pendingListing);
      }
      setProfileAction(null);
      setPendingListing(null);
    } catch (err) {
      setProfileError(err.message || 'Could not create profile');
    }
  }

  async function reserveListing(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setActionMessage('');
    try {
      const response = await fetch(`${API_URL}/reservations`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          listingId: showReserve.id,
          recipientId: profiles.RECIPIENT.id,
          quantity: Number(form.get('quantity')),
        }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.message || 'Reservation failed');
      setActionMessage(`Reserved successfully. Pickup code: ${body.pickupCode}`);
      setShowReserve(null);
      await loadData();
    } catch (err) {
      setActionMessage(err.message);
    }
  }

  async function publishListing(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setActionMessage('');
    try {
      const response = await fetch(`${API_URL}/listings`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          donorId: profiles.DONOR.id,
          title: form.get('title'),
          description: form.get('description'),
          category: form.get('category'),
          totalQuantity: Number(form.get('quantity')),
          unit: form.get('unit'),
          expiresAt: form.get('expiresAt'),
          pickupStart: form.get('pickupStart'),
          pickupEnd: form.get('pickupEnd'),
        }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.message || 'Could not publish listing');
      setActionMessage('Listing published successfully.');
      setShowPublish(false);
      await loadData();
    } catch (err) {
      setActionMessage(err.message);
    }
  }

  async function completePickup(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setActionMessage('');
    try {
      const reservationId = form.get('reservationId');
      const pickupCode = String(form.get('pickupCode')).trim().toUpperCase();
      const response = await fetch(`${API_URL}/reservations/${reservationId}/complete`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pickupCode }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.message || 'Could not complete pickup');
      setActionMessage('Pickup completed successfully. Impact has been recorded.');
      event.currentTarget.reset();
      await loadData();
    } catch (err) {
      setActionMessage(err.message);
    }
  }

  return (
    <main>
      <div className="backdrop-slideshow" aria-hidden="true">
        {BACKGROUND_IMAGES.map((image, index) => (
          <div
            className="backdrop-image"
            key={image}
            style={{ backgroundImage: `url("${image}")`, animationDelay: `${index * -4}s` }}
          />
        ))}
      </div>
      <nav className="nav" id="home">
        <a className="brand" href="#" aria-label="PantryPulse home">
          <img className="brand-mark" src="/foodbite-mark.png" alt="FoodBite logo" />
          <span>PantryPulse</span>
        </a>
        <div className="nav-actions">
          <button className="outline-button" type="button" onClick={() => startProfileSetup('DONOR')}>Create profile</button>
          <button className="outline-button" type="button" onClick={openPublish}>Publish food</button>
          <button className="outline-button" type="button" onClick={loadData}>Refresh</button>
        </div>
      </nav>
      <div className="profile-summary">
        Donor: {profiles.DONOR?.name || 'not set'} · Recipient: {profiles.RECIPIENT?.name || 'not set'}
      </div>

      <section className="hero">
        <div className="hero-copy-block">
          <p className="eyebrow">SDG 2 · Zero Hunger</p>
          <h1 aria-label={HERO_TITLE}>
            {HERO_TITLE_WORDS.map((word, wordIndex) => (
              <React.Fragment key={word}>
                {wordIndex > 0 && ' '}
                <span className={`hero-word${word === 'better' ? ' hero-word-accent' : ''}`} aria-hidden="true">
                  {Array.from(word).map((character, characterIndex) => (
                    <span
                      className="hero-letter"
                      key={characterIndex}
                      style={{
                        animationDelay: `${(HERO_TITLE_WORD_OFFSETS[wordIndex] + characterIndex) * 0.045}s`,
                      }}
                    >
                      {character}
                    </span>
                  ))}
                </span>
              </React.Fragment>
            ))}
          </h1>
          <p className="hero-copy">
            Have a little extra? Share it with your community. Need a little help? See what's available.
          </p>
        </div>
        <div className="hero-visual" aria-label="Illustration of community food sharing">
          <img src="/pantry-hero.png" alt="A stocked pantry with grains, oil, canned food, and essentials" />
          <div className="impact-card" aria-label="Community impact summary">
            <img className="impact-art" src="/community-basket.png" alt="" />
            <p>Community impact</p>
            <strong>{summary.completedPickups}</strong>
            <span>completed pickups</span>
            <div className="impact-grid">
              <div><strong>{Number(summary.estimatedKgSaved).toFixed(1)} kg</strong><span>saved</span></div>
              <div><strong>{summary.estimatedMealsEquiv}</strong><span>meals</span></div>
            </div>
          </div>
        </div>
      </section>

      <section className="catalog" id="listings">
        <div className="section-heading">
          <div>
            <p className="eyebrow">Available now</p>
            <h2>Surplus food listings</h2>
          </div>
          <div className="catalog-controls">
            <label className="search">
              <span className="sr-only">Search listings</span>
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search food or category"
              />
            </label>
            <label className="filter-control">
              <span>Category</span>
              <select value={categoryFilter} onChange={(event) => setCategoryFilter(event.target.value)}>
                <option value="all">All categories</option>
                {categories.map((category) => <option key={category} value={category}>{category}</option>)}
              </select>
            </label>
            <label className="filter-control">
              <span>Sort by</span>
              <select value={listingSort} onChange={(event) => setListingSort(event.target.value)}>
                <option value="pickup">Pickup ending soon</option>
                <option value="expiry">Expiry date</option>
                <option value="newest">Recently added</option>
              </select>
            </label>
          </div>
        </div>

        {loading && <div className="state-card">Loading available food…</div>}
        {!loading && error && <div className="state-card error">{error}</div>}
        {!loading && !error && visibleListings.length === 0 && (
          <div className="state-card">No listings match this search.</div>
        )}

        {actionMessage && <div className="action-message">{actionMessage}</div>}

        <div className="listing-grid">
          {visibleListings.map((listing) => (
            <article className="listing-card" key={listing.id}>
              <img className="listing-art" src={listingArtwork(listing)} alt="" />
              <div className="listing-top">
                <span className="category">{listing.category}</span>
                <span className={`status ${listing.status.toLowerCase()}`}>{listing.status}</span>
              </div>
              <h3>{listing.title}</h3>
              <p>{listing.description || 'Surplus food shared through the community.'}</p>
              <dl>
                <div><dt>Available</dt><dd>{listing.remainingQuantity} {listing.unit}</dd></div>
                <div><dt>Pickup until</dt><dd>{new Date(listing.pickupEnd).toLocaleString()}</dd></div>
              </dl>
              {listing.status === 'AVAILABLE' && listing.remainingQuantity > 0 && (
                <button className="reserve-button" type="button" onClick={() => openReservation(listing)}>
                  Reserve food
                </button>
              )}
            </article>
          ))}
        </div>

        <section className="donor-dashboard" aria-labelledby="donor-dashboard-heading">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Donor workspace</p>
              <h2 id="donor-dashboard-heading">My food listings</h2>
            </div>
            {profiles.DONOR && !loading && !error && (
              <div className="donor-summary" aria-label="Your listing summary">
                <span>{donorListings.length} {donorListings.length === 1 ? 'listing' : 'listings'}</span>
                <span>{donorListings.reduce((total, listing) => total + listing.remainingQuantity, 0)} units remaining</span>
              </div>
            )}
          </div>
          {!profiles.DONOR ? (
            <div className="donor-empty">
              <p>Create a donor profile to see the food you have shared from this browser.</p>
              <button className="outline-button" type="button" onClick={() => startProfileSetup('DONOR')}>
                Create donor profile
              </button>
            </div>
          ) : loading ? (
            <div className="state-card">Loading your listings…</div>
          ) : error ? (
            <div className="state-card error">Your listings could not be loaded. Refresh and try again.</div>
          ) : donorListings.length === 0 ? (
            <div className="donor-empty">
              <p>You have not published any food listings yet.</p>
              <button className="primary-button" type="button" onClick={openPublish}>
                Publish your first listing
              </button>
            </div>
          ) : (
            <div className="donor-listing-grid">
              {donorListings.map((listing) => (
                <article className="donor-listing-card" key={listing.id}>
                  <div className="donor-listing-heading">
                    <h3>{listing.title}</h3>
                    <span className={`status ${listing.status.toLowerCase()}`}>{listing.status}</span>
                  </div>
                  <p>{listing.category}</p>
                  <dl>
                    <div><dt>Available</dt><dd>{listing.remainingQuantity} {listing.unit}</dd></div>
                    <div><dt>Pickup until</dt><dd>{new Date(listing.pickupEnd).toLocaleString()}</dd></div>
                  </dl>
                </article>
              ))}
            </div>
          )}
        </section>

        <section className="pickup-section" id="pickup" aria-labelledby="pickup-heading">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Pickup desk</p>
              <h2 id="pickup-heading">Complete a reservation</h2>
            </div>
          </div>
          <form className="pickup-form" onSubmit={completePickup}>
            <label>
              Reservation
              <select name="reservationId" required defaultValue="">
                <option value="" disabled>Select a reservation</option>
                {reservations
                  .filter((reservation) => reservation.status === 'RESERVED')
                  .map((reservation) => (
                    <option key={reservation.id} value={reservation.id}>
                      {reservation.id} - {reservation.quantityClaimed}
                    </option>
                  ))}
              </select>
              </label>
              <label>
                Pickup code
                <input
                  name="pickupCode"
                  minLength="6"
                  maxLength="6"
                  pattern="[A-Fa-f0-9]{6}"
                  placeholder="ABC123"
                  required
                />
              </label>
            <button className="primary-button" type="submit">Complete pickup</button>
          </form>
        </section>
      </section>

      <section className="footer-cta" aria-label="Get involved with PantryPulse">
        <div className="footer-cta-item">
          <p>FOR FOOD DONORS</p>
          <button type="button" onClick={openPublish}>
            Share surplus food <span aria-hidden="true">→</span>
          </button>
        </div>
        <div className="footer-cta-item">
          <p>FOR RECIPIENTS</p>
          <a href="#listings">
            Browse available food <span aria-hidden="true">→</span>
          </a>
        </div>
      </section>

      <footer className="site-footer">
        <div className="footer-inner">
          <div className="footer-brand">
            <a className="brand" href="#home" aria-label="PantryPulse home">
              <img className="brand-mark" src="/foodbite-mark.png" alt="" />
              <span>PantryPulse</span>
            </a>
            <p className="footer-tagline">Good food is better shared.</p>
            <p>Connecting surplus food with people in the community who can use it.</p>
          </div>
          <nav className="footer-links" aria-label="About PantryPulse">
            <h2>ABOUT PANTRYPULSE</h2>
            <a href="#home">Our purpose</a>
            <a href="#listings">Browse food</a>
            <a href="https://sdgs.un.org/goals/goal2" target="_blank" rel="noreferrer">
              Zero Hunger
            </a>
          </nav>
          <nav className="footer-links" aria-label="Food sharing">
            <h2>FOR THE COMMUNITY</h2>
            <button className="footer-action" type="button" onClick={openPublish}>
              Publish surplus food
            </button>
            <a href="#listings">Find available food</a>
            <a href="#pickup">Confirm a pickup</a>
          </nav>
          <nav className="footer-links" aria-label="Project information">
            <h2>LEARN MORE</h2>
            <a href="https://sdgs.un.org/goals/goal2" target="_blank" rel="noreferrer">
              UN Sustainable Development Goal 2
            </a>
            <a href="#home">Back to top</a>
          </nav>
        </div>
        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} PantryPulse</span>
          <span>Community food sharing, made simpler.</span>
        </div>
      </footer>

      {showReserve && (
        <div className="modal-backdrop" role="presentation" onMouseDown={() => setShowReserve(null)}>
          <form className="modal" onSubmit={reserveListing} onMouseDown={(event) => event.stopPropagation()}>
            <p className="eyebrow">Reserve</p>
            <h2>{showReserve.title}</h2>
            <p>Reserving as {profiles.RECIPIENT.name}.</p>
            <label>Quantity<input name="quantity" type="number" min="1" max={showReserve.remainingQuantity} required /></label>
            <div className="modal-actions">
              <button className="outline-button" type="button" onClick={() => setShowReserve(null)}>Cancel</button>
              <button className="primary-button" type="submit">Confirm reservation</button>
            </div>
          </form>
        </div>
      )}

      {showPublish && (
        <div className="modal-backdrop" role="presentation" onMouseDown={() => setShowPublish(false)}>
          <form className="modal wide" onSubmit={publishListing} onMouseDown={(event) => event.stopPropagation()}>
            <p className="eyebrow">Share surplus</p>
            <h2>Publish a food listing</h2>
            <p>Publishing as {profiles.DONOR.name}.</p>
            <div className="form-grid">
              <label>Title<input name="title" minLength="2" required /></label>
              <label>Category<input name="category" required /></label>
              <label>Quantity<input name="quantity" type="number" min="1" required /></label>
              <label>Unit<input name="unit" placeholder="kg, items, litres" required /></label>
              <label>Expires at<input name="expiresAt" type="datetime-local" required /></label>
              <label>Pickup starts<input name="pickupStart" type="datetime-local" required /></label>
              <label>Pickup ends<input name="pickupEnd" type="datetime-local" required /></label>
              <label className="full">Description<textarea name="description" rows="3" /></label>
            </div>
            <div className="modal-actions">
              <button className="outline-button" type="button" onClick={() => setShowPublish(false)}>Cancel</button>
              <button className="primary-button" type="submit">Publish listing</button>
            </div>
          </form>
        </div>
      )}

      {showProfile && (
        <div className="modal-backdrop" role="presentation" onMouseDown={closeProfileSetup}>
          <form className="modal" onSubmit={registerProfile} onMouseDown={(event) => event.stopPropagation()}>
            <p className="eyebrow">Get started</p>
            <h2>Create a PantryPulse profile</h2>
            <label>
              Profile type
              <select
                value={profileRole}
                onChange={(event) => setProfileRole(event.target.value)}
                disabled={Boolean(profileAction)}
              >
                <option value="DONOR">Donor</option>
                <option value="RECIPIENT">Recipient</option>
              </select>
            </label>
            <label>Name<input name="name" minLength="2" required /></label>
            <label>Email<input name="email" type="email" required /></label>
            <label>Location (optional)<input name="location" /></label>
            <p className="profile-note">Your profile is saved in this browser. Email is not verified and sign-in is not enabled yet.</p>
            {profileError && <p className="form-error" role="alert">{profileError}</p>}
            <div className="modal-actions">
              <button className="outline-button" type="button" onClick={closeProfileSetup}>Cancel</button>
              <button className="primary-button" type="submit">Create profile</button>
            </div>
          </form>
        </div>
      )}
    </main>
  );
}

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);

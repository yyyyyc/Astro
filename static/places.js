/* Place search for every page with a place field (search list + "current location" name).
 *
 * The visitor's browser asks Photon (photon.komoot.io, OpenStreetMap data, made for search-as-you-type) directly:
 * the public geocoders refuse requests from the site's server (Render's shared addresses; Nominatim answers HTTP 629,
 * Photon does not connect). If Photon cannot be reached from the browser, the server's /geocode and
 * /reverse-geocode are tried (they try Photon, then Nominatim).
 *
 * Places.search(q)          -> [{name, lat, lon}, ...] (at most 6, no duplicate names)
 * Places.reverse(lat, lon)  -> {name, lat, lon}, or {error}
 * Places.credit(drop, items) adds "Search by LocationIQ.com" under the list when LocationIQ supplied it (required
 *                             by LocationIQ's free plan); call it after filling the list.
 * A query with Hebrew letters first asks the server for LocationIQ (/geocode?source=locationiq; it finds places
 * anywhere by their Hebrew names, "לונדון" → London; [] when LOCATIONIQ_API_KEY is not set). If that gives nothing,
 * Photon with each place's local name, which is Hebrew in Israel (Photon has no Hebrew labels for places abroad).
 */
(function () {
  const PHOTON = 'https://photon.komoot.io';
  const LAYERS = ['city', 'locality', 'district', 'county', 'state', 'country'];
  const HEBREW = /[\u0590-\u05FF]/;

  async function getJson(url) {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  }

  function joinParts(parts) {
    const out = [];
    parts.forEach(p => { if (p && !out.includes(p)) out.push(p); });
    return out.join(', ');
  }

  function toPlace(f, name) {
    const [lon, lat] = f.geometry.coordinates;
    return { name, lat: Number(lat), lon: Number(lon) };
  }

  async function search(q) {
    let places;
    if (HEBREW.test(q)) {
      try {
        const data = await getJson(`/geocode?source=locationiq&q=${encodeURIComponent(q)}`);
        if (Array.isArray(data) && data.length) return data.slice(0, 6);
      } catch (err) { /* fall through to Photon */ }
    }
    try {
      const params = new URLSearchParams({ q, limit: 10, lang: HEBREW.test(q) ? 'default' : 'en' });
      LAYERS.forEach(l => params.append('layer', l));
      const data = await getJson(`${PHOTON}/api/?${params}`);
      places = (data.features || []).filter(f => f.geometry).map(f => {
        const p = f.properties || {};
        return toPlace(f, joinParts([p.name, p.city, p.state, p.country]));
      });
    } catch (err) {
      const data = await getJson(`/geocode?q=${encodeURIComponent(q)}`);
      places = Array.isArray(data) ? data : [];
    }
    const seen = new Set();
    return places.filter(p => p.name && !seen.has(p.name) && seen.add(p.name)).slice(0, 6);
  }

  async function reverse(lat, lon) {
    try {
      const data = await getJson(`${PHOTON}/reverse?${new URLSearchParams({ lat, lon, lang: 'en' })}`);
      const f = (data.features || [])[0];
      if (!f) return { error: 'No place found here' };
      const p = f.properties || {};
      const city = p.city || (['city', 'locality', 'district'].includes(p.type) ? p.name : null);
      return toPlace(f, joinParts([city, p.state, p.country]) || p.name || '');
    } catch (err) {
      try {
        return await (await fetch(`/reverse-geocode?lat=${lat}&lon=${lon}`)).json();
      } catch (err2) {
        return { error: 'Place lookup is unavailable' };
      }
    }
  }

  function credit(drop, items) {
    const old = drop.querySelector('.places-credit');
    if (old) old.remove();
    if (!Array.isArray(items) || !items.some(p => p.source === 'locationiq')) return;
    const div = document.createElement('div');
    div.className = 'places-credit';
    div.style.cssText = 'padding:0.35rem 0.9rem;font-size:0.72rem;text-align:right;opacity:0.7;';
    const a = document.createElement('a');
    a.href = 'https://locationiq.com/?ref=link-back';
    a.target = '_blank'; a.rel = 'noopener';
    a.textContent = 'Search by LocationIQ.com';
    a.style.color = 'inherit';
    a.addEventListener('mousedown', e => e.stopPropagation());
    div.appendChild(a);
    drop.appendChild(div);
  }

  window.Places = { search, reverse, credit };
})();

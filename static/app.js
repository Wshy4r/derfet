import {locales, translate} from './locale.js';

const symbols = {
  brand: '<path fill="currentColor" stroke="none" d="M12 1c1.4 6.2 4.8 9.6 11 11-6.2 1.4-9.6 4.8-11 11C10.6 16.8 7.2 13.4 1 12 7.2 10.6 10.6 7.2 12 1Z"/>',
  search: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/>',
  all: '<rect x="4" y="4" width="6" height="6" rx="1"/><rect x="14" y="4" width="6" height="6" rx="1"/><rect x="4" y="14" width="6" height="6" rx="1"/><rect x="14" y="14" width="6" height="6" rx="1"/>',
  job: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V4h8v3m-13 6a22 22 0 0 0 18 0m-11 0v2h4v-2"/>',
  scholarship: '<path d="m2.5 9 9.5-5 9.5 5L12 14 2.5 9Zm4 2.2V16a9 9 0 0 0 11 0v-4.8M21.5 9v6"/>',
  training: '<path d="M12 7a8 8 0 0 0-9-2v13a8 8 0 0 1 9 2 8 8 0 0 1 9-2V5a8 8 0 0 0-9 2Zm0 0v13"/>',
  event: '<rect x="4" y="5" width="16" height="16" rx="2"/><path d="M8 3v4m8-4v4M4 10h16m-12 4h2m4 0h2m-8 3h2"/>',
  volunteer: '<path d="M12 20.5 4.5 13a5 5 0 1 1 7.5-6.5 5 5 0 1 1 7.5 6.5L12 20.5Z"/>',
  location: '<path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/>',
  globe: '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
  link: '<path d="M10 13.5a4 4 0 0 0 5.7 0l4.2-4.2a4 4 0 0 0-5.7-5.7l-2.4 2.4m2.2 4.5a4 4 0 0 0-5.7 0l-4.2 4.2a4 4 0 0 0 5.7 5.7l2.4-2.4"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  save: '<path d="M6 4h12v16l-6-4-6 4V4Z"/>',
  close: '<path d="m6 6 12 12M6 18 18 6"/>',
  spark: '<path d="M11 3c1.1 4.7 3.3 6.9 8 8-4.7 1.1-6.9 3.3-8 8-1.1-4.7-3.3-6.9-8-8 4.7-1.1 6.9-3.3 8-8Zm8 1v5m-2.5-2.5h5M5 16v5m-2.5-2.5h5"/>',
  telegram: '<path d="M3 11.5 21 4l-3.8 16-5.9-4.5-3.3 3 .6-5.7L18 7.6l-8 7.1-7-3.2Z"/>',
  check: '<path d="m5 12 4 4 10-10"/>',
  person: '<circle cx="12" cy="8" r="3.5"/><path d="M5 20v-1a7 7 0 0 1 14 0v1"/>',
  logout: '<path d="M10 4H5v16h5m-1-8h11m-4-4 4 4-4 4"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  arrow: '<path d="M4 12h15m-6-6 6 6-6 6"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42m0-14.14-1.42 1.42M6.35 17.65l-1.42 1.42"/>',
  moon: '<path d="M20.9 13.35a9 9 0 1 1-10.25-10.25A7 7 0 0 0 20.9 13.35Z"/>',
  dashboard: '<path d="M4 18a9 9 0 1 1 16 0M12 14l4-4m-4-3v1M7 10l1 1m-2 4h1m10 0h1"/><circle cx="12" cy="15" r="1"/>',
  application: '<path d="M6 3h8l4 4v14H6zM14 3v5h4M9 12h6m-6 4h6"/>',
  bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9m-8 12a2 2 0 0 0 4 0"/>',
  settings: '<path d="M4 6h16M4 12h16M4 18h16M8 4v4m8 2v4m-6 2v4"/>',
  edit: '<path d="M12 5H5v14h14v-7m-8 3 1-4 7-7 2 2-7 7-3 2Z"/>',
  upload: '<path d="M12 16V4m-4 4 4-4 4 4M5 15v5h14v-5"/>',
  shield: '<path d="M12 3 5 6v5c0 4 3 7 7 10 4-3 7-6 7-10V6l-7-3Z"/><path d="m9 12 2 2 4-4"/>',
};
const kinds = ['job', 'scholarship', 'training', 'event', 'volunteer'];
const outcomes = ['applied', 'hired', 'passed'];
const main = document.querySelector('#main');
const toast = document.querySelector('#toast');
const state = {
  locale: localStorage.getItem('fursa.locale') || 'en', user: null, config: {}, locations: [], items: [],
  filters: {kind: '', location: '', query: '', sort: 'newest'}, activity: [], alerts: [], returnTo: '',
  demoSamples: {}, profileDraft: null, profileImported: false,
};
let renderId = 0;
let browseId = 0;
let toastTimer;

const icon = (name) => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">${symbols[name] || ''}</svg>`;
const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (char) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[char]));
const t = (key, values) => translate(state.locale, key, values);
const tr = (key, values) => esc(t(key, values));
const number = (value) => new Intl.NumberFormat(state.locale === 'kmr' ? 'ckb' : state.locale).format(value);
const language = () => state.locale === 'kmr' ? 'ckb' : state.locale;
const current = () => location.hash.slice(1).split('?')[0] || 'discover';
const listingSources = {discover: 'browseOpportunities', organizations: 'browseOrganizations', matches: 'matches',
  dashboard: 'dashboard', saved: 'saved', applications: 'applications', alerts: 'alerts', employers: 'employers', demo: 'demoNav'};
const routeSection = (route) => route.split(/[?/]/, 1)[0];

function listingSource() {
  const from = current().startsWith('opportunity-')
    ? history.state?.listingSource || ''
    : location.hash.slice(1);
  return Object.hasOwn(listingSources, routeSection(from)) ? from : 'discover';
}

function listingRoute(id) {
  return `opportunity-${id}`;
}
const record = (id) => state.activity.find((item) => item.listing.id === Number(id));
const place = (name) => name ? (t(`map${name}`) === `map${name}` ? esc(name) : tr(`map${name}`)) : tr('locationMissing');
const isCandidate = () => state.user?.role === 'candidate';
const isEmployer = () => state.user?.role === 'employer';
const isDark = () => document.documentElement.dataset.theme === 'dark';
const submitted = (item) => item.outcome === 'applied' || item.outcome === 'hired';

function listingCopy(listing) {
  const translation = listing.translations?.[state.locale];
  if (translation) return translation;
  const published = listing.published_copy?.[state.locale];
  if (published) return published;
  if (state.locale === 'kmr' && listing.translations?.ckb) {
    return {...listing.translations.ckb, soraniFallback: true};
  }
  if (state.locale === 'en' && listing.source === '@IJobsIQ') {
    const bilingual = /^([^–—-]*[\u0600-\u06ff].*?)\s+[–—-]\s+([A-Za-z][A-Za-z0-9 &+.,()/'–—-]+)$/.exec(listing.title);
    if (bilingual) return {...listing, title: bilingual[2]};
  }
  return listing;
}

function dateLabel(value) {
  try {
    return new Intl.DateTimeFormat(language(), {month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC'}).format(new Date(value + 'T00:00:00Z'));
  } catch {
    return value;
  }
}

function safeUrl(value) {
  try {
    const url = new URL(value);
    return url.protocol === 'https:' || url.protocol === 'http:' ? esc(url.href) : '';
  } catch {
    return '';
  }
}

function external(value, title, css = 'btn btn-light') {
  return safeUrl(value) ? `<a class="${css}" href="${safeUrl(value)}" target="_blank" rel="noopener noreferrer">${title}</a>` : '';
}

async function request(path, data) {
  const options = {};
  if (data !== undefined) {
    options.method = 'POST';
    options.headers = data instanceof File ? {'Content-Type': 'application/octet-stream', 'X-CV-Format': data.name.split('.').pop().toLowerCase()}
      : {'Content-Type': 'application/json'};
    options.body = data instanceof File ? data : JSON.stringify(data);
  }
  const response = await fetch(path, options);
  const result = await response.json();
  if (!response.ok) {
    throw Error(result.code ? t(result.code) : response.status === 404 ? t('unavailable') : result.error || t('problem'));
  }
  return result;
}

async function loadActivity() {
  if (isCandidate()) {
    const data = await request('/api/activity');
    state.activity = data.activity;
    state.alerts = data.alerts;
  } else {
    state.activity = [];
    state.alerts = [];
  }
}

function go(route) {
  if ((location.hash.slice(1) || 'discover') === route) {
    render();
  } else {
    location.hash = route;
  }
}

function notify(message) {
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toast.hidden = true; }, 4200);
}

function brand() {
  return `<a href="#discover" class="brand"><span class="brand-mark">${icon('brand')}</span><span>Derfet<span aria-hidden="true">.</span></span></a>`;
}

function navLink(route, label) {
  const selected = routeSection(current()) === route;
  return `<a href="#${route}"${selected ? ' aria-current="page"' : ''}>${tr(label)}</a>`;
}

function accountAvatar(name) {
  const initials = name.trim().split(/\s+/).slice(0, 2).map((part) => Array.from(part)[0] || '').join('').toUpperCase();
  return `<span class="account-avatar" aria-hidden="true" dir="auto">${esc(initials) || icon('person')}</span>`;
}

function accountMenu() {
  if (!state.user) return `<a class="btn btn-dark" href="#signin">${tr('signIn')}</a>`;
  const name = state.user.name;
  const avatar = accountAvatar(name);
  const links = isCandidate() ? [
    ['dashboard', 'dashboard', 'dashboard'], ['profile', 'myProfile', 'person'],
    ['applications', 'myApplications', 'application'], ['saved', 'savedOpportunities', 'save'], ['alerts', 'deadlineAlerts', 'bell'],
  ] : [['employers', 'dashboard', 'dashboard']];
  const menuLink = ([route, label, symbol]) => `<a href="#${route}"${current() === route ? ' aria-current="page"' : ''}>${icon(symbol)}${tr(label)}</a>`;
  return `<details class="account-menu"><summary aria-label="${tr('accountMenu')}" title="${tr('accountMenu')}">
    ${avatar}${icon('chevron')}</summary>
    <nav class="account-options" aria-label="${tr('accountMenu')}">
      <div class="account-identity">${avatar}<div><strong dir="auto">${esc(name)}</strong>
        <span>${tr(isCandidate() ? 'candidateAccount' : 'employerAccount')}</span></div></div>
      <div class="account-group">${links.map(menuLink).join('')}</div>
      <div class="account-group">${menuLink(['settings', 'accountSettings', 'settings'])}
        <button type="button" class="account-sign-out" data-action="logout">${icon('logout')}${tr('signOut')}</button></div>
    </nav></details>`;
}

function chrome() {
  document.documentElement.lang = state.locale;
  document.documentElement.dir = state.locale === 'en' ? 'ltr' : 'rtl';
  document.querySelector('.skip').textContent = t('skip');
  const options = Object.entries(locales).map(([code, label]) => `<option value="${code}"${state.locale === code ? ' selected' : ''}>${esc(label)}</option>`).join('');
  document.querySelector('#header').innerHTML = `<div class="wrap header-row">
    ${brand()}
    <nav class="nav" aria-label="${tr('discover')}">${navLink('discover', 'discover')}${navLink('organizations', 'browseOrganizations')}${!isEmployer() ? navLink('matches', 'matches') : ''}${isCandidate() ? navLink('saved', 'saved') : ''}${navLink('employers', 'employers')}${state.config.demo ? navLink('demo', 'demoNav') : ''}</nav>
    <div class="header-actions"><label class="lang-control">${icon('globe')}<select id="locale" aria-label="${tr('language')}">${options}</select></label>
    <button id="theme-toggle" class="theme-toggle icon-btn" type="button" data-theme-toggle aria-label="${tr('darkMode')}" title="${tr('darkMode')}" aria-pressed="${isDark()}">
      <span class="theme-moon" aria-hidden="true">${icon('moon')}</span><span class="theme-sun" aria-hidden="true">${icon('sun')}</span></button>
    ${accountMenu()}</div></div>`;
  document.querySelector('#footer').innerHTML = `<div class="wrap footer-row">${brand()}<p>${tr('partner')} · ${tr('foundation')}</p></div>`;
}

function type(kind) {
  return `<span class="type-badge type-${esc(kind)}">${icon(kind)}${tr(kind)}</span>`;
}

function saveBtn(listing) {
  if (isEmployer()) return '';
  const saved = record(listing.id)?.saved || false;
  return `<button class="save" type="button" data-action="save" data-id="${listing.id}" aria-pressed="${saved}" aria-label="${tr(saved ? 'unsave' : 'save')}" title="${tr(saved ? 'unsave' : 'save')}">${icon('save')}</button>`;
}

function meta(listing, css = 'card-meta') {
  const deadline = (listing.deadline ? dateLabel(listing.deadline) : '') + (listing.expires_at && css === 'meta-line' ? ` · ${listing.expires_at.slice(11, 16)} (UTC+03:00)` : '');
  const end = deadline ? tr('closes', {date: deadline}) : tr('dateMissing');
  const delta = (Date.parse(listing.deadline) - Date.parse(state.config.today)) / 86400000;
  return `<div class="${css}"><span>${icon('location')}<bdi>${place(listing.location)}</bdi></span><span class="${delta >= 0 && delta <= 7 ? 'urgent' : ''}">${icon('event')}${end}</span></div>`;
}

function card(listing, score) {
  return `<article class="card"><div class="card-top">${type(listing.kind)}${score !== undefined ? `<span class="match-score">${tr('score', {n: number(score)})}</span>` : ''}${saveBtn(listing)}</div>
    <h3><a href="#${esc(listingRoute(listing.id))}" class="card-title" dir="auto">${esc(listingCopy(listing).title)}</a></h3>
    <p class="org" dir="auto">${listing.organization ? esc(listing.organization) : tr('organizationMissing')}${listing.demo && score !== undefined ? ` <span class="tag">${tr('demoDetail')}</span>` : ''}</p>${meta(listing)}</article>`;
}

function empty(title, body, action = '') {
  return `<div class="empty"><h3>${tr(title)}</h3>${body ? `<p>${tr(body)}</p>` : ''}${action}</div>`;
}

function section(title, text, action = '') {
  return `<div class="page-intro"><div><h1>${tr(title)}</h1><p>${tr(text)}</p></div>${action}</div>`;
}

function organizationName(organization) {
  return organization.names?.[state.locale] || organization.name;
}

function organizationAvatar(organization) {
  const initials = organizationName(organization).match(/[\p{L}\p{N}]+/gu)?.slice(0, 2).map((word) => Array.from(word)[0]).join('').toUpperCase();
  return `<span class="organization-avatar" aria-hidden="true"><span>${esc(initials)}</span>${organization.image ? `<img src="${esc(organization.image)}" alt="" loading="lazy" decoding="async">` : ''}</span>`;
}

function organizationJobs(count) {
  return tr(count === 0 ? 'noOrganizationJobs' : count === 1 ? 'oneOrganizationJob' : 'organizationJobs', {n: number(count)});
}

function positionCard(job) {
  const employment = job.job_details?.employment_type;
  return `<a class="organization-position" href="#${esc(listingRoute(job.id))}">
    <span><strong dir="auto">${esc(listingCopy(job).title)}</strong>
    <span class="position-meta"><span>${icon('location')}${place(job.location)}</span>
    ${employment ? `<span>${icon('job')}<bdi>${esc(employment)}</bdi></span>` : ''}
    ${job.deadline ? `<span>${icon('event')}${tr('closes', {date: dateLabel(job.deadline)})}</span>` : ''}</span></span>
    <span class="position-arrow" aria-hidden="true">${icon('arrow')}</span></a>`;
}

function organizationRoute(values) {
  const params = new URLSearchParams(Object.entries(values).filter(([, value]) => value));
  return `organizations${params.size ? `?${params}` : ''}`;
}

const organizationProfileRoute = (organization) => `organizations/${encodeURIComponent(organization.slug)}`;

async function organizations() {
  const originalHash = location.hash;
  const params = new URLSearchParams(location.hash.split('?')[1]);
  const query = (params.get('q') || '').trim().slice(0, 160);
  const region = params.get('region') || '';
  const sector = params.get('sector') || '';
  const letter = params.get('letter') || '';
  const search = {q: query, region, sector, letter};
  const legacyId = params.get('view');
  const slug = current().split('/')[1];
  const detail = slug || (/^[a-f0-9]{20}$/.test(legacyId) ? legacyId : '');
  const attribution = `<p class="hint organization-attribution">${external('https://www.openstreetmap.org/copyright', tr('organizationAttribution'), 'btn-link')}</p>`;
  if (detail) {
    const {organization} = await request(`/api/organizations/${detail}`);
    const organizationSource = slug ? history.state?.organizationSource
      : organizationRoute({...search, page: params.get('page')});
    if (!slug && location.hash === originalHash) {
      history.replaceState({organizationSource}, '', `#${organizationProfileRoute(organization)}`);
    }
    const descriptions = organization.descriptions || [];
    const description = descriptions.find((item) => item.language === state.locale);
    const socials = (organization.social_links || []).map(({platform, url}) => external(url, esc(platform))).join('');
    const mapped = (organization.mapped_locations || []).map((location) => `<li><div>${icon('location')}<span dir="auto">${location.address ? esc(location.address) : place(location.governorate)}
      ${!location.address ? `<small class="hint organization-coordinates" dir="ltr">${esc(location.latitude.toFixed(4))}, ${esc(location.longitude.toFixed(4))}</small>` : ''}</span></div>
      ${external(location.source, tr('organizationViewMap'), 'btn-link')}</li>`).join('');
    const addresses = (organization.published_addresses || []).map((location) => `<li><div>${icon('location')}<span dir="auto">${esc(location.address)}</span></div>
      ${external(location.source, tr('organizationAddressSource'), 'btn-link')}</li>`).join('');
    const latinKurdish = description && state.locale === 'kmr' && !/\p{Script=Arabic}/u.test(description.text);
    const descriptionNote = description?.translated
      ? (latinKurdish ? 'organizationKurdishLatinTranslation' : 'jobMachineTranslation') : latinKurdish ? 'organizationKurdishLatin' : '';
    const overview = description ? `<p dir="auto" class="organization-summary">${esc(description.text)}</p>
      ${descriptionNote ? `<small class="hint">${tr(descriptionNote)}</small>` : ''}` : '';
    const sectors = (organization.sectors || []).map((key) => tr(`orgSector_${key}`));
    const places = organization.locations.map(place);
    const stats = [
      ['job', 'openPositions', esc(number(organization.active_jobs))],
      ['all', 'organizationSector', sectors.join(' · ')],
      ['location', 'location', places.join(' · ')],
    ].filter(([, , value]) => value).map(([symbol, label, value]) =>
      `<div><dt>${icon(symbol)}${tr(label)}</dt><dd>${value}</dd></div>`).join('');
    const contact = socials || mapped || addresses ? `<div class="organization-profile-info">
      ${socials ? `<section class="panel"><h2>${tr('organizationSocialLinks')}</h2><div class="row-actions">${socials}</div></section>` : ''}
      ${mapped || addresses ? `<section class="panel"><h2>${tr('organizationMappedLocations')}</h2><ul>${mapped}${addresses}</ul></section>` : ''}</div>` : '';
    return `<div class="wrap page organization-page">
      <a class="btn-link detail-back" href="#${esc(organizationSource || 'organizations')}"><span aria-hidden="true">${icon('arrow')}</span>${tr('browseOrganizations')}</a>
      <header class="organization-detail"><div class="organization-identity">${organizationAvatar(organization)}<div>
      <h1 dir="auto">${esc(organizationName(organization))}</h1>${overview}
      <div class="organization-detail-links">${external(organization.website, tr('organizationWebsite')) || external(organization.source_url, tr('source'))}
      ${description && description.source !== (organization.website || organization.source_url)
        ? external(description.source, tr('organizationDescriptionSource'), 'btn-link') : ''}</div></div></div></header>
      <dl class="organization-stats">${stats}</dl>
      <section class="organization-openings" aria-labelledby="organization-openings"><div class="section-head"><h2 id="organization-openings">${tr('openPositions')}</h2></div>
      ${organization.jobs.length ? `<div class="organization-positions">${organization.jobs.map(positionCard).join('')}</div>` : `<p class="panel muted">${tr('noOrganizationJobs')}</p>`}</section>
      ${contact}${attribution}</div>`;
  }
  const {organizations: entries} = await request('/api/organizations');
  const searchKey = (text) => text.toLowerCase().normalize('NFKD').replace(/\p{Mark}/gu, '').replace(/ك/g, 'ک').replace(/[يى]/g, 'ی');
  const initial = (name) => searchKey(name).match(/\p{L}/u)?.[0].toUpperCase() || '';
  const words = searchKey(query).split(/\s+/).filter(Boolean);
  const locations = [...new Set(entries.flatMap((entry) => entry.locations))].sort();
  const sectorLabel = (key) => t(`orgSector_${key}`);
  const sectors = [...new Set(entries.flatMap((entry) => entry.sectors || []))].sort((a, b) => sectorLabel(a).localeCompare(sectorLabel(b), language()));
  const narrowed = entries.filter((entry) => (!region || entry.locations.includes(region)) && (!sector || (entry.sectors || []).includes(sector)) && words.every((word) =>
    searchKey([entry.name, ...entry.aliases, ...Object.values(entry.names || {}), ...entry.locations, entry.website].join(' ')).includes(word)));
  narrowed.sort((a, b) => b.active_jobs - a.active_jobs || organizationName(a).localeCompare(organizationName(b), language()));
  const available = new Set(narrowed.map((entry) => initial(organizationName(entry))));
  const latin = Array.from('ABCDEFGHIJKLMNOPQRSTUVWXYZ');
  const alphabet = state.locale === 'en' ? latin : [...new Set(entries.map((entry) => initial(organizationName(entry))).filter((value) => value && !latin.includes(value)))].sort((a, b) => a.localeCompare(b, language()));
  const matching = narrowed.filter((entry) => !letter || (letter === '#' ? !alphabet.includes(initial(organizationName(entry))) : initial(organizationName(entry)) === letter));
  const letters = [['', tr('organizationAllLetters'), true], ...alphabet.map((value) => [value, esc(value), available.has(value)]),
    ['#', tr('organizationOtherLetters'), [...available].some((value) => !alphabet.includes(value))]];
  const letterLinks = letters.map(([value, label, enabled]) => enabled || value === letter
    ? `<a href="#${esc(organizationRoute({...search, letter: value}))}"${value === letter ? ' aria-current="true"' : ''}>${label}</a>`
    : `<span aria-disabled="true">${label}</span>`).join('');
  const pageSize = 20;
  const pages = Math.max(1, Math.ceil(matching.length / pageSize));
  const page = Math.max(1, Math.min(pages, Number.parseInt(params.get('page'), 10) || 1));
  const visible = matching.slice((page - 1) * pageSize, page * pageSize);
  const rows = visible.map((entry) => {
    const profileUrl = `#${esc(organizationProfileRoute(entry))}`;
    const name = organizationName(entry);
    return `<article class="panel organization-card">
    <div class="organization-identity">${organizationAvatar(entry)}<div><h2 dir="auto"><a href="${profileUrl}">${esc(name)}</a></h2>${entry.demo ? `<small class="hint">${tr('demoDetail')}</small>` : ''}</div></div>
    <div class="organization-chips">${(entry.sectors || []).map((key) => `<span class="tag">${icon('job')}${esc(sectorLabel(key))}</span>`).join('')}
    ${entry.locations.map((location) => `<span class="tag">${icon('location')}${place(location)}</span>`).join('')}</div>
    <div class="organization-card-footer"><span class="organization-card-jobs${entry.active_jobs ? ' is-active' : ''}">${icon('job')}${organizationJobs(entry.active_jobs)}</span>
    <a class="btn" href="${profileUrl}" aria-label="${tr('viewOrganization', {name})}">${tr('viewOrganizationButton')}<span class="organization-arrow" aria-hidden="true">→</span></a></div></article>`;
  }).join('');
  const options = (choices, selected) => choices.map(([value, label]) => `<option value="${esc(value)}"${value === selected ? ' selected' : ''}>${label}</option>`).join('');
  return `<div class="wrap page organization-page"><header class="organization-heading"><h1>${tr('browseOrganizations')}</h1><p class="muted">${tr('organizationIntro')}</p></header>
    <form id="organization-search" class="organization-filters"><input type="hidden" name="letter" value="${esc(letter)}">
      <label>${icon('search')}<input type="search" name="query" maxlength="160" aria-label="${tr('organizationSearch')}" placeholder="${tr('organizationSearch')}" value="${esc(query)}"></label>
      <label>${icon('job')}<select name="sector" aria-label="${tr('organizationSector')}">${options([['', tr('organizationAllSectors')], ...sectors.map((key) => [key, esc(sectorLabel(key))])], sector)}</select></label>
      <label>${icon('location')}<select name="region" aria-label="${tr('location')}">${options([['', tr('organizationAllRegions')], ...locations.map((location) => [location, place(location)])], region)}</select></label>
      <button type="submit" class="btn">${tr('organizationSearchButton')}</button></form>
    <nav class="panel organization-letters" aria-label="${tr('organizationByLetter')}"><h2>${tr('organizationByLetter')}</h2><div>${letterLinks}</div></nav>
    <p class="hint organization-results">${tr('organizationShowing', {count: number(visible.length), total: number(matching.length)})}</p>
    ${rows ? `<div class="organization-grid">${rows}</div>` : empty('noOrganizations', '')}${pages > 1 ? `<nav class="organization-pagination" aria-label="${tr('organizationPages')}">
      ${page > 1 ? actionLink(organizationRoute({...search, page: page - 1}), 'organizationPrevious', 'btn-light') : ''}
      <span class="hint">${tr('organizationPage', {page: number(page), total: number(pages)})}</span>
      ${page < pages ? actionLink(organizationRoute({...search, page: page + 1}), 'organizationNext', 'btn-light') : ''}</nav>` : ''}${attribution}</div>`;
}

function actionLink(route, label, kind = 'btn-dark') {
  return `<a class="btn ${kind}" href="#${esc(route)}">${tr(label)}</a>`;
}

function sidebar() {
  const action = isCandidate() ? actionLink('matches', 'matches') : actionLink('profile', 'createProfile');
  const channel = external(state.config.telegram_channel, tr('tgJoin'));
  return `<aside class="side"><section class="fit-panel"><span class="side-icon">${icon('spark')}</span><h3>${tr('fitTitle')}</h3><p>${tr('fitText')}</p>${isEmployer() ? actionLink('employers', 'employers') : action}${state.config.demo ? `<a class="side-link" href="#demo">${tr('demo')}</a>` : ''}</section>
    <section class="telegram-panel"><span class="side-icon">${icon('telegram')}</span><h3>${tr('tgTitle')}</h3><p>${tr(channel ? 'tgText' : 'tgPending')}</p>${channel || (state.config.telegram_bot ? actionLink('profile', 'tgSet', 'btn-light') : '')}</section></aside>`;
}

function discover() {
  return `<div class="wrap"><section class="hero"><div class="hero-inner"><p class="eyebrow">${tr('region')}</p><h1>${tr('heroTitle')}<span>${tr('heroAccent')}</span></h1><p>${tr('heroText')}</p>
    <form class="search" id="search">${icon('search')}<input name="query" type="search" maxlength="180" aria-label="${tr('searchHint')}" placeholder="${tr('searchHint')}" value="${esc(state.filters.query)}"><button class="btn" type="submit">${tr('search')}</button></form></div></section>
    <div id="filters" class="filters"></div><section class="browse" id="browse" aria-labelledby="feed-heading"><div class="feed-layout"><div id="feed" aria-live="polite"></div>${sidebar()}</div></section></div>`;
}

function updateBrowse() {
  const filterBar = document.querySelector('#filters');
  const feed = document.querySelector('#feed');
  if (!feed || !filterBar) return;
  const category = ['', ...kinds].map((kind) => `<button class="chip" type="button" data-action="category" data-kind="${kind}" aria-pressed="${state.filters.kind === kind}">${icon(kind || 'all')}${tr(kind ? `${kind}s` : 'all')}</button>`).join('');
  filterBar.innerHTML = `<div class="category-list">${category}</div><label class="location-filter">${icon('location')}<select id="location-filter" aria-label="${tr('location')}"><option value="">${tr('allLocations')}</option>${state.locations.map((location) => `<option value="${esc(location)}" ${state.filters.location === location ? 'selected' : ''}>${place(location)}</option>`).join('')}</select></label>`;
  const itemCount = state.items.length;
  const heading = state.filters.query ? `${tr('opportunities')} · <bdi>${esc(state.filters.query)}</bdi>` : tr('opportunities');
  feed.innerHTML = `<div class="feed-head"><div><h2 id="feed-heading">${heading}</h2><p>${tr(itemCount === 1 ? 'single' : 'count', {n: number(itemCount)})}${state.items.some((item) => item.demo) ? ` <span class="tag tag-demo">${tr('demoBadge')}</span>` : ''}</p></div>
    <label class="sort">${tr('sort')} <select id="sort"><option value="newest">${tr('newest')}</option><option value="deadline"${state.filters.sort === 'deadline' ? ' selected' : ''}>${tr('closing')}</option></select></label></div>
    ${itemCount ? `<div class="cards">${state.items.map((listing) => card(listing)).join('')}</div>` : empty('empty', 'emptyText', Object.values(state.filters).some((value) => value && value !== 'newest') ? `<button class="btn btn-light" data-action="reset">${tr('reset')}</button>` : '')}`;
}

async function fetchBrowse() {
  const requestId = ++browseId;
  const result = await request(`/api/listings?${new URLSearchParams(state.filters)}`);
  if (requestId !== browseId || current() !== 'discover') return;
  state.items = result.listings;
  state.locations = result.locations;
  updateBrowse();
}

function explanation(match, employer = false, limit) {
  const reasons = [];
  if (match.matched_skills.length) reasons.push(tr(employer ? 'candidateSkill' : 'skillReason', {skills: match.matched_skills.join(', ')}));
  if (match.same_location || match.remote_fit) reasons.push(tr('placeReason'));
  if (match.preferred_type && !employer) reasons.push(tr('typeReason'));
  if (match.language_fit && !employer) reasons.push(tr('langReason'));
  if (match.semantic_fit) reasons.push(tr('semanticReason'));
  return reasons.slice(0, limit).map((reason) => `<p class="reason">${icon('check')}${reason}</p>`).join('');
}

function matchCriteria(match) {
  const labels = {base: 'scoreBase', skills: 'scoreSkills', experience: 'scoreExperience', interest: 'scoreInterest',
    location: 'scoreLocation', language: 'scoreLanguage', semantic: 'scoreSemantic', feedback: 'scoreFeedback'};
  const format = new Intl.NumberFormat(language(), {maximumFractionDigits: 1, signDisplay: 'exceptZero'});
  const lines = Object.entries(match.criteria).filter(([key, value]) => key !== 'semantic' || value).map(([key, value]) =>
    `<div><dt>${tr(labels[key])}</dt><dd>${esc(format.format(value))}</dd></div>`).join('');
  const gaps = match.missing_skills.length ? `<p class="hint"><strong>${tr('scoreMissing')}</strong> · <bdi>${esc(match.missing_skills.join(', '))}</bdi></p>` : '';
  return `<details class="match-criteria"><summary>${tr('scoreDetails')}</summary><dl>${lines}</dl>${gaps}<p class="hint">${tr('scoreLimit')}</p></details>`;
}

function learningStep(next) {
  if (!next) return '';
  return `<div class="next-step"><strong>${tr('next')}</strong>${tr('gap', {skill: next.skill})}
    ${external(next.url, tr('course'), '')}</div>`;
}

function matchCard(item) {
  return `<div class="panel match-card">${card(item.listing, item.match.score)}${explanation(item.match)}${learningStep(item.match.next_step)}${matchCriteria(item.match)}</div>`;
}

async function matches() {
  if (!isCandidate()) {
    return `<div class="wrap page">${section('matches', 'signInMatches', actionLink('signin?next=matches', 'signIn'))}
      ${state.config.demo ? `<div class="panel narrow"><h2>${tr('demoTitle')}</h2><p class="muted">${tr('fitText')}</p>${actionLink('demo', 'demo', 'btn-light')}</div>` : ''}</div>`;
  }
  const result = await request('/api/matches');
  return `<div class="wrap page">${section('matches', 'matchesText', actionLink('profile', 'editProfile'))}
    ${state.user.demo ? `<section class="panel demo-profile"><div><h2 dir="auto">${esc(state.user.profile.headline)}</h2><p class="muted" dir="auto">${esc(state.user.profile.resume)}</p></div>${actionLink('alerts', 'reminders', 'btn-light')}</section>` : ''}
    ${result.matches.length ? `<div class="cards">${result.matches.map(matchCard).join('')}</div>` : empty('noMatches', result.ready ? 'noActiveText' : 'noMatchesText')}</div>`;
}

function dashboardInsight(result) {
  const best = result.matches[0];
  const action = best ? actionLink('matches', 'seeAllMatches', 'btn-light') : result.ready ?
    actionLink('discover', 'browseOpportunities', 'btn-light') : actionLink('profile', 'editProfile');
  const insight = `<div class="dashboard-panel-head"><div class="dashboard-panel-title">
    <span class="dashboard-icon">${icon('spark')}</span><h2>${tr('matchInsights')}</h2></div>${action}</div>`;
  if (!best) {
    const title = result.ready ? 'noMatches' : 'prepareMatches';
    const description = result.ready ? 'noActiveText' : 'prepareMatchesText';
    return `<section class="panel dashboard-insight">${insight}<h3>${tr(title)}</h3><p class="muted">${tr(description)}</p></section>`;
  }

  const {listing, match} = best;
  const details = [listing.organization, listing.location].filter(Boolean).map(esc).join(' · ');
  return `<section class="panel dashboard-insight">${insight}<div class="dashboard-insight-grid">
    <div><div class="dashboard-match-head"><h3><a class="card-title" href="#${esc(listingRoute(listing.id))}" dir="auto">${esc(listingCopy(listing).title)}</a></h3>
    <span class="match-score">${tr('score', {n: number(match.score)})}</span></div>
    ${details ? `<p class="org"><bdi>${details}</bdi>${listing.demo ? ` · ${tr('demoDetail')}` : ''}</p>` : ''}
    ${explanation(match, false, 2)}${matchCriteria(match)}</div>
    ${match.next_step ? `<div>${learningStep(match.next_step)}</div>` : ''}</div></section>`;
}

function profileCompletion(profile) {
  const fields = [
    ['headline', Boolean(profile.headline?.trim()), 'profile-basics'],
    ['skills', Boolean(profile.skills?.length), 'profile-skills'],
    ['profileExperience', [profile.resume, profile.summary, profile.education, profile.training].some((value) => value?.trim()) ||
      Boolean(profile.employment?.some((entry) => entry.title) || profile.education_entries?.some((entry) => entry.degree) ||
        profile.training_entries?.some((entry) => entry.title)), 'profile-work'],
    ['locationPreference', Boolean(profile.location?.trim() || profile.remote), 'profile-preferences'],
    ['languages', Boolean(profile.languages?.length), 'profile-languages'],
    ['interests', Boolean(profile.interests?.length), 'profile-preferences'],
  ];
  const completed = fields.filter(([, filled]) => filled).length;
  const percentage = new Intl.NumberFormat(language(), {style: 'percent', maximumFractionDigits: 0}).format(completed / fields.length);
  return {fields, completed, percentage};
}

function completionMeter({fields, completed}) {
  return `<progress class="profile-progress" max="${fields.length}" value="${completed}" aria-label="${tr('profileCompletion')}"></progress>
    <p class="hint">${tr('completionCount', {done: number(completed), total: number(fields.length)})}</p>`;
}

function dashboardProfile(profile) {
  const completion = profileCompletion(profile);
  const {fields, completed, percentage} = completion;
  const checklist = fields.map(([label, filled]) => `<li>
    <span class="profile-check${filled ? ' profile-check-done' : ''}">${filled ? icon('check') : ''}</span>
    <span>${tr(label)}</span><small>${tr(filled ? 'profileAdded' : 'profileMissing')}</small></li>`).join('');
  return `<section class="panel dashboard-profile"><div class="dashboard-panel-head"><div class="dashboard-panel-title">
    <span class="dashboard-icon">${icon('person')}</span><h2>${tr('profileCompletion')}</h2></div>
    <strong class="completion-score">${esc(percentage)}</strong></div>
    ${completionMeter(completion)}
    <ul class="profile-checklist">${checklist}</ul>
    ${actionLink('profile', completed === fields.length ? 'editProfile' : 'completeProfile', 'btn-light')}</section>`;
}

function dashboardApplications(applications) {
  const rows = applications.slice(0, 4).map(({listing, outcome, active}) => {
    const title = active ? `<a class="card-title" href="#${esc(listingRoute(listing.id))}" dir="auto">${esc(listingCopy(listing).title)}</a>` :
      `<strong dir="auto">${esc(listingCopy(listing).title)}</strong>`;
    return `<div class="activity-row"><div>${title}<p class="muted"><bdi>${esc(listing.organization)}</bdi>${active ? '' : ` · ${tr('inactive')}`}</p></div>
      <span class="tag ${outcome === 'hired' ? 'tag-good' : ''}">${tr(outcome)}</span></div>`;
  }).join('');
  return `<section class="panel"><div class="dashboard-panel-head"><div class="dashboard-panel-title">
    <span class="dashboard-icon">${icon('application')}</span><h2>${tr('recentApplications')}</h2></div>
    ${actionLink('applications', 'seeAllApplications', 'btn-light')}</div>
    ${rows || `<div class="dashboard-empty"><p>${tr('noApplications')}</p>${actionLink('discover', 'browseOpportunities', 'btn-light')}</div>`}</section>`;
}

async function dashboard() {
  if (!isCandidate()) {
    const action = isEmployer() ? actionLink('employers', 'employers') : actionLink('signin?next=dashboard', 'signIn');
    return `<div class="wrap page">${section('dashboard', 'dashboardCandidateText', action)}</div>`;
  }
  const account = state.user;
  const [result] = await Promise.all([request('/api/matches'), loadActivity()]);
  const profile = account.profile || {};
  const applications = state.activity.filter(submitted);
  const stats = [
    ['matches', 'rankedMatches', 'spark', result.matches.length], ['applications', 'myApplications', 'application', applications.length],
    ['saved', 'savedOpportunities', 'save', state.activity.filter((item) => item.saved).length], ['alerts', 'deadlineAlerts', 'bell', state.alerts.length],
  ];
  const overview = stats.map(([route, label, symbol, total]) => `<a class="panel dashboard-stat" data-category="${route}" href="#${route}">
    <span class="dashboard-icon">${icon(symbol)}</span><strong>${number(total)}</strong><span>${tr(label)}</span></a>`).join('');
  const shortcuts = [['matches', 'matches', 'spark'], ['profile', 'editProfile', 'person'], ['applications', 'myApplications', 'application'],
    ['saved', 'savedOpportunities', 'save'], ['alerts', 'deadlineAlerts', 'bell'], ['settings', 'accountSettings', 'settings']];
  const quickActions = shortcuts.map(([route, label, symbol]) => `<a href="#${route}">${icon(symbol)}<span>${tr(label)}</span></a>`).join('');
  const today = state.config.today;
  return `<div class="wrap page candidate-dashboard"><section class="dashboard-welcome"><div class="dashboard-greeting">
      ${accountAvatar(account.name)}<div><h1>${tr('welcomeBack', {name: account.name})}</h1>
      ${today ? `<time datetime="${esc(today)}">${esc(dateLabel(today))}</time>` : ''}</div></div>
      <a class="btn" href="#discover">${icon('search')}${tr('browseOpportunities')}</a></section>
    <div class="dashboard-stats">${overview}</div>${dashboardInsight(result)}
    <div class="dashboard-grid"><div>${dashboardProfile(profile)}${dashboardApplications(applications)}</div>
      <aside><section class="panel"><div class="dashboard-panel-head"><div class="dashboard-panel-title">
        <span class="dashboard-icon">${icon('person')}</span><h2>${tr('profileStatus')}</h2></div></div>
        <div class="dashboard-visibility"><span>${tr('privacy')}</span><strong class="tag ${account.consent ? 'tag-good' : ''}">
        ${tr(account.consent ? 'profileVisible' : 'demoPrivate')}</strong></div>
        ${actionLink('profile', 'editProfile', 'btn-light')}</section>
      <section class="panel"><div class="dashboard-panel-head"><div class="dashboard-panel-title"><span class="dashboard-icon">${icon('all')}</span>
        <h2>${tr('quickActions')}</h2></div></div><div class="dashboard-shortcuts">${quickActions}</div></section></aside></div></div>`;
}

async function demoPage() {
  const {candidates, employers, jobs, samples, telegram} = await request('/api/demo');
  state.demoSamples = samples;
  const stats = [[jobs, 'sampleJobs'], [candidates.length, 'sampleCandidates'], [employers.length, 'sampleEmployers']];
  const candidateOptions = candidates.map(({account, name, headline, consent}) => [account,
    [esc(name), esc(headline), consent ? '' : tr('demoPrivate')].filter(Boolean).join(' · ')]);
  const employerOptions = employers.map(({account, name}) => [account, esc(name)]);
  const caseOptions = [['en', esc(locales.en)], ['ckb', esc(locales.ckb)], ['kmr', esc(locales.kmr)], ['ar', esc(locales.ar)],
    ['duplicate', tr('demoDuplicate')], ['scam', tr('demoScam')], ['expired', tr('demoExpired')]];
  const messages = [['new', 'demoPublic'], ['match', 'demoNewMatch'], ['reminder', 'demoReminder']];
  return `<div class="wrap page">${section('demoTitle', 'demoIntro')}
    <div class="demo-stats">${stats.map(([amount, label]) => `<div class="panel demo-stat"><strong>${number(amount)}</strong><span>${tr(label)}</span></div>`).join('')}</div>
    <div class="cards demo-tools"><section class="panel"><span class="side-icon">${icon('spark')}</span><h2>${tr('tryCandidate')}</h2><p class="muted">${tr('candidateDemoHelp')}</p>
      <form class="demo-switch-form">${selectField('account', 'candidate', candidateOptions)}${formError()}<button class="btn btn-dark" type="submit">${tr('demoCandidateButton')}</button></form></section>
      <section class="panel"><span class="side-icon">${icon('job')}</span><h2>${tr('tryEmployer')}</h2><p class="muted">${tr('employerDemoHelp')}</p>
      <form class="demo-switch-form">${selectField('account', 'employer', employerOptions)}${formError()}<button class="btn btn-dark" type="submit">${tr('demoEmployerButton')}</button></form></section></div>
    <p class="demo-note hint">${tr('demoConsentTip')}</p>
    <div class="cards demo-tools"><section class="panel"><h2>${tr('demoPipeline')}</h2><p class="muted">${tr('demoPipelineHelp')}</p>
      <form id="demo-post">${selectField('preset', 'demoPreset', caseOptions)}${field('text', 'demoRaw', samples.en, {control: 'textarea', required: true, max: 6000, extra: 'dir="auto" rows="6"'})}
      ${formError()}<button class="btn btn-dark" type="submit">${tr('demoCheck')}</button></form><div id="demo-result" aria-live="polite"></div></section>
      <div>${Object.keys(telegram).length ? `<section class="panel demo-messages"><h2>${tr('demoTelegram')}</h2><p class="muted">${tr('demoTelegramHelp')}</p>
      ${messages.map(([key, label]) => `<details><summary>${tr(label)}</summary><pre dir="auto">${esc(telegram[key])}</pre></details>`).join('')}</section>` : ''}
      <section class="panel"><h2>${tr('demoEvaluation')}</h2><p class="muted">${tr('demoEvaluationHelp')}</p>
      <button class="btn btn-light" type="button" data-action="evaluate-demo">${tr('demoEvaluate')}</button><div id="demo-evaluation" aria-live="polite"></div></section></div></div></div>`;
}

function demoPostResult(posting) {
  const outcomes = {active: 'demoActiveResult', duplicate: 'demoDuplicateResult', flagged: 'demoFlaggedResult',
    expired: 'demoExpiredResult', review: 'demoReviewResult'};
  const badge = posting.status === 'active' ? 'tag-good' : 'tag-warm';
  const notices = {upfront_payment: 'demoFlagUpfront', guaranteed_income: 'demoFlagIncome',
    credentials_requested: 'demoFlagCredentials', unreadable_deadline: 'demoFlagDeadline'};
  const values = [[tr('type'), tr(posting.kind)], [tr('location'), place(posting.location)],
    [tr('deadline'), posting.deadline ? esc(dateLabel(posting.deadline)) : tr('dateMissing')],
    [tr('language'), esc(locales[posting.language])]];
  const requirements = posting.requirements.length ? `<p class="hint"><strong>${tr('requirements')}</strong> · <bdi>${esc(posting.requirements.join(' · '))}</bdi></p>` : '';
  const reasons = posting.flags.filter((flag) => notices[flag]).map((flag) => `<p class="hint">${tr(notices[flag])}</p>`).join('');
  const duplicate = posting.duplicate_of;
  return `<div class="demo-result"><span class="tag ${badge}">${tr(outcomes[posting.status])}</span><h3 dir="auto">${esc(posting.title)}</h3>
    <dl class="demo-result-list">${values.map(([key, value]) => `<div><dt>${key}</dt><dd>${value}</dd></div>`).join('')}</dl>${requirements}${reasons}
    ${duplicate ? `<a href="#${esc(listingRoute(duplicate.id))}" class="btn-link">${esc(duplicate.title)}</a>` : ''}</div>`;
}

function demoEvaluationResult({evaluation: result, posts}) {
  const pct = new Intl.NumberFormat(language(), {style: 'percent', maximumFractionDigits: 1});
  const decimal = new Intl.NumberFormat(language(), {maximumFractionDigits: 3});
  const extraction = ['deadline', 'location', 'requirements'].map((key) => result.extraction[key]);
  const exampleCount = extraction.reduce((total, field) => total + field.examples, 0);
  const accuracy = extraction.reduce((total, field) => total + field.accuracy * field.examples, 0) / exampleCount;
  const items = [['demoExtraction', pct.format(accuracy)], ['demoDuplicateF1', decimal.format(result.duplicates.f1)],
    ['demoScamF1', decimal.format(result.scams.f1)], ['demoNdcg', decimal.format(result.matching.mean_ndcg)],
    ['demoFreshness', `${number(result.freshness.expired_shown)}/${number(result.freshness.labelled_expired)}`]];
  return `<div class="demo-result"><p class="hint">${tr('demoEvaluationResult', {n: number(posts)})}</p>
    <dl class="demo-result-list">${items.map(([key, value]) => `<div><dt>${tr(key)}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl></div>`;
}

function field(key, label, value = '', options = {}) {
  const {control = 'input', type = 'text', max = 120, required = false, placeholder = '', hint = '', min = '', extra = ''} = options;
  const attrs = `name="${key}" maxlength="${max}"${required ? ' required' : ''}${placeholder ? ` placeholder="${tr(placeholder)}"` : ''}${min ? ` min="${esc(min)}"` : ''} ${extra}`;
  const input = control === 'textarea' ? `<textarea ${attrs}>${esc(value)}</textarea>` : `<input ${attrs} type="${type}" value="${esc(value)}">`;
  return `<label class="field">${tr(label)}${input}${hint ? `<small>${tr(hint)}</small>` : ''}</label>`;
}

function selectField(key, label, options, selection = '') {
  const choices = options.map(([value, text]) => `<option value="${esc(value)}"${value === selection ? ' selected' : ''}>${text}</option>`).join('');
  return `<label class="field">${tr(label)}<select name="${key}">${choices}</select></label>`;
}

function checkField(key, label, checked, value = 'on') {
  return `<label class="check"><input name="${key}" type="checkbox" value="${esc(value)}"${checked ? ' checked' : ''}>${label}</label>`;
}

function formError() {
  return '<div class="error" role="alert" hidden></div>';
}

function auth(signup) {
  const params = new URLSearchParams(location.hash.split('?')[1]);
  const employer = params.get('role') === 'employer';
  const role = employer ? 'employer' : 'candidate';
  const next = params.get('next') || state.returnTo;
  const nextQuery = next ? `?next=${encodeURIComponent(next)}` : '';
  return `<div class="wrap page"><section class="panel narrow auth-panel"><h1>${tr(signup ? 'signUp' : 'signIn')}</h1>
    <form id="${signup ? 'register' : 'login'}" data-next="${esc(next)}">
    ${signup ? field('name', 'name', '', {required: true, max: 80, extra: 'autocomplete="name"'}) : ''}
    ${field('email', 'email', '', {type: 'email', required: true, max: 254, extra: 'autocomplete="email"'})}
    ${field('password', 'password', '', {type: 'password', max: 128, required: true, hint: signup ? 'passwordHint' : '', extra: `autocomplete="${signup ? 'new-password' : 'current-password'}"${signup ? ' minlength="10"' : ''}`})}
    ${signup ? selectField('role', 'accountType', [['candidate', tr('candidate')], ['employer', tr('employer')]], role) + `<div id="employer-code"${employer ? '' : ' hidden'}>${field('code', 'employerCode', '', {max: 200, hint: state.config.employer_demo ? 'employerDemo' : '', extra: 'autocomplete="off"'})}</div>` : ''}
    ${formError()}<button class="btn btn-dark" type="submit">${tr(signup ? 'signUp' : 'signIn')}</button></form>
    <p class="hint check-block">${tr(signup ? 'already' : 'newAccount')} <a class="btn-link" href="#${signup ? 'signin' : 'signup'}${esc(nextQuery)}">${tr(signup ? 'signIn' : 'signUp')}</a></p></section></div>`;
}

const profileTextFields = ['first_name', 'last_name', 'headline', 'contact', 'phone', 'gender', 'birth_month', 'birth_year', 'nationality',
  'summary', 'resume', 'education', 'training', 'location'];
const profileEntryFields = {
  employment: ['title', 'company', 'location', 'start_month', 'start_year', 'current', 'end_month', 'end_year', 'description'],
  education_entries: ['degree', 'study', 'institution', 'year'],
  training_entries: ['title', 'provider', 'year', 'url', 'description'],
};
const professionalLinkFields = {
  linkedin: ['LinkedIn', 'https://linkedin.com/in/yourprofile'], github: ['GitHub', 'https://github.com/yourusername'],
  portfolio: ['profilePortfolio', 'https://yourwebsite.com'], behance: ['Behance', 'https://behance.net/yourprofile'],
  dribbble: ['Dribbble', 'https://dribbble.com/yourprofile'],
};
const maxProfileEntries = () => state.config.profile_max_entries || 20;
const cvFormats = ['pdf', 'docx', 'txt'];
const profileLanguageNames = Object.fromEntries(['en', 'ckb', 'ar'].map((locale) => [locale, new Intl.DisplayNames([locale], {type: 'language', fallback: 'none'})]));
const languageCatalog = () => state.config.profile_languages || {en: 'English', ku: 'Kurdish', ar: 'Arabic'};
const profileLanguageLabel = (code) => profileLanguageNames[language()].of(code) || languageCatalog()[code];
const languageSearchKey = (value) => value.normalize('NFKD').toLowerCase().replace(/\p{Mark}/gu, '').replace(/ك/g, 'ک').replace(/[يى]/g, 'ی').trim();

function savedProfileValues() {
  const person = state.user.profile || {};
  const [firstName, ...lastName] = state.user.name.trim().split(/\s+/);
  const values = {...person, first_name: person.first_name || firstName, last_name: person.first_name ? person.last_name : lastName.join(' ')};
  const entries = Object.entries(profileEntryFields).map(([kind, keys]) => [kind, (person[kind] || []).map((entry) =>
    Object.fromEntries(keys.map((key) => [key, key === 'current' ? Boolean(entry.current) : entry[key] || ''])))]);
  return {...Object.fromEntries(profileTextFields.map((key) => [key, values[key] || ''])),
    ...Object.fromEntries(entries), professional_links: person.professional_links || {},
    skills: person.skills || [], languages: person.languages || [], language_levels: person.language_levels || {}, interests: person.interests || [],
    remote: Boolean(person.remote), consent: state.user.consent};
}

function profileFormValues(form) {
  const data = new FormData(form);
  const skills = data.get('skills').split(/[,،\n;]/).map((item) => item.trim()).filter(Boolean);
  const languages = data.getAll('languages');
  const languageLevels = languages.map((code) => [code, data.get(`language-level-${code}`)]).filter(([, level]) => level);
  const links = Object.keys(professionalLinkFields).map((key) => [key, data.get(`professional-${key}`).trim()]).filter(([, url]) => url);
  const entries = Object.entries(profileEntryFields).map(([kind, keys]) => [kind,
    [...form.querySelectorAll(`[data-profile-entry="${kind}"]`)].map((row) => {
      const entry = Object.fromEntries(keys.map((key) => {
        const input = row.querySelector(`[name="entry-${key}"]`);
        return [key, key === 'current' ? input.checked : input.value.trim()];
      }));
      if (entry.current) entry.end_year = entry.end_month = '';
      return entry;
    }).filter((entry) => Object.values(entry).some(Boolean))]);
  return {...Object.fromEntries(profileTextFields.map((key) => [key, data.get(key)?.trim() || ''])), skills: [...new Set(skills)],
    ...Object.fromEntries(entries), professional_links: Object.fromEntries(links),
    languages, language_levels: Object.fromEntries(languageLevels), interests: data.getAll('interests'),
    remote: data.has('remote'), consent: data.has('consent')};
}

function sameProfile(left, right) {
  return profileTextFields.every((key) => left[key] === right[key]) && left.remote === right.remote && left.consent === right.consent &&
    ['skills', 'languages', 'interests'].every((key) => left[key].length === right[key].length && left[key].every((value) => right[key].includes(value))) &&
    left.languages.every((code) => left.language_levels[code] === right.language_levels[code]) &&
    Object.keys(professionalLinkFields).every((key) => left.professional_links[key] === right.professional_links[key]) &&
    Object.keys(profileEntryFields).every((kind) => JSON.stringify(left[kind]) === JSON.stringify(right[kind]));
}

function profileLanguageRows(codes, levels) {
  if (!codes.length) return `<p class="profile-language-empty">${tr('profileNoLanguages')}</p>`;
  const choices = state.config.language_levels || ['basic', 'conversational', 'professional', 'fluent', 'native'];
  return codes.map((code) => {
    const label = profileLanguageLabel(code);
    const options = [['', tr('profileChooseLevel')], ...choices.map((level) => [level, tr(`languageLevel_${level}`)])];
    return `<div class="profile-language-row"><input type="hidden" name="languages" value="${esc(code)}">
      <strong>${esc(label)}</strong><div class="field profile-language-level"><select name="language-level-${esc(code)}" aria-label="${tr('profileLanguageLevel', {name: label})}">
      ${options.map(([value, text]) => `<option value="${esc(value)}"${value === (levels[code] || '') ? ' selected' : ''}>${text}</option>`).join('')}</select></div>
      <button class="icon-btn" type="button" data-action="language-remove" data-code="${esc(code)}" aria-label="${tr('profileRemoveLanguage', {name: label})}">${icon('close')}</button></div>`;
  }).join('');
}

function profileLanguagePicker(person) {
  return `<p class="hint profile-language-intro">${tr('profileLanguageDetails')}</p>
    <div class="profile-language-picker"><label class="field profile-language-search">${tr('profileSearchLanguages')}
      <span>${icon('search')}<input id="profile-language-query" type="search" role="combobox" aria-autocomplete="list" aria-expanded="false"
        aria-controls="profile-language-options" aria-describedby="profile-language-hint" autocomplete="off" maxlength="80"
        placeholder="${tr('profileLanguagePlaceholder')}"></span></label>
      <div class="profile-language-menu" hidden><div id="profile-language-options" role="listbox" aria-label="${tr('languages')}"></div>
        <p id="profile-language-no-results" class="hint" role="status" hidden>${tr('profileNoLanguageMatches')}</p></div></div>
    <p id="profile-language-hint" class="hint">${tr('profileSearchLanguageHint')}</p>
    <div id="profile-language-rows">${profileLanguageRows(person.languages, person.language_levels)}</div>`;
}

function closeLanguageOptions(input) {
  input.setAttribute('aria-expanded', 'false');
  input.removeAttribute('aria-activedescendant');
  input.form.querySelector('.profile-language-menu').hidden = true;
}

function showLanguageOptions(input, showAll = false) {
  const query = languageSearchKey(input.value);
  input.removeAttribute('aria-activedescendant');
  if (!query && !showAll) return closeLanguageOptions(input);
  const form = input.form;
  const added = new Set(new FormData(form).getAll('languages'));
  const options = Object.entries(languageCatalog()).flatMap(([code, english]) => {
    const label = profileLanguageLabel(code);
    const names = [label, english, ...(code === 'ku' ? ['کوردی', 'الكردية', 'Kurdî'] : []), ...(code === 'ar' ? ['العربية'] : [])].map(languageSearchKey);
    if (added.has(code) || !names.some((name) => name.includes(query))) return [];
    return [{code, label, starts: names.some((name) => name.startsWith(query))}];
  }).sort((left, right) => Number(right.starts) - Number(left.starts) || left.label.localeCompare(right.label, language()));
  form.querySelector('#profile-language-options').innerHTML = options.map(({code, label}) => `<button type="button" role="option" tabindex="-1"
    id="profile-language-option-${esc(code)}" aria-selected="false" data-action="language-add" data-code="${esc(code)}">${esc(label)}</button>`).join('');
  form.querySelector('#profile-language-no-results').hidden = Boolean(options.length);
  form.querySelector('.profile-language-menu').hidden = false;
  input.setAttribute('aria-expanded', 'true');
}

function changeProfileLanguage(form, code, adding) {
  const {languages, language_levels: levels} = profileFormValues(form);
  const codes = adding ? [...new Set([...languages, code])] : languages.filter((value) => value !== code);
  form.querySelector('#profile-language-rows').innerHTML = profileLanguageRows(codes, levels);
  const input = form.querySelector('#profile-language-query');
  input.value = '';
  closeLanguageOptions(input);
  if (adding) form.querySelector(`[name="language-level-${CSS.escape(code)}"]`)?.focus({preventScroll: true});
  else input.focus({preventScroll: true});
  refreshProfileEditor(form);
}

function languageKeydown(event) {
  const input = event.target;
  if (event.isComposing || !['ArrowDown', 'ArrowUp', 'Enter', 'Escape'].includes(event.key)) return;
  const expanded = input.getAttribute('aria-expanded') === 'true';
  if (event.key === 'Escape' && !expanded) return;
  event.preventDefault();
  if (event.key === 'Escape') return closeLanguageOptions(input);
  if (!expanded && event.key === 'Enter') return;
  if (!expanded) showLanguageOptions(input, true);
  const options = [...input.form.querySelectorAll('#profile-language-options [role="option"]')];
  if (!options.length) return;
  const index = options.findIndex((option) => option.id === input.getAttribute('aria-activedescendant'));
  if (event.key === 'Enter') return changeProfileLanguage(input.form, options[Math.max(0, index)].dataset.code, true);
  const next = event.key === 'ArrowDown' ? (index + 1) % options.length : index < 1 ? options.length - 1 : index - 1;
  options[index]?.setAttribute('aria-selected', 'false');
  options[next].setAttribute('aria-selected', 'true');
  input.setAttribute('aria-activedescendant', options[next].id);
  options[next].scrollIntoView({block: 'nearest'});
}

function profileBreadcrumb(label) {
  return `<nav class="profile-breadcrumb" aria-label="${tr('profileNavigation')}"><a href="#dashboard">${tr('dashboard')}</a>
    <span aria-hidden="true">/</span><a href="#profile">${tr('myProfile')}</a><span aria-hidden="true">/</span><span aria-current="page">${tr(label)}</span></nav>`;
}

function profileSetup() {
  const choices = [['import', 'profileImportTitle', 'profileImportChoice', 'upload'], ['edit', 'profileManualTitle', 'profileManualChoice', 'edit']];
  return `<div class="wrap page profile-workspace">${section('profileSetupTitle', 'profileSetupText')}
    <div class="profile-choices">${choices.map(([mode, title, description, symbol]) => `<a href="#profile?mode=${mode}" class="panel profile-choice">
      <span class="dashboard-icon">${icon(symbol)}</span><h2>${tr(title)}</h2><p>${tr(description)}</p></a>`).join('')}</div></div>`;
}

function profileImportPage() {
  return `<div class="wrap page profile-workspace">${profileBreadcrumb('profileImportTitle')}
    ${section('profileImportTitle', 'profileImportText', actionLink('profile?mode=edit', 'profileManualTitle', 'btn-light'))}
    <section class="panel profile-upload"><form id="cv-file-form">
      <label id="cv-drop" class="cv-drop"><input type="file" name="cv" accept=".pdf,.docx,.txt" aria-label="${tr('cvChoose')}" aria-describedby="cv-file-formats" required>
      <span class="dashboard-icon">${icon('upload')}</span><strong id="cv-file-name" dir="auto">${tr('cvChoose')}</strong><span id="cv-file-formats" class="hint">${tr('cvFormats')}</span></label>
      ${formError()}<div class="form-actions"><button class="btn btn-dark" type="submit" disabled>${icon('spark')}${tr('cvRead')}</button></div></form>
      <details class="cv-paste"><summary>${tr('cvPaste')}</summary><form id="cv-paste-form">
      ${field('cvText', 'cv', '', {control: 'textarea', max: 14000, required: true, extra: 'dir="auto"'})}${formError()}
      <button class="btn btn-light" type="submit">${tr('cvRead')}</button></form></details>
      <p class="cv-privacy hint">${icon('shield')}${tr('cvFilePrivacy')}</p></section></div>`;
}

function editorProgress(completion) {
  const missing = completion.fields.find(([, filled]) => !filled);
  return `<div class="dashboard-panel-head"><h2>${tr('profileCompletion')}</h2><strong class="completion-score">${esc(completion.percentage)}</strong></div>
    ${completionMeter(completion)}
    ${missing ? `<button type="button" class="btn-link" data-action="profile-section" data-section="${missing[2]}">${tr('profileNextField', {field: t(missing[0])})}</button>` : `<p class="hint">${tr('profileAllSet')}</p>`}`;
}

const profileToday = () => state.config.today || new Date().toISOString().slice(0, 10);
const profileYear = () => Number(profileToday().slice(0, 4));
const profileDegreeChoices = () => (state.config.profile_degrees || ['secondary', 'vocational', 'diploma', 'associate', 'bachelors', 'masters', 'doctorate', 'other'])
  .map((degree) => [degree, tr(`profileDegree_${degree}`)]);

function profileDateFields(prefix, label, value, disabled = false) {
  const monthFormat = new Intl.DateTimeFormat(language(), {month: 'long', timeZone: 'UTC'});
  const yearFormat = new Intl.NumberFormat(language(), {useGrouping: false});
  const months = Array.from({length: 12}, (_, index) => [String(index + 1).padStart(2, '0'), esc(monthFormat.format(Date.UTC(2020, index, 1)))]);
  const years = Array.from({length: profileYear() - 1899}, (_, index) => {
    const year = profileYear() - index;
    return [String(year), esc(yearFormat.format(year))];
  });
  return `<fieldset class="profile-date-group"${prefix === 'entry-end_' ? ' data-work-end-date' : ''}${disabled ? ' disabled' : ''}>
    <legend>${tr(label)}</legend><div class="profile-date-parts">
    ${selectField(`${prefix}month`, 'profileMonth', [['', tr('profileMonth')], ...months], value.month)}
    ${selectField(`${prefix}year`, 'profileYear', [['', tr('profileYear')], ...years], value.year)}</div></fieldset>`;
}

function profilePersonalFields(person) {
  const genders = (state.config.profile_genders || ['woman', 'man', 'nonbinary', 'another', 'undisclosed']).map((value) => [value, tr(`profileGender_${value}`)]);
  return `<div class="field-grid">
    ${field('first_name', 'profileFirstName', person.first_name, {max: 80, required: true, extra: 'autocomplete="given-name" dir="auto"'})}
    ${field('last_name', 'profileLastName', person.last_name, {max: 80, extra: 'autocomplete="family-name" dir="auto"'})}
    ${field('headline', 'headline', person.headline, {placeholder: 'headlineHint', max: 100, extra: 'autocomplete="organization-title" dir="auto"'})}
    ${field('phone', 'profilePhone', person.phone, {type: 'tel', max: 40, placeholder: '+964 750 000 0000', extra: 'autocomplete="tel" dir="ltr"'})}
    ${field('contact', 'contact', person.contact, {max: 254, type: 'email', extra: 'dir="ltr"', hint: 'profileContactHint'})}
    </div><details class="profile-more"${person.gender || person.birth_year || person.nationality ? ' open' : ''}>
    <summary>${tr('profilePrivateDetails')}</summary><p class="hint">${tr('profilePrivateDetailsHint')}</p><div class="field-grid">
    ${selectField('gender', 'profileGender', [['', tr('profileSelectGender')], ...genders], person.gender)}
    ${field('nationality', 'profileNationality', person.nationality, {max: 100, extra: 'dir="auto"'})}
    ${profileDateFields('birth_', 'profileDateOfBirth', {month: person.birth_month, year: person.birth_year})}
    </div></details>`;
}

function profileLinksFields(person) {
  return `<div class="field-grid">${Object.entries(professionalLinkFields).map(([key, [label, placeholder]]) =>
    field(`professional-${key}`, label, person.professional_links[key], {type: 'url', max: 500, placeholder, extra: 'dir="ltr"'})).join('')}</div>`;
}

function profileEntryTitle(kind, entry) {
  return (kind === 'education_entries' ? (entry.degree && t(`profileDegree_${entry.degree}`)) : entry.title) || t('profileNewEntry');
}

function profileEntry(kind, entry = {}) {
  const year = (label, max) => field('entry-year', label, entry.year, {type: 'number', min: 1900, placeholder: String(profileYear() - 1), extra: `max="${max}" step="1"`});
  const text = (key, label, options = {}) => field(`entry-${key}`, label, entry[key], {extra: 'dir="auto"', ...options});
  let contents;
  if (kind === 'employment') {
    contents = `<div class="field-grid">${text('title', 'profileJobTitle', {placeholder: 'profileJobTitleHint'})}
      ${text('company', 'profileCompany', {placeholder: 'profileCompanyHint', extra: 'dir="auto" list="profile-companies"'})}</div>
      ${text('location', 'profileJobLocation', {placeholder: 'profileJobLocationHint'})}
      <div class="field-grid profile-work-dates">${profileDateFields('entry-start_', 'profileStartDate', {month: entry.start_month, year: entry.start_year})}
      <div>${profileDateFields('entry-end_', 'profileEndDate', {month: entry.end_month, year: entry.end_year}, entry.current)}
      ${checkField('entry-current', tr('profileCurrentRole'), entry.current)}</div></div>
      ${text('description', 'profileJobSummary', {control: 'textarea', max: 500, placeholder: 'profileJobSummaryHint'})}
      <p class="hint profile-entry-count" data-work-summary-count>${number(entry.description?.length || 0)} / ${number(500)}</p>`;
  } else if (kind === 'education_entries') {
    contents = `<div class="field-grid">
      ${selectField('entry-degree', 'profileDegree', [['', tr('profileSelectDegree')], ...profileDegreeChoices()], entry.degree)}
      ${text('study', 'profileFieldOfStudy', {placeholder: 'profileFieldOfStudyHint'})}
      ${text('institution', 'profileInstitution', {placeholder: 'profileInstitutionHint'})}${year('profileGraduationYear', profileYear() + 10)}</div>`;
  } else {
    contents = `<div class="field-grid profile-course-grid">
      ${text('title', 'profileCourseName', {max: 140, placeholder: 'profileCourseNameHint'})}
      ${text('provider', 'profileCourseProvider', {placeholder: 'profileCourseProviderHint'})}${year('profileCompletionYear', profileYear())}</div>
      <details class="profile-more"${entry.url || entry.description ? ' open' : ''}><summary>${tr('profileMoreDetails')}</summary>
      ${text('url', 'profileCredentialUrl', {type: 'url', max: 500, placeholder: 'https://', extra: 'dir="ltr"'})}
      ${text('description', 'profileCourseDescription', {control: 'textarea', max: 500, hint: 'profileCourseDescriptionHint'})}</details>`;
  }
  return `<div class="profile-entry" data-profile-entry="${kind}"><div class="profile-entry-head"><strong data-profile-entry-title dir="auto">${esc(profileEntryTitle(kind, entry))}</strong>
    <button type="button" class="btn btn-light profile-remove-entry" data-action="profile-entry-remove">${icon('close')}${tr('profileRemoveEntry')}</button></div>${contents}</div>`;
}

function experienceDuration(roles) {
  function ordinal(year, month) {
    return year && month ? Number(year) * 12 + Number(month) - 1 : null;
  }
  const [year, month] = profileToday().split('-');
  const now = ordinal(year, month);
  const spans = roles.filter((role) => role.title).map((role) => [ordinal(role.start_year, role.start_month),
    role.current ? now : ordinal(role.end_year, role.end_month)])
    .filter(([start, end]) => start !== null && end !== null && start <= end && end <= now).sort(([left], [right]) => left - right);
  let months = 0;
  let last = -1;
  for (const [start, end] of spans) {
    months += Math.max(0, end - Math.max(start, last + 1) + 1);
    last = Math.max(last, end);
  }
  const years = Math.floor(months / 12);
  const remainder = months % 12;
  return months ? [years && t('profileExperienceYears', {n: number(years)}), remainder && t('profileExperienceMonths', {n: number(remainder)})].filter(Boolean).join(' ')
    : t('profileNoDatedExperience');
}

function profileHistoryFields(kind, rows, button) {
  return `<div data-profile-entries="${kind}">${rows.map((row) => profileEntry(kind, row)).join('')}</div>
    <button type="button" class="btn btn-light profile-add-entry" data-action="profile-entry-add" data-kind="${kind}"${rows.length >= maxProfileEntries() ? ' disabled' : ''}>${icon('plus')}${tr(button)}</button>`;
}

function profileNotes(key, label, value, max) {
  return value || key === 'resume' ? `<details class="profile-more profile-notes"${state.profileImported && value ? ' open' : ''}><summary>${tr(label)}</summary>
    ${field(key, label, value, {control: 'textarea', max, extra: 'dir="auto" rows="4"'})}</details>` : '';
}

function profileEditor(person) {
  const completion = profileCompletion(person);
  const interests = kinds.map((kind) => checkField('interests', tr(`${kind}s`), person.interests.includes(kind), kind)).join('');
  const sections = [
    ['profile-basics', 'profileBasics', 'person', profilePersonalFields(person)],
    ['profile-summary', 'profileSummary', 'application',
      `${field('summary', 'profileSummaryText', person.summary, {control: 'textarea', max: 1000, hint: 'profileSummaryHint', extra: 'dir="auto" rows="3"'})}
       ${profileNotes('resume', 'cv', person.resume, 14000)}`],
    ['profile-work', 'profileWorkHistory', 'job', `<p class="hint profile-section-intro">${tr('profileWorkIntro')}</p>
      <p class="profile-duration">${tr('profileTotalExperience')} <strong id="profile-work-duration">${esc(experienceDuration(person.employment))}</strong></p>
      <datalist id="profile-companies"></datalist>${profileHistoryFields('employment', person.employment, 'profileAddEmployment')}`],
    ['profile-education', 'profileEducation', 'scholarship', `<p class="hint profile-section-intro">${tr('profileEducationIntro')}</p>
      ${profileHistoryFields('education_entries', person.education_entries, 'profileAddEducation')}${profileNotes('education', 'profileEducationNotes', person.education, 1500)}`],
    ['profile-training', 'profileTraining', 'training', `<p class="hint profile-section-intro">${tr('profileTrainingIntro')}</p>
      ${profileHistoryFields('training_entries', person.training_entries, 'profileAddTraining')}${profileNotes('training', 'profileTrainingNotes', person.training, 1500)}`],
    ['profile-skills', 'skills', 'spark', field('skills', 'skills', person.skills.join(', '), {hint: 'skillsHint', max: 1500, extra: 'dir="auto"'})],
    ['profile-languages', 'languages', 'globe', profileLanguagePicker(person)],
    ['profile-links', 'profileLinks', 'link', `<p class="hint profile-section-intro">${tr('profileLinksIntro')}</p>${profileLinksFields(person)}`],
    ['profile-preferences', 'profilePreferences', 'location', `${field('location','location',person.location,{max:100,extra:'dir="auto"'})}
      <div class="check-block">${checkField('remote',tr('remote'),person.remote)}</div><fieldset><legend>${tr('interests')}</legend><div class="checks">${interests}</div></fieldset>`],
    ['profile-privacy', 'profilePrivacy', 'shield', `<p class="muted">${tr('privacyText')}</p>${checkField('consent',tr('consent'),person.consent)}`],
  ];
  const panels = sections.map(([id, label, symbol, contents]) => `<section class="panel profile-form-section" id="${id}" aria-labelledby="${id}-heading">
    <h2 id="${id}-heading" tabindex="-1">${icon(symbol)}${tr(label)}</h2>${contents}</section>`).join('');
  const jumpLinks = sections.map(([id, label, symbol], index) => `<button type="button" data-action="profile-section" data-section="${id}"${index === 0 ? ' aria-current="location"' : ''}>
    ${icon(symbol)}${tr(label)}</button>`).join('');
  const dirty = !sameProfile(person, savedProfileValues());
  return `<div class="wrap page profile-workspace">${profileBreadcrumb('editProfile')}
    ${section('myProfile','profileEditorText',actionLink('profile?mode=import','profileImportTitle','btn-light'))}
    <div class="profile-editor"><aside class="profile-sidebar"><section id="editor-progress" class="panel" data-completion="${completion.fields.map(([, filled]) => Number(filled)).join('')}">${editorProgress(completion)}</section>
    <nav class="panel profile-jumps" aria-label="${tr('profileOnThisPage')}"><h2>${tr('profileOnThisPage')}</h2>${jumpLinks}</nav></aside>
    <form id="profile-form">${state.profileImported ? `<p id="cv-draft-notice" class="profile-import-notice" role="status">${icon('spark')}${tr('cvDraftNotice')}</p>` : ''}
      ${panels}${telegramSettings()}
      <div class="profile-savebar">${formError()}<div><span class="profile-save-status${dirty ? ' is-dirty' : ''}" role="status">${tr(dirty ? 'profileUnsaved' : 'profileSaved')}</span>
      <button class="btn btn-dark" type="submit">${icon('check')}${tr('saveProfile')}</button></div></div>
    </form></div></div>`;
}

function profile() {
  if (!isCandidate()) return auth(true);
  const mode = new URLSearchParams(location.hash.split('?')[1]).get('mode');
  if (mode === 'import') return profileImportPage();
  const saved = savedProfileValues();
  if (mode !== 'edit' && !state.profileDraft && !profileCompletion(saved).completed && !saved.contact && !state.user.profile?.first_name) return profileSetup();
  return profileEditor(state.profileDraft || saved);
}

function markProfileSection(id) {
  for (const button of document.querySelectorAll('.profile-jumps button')) {
    if (button.dataset.section === id) button.setAttribute('aria-current', 'location');
    else button.removeAttribute('aria-current');
  }
}

function refreshProfileEditor(form) {
  const values = profileFormValues(form);
  const duration = form.querySelector('#profile-work-duration');
  const experience = experienceDuration(values.employment);
  if (duration.textContent !== experience) duration.textContent = experience;
  const dirty = !sameProfile(values, savedProfileValues());
  state.profileDraft = dirty ? values : null;
  const status = form.querySelector('.profile-save-status');
  const message = t(dirty ? 'profileUnsaved' : 'profileSaved');
  if (status.textContent !== message) status.textContent = message;
  status.classList.toggle('is-dirty', dirty);
  const completion = profileCompletion(values);
  const key = completion.fields.map(([, filled]) => Number(filled)).join('');
  const progress = document.querySelector('#editor-progress');
  if (key !== progress.dataset.completion) {
    progress.dataset.completion = key;
    progress.innerHTML = editorProgress(completion);
  }
}

function changeProfileEntries(action, button) {
  const form = button.form;
  if (action === 'profile-entry-add') {
    const list = form.querySelector(`[data-profile-entries="${button.dataset.kind}"]`);
    if (list.children.length >= maxProfileEntries()) return;
    list.insertAdjacentHTML('beforeend', profileEntry(button.dataset.kind));
    button.disabled = list.children.length >= maxProfileEntries();
    list.lastElementChild.querySelector('input, select').focus();
  } else {
    const entry = button.closest('[data-profile-entry]');
    const add = form.querySelector(`[data-action="profile-entry-add"][data-kind="${entry.dataset.profileEntry}"]`);
    const next = entry.nextElementSibling || entry.previousElementSibling;
    entry.remove();
    add.disabled = false;
    (next?.querySelector('.profile-remove-entry') || add).focus();
  }
  refreshProfileEditor(form);
}

async function loadProfileCompanies(list) {
  if (list.dataset.loaded) return;
  list.dataset.loaded = 'true';
  try {
    const {listings} = await request('/api/listings');
    const companies = [...new Set(listings.map((item) => item.organization).filter(Boolean))].sort();
    if (list.isConnected) list.innerHTML = companies.map((company) => `<option value="${esc(company)}"></option>`).join('');
  } catch {
    delete list.dataset.loaded;
  }
}

function cvFileIssue(file) {
  if (!file) return 'cvChoose';
  if (!file.size || file.size > (state.config.cv_max_bytes || 3000000)) return 'cvSize';
  if (!cvFormats.includes(file.name.split('.').pop().toLowerCase())) return 'cvFormat';
  return '';
}

function showCVSelection(input) {
  const file = input.files[0];
  const issue = cvFileIssue(file);
  input.form.querySelector('#cv-file-name').textContent = file?.name || t('cvChoose');
  input.form.querySelector('[type="submit"]').disabled = Boolean(issue) || input.form.getAttribute('aria-busy') === 'true';
  const error = input.form.querySelector('.error');
  error.textContent = file && issue ? t(issue) : '';
  error.hidden = !file || !issue;
}

async function importProfileCV(form, file) {
  const issue = cvFileIssue(file);
  if (issue) throw Error(t(issue));
  const userId = state.user.id;
  const {draft} = await request('/api/profile/import', file);
  if (!form.isConnected || state.user?.id !== userId) return;
  const profile = {...(state.profileDraft || savedProfileValues())};
  for (const key of ['headline', 'summary', 'resume', 'education', 'training', 'location']) {
    if (draft[key]) profile[key] = draft[key];
  }
  const skills = new Map([...profile.skills, ...draft.skills].map((skill) => [skill.toLowerCase(), skill]));
  profile.skills = [...skills.values()].slice(0, 24);
  profile.languages = [...new Set([...profile.languages, ...draft.languages])];
  state.profileDraft = profile;
  state.profileImported = true;
  go('profile?mode=edit');
}

function telegramSettings() {
  if (!state.config.telegram_bot || state.user.demo) return '';
  return `<section class="panel"><h2>${tr('tgSet')}</h2><p class="muted">${tr('tgPrivate')}</p><button class="btn btn-light" type="button" data-action="${state.user.telegram_connected ? 'tg-unlink' : 'tg-link'}">${tr(state.user.telegram_connected ? 'tgDisconnect' : 'tgLink')}</button><div id="telegram-link"></div></section>`;
}

function settings() {
  if (!state.user) return `<div class="wrap page">${section('accountSettings', 'accountSettingsText', actionLink('signin?next=settings', 'signIn'))}</div>`;
  const account = state.user;
  return `<div class="wrap page">${section('accountSettings', 'accountSettingsText')}
    <div class="cards settings-grid"><section class="panel"><h2>${tr('accountDetails')}</h2>
      <dl class="account-details"><div><dt>${tr('name')}</dt><dd dir="auto">${esc(account.name)}</dd></div>
      ${account.demo ? '' : `<div><dt>${tr('email')}</dt><dd dir="ltr">${esc(account.email)}</dd></div>`}
      <div><dt>${tr('accountType')}</dt><dd>${tr(isCandidate() ? 'candidate' : 'employer')}</dd></div></dl>
      ${isCandidate() ? actionLink('profile', 'editProfile', 'btn-light') : ''}</section>
    <section class="panel"><h2>${tr('preferences')}</h2>
      ${selectField('settings-locale', 'language', Object.entries(locales).map(([code, label]) => [code, esc(label)]), state.locale)}
      <button class="btn btn-light" type="button" data-theme-toggle aria-pressed="${isDark()}">${icon('moon')}${tr('darkMode')}</button>
    </section></div></div>`;
}

function outcomeSelect(id, outcome) {
  return `<label class="sort"><select class="outcome" data-id="${id}" aria-label="${tr('status')}"><option value="">${tr(outcome ? 'clearStatus' : 'status')}</option>${outcomes.map((name) => `<option value="${name}" ${name === outcome ? 'selected' : ''}>${tr(name)}</option>`).join('')}</select></label>`;
}

function activityPage(route) {
  const sections = {
    saved: ['savedOpportunities', 'savedText'], applications: ['myApplications', 'applicationsText'], alerts: ['deadlineAlerts', 'deadlineAlertsText'],
  };
  const [title, description] = sections[route];
  const header = section(title, description, !state.user ? actionLink(`signin?next=${route}`, 'signIn') : '');
  if (!isCandidate()) return `<div class="wrap page">${header}${isEmployer() ? actionLink('employers', 'employers', 'btn-light') : ''}</div>`;
  const alerts = state.alerts.map((item) => `<div class="activity-row"><a class="card-title" href="#${esc(listingRoute(item.id))}">${esc(listingCopy(item).title)}</a><span class="tag tag-warm">${tr('closes', {date: dateLabel(item.deadline)})}</span></div>`).join('');
  const reminders = alerts ? `<section class="panel"><h2>${tr('reminders')}</h2>${alerts}</section>` : '';
  if (route === 'alerts') return `<div class="wrap page">${header}${reminders || empty('noAlerts', '', actionLink('saved', 'savedOpportunities', 'btn-light'))}${telegramSettings()}</div>`;
  const isSaved = route === 'saved';
  const rows = state.activity.filter(isSaved ? (item) => item.saved : submitted).map(({listing, active, outcome}) => `<div class="activity-row"><div>
    ${active ? `<a href="#${esc(listingRoute(listing.id))}" class="card-title">${esc(listingCopy(listing).title)}</a>` : `<strong>${esc(listingCopy(listing).title)}</strong> <span class="tag">${tr('inactive')}</span>`}
    <p class="muted">${esc(listing.organization)}${listing.demo ? ` · ${tr('demoDetail')}` : ''}</p></div><div class="row-actions">${outcomeSelect(listing.id, outcome)}${saveBtn(listing)}</div></div>`).join('');
  return `<div class="wrap page">${header}${isSaved ? reminders : ''}${rows ? `<section class="panel">${rows}</section>` : empty(isSaved ? 'noSaved' : 'noApplications', '', actionLink('discover', 'discover', 'btn-light'))}</div>`;
}

function candidateCard(candidate) {
  const contact = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(candidate.contact) ? `<a class="btn btn-light" href="mailto:${esc(encodeURIComponent(candidate.contact))}">${esc(candidate.contact)}</a>` : '';
  const phone = candidate.phone ? `<span class="hint" dir="ltr">${esc(candidate.phone)}</span>` : '';
  const links = Object.entries(professionalLinkFields).map(([key, [label]]) => external(candidate.professional_links?.[key], tr(label))).join('');
  return `<div class="panel"><div class="card-top"><h3 dir="auto">${esc(candidate.name)}</h3><span class="match-score">${tr('score', {n: number(candidate.match.score)})}</span></div><p class="muted" dir="auto">${esc(candidate.headline)}${candidate.location ? ` · ${place(candidate.location)}` : ''}</p>${explanation(candidate.match, true)}${candidate.skills.length ? `<p class="hint" dir="auto">${esc(candidate.skills.join(', '))}</p>` : ''}${candidate.languages.length ? `<p class="hint" dir="auto">${esc(candidate.languages.map(profileLanguageLabel).join(', '))}</p>` : ''}${contact || phone || links ? `<div class="row-actions">${contact}${phone}${links}</div>` : ''}${matchCriteria(candidate.match)}</div>`;
}

async function employers() {
  if (!isEmployer()) {
    return `<div class="wrap page">${section('employerTitle', 'employerText', !state.user ? actionLink('signup?role=employer&next=employers', 'employerJoin') : '')}<div class="panel"><p>${tr('employerOnly')}</p><div class="form-actions">${!state.user ? actionLink('signin?next=employers', 'signIn', 'btn-light') : ''}${state.config.demo ? actionLink('demo', 'tryEmployer', 'btn-light') : ''}</div></div></div>`;
  }
  const {listings} = await request('/api/employer/listings');
  const rows = listings.map((listing) => `<div class="activity-row"><div>
    ${listing.active ? `<a class="card-title" href="#${esc(listingRoute(listing.id))}">${esc(listingCopy(listing).title)}</a>` : `<strong>${esc(listingCopy(listing).title)}</strong> <span class="tag">${tr('inactive')}</span>`}<p class="muted">${place(listing.location)} · ${esc(dateLabel(listing.deadline))}</p></div>
    ${listing.active ? `<div class="row-actions"><button class="btn btn-light" data-action="shortlist" data-id="${listing.id}">${tr('shortlist')}</button><button class="btn btn-quiet" data-action="close-listing" data-id="${listing.id}">${tr('closeListing')}</button></div>` : ''}</div>`).join('');
  return `<div class="wrap page">${section('employerTitle', 'employerText')}<div class="employer-grid"><section class="panel"><h2>${tr('employerListings')}</h2>${rows || `<p class="muted">${tr('noEmployerListings')}</p>`}</section>
    <section class="panel"><h2>${tr('post')}</h2><form id="opportunity-form">
    ${field('title', 'roleTitle', '', {required: true, max: 160})}${selectField('kind', 'type', kinds.map((kind) => [kind, tr(kind)]))}
    ${field('organization', 'org', state.user.demo ? state.user.name : '', {required: true})}${field('location', 'location', '', {required: true})}
    ${field('text', 'desc', '', {control: 'textarea', max: 4000, required: true})}${field('requirements', 'requirements', '', {control: 'textarea', max: 4100, hint: 'reqHint'})}
    ${field('deadline', 'deadline', '', {type: 'date', min: state.config.today, required: true})}${selectField('language', 'language', Object.entries(locales).map(([code, label]) => [code, esc(label)]), state.locale)}
    ${field('apply_url', 'applyUrl', '', {max: 1000, type: 'url'})}${formError()}<button class="btn btn-dark" type="submit">${tr('post')}</button></form></section></div><section id="shortlist" hidden></section></div>`;
}

function jobFit(listing, match) {
  if (match) {
    const score = new Intl.NumberFormat(language(), {style: 'percent', maximumFractionDigits: 0}).format(match.score / 100);
    return `<section class="panel job-fit" aria-labelledby="job-fit-title">
      <div class="job-fit-header"><h2 id="job-fit-title">${icon('spark')}${tr('yourJobFit')}</h2><strong>${esc(score)}</strong></div>
      <meter min="0" max="100" value="${match.score}" aria-labelledby="job-fit-title">${esc(score)}</meter>
      ${explanation(match)}${match.next_step ? learningStep(match.next_step) : ''}${matchCriteria(match)}</section>`;
  }
  if (isEmployer() || state.user?.demo && !listing.demo) return '';
  const next = encodeURIComponent(location.hash.slice(1));
  return `<section class="panel job-fit" aria-labelledby="job-fit-title">
    <div class="job-fit-header"><h2 id="job-fit-title">${icon('spark')}${tr('yourJobFit')}</h2></div>
    <p class="muted">${tr(isCandidate() ? 'prepareMatchesText' : 'signInJobFit')}</p>
    ${isCandidate() ? actionLink('profile', 'editProfile', 'btn-light') : actionLink(`signin?next=${next}`, 'signIn', 'btn-light')}</section>`;
}

async function listingPage(id) {
  const {listing, match, related, organization} = await request(`/api/listings/${id}`);
  const copy = listingCopy(listing);
  const source = listingSource();
  const employerCopies = listing.employer_details?.copies || {};
  const employerLocale = employerCopies[state.locale] ? state.locale : Object.keys(employerCopies)[0];
  const employer = employerCopies[employerLocale] || {};
  const details = {};
  for (const field of ['summary', 'responsibilities', 'requirements', 'benefits']) {
    const useEmployer = employer[field]?.length && (employerLocale === state.locale || !copy[field]?.length);
    details[field] = {values: useEmployer ? employer[field] : copy[field], fromEmployer: useEmployer};
  }
  const fromEmployer = Object.values(details).some((detail) => detail.fromEmployer);
  const direction = (locale) => locale === 'en' ? 'ltr' : 'rtl';
  const sections = [['responsibilities', 'jobResponsibilities'], ['requirements', 'requirements'],
    ['benefits', 'jobBenefits'], ['open_roles', 'openPositions']].map(([key, label]) => {
    const detail = details[key] || {values: copy[key]};
    return detail.values?.length ? `<section class="job-text-section"><h3>${tr(label)}</h3>
      <ul dir="${direction(detail.fromEmployer ? employerLocale : state.locale)}">${detail.values.map((value) => `<li><bdi>${esc(value)}</bdi></li>`).join('')}</ul></section>` : '';
  }).join('');
  const summary = details.summary.fromEmployer ? employer.summary : (copy.summary || '').split(/\n{2,}/).filter(Boolean);
  const paragraphs = summary.map((paragraph) => `<p dir="${direction(details.summary.fromEmployer ? employerLocale : state.locale)}"><bdi>${esc(paragraph)}</bdi></p>`).join('');
  const detailKeys = {salary: 'jobSalary', employment_type: 'jobEmploymentType', work_schedule: 'jobSchedule', email: 'jobApplicationEmail', phone: 'jobApplicationPhone'};
  const specifics = Object.entries(detailKeys).map(([key, label]) => [label, copy[key] || listing.job_details?.[key]])
    .filter(([, value]) => value).map(([label, value]) => `<div><dt>${tr(label)}</dt><dd dir="auto">${esc(value)}</dd></div>`).join('');
  const application = external(listing.direct_application_url, tr('apply'), 'btn btn-dark');
  const sourceLink = external(listing.source_url, tr('source'));
  const publishedApplication = !application && listing.apply_url !== listing.source_url
    ? external(listing.apply_url, tr('publishedApplication')) : '';
  const originalText = listing.original_text && (listing.translations || listing.published_copy)
    ? `<div class="job-original-content" dir="auto">${esc(listing.original_text)}</div>` : '';
  const originalLinks = (application ? sourceLink : '') + publishedApplication;
  const original = originalText || originalLinks ? `<details class="job-original"><summary>${tr('jobOriginalText')}</summary>
    ${originalText}${originalLinks ? `<div class="row-actions job-original-links">${originalLinks}</div>` : ''}</details>` : '';
  const translationLabel = copy.soraniFallback ? 'jobSoraniFallback' : copy.partially_translated ? 'jobPartialTranslation'
    : copy.machine_translated ? 'jobMachineTranslation' : '';
  const relatedList = related?.length ? `<section class="panel job-related" aria-labelledby="job-related-title"><h2 id="job-related-title">${tr('relatedJobs')}</h2><ul>
    ${related.map((item) => `<li><a href="#${esc(listingRoute(item.id))}"><strong dir="auto">${esc(listingCopy(item).title)}</strong>
    <span>${[item.organization && esc(item.organization), place(item.location)].filter(Boolean).join(' · ')}</span></a></li>`).join('')}</ul></section>` : '';
  const sidebar = jobFit(listing, match) + relatedList;
  return `<div class="wrap page job-page">
    <a class="btn-link detail-back" href="#${esc(source)}"><span aria-hidden="true">${icon('arrow')}</span>${tr(listingSources[routeSection(source)])}</a>
    <header class="job-detail-header">
    <div class="job-detail-heading"><div><div class="job-header-tags">${type(listing.kind)}${listing.demo ? `<span class="tag">${tr('demoDetail')}</span>` : ''}</div>
    <h1 id="job-title" tabindex="-1" dir="auto">${esc(copy.title)}</h1>
    ${listing.organization ? `<p class="org" dir="auto">${organization
      ? `<a href="#${esc(organizationProfileRoute(organization))}">${esc(organizationName(organization))}</a>`
      : esc(listing.organization)}</p>` : ''}</div>
    <div class="row-actions">${application || sourceLink}${saveBtn(listing)}</div></div>
    ${meta(listing, 'meta-line')}
    </header>
    <div class="job-detail-layout${sidebar ? ' has-sidebar' : ''}">
      <section class="panel job-description" aria-labelledby="job-description-title">
        <div class="job-description-heading"><h2 id="job-description-title">${tr('about')}</h2>
        ${translationLabel ? `<span class="hint">${tr(translationLabel)}</span>` : ''}</div>
        ${fromEmployer ? `<div class="row-actions">${external(listing.employer_details.source, tr('jobEmployerSource'), 'btn-link')}
          ${employerLocale !== state.locale ? `<span class="hint">${tr('jobEmployerLanguage')}</span>` : ''}</div>` : ''}
        ${paragraphs}${sections}${specifics ? `<section class="job-text-section"><h3>${tr('jobDetails')}</h3><dl class="job-specifics">${specifics}</dl></section>` : ''}${original}
        ${listing.demo ? `<p class="hint">${tr('exampleNote')}</p>` : ''}
        ${isCandidate() ? `<div class="job-outcome">${outcomeSelect(listing.id, record(listing.id)?.outcome || '')}</div>` : ''}
      </section>
      ${sidebar ? `<aside class="job-detail-aside">${sidebar}</aside>` : ''}
    </div></div>`;
}

async function render() {
  const id = ++renderId;
  const route = current();
  chrome();
  main.setAttribute('aria-busy', 'true');
  const listing = route.match(/^opportunity-(\d+)$/);
  if (listing && location.hash.includes('?')) {
    const from = new URLSearchParams(location.hash.split('?')[1]).get('from');
    history.replaceState({listingSource: from}, '', `#${route}`);
  }
  try {
    let markup;
    if (listing) {
      markup = await listingPage(listing[1]);
    } else if (route === 'discover') {
      markup = discover();
    } else if (route === 'matches') {
      markup = await matches();
    } else if (route === 'dashboard') {
      markup = await dashboard();
    } else if (route === 'demo' && state.config.demo) {
      markup = await demoPage();
    } else if (route === 'employers') {
      markup = await employers();
    } else if (routeSection(route) === 'organizations') {
      markup = await organizations();
    } else if (['saved', 'applications', 'alerts'].includes(route)) {
      markup = activityPage(route);
    } else if (route === 'profile') {
      markup = profile();
    } else if (route === 'settings') {
      markup = settings();
    } else if (route === 'signin' || route === 'signup') {
      markup = auth(route === 'signup');
    } else {
      go('discover');
      return;
    }
    if (id !== renderId) return;
    const sampleSession = state.user?.demo ? `<div class="wrap demo-session"><div><strong>${tr('demoSession', {name: state.user.name})}</strong> <span class="hint">${tr('demoOnlyData')}</span></div>${actionLink('demo', 'demoSwitch', 'btn-light')}</div>` : '';
    main.innerHTML = sampleSession + markup;
    if (route === 'discover') await fetchBrowse();
  } catch (error) {
    if (id !== renderId) return;
    main.innerHTML = `<div class="wrap page">${empty('problem', '', actionLink(listing ? listingSource() : 'discover', 'browseOpportunities', 'btn-light'))}</div>`;
    if (listing) notify(error.message);
  } finally {
    if (id === renderId) main.setAttribute('aria-busy', 'false');
  }
}

async function updateActivity(id, update) {
  if (!isCandidate()) {
    state.returnTo = location.hash.slice(1) || current();
    go('signin');
    return;
  }
  await request(`/api/activity/${id}`, update);
  await loadActivity();
  if (current() === 'discover') {
    updateBrowse();
  } else {
    await render();
  }
  notify(t('updated'));
}

async function onAction(action, target) {
  const id = target.dataset.id;
  if (action === 'save') return updateActivity(id, {saved: !(record(id)?.saved || false)});
  if (action === 'language-add' || action === 'language-remove') return changeProfileLanguage(target.form, target.dataset.code, action === 'language-add');
  if (action === 'profile-entry-add' || action === 'profile-entry-remove') return changeProfileEntries(action, target);
  if (action === 'profile-section') {
    const section = document.getElementById(target.dataset.section);
    if (section) {
      markProfileSection(section.id);
      section.scrollIntoView({block: 'start'});
      section.querySelector('h2').focus({preventScroll: true});
    }
    return;
  }
  if (action === 'category') {
    state.filters.kind = target.dataset.kind;
    await fetchBrowse();
    document.querySelector(`.chip[data-kind="${target.dataset.kind}"]`)?.focus();
  }
  if (action === 'reset') {
    state.filters = {kind: '', location: '', query: '', sort: 'newest'};
    await render();
  }
  if (action === 'logout') {
    await request('/api/logout', {});
    state.user = null;
    state.profileDraft = null;
    state.profileImported = false;
    state.returnTo = '';
    await loadActivity();
    go('discover');
  }
  if (action === 'shortlist') {
    const {candidates} = await request(`/api/employer/listings/${id}/candidates`);
    const listingSection = document.querySelector('#shortlist');
    if (!listingSection) return;
    listingSection.innerHTML = `<div class="section-head"><h2>${tr('shortlisted')}</h2></div>${candidates.length ? `<div class="cards">${candidates.map(candidateCard).join('')}</div>` : empty('noCandidates', '')}`;
    listingSection.hidden = false;
    listingSection.scrollIntoView({block: 'start'});
  }
  if (action === 'evaluate-demo') {
    target.disabled = true;
    try {
      const result = await request('/api/demo/evaluation');
      const output = document.querySelector('#demo-evaluation');
      if (output) output.innerHTML = demoEvaluationResult(result);
    } finally {
      target.disabled = false;
    }
  }
  if (action === 'close-listing' && window.confirm(t('closeConfirm'))) {
    await request(`/api/employer/listings/${id}/close`, {});
    await render();
  }
  if (action === 'tg-link') {
    const {url} = await request('/api/telegram/link', {});
    document.querySelector('#telegram-link').innerHTML = `<p class="hint">${tr('tgOpenBot')}</p>${external(url, tr('tgLink'))}`;
  }
  if (action === 'tg-unlink') {
    await request('/api/telegram/unlink', {});
    state.user = (await request('/api/me')).user;
    await render();
    notify(t('updated'));
  }
}

async function onSubmit(form) {
  const data = new FormData(form);
  if (form.id === 'cv-file-form') return importProfileCV(form, form.elements.cv.files[0]);
  if (form.id === 'cv-paste-form') return importProfileCV(form, new File([data.get('cvText').trim()], 'cv.txt', {type: 'text/plain'}));
  if (form.id === 'profile-form') {
    const id = state.user.id;
    const values = profileFormValues(form);
    const {user} = await request('/api/profile', {...values, locale: state.locale});
    if (state.user?.id !== id) return;
    state.user = user;
    state.profileImported = false;
    const currentForm = document.querySelector('#profile-form');
    if (currentForm) {
      if (sameProfile(profileFormValues(currentForm), values)) currentForm.elements.location.value = user.profile.location;
      currentForm.querySelector('#cv-draft-notice')?.remove();
      refreshProfileEditor(currentForm);
    } else if (state.profileDraft && sameProfile(state.profileDraft, values)) {
      state.profileDraft = null;
    }
    chrome();
    notify(t('updated'));
    return;
  }
  const values = Object.fromEntries(data);
  if (form.id === 'organization-search') return go(organizationRoute({q: values.query.trim(), region: values.region, sector: values.sector, letter: values.letter}));
  if (form.classList.contains('demo-switch-form')) {
    state.user = (await request('/api/demo/session', {account: values.account})).user;
    state.profileDraft = null;
    state.profileImported = false;
    state.returnTo = '';
    state.filters = {kind: '', location: '', query: '', sort: 'newest'};
    await loadActivity();
    go(isEmployer() ? 'employers' : 'matches');
    return;
  }
  if (form.id === 'demo-post') {
    const {posting} = await request('/api/demo/check', {text: values.text});
    const output = document.querySelector('#demo-result');
    if (output) output.innerHTML = demoPostResult(posting);
    return;
  }
  if (form.id === 'search') {
    state.filters.query = values.query.trim();
    await fetchBrowse();
    document.querySelector('#browse')?.scrollIntoView({block: 'start'});
  }
  if (form.id === 'login' || form.id === 'register') {
    state.user = (await request(`/api/${form.id}`, values)).user;
    state.profileDraft = null;
    state.profileImported = false;
    await loadActivity();
    const next = form.dataset.next;
    state.returnTo = '';
    go(isEmployer() ? 'employers' : next && next !== 'employers' ? next : form.id === 'register' ? 'profile' : 'discover');
  }
  if (form.id === 'opportunity-form') {
    const requirements = values.requirements.split('\n').map((value) => value.trim()).filter(Boolean);
    await request('/api/employer/listings', {...values, requirements});
    await render();
    notify(t('updated'));
  }
}

async function onChange(target) {
  if (target.id === 'locale' || target.name === 'settings-locale') {
    state.locale = target.value;
    localStorage.setItem('fursa.locale', state.locale);
    await render();
  } else if (target.id === 'location-filter' || target.id === 'sort') {
    state.filters[target.id === 'sort' ? 'sort' : 'location'] = target.value;
    await fetchBrowse();
    document.getElementById(target.id)?.focus();
  } else if (target.name === 'role') {
    document.querySelector('#employer-code').hidden = target.value !== 'employer';
  } else if (target.name === 'preset' && target.form?.id === 'demo-post') {
    target.form.elements.text.value = state.demoSamples[target.value] || '';
    document.querySelector('#demo-result').replaceChildren();
  } else if (target.name === 'cv' && target.form?.id === 'cv-file-form') {
    showCVSelection(target);
  } else if (target.classList.contains('outcome')) {
    await updateActivity(target.dataset.id, {outcome: target.value});
  }
}

document.addEventListener('click', (event) => {
  const menu = document.querySelector('.account-menu[open]');
  if (menu && (!menu.contains(event.target) || event.target.closest('.account-options a'))) menu.open = false;
  if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  const target = event.target.closest('[data-action]');
  if (!target) {
    const job = event.target.closest('a[href^="#opportunity-"]:not([target])');
    if (job && job.hash !== location.hash) {
      event.preventDefault();
      history.pushState({listingSource: listingSource()}, '', job.hash);
      renderRoute();
    }
    const organization = event.target.closest('a[href^="#organizations/"]:not([target])');
    if (organization && current() === 'organizations' && organization.hash !== location.hash) {
      event.preventDefault();
      history.pushState({organizationSource: location.hash.slice(1)}, '', organization.hash);
      renderRoute();
    }
    return;
  }
  event.preventDefault();
  onAction(target.dataset.action, target).catch((error) => notify(error.message));
});
document.addEventListener('keydown', (event) => {
  if (event.target.id === 'profile-language-query') return languageKeydown(event);
  if (event.key !== 'Escape') return;
  const menu = document.querySelector('.account-menu[open]');
  if (!menu) return;
  menu.open = false;
  menu.querySelector('summary').focus();
});
document.addEventListener('change', (event) => {
  onChange(event.target).catch((error) => notify(error.message));
});
document.addEventListener('input', (event) => {
  const input = event.target;
  if (input.id === 'profile-language-query') return showLanguageOptions(input);
  const row = input.closest('[data-profile-entry]');
  if (row) {
    if (input.name === 'entry-current') row.querySelector('[data-work-end-date]').disabled = input.checked;
    if (input.name === 'entry-title' || input.name === 'entry-degree') {
      row.querySelector('[data-profile-entry-title]').textContent = profileEntryTitle(row.dataset.profileEntry, {[input.name.slice(6)]: input.value});
    }
    if (row.dataset.profileEntry === 'employment' && input.name === 'entry-description') {
      row.querySelector('[data-work-summary-count]').textContent = `${number(input.value.length)} / ${number(500)}`;
    }
  }
  const form = input.closest('#profile-form');
  if (form) refreshProfileEditor(form);
});
document.addEventListener('mousedown', (event) => {
  if (event.target.closest('#profile-language-options [role="option"]')) event.preventDefault();
});
document.addEventListener('focusout', (event) => {
  if (event.target.id === 'profile-language-query') closeLanguageOptions(event.target);
});
document.addEventListener('focusin', (event) => {
  if (event.target.id === 'profile-language-query') showLanguageOptions(event.target);
  if (event.target.name === 'entry-company' && event.target.list) loadProfileCompanies(event.target.list);
  const section = event.target.closest('.profile-form-section');
  if (section) markProfileSection(section.id);
});
document.addEventListener('dragover', (event) => {
  const drop = event.target.closest('#cv-drop');
  if (!drop || !event.dataTransfer.types.includes('Files')) return;
  event.preventDefault();
  drop.classList.add('dragging');
});
document.addEventListener('dragleave', (event) => {
  const drop = event.target.closest('#cv-drop');
  if (drop && !drop.contains(event.relatedTarget)) drop.classList.remove('dragging');
});
document.addEventListener('drop', (event) => {
  const drop = event.target.closest('#cv-drop');
  if (!drop) return;
  event.preventDefault();
  drop.classList.remove('dragging');
  const file = event.dataTransfer.files[0];
  if (!file) return;
  const input = drop.querySelector('[type="file"]');
  const transfer = new DataTransfer();
  transfer.items.add(file);
  input.files = transfer.files;
  showCVSelection(input);
});
document.addEventListener('submit', async (event) => {
  event.preventDefault();
  const form = event.target;
  const button = form.querySelector('[type="submit"]');
  const errorBox = form.querySelector('.error');
  if (form.getAttribute('aria-busy') === 'true') return;
  form.setAttribute('aria-busy', 'true');
  if (button) button.disabled = true;
  if (errorBox) errorBox.hidden = true;
  try {
    await onSubmit(form);
  } catch (error) {
    if (errorBox) {
      errorBox.textContent = error.message;
      errorBox.hidden = false;
    } else notify(error.message);
  } finally {
    form.removeAttribute('aria-busy');
    if (button) button.disabled = form.id === 'cv-file-form' && Boolean(cvFileIssue(form.elements.cv.files[0]));
  }
});
window.addEventListener('beforeunload', (event) => {
  if (!state.profileDraft) return;
  event.preventDefault();
  event.returnValue = '';
});
function renderRoute() {
  if (location.hash === '#main') {
    main.focus();
    return;
  }
  window.scrollTo(0, 0);
  render();
}
window.addEventListener('hashchange', renderRoute);

if (!(state.locale in locales)) state.locale = 'en';
chrome();
try {
  const [config, session] = await Promise.all([request('/api/config'), request('/api/me')]);
  state.config = config;
  state.user = session.user;
  await loadActivity();
} catch (error) {
  notify(error.message);
}
render();

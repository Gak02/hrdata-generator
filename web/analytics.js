// Public GA4 measurement ID. Load the tag only for this Pages site after opt-in.
const id = "G-24THZ1X7ZB";
const path = "/hrdata-generator/";
const key = "hrdata-generator:analytics:v1";
const panel = document.getElementById("consent");
const settings = document.getElementById("privacy-settings");
let enabled = false;
let loaded = false;

function gtag() {
  window.dataLayer.push(arguments);
}

function enable() {
  if (enabled) return;
  enabled = true;
  window["ga-disable-" + id] = false;
  if (loaded) return;
  loaded = true;
  window.dataLayer = window.dataLayer || [];
  gtag("consent", "default", {
    analytics_storage: "granted",
    ad_storage: "denied",
    ad_user_data: "denied",
    ad_personalization: "denied",
  });
  gtag("js", new Date());
  const referrer = document.referrer;
  // The config command sends the single page view. Do not send another manually.
  gtag("config", id, {
    allow_google_signals: false,
    allow_ad_personalization_signals: false,
    cookie_prefix: "hrdata",
    cookie_path: path,
    cookie_domain: "none",
    page_location: location.origin + location.pathname,
    page_referrer: /^https?:\/\//.test(referrer)
      ? new URL(referrer).origin
      : "",
  });
  const tag = document.createElement("script");
  tag.async = true;
  tag.referrerPolicy = "no-referrer";
  tag.src = "https://www.googletagmanager.com/gtag/js?id=" + id;
  document.head.append(tag);
}

function disable() {
  enabled = false;
  window["ga-disable-" + id] = true;
  if (!loaded) return;
  // Do not clear cookies belonging to other projects on this GitHub Pages host.
  for (const pair of document.cookie.split(";")) {
    const name = pair.split("=")[0].trim();
    if (/^hrdata_+ga(?:_|$)/.test(name))
      document.cookie =
        name + "=; Max-Age=0; Path=" + path + "; Secure; SameSite=Lax";
  }
}
function apply(choice) {
  panel.hidden = choice === "yes" || choice === "no";
  if (choice === "yes") enable();
  else disable();
}
function choose(choice) {
  try {
    localStorage.setItem(key, choice);
  } catch {
    // Storage may be unavailable. This page can still honour the choice.
  }
  apply(choice);
}

export function track(event, details = {}) {
  if (!enabled) return;
  if (event === "generate_success") gtag("event", event, { send_to: id });
  if (event === "download_start")
    gtag("event", event, {
      send_to: id,
      dataset_type: details.source,
      export_format: details.format,
    });
}

if (
  location.origin === "https://gak02.github.io" &&
  location.pathname.startsWith(path) &&
  /^(en\/)?(guides\/([a-z0-9-]+\/)?)?$/.test(
    location.pathname.slice(path.length),
  ) &&
  document.querySelector('link[rel="canonical"]')?.href ===
    location.origin + location.pathname
) {
  settings.hidden = false;
  settings.onclick = () => {
    panel.hidden = false;
    document.getElementById("decline").focus();
  };
  document.getElementById("accept").onclick = () => choose("yes");
  document.getElementById("decline").onclick = () => choose("no");
  let initial;
  try {
    initial = localStorage.getItem(key);
  } catch {}
  apply(initial);
  window.addEventListener("storage", (event) => {
    if (event.key === key || event.key === null) apply(event.newValue);
  });
}

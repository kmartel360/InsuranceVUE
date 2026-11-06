// Loads /config.js (injected at container startup by docker-entrypoint.sh) without
// any inline script content, so the page's CSP script-src can drop 'unsafe-inline'.
window.APP_CONFIG = window.APP_CONFIG || {};
var cfgScript = document.createElement("script");
cfgScript.src = "/config.js";
cfgScript.onerror = function () {}; // config.js is optional in local dev
document.head.appendChild(cfgScript);

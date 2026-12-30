(() => {
  "use strict";
  const form = document.getElementById("portfolio-contact-form");
  const submit = document.getElementById("contact-submit");
  const fields = document.getElementById("contact-fields");
  const status = document.getElementById("contact-status");
  const endpoint = "https://www.cagdasinal.com.tr/wp-json/portfolio-contact/v1/message";
  if (!form || !submit || !fields || !status || typeof fetch !== "function" ||
      typeof AbortController !== "function" || form.dataset.endpoint !== endpoint) return;
  let busy = false;
  function announce(key, error = false) {
    status.textContent = form.dataset[key];
    status.dataset.state = error ? "error" : "ok";
  }
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (busy || !form.checkValidity()) return;
    const data = new FormData(form);
    const payload = {};
    for (const name of ["name", "email", "subject", "message", "website"]) {
      const value = data.get(name);
      if (typeof value !== "string") return;
      payload[name] = value;
    }
    busy = true;
    fields.disabled = true;
    announce("pending");
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    try {
      const reply = await fetch(endpoint, {
        method: "POST", mode: "cors", credentials: "omit", cache: "no-store",
        redirect: "error", referrerPolicy: "no-referrer",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload), signal: controller.signal
      });
      const json = await reply.json();
      if (reply.status === 202 && json.code === "accepted") {
        form.reset();
        announce("accepted");
      } else if ([400, 413, 415].includes(reply.status)) {
        announce("invalid", true);
      } else if (reply.status === 429) {
        announce("limited", true);
      } else {
        announce("failed", true);
      }
    } catch (_) {
      // No automatic retry: acceptance could have happened before a network failure.
      announce("failed", true);
    } finally {
      clearTimeout(timer);
      fields.disabled = false;
      busy = false;
    }
  });
  submit.disabled = false;
})();

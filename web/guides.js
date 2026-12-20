// The lessons, downloads and worked solutions work without JavaScript.
const copy = document.getElementById("copy");
if (copy && navigator.clipboard?.writeText) {
  const label = copy.textContent;
  copy.hidden = false;
  let timeout;
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(
        document.querySelector("pre code").textContent,
      );
      copy.textContent = copy.dataset.success;
    } catch {
      copy.textContent = copy.dataset.error;
    }
    clearTimeout(timeout);
    timeout = setTimeout(() => (copy.textContent = label), 2400);
  };
}

import("./analytics.js")
  .then(({ track }) => {
    document.addEventListener("click", (event) => {
      const link = event.target.closest("a[download][data-kind]");
      if (!link || !event.isTrusted || event.defaultPrevented) return;
      const format = link.dataset.kind;
      if (["csv", "xlsx", "zip", "audit", "clean"].includes(format))
        track("download_start", { source: "sample", format });
    });
  })
  .catch(() => {});

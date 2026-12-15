document.addEventListener("click", (event) => {
  if (!(event.target instanceof Element)) return;

  const openButton = event.target.closest("[data-dialog-open]");
  if (openButton) {
    const dialog = document.getElementById(openButton.dataset.dialogOpen);
    if (dialog instanceof HTMLDialogElement && !dialog.open) {
      dialog.showModal();
      dialog.querySelector("[autofocus]")?.focus({ preventScroll: true });
    }
    return;
  }

  const closeButton = event.target.closest("[data-dialog-close]");
  if (closeButton) {
    const dialog = closeButton.closest("dialog");
    if (dialog instanceof HTMLDialogElement && dialog.open) dialog.close();
    return;
  }

  if (event.target instanceof HTMLDialogElement && event.target.hasAttribute("data-dialog-backdrop-close")) {
    const panel = event.target.querySelector(".dialog-panel");
    if (panel && !panel.contains(event.target)) event.target.close();
  }
});

document.addEventListener("submit", (event) => {
  const form = event.target;
  if (!(form instanceof HTMLFormElement)) return;

  const submitter = event.submitter instanceof HTMLButtonElement ? event.submitter : null;
  const confirmation = submitter?.dataset.confirm || form.dataset.confirm;
  if (confirmation && !window.confirm(confirmation)) {
    event.preventDefault();
    return;
  }

  if (!form.matches("[data-fragment-form]")) return;
  event.preventDefault();

  const targetId = form.dataset.fragmentTarget;
  const target = targetId ? document.getElementById(targetId) : null;
  const status = document.getElementById("interaction-status");
  if (!target) {
    form.submit();
    return;
  }

  if (submitter) {
    submitter.disabled = true;
    submitter.setAttribute("aria-busy", "true");
    if (form.action.endsWith("/news/refresh")) submitter.textContent = "Обновляем…";
  }
  target.setAttribute("aria-busy", "true");
  if (status) status.textContent = "Обновляем данные…";

  fetch(form.action, {
    method: "POST",
    body: new FormData(form),
    headers: { "X-Fragment-Request": "true", Accept: "text/html" },
  }).then(async (response) => {
    if (!response.ok || response.headers.get("X-Fragment-Response") !== "true") {
      window.location.assign(response.url);
      return;
    }

    const template = document.createElement("template");
    template.innerHTML = (await response.text()).trim();
    const replacement = template.content.firstElementChild;
    if (!(replacement instanceof HTMLElement) || replacement.id !== targetId) {
      window.location.reload();
      return;
    }

    target.querySelector("dialog[open]")?.close();
    target.replaceWith(replacement);
    document.querySelectorAll(".form-alert, .notice-banner").forEach((message) => message.remove());
    const currentUrl = new URL(window.location.href);
    const hadMessage = currentUrl.searchParams.has("notice") || currentUrl.searchParams.has("error");
    currentUrl.searchParams.delete("notice");
    currentUrl.searchParams.delete("error");
    if (hadMessage) window.history.replaceState(null, "", currentUrl);
    if (status) {
      const notice = response.headers.get("X-Fragment-Notice");
      status.textContent = notice ? decodeURIComponent(notice) : "Изменения сохранены.";
      status.focus({ preventScroll: true });
    }
  }).catch(() => {
    if (status) status.textContent = "Не удалось обновить блок. Загружаем страницу…";
    window.location.reload();
  });
});

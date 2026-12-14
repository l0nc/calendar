document.addEventListener("submit", (event) => {
  const form = event.target;
  if (!(form instanceof HTMLFormElement)) return;

  const confirmation = form.dataset.confirm;
  if (confirmation && !window.confirm(confirmation)) {
    event.preventDefault();
    return;
  }

  if (!form.matches("[data-fragment-form]")) return;
  event.preventDefault();

  const targetId = form.dataset.fragmentTarget;
  const target = targetId ? document.getElementById(targetId) : null;
  const status = document.getElementById("interaction-status");
  const submitter = event.submitter instanceof HTMLButtonElement ? event.submitter : null;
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

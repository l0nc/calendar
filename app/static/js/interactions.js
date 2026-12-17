document.addEventListener("click", (event) => {
  if (!(event.target instanceof Element)) return;

  const tarotCard = event.target.closest("[data-tarot-card]");
  if (tarotCard instanceof HTMLButtonElement) {
    const showBack = tarotCard.getAttribute("aria-pressed") !== "true";
    tarotCard.setAttribute("aria-pressed", String(showBack));
    const hint = tarotCard.parentElement?.querySelector("[data-tarot-card-hint]");
    if (hint) hint.textContent = showBack
      ? "Нажмите, чтобы увидеть карту"
      : "Нажмите на карту, чтобы перевернуть";
    return;
  }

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

document.addEventListener("submit", async (event) => {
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

  const submitterLabel = submitter?.textContent;
  if (submitter) {
    submitter.disabled = true;
    submitter.setAttribute("aria-busy", "true");
    if (form.action.endsWith("/news/refresh")) submitter.textContent = "Обновляем…";
  }
  target.setAttribute("aria-busy", "true");
  if (status) status.textContent = "Обновляем данные…";

  const formData = new FormData(form);
  if (submitter?.name) formData.set(submitter.name, submitter.value);

  try {
    const response = await fetch(form.action, {
      method: "POST",
      body: formData,
      headers: { "X-Fragment-Request": "true", "X-Fragment-Target": targetId, Accept: "text/html" },
    });

    if (response.redirected) {
      window.location.assign(response.url);
      return;
    }
    if (response.headers.get("X-Fragment-Response") !== "true") {
      if (status) status.textContent = "Не удалось обновить блок. Проверьте соединение и попробуйте ещё раз.";
      return;
    }

    const template = document.createElement("template");
    template.innerHTML = (await response.text()).trim();
    const replacement = template.content.firstElementChild;
    if (!(replacement instanceof HTMLElement) || replacement.id !== targetId) {
      if (status) status.textContent = "Получен некорректный ответ. Попробуйте ещё раз.";
      return;
    }

    target.querySelector("dialog[open]")?.close();
    document.querySelectorAll(".form-alert, .notice-banner").forEach((message) => {
      if (!target.contains(message)) message.remove();
    });
    target.replaceWith(replacement);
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
  } catch {
    if (status) status.textContent = "Не удалось сохранить изменение. Проверьте соединение и попробуйте ещё раз.";
  } finally {
    if (target.isConnected) target.removeAttribute("aria-busy");
    if (submitter?.isConnected) {
      submitter.disabled = false;
      submitter.removeAttribute("aria-busy");
      if (form.action.endsWith("/news/refresh") && submitterLabel) submitter.textContent = submitterLabel;
    }
  }
});

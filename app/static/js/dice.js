const page = document.querySelector("[data-dice-page]");

if (page) {
  const canvas = document.getElementById("dice-canvas");
  const modelState = document.getElementById("dice-model-state");
  const form = document.querySelector("[data-dice-roll]");
  const button = form?.querySelector("button[type='submit']");
  const feedback = document.getElementById("dice-feedback");
  const resultValue = document.getElementById("dice-result-value");
  const historyList = document.getElementById("dice-history-list");
  const historyCount = document.getElementById("dice-history-count");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const twoPi = Math.PI * 2;

  let renderer;
  let scene;
  let THREE;
  let camera;
  let pivot;
  let viewDirection;
  let frameId = 0;
  let isSpinning = false;
  let currentValue = Number(page.dataset.initialResult) || null;
  let queuedValue = null;

  const faceNormals = {
    // The local axes are matched to the six face tiles in the supplied GLB texture.
    1: [0, 1, 0],
    2: [1, 0, 0],
    3: [0, 0, -1],
    4: [0, 0, 1],
    5: [-1, 0, 0],
    6: [0, -1, 0],
  };

  function render() {
    if (renderer && scene && camera) renderer.render(scene, camera);
  }

  function resizeScene() {
    if (!renderer || !camera) return;
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (!width || !height) return;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    render();
  }

  function targetQuaternion(value, THREE) {
    const normal = new THREE.Vector3(...faceNormals[value]).normalize();
    return new THREE.Quaternion().setFromUnitVectors(normal, viewDirection);
  }

  function spinFreely() {
    if (!pivot || !isSpinning) return;
    pivot.rotation.x += 0.17;
    pivot.rotation.y += 0.23;
    pivot.rotation.z += 0.13;
    render();
    frameId = window.requestAnimationFrame(spinFreely);
  }

  function turnEndAngle(start, target, extraTurns) {
    const baseTurns = Math.ceil((start - target) / twoPi);
    return target + (baseTurns + extraTurns) * twoPi;
  }

  function settleToValue(value, THREE) {
    if (!pivot) {
      queuedValue = value;
      return Promise.resolve();
    }

    window.cancelAnimationFrame(frameId);
    if (reducedMotion.matches) {
      pivot.quaternion.copy(targetQuaternion(value, THREE));
      render();
      return Promise.resolve();
    }
    const start = [pivot.rotation.x, pivot.rotation.y, pivot.rotation.z];
    const targetEuler = new THREE.Euler().setFromQuaternion(targetQuaternion(value, THREE), "XYZ");
    const extraTurns = [2, 3, 2];
    const end = [
      turnEndAngle(start[0], targetEuler.x, extraTurns[0]),
      turnEndAngle(start[1], targetEuler.y, extraTurns[1]),
      turnEndAngle(start[2], targetEuler.z, extraTurns[2]),
    ];
    const duration = 2350;

    return new Promise((resolve) => {
      const startTime = performance.now();
      function settle(now) {
        const progress = Math.min((now - startTime) / duration, 1);
        const eased = 1 - (1 - progress) ** 4;
        pivot.rotation.set(
          start[0] + (end[0] - start[0]) * eased,
          start[1] + (end[1] - start[1]) * eased,
          start[2] + (end[2] - start[2]) * eased,
          "XYZ",
        );
        render();
        if (progress < 1) {
          frameId = window.requestAnimationFrame(settle);
          return;
        }
        pivot.quaternion.copy(targetQuaternion(value, THREE));
        render();
        resolve();
      }
      frameId = window.requestAnimationFrame(settle);
    });
  }

  function updateHistory(items) {
    historyList.replaceChildren();
    if (!items.length) {
      const empty = document.createElement("li");
      empty.className = "dice-history-empty";
      empty.textContent = "Пока пусто.";
      historyList.append(empty);
      historyCount.textContent = "0";
      return;
    }

    for (const item of items) {
      const row = document.createElement("li");
      const label = document.createElement("span");
      label.textContent = "Бросок";
      const value = document.createElement("strong");
      value.textContent = String(item.value);
      const time = document.createElement("time");
      time.textContent = item.time;
      row.append(label, value, time);
      historyList.append(row);
    }
    historyCount.textContent = String(items.length);
  }

  form?.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!button || button.disabled) return;

    button.disabled = true;
    button.setAttribute("aria-busy", "true");
    if (feedback) feedback.textContent = "Кубик вращается…";
    isSpinning = true;
    if (pivot && !reducedMotion.matches) spinFreely();

    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { Accept: "application/json" },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Не удалось сохранить бросок.");
      if (!Number.isInteger(data.value) || data.value < 1 || data.value > 6) {
        throw new Error("Сервер вернул некорректный результат.");
      }

      await settleToValue(data.value, THREE);
      currentValue = data.value;
      resultValue.textContent = String(data.value);
      updateHistory(data.history || []);
      if (feedback) feedback.textContent = `Выпало ${data.value}. Результат сохранён.`;
    } catch (error) {
      if (currentValue && THREE) await settleToValue(currentValue, THREE);
      if (feedback) feedback.textContent = error instanceof Error ? error.message : "Не удалось выполнить бросок.";
    } finally {
      isSpinning = false;
      button.disabled = false;
      button.removeAttribute("aria-busy");
    }
  });

  async function loadModel() {
    try {
      const modules = await Promise.all([
        import("three"),
        import("three/addons/loaders/GLTFLoader.js"),
      ]);
      THREE = modules[0];
      const { GLTFLoader } = modules[1];

      scene = new THREE.Scene();
      renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
      renderer.setClearColor(0x000000, 0);
      camera = new THREE.PerspectiveCamera(36, 1, 0.1, 100);
      camera.position.set(2.95, 2.15, 3.85);
      camera.lookAt(0, 0, 0);
      viewDirection = camera.position.clone().normalize();

      scene.add(new THREE.HemisphereLight(0xfffaf3, 0x746657, 2.1));
      const keyLight = new THREE.DirectionalLight(0xfff8ef, 2.5);
      keyLight.position.set(3, 5, 4);
      scene.add(keyLight);
      const fillLight = new THREE.DirectionalLight(0xffffff, 1.15);
      fillLight.position.set(-4, 1.5, -2.5);
      scene.add(fillLight);

      pivot = new THREE.Group();
      scene.add(pivot);
      resizeScene();
      new ResizeObserver(resizeScene).observe(canvas.parentElement);

      new GLTFLoader().load(
        page.dataset.modelUrl,
        (gltf) => {
          const model = gltf.scene;
          const bounds = new THREE.Box3().setFromObject(model);
          const center = bounds.getCenter(new THREE.Vector3());
          const size = bounds.getSize(new THREE.Vector3());
          const scale = 1.9 / Math.max(size.x, size.y, size.z);
          model.scale.setScalar(scale);
          model.position.copy(center).multiplyScalar(-scale);
          pivot.add(model);

          const displayedValue = queuedValue || currentValue;
          if (displayedValue) pivot.quaternion.copy(targetQuaternion(displayedValue, THREE));
          if (modelState) modelState.hidden = true;
          render();
          if (queuedValue) {
            const value = queuedValue;
            queuedValue = null;
            settleToValue(value, THREE);
          }
        },
        undefined,
        () => {
          isSpinning = false;
          if (modelState) {
            modelState.hidden = false;
            modelState.classList.add("is-error");
            modelState.textContent = "3D-модель недоступна. Бросок сохранится без анимации.";
          }
        },
      );
    } catch (_error) {
      isSpinning = false;
      if (modelState) {
        modelState.hidden = false;
        modelState.classList.add("is-error");
        modelState.textContent = "3D-модель недоступна. Бросок сохранится без анимации.";
      }
    }
  }

  loadModel();
}

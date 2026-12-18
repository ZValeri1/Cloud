const input = document.querySelector("#image");
const upload = document.querySelector("#upload");
const drop = document.querySelector("#drop");
const sample = document.querySelector("#sample");
const replace = document.querySelector("#replace");
const frame = document.querySelector("#frame");
const preview = document.querySelector("#preview");
const boxes = document.querySelector("#boxes");
const list = document.querySelector("#results");
const status = document.querySelector("#status");
const count = document.querySelector("#count");
const fileInfo = document.querySelector("#file-info");
const resultsPanel = document.querySelector(".results");
const colors = ["#bef264", "#67e8f9", "#fda4af", "#fde047", "#c4b5fd", "#fdba74"];
let activeRequest;

function showStatus(message, state = "") {
    status.textContent = message;
    status.dataset.state = state;
    status.hidden = !message;
}

function drawResults(data, filename) {
    preview.src = data.preview;
    preview.width = data.width;
    preview.height = data.height;
    frame.hidden = false;
    upload.hidden = true;
    replace.hidden = false;
    fileInfo.textContent = filename + " · " + data.width + " × " + data.height;
    fileInfo.title = filename;
    fileInfo.hidden = false;

    count.textContent = data.detections.length;
    count.hidden = false;
    showStatus(data.detections.length ? "" : "Модель не нашла объектов с достаточной уверенностью. Попробуйте другое фото.");
    data.detections.forEach(({label, score, box}, index) => {
        const color = colors[index % colors.length];
        const percent = Math.round(score * 100);
        const outline = document.createElement("div");
        outline.className = "outline";
        outline.style.setProperty("--object-color", color);
        outline.style.left = `${box.x * 100}%`;
        outline.style.top = `${box.y * 100}%`;
        outline.style.width = `${box.width * 100}%`;
        outline.style.height = `${box.height * 100}%`;
        const number = document.createElement("span");
        number.textContent = index + 1;
        outline.append(number);
        boxes.append(outline);

        const row = document.createElement("li");
        const marker = document.createElement("span");
        const name = document.createElement("strong");
        const confidence = document.createElement("span");
        marker.className = "marker";
        marker.style.setProperty("--object-color", color);
        marker.textContent = index + 1;
        name.textContent = label;
        confidence.className = "confidence";
        confidence.textContent = percent + "%";
        confidence.setAttribute("aria-label", "Уверенность " + percent + "%");
        row.append(marker, name, confidence);
        list.append(row);
    });
}

async function analyze(getFile) {
    activeRequest?.abort();
    const request = new AbortController();
    activeRequest = request;
    boxes.replaceChildren();
    list.replaceChildren();
    count.hidden = true;
    resultsPanel.setAttribute("aria-busy", "true");
    showStatus("Распознаём объекты…", "busy");

    try {
        const file = await getFile(request.signal);
        if (file.size > 8 * 1024 * 1024) {
            throw new Error("Размер файла должен быть не больше 8 МБ.");
        }
        const formData = new FormData();
        formData.append("image", file);
        const response = await fetch("/api/detect", {method: "POST", body: formData, signal: request.signal});
        const data = await response.json().catch(() => null);
        if (!response.ok || !data) {
            throw new Error(data?.error || "Распознавание не удалось. Попробуйте ещё раз.");
        }
        if (!request.signal.aborted) drawResults(data, file.name);
    } catch (error) {
        if (!request.signal.aborted) {
            showStatus(error instanceof TypeError ? "Сервер недоступен. Попробуйте ещё раз." : error.message, "error");
        }
    } finally {
        if (activeRequest === request) {
            activeRequest = undefined;
            resultsPanel.setAttribute("aria-busy", "false");
        }
    }
}

function chooseFile(file) {
    if (file) analyze(() => file);
}

input.addEventListener("change", () => {
    chooseFile(input.files[0]);
    input.value = "";
});
replace.addEventListener("click", () => {
    upload.hidden = false;
    frame.hidden = true;
    replace.hidden = true;
    fileInfo.hidden = true;
    const pending = activeRequest;
    activeRequest = undefined;
    pending?.abort();
    resultsPanel.setAttribute("aria-busy", "false");
    boxes.replaceChildren();
    list.replaceChildren();
    count.hidden = true;
    showStatus("Здесь появятся названия объектов и оценки уверенности модели.");
    input.focus();
    input.click();
});
sample.addEventListener("click", () => analyze(async (signal) => {
    const response = await fetch(sample.dataset.url, {signal});
    if (!response.ok) throw new Error("Не удалось загрузить пример.");
    return new File([await response.blob()], "astronaut.png", {type: "image/png"});
}));
drop.addEventListener("dragover", (event) => {
    event.preventDefault();
    drop.classList.add("dragging");
});
drop.addEventListener("dragleave", (event) => {
    if (!drop.contains(event.relatedTarget)) drop.classList.remove("dragging");
});
drop.addEventListener("drop", (event) => {
    event.preventDefault();
    drop.classList.remove("dragging");
    chooseFile(event.dataTransfer.files[0]);
});

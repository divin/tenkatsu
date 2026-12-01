/* Tenkatsu frontend: talk to the FastAPI backend and render the result. */

const LANGUAGES = [
  "English", "German", "Japanese", "French", "Spanish", "Italian",
  "Portuguese", "Dutch", "Chinese", "Korean", "Russian", "Polish",
  "Turkish", "Arabic", "Hindi", "Vietnamese", "Thai", "Indonesian",
  "Swedish",
];

const CATEGORY_LABELS = {
  spelling: "spelling",
  grammar: "grammar",
  punctuation: "punctuation",
  style: "style",
  register: "register",
};

const inputText = document.getElementById("input-text");
const charCounter = document.getElementById("char-counter");
const proofreadButton = document.getElementById("proofread-button");
const copyButton = document.getElementById("copy-button");
const errorMessage = document.getElementById("error-message");
const correctedText = document.getElementById("corrected-text");
const correctionsList = document.getElementById("corrections-list");
const correctionCount = document.getElementById("correction-count");
const noCorrections = document.getElementById("no-corrections");

function fillLanguageDropdowns() {
  const languageSelect = document.getElementById("language");
  const explanationSelect = document.getElementById("explanation-language");
  for (const language of LANGUAGES) {
    languageSelect.add(new Option(language, language));
    explanationSelect.add(new Option(language, language));
  }
}

function updateCharCounter() {
  charCounter.textContent = inputText.value.length + " / " + inputText.maxLength;
}

function setError(message) {
  errorMessage.textContent = message;
  errorMessage.hidden = !message;
}

function setBusy(isBusy) {
  proofreadButton.disabled = isBusy;
  proofreadButton.setAttribute("aria-busy", isBusy ? "true" : "false");
  proofreadButton.textContent = isBusy ? "Proofreading…" : "Proofread";
}

/* Wrap the corrected snippets in <mark> tags so changes stand out.
   Insertions have no corrected snippet, so they cannot be highlighted. */
function highlightCorrections(originalText, corrections) {
  let html = "";
  let searchStart = 0;
  let cursor = 0;
  for (const correction of corrections) {
    if (!correction.corrected) {
      continue;
    }
    const at = originalText.indexOf(correction.corrected, searchStart);
    if (at === -1) {
      continue;
    }
    html += escapeHtml(originalText.slice(cursor, at));
    html += "<mark>" + escapeHtml(correction.corrected) + "</mark>";
    cursor = at + correction.corrected.length;
    searchStart = cursor;
  }
  html += escapeHtml(originalText.slice(cursor));
  return html;
}

function escapeHtml(text) {
  const ampersand = String.fromCharCode(38);
  const lessThan = String.fromCharCode(60);
  const greaterThan = String.fromCharCode(62);
  return text
    .replaceAll(ampersand, ampersand + "amp;")
    .replaceAll(lessThan, ampersand + "lt;")
    .replaceAll(greaterThan, ampersand + "gt;");
}

function renderResult(result) {
  correctedText.innerHTML = highlightCorrections(
    result.corrected_text,
    result.corrections,
  );
  copyButton.disabled = false;
  correctionsList.textContent = "";
  noCorrections.hidden = result.corrections.length !== 0;
  correctionCount.hidden = result.corrections.length === 0;
  correctionCount.textContent = result.corrections.length;
  for (const correction of result.corrections) {
    const item = document.createElement("li");
    item.append(makeBadge(correction.category));
    item.append(makeSnippet(correction.original, correction.corrected));
    const explanation = document.createElement("p");
    explanation.className = "explanation";
    explanation.textContent = correction.explanation;
    item.append(explanation);
    correctionsList.append(item);
  }
}

function makeBadge(category) {
  const badge = document.createElement("span");
  badge.className = "badge " + (CATEGORY_LABELS[category] || "style");
  badge.textContent = CATEGORY_LABELS[category] || category;
  return badge;
}

function makeSnippet(original, corrected) {
  const wrapper = document.createElement("span");
  const before = document.createElement("span");
  before.className = "correction-snippet";
  before.textContent = original || "(added)";
  const after = document.createElement("span");
  after.className = "correction-snippet changed";
  after.textContent = corrected || "(removed)";
  wrapper.append(before, " → ", after);
  return wrapper;
}

async function proofread() {
  const payload = {
    text: inputText.value,
    language: document.getElementById("language").value,
    speech_register: document.getElementById("register").value,
    explanation_language: document.getElementById("explanation-language").value,
  };
  setError("");
  setBusy(true);
  try {
    const response = await fetch("/proofread", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      const problem = await response.json().catch(() => null);
      const detail = problem && problem.detail ? problem.detail : response.statusText;
      setError("Proofreading failed: " + detail);
      return;
    }
    renderResult(await response.json());
  } catch (err) {
    setError("Proofreading failed: could not reach the backend.");
  } finally {
    setBusy(false);
  }
}

/* Copy helper that also works on plain HTTP (LAN), where the async
   Clipboard API is unavailable outside secure contexts. */
function copyTextToClipboard(text) {
  if (navigator.clipboard && window.isSecureContext) {
    return navigator.clipboard.writeText(text);
  }
  const scratch = document.createElement("textarea");
  scratch.value = text;
  scratch.setAttribute("readonly", "");
  scratch.style.position = "fixed";
  scratch.style.left = "-9999px";
  document.body.append(scratch);
  scratch.select();
  try {
    const succeeded = document.execCommand("copy");
    if (!succeeded) {
      throw new Error("execCommand copy failed");
    }
  } finally {
    scratch.remove();
  }
  return Promise.resolve();
}

function showCopyState(message) {
  copyButton.textContent = message;
  copyButton.classList.add("copied");
  setTimeout(() => {
    copyButton.textContent = "Copy";
    copyButton.classList.remove("copied");
  }, 1500);
}

async function copyCorrectedText() {
  try {
    await copyTextToClipboard(correctedText.textContent);
    showCopyState("Copied!");
  } catch (err) {
    showCopyState("Copy failed");
  }
}

fillLanguageDropdowns();
updateCharCounter();
inputText.addEventListener("input", updateCharCounter);
proofreadButton.addEventListener("click", proofread);
copyButton.addEventListener("click", copyCorrectedText);

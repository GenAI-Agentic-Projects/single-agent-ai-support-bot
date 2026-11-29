const form = document.querySelector("#chat-form");
const questionInput = document.querySelector("#question");
const submitButton = document.querySelector("#submit-button");
const responseArea = document.querySelector("#response-area");
const exampleButtons = document.querySelectorAll(".example-button");

function escapeHtml(value) {
  const element = document.createElement("div");
  element.textContent = value;
  return element.innerHTML;
}

function setLoading(isLoading) {
  submitButton.disabled = isLoading;
  submitButton.textContent = isLoading ? "Sending" : "Send";
}

function renderAnswer(data) {
  const answer = escapeHtml(data.answer || "No answer was returned.");
  const sources = Array.isArray(data.sources)
    ? data.sources.filter((source) => /^https?:\/\//i.test(source))
    : [];
  const sourcesHtml = sources.length
    ? `<section class="sources"><h2>Sources</h2><ul>${sources
        .map((source) => `<li><a href="${escapeHtml(source)}" target="_blank" rel="noopener noreferrer">${escapeHtml(source)}</a></li>`)
        .join("")}</ul></section>`
    : "";

  responseArea.innerHTML = `<article class="assistant-message"><p>${answer}</p>${sourcesHtml}</article>`;
}

function renderError(message) {
  responseArea.innerHTML = `<p class="error-message" role="alert">${escapeHtml(message)}</p>`;
}

async function submitQuestion(question) {
  setLoading(true);
  responseArea.innerHTML = '<p class="loading" role="status">The assistant is looking through approved sources…</p>';

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });

    let data = null;
    try {
      data = await response.json();
    } catch (error) {
      data = null;
    }

    if (!response.ok) {
      const detail = data && typeof data.detail === "string"
        ? data.detail
        : "The support assistant is temporarily unavailable. Please try again.";
      renderError(detail);
      return;
    }

    renderAnswer(data);
  } catch (error) {
    renderError("Could not reach the support assistant. Please check that the service is running and try again.");
  } finally {
    setLoading(false);
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const question = questionInput.value.trim();

  if (!question) {
    renderError("Enter a question before sending.");
    questionInput.focus();
    return;
  }

  submitQuestion(question);
});

exampleButtons.forEach((button) => {
  button.addEventListener("click", () => {
    questionInput.value = button.textContent.trim();
    questionInput.focus();
  });
});

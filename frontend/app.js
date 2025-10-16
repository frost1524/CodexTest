const DEFAULT_SUBJECT = "Uber - Daily Metrics Report - 2025-10-16";
const POLL_INTERVAL_MS = 1200;

const runBtn = document.getElementById("run-btn");
const subjectInput = document.getElementById("subject");
const statusBanner = document.getElementById("status");
const statusText = document.getElementById("status-text");
const statusSpinner = statusBanner.querySelector(".spinner");
const summaryBanner = document.getElementById("summary-banner");
const summarySubject = document.getElementById("current-subject");
const summaryQuery = document.getElementById("current-query");
const emailRecipient = document.getElementById("email-recipient");
const progressSection = document.getElementById("progress-section");
const progressList = document.getElementById("progress-steps");
const progressNote = document.getElementById("progress-note");

const emailSection = document.getElementById("email-section");
const previewSection = document.getElementById("preview-section");
const analysisSection = document.getElementById("analysis-section");
const emailSubject = document.getElementById("email-subject");
const emailFrom = document.getElementById("email-from");
const emailDate = document.getElementById("email-date");
const emailSnippet = document.getElementById("email-snippet");
const emailBody = document.getElementById("email-body");
const previewMeta = document.getElementById("preview-meta");
const previewTableHead = document.querySelector("#preview-table thead");
const previewTableBody = document.querySelector("#preview-table tbody");
const analysisText = document.getElementById("analysis-text");

subjectInput.value = DEFAULT_SUBJECT;

const gptProgressContainer = document.getElementById("gpt-progress");
const gptProgressFill = document.getElementById("gpt-progress-fill");
const gptProgressTime = document.getElementById("gpt-progress-time");

let gptProgressInterval = null;
let gptProgressRunning = false;
let gptProgressStartTime = null;
const GPT_PROGRESS_DURATION = 120000;

let activePollToken = null;

runBtn.addEventListener("click", async () => {
    cancelActivePoll();
    hideSections();
    setStatus("Starting analysis job…", true);
    runBtn.disabled = true;

    try {
        const job = await startJob(subjectInput.value.trim());
        updateSummary(job, true);
        renderProgress(job.steps);
        const token = { aborted: false };
        activePollToken = token;
        await pollJob(job, token);
    } catch (error) {
        setStatus(error.message || String(error), false, true);
    } finally {
        runBtn.disabled = false;
    }
});

function cancelActivePoll() {
    if (activePollToken) {
        activePollToken.aborted = true;
        activePollToken = null;
    }
}

async function startJob(subject) {
    const response = await fetch("/api/run-analysis", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ subject }),
    });
    const payload = await response.json();
    if (!response.ok) {
        throw new Error(payload.error || payload.message || "Failed to start analysis");
    }
    return payload;
}

async function pollJob(initialJob, token) {
    let job = initialJob;
    let emailRendered = false;
    let previewRendered = false;
    while (!token.aborted) {
        applyJobState(job, { emailRendered, previewRendered });
        emailRendered = emailRendered || Boolean(job.email);
        previewRendered = previewRendered || Boolean(job.result && job.result.analysis);

        if (job.status === "completed" || job.status === "error") {
            break;
        }
        await delay(POLL_INTERVAL_MS);
        const response = await fetch(`/api/job-status/${job.id}`);
        if (!response.ok) {
            throw new Error("Failed to poll job status");
        }
        job = await response.json();
    }
    applyJobState(job, { emailRendered: false, previewRendered: false });
}

function applyJobState(job, flags = {}) {
    if (!job) {
        return;
    }
    updateSummary(job);
    renderProgress(job.steps);

    if (job.email && !flags.emailRendered) {
        renderEmail(job.email);
    }

    if (job.status === "completed" || job.status === "error") {
        const result = job.result || {};
        handleResult(job, result);
        activePollToken = null;
        return;
    }

    setStatus("Processing…", true);
}

function handleResult(job, result) {
    const status = result.status;
    const message = result.message;

    if (status === "ok" && result.analysis && result.email) {
        renderEmail(result.email);
        renderPreview(result.analysis.preview);
        renderAnalysis(result.analysis.analysis_text);
        setStatus("Analysis complete.");
        return;
    }

    if (status === "no_email") {
        setStatus(message || "No matching email found.", false, true);
        return;
    }

    if (status === "no_attachment") {
        if (result.email) {
            renderEmail(result.email);
        }
        setStatus(message || "Email did not include a CSV attachment.", false, true);
        return;
    }

    if (status === "error" || job.error) {
        setStatus(message || job.error || "Analysis failed.", false, true);
        return;
    }

    setStatus("Job finished.");
}

function setStatus(message, isLoading = false, isError = false) {
    statusBanner.classList.remove("hidden");
    statusBanner.classList.toggle("error", Boolean(isError));
    statusText.textContent = message;
    statusSpinner.style.display = isLoading ? "inline-block" : "none";
}

function hideSections() {
    [summaryBanner, progressSection, emailSection, previewSection, analysisSection].forEach((section) => {
        section.classList.add("hidden");
    });
    statusBanner.classList.add("hidden");
    stopGPTProgressBar();
    emailRecipient.textContent = "—";
    progressList.innerHTML = "";
    progressNote.classList.add("hidden");
    emailBody.textContent = "";
    previewTableHead.innerHTML = "";
    previewTableBody.innerHTML = "";
    analysisText.innerHTML = "";
    previewMeta.textContent = "";
}

function updateSummary(job, resetRecipient = false) {
    if (!job) {
        return;
    }
    summarySubject.textContent = job.subject || DEFAULT_SUBJECT;
    summaryQuery.textContent = job.query || "";
    if (job.email && job.email.recipient) {
        emailRecipient.textContent = job.email.recipient;
    } else if (resetRecipient) {
        emailRecipient.textContent = "—";
    }
    summaryBanner.classList.remove("hidden");
}

function renderProgress(steps = []) {
    progressList.innerHTML = "";
    let highlightNote = false;

    steps.forEach((step) => {
        const status = step.status || "pending";
        const li = document.createElement("li");
        li.className = `progress-step ${status}`;

        const dot = document.createElement("span");
        dot.className = "status-dot";

        const body = document.createElement("div");
        body.className = "step-body";

        const label = document.createElement("span");
        label.className = "step-label";
        label.textContent = step.label;
        body.appendChild(label);

        if (step.detail) {
            const detail = document.createElement("span");
            detail.className = "step-detail";
            detail.textContent = step.detail;
            body.appendChild(detail);
        }

        li.appendChild(dot);
        li.appendChild(body);
        progressList.appendChild(li);

        if (step.id === "analyze" && status === "in_progress") {
            highlightNote = true;
            startGPTProgressBar();
        }
        if (step.id === "analyze" && (status === "completed" || status === "failed")) {
            stopGPTProgressBar();
        }
    });

    if (steps.length) {
        progressSection.classList.remove("hidden");
    }

    if (highlightNote) {
        progressNote.classList.remove("hidden");
    } else {
        progressNote.classList.add("hidden");
    }
}

function renderEmail(email) {
    if (!email) {
        return;
    }

    emailSubject.textContent = email.subject || "(no subject)";
    emailFrom.textContent = email.sender || "";
    emailDate.textContent = email.date || "";
    emailSnippet.textContent = email.snippet || "";
    emailBody.textContent = email.body || "";

    emailSection.classList.remove("hidden");
}

function renderPreview(preview) {
    if (!preview || !preview.columns) {
        return;
    }

    previewMeta.textContent = `${preview.filename} • ${preview.shape[0]} rows × ${preview.shape[1]} columns`;
    previewTableHead.innerHTML = "";
    previewTableBody.innerHTML = "";

    const headerRow = document.createElement("tr");
    preview.columns.forEach((column) => {
        const th = document.createElement("th");
        th.textContent = column;
        headerRow.appendChild(th);
    });
    previewTableHead.appendChild(headerRow);

    (preview.head || []).forEach((row) => {
        const tr = document.createElement("tr");
        preview.columns.forEach((column) => {
            const td = document.createElement("td");
            const value = row[column];
            td.textContent = value === null || value === undefined ? "" : value;
            tr.appendChild(td);
        });
        previewTableBody.appendChild(tr);
    });

    previewSection.classList.remove("hidden");
}

function renderAnalysis(markdown) {
    if (!markdown) {
        analysisText.textContent = "Analysis returned no text.";
    } else {
        const sections = parseAnalysisMarkdown(markdown);
        if (sections.length) {
            analysisText.innerHTML = buildAnalysisHtml(sections);
        } else {
            analysisText.innerHTML = convertMarkdownToHtml(markdown);
        }
    }
    analysisSection.classList.remove("hidden");
}

function parseAnalysisMarkdown(markdown) {
    const lines = markdown.split(/\n+/);
    const sections = [];
    let current = null;

    for (const raw of lines) {
        const match = raw.match(/^(\s*)-\s+(.*)$/);
        if (!match) {
            const text = raw.trim();
            if (text && current) {
                current.items.push(text);
            }
            continue;
        }
        const indent = match[1].length;
        const text = match[2].trim();
        if (indent === 0) {
            current = {
                title: prettifyTitle(text),
                items: [],
            };
            sections.push(current);
        } else {
            if (!current) {
                current = { title: "Details", items: [] };
                sections.push(current);
            }
            current.items.push(text);
        }
    }
    return sections;
}

function prettifyTitle(text) {
    return text.replace(/^[*-]\s*/, "").replace(/[.:]*$/, "");
}

function buildAnalysisHtml(sections) {
    return `
        <div class="analysis-grid">
            ${sections
                .map((section) => {
                    const className = section.title.toLowerCase().includes("suggested action") || section.title.toLowerCase().includes("next action")
                        ? "analysis-card accent"
                        : "analysis-card";
                    const items = section.items
                        .map((item) => `<li>${convertInlineMarkdown(item)}</li>`)
                        .join("");
                    return `
                        <section class="${className}">
                            <h3>${escapeHtml(section.title)}</h3>
                            ${items ? `<ul>${items}</ul>` : ""}
                        </section>
                    `;
                })
                .join("")}
        </div>
    `;
}

function convertInlineMarkdown(text) {
    let escaped = escapeHtml(text);
    escaped = escaped.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    escaped = escaped.replace(/\*(.+?)\*/g, "<em>$1</em>");
    return escaped;
}

function convertMarkdownToHtml(markdown) {
    const lines = markdown.split(/\n+/);
    const html = [];
    let inList = false;

    for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed) {
            continue;
        }
        if (trimmed.startsWith("- ")) {
            if (!inList) {
                html.push("<ul>");
                inList = true;
            }
            const content = trimmed.slice(2);
            html.push(`<li>${convertInlineMarkdown(content)}</li>`);
        } else {
            if (inList) {
                html.push("</ul>");
                inList = false;
            }
            html.push(`<p>${convertInlineMarkdown(trimmed)}</p>`);
        }
    }
    if (inList) {
        html.push("</ul>");
    }
    return html.join("");
}

function escapeHtml(str) {
    return str.replace(/[&<>\"]/g, (char) => {
        switch (char) {
            case "&":
                return "&amp;";
            case "<":
                return "&lt;";
            case ">":
                return "&gt;";
            case '"':
                return "&quot;";
            default:
                return char;
        }
    });
}

function delay(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
}

function startGPTProgressBar() {
    if (gptProgressRunning) {
        return;
    }
    
    if (gptProgressInterval) {
        clearInterval(gptProgressInterval);
    }
    
    gptProgressRunning = true;
    gptProgressContainer.classList.remove("hidden");
    gptProgressStartTime = Date.now();
    
    gptProgressInterval = setInterval(() => {
        const elapsed = Date.now() - gptProgressStartTime;
        const progress = Math.min((elapsed / GPT_PROGRESS_DURATION) * 100, 100);
        const remainingSeconds = Math.max(0, Math.ceil((GPT_PROGRESS_DURATION - elapsed) / 1000));
        
        gptProgressFill.style.width = progress + "%";
        
        const minutes = Math.floor(remainingSeconds / 60);
        const seconds = remainingSeconds % 60;
        gptProgressTime.textContent = `${minutes}:${seconds.toString().padStart(2, '0')}`;
        
        if (progress >= 100) {
            clearInterval(gptProgressInterval);
            gptProgressInterval = null;
        }
    }, 100);
}

function stopGPTProgressBar() {
    gptProgressRunning = false;
    if (gptProgressInterval) {
        clearInterval(gptProgressInterval);
        gptProgressInterval = null;
    }
    gptProgressContainer.classList.add("hidden");
    gptProgressFill.style.width = "0%";
    gptProgressTime.textContent = "2:00";
}

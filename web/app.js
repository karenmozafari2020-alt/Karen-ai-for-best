const form = document.querySelector("#form");
const chat = document.querySelector("#chat");
const msg = document.querySelector("#message");
const statusBox = document.querySelector("#status");
const sendButton = document.querySelector("#send");

function bubble(text, who = "bot") {
  const d = document.createElement("div");
  d.className = "bubble " + who;
  d.textContent = text;
  chat.appendChild(d);
  chat.scrollTop = chat.scrollHeight;
  return d;
}

async function loadStatus() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 12000);
  try {
    const response = await fetch("/api/status", {
      method: "GET",
      cache: "no-store",
      signal: controller.signal
    });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const data = await response.json();
    statusBox.textContent =
      `حافظه: ${data.knowledge_items ?? "؟"} مورد · Supabase: ${data.supabase_configured ? "متصل" : "تنظیم نشده"}`;
  } catch (error) {
    statusBox.textContent = error.name === "AbortError"
      ? "سرور دیر پاسخ می‌دهد؛ ارسال سؤال همچنان امکان‌پذیر است."
      : "وضعیت سرور دریافت نشد؛ اتصال را بررسی کن.";
  } finally {
    clearTimeout(timer);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  event.stopPropagation();

  const question = msg.value.trim();
  if (!question || sendButton.disabled) return;

  bubble(question, "user");
  msg.value = "";
  const waiting = bubble("دارم بررسی می‌کنم...");
  sendButton.disabled = true;
  sendButton.textContent = "در حال بررسی...";

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 65000);

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: question,
        allow_web: document.querySelector("#web").checked
      }),
      signal: controller.signal
    });

    const raw = await response.text();
    let data;
    try {
      data = JSON.parse(raw);
    } catch {
      throw new Error(`پاسخ سرور قابل‌خواندن نیست (HTTP ${response.status})`);
    }

    if (!response.ok) {
      throw new Error(data.detail || data.error || `خطای سرور: ${response.status}`);
    }

    waiting.textContent = data.answer || "سرور پاسخ خالی فرستاد.";
    if (data.mode === "web_research_unverified") {
      waiting.textContent += "\n\n⚠️ این اطلاعات ذخیره شده اما هنوز تأیید نشده است.";
    }
    if (Array.isArray(data.sources) && data.sources.length) {
      waiting.textContent += "\n\nمنابع:\n" +
        data.sources.map((source, index) =>
          `${index + 1}. ${source.title || "منبع"} — ${source.url || ""}`
        ).join("\n");
    }
  } catch (error) {
    waiting.textContent = error.name === "AbortError"
      ? "زمان پاسخ‌گویی سرور بیش از حد طول کشید. دوباره تلاش کن."
      : "خطا در ارتباط با سرور: " + error.message;
  } finally {
    clearTimeout(timer);
    sendButton.disabled = false;
    sendButton.textContent = "ارسال سؤال";
    msg.focus();
  }
});

loadStatus();

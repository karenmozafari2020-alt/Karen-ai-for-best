(() => {
"use strict";
const $ = (s) => document.querySelector(s);
const chat = $("#chat"), msg = $("#message"), send = $("#send"), statusBox = $("#status");

function bubble(text, who = "bot") {
  const node = document.createElement("article");
  node.className = "bubble " + who;
  const label = document.createElement("strong");
  label.textContent = who === "user" ? "شما" : "KAREN";
  const body = document.createElement("p");
  body.textContent = text;
  node.append(label, body);
  chat.appendChild(node);
  chat.scrollTop = chat.scrollHeight;
  return body;
}
async function loadStatus() {
  try {
    const r = await fetch("/api/status", {cache:"no-store"});
    if (!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    statusBox.textContent = `آنلاین · حافظهٔ محلی: ${d.local_knowledge_items} · Supabase: ${d.supabase_configured ? "تنظیم شده" : "تنظیم نشده"}`;
  } catch {
    statusBox.textContent = "وضعیت سرور دریافت نشد؛ ممکن است سرور در حال بیدارشدن باشد.";
  }
}
async function sendMessage() {
  const question = msg.value.trim();
  if (!question || send.disabled) return;
  bubble(question, "user");
  msg.value = "";
  const answer = bubble("در حال بررسی حافظه و جست‌وجوی وب...", "bot");
  send.disabled = true;
  send.textContent = "در حال پردازش...";
  try {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 70000);
    let response;
    try {
      response = await fetch("/api/chat", {
        method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({message:question, allow_web:$("#web").checked}),
        signal:controller.signal
      });
    } finally { clearTimeout(timeout); }
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "خطای سرور " + response.status);
    answer.textContent = data.answer || "پاسخی دریافت نشد.";
    if (data.mode === "web_research_unverified") answer.textContent += "\n\n⚠️ این اطلاعات هنوز تأیید نشده است.";
    if (data.mode === "search_error") answer.textContent += "\n\nهیچ اطلاعاتی ذخیره نشد.";
    if (Array.isArray(data.sources) && data.sources.length) {
      answer.textContent += "\n\nمنابع:\n" + data.sources.map((s,i)=>`${i+1}. ${s.title} — ${s.url}`).join("\n");
    }
  } catch (err) {
    answer.textContent = err.name === "AbortError" ? "پاسخ سرور بیش از حد طول کشید؛ دوباره تلاش کن." : "خطا: " + (err.message || "اتصال برقرار نشد");
  } finally {
    send.disabled = false;
    send.innerHTML = 'ارسال پیام <span>➤</span>';
    msg.focus();
  }
}
send.addEventListener("click", sendMessage);
msg.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); sendMessage(); }
});
loadStatus();
})();

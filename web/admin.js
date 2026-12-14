(() => {
"use strict";
const $ = (s) => document.querySelector(s);
const token = () => $("#token").value.trim();
async function showStatus() {
  try { const r=await fetch("/api/status"); $("#status").textContent=JSON.stringify(await r.json(),null,2); }
  catch(e) { $("#status").textContent="خطا: "+e.message; }
}
$("#save").addEventListener("click", async () => {
  $("#result").textContent="در حال ذخیره...";
  const payload={question:$("#q").value,answer:$("#a").value,
    keywords:$("#kw").value.split(",").map(x=>x.trim()).filter(Boolean),
    verified:$("#verified").checked};
  try {
    const r=await fetch("/api/teach",{method:"POST",
      headers:{"Content-Type":"application/json","Authorization":"Bearer "+token()},
      body:JSON.stringify(payload)});
    const d=await r.json();
    $("#result").textContent=r.ok ? (d.save_status?.supabase_saved ? "ذخیره شد؛ SQLite و Supabase." : "در حافظه محلی ذخیره شد. وضعیت Supabase: "+(d.save_status?.supabase_error||"بررسی نشده")) : (d.detail||"ذخیره ناموفق بود.");
    showStatus();
  } catch(e) { $("#result").textContent="خطا: "+e.message; }
});
$("#doResearch").addEventListener("click", async () => {
  $("#researchResult").textContent="در حال تحقیق...";
  try {
    const r=await fetch("/api/research",{method:"POST",
      headers:{"Content-Type":"application/json","Authorization":"Bearer "+token()},
      body:JSON.stringify({query:$("#research").value})});
    const d=await r.json();
    $("#researchResult").textContent=r.ok ? d.answer+"\n\nذخیره شد؛ تأییدنشده." : JSON.stringify(d.detail||d,null,2);
    showStatus();
  } catch(e) { $("#researchResult").textContent="خطا: "+e.message; }
});
showStatus();
})();

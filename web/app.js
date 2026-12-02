const messages=document.getElementById("messages");
const form=document.getElementById("chatForm");
const input=document.getElementById("message");
const send=document.getElementById("send");

function bubble(text,who){
  const el=document.createElement("div");
  el.className="bubble "+who;
  el.textContent=text;
  messages.appendChild(el);
  messages.scrollTop=messages.scrollHeight;
}
async function refresh(){
  try{
    const r=await fetch("/api/status");
    const d=await r.json();
    document.getElementById("status").textContent=d.supabase_configured?"● آنلاین · حافظه ابری":"● Supabase تنظیم نشده";
    document.getElementById("chars").textContent=d.training_characters;
    document.getElementById("memories").textContent=d.memory_items;
  }catch{
    document.getElementById("status").textContent="● آفلاین";
  }
}
form.addEventListener("submit",async e=>{
  e.preventDefault();
  const message=input.value.trim();
  if(!message)return;
  bubble(message,"user");
  input.value="";
  send.disabled=true;
  send.textContent="...";
  try{
    const r=await fetch("/api/chat",{
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify({message})
    });
    const d=await r.json();
    bubble(d.answer||d.detail||"پاسخی دریافت نشد.","bot");
  }catch{
    bubble("ارتباط با سرور برقرار نشد.","bot");
  }finally{
    send.disabled=false;
    send.textContent="ارسال ↗";
    refresh();
  }
});
refresh();

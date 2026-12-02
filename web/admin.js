const button=document.getElementById("teachButton");
const result=document.getElementById("result");
button.addEventListener("click",async()=>{
  const token=document.getElementById("token").value.trim();
  const trigger=document.getElementById("trigger").value.trim();
  const answer=document.getElementById("answer").value.trim();
  const keywords=document.getElementById("keywords").value.split(",").map(x=>x.trim()).filter(Boolean);
  if(!token||!trigger||!answer){
    result.textContent="توکن، سؤال نمونه و پاسخ را کامل وارد کن.";
    return;
  }
  button.disabled=true;
  result.textContent="در حال ذخیره...";
  try{
    const response=await fetch("/api/teach",{
      method:"POST",
      headers:{
        "Content-Type":"application/json",
        "Authorization":"Bearer "+token
      },
      body:JSON.stringify({trigger,answer,keywords})
    });
    const data=await response.json();
    if(!response.ok)throw new Error(data.detail||"ذخیره ناموفق بود.");
    result.textContent="آموزش با موفقیت در Supabase ذخیره شد.";
    document.getElementById("trigger").value="";
    document.getElementById("keywords").value="";
    document.getElementById("answer").value="";
  }catch(error){
    result.textContent="خطا: "+error.message;
  }finally{
    button.disabled=false;
  }
});

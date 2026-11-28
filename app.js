const fileInput=document.getElementById("fileInput");
const dropzone=document.getElementById("dropzone");
const textArea=document.getElementById("documentText");
const charCount=document.getElementById("charCount");
const errorBox=document.getElementById("errorMessage");
const loading=document.getElementById("loadingOverlay");
const loadingMessages=["Finding your focus…","Connecting the key ideas…","Preparing your next steps…"];
let loadingMessageTimer=null;
const results=document.getElementById("resultsSection");
const selectedLabel=document.getElementById("fileSelected");
let selectedFile=null, latestReport=null;

function showToast(message){const t=document.getElementById("toast");t.textContent=message;t.classList.add("show");setTimeout(()=>t.classList.remove("show"),2400)}
function setError(message=""){errorBox.textContent=message}
function setFile(file){
  if(!file)return;
  const allowed=[".txt",".md",".pdf",".docx"];
  const ext="."+file.name.split(".").pop().toLowerCase();
  if(!allowed.includes(ext)){setError("Please choose a PDF, DOCX, TXT or MD file.");return}
  if(file.size>10*1024*1024){setError("File is larger than the 10 MB limit.");return}
  selectedFile=file;selectedLabel.textContent="✓ "+file.name+" · "+(file.size/1024).toFixed(0)+" KB";setError("");
}
fileInput.addEventListener("change",e=>setFile(e.target.files[0]));
["dragenter","dragover"].forEach(ev=>dropzone.addEventListener(ev,e=>{e.preventDefault();dropzone.classList.add("dragover")}));
["dragleave","drop"].forEach(ev=>dropzone.addEventListener(ev,e=>{e.preventDefault();dropzone.classList.remove("dragover")}));
dropzone.addEventListener("drop",e=>setFile(e.dataTransfer.files[0]));
textArea.addEventListener("input",()=>{charCount.textContent=textArea.value.length.toLocaleString()+" characters"});
document.getElementById("focusInput").addEventListener("click",()=>document.getElementById("inputPanel").scrollIntoView({behavior:"smooth"}));

async function analyze(){
  setError("");
  const text=textArea.value.trim();
  if(!selectedFile&&!text){setError("Upload a document or paste some text to get started.");return}
  if(!selectedFile&&text.length<30){setError("Please enter at least 30 characters.");return}
  const btn=document.getElementById("analyzeBtn");btn.disabled=true;loading.classList.remove("hidden");
    const loadingTitle=loading.querySelector("h3");let messageIndex=0;
    loadingTitle.textContent=loadingMessages[0];
    loadingMessageTimer=setInterval(()=>{messageIndex=(messageIndex+1)%loadingMessages.length;loadingTitle.textContent=loadingMessages[messageIndex]},2300);
  try{
    const form=new FormData();
    if(selectedFile)form.append("file",selectedFile);
    if(text)form.append("text",text);
    const response=await fetch("/api/summarize",{method:"POST",body:form});
    const payload=await response.json().catch(()=>({detail:"The server returned an unreadable response."}));
    if(!response.ok)throw new Error(payload.detail||payload.error||"Could not analyze this document.");
    const data=payload.data||payload;
    latestReport={
      summary:data.summary||"No summary was returned.",
      keyPoints:data.key_points||data.keyPoints||"No key points were returned.",
      actionItems:data.action_items||data.actionItems||"No action items were returned.",
      sourceChunks:data.source_chunks_processed??data.sourceChunksProcessed??"—",
      sourceCharacters:data.source_character_count??data.sourceCharacterCount??"—"
    };
    renderReport(latestReport);
    results.classList.remove("hidden");results.scrollIntoView({behavior:"smooth",block:"start"});
    showToast("Your clarity report is ready.");
  }catch(err){setError(err.message||"Something went wrong. Please try again.");}
  finally{loading.classList.add("hidden");btn.disabled=false;if(loadingMessageTimer){clearInterval(loadingMessageTimer);loadingMessageTimer=null}}
}
function renderReport(data){
  document.getElementById("summaryResult").textContent=data.summary;
  document.getElementById("keyPointsResult").innerHTML=formatList(data.keyPoints);
  document.getElementById("actionItemsResult").innerHTML=formatList(data.actionItems);
  document.getElementById("reportMeta").textContent=`${data.sourceChunks} sections processed · ${Number(data.sourceCharacters).toLocaleString()} source characters`;
}
function formatList(raw){
  const lines=String(raw||"").split(/\n|(?<=[.!?])\s+(?=[A-Z•\-])/).map(x=>x.replace(/^\s*(?:[-*•]|\d+[.)])\s*/,"").trim()).filter(Boolean);
  if(!lines.length)return "<p>No information available.</p>";
  return "<ul>"+lines.map(x=>"<li>"+escapeHtml(x)+"</li>").join("")+"</ul>";
}
function escapeHtml(s){return s.replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
document.getElementById("analyzeBtn").addEventListener("click",analyze);
document.querySelectorAll("[data-copy]").forEach(btn=>btn.addEventListener("click",async()=>{
  if(!latestReport)return;const key=btn.dataset.copy;const val=latestReport[key];
  try{await navigator.clipboard.writeText(val);showToast("Copied to clipboard.")}catch(e){showToast("Clipboard access unavailable.")}
}));
document.getElementById("downloadBtn").addEventListener("click",()=>{
  if(!latestReport)return;
  const content=`TAKE one action — Clarity Report\n\nEXECUTIVE SUMMARY\n${latestReport.summary}\n\nKEY TAKEAWAYS\n${latestReport.keyPoints}\n\nPOTENTIAL ACTIONS\n${latestReport.actionItems}\n\nSource sections processed: ${latestReport.sourceChunks}\nSource characters: ${latestReport.sourceCharacters}\n\nAI-generated content may contain errors. Verify important details against the source.`;
  const blob=new Blob([content],{type:"text/plain;charset=utf-8"});const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="take-one-action-report.txt";a.click();URL.revokeObjectURL(url);
});
document.getElementById("newAnalysisBtn").addEventListener("click",()=>{
  textArea.value="";charCount.textContent="0 characters";selectedFile=null;fileInput.value="";selectedLabel.textContent="";results.classList.add("hidden");setError("");document.getElementById("inputPanel").scrollIntoView({behavior:"smooth"});
});
async function checkHealth(){
  const dot=document.querySelector(".status-dot"),label=document.getElementById("connectionText");
  try{const r=await fetch("/api/health");if(!r.ok)throw new Error();const d=await r.json();label.textContent=d.model_loaded?"AI service ready":"Service online · model loading";dot.style.background=d.model_loaded?"#54d2b4":"#e8b85c"}
  catch(e){label.textContent="Backend not connected";dot.style.background="#e27a7a"}
}
checkHealth();
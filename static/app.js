"use strict";
const $=id=>document.getElementById(id);
let employee=null, busy=false, recognition=null, speechInput=false, aiMode=null;
let recorder=null, mediaStream=null, recordingTimer=null, voiceBusy=false;
const endpoint=async(path, body)=>{
 const opts={credentials:"same-origin"};
 if(body!==undefined){opts.method="POST";opts.headers={"Content-Type":"application/json"};opts.body=JSON.stringify(body);}
 const r=await fetch(path,opts);const data=await r.json();
 if(!r.ok)throw Error(typeof data.detail==="string"?data.detail:"Request failed");
 return data;
};
const element=(tag,cls,text)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x;};
function scrollToLatest(){$("conversation").scrollTop=$("conversation").scrollHeight;}
function setEmployee(id){employee=id;$("employee-label").textContent=id||"Not signed in";$("avatar").textContent=id?id.slice(-2):"E";}
function resetChat(){
 if(busy||voiceBusy||recorder)return;
 $("conversation").querySelectorAll(".message").forEach(x=>x.remove());$("intro").hidden=false;
 $("activity").replaceChildren();$("activity-empty").hidden=false;
 $("sources").replaceChildren(element("div","activity-empty","No policy sources yet."));
 $("metrics").textContent="";$("message").value="";speechInput=false;
 if("speechSynthesis" in window)window.speechSynthesis.cancel();
}
function addMessage(text,who,status,sources=[]){
 $("intro").hidden=true;
 const row=element("div","message "+who);
 if(who==="assistant")row.append(element("div","message-icon","D"));
 const bubble=element("div","bubble");
 if(status)bubble.append(element("span","message-status "+status,status==="answered"?"Answered":status));
 bubble.append(element("div","",text));
 if(sources.length){
   const src=element("div","inline-sources","Policy sources");
   sources.forEach(s=>{const d=element("details");d.append(element("summary","",s.id+" · "+s.title),element("p","",s.excerpt),element("small","",s.path+" · v"+s.version));src.append(d);});
   bubble.append(src);
 }
 row.append(bubble);$("conversation").append(row);scrollToLatest();return bubble;
}
function activity(data){
 $("activity-empty").hidden=true;$("activity").replaceChildren();
 data.activity.forEach(t=>$("activity").append(element("li","",t)));
 $("sources").replaceChildren();
 if(!data.sources.length)$("sources").append(element("div","activity-empty","No policy citation for this response."));
 for(const s of data.sources){
  const c=element("article","source");
  c.append(element("div","source-id",s.id),element("strong","",s.title),element("p","",s.excerpt),element("small","",s.path+" · v"+s.version));
  $("sources").append(c);
 }
 $("metrics").textContent="Route: "+data.route+" · "+data.latency_ms+" ms · "+data.mode+" mode";
}
async function signIn(){
 try{const data=await endpoint("/api/session");setEmployee(data.employee_id);}
 catch{setEmployee(null);if(!$("login-dialog").open)$("login-dialog").showModal();}
}
$("login-form").addEventListener("submit",async e=>{
 e.preventDefault();$("login-error").textContent="";
 try{const data=await endpoint("/api/login",{employee_id:$("employee").value,pin:$("pin").value});
 setEmployee(data.employee_id);$("login-dialog").close();$("pin").value="";resetChat();}
 catch(error){$("login-error").textContent=error.message;}
});
$("login-dialog").addEventListener("cancel",e=>{if(!employee)e.preventDefault();});
$("logout").addEventListener("click",async()=>{if(busy||voiceBusy||recorder)return;await endpoint("/api/logout",{});setEmployee(null);resetChat();$("login-dialog").showModal();});
$("new-chat").addEventListener("click",resetChat);
async function ask(question,channel="text"){
 if(busy||voiceBusy||recorder||!employee||!question.trim())return;
 if(question.length<2||question.length>1000){$("voice-status").textContent="Enter a question between 2 and 1,000 characters.";return;}
 busy=true;$("send").disabled=true;$("message").value="";speechInput=false;
 addMessage(question,"user");const wait=addMessage("Checking the right sources and tools…","assistant");
 try{
  const answer=await endpoint("/api/chat",{question:question.trim(),channel});
  wait.parentElement.remove();const bubble=addMessage(answer.answer,"assistant",answer.status,answer.sources);
  activity(answer);
  if(answer.status==="escalation"){
   const b=element("button","inline-action","Review and create ticket");b.type="button";
   b.onclick=()=>openTicket(question);bubble.append(b);
  }
  if(channel==="voice"||$("speak").checked)readAnswer(answer.answer);
 }catch(error){wait.parentElement.remove();addMessage(error.message,"assistant","error");}
 finally{busy=false;$("send").disabled=false;scrollToLatest();$("message").focus();}
}
$("chat-form").addEventListener("submit",e=>{e.preventDefault();ask($("message").value,speechInput?"voice":"text");});
$("message").addEventListener("input",()=>{speechInput=false;});
$("message").addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();$("chat-form").requestSubmit();}});
document.querySelectorAll("[data-question]").forEach(b=>b.onclick=()=>ask(b.dataset.question));
function openTicket(summary=""){
 if(!employee||voiceBusy||recorder)return;
 $("ticket-summary").value=summary.slice(0,500);$("ticket-error").textContent="";
 $("ticket-category").value=/leave|\bhr\b|benefit/i.test(summary)?"HR":"IT";
 $("ticket-dialog").showModal();
}
$("open-ticket").onclick=()=>openTicket();$("close-ticket").onclick=()=>$("ticket-dialog").close();
$("ticket-form").addEventListener("submit",async e=>{
 e.preventDefault();const button=$("ticket-form").querySelector(".primary");button.disabled=true;
 try{
  const result=await endpoint("/api/tickets",{category:$("ticket-category").value,summary:$("ticket-summary").value});
  $("ticket-dialog").close();addMessage("Your "+result.category+" support ticket was created. ID: "+result.ticket_id+" · Status: "+result.status,"assistant","answered");
 }catch(error){$("ticket-error").textContent=error.message;}
 finally{button.disabled=false;}
});
function readAnswer(text){
 if(!("speechSynthesis" in window)){ $("voice-status").textContent="Text-to-speech is unavailable in this browser.";return; }
 window.speechSynthesis.cancel();const utterance=new SpeechSynthesisUtterance(text.replace(/\[(?:HR|IT)-\d+\]/g,""));utterance.lang="en-IN";utterance.rate=.95;
 utterance.onerror=()=>{$("voice-status").textContent="Playback is unavailable. The answer remains visible.";};
 window.speechSynthesis.speak(utterance);
}
const SpeechRecognition=window.SpeechRecognition||window.webkitSpeechRecognition;
const canRecord=Boolean(window.MediaRecorder&&navigator.mediaDevices?.getUserMedia);
function transcriptReady(transcript){
 $("message").value=transcript;speechInput=true;
 $("voice-status").textContent="Transcript ready — review or press Send for a spoken answer.";
 $("message").focus();
}
function releaseMic(){
 clearTimeout(recordingTimer);recordingTimer=null;
 if(mediaStream)mediaStream.getTracks().forEach(track=>track.stop());
 mediaStream=null;$("mic").classList.remove("active");
}
async function recordCloud(){
 if(recorder&&recorder.state!=="inactive"){recorder.stop();return;}
 if(voiceBusy||busy||!employee||!canRecord)return;
 voiceBusy=true;$("send").disabled=true;$("mic").disabled=true;
 try{
  mediaStream=await navigator.mediaDevices.getUserMedia({audio:true});
  const preferred=["audio/webm;codecs=opus","audio/mp4","audio/ogg;codecs=opus"].find(t=>MediaRecorder.isTypeSupported(t));
  recorder=preferred?new MediaRecorder(mediaStream,{mimeType:preferred}):new MediaRecorder(mediaStream);
  const parts=[];let failed=false;const activeRecorder=recorder;
  recorder.ondataavailable=e=>{if(e.data.size)parts.push(e.data);};
  recorder.onerror=()=>{
   failed=true;clearTimeout(recordingTimer);recordingTimer=null;releaseMic();recorder=null;
   $("voice-status").textContent="Recording failed. Please try again or type your question.";
   voiceBusy=false;$("send").disabled=false;$("mic").disabled=false;
  };
  recorder.onstop=async()=>{
   if(failed)return;
   const contentType=activeRecorder.mimeType||preferred||"audio/webm";
   releaseMic();recorder=null;
   const blob=new Blob(parts,{type:contentType});
   if(!blob.size){$("voice-status").textContent="No audio captured. Please try again.";voiceBusy=false;$("send").disabled=false;$("mic").disabled=false;return;}
   $("mic").disabled=true;$("voice-status").textContent="Transcribing via OpenAI…";
   try{
    const response=await fetch("/api/voice/transcribe",{method:"POST",credentials:"same-origin",headers:{"Content-Type":contentType},body:blob});
    const data=await response.json();
    if(!response.ok)throw Error(typeof data.detail==="string"?data.detail:"Transcription failed");
    transcriptReady(data.transcript);
   }catch(err){$("voice-status").textContent=err.message+" You can still type your question.";}
   finally{voiceBusy=false;$("send").disabled=false;$("mic").disabled=false;}
  };
  recorder.start();$("mic").disabled=false;$("mic").classList.add("active");
  $("voice-status").textContent="Recording — click microphone to stop (max 20 seconds).";
  recordingTimer=setTimeout(()=>{if(recorder&&recorder.state==="recording")recorder.stop();},20000);
 }catch{
  releaseMic();recorder=null;voiceBusy=false;$("send").disabled=false;$("mic").disabled=false;
  $("voice-status").textContent="Microphone unavailable. Allow microphone access on HTTPS or type your question.";
 }
}
if(SpeechRecognition){
 recognition=new SpeechRecognition();recognition.lang="en-IN";recognition.interimResults=false;recognition.continuous=false;
 recognition.onstart=()=>{$("mic").classList.add("active");$("voice-status").textContent="Listening…";};
 recognition.onresult=e=>transcriptReady(e.results[0][0].transcript);
 recognition.onerror=e=>{$("voice-status").textContent="Microphone unavailable ("+e.error+"). You can still type.";};
 recognition.onend=()=>{$("mic").classList.remove("active");};
}
$("mic").onclick=()=>{
 if(!employee||busy)return;
 if(aiMode==="openai"&&canRecord){recordCloud();return;}
 if(recognition){try{if($("mic").classList.contains("active"))recognition.stop();else recognition.start();}catch{$("voice-status").textContent="Unable to start microphone.";}}
};
if(!("speechSynthesis" in window))$("speak").disabled=true;
endpoint("/api/health").then(data=>{
 aiMode=data.mode;
 $("mode-label").textContent=aiMode==="openai"?"OpenAI · live AI":"Offline test mode";
 const available=(aiMode==="openai"&&canRecord)||Boolean(recognition);
 $("mic").disabled=!available;
 $("voice-status").textContent=aiMode==="openai"&&canRecord?"Voice recording is sent to OpenAI for transcription. Use synthetic demo information only.":"Browser voice recognition; availability and processing depend on your browser.";
 if(!available)$("voice-status").textContent="Voice input is unavailable in this browser. You can still type.";
}).catch(()=>{$("mode-label").textContent="Service unavailable";$("mic").disabled=true;});
signIn();

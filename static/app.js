let mode='fast', llmProvider='lfm3-llamacpp', interviewId=null, current=null, recorder=null, chunks=[], mediaStream=null, selected=null, topics=[], timerHandle=null, secondsLeft=90, muted=false, revealHandle=null, selectedModel=null;
const $=id=>document.getElementById(id);
async function api(url,options={}){const response=await fetch(url,{headers:{'Content-Type':'application/json',...(options.headers||{})},...options});if(!response.ok)throw new Error(await response.text());return response.json()}function esc(s){return String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}
async function init(){const config=await api('/api/config');const updateSkillNote=()=>{const n=$('skill-note');if(!n||!config.skills)return;const s=config.skills.skills||{};n.textContent=topics.map(t=>s[t]?(s[t].round+': '+s[t].focus_areas.slice(0,3).join(' · ')):'').filter(Boolean).join('  |  ')};const box=$('topics');Object.entries(config.topics).forEach(([key,label],i)=>{const b=document.createElement('button');b.className=`topic ${i===0?'selected':''}`;b.textContent=label;b.dataset.key=key;b.onclick=()=>{b.classList.toggle('selected');topics=[...box.querySelectorAll('.selected')].map(x=>x.dataset.key);updateSkillNote()};box.appendChild(b)});topics=[Object.keys(config.topics)[0]];updateSkillNote();document.querySelectorAll('.profile').forEach(b=>b.onclick=()=>{document.querySelectorAll('.profile').forEach(x=>x.classList.remove('active'));b.classList.add('active');mode=b.dataset.mode});const llmBox=$('llm-providers');const llmNote=$('llm-note');const providers=(config.llm&&config.llm.providers)||[];llmProvider=config.default_llm_provider||'lfm3-llamacpp';providers.forEach(p=>{const b=document.createElement('button');b.className=`profile ${p.id===llmProvider?'active':''}`;b.innerHTML=`<b>${p.label}</b><small>${p.available?'Configured':'Not configured'}</small>`;b.onclick=()=>{llmProvider=p.id;llmBox.querySelectorAll('.profile').forEach(x=>x.classList.remove('active'));b.classList.add('active');llmNote.textContent=p.detail};llmBox.appendChild(b);if(p.id===llmProvider)llmNote.textContent=p.detail})}
async function start(){if(!topics.length)return alert('Select at least one topic.');const data=await api('/api/interviews',{method:'POST',body:JSON.stringify({mode,topics,duration_minutes:Number($('duration').value),llm_provider:llmProvider})});interviewId=data.id;$('setup').classList.add('hidden');$('interview').classList.remove('hidden');await loadNext()}
function hasMath(text){return /\\[a-zA-Z]+|[$∑√≤≥≠≈∫∂∞]|[A-Za-z]\s*=\s*[A-Za-z0-9(]|\bO\s*\([^)]*\)/.test(text)}
function revealQuestion(text){clearInterval(revealHandle);const target=$('question');target.textContent='';if(hasMath(text)){$('tts-note').textContent='Math detected — text-only';$('read-question').disabled=true;$('read-question').textContent='Text-only question';target.textContent=text;return}$('tts-note').textContent='';$('read-question').disabled=muted;let i=0;revealHandle=setInterval(()=>{target.textContent=text.slice(0,i++);if(i>text.length)clearInterval(revealHandle)},Math.max(18,Math.min(55,1200/Math.max(text.length,1))));}
function resetTimer(){clearInterval(timerHandle);secondsLeft=90;renderTimer();timerHandle=setInterval(()=>{secondsLeft=Math.max(0,secondsLeft-1);renderTimer();if(secondsLeft===0){clearInterval(timerHandle);$('timer').classList.add('danger-text')}},1000)}
function renderTimer(){$('timer').textContent=`${String(Math.floor(secondsLeft/60)).padStart(2,'0')}:${String(secondsLeft%60).padStart(2,'0')}`}
async function loadNext(){current=await api(`/api/interviews/${interviewId}/next`,{method:'POST'});selected=null;$('progress').textContent=`QUESTION ${current.difficulty}`;$('difficulty').textContent=`DIFFICULTY ${current.difficulty}`;$('answer').value='';if($('code-answer'))$('code-answer').value=current.problem?current.problem.starter_code:'';$('hint-box').classList.add('hidden');$('timer').classList.remove('danger-text');if(current.question_type==='coding'&&current.problem){$('question').textContent=current.problem.title;resetTimer();renderCoding(current.problem)}else{$('coding-box').classList.add('hidden');$('answer').classList.remove('hidden');revealQuestion(current.prompt);resetTimer()}const box=$('options');box.innerHTML='';(current.options||[]).forEach(option=>{const b=document.createElement('button');b.className='option';b.textContent=option;b.onclick=()=>{document.querySelectorAll('.option').forEach(x=>x.classList.remove('selected'));b.classList.add('selected');selected=option};box.appendChild(b)});if(!muted&&!hasMath(current.prompt)&&current.question_type!=='coding')speak(current.prompt)}
async function submit(){const result=await api(`/api/interviews/${interviewId}/answer`,{method:'POST',body:JSON.stringify({text:$('answer').value,selected_value:selected,code:current&&current.question_type==='coding'?$('code-answer').value:undefined})});$('transcript').textContent=[result.feedback||result.summary||'Answer saved locally.',result.weaknesses&&result.weaknesses[0]?'Improve: '+result.weaknesses[0]:'',result.improvement_plan&&result.improvement_plan[0]?'Drill: '+result.improvement_plan[0]:''].filter(Boolean).join('\n');await loadNext()}
async function hint(){const result=await api(`/api/interviews/${interviewId}/hint`,{method:'POST'});$('hint-box').textContent=result.hint;$('hint-box').classList.remove('hidden')}
async function skip(){await api(`/api/interviews/${interviewId}/skip`,{method:'POST'});await loadNext()}
async function finish(){clearInterval(timerHandle);const report=await api(`/api/interviews/${interviewId}/finish`,{method:'POST'});$('interview').classList.add('hidden');$('report').classList.remove('hidden');$('report-content').innerHTML=`<div><h3>Overall score</h3><strong>${report.overall_score}/5</strong></div>${report.dimension_scores&&Object.keys(report.dimension_scores).length?`<div><h3>Dimension scores</h3>${Object.entries(report.dimension_scores).map(([k,v])=>`<div>${k}: <strong>${v}/5</strong></div>`).join('')}</div>`:''}<div><h3>Weaknesses</h3><ul>${report.weaknesses.map(x=>`<li>${x}</li>`).join('')}</ul></div><div><h3>Improvement plan</h3><ul>${report.improvement_plan.map(x=>`<li>${x}</li>`).join('')}</ul></div>`}
async function toggleMute(){muted=!muted;$('mute-tts').textContent=muted?'Unmute TTS':'Mute TTS';$('read-question').disabled=muted||hasMath(current?.prompt||'');if(muted)window.speechSynthesis?.cancel()}
async function speak(text){if(muted||hasMath(text))return;const result=await api('/api/speech/synthesize',{method:'POST',body:JSON.stringify({text,mode})});if(result.available)new Audio(result.url).play().catch(()=>{})}
async function readQuestion(){if(current&&!hasMath(current.prompt)&&!muted){revealQuestion(current.prompt);await speak(current.prompt)}}
async function toggleRecording(){if(recorder&&recorder.state==='recording'){recorder.stop();return}mediaStream=await navigator.mediaDevices.getUserMedia({audio:true});recorder=new MediaRecorder(mediaStream);chunks=[];recorder.ondataavailable=e=>chunks.push(e.data);recorder.onstop=async()=>{const blob=new Blob(chunks,{type:'audio/webm'});const form=new FormData();form.append('file',blob,'answer.webm');const response=await fetch(`/api/interviews/${interviewId}/audio`,{method:'POST',body:form});const result=await response.json();$('transcript').textContent=result.transcript;$('answer').value=result.transcript;$('record').textContent='● Record answer';$('record').classList.remove('recording');mediaStream.getTracks().forEach(t=>t.stop())};recorder.start();$('record').textContent='■ Stop recording';$('record').classList.add('recording')}
async function toggleCamera(){if(mediaStream?.getVideoTracks().length){mediaStream.getVideoTracks().forEach(t=>t.stop());$('camera').srcObject=null;$('camera-toggle').textContent='Enable camera';return}mediaStream=await navigator.mediaDevices.getUserMedia({video:true});$('camera').srcObject=mediaStream;$('camera-placeholder').classList.add('hidden');$('camera-toggle').textContent='Disable camera'}
async function quitServer(){if(!confirm('Stop the local AI interviewer server?'))return;await api('/api/server/shutdown',{method:'POST'});document.body.innerHTML='<main class="shell"><section class="card"><h2>Server stopped</h2><p class="muted">You can close this tab. Restart with <code>uvicorn app.main:app --reload</code>.</p></section></main>'}
$('start').onclick=start;$('submit').onclick=submit;$('hint').onclick=hint;$('skip').onclick=skip;$('finish').onclick=finish;$('record').onclick=toggleRecording;$('camera-toggle').onclick=toggleCamera;$('read-question').onclick=readQuestion;$('mute-tts').onclick=toggleMute;$('quit-server').onclick=quitServer;let practiceList=[],practiceProblem=null,diffFilter='All';
function badgeClass(d){return 'badge badge-'+String(d).toLowerCase()}
function renderDescription(el,p){el.innerHTML=`<p>${esc(p.description)}</p>`+(p.examples||[]).map((ex,i)=>`<p><b>Example ${i+1}:</b></p><pre>Input: ${esc(ex.input)}\nOutput: ${esc(ex.output)}${ex.explanation?'\nExplanation: '+esc(ex.explanation):''}</pre>`).join('')+`<p><b>Constraints:</b></p><ul>${(p.constraints||[]).map(c=>`<li>${esc(c)}</li>`).join('')}</ul>`}
function renderCoding(p){const box=$('coding-box');box.classList.remove('hidden');$('answer').classList.add('hidden');$('code-answer').value=p.starter_code||'';renderDescription($('coding-info'),p)}
async function loadProblems(){const params=new URLSearchParams();if(diffFilter!=='All')params.set('difficulty',diffFilter);const q=$('problem-search').value.trim();if(q)params.set('q',q);const data=await api('/api/problems'+(params.toString()?('?'+params.toString()):''));practiceList=data.problems;$('practice-count').textContent=data.count+' of '+data.total+' problems indexed';const box=$('problem-list');box.innerHTML='';practiceList.forEach(p=>{const b=document.createElement('button');b.className='problem-row';b.innerHTML=`<b>${esc(p.title)}</b> <span class="${badgeClass(p.difficulty)}">${esc(p.difficulty)}</span><br><small>${esc((p.tags||[]).join(' · '))}</small>`;b.onclick=()=>openProblem(p.id);box.appendChild(b)});if(!practiceList.length)box.innerHTML='<p class="muted">No problems match.</p>'}
function showTab(tab){$('pd-description').classList.toggle('hidden',tab!=='desc');$('pd-solution').classList.toggle('hidden',tab!=='sol')}
async function openProblem(id){practiceProblem=await api('/api/problems/'+id);const p=practiceProblem;$('problem-detail').classList.remove('hidden');$('pd-title').textContent=p.title;const b=$('pd-difficulty');b.textContent=p.difficulty;b.className=badgeClass(p.difficulty);$('pd-tags').textContent=(p.tags||[]).join(' · ');renderDescription($('pd-description'),p);const sol=p.solution||{};$('pd-solution').innerHTML=`<p><b>Approach:</b></p><ol>${(sol.approach||[]).map(a=>`<li>${esc(a)}</li>`).join('')}</ol><p><b>Complexity:</b> ${esc(sol.complexity||'')}</p><pre>${esc(sol.code||'')}</pre>`;$('code-editor').value=p.starter_code||'';$('code-status').textContent='';$('test-results').innerHTML='';showTab('desc')}
function renderResults(r){const st=$('code-status');if(r.compile_error){st.textContent='Error: '+r.compile_error;st.className='fail'}else{st.textContent=(r.all_passed?'Accepted':'Wrong answer')+` — ${r.passed_count}/${r.total} tests passed`;st.className=r.all_passed?'pass':'fail'};$('test-results').innerHTML=(r.results||[]).map(row=>`<div class="test-row"><span class="${row.passed?'pass':'fail'}">${row.passed?'Pass':'Fail'}</span> Test ${row.index+1}${row.visible?'':' (hidden)'}<br>Input: ${esc(JSON.stringify(row.args))}${row.visible?'<br>Expected: '+esc(JSON.stringify(row.expected))+'<br>Got: '+esc(JSON.stringify(row.got)):''}${row.error?'<br>'+esc(row.error):''}</div>`).join('')+((r.results&&r.results.length)?'':'<p class="muted">No test results.</p>')}
async function runPractice(submit){if(!practiceProblem)return;const btns=[$('run-code'),$('submit-code')];btns.forEach(b=>b.disabled=true);$('code-status').textContent=submit?'Submitting...':'Running...';$('code-status').className='muted';try{const r=await api(`/api/problems/${practiceProblem.id}/${submit?'submit':'run'}`,{method:'POST',body:JSON.stringify({code:$('code-editor').value})});renderResults(r)}catch(e){$('code-status').textContent='Error: '+e.message;$('code-status').className='fail'}finally{btns.forEach(b=>b.disabled=false)}}
$('open-practice').onclick=()=>{$('setup').classList.add('hidden');$('practice').classList.remove('hidden');loadProblems().catch(console.error)};
$('practice-back').onclick=()=>{$('practice').classList.add('hidden');$('setup').classList.remove('hidden')};
$('problem-search').addEventListener('input',()=>loadProblems().catch(console.error));
['All','Easy','Medium','Hard'].forEach(d=>{const b=document.createElement('button');b.className='topic'+(d==='All'?' selected':'');b.textContent=d;b.onclick=()=>{diffFilter=d;document.querySelectorAll('#difficulty-filters .topic').forEach(x=>x.classList.toggle('selected',x===b));loadProblems().catch(console.error)};$('difficulty-filters').appendChild(b)});
$('pd-tab-desc').onclick=()=>showTab('desc');$('pd-tab-sol').onclick=()=>showTab('sol');
$('run-code').onclick=()=>runPractice(false);$('submit-code').onclick=()=>runPractice(true);
$('editor-mode').onchange=e=>{const textpad=e.target.value==='textpad';$('run-code').disabled=textpad;$('submit-code').disabled=textpad;$('code-status').textContent=textpad?'Textpad mode: notes and pseudocode only. The compiler is off.':'Compiler mode: Run checks visible tests. Submit checks all tests.';$('code-status').className='muted'};
// --- llama.cpp model picker + activation (setup screen) ---
function errText(e){try{const d=JSON.parse(e.message).detail;return d||e.message}catch(_){return e.message}}
function baseName(p){return p?String(p).split('/').pop():''}
function renderLlamaStatus(s){
  const el=$('llama-status'); if(!el) return;
  el.classList.remove('model-error');
  if(!s){el.textContent='Checking llama-server…';return}
  if(!s.binary_found){el.textContent='llama-server not found — run scripts/build_llama_cpp.sh';el.classList.add('model-error');return}
  if(s.healthy&&s.active_model){
    el.textContent='Active: '+baseName(s.active_model)+' · ready';
    if(s.selected_model&&s.served_model&&baseName(s.selected_model)!==baseName(s.served_model)){
      el.textContent+=' (server still serves '+baseName(s.served_model)+' — press Load again or stop the external server)';
      el.classList.add('model-error');
    }
    return;
  }
  if(s.healthy){el.textContent='llama-server ready on another model';return}
  el.textContent=s.selected_model?('Selected '+baseName(s.selected_model)+' — press Load selected model to start it'):'llama-server not running — pick a model and press Load selected model';
}
async function refreshModels(keepSelection=true){
  const data=await api('/api/models');
  const sel=$('llama-model-select'); if(!sel) return data;
  const prev=keepSelection?(sel.value||selectedModel):null;
  const served=data.served_model||data.active_model||'';
  sel.innerHTML='';
  (data.models||[]).forEach(m=>{
    const o=document.createElement('option');
    o.value=m.selector;
    const size=m.size_bytes?(' · '+(m.size_bytes/1e9).toFixed(1)+' GB'):'';
    const tag=m.path===served||m.path===data.selected_model?' ● active':'';
    o.textContent=m.label+size+tag+(m.exists?'':' — missing');
    o.disabled=!m.exists;
    sel.appendChild(o);
  });
  const wanted=prev&&[...sel.options].some(o=>o.value===prev)?prev:(data.selected_model||mode);
  if([...sel.options].some(o=>o.value===wanted&&!o.disabled)) sel.value=wanted;
  selectedModel=sel.value||null;
  renderLlamaStatus(data);
  return data;
}
function syncModelBox(){$('model-box')?.classList.toggle('hidden',llmProvider!=='lfm3-llamacpp')}
async function activateSelectedModel(){
  const sel=$('llama-model-select'); const btn=$('activate-model'); const statusEl=$('llama-status');
  selectedModel=sel?sel.value:selectedModel;
  if(!selectedModel) throw new Error('No model selected.');
  if(btn) btn.disabled=true;
  if(statusEl) statusEl.textContent='Loading '+baseName(selectedModel)+' into llama-server…';
  try{
    const result=await api('/api/models/activate',{method:'POST',body:JSON.stringify({model:selectedModel})});
    renderLlamaStatus(result);
    await refreshModels().catch(()=>{});
    return result;
  }catch(e){
    if(statusEl){statusEl.textContent=errText(e);statusEl.classList.add('model-error')}
    throw e;
  }finally{ if(btn) btn.disabled=false; }
}
$('activate-model').onclick=()=>activateSelectedModel().catch(()=>{});
$('llama-model-select').onchange=e=>{selectedModel=e.target.value};
document.querySelectorAll('.profile[data-mode]').forEach(b=>b.addEventListener('click',()=>{ if(llmProvider==='lfm3-llamacpp'){const sel=$('llama-model-select'); if(sel&&[...sel.options].some(o=>o.value===b.dataset.mode)){sel.value=b.dataset.mode;selectedModel=b.dataset.mode}} }));
$('llm-providers').addEventListener('click',()=>setTimeout(syncModelBox,0));
{ const startBtn=$('start'); const origStart=startBtn.onclick;
  startBtn.onclick=async()=>{ if(llmProvider==='lfm3-llamacpp'&&selectedModel){ try{await activateSelectedModel()}catch(_){} } await origStart(); }; }
syncModelBox();
refreshModels().catch(()=>{});
setTimeout(syncModelBox,800);
init().catch(console.error);

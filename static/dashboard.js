// Manager side: view everything and respond to requests. Nothing here edits or deletes.
let town='';
async function respond(id,status,reply){
  const r=await fetch('/api/requests/'+id+'/respond',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({status,reply})});
  if(!r.ok) throw Error((await r.json()).detail||'Not saved');
}
const REASONS=['Stock not available right now','Credit limit exceeded','Outside the current scheme','Not enough sales history','Other'];
const askCard=x=>`<div class="card"><span class="tag Pending">${h(x.town)}</span><b>${h(x.kind)}: ${h(x.outlet_name)}</b><small>${h(x.note||'No details')}</small><br><small>${h(when(x.at))}</small><br><button class="primary" data-v="${x.id}">Review</button></div>`;
async function popup(){
  const r=(await api('/api/requests')).filter(x=>x.status=='Pending');
  if(!r.length) return;
  const d=document.createElement('div');d.className='modal';
  d.innerHTML=`<div class="sheet"><h2>${r.length} new request${r.length>1?'s':''} from BDMs</h2><small>Review each one to see the outlet details before you decide.</small>${r.map(askCard).join('')}<button id="later">Decide later</button></div>`;
  document.body.append(d);$('later').onclick=()=>d.remove();
  d.querySelectorAll('[data-v]').forEach(b=>b.onclick=()=>{d.remove();review(+b.dataset.v)});
}
async function review(id){
  const x=(await api('/api/requests')).find(r=>r.id==id);
  const [{outlet:o,billing,last},br]=await Promise.all([api('/api/outlet/'+x.outlet_code),api('/api/brief/'+x.outlet_code)]);
  let dec='Approved';
  $('m').innerHTML=`<button id="back" style="width:auto">Back to dashboard</button>
  <h2>${h(x.kind)} request: ${h(x.outlet_name)}</h2>
  <div class="card"><span class="tag Pending">${h(x.town)}</span><b>${h(x.note||'No details given')}</b><small>${h(x.outlet_code)}, ${h(o.type)}, owner ${h(o.owner_name||'not recorded')}</small></div>
  <h3>Check before deciding</h3><div class="card"><ul>${br.points.map(p=>'<li>'+h(p)+'</li>').join('')}</ul>
  ${last[0]?'<small>Last visit: '+h(last[0].action)+', problem '+h(last[0].problem||'not recorded')+'</small>':''}
  <div class="scroll"><table><tr><th>Month</th><th>Units billed</th><th>Value</th></tr>${billing.map(b=>`<tr><td>${h(b.month)}</td><td>${b.units}</td><td>${rs(b.value)}</td></tr>`).join('')||'<tr><td colspan="3">No billing in six months</td></tr>'}</table></div>
  <small>Stock levels are not in the data provided, so units billed are shown as a guide.</small></div>
  <h3>Your decision</h3><div class="card"><div class="tiles" style="grid-template-columns:repeat(3,1fr)"><button data-d="Approved">Approve</button><button data-d="Declined">Decline</button><button data-d="Replied">Reply</button></div>
  <div id="f"></div><button class="primary" id="ok">Send decision</button><p class="err" id="er" role="alert"></p></div>`;
  scrollTo(0,0);
  const fields=()=>{
    document.querySelectorAll('[data-d]').forEach(b=>b.className=b.dataset.d==dec?'on':'');
    $('f').innerHTML=dec=='Approved'?'<label>Comment (optional)<input id="t"></label>'
     :dec=='Declined'?`<label>Reason for declining<select id="rs"><option value="">Choose a reason</option>${REASONS.map(r=>'<option>'+r+'</option>').join('')}</select></label><label>Details (needed for Other)<input id="t"></label>`
     :'<label>Your reply to the BDM<textarea id="t"></textarea></label>';
  };
  fields();
  document.querySelectorAll('[data-d]').forEach(b=>b.onclick=()=>{dec=b.dataset.d;fields()});
  $('back').onclick=dash;
  $('ok').onclick=async()=>{
    const t=$('t').value.trim();let msg=t;
    if(dec=='Declined'){
      const why=$('rs').value;
      if(!why) return $('er').textContent='Choose a reason for declining.';
      if(why=='Other'&&t.length<3) return $('er').textContent='Please explain the reason.';
      msg=why=='Other'?t:(t?why+': '+t:why);
    }
    if(dec=='Replied'&&t.length<3) return $('er').textContent='Write your reply to the BDM.';
    try{await respond(id,dec,msg);dash()}catch(e){$('er').textContent=e.message}
  };
}
async function dash(){
  const [d,pr,rq]=await Promise.all([api('/api/dashboard?town='+encodeURIComponent(town)),api('/api/problems'),api('/api/requests')]);
  d.towns.forEach(t=>t.gap=Math.max(t.usual-t.july,0));
  const pick=d.towns.filter(t=>!town||t.town==town),sum=k=>pick.reduce((a,t)=>a+t[k],0);
  
  const max=Math.max(1,...d.towns.map(t=>t.gap)),top=Math.max(1,...d.months.map(m=>m.value)),pmax=Math.max(1,...pr.map(p=>p.n));
  const pending=rq.filter(x=>x.status=='Pending');
  $('m').innerHTML=`<h2>${h(town||'All territories')}</h2>`
  +stats([['July billing',rs(sum('july'))],['Visits recorded',sum('visits')],['Requests waiting',pending.length]])
  +(pending.length?`<h3>Needs your response</h3><div class="grid">${pending.map(askCard).join('')}</div>`:'')
  +`<h3>Billing lost against usual, by town</h3><div class="card"><small>Tap a town to filter. Tap again for all.</small>
  ${d.towns.map(t=>`<button data-t="${h(t.town)}" style="display:flex;gap:.5rem;align-items:center;border:0;padding:.25rem;${t.town==town?'background:#e8eaff':''}"><span style="width:7rem;text-align:left">${h(t.town)}</span><span style="flex:1"><span style="display:block;height:.8rem;border-radius:4px;background:linear-gradient(90deg,#4338ca,#0f766e);width:${t.gap/max*100}%"></span></span><span style="width:5rem;text-align:right">${rs(t.gap)}</span></button>`).join('')}</div>
  <h3>Billing trend</h3><div class="card bars">${d.months.map(m=>`<div>${rs(m.value)}<i style="height:${m.value/top*6}rem"></i>${h(m.month.slice(5))}</div>`).join('')}</div>
  <h3>Top problems reported</h3><div class="card">${pr.map(p=>`<div style="display:flex;gap:.5rem;align-items:center"><span style="width:11rem">${h(p.problem)}</span><span style="flex:1"><span style="display:block;height:.8rem;border-radius:4px;background:var(--gold);width:${p.n/pmax*100}%"></span></span>${p.n}</div>`).join('')||'No visits with a problem recorded yet.'}</div>
  <h3>Requests</h3><div class="grid">${rq.filter(x=>x.status!='Pending').map(reqLine).join('')||'No answered requests yet.'}</div>
  <h3>Recorded visits <a href="/api/export">Download CSV</a></h3><div class="grid">${d.visits.map(v=>`<div class="card"><b>${h(v.outlet_name)}</b><small>${h(v.town)}, ${h(when(v.at))}, ${v.confirmed?'confirmed':'not confirmed'}</small><br>Problem: ${h(v.problem||'not recorded')}<br>Action: ${h(v.action)}<br>Collected ${rs(v.collected)}, next order ${v.next_order}${v.note?'<br><small>Note: '+h(v.note)+'</small>':''}</div>`).join('')||'No visits yet. Sign in as a BDM and save one.'}</div>`;
  document.querySelectorAll('[data-t]').forEach(b=>b.onclick=()=>{town=town==b.dataset.t?'':b.dataset.t;dash()});
  document.querySelectorAll('[data-v]').forEach(b=>b.onclick=()=>review(+b.dataset.v));
}

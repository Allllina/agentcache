const el = id => document.getElementById(id);
const cases = {
  protect_head: ['Long backfill', 'Request 3 needs 24 output tokens. If it starts early, it can hold cache space that request 2 needs.'],
  fits: ['Short backfill', 'Request 3 needs just eight output tokens. It can start early while request 2 still enters at step 8.'],
  over_budget: ['Over budget', 'Request 3 needs five prompt blocks. Quarter allows only four, even though the prompt fits.'],
  room: ['No pressure', 'All three prompts fit immediately. Timing differences here show how much results can vary with the same admission order.']
};
const names = {native:'Native', count4:'Count4', quarter:'Quarter'};
let scenario = 'protect_head', policy = 'count4';
function buttons(id, items, change) {
  for (const [key, label] of Object.entries(items)) {
    const button = document.createElement('button');
    button.textContent = label;
    button.value = key;
    button.onclick = () => { change(key); render(); };
    el(id).append(button);
  }
}
buttons('scenarios', Object.fromEntries(Object.entries(cases).map(([k,v])=>[k,v[0]])), k=>scenario=k);
buttons('policies', {count4:'Count4',quarter:'Quarter'}, k=>policy=k);
el('session').onchange = render;
const signed = n => (n>0?'+':'') + n.toFixed(2);
function render() {
  for (const b of document.querySelectorAll('button')) b.setAttribute('aria-pressed',String([scenario,policy].includes(b.value)));
  const data = evidence[el('session').value][scenario];
  const base=data.native, test=data[policy];
  const max=Math.max(...Object.values(data).flatMap(d=>d.ms));
  el('scenario').textContent=cases[scenario][1];
  let html='';
  for (const j of [0,1]) {
    const changes=test.pairs.map((p,i)=>p[j]-base.pairs[i][j]).sort((a,b)=>a-b);
    const delta=(changes[5]+changes[6])/2;
    html+='<div class="group"><div class="row"><b>Request '+(j+2)+'</b><span class="delta '+(delta>0?'slow':'')+'">'+signed(delta)+' ms paired</span></div>';
    for (const k of ['native',policy]) {
      const ms=data[k].ms[j];
      html+='<div class="row '+(k===policy?'active':'')+'"><span>'+names[k]+'</span><div class="track"><div class="bar" style="width:'+100*ms/max+'%"></div></div><span class="num">'+ms.toFixed(2)+' ms</span></div>';
    }
    html+='</div>';
  }
  const metrics = [['Throughput change',signed(test.change)+'%'],['Request 2 slower',test.pairs.filter((p,i)=>p[0]>base.pairs[i][0]).length+' / 12'],['Request 2 start step',base.starts[0]+' → '+test.starts[0]]];
  el('results').innerHTML=html+'<div class="metrics">'+metrics.map(([title,value])=>'<div class="metric">'+title+'<strong>'+value+'</strong></div>').join('')+'</div>';
  el('raw').innerHTML='<table><caption>Time to first token (ms)</caption><thead><tr><th>Pair</th>'+[2,3].map(j=>'<th>R'+j+' Native</th><th>R'+j+' '+names[policy]+'</th>').join('')+'</tr></thead><tbody>'+test.pairs.map((p,i)=>'<tr><td>'+(i+1)+'</td>'+[0,1].map(j=>'<td>'+base.pairs[i][j].toFixed(3)+'</td><td>'+p[j].toFixed(3)+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
}
render();

// Isometric schematic of the 16 usable KV blocks.
let svg='';
for(let i=0;i<4;i++) for(let j=0;j<4;j++){
  const x=217+(i-j)*46, y=23+(i+j)*24+(i===3?-15:0);
  const [top,left,right]=i===3?['#ff9758','#ec5f20','#ae3b0e']:j===0?['#edf3ff','#bdccfa','#839ce7']:['#517aff','#254bde','#122f97'];
  svg+='<g transform="translate('+x+' '+y+')" stroke="#152958" stroke-linejoin="round"><path fill="'+left+'" d="M-43 22 0 44V99L-43 77Z"/><path fill="'+right+'" d="M0 44 43 22V77L0 99Z"/><path fill="'+top+'" d="M0 0 43 22 0 44-43 22Z"/><path fill="none" opacity=".45" d="M-43 60 0 82 43 60 M-43 68 0 90 43 68"/></g>';
}
el('cache').innerHTML=svg;

'use strict';
const $ = id => document.getElementById(id);
const token = document.querySelector('meta[name="datapilot-token"]').content;
let activePlan = null;
let generation = 0;
async function api(path, data) {
  const response = await fetch(path, {method:'POST', headers:{'Content-Type':'application/json', 'X-DataPilot-Token':token}, body:JSON.stringify(data)});
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'Falha na solicitação');
  return body;
}
function reset() { generation++; activePlan = null; $('run').disabled = true; $('ai').disabled = true; $('ai-result').textContent = ''; $('sql').textContent = 'Nenhum plano criado.'; $('params').textContent = 'Filtros: —'; $('result').textContent = 'Crie e aprove um plano para visualizar os resultados.'; }
document.querySelectorAll('[data-question]').forEach(b => b.addEventListener('click', () => { $('question').value = b.dataset.question; reset(); $('message').textContent = ''; }));
$('question').addEventListener('input', reset);
$('plan').addEventListener('click', async () => {
  reset(); $('message').textContent = '';
  const requestGeneration = generation;
  try { const p = await api('/api/plan', {question:$('question').value}); if (requestGeneration !== generation) return; activePlan = p; $('sql').textContent = p.sql; $('params').textContent = 'Filtros: ' + JSON.stringify(p.params); $('run').disabled = false; }
  catch(e) { if (requestGeneration === generation) $('message').textContent = e.message; }
});
$('run').addEventListener('click', async () => {
  if (!activePlan) return;
  const requestGeneration = generation;
  $('run').disabled = true;
  $('ai').disabled = true;
  $('ai-result').textContent = '';
  try {
    const data = await api('/api/run', {id:activePlan.id, approved:true});
    if (requestGeneration !== generation) return;
    const root = $('result'); root.replaceChildren();
    const table = document.createElement('table');
    const head = table.insertRow(); ['Período', data.rows[0]?.channel ? 'Canal' : 'Segmento','Visitas','Conversões','Taxa'].forEach(x => { const th = document.createElement('th'); th.textContent = x; head.append(th); });
    data.rows.forEach(r => { const row = table.insertRow(); [r.period,r.segment ?? r.channel,r.visits,r.conversions,r.rate === null ? '—' : (r.rate*100).toFixed(1)+'%'].forEach(x => { row.insertCell().textContent = x; }); });
    root.append(table);
    if (data.comparison) {
      const c = data.comparison, pp = n => (n * 100).toFixed(2);
      const p = document.createElement('p'); p.className='finding';
      p.textContent = `Fato · universo filtrado · ${c.first} → ${c.last}: ${pp(c.rate_before)}% → ${pp(c.rate_after)}% (${pp(c.delta)} pontos percentuais).`;
      root.append(p);
      for (const g of c.groups) {
        const line = document.createElement('p');
        line.textContent = `Fato · ${g.name}: ${pp(g.rate_before)}% → ${pp(g.rate_after)}%; contribuição ${pp(g.contribution)} pp (taxa ${pp(g.rate_effect)} pp; composição ${pp(g.mix_effect)} pp).`;
        root.append(line);
      }
    }
    for (const hypothesis of data['hipóteses'] || []) {
      const p = document.createElement('p'); p.textContent = 'Hipótese · ' + hypothesis; root.append(p);
    }
    if (data.quality) {
      const p = document.createElement('p'); p.textContent = 'Qualidade · ' + JSON.stringify(data.quality) + ' · ' + (data.quality_scope || ''); root.append(p);
    }
    if (data.sql) { const p = document.createElement('p'); p.textContent = 'SQL executado · ' + data.sql + ' · parâmetros ' + JSON.stringify(data.params); root.append(p); }
    $('ai').disabled = false;
  } catch(e) { if (requestGeneration === generation) $('message').textContent = e.message; }
  finally { if (requestGeneration === generation) $('run').disabled = !activePlan; }
});
$('ai').addEventListener('click', async () => {
  if ($('ai').disabled || !activePlan) return;
  const requestGeneration = generation;
  $('ai').disabled = true;
  $('ai-result').textContent = 'Consultando IA…';
  try {
    const response = await api('/api/hypothesis', {question:$('question').value, approved:true, consent:true});
    if (requestGeneration === generation) $('ai-result').textContent = 'Hipótese de IA · não verificada · ' + response.hypothesis;
  } catch(e) {
    if (requestGeneration === generation) $('ai-result').textContent = e.message;
  } finally {
    if (requestGeneration === generation) $('ai').disabled = false;
  }
});

'use strict';
const fs = require('fs'), vm = require('vm'), assert = require('assert');
class Element {
 constructor() { this.listeners={}; this.dataset={}; this.value=''; this.textContent=''; this.disabled=false; this.content='token'; this.children=[]; }
 addEventListener(name, fn) { this.listeners[name]=fn; }
 replaceChildren() { this.children=[]; }
 append(child) { this.children.push(child); }
 insertRow() { const row=new Element(); this.append(row); return row; }
 insertCell() { const cell=new Element(); this.append(cell); return cell; }
}
const elements = Object.fromEntries(['question','run','plan','sql','params','message','result','ai','ai-result'].map(x => [x,new Element()]));
const document={getElementById:x=>elements[x],querySelector:()=>new Element(),querySelectorAll:()=>[],createElement:()=>new Element()};
const fetch=async path=>({ok:true,json:async()=>path.endsWith('plan') ? {id:'channel',sql:'SELECT',params:[]} : {rows:[{period:'2025-01',channel:'pago',visits:100,conversions:10,rate:0.1}],quality:{invalid_rows:0,zero_visits:0},'hipóteses':['Não demonstra causalidade.']}});
vm.runInNewContext(fs.readFileSync('app.js','utf8'),{document,fetch});
(async()=>{ await elements.plan.listeners.click(); await elements.run.listeners.click(); const texts=[]; function visit(e){ texts.push(String(e.textContent)); e.children.forEach(visit); } visit(elements.result); assert(texts.includes('pago'),'canal deve aparecer'); assert(texts.some(x=>x.includes('causalidade')),'hipótese deve aparecer'); console.log('UI canal: OK'); })().catch(e=>{console.error(e);process.exitCode=1});

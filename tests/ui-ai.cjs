'use strict';
const fs=require('fs'), vm=require('vm'), assert=require('assert');
class Element {
 constructor(){this.listeners={};this.dataset={};this.value='';this.textContent='';this.disabled=false;this.content='token';this.children=[];}
 addEventListener(n,f){this.listeners[n]=f;} replaceChildren(){this.children=[];} append(x){this.children.push(x);} insertRow(){let x=new Element();this.append(x);return x;} insertCell(){return this.insertRow();}
}
const elements=Object.fromEntries(['question','run','plan','sql','params','message','result','ai','ai-result'].map(k=>[k,new Element()]));
const document={getElementById:k=>elements[k],querySelector:()=>new Element(),querySelectorAll:()=>[],createElement:()=>new Element()};
const calls=[];
const fetch=async(path,opts)=>{calls.push([path,JSON.parse(opts.body)]); return {ok:true,json:async()=>path.endsWith('plan')?{id:'mobile:queda',sql:'SELECT',params:[]}:path.endsWith('run')?{rows:[],quality:{}}:{hypothesis:'<img src=x onerror=alert(1)>'}};};
vm.runInNewContext(fs.readFileSync('app.js','utf8'),{document,fetch});
(async()=>{
 elements.question.value='Compare mobile';
 await elements.plan.listeners.click();
 assert(!calls.some(x=>x[0].endsWith('hypothesis')));
 await elements.run.listeners.click();
 assert(!calls.some(x=>x[0].endsWith('hypothesis')));
 assert.strictEqual(elements.ai.disabled,false);
 await elements.ai.listeners.click();
 let call=calls.find(x=>x[0].endsWith('hypothesis'));
 assert.strictEqual(call[1].consent,true);assert.strictEqual(call[1].approved,true);
 assert(elements['ai-result'].textContent.includes('<img'));
 assert(elements['ai-result'].textContent.includes('não verificada'));
 elements.question.listeners.input(); assert(elements.ai.disabled);
 console.log('UI IA opcional: OK');
})().catch(e=>{console.error(e);process.exitCode=1});

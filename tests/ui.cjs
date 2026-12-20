'use strict';
const fs = require('fs'), vm = require('vm'), assert = require('assert');
class Element {
 constructor() { this.listeners = {}; this.dataset = {}; this.value = ''; this.textContent = ''; this.disabled = false; this.content = 'token'; }
 addEventListener(name, fn) { this.listeners[name] = fn; }
}
const elements = Object.fromEntries(['question','run','plan','sql','params','message','result','ai','ai-result'].map(x => [x, new Element()]));
const document = { getElementById: x => elements[x], querySelector: () => new Element(), querySelectorAll: () => [] };
let resolveFetch;
const fetch = () => new Promise(resolve => { resolveFetch = resolve; });
vm.runInNewContext(fs.readFileSync('app.js', 'utf8'), {document, fetch});
(async () => {
 elements.question.value = 'Compare mobile';
 const pending = elements.plan.listeners.click();
 elements.question.value = 'Compare desktop';
 elements.question.listeners.input();
 resolveFetch({ok:true, json:async()=>({id:'mobile', sql:'SELECT mobile', params:['mobile']})});
 await pending;
 assert.strictEqual(elements.run.disabled, true, 'stale plan must not become approvable');
 console.log('UI stale-plan test: OK');
})().catch(e => { console.error(e); process.exitCode = 1; });

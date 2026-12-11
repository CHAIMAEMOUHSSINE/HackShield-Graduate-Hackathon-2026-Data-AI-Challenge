// Local disposable headless Chrome (Node 22+): see JURY_DEMO.md for invocation.
import assert from "node:assert/strict";
import {writeFile} from "node:fs/promises";

let target;
for(let i=0;i<40&&!target;i++){
  try {
    const r=await fetch("http://127.0.0.1:9224/json/list");
    target=(await r.json()).find(t=>t.url.includes("127.0.0.1:8765"));
  } catch(e) {if(i===39) throw e;}
  if(!target)await new Promise(resolve=>setTimeout(resolve,100));
}
assert(target, "Launch a dedicated headless Chrome on port 9224 first");
const ws=new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve,reject)=>{ws.addEventListener("open",resolve,{once:true});ws.addEventListener("error",reject,{once:true});});
let id=0;
const waiting=new Map(), errors=[];
ws.addEventListener("message",event=>{
  const m=JSON.parse(event.data);
  if(m.method==="Runtime.exceptionThrown") errors.push(m.params.exceptionDetails.text);
  if(m.method==="Network.responseReceived" && m.params.response.status >= 400) errors.push(m.params.response.url);
  if(m.id && waiting.has(m.id)) {
    const {resolve,reject}=waiting.get(m.id);
    waiting.delete(m.id);m.error?reject(new Error(m.error.message)):resolve(m.result);
  }
});
function cmd(method,params={}) {
  return new Promise((resolve,reject)=>{const key=++id;waiting.set(key,{resolve,reject});ws.send(JSON.stringify({id:key,method,params}));});
}
async function js(expression) {
  const r=await cmd("Runtime.evaluate",{expression,awaitPromise:true,returnByValue:true});
  if(r.exceptionDetails)throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result.value;
}
async function waitFor(code) {
  return js(`new Promise((resolve,reject)=>{let i=0;const t=setInterval(()=>{if(${code}){clearInterval(t);resolve(true)}else if(++i>80){clearInterval(t);reject(new Error('condition timeout'))}},50);})`);
}
try {
  for(const d of ["Runtime","Network","Page"])await cmd(`${d}.enable`);
  await cmd("Page.navigate",{url:"http://127.0.0.1:8765"});
  await waitFor("document.querySelectorAll('#case option').length === 11 && document.querySelectorAll('#metricsLive .metric').length === 4");
  if(process.argv[2]) await writeFile(process.argv[2],Buffer.from((await cmd("Page.captureScreenshot",{format:"png"})).data,"base64"));
  assert.equal(await js("document.querySelectorAll('[data-nav=evaluation], #evaluation').length"),0);
  await js(`document.querySelector('nav button[data-nav=intake]').click();document.querySelector('#case').value='CLM-SYN-003';document.querySelector('#runCase').click();`);
  await waitFor("document.querySelector('#workTitle')?.textContent === 'CLM-SYN-003' && document.querySelector('#result')?.innerText.includes('Revue fraude')");
  assert((await js("document.querySelector('#result').innerText")).includes("70 / 100"));
  if(process.argv[3]) await writeFile(process.argv[3],Buffer.from((await cmd("Page.captureScreenshot",{format:"png"})).data,"base64"));
  await js(`Array.from(document.querySelectorAll('.tabs button')).find(x=>x.textContent==='Décision & audit').click();
            document.querySelector('#result textarea').value='Vérification synthétique par le navigateur.';
            Array.from(document.querySelectorAll('#result button')).find(x=>x.textContent==='Enregistrer la revue').click();`);
  await waitFor("document.querySelector('#result')?.innerText.includes('local_operator_unverified')");
  await js("document.querySelector('nav button[data-nav=dashboard]').click()");
  await waitFor("document.querySelector('#jobs')?.innerText.includes('CLM-SYN-003')");
  await js("const risk=document.querySelector('#filterRisk');risk.value='low';risk.dispatchEvent(new Event('change'));");
  await waitFor("document.querySelector('#jobs')?.innerText.includes('Aucun dossier')");
  assert.deepEqual(errors.filter(x=>!x.endsWith("/favicon.ico")),[]);
  console.log("Browser smoke passed: empty/live dashboard, case launch, status, risk, filter, and review.");
} finally {
  ws.close();
}

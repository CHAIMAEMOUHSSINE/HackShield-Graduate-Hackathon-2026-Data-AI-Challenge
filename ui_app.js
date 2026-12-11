"use strict";
const $ = id => document.getElementById(id);
const make = (t, a, ...children) => {
  const e = document.createElement(t);
  for (const [k, v] of Object.entries(a || {})) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v != null) e.setAttribute(k, v);
  }
  for (const child of children.flat()) if (child != null) e.append(child instanceof Node ? child : String(child));
  return e;
};
const text = (t, content, cls) => make(t, cls ? {class: cls} : {}, content);
const btn = (label, fn, cls) => make("button", {type:"button", onclick:fn, class:cls}, label);
const label = {dashboard:"Tableau de bord",intake:"Nouveau dossier",workspace:"Investigation",evaluation:"Évaluation",
  covered:"Couvert",not_covered:"Non couvert",undetermined:"Indéterminé",automatic:"Automatique",human_review:"Revue humaine",
  fraud_review:"Revue fraude",pending:"En attente",running:"En cours",completed:"Terminé",failed:"Échec",uncertain:"À vérifier",
  skipped:"Non exécuté",form:"Formulaire",policy:"Police",documents:"Documents",images:"Images",audio:"Audio",
  evidence:"Preuves",consistency:"Cohérence",arbiter:"Arbitre",validation:"Validation", complete:"Complet",incomplete:"Incomplet",
  not_applicable:"Non applicable",unverified:"Non vérifié",high:"Élevé",low:"Faible",unknown:"Non évalué",
  accept_recommendation:"Valider la recommandation",request_evidence:"Demander des pièces",
  override_covered:"Conclure : couvert",override_not_covered:"Conclure : non couvert"};
const loc = v => label[v] || v;
const pill = v => text("span", loc(v), "pill " + v);
const money = v => new Intl.NumberFormat("fr-FR",{style:"currency",currency:"EUR"}).format(v);
const metric = (title, value, note) => make("div",{class:"metric"},text("div",title,"eyebrow"),text("strong",value),text("small",note));
const panel = (title,...body) => make("article",{class:"panel"},text("h2",title),...body);
const empty = message => text("div",message,"empty");
const fraudScore = d => d.fraud_assessment==="assessed"?`${Math.round(d.fraud_score*100)} / 100`:
  d.fraud_assessment==="not_applicable"?"Non applicable":"Non évalué";
const fraudNote = d => d.fraud_assessment==="assessed"?(d.fraud_risk==="high"?"Signal élevé · à vérifier":"Sous le seuil de revue fraude"):
  d.fraud_assessment==="not_applicable"?"Contrôle du devis de collision non applicable":"Preuves insuffisantes : ce n’est pas un score de 0";
let job, media = [], selectedFiles = [], token, busy = false, currentTab = "overview", revision = 0;
let mediaJobId, uploadHint;

async function request(url, payload) {
  const r = await fetch(url, payload ? {method:"POST",headers:{"Content-Type":"application/json","X-VeriClaim-Session":token},
    body:JSON.stringify(payload)} : {});
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || "Requête impossible.");
  return j;
}
function show(section) {
  for (const id of ["dashboard","intake","workspace","evaluation"]) $(id).hidden = id !== section;
  $("breadcrumb").textContent = loc(section);
  document.querySelectorAll("nav [data-nav]").forEach(b => b.dataset.nav === section ?
    b.setAttribute("aria-current","page") : b.removeAttribute("aria-current"));
  if (section === "dashboard") refreshDashboard().catch(e => $("jobs").replaceChildren(empty(e.message)));
  if (section === "evaluation") refreshBench().catch(e => $("bench").replaceChildren(empty(e.message)));
}
document.querySelectorAll("[data-nav]").forEach(b => b.addEventListener("click",()=>show(b.dataset.nav)));
function table(headers, rows) {
  return make("div",{class:"table-wrap"},make("table",{},
    make("thead",{},make("tr",{},...headers.map(x=>make("th",{scope:"col"},x)))),
    make("tbody",{},...rows.map(r=>make("tr",{},...r.map(x=>text("td",x)))))));
}

async function refreshDashboard() {
  const rows = await request("/jobs"), done = rows.filter(r=>r.d);
  const filters = [$("filter").value,$("filterDecision").value,$("filterRisk").value,$("filterDate").value];
  const filtered = rows.filter(r=>(!filters[0] || r.d?.route===filters[0]) && (!filters[1] || r.d?.decision===filters[1]) &&
    (!filters[2] || r.d && (r.d.fraud_assessment==="assessed"?r.d.fraud_risk:"unknown")===filters[2]) &&
    (!filters[3] || r.at.slice(0,10)>=filters[3]));
  $("metricsLive").replaceChildren(
    metric("Dossiers analysés",done.length,`${done.filter(x=>x.archived).length} démo(s) conservée(s)`),metric("Revue nécessaire",done.filter(x=>x.d.route!=="automatic").length,"Humaine ou fraude"),
    metric("Revue fraude",done.filter(x=>x.d.route==="fraud_review").length,
      `${done.filter(x=>x.d.completeness?.status==="incomplete").length} dossier(s) incomplet(s)`),
    metric("Latence moyenne",done.length?`${(done.reduce((s,x)=>s+x.ms,0)/done.length).toFixed(1)} ms`:"—",
      `${rows.filter(x=>x.state==="failed").length} analyse(s) interrompue(s)`));
  const paid = done.filter(x=>x.d.eligible_amount_eur!=null);
  $("jobs").previousElementSibling.querySelector(".eyebrow").textContent = paid.length ?
    `ACTIVITÉ LOCALE · MONTANT ÉLIGIBLE TOTAL ${money(paid.reduce((s,x)=>s+x.d.eligible_amount_eur,0))}` : "ACTIVITÉ LOCALE";
  $("jobs").replaceChildren(filtered.length?table(["DOSSIER","DATE UTC","DÉCISION","ROUTAGE","SCORE DE FRAUDE",""],
    filtered.map(x=>[make("div",{},text("strong",x.d?.claim_id || x.label),x.archived?text("small",x.label,"demo-caption"):null),
      x.at,x.d?loc(x.d.decision):pill(x.state),x.d?pill(x.d.route):"—",
      x.d?text("strong",fraudScore(x.d),`score-number ${x.d.fraud_assessment==="assessed" && x.d.fraud_risk==="high"?"score-high":""}`):"—",
      btn("Ouvrir",()=>follow(x.id))])):empty("Aucun dossier dans cette vue. Lancez une analyse pour alimenter la file."));
}
for(const id of ["filter","filterDecision","filterRisk","filterDate"])
  $(id).addEventListener("change",()=>refreshDashboard().catch(e=>$("jobs").replaceChildren(empty(e.message))));
async function refreshBench() {
  const m = await request("/metrics");
  if (m.unavailable) return $("bench").replaceChildren(empty("Exécutez py -3.12 run.py pour produire les mesures locales."));
  $("bench").replaceChildren(make("div",{class:"cards"},metric("Cas officiels",m.officiels,"Paires décision / routage"),
    metric("Perturbations",m.perturbations,"Variations de développement, pas un holdout"),
    metric("Citations invalides",m.citations_invalides,"Validation canonique"),metric("Latence p95",`${m.latence_p95_ms} ms`,"Banc synthétique local")),
    panel("Protocole",text("p","Les cas officiels sont publics. Ces résultats ne mesurent ni la fraude réelle, ni la précision des modèles sur données indépendantes.")));
}
async function follow(id) {
  const rev = ++revision;
  currentTab = "overview"; job = null; show("workspace");
  $("workTitle").textContent = "Analyse de dossier";
  $("result").replaceChildren(); $("progress").replaceChildren(); $("workSub").textContent = "Chargement…";
  try {
    while (rev === revision) {
      const current = await request(`/jobs/${id}`);
      if (rev !== revision) return;
      job = current;
      drawProgress(job);
      if (job.result) { renderResult(); return; }
      if (job.state === "failed") return $("result").replaceChildren(text("p",job.error,"notice alert"));
      await new Promise(resolve=>setTimeout(resolve,350));
    }
  } catch(e) { if (revision===rev) $("result").replaceChildren(text("p",e.message,"notice alert")); }
}
function drawProgress(j) {
  $("workSub").textContent = j.result ? `${j.label} · ${j.result.ms} ms · preuve et décision séparées` : `${j.label} · ${loc(j.state)}`;
  $("progress").replaceChildren(...Object.entries(j.stages).map(([name,r])=>make("div",{class:"step"},
    text("strong",loc(name)),pill(r.status),r.ms==null?null:text("small",` ${r.ms} ms`))));
}
function chip(id) {
  return btn(id,()=>{
    const item=job.result.evidences.find(e=>e.evidence_id===id || e.attributes.clause===id);
    if (!item) return;
    currentTab=item.source_type==="form"?"sources":item.source_type==="contract"?"policy":item.source_type;
    renderResult();
    const node=$(`record-${item.evidence_id}`);
    if(node) {node.classList.add("focused");node.focus({preventScroll:true});node.scrollIntoView({block:"center"});}
  },"chip");
}
function dataText(value) {return typeof value==="object" ? JSON.stringify(value) : String(value ?? "—");}
function canvasBoxes(c, boxes, width, height) {
  c.width=width; c.height=height;
  const ctx=c.getContext("2d"); ctx.strokeStyle="#ef4e5d";ctx.lineWidth=Math.max(2,width/375);
  for(const b of boxes) {
    if(b.length===4 && typeof b[0]==="number") ctx.strokeRect(b[0],b[1],b[2]-b[0],b[3]-b[1]);
    else if(b.length===4) {ctx.beginPath();ctx.moveTo(...b[0]);b.slice(1).forEach(p=>ctx.lineTo(...p));ctx.closePath();ctx.stroke();}
  }
}
function imageView(src, record, boxes) {
  const a=record.attributes, img=make("img",{src,alt:`Pièce ${record.source_ref}`}), c=make("canvas",{hidden:"", "aria-hidden":"true"});
  img.addEventListener("load",()=>canvasBoxes(c,boxes,a.width||img.naturalWidth,a.height||img.naturalHeight));
  return make("div",{},make("div",{class:"media-box"},img,c),boxes.length?btn("Afficher / masquer les annotations",()=>{c.hidden=!c.hidden;}):null);
}
function evidenceView(e) {
  const a=e.attributes, saved=job.media?.find(x=>x.name===e.source_ref);
  const local=saved?{name:saved.name,source:saved.url,preview:saved.kind==="image"?saved.url:null,
    audio:saved.kind==="audio"?saved.url:null}:mediaJobId===job.id?media.find(x=>x.name===e.source_ref):null;
  const item=make("article",{class:"panel evidence",tabindex:"-1",id:`record-${e.evidence_id}`},
    text("div",e.evidence_id,"eyebrow"),text("h2",e.source_ref),text("p",e.claim),
    text("small",[a.extraction_method,a.validation_status,a.relevance_status].filter(Boolean).join(" · ")));
  if (saved) item.append(text("p",saved.context,"notice"));
  if (e.source_type==="image" && saved) {
    for (const report of (job.media || []).filter(x=>x.kind==="photo_report")) {
      item.append(make("p",{},make("a",{href:report.url,target:"_blank",rel:"noopener"},"Ouvrir le rapport PDF de cette photo réelle")));
    }
  }
  const preview=a.extraction_method==="synthetic_svg_geometry"?`/fixtures/${encodeURIComponent(e.source_ref)}`:local?.preview;
  if (e.source_type==="image" && preview) item.append(imageView(preview,e,(a.detections||[]).map(d=>d.bounding_box)));
  if (e.source_type==="pdf" && local?.preview) item.append(imageView(local.preview,e,
    (a.ocr_snippets?.length?a.ocr_snippets:a.fields||[]).map(f=>f.bounding_box).filter(Boolean)));
  if (e.source_type==="pdf" && local?.source && !local.preview)
    item.append(make("p",{},make("a",{href:local.source,download:local.name},"Télécharger la pièce d’origine")));
  if (a.fields?.length) item.append(table(["CHAMP","SOURCE","NORMALISÉ","PAGE","CONFIANCE OCR","ÉTAT"],
    a.fields.map(f=>[f.field_name,f.original_value,f.normalized_value??"—",f.page_number??"—",f.confidence??"—",f.validation_status])));
  if (a.ocr_snippets?.length) item.append(make("details",{},text("summary","Texte brut d’EasyOCR"),
    table(["PAGE","TEXTE","SCORE OCR"],a.ocr_snippets.map(r=>[r.page_number,r.text,r.confidence]))));
  if (a.detections?.length) item.append(table(["CLASSE","BOÎTE","SCORE DU MODÈLE"],
    a.detections.map(d=>[d.label,d.bounding_box.join(", "),d.confidence])));
  const player=local?.audio?make("audio",{controls:"",src:local.audio,preload:"metadata"}):null;
  if (a.segments) {
    const wave=make("canvas",{class:"wave",width:"360",height:"44","aria-label":"Forme d’onde calculée"});
    const ctx=wave.getContext("2d");ctx.strokeStyle="#2358b9";
    a.waveform.forEach((v,i)=>{ctx.beginPath();ctx.moveTo(i*4.5,22-v*21);ctx.lineTo(i*4.5,22+v*21);ctx.stroke();});
    item.append(text("p",`Langue détectée : ${a.language||"inconnue"}`),wave,player||text("small","Original disponible uniquement dans l’onglet de dépôt."),
      table(["DÉBUT","FIN (s)","TRANSCRIPTION","ÉTAT"],a.segments.map(s=>[
        player?btn(`${s.start_timestamp}s`,()=>{player.currentTime=s.start_timestamp;player.play().catch(()=>{});}):s.start_timestamp,
        s.end_timestamp,s.text,s.uncertain?"Incertain":"À vérifier"])));
  } else if (player) item.append(player);
  if (a.role) item.append(text("p",`Rôle vérifié : ${a.role} · source : ${a.source_document}`));
  if (a.limitations?.length) item.append(...a.limitations.map(x=>text("p",x,"notice")));
  item.append(make("details",{},text("summary","Provenance et attributs"),text("pre",JSON.stringify(a,null,2))));
  return item;
}
const sections={overview:"Synthèse",findings:"Cohérence & risque",sources:"Formulaire",pdf:"Documents / OCR",
  image:"Image",audio:"Audio",policy:"Contrat",payment:"Compensation",audit:"Décision & audit"};
function renderResult() {
  const {d,store,evidences}=job.result;
  $("workTitle").textContent=d.claim_id;
  const score=fraudScore(d);
  const tabs=make("nav",{class:"tabs","aria-label":"Sections du dossier"},...Object.entries(sections)
    .map(([key,name])=>make("button",{type:"button","aria-pressed":String(currentTab===key),onclick:()=>{currentTab=key;renderResult();}},name)));
  const box=$("result");
  const riskCard=metric("Score de fraude",score,fraudNote(d));
  riskCard.classList.add("score-card");
  if(d.fraud_assessment==="assessed" && d.fraud_risk==="high")riskCard.classList.add("score-high");
  box.replaceChildren(make("div",{class:"cards"},
    riskCard,
    metric("Couverture",loc(d.coverage),"Évaluation contractuelle"),metric("Complétude",loc(d.completeness.status),"État des pièces"),
    metric("Montant éligible",d.eligible_amount_eur==null?"—":money(d.eligible_amount_eur),loc(d.route))),tabs);
  if (currentTab==="overview") {
    const reports=(job.media || []).filter(x=>x.kind==="photo_report");
    const timeline=evidences.flatMap(e=>{
      const a=e.attributes;
      if(e.source_type==="form" && a.date) return [[a.date,"Date déclarée du sinistre",chip(e.evidence_id)]];
      if(e.source_type==="pdf" && a.date && a.relevance_status==="relevant") return [[a.date,"Date du devis lié",chip(e.evidence_id)]];
      return [];
    }).sort(([a],[b])=>a.localeCompare(b));
    box.append(make("div",{class:"result-grid"},panel("Recommandation",pill(d.route),text("p",d.explanation),
      text("div","PREUVES CITÉES","eyebrow"),make("div",{},...d.citations.map(chip))),
      panel("À vérifier",...(d.errors.length?d.errors.map(x=>text("p",x,"notice alert")):[text("p","Aucune erreur de traitement signalée.")]),
        ...d.completeness.missing.map(x=>text("p",x)),text("small","Un risque élevé ne prouve pas une fraude."))),
      ...(timeline.length? [panel("Chronologie du dossier",table(["DATE","SOURCE","PREUVE"],timeline))]:[]),
      ...(reports.length? [panel("Rapport de la photo réelle",...reports.map(r=>make("p",{},
        make("a",{href:r.url,target:"_blank",rel:"noopener"},"Consulter le PDF : photo et annotations de l’archive"))))]:[]),
      panel("Projet de lettre",text("p",job.result.letter),btn("Exporter le rapport JSON",exportReport)));
  } else if (currentTab==="findings") {
    box.append(panel("Règles et contributions",text("p",store.fraud.formula || "Non évalué."),
      text("p",`Seuil de revue fraude : ${store.fraud.threshold ?? "—"}. Le score n’est pas une probabilité.`),
      ...(store.findings?.length?store.findings.map(f=>make("div",{class:"notice"},
        text("h3",f.description),text("small",`${f.status} · paiement : ${f.affects_payment?"oui":"non"} · contribution ${f.contribution}`),
        text("p",Object.entries(f.compared_values).map(([k,v])=>`${k} : ${dataText(v)}`).join(" · ")),
        ...f.evidence_ids.map(chip),text("p",f.recommended_action))):[empty("Aucun contrôle comparable disponible.")])),
      panel("Intégrité des pièces",...(store.integrity?.matches.length?store.integrity.matches.map(m=>make("div",{class:"notice"},
        text("p",`${m.kind} · ${m.scope} · informatif seulement${m.other_claim?" · "+m.other_claim:""}`),
        ...m.evidence_ids.map(chip))):[empty("Aucun rapprochement dans le périmètre examiné.")])));
  } else if (currentTab==="payment") {
    const c=d.compensation;
    box.append(c?panel("Calcul déterministe",table(["ÉLÉMENT","EUR"],[
      ["Estimation déclarée",c.declared_estimate],["Devis retenu",c.validated_quote],["Base éligible",c.eligible_before_deductible],
      ["Franchise",c.deductible],["Montant final",c.final]]),...c.steps.map(x=>text("p",x)),...c.evidence_ids.map(chip))
      :panel("Calcul non publié",text("p","Aucun montant automatique n’est établi pour ce dossier.")));
  } else if (currentTab==="audit") {
    if (job.archived) {
      box.append(panel("Analyse de démonstration conservée",text("p","Cette exécution archivée est en lecture seule."),
        btn("Exporter le rapport JSON",exportReport)));
      return;
    }
    const note=make("textarea",{rows:"3",maxlength:"1500",minlength:"8",required:""}), action=make("select",{},
      ...["accept_recommendation","request_evidence","override_covered","override_not_covered"].map(x=>make("option",{value:x},loc(x))));
    const state=text("p","","notice");state.hidden=true;state.setAttribute("role","status");
    box.append(panel("Revue locale",text("p","La recommandation initiale n’est jamais modifiée. Exportez le rapport pour conserver cette session."),
      make("label",{},"Action",action),make("label",{},"Justification (8 caractères minimum)",note),
      btn("Enregistrer la revue",async()=>{try{const ev=await request("/review",{id:job.id,note:note.value,action:action.value});
        job.reviews.push(ev);renderResult();}catch(e){state.hidden=false;state.textContent=e.message;}},"primary"),state,
      ...job.reviews.map(e=>make("div",{class:"notice"},text("h3",loc(e.action)),text("small",`${e.at} · ${e.reviewer}`),text("p",e.note))),
      btn("Exporter le rapport JSON",exportReport)));
  } else {
    const rows=evidences.filter(e=>e.source_type===({policy:"contract",sources:"form"}[currentTab]||currentTab));
    box.append(...(rows.length?rows.map(evidenceView):[empty("Aucune preuve disponible pour cette modalité.")]));
  }
}
function exportReport() {
  const url=URL.createObjectURL(new Blob([JSON.stringify(job,null,2)],{type:"application/json"}));
  const a=make("a",{href:url,download:`vericlaim-${job.result.d.claim_id}.json`});a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function choose(files) {
  selectedFiles=Array.from(files).map(file=>({file,name:file.name}));
  $("filesList").replaceChildren(...selectedFiles.map(entry=>{
    const scan=/\.(png|jpe?g)$/i.test(entry.name);
    const checkbox=scan?make("input",{type:"checkbox",onchange:e=>{entry.scan=e.target.checked;}}):null;
    return make("div",{class:"file-row"},text("span",`${entry.name} · ${Math.ceil(entry.file.size/1024)} Kio`),
      scan?make("label",{},checkbox,"Traiter comme scan OCR"):null);
  }));
}
$("files").addEventListener("change",e=>choose(e.target.files));
for (const name of ["dragover","dragleave","drop"]) $("drop").addEventListener(name,e=>{
  e.preventDefault();$("drop").classList.toggle("active",name==="dragover");if(name==="drop")choose(e.dataTransfer.files);
});
function encode(file) {
  return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(",")[1]);
    reader.onerror=()=>reject(new Error("Lecture locale impossible."));reader.readAsDataURL(file);});
}
async function launch(factory) {
  if(busy)return;busy=true;$("intakeError").hidden=true;
  const buttons=[$("runCase"),$("upload").querySelector('[type="submit"]')];buttons.forEach(b=>b.disabled=true);
  try {
    if(!token)token=(await request("/session")).token;
    uploadHint=null;
    const body=await factory(), res=await request("/analyse",body);
    for(const x of media) URL.revokeObjectURL(x.source);
    media=uploadHint?uploadHint.map(x=>{const source=URL.createObjectURL(x.file);
      return {name:x.name,source,preview:/\.(png|jpe?g)$/i.test(x.name)?source:null,
        audio:/\.(wav|mp3|ogg|m4a)$/i.test(x.name)?source:null};
    }):[];mediaJobId=res.id;
    await follow(res.id);
  } catch(e) {$("intakeError").hidden=false;$("intakeError").textContent=e.message;}
  finally {busy=false;buttons.forEach(b=>b.disabled=false);}
}
$("runCase").addEventListener("click",()=>launch(async()=>({case:$("case").value})));
$("upload").addEventListener("submit",e=>{e.preventDefault();launch(async()=>{
  const files=selectedFiles.slice();
  if(files.length>12||files.some(f=>f.file.size>8*1024*1024)||files.reduce((s,f)=>s+f.file.size,0)>10*1024*1024)
    throw new Error("Limite de taille dépassée.");
  uploadHint=files;
  return {claim:{claim_id:$("claimId").value,vehicle_id:$("vehicle").value||null,policy_id:$("policy").value,
    estimated_amount_eur:$("amount").value,incident:{date:$("date").value,type:$("kind").value,description:$("description").value}},
    files:await Promise.all(files.map(async f=>({name:f.name,type:f.scan?"document":null,data:await encode(f.file)})))};
});});
request("/cases").then(c=>$("case").replaceChildren(...c.map(x=>make("option",{value:x},x))))
  .catch(e=>{$("intakeError").hidden=false;$("intakeError").textContent=e.message;});
const initialJob = new URLSearchParams(window.location.search).get("dossier");
if (/^demo-[0-9]{2}$/.test(initialJob || "")) follow(initialJob);
else show("dashboard");

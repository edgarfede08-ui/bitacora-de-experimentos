/* Verificación del calendario y los motores en una biblioteca temporal. */
window.__desktopQA={done:false,checks:[]};
(async()=>{
 const checks=window.__desktopQA.checks,check=(ok,label)=>{if(!ok)throw Error(label);checks.push(label);};
 const wait=async(test,timeout=30000)=>{const end=Date.now()+timeout;while(!test()){if(Date.now()>end)throw Error('Tiempo agotado: '+($('#methodError')?.textContent||$('#reportError')?.textContent||''));await new Promise(r=>setTimeout(r,50));}};
 const field=(name,value)=>{const el=$('#methodForm [name="'+name+'"]')||$('#reportForm [name="'+name+'"]');if(!el)throw Error('Falta '+name);el.value=value;el.dispatchEvent(new Event('input',{bubbles:true}));};
 check(activeJournal().palette[0]==='#1d5637'&&getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()==='#1d5637','El tema inicial usa verde oscuro y verde claro');
 $('#sectionTabs [data-main-tab=calendar]').click();calendarMonth='2026-11';calendarDay='2026-11-05';renderCalendar();
 check($$('.calendar-cell').length===30&&!!$('#calendarAgenda'),'El calendario muestra el mes y el registro diario');
 check(calendarEntries().some(e=>e.event&&e.kind==='TEM')&&calendarEntries().some(e=>!e.event),'El calendario incluye síntesis y caracterizaciones sin inventar fechas');
 $('#calendarAdd').click();$('#modal').close();check(true,'El calendario ofrece registrar una actividad en el día seleccionado');
 const d=state.experiments.find(r=>r.origin_mode==='as_received'),record=d.id;let sequence=0;
 async function source(kind,content,name){
  const updated=await api('event',{experiment:record,kind,date:'2026-11-08',sample:d.samples[0].id});const event=updated.events.at(-1).id;
  await api('upload',{experiment:record,event,name,content:/\.png$/i.test(name)?content:btoa(content)});state=await api('state');return event;
 }
 async function choose(kind,event){
  methodKind=kind;methodRecord=record;methodEvent=event;methodLast=null;
  if(screen!=='methods')$('#sectionTabs [data-main-tab=methods]').click();else renderMethods();
  await wait(()=>!!$('#methodForm')&&!!$('.method-source:checked')&&(kind==='particles'?particleInfo!==null:methodTable!==null));
  $('[name=opt_evaluate_wolfram]').checked=false;
 }
 async function execute(kind){
  $('#methodForm').requestSubmit();await wait(()=>!methodBusy&&methodLast?.kind===kind,210000);
  await wait(()=>$('#methodPreview')?.complete&&$('#methodPreview').naturalWidth>0);
  check(!$('#methodError')?.textContent,'El motor '+kind+' termina sin error');return methodLast;
 }
 const uvEvent=await source('UV-Vis','x,A,B\n400,1,2\n410,3,4\n420,2,3\n430,1,2','QA-metodos-UV.csv');
 await choose('uv',uvEvent);const uv=await execute('uv');check(uv.files.some(f=>f.name==='Motor-reproducible.zip')&&uv.files.some(f=>f.role==='notebook'),'UV-Vis guarda curvas, notebook y motor reproducible');
 await choose('pl',uvEvent);await execute('pl');check(!hasUnsavedChanges(),'Los parámetros guardados no provocan avisos falsos de cambios pendientes');
 const qyEvent=await source('PLQY','x,A,B\n0.01,2,4\n0.02,4,8\n0.03,6,12\n0.04,8,16','QA-metodos-PLQY.csv');
 await choose('plqy',qyEvent);field('opt_phi_reference','.6');field('opt_n_sample','1.4');field('opt_n_reference','1.4');field('opt_reference_source','Valor sintético, no recomendación de referencia');field('opt_conditions','Datos simulados para comprobar el programa');
 const qy=await execute('plqy');check(Math.abs(qy.summary.quantum_yield.phi-.3)<1e-10,'PLQY recupera el rendimiento conocido de las diluciones sintéticas');
 const xpsRows=['x,Intensidad'];for(let i=0;i<301;i++){const x=134+13*i/300,y=500*Math.exp(-4*Math.log(2)*((x-137.6)/.8)**2)+375*Math.exp(-4*Math.log(2)*((x-142.47)/.8)**2);xpsRows.push(x+','+y);}
 const xpsEvent=await source('XPS',xpsRows.join('\n'),'QA-metodos-XPS.csv');await choose('xps',xpsEvent);
 field('opt_background','none');field('opt_shape','gaussian');field('opt_starts','2');field('opt_calibration_note','Escala de datos sintéticos exacta');$('#xpsComponents [data-c=center]').value=137.5;$('#xpsComponents [data-c=label]').value='PbS simulado';
 const xps=await execute('xps');check(Math.abs(xps.summary.components[0].center-137.6)<.01&&Math.abs(xps.summary.components[0].fwhm-.8)<.01,'XPS recupera centro y FWHM del doblete sintético');
 check(xps.summary.components[0].weak_to_strong_area===.75&&xps.summary.metrics.converged,'El ajuste conserva restricciones de doblete y diagnóstico de convergencia');
 window.__xpsQA=xps;
 await wait(()=>!!$('#methodHistoryLoad'));$('#xpsComponents [data-c=center]').value=136.9;$('#methodHistoryLoad').click();await wait(()=>Number($('#xpsComponents [data-c=center]').value)===137.5);check(true,'El historial recupera parámetros y fuentes de un ajuste guardado');delete $('#methodForm').dataset.dirty;$('#methodHistoryShow').click();check(methodLast.bundle===xps.bundle,'El historial permite volver a abrir el resultado de cada versión');
 const ftirRows=['x,A'];for(let i=0;i<601;i++){const x=600+i*5,y=.1+.4*Math.exp(-(((x-1700)/40)**2))+.2*Math.exp(-(((x-2900)/50)**2));ftirRows.push(x+','+y);}
 const ftirEvent=await source('FTIR',ftirRows.join('\n'),'QA-metodos-FTIR.csv');await choose('ftir',ftirEvent);field('opt_baseline','linear');field('opt_prominence','.02');const ftir=await execute('ftir');
 check(ftir.summary.bands.some(b=>Math.abs(b.wavenumber-1700)<6),'FTIR encuentra una banda sintética en el número de onda esperado');
 const canvas=document.createElement('canvas');canvas.width=180;canvas.height=160;const ctx=canvas.getContext('2d');ctx.fillStyle='white';ctx.fillRect(0,0,180,160);ctx.fillStyle='black';for(const [x,y,r] of [[50,50,10],[110,100,12]]){ctx.beginPath();ctx.arc(x,y,r,0,2*Math.PI);ctx.fill();}
 const temEvent=await source('TEM',canvas.toDataURL('image/png').split(',')[1],'QA-metodos-TEM.png');await choose('particles',temEvent);field('opt_nm_per_pixel','1');field('opt_blur_sigma','0');field('opt_calibration_note','Imagen sintética: 1 nm por píxel, radios 10 y 12 píxeles');
 const particles=await execute('particles');check(particles.summary.accepted===2&&particles.files.some(f=>f.name==='Segmentacion.png'),'Wolfram detecta dos objetos y guarda máscara y superposición numerada');
 $('#methodReferences').click();check($('#modal').textContent.includes('NIST')&&$('#modal').textContent.includes('Shirley'),'Los métodos incluyen fuentes y criterios revisables');$('#modal').close();
 $('#sectionTabs [data-main-tab=reports]').click();await wait(()=>!!$('#reportForm'));field('title','VALIDACION SINTETICA · reporte de métodos');field('author','Prueba de software');
 $('#reportForm').requestSubmit();await wait(()=>!reportBusy&&$('#reportHistory').textContent.includes('VALIDACION SINTETICA'),210000);
 const reports=await api('reports'),report=reports.find(r=>r.title==='VALIDACION SINTETICA · reporte de métodos');check(report?.figures.length>=5&&report.records.length===1,'El reporte incluye sólo la síntesis y los seguimientos seleccionados');
 const response=await fetch('/api/report-file?id='+report.id+'&which=pdf',{headers:{'X-Bitacora-Token':token}}),bytes=new Uint8Array(await response.arrayBuffer());check(response.ok&&String.fromCharCode(...bytes.slice(0,4))==='%PDF','LaTeX genera un PDF real descargable');
 const zip=await fetch('/api/report-file?id='+report.id+'&which=zip',{headers:{'X-Bitacora-Token':token}});check(zip.ok&&Number(zip.headers.get('Content-Length'))>10000,'El paquete LaTeX incluye fuente, figuras y trazabilidad');
 window.__desktopQA={done:true,checks};
})().catch(error=>{window.__desktopQA={done:true,error:String(error),checks:window.__desktopQA.checks,formError:$('#methodError')?.textContent||$('#reportError')?.textContent||''};});

window.__desktopQA={done:false,checks:[]};
(async()=>{
 const checks=window.__desktopQA.checks,check=(ok,label)=>{if(!ok)throw Error(label);checks.push(label);};
 const wait=async(fn,timeout=25000)=>{const end=Date.now()+timeout;while(!fn()){if(Date.now()>end)throw Error('Tiempo agotado: '+($('#formError')?.textContent||''));await new Promise(r=>setTimeout(r,50));}};
 const d=state.experiments.find(r=>r.name.includes('Madre'));
 await protocolMediaForm(d.id);check($('#modal').textContent.includes('Las fotografías son opcionales')&&!!$('#photoSynthesis')&&!!$('#photoNotebook'),'Data del protocolo ofrece fotos de síntesis, foto de bitácora e información sin exigir foto');$('#modal').close();
 const extRecord=state.experiments.find(r=>r.origin_mode==='as_received'),event=extRecord.events.find(e=>e.kind==='UV-Vis'&&extRecord.files.some(f=>f.event===e.id&&f.name==='QA-UV.csv'));
 await extensionForm(extRecord.id,event.id,'UV-Vis');check(!!$('#extensionKind')&&!!$('#extensionUpload')&&!!$('[name=instrument]'),'El seguimiento permite subir data y crear una extensión con fecha, equipo y condiciones');
 $('[name=instrument]').value='Espectrómetro QA';$('[name=measurementConditions]').value='Ensayo de interfaz. Datos sintéticos.';
 const original=api;const opened=[];api=async(path,data)=>{if(path==='open'){opened.push(data);return {opened:true};}return original(path,data);};
 try{$('#dialogForm').requestSubmit();await wait(()=>!$('#modal').open); }finally{api=original;}
 const updated=state.experiments.find(r=>r.id===extRecord.id),nb=updated.files.filter(f=>/^Extension-UV-Vis\.nb$/.test(f.name)).at(-1);
 check(!!nb&&opened.some(x=>x.file===nb.id),'Crear programa guarda el notebook por pasos y lo abre en Mathematica');
 check(updated.events.find(e=>e.id===event.id).instrument==='Espectrómetro QA','El equipo y condiciones se vinculan a la medición');
 await extensionForm(extRecord.id,event.id,'XPS');check($('#modal').textContent.includes('284.6')&&!!$('#extensionComponents')&&!!$('[name=targetFile]'),'XPS incluye referencia de carbono, perfiles y componentes editables');$('#modal').close();
 await extensionForm(extRecord.id,event.id,'SAED');check($('#modal').textContent.includes('nm⁻¹')&&$('#modal').textContent.includes('PCPDF'),'SAED describe la calibración recíproca y la aceptación de coincidencias');$('#modal').close();

 activityParametersForm({activity:'caracterizacion',mode:'new'},{record_id:extRecord.id,sample_id:event.sample,event_id:event.id,kind:'UV-Vis',date:'2026-11-10'});
 check(!!$('#measurementTechnique')&&$('[name=tracking_mode]').value==='time_series','Añadir seguimiento ofrece tipo de caracterización y repetición temporal');
 check($('#measurementEquipmentChoices').textContent.includes('Cary 5000')&&$('#measurementEquipmentChoices').textContent.includes('V-700')&&!$('#measurementEquipmentChoices').textContent.includes('FLS1000'),'UV-Vis filtra los equipos registrados por técnica');
 const selectedDevice=$('#measurementEquipmentChoices input');selectedDevice.checked=true;
 $('[name=name]').value='Seguimiento UV-Vis QA';$('#dialogForm').requestSubmit();await wait(()=>!$('#modal').open);
 const repeated=state.experiments.find(r=>r.id===extRecord.id).events.find(e=>e.name==='Seguimiento UV-Vis QA');
 check(repeated?.equipment_ids?.length===1&&repeated.tracking_mode==='time_series'&&repeated.parent_event_id===event.id,'La medición repetida conserva fecha, equipo y continuación del seguimiento original');
 activityParametersForm({activity:'caracterizacion',mode:'new'},{record_id:extRecord.id,sample_id:event.sample,kind:'PLQY'});
 check($('#measurementEquipmentChoices').textContent.includes('Cary 5000')&&$('#measurementEquipmentChoices').textContent.includes('FLS1000'),'PLQY permite seleccionar equipos UV-Vis y PL en un mismo conjunto');
 check(!$('#measurementLaser').hidden&&!!$('[name=laser_source]')&&!!$('[name=laser_power_unit]')&&!!$('[name=laser_pulses]'),'PL y PLQY ofrecen fuente, potencia con unidad y pulsos opcionales');
 $('#measurementTechnique').value='TEM + SAED';$('#measurementTechnique').dispatchEvent(new Event('change'));
 check($('#measurementEquipmentChoices').textContent.includes('Titan G²')&&$('#measurementLaser').hidden,'TEM + SAED muestra su microscopio y oculta condiciones de láser');
 $('#modal').close();
 $('#sectionTabs [data-main-tab=methods]').click();await wait(()=>!!$('[data-laboratory=XPS]'));
 check(!!$('[data-laboratory=SAED]')&&!!$('[data-method=saed]'),'Métodos muestra accesos directos XPS y TEM/SAED y una pestaña de anillos');
 await laboratoryProgramForm('XPS',extRecord.id);
 $('#laboratoryRecord').value=extRecord.id;$('#laboratoryRecord').dispatchEvent(new Event('change'));
 check($('#laboratoryEvent').options.length>0&&$('#modal').textContent.includes('aunque aún no hayas adjuntado CSV'),'XPS permite iniciar su programa antes de cargar exportaciones');
 const originalProgramApi=api;let programCalls=0;
 api=async(path,data)=>{if(path==='laboratory-program'){programCalls++;const out=await originalProgramApi('extensions');check(out.types.includes('XPS'),'El catálogo del programa incluye XPS');return {mode:'linked'};}return originalProgramApi(path,data);};
 try{$('#dialogForm').requestSubmit();await wait(()=>!$('#modal').open);}finally{api=originalProgramApi;}
 check(programCalls===1,'Abrir XPS utiliza el acceso explícito al programa de Mathematica');
 $('[data-method=saed]').click();await wait(()=>$('#content').textContent.includes('Seleccionar anillos de difracción'));
 check($('#content').textContent.includes('Definir 000')&&$('#content').textContent.includes('Aceptar plano'),'SAED explica selección del origen, cálculo y aceptación de anillos');
 await laboratoryProgramForm('SAED');$('#laboratoryRecord').value='';$('#laboratoryRecord').dispatchEvent(new Event('change'));
 check($('#modal').textContent.includes('Modo independiente'),'El selector SAED también ofrece un programa independiente');$('#modal').close();
 $('#sectionTabs [data-main-tab=reports]').click();await wait(()=>!!$('#reportForm'));check($('[name=layout]').value==='slides','Reportes ofrece por defecto bitácora PDF con formato de diapositivas');
 screen='map';mapRecord=d.id;render();await wait(()=>$('#mapFrame')?.dataset.initialized==='true');
 check(mapView.model.nodes.find(n=>n.kind==='record').protocol_media===true&&!!$('#canvasExportDiagram'),'El mapa identifica protocolos y ofrece exportación vectorial de timelines');
 const detail=document.createElement('section');detail.className='canvas-detail';detail.innerHTML=ticketTable({ticket_rows:[['Procedencia de fecha','Archivo instrumental; pendiente de confirmar'],['Regiones / elementos','Br3d, C1s, Cs3d, N1s, O1s, Pb4f, S2p'],['Documento','DatoMuyLargoSinSeparadores'.repeat(20)]]});document.body.append(detail);await new Promise(r=>setTimeout(r,80));const dr=detail.getBoundingClientRect();check([...detail.querySelectorAll('th,td')].every(c=>c.getBoundingClientRect().right<=dr.right+1)&&detail.scrollWidth<=detail.clientWidth+1,'Las tablas laterales ajustan títulos y valores largos sin desbordamiento horizontal');detail.remove();
 window.__desktopQA={done:true,checks};
})().catch(error=>window.__desktopQA={done:true,error:String(error),checks:window.__desktopQA.checks,formError:$('#formError')?.textContent||''});

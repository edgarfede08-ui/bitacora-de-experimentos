/* Organización y pendientes sólo en biblioteca temporal. */
window.__desktopQA={done:false,checks:[]};
(async()=>{
 const checks=window.__desktopQA.checks,check=(ok,label)=>{if(!ok)throw Error(label);checks.push(label);};
 const wait=async(test,timeout=20000)=>{const end=Date.now()+timeout;while(!test()){if(Date.now()>end)throw Error('Tiempo agotado: '+($('#formError')?.textContent||''));await new Promise(r=>setTimeout(r,40));}};
 const records=journalRecords(),d=records.find(r=>r.name.includes('Madre')),rawBefore=JSON.stringify({samples:d.samples,events:d.events});
 $('#sectionTabs [data-main-tab=pending]').click();await wait(()=>$$('.pending-item').length>0);
 check($('#pendingList').textContent.includes('Adjuntar datos'),'Pendientes identifica seguimientos que carecen de datos');
 $('#pendingNew').click();$('[name=title]').value='QA · corregir documento';$('[name=category]').value='documento';$('[name=record_id]').value=d.id;$('[name=steps]').value='Abrir documento original\nContrastar parámetros\nCorregir la ficha';$('#dialogForm').requestSubmit();await wait(()=>!$('#modal').open&&$('#pendingList').textContent.includes('QA · corregir documento'));
 $('#pendingSearch').value='QA · corregir';$('#pendingSearch').dispatchEvent(new Event('input'));check($$('.pending-item').length===1&&$('#pendingList').textContent.includes('Contrastar parámetros'),'Crear y buscar un pendiente conserva la guía de pasos');
 $('[data-pending-resolve]').click();$('[name=status]').value='done';$('[name=resolution]').value='Documento contrastado con el original';$('#dialogForm').requestSubmit();await wait(()=>!$('#modal').open&&!$('#pendingStatus').disabled);$('#pendingStatus').value='done';$('#pendingStatus').dispatchEvent(new Event('input'));check($('#pendingList').textContent.includes('QA · corregir documento'),'Actualizar estado conserva la explicación de la resolución');
 const task=(await api('pending')).find(p=>p.title==='QA · corregir documento');pendingForm(task);$('[name=title]').value='QA · documento revisado';$('#dialogForm').requestSubmit();await wait(()=>!$('#modal').open&&!$('#pendingStatus').disabled);$('#pendingStatus').value='done';$('#pendingStatus').dispatchEvent(new Event('input'));check($('#pendingList').textContent.includes('QA · documento revisado')&&$('#pendingList').textContent.includes('Documento contrastado'),'Editar un pendiente conserva su estado y su resolución');
 await organizeRecord(d.id);check(!!$('[data-organize-sample]')&&!!$('[data-organize-event]'),'Organización permite revisar muestras, equivalencias y fechas');
 const sid=d.samples[0].id;$('[name="label-'+sid+'"]').value='Coloide madre · sin lavar';$('#dialogForm').requestSubmit();await wait(()=>!$('#modal').open);const updated=state.experiments.find(r=>r.id===d.id);
 check(updated._organization.sample_rules[sid].label.includes('sin lavar')&&JSON.stringify({samples:updated.samples,events:updated.events})===rawBefore,'Cambiar la organización conserva los registros científicos originales');
 const tem=updated.events.find(e=>e.kind==='TEM');
 await api('event',{experiment:d.id,kind:'TEM',date:tem.date,sample:tem.sample,notes:'Segunda adquisición QA'});state=await api('state');mapRecord=d.id;screen='map';render();await wait(()=>$('#mapFrame')?.dataset.initialized==='true');
 const grouped=mapView.model.nodes.find(n=>n.kind==='event'&&n.heading==='TEM'&&n.replicates===2);check(!!grouped&&grouped.event_ids.length===2,'Las mediciones repetidas se reúnen en una tarjeta con X2');
 await showReplicas(grouped);check($('#modal').textContent.includes('Adquisición 2')&&$('#modal').textContent.includes('Segunda adquisición QA'),'X2 despliega los detalles de cada adquisición');$('#modal').close();
 $('#sectionTabs [data-main-tab=reports]').click();await wait(()=>!!$('#reportForm'));const left=$('.reports-selection').getBoundingClientRect(),right=$('.reports-controls').getBoundingClientRect();check(right.left>=left.right,'Reportes coloca selección a la izquierda y controles a la derecha');
 $('#reportSelectAll').click();const count=$$('[data-report-record]:checked').length;$('#reportSearch').value='NO EXISTE QA';$('#reportSearch').dispatchEvent(new Event('input'));
 check($$('.report-record:not([hidden])').length===0&&$$('[data-report-record]:checked').length===count&&$('#reportSelectionCount').textContent.includes('fuera del filtro'),'Los filtros conservan y explican la selección oculta');
 $('#reportSearch').value='';$('#reportSearch').dispatchEvent(new Event('input'));$('#reportMaterial').value='CsPbBr3';$('#reportMaterial').dispatchEvent(new Event('input'));check(!!$('#reportFrom')&&!!$('#reportTo')&&!!$('#reportTechnique'),'Reportes incluye búsqueda, material, técnica y rango de fechas');
 $('#reportSelectNone').click();check(!$$('[data-report-event]:checked').length,'Quitar selección limpia registros, actividades y figuras');
 window.__desktopQA={done:true,checks};
})().catch(error=>window.__desktopQA={done:true,error:String(error),checks:window.__desktopQA.checks,formError:$('#formError')?.textContent||''});

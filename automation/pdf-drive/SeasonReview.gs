/** Called by the existing sincronizarPDF trigger, after 17:00 Miami. */
function sincronizarBalanceTemporada(props,result,started) {
  if(props.getProperty('PCU_BALANCE65_COMPLETE')==='1')return false;
  const status=jsonSitio('/api/serie65-season-review?view=status');
  if(status.schema!==1||status.phase!=='regular'||!status.gate?.ready||status.mode!=='final') {
    props.setProperty('PCU_BALANCE65_ESTADO',JSON.stringify({at:new Date().toISOString(),pending:status.gate?.reasons||['Cierre pendiente']}));
    return false;
  }
  const expected=['ART','CFG','IJV','IND','MAY','MTZ','PRI','VCL','CAV','CMG','GRA','GTM','HOL','LTU','SCU','SSP'];
  if(!/^[a-f0-9]{64}$/.test(status.fingerprint)||status.jobs?.length!==17||new Set(status.jobs.map(j=>j.name)).size!==17||expected.some(t=>status.jobs.filter(j=>j.team===t).length!==1)||status.jobs.filter(j=>j.team===null).length!==1)throw Error('Inventario de balances incompleto');
  if(status.folder!=='SN65_Balance_temporada_regular_2026')throw Error('Carpeta de balances no válida');
  const root=DriveApp.getFolderById(PCU.root),folder=uno(root.getFoldersByName(status.folder),status.folder)||root.createFolder(status.folder);
  let made=0,complete=true;
  for(const job of status.jobs){
    const suffix=job.team||'ANUARIO',key='PCU_BALANCE65_'+suffix,old=JSON.parse(props.getProperty(key)||'null');
    if(old?.fingerprint===status.fingerprint){
      const m=metadataDrive(old.id);
      if(!m.trashed&&m.mimeType==='application/pdf'&&m.parents?.includes(folder.getId())&&Number(m.size)===old.bytes&&m.sha256Checksum===old.sha256)continue;
    }
    if(made>=PCU.maxPdf||Date.now()-started>PCU.budgetMs-150000){complete=false;break;}
    const path='/api/serie65-season-review?'+(job.team?'team='+encodeURIComponent(job.team)+'&':'')+'format=pdf';
    const response=solicitud(PCU.site+path,{timeoutSeconds:120}),headers=response.getAllHeaders();
    const header=name=>{const key=Object.keys(headers).find(k=>k.toLowerCase()===name);return key?String(headers[key]):'';};
    if(header('x-review-fingerprint')!==status.fingerprint||header('x-review-mode')!=='final')throw Error('El corte del balance cambió durante la descarga');
    const blob=response.getBlob(),bytes=blob.getBytes();
    if(bytes.length<1000||String.fromCharCode.apply(null,bytes.slice(0,5))!=='%PDF-'||!Utilities.newBlob(bytes.slice(-1024)).getDataAsString().includes('%%EOF'))throw Error('Balance PDF incompleto');
    const name=job.team?'Balance_'+job.team+'_SN65_Regular_2026.pdf':'Anuario_SN65_Regular_2026.pdf';
    const saved=guardarPDF(folder,name,blob,old,hashBytes(bytes));
    props.setProperty(key,JSON.stringify(Object.assign(saved,{fingerprint:status.fingerprint})));made++;
  }
  if(complete){
    for(const job of status.jobs){const saved=JSON.parse(props.getProperty('PCU_BALANCE65_'+(job.team||'ANUARIO'))||'null');if(!saved||saved.fingerprint!==status.fingerprint)throw Error('Falta un balance por guardar');const m=metadataDrive(saved.id);if(m.trashed||m.mimeType!=='application/pdf'||!m.parents?.includes(folder.getId())||Number(m.size)!==saved.bytes||m.sha256Checksum!==saved.sha256)throw Error('Falta un balance por verificar');}
    props.setProperty('PCU_BALANCE65_COMPLETE','1');
  }
  props.setProperty('PCU_BALANCE65_ESTADO',JSON.stringify({at:new Date().toISOString(),complete,updated:made,expected:17,fingerprint:status.fingerprint,folder:folder.getId()}));
  return !complete;
}

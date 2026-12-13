#!/usr/bin/env python3
import sys, json, subprocess, pathlib, tempfile, hashlib, os, re, fcntl, time
from pathlib import Path
import fitz
from crop_core import CropConfig, detect_label_crop_config, crop_config_to_rect
RES=Path(__file__).resolve().parent
QUEUE=os.environ.get('DYMO_PRINTER','DYMO_LabelWriter_4XL')
if not re.fullmatch(r'[A-Za-z0-9_.-]+',QUEUE): raise RuntimeError('Nombre de cola inválido.')
PROFILE='1744907_4_in_x_6_in'
PPD=Path('/etc/cups/ppd')/(QUEUE+'.ppd')
STORE=Path(os.environ.get('DYMO_SAFE_STORE',str(Path.home()/'Library/Application Support/MercadoLibreDymoSeguro')))
STORE.mkdir(mode=0o700,parents=True,exist_ok=True)
def check_profile():
    ppd=PPD.read_text(errors='replace')
    for s in ('*PaperDimension '+PROFILE+': "295.92 451.92"', '*ImageableArea '+PROFILE+': "4.08 4.08 292.08 436.08"', '*DefaultDymoContinuousPaper: 0'):
        if s not in re.sub(r'(?m)^(\*[^\n:]+?)/[^:\n]+:',r'\1:',ppd): raise RuntimeError('Perfil 4×6 original de DYMO no disponible; no enviar.')
def crop(path,out,mode='auto',override=None):
    check_profile()
    with fitz.open(path) as src:
        if src.page_count<1: raise ValueError('PDF vacío.')
        page=src[0]
        if override is not None:
            cfg=CropConfig(*override)
        elif mode=='auto':
            cfg=detect_label_crop_config(page)
            if not cfg: raise ValueError('No se detectó el contorno; selecciona el recorte manual.')
        elif mode=='exact':
            cfg=CropConfig()
        else:
            cfg=CropConfig(0,0,100,55,False)
        clip=crop_config_to_rect(page.rect,cfg)
        # Identical 288x432 printable crop, imposed inside DYMO's native physical page.
        label=fitz.open()
        p=label.new_page(width=295.92,height=451.92)
        p.show_pdf_page(fitz.Rect(4.08,15.84,292.08,447.84),src,0,clip=clip,keep_proportion=not cfg.fill_label)
        label.save(out,garbage=4,deflate=True)
        label.close()
        # Stable label fingerprint from cropped visual content, not PDF metadata.
        pix=page.get_pixmap(matrix=fitz.Matrix(1,1),colorspace=fitz.csGRAY,alpha=False)
        key=hashlib.sha256(pix.samples).hexdigest()
        return {'hash':key,'source':str(path),'crop':[cfg.x_percent,cfg.y_percent,cfg.width_percent,cfg.height_percent,cfg.fill_label], 'pages':1}
def raster(out):
    with fitz.open(out) as pdf:
        if pdf.page_count!=1 or abs(pdf[0].rect.width-295.92)>.05 or abs(pdf[0].rect.height-451.92)>.05:
            raise RuntimeError('El PDF de salida no es una sola página del perfil DYMO.')
    with tempfile.TemporaryDirectory() as tmp:
        ras=Path(tmp)/'out.raster'
        with ras.open('wb') as f:
            run=subprocess.run(['/usr/sbin/cupsfilter','-p',str(PPD),'-m','application/vnd.cups-raster','-o','PageSize='+PROFILE,'-o','DymoContinuousPaper=0','-o','copies=1','-o','number-up=1',str(out)],stdout=f,stderr=subprocess.PIPE)
        if run.returncode: raise RuntimeError('No se pudo verificar el raster de la impresora: '+run.stderr.decode(errors='replace')[-250:])
        ch=subprocess.run([str(RES/'rastercheck'), str(ras)],capture_output=True,text=True)
        if ch.returncode: raise RuntimeError('La revisión del raster no confirmó una etiqueta única: '+ch.stdout.strip())
        return ch.stdout.strip()
def prepare(source,dest,mode,override=None):
    meta=crop(source,dest,mode,override)
    meta['raster']=raster(dest)
    meta['output_sha256']=hashlib.sha256(Path(dest).read_bytes()).hexdigest()
    Path(str(dest)+'.json').write_text(json.dumps(meta))
    return meta
def submit(source,dest):
    meta=json.loads(Path(str(dest)+'.json').read_text())
    if meta['source']!=str(source):raise RuntimeError('El PDF seleccionado cambió.')
    with tempfile.TemporaryDirectory() as tmp:
        check=Path(tmp)/'verify.pdf'
        fresh=crop(source,check,override=meta['crop'])
        if fresh['hash']!=meta['hash']:raise RuntimeError('El archivo cambió después de mostrar la vista previa.')
    if hashlib.sha256(Path(dest).read_bytes()).hexdigest()!=meta['output_sha256']:raise RuntimeError('El PDF de salida cambió después de la vista previa.')
    verified=raster(dest)
    # Do not send if there is another job in the queue.
    q=subprocess.run(['/usr/bin/lpstat','-W','not-completed','-o',QUEUE],capture_output=True,text=True)
    if q.returncode or q.stdout.strip():raise RuntimeError('Cola no disponible o aún ocupada. Espera a que quede vacía.')
    with (STORE/'jobs.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        ledger=STORE/'jobs.json'
        records=json.loads(ledger.read_text()) if ledger.exists() else {}
        if meta['hash'] in records:
            raise RuntimeError('Esta etiqueta ya fue enviada o tiene un envío pendiente. No se imprimirá de nuevo.')
        def save():
            temp=ledger.with_suffix('.new')
            with temp.open('w') as f:
                json.dump(records,f); f.flush(); os.fsync(f.fileno())
            os.chmod(temp,0o600);os.replace(temp,ledger)
        records[meta['hash']]={'state':'pending','date':time.time()};save()
        run=subprocess.run(['/usr/bin/lp','-d',QUEUE,'-n','1','-o','PageSize='+PROFILE,'-o','DymoContinuousPaper=0','-o','number-up=1','-o','job-sheets=none,none','-o','sides=one-sided',str(dest)],capture_output=True,text=True)
        text=(run.stdout+' '+run.stderr).strip()
        records[meta['hash']].update(state='submitted' if run.returncode==0 else 'ambiguous',result=text);save()
        if run.returncode:raise RuntimeError('No confirmado; no reintentar automáticamente. '+text)
        return {'result':text,'raster':verified}
if __name__=='__main__':
    try:
        op,source,dest=sys.argv[1:4]
        if op=='prepare':
            mode=sys.argv[4] if len(sys.argv)>4 else 'auto'
            override=json.loads(sys.argv[5]) if len(sys.argv)>5 else None
            res=prepare(Path(source),Path(dest),mode,override)
        elif op=='print':res=submit(Path(source),Path(dest))
        else:raise ValueError('Operación desconocida')
        print(json.dumps(res,ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({'error':str(exc)},ensure_ascii=False));sys.exit(1)

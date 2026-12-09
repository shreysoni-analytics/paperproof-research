"""Loopback FastAPI service for the PaperProof research prototype."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
import csv
import os
from pathlib import Path
import re
from secrets import compare_digest
import subprocess
import sys
from threading import Lock
from time import monotonic,sleep
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .sources import (ARCHIVE_HASH, DEMO_INFO, ROOT, Snapshot, SourceError, UPLOAD_LIMIT,
                      demo_snapshot,safe_url,upload_snapshot)
from .pdf_audit import PDF_UPLOAD_LIMIT
from .storage import APP, now, progress, read, write

ARMS={'default','adaptive','blanket'}
ID=re.compile(r'[0-9a-f]{32}')
NO_WINDOW=getattr(subprocess,'CREATE_NO_WINDOW',0)
JSON_LIMIT=48_000
BRIDGE_LIMIT=2_000_000
LOOPBACK_HOST=re.compile(r'(?:localhost|127\.0\.0\.1|\[::1\])(?::[0-9]{1,5})?',re.IGNORECASE)
EXTENSION_ID=re.compile(r'[a-p]{32}')
EXTENSION_ROUTE=re.compile(r'/api/extension/(?:export|status/[0-9a-f]{32})')


def stored_bytes(directory):
    total=0
    for path in directory.rglob('*'):
        try:
            if path.is_file():
                total+=path.stat().st_size
        except FileNotFoundError:
            continue
    return total


def source_error(error):
    return HTTPException(status_code=422,detail=str(error))


def safe_filename(name):
    return len(name)<=240 and Path(name).name==name and not any(ord(c)<32 or c in '/\\' for c in name) and bool(name.strip())


class URLInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    url: str=Field(min_length=8,max_length=2000)


class PolicyInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    overrides: dict[str,str]=Field(max_length=600)


class ReviewInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    section: str=Field(min_length=1,max_length=2048)
    decision: str|None=Field(default=None,max_length=12)


class Jobs:
    def __init__(self,root):
        self.root=root
        self.root.mkdir(parents=True,exist_ok=True)
        self.lock=Lock()
        self.executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix='paperproof-job')

    def directory(self,id):
        if not ID.fullmatch(id) or not (self.root/id/'state.json').is_file():
            raise HTTPException(404,'Local job not found.')
        return self.root/id

    def history(self):
        rows=[read(path) for path in self.root.glob('*/state.json') if ID.fullmatch(path.parent.name)]
        return sorted(rows,key=lambda r:r['created'],reverse=True)

    def recover_incomplete(self):
        for job in self.history():
            if job['state'] in ('queued','running'):
                progress(self.directory(job['id']),'Previous session ended',state='failed',
                         detail='The local service restarted before this run finished.')

    def enqueue(self,title,mode,source=None,snapshot=None,parent=None,pdf_upload=None,**settings):
        with self.lock:
            history=self.history()
            if sum(row['state'] in ('queued','running') for row in history)>=6:
                raise HTTPException(429,'The local processing queue is full. Try again after a job finishes.')
            stored=stored_bytes(self.root)
            if len(history)>=60 or stored>240_000_000:
                raise HTTPException(507,'Local history storage is full. Archive the local data directory before creating jobs.')
            id=uuid4().hex
            folder=self.root/id
            folder.mkdir()
            details={'id':id,'title':title,'mode':mode,'parent':parent,'state':'queued','created':now(),
                     'guided':bool(settings.get('overrides')),'events':[{'name':'Queued','at':now()}]}
            if snapshot is not None:
                snapshot.save(folder/'source')
            if pdf_upload is not None:
                from shutil import copyfile
                pdf_dir=folder/'pdf'
                pdf_dir.mkdir()
                path=pdf_dir/f'{source or id}__default.pdf'
                if isinstance(pdf_upload,Path):
                    copyfile(pdf_upload,path)
                else:
                    path.write_bytes(pdf_upload)
            write(folder/'input.json',{'source_id':source or id,**settings})
            write(folder/'state.json',details)
            self.executor.submit(self.process,folder)
            return details

    @staticmethod
    def process(folder):
        env={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME','PAPERPROOF_BRIDGE_TOKEN')}
        with (folder/'worker.log').open('wb') as log:
            try:
                with subprocess.Popen([sys.executable,'-B','-m','backend.worker',str(folder)],
                    cwd=APP,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=NO_WINDOW) as child:
                    stop=monotonic()+110
                    while child.poll() is None:
                        total=stored_bytes(folder)
                        if total>100_000_000 or monotonic()>stop:
                            if os.name=='nt':
                                subprocess.run(['taskkill.exe','/PID',str(child.pid),'/T','/F'],
                                               capture_output=True,creationflags=NO_WINDOW,timeout=10,check=False)
                            if child.poll() is None:
                                child.kill()
                            progress(folder,'Processing limit reached',state='failed',
                                     detail='The job exceeded the local time or artifact-storage limit.')
                            return
                        sleep(.45)
                    if child.returncode and read(folder/'state.json')['state']!='failed':
                        progress(folder,'Worker stopped',state='failed',detail='The analysis worker stopped unexpectedly.')
            except OSError:
                progress(folder,'Worker unavailable',state='failed',detail='The local analysis worker could not be started.')


def research_payload():
    with (ROOT/'phase3d/FINAL_METRICS.csv').open(encoding='utf-8',newline='') as stream:
        rows=[r for r in csv.DictReader(stream) if r['scope']=='all']
    original=ROOT/'phase3d/ANALYSIS_RESULTS.json'
    summary=read(original if original.is_file() else ROOT/'phase3d/PUBLIC_RESEARCH_SUMMARY.json')
    limits=(ROOT/'phase3d/EXPERIMENTAL_LIMITATIONS.md').read_text(encoding='utf-8')
    return {'kind':'frozen_exploratory_pilot','prediction_digest':ARCHIVE_HASH,
            'n_docs':len(summary['case_details']) if 'case_details' in summary else summary['n_docs'],
            'recovery_scope':'All measured required-content recovery opportunities occurred in synthetic fixtures.',
            'formal_status':'The formal independent holdout remains unexecuted.',
            'metrics':rows,'accuracy':summary['verification_accuracy'],
            'layout':summary['layout'],'limitations':[line[2:] for line in limits.splitlines() if line.startswith('- ')],
            'thresholds':{'recovery':.9,'excluded_restoration':.05,'retention':.99,'usable_links':.95,'critical_layout':0}}


def create_app(data_dir=None):
    jobs=Jobs(Path(data_dir or os.environ.get('PAPERPROOF_DATA',APP/'local-data')).resolve())
    extension_id=os.environ.get('PAPERPROOF_EXTENSION_ID','')
    bridge_token=os.environ.get('PAPERPROOF_BRIDGE_TOKEN','')
    extension_origin=f'chrome-extension://{extension_id}' if (
        EXTENSION_ID.fullmatch(extension_id) and re.fullmatch(r'[A-Za-z0-9+/=_-]{32,128}',bridge_token)
    ) else None

    @asynccontextmanager
    async def lifespan(_app):
        jobs.recover_incomplete()
        yield
        jobs.executor.shutdown(wait=True,cancel_futures=False)

    app=FastAPI(title='PaperProof local API',version='0.4.0',lifespan=lifespan,docs_url=None,redoc_url=None)
    app.state.jobs=jobs

    @app.middleware('http')
    async def local_only(request:Request,call_next):
        is_bridge=EXTENSION_ROUTE.fullmatch(request.scope['path']) is not None
        allowed_origin=False
        try:
            hosts=request.headers.getlist('host')
            host=hosts[0] if len(hosts)==1 else ''
            valid_host=(LOOPBACK_HOST.fullmatch(host) is not None or data_dir is not None and host=='testserver')
            if valid_host:
                urlsplit('//'+host).port  # Validate the numeric range before using request.url.
            origin=request.headers.get('origin')
            if is_bridge:
                allowed_origin=(extension_origin is not None and request.headers.getlist('origin')==[extension_origin])
                valid_host &= allowed_origin and host.split(':',1)[0]=='127.0.0.1'
            elif origin:
                parsed=urlsplit(origin)
                valid_host &= parsed.scheme in ('http','https') and parsed.netloc==host and not (parsed.path or parsed.query or parsed.fragment)
            valid_host &= is_bridge or request.headers.get('sec-fetch-site')!='cross-site'
        except ValueError:
            valid_host=False
        if not valid_host:
            return JSONResponse({'detail':'This service accepts same-origin loopback requests only.'},status_code=403)
        if is_bridge:
            bridge_headers={'Access-Control-Allow-Origin':extension_origin,'Cache-Control':'no-store','Vary':'Origin'}
            if request.method=='OPTIONS':
                requested={part.strip().lower() for part in request.headers.get('access-control-request-headers','').split(',') if part.strip()}
                if request.headers.get('access-control-request-method')!='POST' or not requested<={'authorization','content-type'}:
                    return Response(status_code=403,headers=bridge_headers)
                return Response(status_code=204,headers=bridge_headers|{
                    'Access-Control-Allow-Methods':'POST','Access-Control-Allow-Headers':'Authorization, Content-Type',
                    'Access-Control-Allow-Private-Network':'true'})
            authorization=request.headers.getlist('authorization')
            if request.method!='POST' or len(authorization)!=1 or not compare_digest(
                authorization[0].encode(),f'Bearer {bridge_token}'.encode()
            ):
                return JSONResponse({'detail':'PaperProof pairing was refused.'},status_code=401,headers=bridge_headers)
        if request.method=='POST' and (request.url.path=='/api/jobs/url' or request.url.path.endswith(('/policy','/review-status'))):
            length=request.headers.get('content-length','')
            if request.headers.get('transfer-encoding') or not re.fullmatch(r'[0-9]{1,12}',length):
                return JSONResponse({'detail':'A bounded JSON request with Content-Length is required.'},status_code=411)
            if int(length)>JSON_LIMIT:
                return JSONResponse({'detail':'The JSON request exceeds the 48 KB limit.'},status_code=413)
        response=await call_next(request)
        if is_bridge and allowed_origin:
            response.headers.update(bridge_headers)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Content-Security-Policy']=("default-src 'self'; script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; "
            "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'")
        if request.url.path.startswith('/api'):
            response.headers['Cache-Control']='no-store'
        return response

    @app.get('/api/health')
    def health():
        return {'status':'ok','mode':'local'}

    @app.post('/api/extension/export',status_code=202)
    async def approved_export(request:Request):
        length=request.headers.get('content-length','')
        if request.headers.get('transfer-encoding') or not re.fullmatch(r'[0-9]{1,8}',length):
            raise HTTPException(411,'A bounded snapshot with Content-Length is required.')
        if not 0<int(length)<=BRIDGE_LIMIT:
            raise HTTPException(413,'Approved snapshots must be between 1 byte and 2 MB.')
        if request.headers.get('content-type','').split(';',1)[0].lower()!='text/html':
            raise HTTPException(415,'Send the approved inert HTML snapshot.')
        content=bytearray()
        async for block in request.stream():
            if len(content)+len(block)>int(length):
                raise HTTPException(413,'The snapshot exceeded its declared length.')
            content.extend(block)
        if len(content)!=int(length):
            raise HTTPException(422,'The snapshot is incomplete.')
        try:
            snapshot=await run_in_threadpool(upload_snapshot,'approved-snapshot.html',bytes(content))
        except SourceError as error:
            raise source_error(error) from error
        if not snapshot.capture_scope:
            raise HTTPException(422,'Use the approved Chrome extension snapshot.')
        job=await run_in_threadpool(jobs.enqueue,'PaperProof browser export','audit',snapshot=snapshot,
            managed_export=True,audit_pdf_name='paperproof-export.pdf')
        return {'id':job['id'],'state':job['state']}

    @app.post('/api/extension/status/{id}')
    def managed_status(id:str,request:Request):
        if request.headers.get('content-length','0')!='0' or request.headers.get('transfer-encoding'):
            raise HTTPException(413,'The status request does not accept a body.')
        folder=jobs.directory(id)
        if not read(folder/'input.json').get('managed_export'):
            raise HTTPException(404,'Managed export not found.')
        state=read(folder/'state.json')
        result={'state':state['state']}
        if state['state']=='completed':
            report=read(folder/'report.json')
            review=report.get('section_review') or {}
            result.update(match=report['audit']['match']['status'],verified=report['audit']['verification_run'],
                sections=sum(bool(group['issues'] or group['rows']) for group in review.get('sections',())),
                unresolved=review.get('counts',{}).get('unresolved',0))
            findings=folder/'review-status.json'
            result['confirmed']=sum(value=='confirmed' for value in read(findings).values()) if findings.is_file() else 0
            child=next((row for row in jobs.history() if row.get('parent')==id and row['mode']=='candidate'),None)
            if child:
                result.update(recovery=child['state'],candidate=child['id'])
        return result

    @app.get('/api/jobs')
    def list_jobs():
        return jobs.history()

    @app.get('/api/demos')
    def demos():
        return [{'id':key,**value} for key,value in DEMO_INFO.items()]

    @app.post('/api/jobs/demo/{name}',status_code=202)
    def start_demo(name:str):
        if name not in DEMO_INFO:
            raise HTTPException(404,'Demonstration not found.')
        info=DEMO_INFO[name]
        try:
            snapshot=demo_snapshot(name)
        except SourceError as error:
            raise source_error(error) from error
        return jobs.enqueue(info['title'],'demo',source=info['case'],snapshot=snapshot,
                            compare_blanket=True,demo=name)

    @app.post('/api/jobs/url',status_code=202)
    def start_url(payload:URLInput):
        try:
            url=safe_url(payload.url)
        except SourceError as error:
            raise source_error(error) from error
        return jobs.enqueue(urlsplit(url).hostname,'url',url=url)

    @app.post('/api/jobs/file',status_code=202)
    async def start_file(request:Request,name:str):
        if not safe_filename(name):
            raise HTTPException(422,'Use a file name without directory paths.')
        content=bytearray()
        async for block in request.stream():
            if len(content)+len(block)>UPLOAD_LIMIT:
                raise HTTPException(413,'File exceeds the 12 MB upload limit.')
            content.extend(block)
        try:
            snapshot=await run_in_threadpool(upload_snapshot,name,bytes(content))
        except SourceError as error:
            raise source_error(error) from error
        return await run_in_threadpool(jobs.enqueue,name,snapshot.mode,snapshot=snapshot)

    @app.post('/api/jobs/audit',status_code=202)
    async def start_audit(request:Request,name:str,pdf_name:str):
        if not safe_filename(name) or not safe_filename(pdf_name) or Path(pdf_name).suffix.casefold()!='.pdf':
            raise HTTPException(422,'Provide a source filename and one PDF filename without directory paths.')
        split=request.headers.get('x-paperproof-source-bytes','')
        if not re.fullmatch(r'[0-9]{1,9}',split) or not 0<int(split)<=UPLOAD_LIMIT:
            raise HTTPException(422,'The source byte boundary must be between 1 byte and 12 MB.')
        source_size=int(split)
        source_body,pdf_body=bytearray(),bytearray()
        async for block in request.stream():
            source_remaining=max(0,source_size-len(source_body))
            if len(pdf_body)+max(0,len(block)-source_remaining)>PDF_UPLOAD_LIMIT:
                raise HTTPException(413,'PDF exceeds the 18 MB upload limit.')
            source_body.extend(block[:source_remaining])
            pdf_body.extend(block[source_remaining:])
        if len(source_body)!=source_size or b'%PDF-' not in pdf_body[:1024]:
            raise HTTPException(422,'Provide the complete source followed by a PDF.')
        try:
            snapshot=await run_in_threadpool(upload_snapshot,name,bytes(source_body))
        except SourceError as error:
            raise source_error(error) from error
        return await run_in_threadpool(jobs.enqueue,pdf_name,'audit',snapshot=snapshot,
                                       pdf_upload=pdf_body,audit_pdf_name=pdf_name)

    @app.get('/api/jobs/{id}')
    def job(id:str):
        return read(jobs.directory(id)/'state.json')

    @app.post('/api/jobs/{id}/policy',status_code=202)
    def guided(id:str,payload:PolicyInput):
        folder=jobs.directory(id)
        state=read(folder/'state.json')
        if state['state']!='completed':
            raise HTTPException(409,'A completed inventory is required for guided analysis.')
        if not payload.overrides and state['mode']!='audit':
            raise HTTPException(422,'Choose at least one export policy override.')
        report=read(folder/'report.json')
        supported={u['id'] for u in report['units']}
        if any(k not in supported or v not in ('required','excluded') for k,v in payload.overrides.items()):
            raise HTTPException(422,'Overrides must name known source units and assign required or excluded.')
        config=read(folder/'input.json')
        overrides=config.get('overrides',{}) | payload.overrides
        source=Snapshot.load(folder/'source')
        if state['mode']=='audit':
            if not report['audit']['verification_run']:
                raise HTTPException(409,'Pair verification was stopped. Supply a matching source and PDF before changing requirements.')
            original=folder/'pdf'/f"{config['source_id']}__default.pdf"
            return jobs.enqueue(state['title'],'audit',source=config['source_id'],snapshot=source,parent=id,
                                overrides=overrides,pdf_upload=original,audit_pdf_name=config['audit_pdf_name'])
        return jobs.enqueue(state['title'],state['mode'],source=config['source_id'],snapshot=source,parent=id,
                            overrides=overrides,compare_blanket=config.get('compare_blanket',False))

    @app.post('/api/jobs/{id}/candidate',status_code=202)
    def recovery_candidate(id:str):
        folder=jobs.directory(id)
        state=read(folder/'state.json')
        if state['mode']!='audit' or state['state']!='completed':
            raise HTTPException(409,'A completed PDF audit is required before generating a separate candidate.')
        audit=read(folder/'report.json')['audit']
        if audit['match']['status']!='matched':
            raise HTTPException(409,'Generate a separate candidate only after confirming the source and PDF match.')
        config=read(folder/'input.json')
        snapshot=Snapshot.load(folder/'source')
        return jobs.enqueue(f"Candidate for {state['title']}",'candidate',source=config['source_id'],snapshot=snapshot,parent=id,
                            overrides=config.get('overrides'),candidate_for=id)

    @app.get('/api/jobs/{id}/report')
    def report(id:str):
        path=jobs.directory(id)/'report.json'
        if not path.is_file():
            raise HTTPException(404,'The integrity report is unavailable.')
        return read(path)

    @app.get('/api/jobs/{id}/review-status')
    def review_status(id:str):
        path=jobs.directory(id)/'review-status.json'
        return read(path) if path.is_file() else {}

    @app.post('/api/jobs/{id}/review-status')
    def revise_review(id:str,payload:ReviewInput):
        folder=jobs.directory(id)
        report_path=folder/'report.json'
        if not report_path.is_file():
            raise HTTPException(409,'Wait for the PDF audit before marking findings.')
        report=read(report_path)
        summary=report.get('section_review') or (report.get('candidate_audit') or {}).get('section_review') or {}
        if payload.decision not in (None,'reviewed','dismissed','confirmed') or not any(
            section['id']==payload.section and (section['issues'] or section['rows']) for section in summary.get('sections',())
        ):
            raise HTTPException(422,'Choose a flagged section and a valid review decision.')
        path=folder/'review-status.json'
        with jobs.lock:
            decisions=read(path) if path.is_file() else {}
            if payload.decision is None:
                decisions.pop(payload.section,None)
            else:
                decisions[payload.section]=payload.decision
            write(path,decisions)
        return decisions

    @app.get('/api/jobs/{id}/artifact/{asset}')
    def artifact(id:str,asset:str):
        folder=jobs.directory(id)
        if asset in ('report.md','report.json','source.png'):
            path=folder/asset
        elif asset in {f'{arm}.pdf' for arm in ARMS}:
            src=read(folder/'input.json')['source_id']
            path=folder/'pdf'/f'{src}__{asset}'
        else:
            raise HTTPException(404,'This artifact is unavailable.')
        if not path.is_file():
            raise HTTPException(404,'This artifact has not been produced.')
        return FileResponse(path,filename=None if asset.endswith('.png') else f'paperproof-{asset}')

    @app.get('/api/jobs/{id}/pages/{arm}/{page}')
    def render(id:str,arm:str,page:int):
        folder=jobs.directory(id)
        if arm not in ARMS or not 1<=page<=48:
            raise HTTPException(404,'Page unavailable.')
        path=folder/'pages'/arm/f'{page}.png'
        if not path.is_file():
            raise HTTPException(404,'Page unavailable.')
        return FileResponse(path,media_type='image/png')

    @app.get('/api/research')
    def research():
        return research_payload()

    @app.get('/api/research/archive/{demo}/{arm}')
    def archive_demo(demo:str,arm:str):
        if demo not in DEMO_INFO or arm not in ARMS|{'screen'}:
            raise HTTPException(404,'Archived export not found.')
        case=DEMO_INFO[demo]['case']
        path=ROOT/'phase3b/sealed-run/pdf'/f'{case}__{arm}.pdf'
        if not path.is_file():
            raise HTTPException(404,'Archived export is unavailable in this copy.')
        return FileResponse(path,filename=f'archived-{case}-{arm}.pdf')

    @app.get('/api/research/document/{name}')
    def archive_document(name:str):
        files={'metrics.csv':'FINAL_METRICS.csv','report.md':'FINAL_EXPERIMENTAL_REPORT.md',
               'acceptance.md':'ACCEPTANCE_CRITERIA.md','verification.md':'VERIFICATION_ACCURACY.md',
               'tradeoff.png':'figures/02-paired-tradeoff.png'}
        if name not in files:
            raise HTTPException(404,'Frozen research artifact not found.')
        return FileResponse(ROOT/'phase3d'/files[name],filename=None if name.endswith('.png') else f'phase3d-{name}')

    static=APP/'dist'
    if static.is_dir():
        app.mount('/',StaticFiles(directory=static,html=True),name='interface')
    return app

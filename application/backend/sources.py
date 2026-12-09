"""Bounded source admission and public HTTPS capture. Chromium only replays these bytes."""
from dataclasses import dataclass
from hashlib import sha256
from html.parser import HTMLParser
import http.client
import io
import ipaddress
import json
from pathlib import Path, PurePosixPath
import re
import socket
import ssl
import stat
from time import monotonic
from urllib.parse import quote, urldefrag, urljoin, urlsplit
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[2]
HTML_LIMIT = 2_000_000
UPLOAD_LIMIT = 12_000_000
EXPANDED_LIMIT = 18_000_000
ASSET_LIMIT = 3_000_000
ZIP_RATIO_LIMIT = 250
IPV6_TRANSITION_NETWORKS = tuple(map(ipaddress.IPv6Network, ('64:ff9b::/96', '64:ff9b:1::/48', '2002::/16')))
ASSET_TYPES = {'.html':'text/html', '.htm':'text/html', '.css':'text/css',
               '.png':'image/png', '.jpeg':'image/jpeg', '.jpg':'image/jpeg',
               '.webp':'image/webp', '.gif':'image/gif', '.ico':'image/x-icon',
               '.woff':'font/woff', '.woff2':'font/woff2', '.ttf':'font/ttf'}
DEMO_INFO = {
    'disclosure': {'case':'s07','title':'Juneway glass collection','label':'Selective recovery',
                   'detail':'Two required instructions sat inside a closed disclosure.'},
    'tradeoff': {'case':'s09','title':'Hollowtree clinic signpost','label':'Recovery trade-off',
                 'detail':'Whole-page recovery brought back excluded tabs and a device preference.'},
    'overlay': {'case':'s10','title':'Maple Sound delivery docket','label':'Known failure',
                'detail':'A print overlay obscured required text that remained extractable.'},
}
ARCHIVE_HASH = 'e6b4aa9ead62ba92c67acac718f5ca2171a07f643e9c792742abdf6511062fc9'
DEMO_COLLECTION_HASH = '4f9939741bc6d048aa06477dbdba062ede0aa93b8800b499372a27d6166db7ed'


class SourceError(ValueError):
    pass


class PageScan(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = 0
        self.asset_refs = []
        self.has_html = False
        self.local = False
        self.capture_scope = None

    def handle_starttag(self, tag, attrs):
        self.tags += 1
        self.has_html |= tag in {'html','head','body','main','article','section','h1','p','div','table','details','script','style'}
        attrs = dict(attrs)
        if tag=='meta' and attrs.get('name')=='paperproof-capture-v1' and self.capture_scope is None:
            match=re.fullmatch(r'(main|body);open=(\d{1,4});closed=(\d{1,4});hidden=(\d{1,4});unsupported=(\d{1,4})',
                               attrs.get('content') or '',flags=re.ASCII)
            if match:
                scope,*counts=match.groups()
                counts=list(map(int,counts))
                if max(counts)<=6500:
                    self.capture_scope={'region':scope,**dict(zip(('open','closed','hidden','unsupported'),counts))}
        if tag == 'link' and 'stylesheet' in (attrs.get('rel') or '').lower().split():
            self.asset_refs.append(attrs.get('href'))
        if tag == 'img':
            self.asset_refs.append(attrs.get('src'))
        self.local |= any(value and re.match(r'^\s*(?:file|filesystem|smb):',value,re.I)
                          for key,value in attrs.items() if key in {'src','href','action','data','poster','srcset'})


def scan_html(data, *, local_upload=False):
    if not data or len(data) > HTML_LIMIT:
        raise SourceError('The HTML document is empty or exceeds the 2 MB limit.')
    try:
        html = data.decode('utf-8-sig', errors='strict' if local_upload else 'replace')
    except UnicodeDecodeError as error:
        raise SourceError('Save the HTML document as UTF-8 and try again.') from error
    scanner = PageScan()
    scanner.feed(html)
    if not scanner.has_html or '\x00' in html:
        raise SourceError('The input does not contain a supported HTML document.')
    if scanner.tags > 8000:
        raise SourceError('The HTML exceeds the 8,000 element processing limit.')
    if scanner.local:
        raise SourceError('References to local file or filesystem URLs are prohibited.')
    return scanner


def safe_url(value):
    if len(value) > 2000 or any(c.isspace() or ord(c)<32 for c in value) or '\\' in value:
        raise SourceError('Enter a valid public HTTPS URL.')
    try:
        parts = urlsplit(value)
        host = (parts.hostname or '').rstrip('.').encode('idna').decode('ascii').lower()
        port = parts.port
    except (UnicodeError, ValueError) as error:
        raise SourceError('Enter a valid public HTTPS URL.') from error
    if parts.scheme != 'https' or parts.username is not None or parts.password is not None or port not in (None,443):
        raise SourceError('Only public HTTPS URLs on port 443 are supported, without credentials.')
    if not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',host):
        raise SourceError('Use a fully qualified public hostname.')
    if host.endswith(('.local','.localhost','.internal','.lan','.test','.invalid','.home.arpa')):
        raise SourceError('Private-network destinations are prohibited.')
    path = quote(parts.path or '/',safe="/%:@!$&'()*+,;=-._~")
    query = quote(parts.query,safe="/%?:@!$&'()*+,;=-._~")
    return 'https://'+host+path+('?' + query if query else '')


def public_addresses(host):
    try:
        results=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
    except OSError as error:
        raise SourceError('The public hostname could not be resolved.') from error
    addresses=list(dict.fromkeys(result[4][0] for result in results))
    if not addresses:
        raise SourceError('The public hostname did not resolve to an address.')
    for addr in addresses:
        ip=ipaddress.ip_address(addr.split('%',1)[0])
        if (not ip.is_global or ip.is_multicast or ip.is_reserved or
            getattr(ip,'ipv4_mapped',None) is not None or
            ip.version==6 and any(ip in network for network in IPV6_TRANSITION_NETWORKS)):
            raise SourceError('The hostname resolves to a private or special-use address.')
    return addresses


class PinnedConnection(http.client.HTTPSConnection):
    def __init__(self,host,address,timeout):
        super().__init__(host,timeout=timeout,context=ssl.create_default_context())
        self.address=address

    def connect(self):
        stream=socket.create_connection((self.address,443),self.timeout)
        try:
            self.sock=self._context.wrap_socket(stream,server_hostname=self.host)
        except BaseException:
            stream.close()
            raise


def fetch(value,deadline,limit,allowed_host=None):
    current=safe_url(value)
    for _ in range(5):
        parsed=urlsplit(current)
        if allowed_host is not None and parsed.hostname!=allowed_host:
            raise SourceError('A snapshot resource redirected outside its original host.')
        addresses=public_addresses(parsed.hostname)
        remaining=deadline-monotonic()
        if remaining<=0:
            raise SourceError('The capture reached its time limit.')
        connection=PinnedConnection(parsed.hostname,addresses[0],min(remaining,5))
        try:
            connection.request('GET',parsed.path+('?' + parsed.query if parsed.query else ''),
                               headers={'User-Agent':'PaperProof local snapshot/0.4',
                                        'Accept-Encoding':'identity','Connection':'close'})
            response=connection.getresponse()
            if response.status in (301,302,303,307,308):
                target=response.getheader('Location')
                if not target:
                    raise SourceError('The server returned a redirect without a location.')
                current=safe_url(urljoin(current,target))
                continue
            if response.status!=200:
                raise SourceError(f'The public server returned HTTP {response.status}.')
            if (response.getheader('Content-Encoding') or 'identity').lower()!='identity':
                raise SourceError('The public server did not supply an uncompressed capture.')
            size=response.getheader('Content-Length')
            if size and size.isdecimal() and int(size)>limit:
                raise SourceError('A public response exceeded the capture byte limit.')
            data=bytearray()
            while len(data)<=limit:
                if monotonic()>deadline:
                    raise SourceError('The capture reached its time limit.')
                chunk=response.read1(min(65536,limit-len(data)+1))
                if not chunk:
                    break
                data.extend(chunk)
            if len(data)>limit:
                raise SourceError('A public response exceeded the capture byte limit.')
            return current,bytes(data),response.getheader('Content-Type','').strip()
        except (OSError,http.client.HTTPException) as error:
            raise SourceError('Unable to download this public HTTPS resource within the capture limit.') from error
        finally:
            connection.close()
    raise SourceError('The public webpage exceeded the redirect limit.')


@dataclass
class Snapshot:
    url: str
    resources: dict
    mode: str
    notes: list
    trusted_demo: bool=False
    omitted_resources: int=0
    capture_scope: dict|None=None

    def engine_source(self,id):
        return {'id':id,'kind':'synthetic' if self.trusted_demo else 'public_snapshot',
                'url':self.url,'sources':self.resources}

    def save(self,directory):
        directory.mkdir(exist_ok=False)
        records=[]
        for index,(url,(data,mime)) in enumerate(self.resources.items()):
            file=f'{index:03}.asset'
            (directory/file).write_bytes(data)
            records.append({'url':url,'file':file,'mime':mime,'sha256':sha256(data).hexdigest()})
        (directory/'manifest.json').write_text(json.dumps({'url':self.url,'mode':self.mode,'notes':self.notes,
            'trusted_demo':self.trusted_demo,'omitted_resources':self.omitted_resources,
            'capture_scope':self.capture_scope,'resources':records},indent=2)+'\n',encoding='utf-8')

    @classmethod
    def load(cls,directory):
        record=json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
        resources={}
        for asset in record['resources']:
            if not re.fullmatch(r'\d{3}\.asset',asset['file']):
                raise SourceError('A stored snapshot has an invalid resource name.')
            data=(directory/asset['file']).read_bytes()
            if sha256(data).hexdigest()!=asset['sha256']:
                raise SourceError('A stored snapshot resource changed.')
            resources[asset['url']]=(data,asset['mime'])
        return cls(record['url'],resources,record['mode'],record['notes'],record['trusted_demo'],
                   record.get('omitted_resources',0),record.get('capture_scope'))


def public_snapshot(url):
    deadline=monotonic()+22
    final,data,mime=fetch(url,deadline,HTML_LIMIT)
    if mime.split(';',1)[0].lower()!='text/html':
        raise SourceError('The address did not return an HTML webpage.')
    scanner=scan_html(data)
    resources={final:(data,mime)}
    host=urlsplit(final).hostname
    bytes_left=5_000_000-len(data)
    refs={}
    skipped=0
    for ref in filter(None,scanner.asset_refs):
        try:
            refs[urldefrag(urljoin(final,ref)).url]=None
        except ValueError:
            skipped+=1
    refs=list(refs)
    for ref in refs[:12]:
        try:
            if urlsplit(ref).hostname!=host or bytes_left<1000 or monotonic()>=deadline:
                skipped+=1
                continue
            _,data,mime=fetch(ref,deadline,min(ASSET_LIMIT,bytes_left),allowed_host=host)
            m=mime.split(';',1)[0].lower()
            if m in set(ASSET_TYPES.values())-{'text/html'}:
                resources[ref]=(data,mime)
                bytes_left-=len(data)
            else:
                skipped+=1
        except (SourceError, ValueError):
            skipped+=1
    omitted=skipped+max(0,len(refs)-12)
    notes=['Offline replay of public HTML and bounded same-host styles/images. Scripts were disabled.',
           f'{len(resources)-1} linked resources captured; {omitted} listed resources omitted.']
    return Snapshot(final,resources,'url',notes,omitted_resources=omitted)


def archive_assets(payload):
    try:
        with ZipFile(io.BytesIO(payload)) as archive:
            entries=archive.infolist()
            if len(entries)>110 or sum(e.file_size for e in entries)>EXPANDED_LIMIT:
                raise SourceError('The ZIP exceeds the entry or expanded-size limit.')
            files={}
            folded=set()
            for entry in entries:
                name=entry.filename.rstrip('/')
                path=PurePosixPath(name)
                if (not name or not re.fullmatch(r'[A-Za-z0-9_. /-]+',name) or
                    any(p in ('','.','..') for p in name.split('/')) or
                    stat.S_ISLNK(entry.external_attr >> 16) or entry.flag_bits&1):
                    raise SourceError('The ZIP contains an unsafe, linked or encrypted path.')
                if entry.is_dir():
                    continue
                if name.casefold() in folded:
                    raise SourceError('The ZIP contains duplicate paths.')
                folded.add(name.casefold())
                if path.suffix.lower() in ASSET_TYPES or name=='collection.json':
                    if entry.file_size>ASSET_LIMIT:
                        raise SourceError('A ZIP resource exceeds the 3 MB limit.')
                    if entry.file_size>128_000 and entry.file_size>ZIP_RATIO_LIMIT*entry.compress_size:
                        raise SourceError('A ZIP resource exceeds the allowed compression ratio.')
                    with archive.open(entry) as stream:
                        data=stream.read(ASSET_LIMIT+1)
                    if len(data)>ASSET_LIMIT:
                        raise SourceError('A ZIP resource exceeds the 3 MB limit.')
                    files[name]=data
            return files
    except (BadZipFile,RuntimeError,NotImplementedError,OSError) as error:
        raise SourceError('The snapshot needs to be a readable, unencrypted ZIP archive.') from error


def upload_snapshot(name,payload):
    ext=Path(name).suffix.lower()
    if ext in ('.html','.htm'):
        scan=scan_html(payload,local_upload=True)
        url='https://upload.paperproof.invalid/document.html'
        return Snapshot(url,{url:(payload,'text/html; charset=utf-8')},'html',
                        ['Standalone HTML. External resources and scripts were disabled.'],capture_scope=scan.capture_scope)
    if ext!='.zip':
        raise SourceError('Choose a UTF-8 HTML file or a saved webpage ZIP. PDF and MHTML uploads are unsupported.')
    files=archive_assets(payload)
    resources={}
    if 'collection.json' in files:
        try:
            collection=json.loads(files['collection.json'])
            if collection['schema']!='paperproof.source-collection.v1' or len(collection['cases'])!=1:
                raise SourceError('Upload a single source case in a PaperProof snapshot ZIP.')
            case=collection['cases'][0]
            url=case['url']
            for item in case['resources']:
                path=item['path']
                asset_url=item['url']
                data=files[path]
                ext=PurePosixPath(path).suffix.lower()
                if (ext not in ASSET_TYPES or not re.match(r'^https?://[^/]+',asset_url)
                        or urlsplit(asset_url).username is not None
                        or asset_url in resources or sha256(data).hexdigest()!=item['sha256']):
                    raise SourceError('A snapshot resource has an invalid URL, type or digest.')
                resources[asset_url]=(data,ASSET_TYPES[ext])
        except (ValueError, KeyError, TypeError, IndexError) as error:
            if isinstance(error,SourceError):
                raise
            raise SourceError('The snapshot collection manifest is malformed.') from error
    else:
        pages=[f for f in files if PurePosixPath(f).suffix.lower() in ('.htm','.html')]
        entries=[f for f in pages if PurePosixPath(f).name.lower() in ('index.htm','index.html')]
        if len(pages)!=1 and len(entries)!=1:
            raise SourceError('The ZIP needs one HTML document or one unambiguous index.html.')
        prefix='https://snapshot.paperproof.invalid/'
        url=prefix+quote((entries or pages)[0])
        resources={prefix+quote(f):(data,ASSET_TYPES[PurePosixPath(f).suffix.lower()])
                   for f,data in files.items()}
    if url not in resources or resources[url][1]!='text/html':
        raise SourceError('The snapshot entry point is not an included HTML document.')
    scan=scan_html(resources[url][0],local_upload=False)
    return Snapshot(url,resources,'snapshot',['Offline ZIP replay. Uploaded scripts and live network access were disabled.'],
                    capture_scope=scan.capture_scope)


def demo_snapshot(name):
    case=DEMO_INFO[name]['case']
    input_root=ROOT/'Engine_Input'
    exact=(input_root/'collection.json').read_bytes()
    if sha256(exact).hexdigest()!=DEMO_COLLECTION_HASH:
        raise SourceError('The archived demonstration collection did not match its frozen digest.')
    manifest=json.loads(exact)
    record=next(x for x in manifest['cases'] if x['id']==case)
    resources={}
    for item in record['resources']:
        data=(input_root/item['path']).read_bytes()
        if sha256(data).hexdigest()!=item['sha256']:
            raise SourceError('The archived demonstration source did not match its recorded digest.')
        resources[item['url']]=(data,item['mime'])
    return Snapshot(record['url'],resources,'demo',
                    ['New execution using the archived synthetic source. Archived outcomes are shown separately.'],True)

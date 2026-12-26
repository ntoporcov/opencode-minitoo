import fcntl, json, os, select, struct, subprocess, sys, time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import zstandard as zstd
import base64, io, tempfile, zlib, re

os.umask(0o077)
root = Path(__file__).resolve().parent
os.chdir(root)
colors = dict(ASK='#f5a742', RUN='#5c9cf5', DONE='#7fd88f', ERR='#e06c75', STOP='#9d7cd8', IDLE='#aaaaaa')
ink = '#0a0a0a'
palette = dict(pink='#f28cb2',purple='#bc92ff',orange='#ffa563',cyan='#55d5e0',blue='#699ff5',green='#82d897',red='#f08080',yellow='#ffd572')
projects = {}

def load_projects():
    # A pipe can truncate large CLI responses containing base64 artwork.
    cli=os.getenv('MINITOO_CLI','opencode')
    with tempfile.TemporaryFile(dir=root) as out:
        subprocess.run([cli,'api','get','/api/project'],stdout=out,check=True,timeout=8)
        out.seek(0)
        entries=json.load(out)
    result={}
    for p in entries:
        icon=p.get('icon') or {}
        image=None
        for src in (icon.get('override'),icon.get('url')):
            if not src or not src.startswith('data:image/') or len(src)>6000000: continue
            try:
                with Image.open(io.BytesIO(base64.b64decode(src.split(',',1)[1]))) as original:
                    if max(original.size)>4096: continue
                    original.thumbnail((13,13),Image.Resampling.LANCZOS)
                    image=original.convert('RGBA')
                    break
            except (ValueError,IndexError,OSError,Image.DecompressionBombError): pass
        path=Path(p.get('canonical') or '.')
        name=p.get('name') or ('Home' if path==Path.home() else path.name)
        result[p['id']]=(name,icon.get('color'),image)
    return result
fonts = {s:ImageFont.truetype('/System/Library/Fonts/Menlo.ttc',s,index=1) for s in [10,11,12,16]}

def draw(state, i):
    im = Image.new('RGB',(160,128),ink)
    d = ImageDraw.Draw(im)
    rows = state['rows']
    def text(x,y,label,size=11,color='white'):
        d.text((x,y),label,font=fonts[size],fill=color,anchor='lt')
    def fit(label,size,width):
        if fonts[size].getlength(label)<=width: return label
        while label and fonts[size].getlength(label+'…')>width: label=label[:-1]
        return label.rstrip()+'…'
    y=3+int(i in (3,4,5))
    d.rectangle((5,y,16,y+12),'#eeeeee')
    d.rectangle((8,y+3,13,y+9),'#545454')
    d.rectangle((8,y+3,13,y+5),ink)
    text(21,5,'AGENTS',12)
    text(89,6,f"{min(99,state['running'])} RUN",10,colors['RUN'] if state['running'] else '#999999')
    text(121,6,f"{min(99,state['waiting'])} ASK",10,colors['ASK'] if state['waiting'] else '#999999')
    for n,r in enumerate(rows[:3]):
        top=20+36*n
        color=colors[r['status']]
        d.rectangle((2,top,157,top+33),'#262626' if n==0 else '#171717')
        text(6,top+4,fit(r['title'],12,148),12,'#f5f5f5')
        key=r.get('projectID','')
        name,tint,icon=projects.get(key,(None,None,None))
        name=' '.join((name or r.get('folder') or 'Global').split())
        if icon:
            im.paste(icon,(6,top+18),icon)
        else:
            fallback=list(palette.values())[zlib.crc32((key or name).encode())%len(palette)]
            dot=tint if re.fullmatch('#[0-9a-fA-F]{6}',tint or '') else palette.get(tint,fallback)
            d.ellipse((8,top+20,16,top+28),dot)
        text(23,top+20,fit(name,11,96),11,'#bcbcbc')
        d.text((153,top+20),r['status'],font=fonts[11],fill=color,anchor='rt')
    if not rows: text(12,64,'No recent sessions',12,'#abc3ec')
    return im

def encode(frames):
    data=zstd.ZstdCompressor(compression_params=zstd.ZstdCompressionParameters.from_level(4,window_log=17)).compress(b''.join(im.tobytes() for im in frames))
    payload=struct.pack('>BBHBBI',0x25,len(frames),180,8,10,len(data))+data
    def packet(body):
        msg=struct.pack('<HB',len(body)+3,0x8b)+body
        frame=b'\x01'+msg+struct.pack('<HB',sum(msg)&65535,2)
        return struct.pack('<H',len(frame))+frame
    total=struct.pack('<I',len(payload))
    return packet(b'\0'+total)+b''.join(packet(b'\1'+total+struct.pack('<H',j//256)+payload[j:j+256]) for j in range(0,len(payload),256))

def response(p,key):
    if not select.select([p.stdout],[],[],10)[0]: raise TimeoutError('Bluetooth timeout')
    msg=json.loads(p.stdout.readline())
    if not msg.get(key): raise RuntimeError(msg['message'])
    return msg

def choose_device(address, devices):
    if not address:
        if len(devices)!=1:
            raise RuntimeError('Pair one MiniToo or configure its address. Run npm run devices.')
        address=devices[0]
    address=address.strip().upper().replace('-',':')
    if not re.fullmatch(r'(?:[A-F0-9]{2}:){5}[A-F0-9]{2}',address):
        raise ValueError('Invalid Bluetooth address')
    return address

def main():
    lock=open('.lock','a')
    try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: return
    print('ready',flush=True)
    p=last=None
    retry=refresh=0
    try:
        for line in sys.stdin:
            if Path('paused').exists():
                if p: p.kill(); p.wait(); p=None
                last=None
                continue
            if p and p.poll() is not None: p=last=None
            if time.time()>=refresh:
                try:
                    projects.update(load_projects())
                    refresh=time.time()+300
                    last=None
                except (OSError, ValueError, subprocess.SubprocessError): refresh=time.time()+60
            if line==last or time.time()<retry: continue
            state=json.loads(line)
            frames=[draw(state,i) for i in range(8)]
            frames[0].resize((640,512),Image.Resampling.NEAREST).save('preview.png')
            Path('frame.bin').write_bytes(encode(frames))
            try:
                if not p:
                    address=os.getenv('MINITOO_ADDRESS')
                    devices=[] if address else subprocess.check_output(['./send','--list'],text=True,timeout=10).splitlines()
                    p=subprocess.Popen(['./send',choose_device(address,devices),'1'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
                    response(p,'ready')
                print(root/'frame.bin',file=p.stdin,flush=True)
                result=response(p,'ok')
                last=line
            except Exception as e:
                if p: p.kill(); p.wait(); p=None
                last=None
                retry=time.time()+30
                result={'error':str(e)}
            Path('status.json').write_text(json.dumps(dict(result,time=time.time())))
    finally:
        if p: p.stdin.close(); p.wait(timeout=5)

if __name__=='__main__':
    if '--preview' in sys.argv:
        sample={'running':1,'waiting':1,'rows':[
            dict(title='Review permissions',folder='atlas',projectID='atlas',status='ASK'),
            dict(title='Build search index',folder='lighthouse',projectID='lighthouse',status='RUN'),
            dict(title='Ship dark mode',folder='orbit',projectID='orbit',status='DONE')]}
        draw(sample,0).resize((640,512),Image.Resampling.NEAREST).save('sample.png')
    else: main()

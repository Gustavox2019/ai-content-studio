import streamlit as st
import sqlite3, json, os, pathlib, subprocess, shutil, base64, uuid
import requests
import tempfile
import hmac
from dotenv import load_dotenv
load_dotenv()
st.set_page_config(page_title='AI Content Studio',page_icon='🎬',layout='wide')
try:
    password=st.secrets.get('STUDIO_PASSWORD','')
except Exception:
    password=os.getenv('STUDIO_PASSWORD','')
if not password:
    st.error('Configura STUDIO_PASSWORD en los secretos del servidor.'); st.stop()
if not st.session_state.get('authenticated'):
    entered=st.text_input('Contraseña de acceso',type='password')
    if st.button('Entrar'):
        if hmac.compare_digest(entered,password):
            st.session_state.authenticated=True; st.rerun()
        else: st.error('Contraseña incorrecta')
    st.stop()
if 'workspace' not in st.session_state:
    st.session_state.workspace=tempfile.TemporaryDirectory(prefix='studio_')
ROOT=pathlib.Path(st.session_state.workspace.name)
DATA=ROOT/'proyectos'; DATA.mkdir(exist_ok=True)
DB=ROOT/'studio.db'
def db():
    c=sqlite3.connect(DB); c.execute('CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, name TEXT, kind TEXT)'); return c
def post(url, headers, payload):
    r=requests.post(url,headers=headers,json=payload,timeout=180); r.raise_for_status(); return r
def key(name):
    v=os.getenv(name,'')
    if not v:
        try: v=st.secrets.get(name,'')
        except Exception: pass
    if not v: raise ValueError('Configura '+name+' en Secrets')
    return v
def chat(prompt,provider):
    if provider=='Claude':
        return post('https://api.anthropic.com/v1/messages',{'x-api-key':key('ANTHROPIC_API_KEY'),'anthropic-version':'2023-06-01'},{'model':key('ANTHROPIC_MODEL'),'max_tokens':4096,'messages':[{'role':'user','content':prompt}]}).json()['content'][0]['text']
    config={'ChatGPT':('https://api.openai.com/v1','OPENAI'),'Gemini':('https://generativelanguage.googleapis.com/v1beta/openai','GEMINI'),'Grok':('https://api.x.ai/v1','XAI')}
    url,p=config[provider]
    return post(url+'/chat/completions',{'Authorization':'Bearer '+key(p+'_API_KEY')},{'model':key(p+'_MODEL'),'messages':[{'role':'user','content':prompt}]}).json()['choices'][0]['message']['content']
def voice(text,path):
    r=post('https://api.elevenlabs.io/v1/text-to-speech/'+key('ELEVEN_VOICE_ID'),{'xi-api-key':key('ELEVEN_API_KEY'),'Accept':'audio/mpeg'},{'text':text,'model_id':'eleven_multilingual_v2'}); path.write_bytes(r.content)
def picture(prompt,path):
    r=post('https://api.openai.com/v1/images/generations',{'Authorization':'Bearer '+key('OPENAI_API_KEY')},{'model':key('OPENAI_IMAGE_MODEL'),'prompt':prompt,'size':'1536x1024','n':1}).json()['data'][0]
    if 'b64_json' in r: path.write_bytes(base64.b64decode(r['b64_json']))
    else:
        q=requests.get(r['url'],timeout=120); q.raise_for_status(); path.write_bytes(q.content)
def ff(*args):
    subprocess.run(['ffmpeg','-y','-loglevel','error',*map(str,args)],check=True,capture_output=True)
def render(folder,scenes,vertical):
    if not shutil.which('ffmpeg'): raise ValueError('Instala FFmpeg y agrégalo al PATH')
    w,h=(720,1280) if vertical else (1280,720)
    clips=[]
    for i,s in enumerate(scenes):
        img=folder/f'{i}.png'; audio=folder/f'{i}.mp3'; clip=folder/f'{i}.mp4'
        if not img.exists() or not audio.exists(): raise ValueError(f'Faltan recursos de escena {i+1}')
        ff('-loop','1','-i',img,'-i',audio,'-vf',f'scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1','-c:v','libx264','-pix_fmt','yuv420p','-r','30','-c:a','aac','-ar','48000','-ac','2','-shortest',clip); clips.append(clip)
    listing=folder/'concat.txt'; listing.write_text('\n'.join(f"file '{p.name}'" for p in clips),encoding='utf-8'); ff('-f','concat','-safe','0','-i',listing,'-c','copy',folder/'final.mp4')
st.title('AI Content Studio'); st.caption('Producción en la nube · revisión humana antes de publicar')
st.warning('Los proyectos son temporales: descarga tus archivos antes de cerrar o reiniciar la sesión.')
with st.sidebar:
    name=st.text_input('Nombre del proyecto'); kind=st.radio('Estudio',['YouTube','Anime / furry'])
    if st.button('Crear proyecto') and name.strip():
        with db() as c: c.execute('INSERT INTO projects VALUES (?,?,?)',(uuid.uuid4().hex,name,kind))
    with db() as c: projects=c.execute('SELECT * FROM projects ORDER BY rowid DESC').fetchall()
    provider=st.selectbox('IA de guion',['ChatGPT','Claude','Gemini','Grok'])
if not projects: st.info('Crea un proyecto en la barra lateral.'); st.stop()
pid=st.selectbox('Proyecto', [p[0] for p in projects],format_func=lambda x:next(p[1]+' · '+p[2] for p in projects if p[0]==x))
folder=DATA/pid; folder.mkdir(exist_ok=True); script=folder/'scenes.json'; kind=next(p[2] for p in projects if p[0]==pid)
idea=st.text_area('Tema, estilo y descripción de personajes adultos (contenido no explícito)',key=pid+'idea'); count=st.slider('Escenas',1,15,4); vertical=st.checkbox('Formato vertical 9:16')
if st.button('Generar guion (API de pago)'):
    try:
        with st.spinner('Generando...'):
            raw=chat(f'Crea {count} escenas para {kind}. Tema: {idea}. Contenido original no explícito. Devuelve solo JSON array de objetos con narration (español) y image_prompt (descripción visual consistente).',provider)
            data=json.loads(raw.strip().removeprefix('```json').removeprefix('```').removesuffix('```').strip()); assert isinstance(data,list) and data and all(isinstance(x,dict) and isinstance(x.get('narration'),str) and isinstance(x.get('image_prompt'),str) for x in data); script.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    except Exception as e: st.error(str(e))
raw=st.text_area('Guion editable (JSON)',value=script.read_text(encoding='utf-8') if script.exists() else '[{"narration":"Hola", "image_prompt":"Paisaje fantástico"}]',height=250,key=pid+str(script.stat().st_mtime if script.exists() else 0))
try:
    scenes=json.loads(raw); assert isinstance(scenes,list) and scenes and all(isinstance(s,dict) and isinstance(s.get('narration'),str) and isinstance(s.get('image_prompt'),str) for s in scenes)
except Exception: st.warning('JSON inválido. Usa una lista de escenas con narration e image_prompt.'); st.stop()
st.download_button('Descargar guion JSON',raw,'guion.json')
if st.button('Guardar guion'): script.write_text(json.dumps(scenes,ensure_ascii=False,indent=2),encoding='utf-8')
for i,s in enumerate(scenes):
    with st.expander(f'Escena {i+1}: {s["narration"][:65]}'):
        st.write(s['image_prompt']); a,b=st.columns(2)
        with a:
            upload=st.file_uploader('Imagen PNG',type=['png'],key=f'{pid}img{i}')
            if upload: (folder/f'{i}.png').write_bytes(upload.getvalue())
            if st.button('Generar imagen (API de pago)',key=f'{pid}gen{i}'):
                try: picture(s['image_prompt'],folder/f'{i}.png')
                except Exception as e: st.error(str(e))
            if (folder/f'{i}.png').exists(): st.image(str(folder/f'{i}.png'))
        with b:
            upload=st.file_uploader('Audio MP3',type=['mp3'],key=f'{pid}aud{i}')
            if upload: (folder/f'{i}.mp3').write_bytes(upload.getvalue())
            if st.button('Generar voz (API de pago)',key=f'{pid}voice{i}'):
                try: voice(s['narration'],folder/f'{i}.mp3')
                except Exception as e: st.error(str(e))
            if (folder/f'{i}.mp3').exists(): st.audio(str(folder/f'{i}.mp3'))
if st.button('Montar video MP4'):
    try:
        with st.spinner('Renderizando...'): render(folder,scenes,vertical)
    except Exception as e: st.error(str(e))
if (folder/'final.mp4').exists():
    st.video(str(folder/'final.mp4')); st.download_button('Descargar MP4',(folder/'final.mp4').read_bytes(),'video.mp4')

import asyncio, os, sqlite3, logging
from datetime import datetime, timezone
from typing import Any
import aiohttp
import discord
from discord.ext import tasks
from aiohttp import web

logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(message)s')
log = logging.getLogger('samp-monitor')

TOKEN = os.getenv('DISCORD_TOKEN','').strip()
CHANNEL_ID = int(os.getenv('CHANNEL_ID','0'))
CHECK_INTERVAL = int(os.getenv('CHECK_INTERVAL','300'))
API_URL = os.getenv('SAMONITOR_API_URL','http://sam.markski.ar/api/GetFilteredServers?show_empty=1')
DB = os.getenv('DATABASE_PATH','servers.sqlite3')
PORT = int(os.getenv('PORT','8000'))

if not TOKEN: raise RuntimeError('DISCORD_TOKEN is missing')
if not CHANNEL_ID: raise RuntimeError('CHANNEL_ID is missing')

def db():
    c=sqlite3.connect(DB)
    c.execute('''CREATE TABLE IF NOT EXISTS servers (ip_addr TEXT PRIMARY KEY, first_seen TEXT NOT NULL, name TEXT, game_mode TEXT, players_online INTEGER, max_players INTEGER, version TEXT, language TEXT, website TEXT)''')
    c.commit(); return c

def info(s):
    return {'ip_addr':str(s.get('ipAddr') or '').strip().lower(),'name':str(s.get('name') or 'Unknown'),'game_mode':str(s.get('gameMode') or 'Unknown'),'players_online':int(s.get('playersOnline') or 0),'max_players':int(s.get('maxPlayers') or 0),'version':str(s.get('version') or 'Unknown'),'language':str(s.get('language') or 'Unknown'),'website':str(s.get('website') or '').strip()}

def known(ip):
    with db() as c: return c.execute('SELECT 1 FROM servers WHERE ip_addr=?',(ip,)).fetchone() is not None

def save(x):
    with db() as c:
        c.execute('INSERT OR IGNORE INTO servers VALUES (?,?,?,?,?,?,?,?,?)',(x['ip_addr'],datetime.now(timezone.utc).isoformat(),x['name'],x['game_mode'],x['players_online'],x['max_players'],x['version'],x['language'],x['website']))
        c.commit()

async def fetch(session):
    async with session.get(API_URL,timeout=30) as r:
        r.raise_for_status(); data=await r.json(content_type=None)
    if isinstance(data,dict):
        for k in ('servers','data','result','items'):
            if isinstance(data.get(k),list): return data[k]
        return []
    return data if isinstance(data,list) else []

def embed(x):
    e=discord.Embed(title='🆕 NEW SA-MP SERVER',description=f"**{x['name']}**",color=discord.Color.green(),timestamp=datetime.now(timezone.utc))
    e.add_field(name='IP',value=f"`{x['ip_addr']}`",inline=False)
    e.add_field(name='Players',value=f"`{x['players_online']}/{x['max_players']}`",inline=True)
    e.add_field(name='Gamemode',value=f"`{x['game_mode']}`",inline=True)
    e.add_field(name='Version',value=f"`{x['version']}`",inline=True)
    e.add_field(name='Language',value=f"`{x['language']}`",inline=True)
    if x['website'] and x['website'].lower() not in ('unknown','0'):
        w=x['website'] if x['website'].startswith(('http://','https://')) else 'https://'+x['website']
        e.add_field(name='Website',value=w,inline=False)
    e.set_footer(text='GTAMods.ro SA-MP Monitor'); return e

class Client(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.none()); self.session=None; self.initialized=False
    async def setup_hook(self):
        db(); self.session=aiohttp.ClientSession(headers={'User-Agent':'GTAMods-SAMP-Discord-Monitor/1.0'}); self.loop.start()
    async def close(self):
        self.loop.cancel()
        if self.session: await self.session.close()
        await super().close()
    async def on_ready(self): log.info('Logged in as %s (%s)',self.user,self.user.id)
    @tasks.loop(seconds=CHECK_INTERVAL)
    async def loop(self):
        try:
            raw=await fetch(self.session); current={}
            for s in raw:
                x=info(s)
                if x['ip_addr']: current[x['ip_addr']]=x
            if not self.initialized:
                for x in current.values(): save(x)
                self.initialized=True; log.info('Initial baseline: %d servers',len(current)); return
            ch=self.get_channel(CHANNEL_ID) or await self.fetch_channel(CHANNEL_ID)
            for ip,x in current.items():
                if not known(ip):
                    save(x); await ch.send(embed=embed(x)); await asyncio.sleep(1)
            log.info('Scan complete: %d servers',len(current))
        except Exception: log.exception('Scan failed')
    @loop.before_loop
    async def before(self): await self.wait_until_ready()

async def main():
    app=web.Application(); app.router.add_get('/',lambda r:web.json_response({'status':'ok'})); app.router.add_get('/health',lambda r:web.json_response({'status':'ok'}))
    runner=web.AppRunner(app); await runner.setup(); await web.TCPSite(runner,'0.0.0.0',PORT).start(); log.info('HTTP health on %s',PORT)
    c=Client(); await c.start(TOKEN)

if __name__=='__main__': asyncio.run(main())

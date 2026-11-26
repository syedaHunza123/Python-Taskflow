import os, sqlite3, hashlib, hmac, base64, json, time, secrets
from datetime import date, timedelta
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import BaseModel, Field

ROOT=Path(__file__).resolve().parent.parent
DB=os.getenv('TASKFLOW_DB', str(ROOT/'taskflow.db'))
SECRET=os.getenv('TASKFLOW_SECRET','taskflow-dev-secret-change-me')
app=FastAPI(title='TaskFlow API')
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_credentials=True, allow_methods=['*'], allow_headers=['*'])

def db():
    con=sqlite3.connect(DB); con.row_factory=sqlite3.Row; return con

def hash_pw(p):
    salt=secrets.token_bytes(16); digest=hashlib.pbkdf2_hmac('sha256',p.encode(),salt,120000); return base64.b64encode(salt+digest).decode()
def verify_pw(p,stored):
    raw=base64.b64decode(stored); return hmac.compare_digest(hashlib.pbkdf2_hmac('sha256',p.encode(),raw[:16],120000),raw[16:])
def jwt_encode(payload):
    header={'alg':'HS256','typ':'JWT'}; body={**payload,'exp':int(time.time())+86400}
    enc=lambda x: base64.urlsafe_b64encode(json.dumps(x,separators=(',',':')).encode()).rstrip(b'=').decode()
    a,b=enc(header),enc(body); sig=base64.urlsafe_b64encode(hmac.new(SECRET.encode(),f'{a}.{b}'.encode(),hashlib.sha256).digest()).rstrip(b'=').decode(); return f'{a}.{b}.{sig}'
def jwt_decode(token):
    try:
        a,b,s=token.split('.'); expected=base64.urlsafe_b64encode(hmac.new(SECRET.encode(),f'{a}.{b}'.encode(),hashlib.sha256).digest()).rstrip(b'=').decode()
        if not hmac.compare_digest(s,expected): raise ValueError()
        data=json.loads(base64.urlsafe_b64decode(b+'='*((4-len(b)%4)%4))); 
        if data['exp']<time.time(): raise ValueError()
        return data
    except Exception: raise HTTPException(401,'Invalid or expired session')

def current(authorization: Optional[str]=Header(None)):
    if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401,'Please sign in')
    return jwt_decode(authorization[7:])

def init_db():
    con=db(); cur=con.cursor(); cur.executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,description TEXT DEFAULT '',start_date TEXT,end_date TEXT,color TEXT DEFAULT '#5b5ce2',owner_id INTEGER,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS members(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,email TEXT NOT NULL UNIQUE,role TEXT DEFAULT 'Member',avatar TEXT DEFAULT '');
    CREATE TABLE IF NOT EXISTS project_members(project_id INTEGER,member_id INTEGER,PRIMARY KEY(project_id,member_id));
    CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,description TEXT DEFAULT '',status TEXT DEFAULT 'To Do',priority TEXT DEFAULT 'Medium',deadline TEXT,project_id INTEGER,assignee_id INTEGER,created_at TEXT DEFAULT CURRENT_TIMESTAMP,completed_at TEXT);
    CREATE TABLE IF NOT EXISTS activities(id INTEGER PRIMARY KEY AUTOINCREMENT,text TEXT NOT NULL,kind TEXT DEFAULT 'update',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    ''');
    if not cur.execute('SELECT 1 FROM users LIMIT 1').fetchone():
        cur.execute('INSERT INTO users(name,email,password) VALUES (?,?,?)',('Demo User','demo@taskflow.app',hash_pw('demo1234')))
        members=[('Jordan Lee','jordan@taskflow.app','Product designer'),('Maya Patel','maya@taskflow.app','Frontend engineer'),('Noah Williams','noah@taskflow.app','Product manager'),('Sofia Chen','sofia@taskflow.app','QA lead')]
        cur.executemany('INSERT INTO members(name,email,role) VALUES (?,?,?)',members)
        cur.execute('INSERT INTO projects(name,description,start_date,end_date,color,owner_id) VALUES (?,?,?,?,?,1)',('Website relaunch','A sharper marketing site and a faster onboarding path.','2026-11-01','2026-12-18','#5b5ce2')); cur.execute('INSERT INTO projects(name,description,start_date,end_date,color,owner_id) VALUES (?,?,?,?,?,1)',('Mobile app v2','Polish navigation and ship the new workspace experience.','2026-10-20','2027-01-10','#8b5cf6'))
        tasks=[('Finalize homepage copy','In Progress','High','2026-11-28',1,3),('Build responsive navigation','Completed','Urgent','2026-11-25',1,2),('QA onboarding checklist','Review','Medium','2026-12-02',1,4),('Map mobile empty states','To Do','Low','2026-12-08',2,1),('Review analytics events','In Progress','Medium','2026-12-05',2,3),('Prepare launch notes','To Do','High','2026-12-12',1,3)]
        cur.executemany('INSERT INTO tasks(title,status,priority,deadline,project_id,assignee_id) VALUES (?,?,?,?,?,?)',tasks)
        cur.execute("UPDATE tasks SET completed_at=date('now') WHERE status='Completed'")
        cur.executemany('INSERT INTO project_members(project_id,member_id) VALUES (?,?)',[(1,1),(1,2),(1,3),(1,4),(2,1),(2,3)])
        cur.executemany('INSERT INTO activities(text,kind) VALUES (?,?)',[('Maya completed “Build responsive navigation”','success'),('Noah moved “Finalize homepage copy” to In Progress','update'),('Jordan joined the Website relaunch project','team'),('Project “Mobile app v2” was created','project')])
    cur.execute("UPDATE tasks SET completed_at=date('now') WHERE status='Completed' AND completed_at IS NULL")
    con.commit(); con.close()
init_db()

class AuthIn(BaseModel): name: str=''; email: str; password: str
class ProjectIn(BaseModel): name: str; description: str=''; start_date: str=''; end_date: str=''; color: str='#5b5ce2'; member_ids: list[int]=[]
class TaskIn(BaseModel): title: str; description: str=''; status: str='To Do'; priority: str='Medium'; deadline: str=''; project_id: int; assignee_id: Optional[int]=None
class MemberIn(BaseModel): name: str; email: str; role: str='Member'

@app.get('/api/health')
def health(): return {'ok':True}
@app.post('/api/auth/register')
def register(x:AuthIn):
    con=db()
    try: cur=con.execute('INSERT INTO users(name,email,password) VALUES (?,?,?)',(x.name,x.email.lower(),hash_pw(x.password))); con.commit(); uid=cur.lastrowid
    except sqlite3.IntegrityError: raise HTTPException(400,'An account with this email already exists')
    return {'token':jwt_encode({'sub':uid,'name':x.name,'email':x.email.lower()}),'user':{'id':uid,'name':x.name,'email':x.email.lower()}}
@app.post('/api/auth/login')
def login(x:AuthIn):
    row=db().execute('SELECT * FROM users WHERE email=?',(x.email.lower(),)).fetchone()
    if not row or not verify_pw(x.password,row['password']): raise HTTPException(401,'Incorrect email or password')
    return {'token':jwt_encode({'sub':row['id'],'name':row['name'],'email':row['email']}),'user':{'id':row['id'],'name':row['name'],'email':row['email']}}
@app.get('/api/me')
def me(u=Depends(current)): return {'id':u['sub'],'name':u['name'],'email':u['email']}

def log(con,text,kind='update'): con.execute('INSERT INTO activities(text,kind) VALUES (?,?)',(text,kind))
def project_obj(con,r):
    total=con.execute('SELECT COUNT(*) n FROM tasks WHERE project_id=?',(r['id'],)).fetchone()['n']; done=con.execute("SELECT COUNT(*) n FROM tasks WHERE project_id=? AND status='Completed'",(r['id'],)).fetchone()['n']; member_rows=con.execute('SELECT member_id FROM project_members WHERE project_id=?',(r['id'],)).fetchall(); return {**dict(r),'tasks':total,'completed':done,'progress':round(done/total*100) if total else 0,'members':len(member_rows),'member_ids':[x['member_id'] for x in member_rows]}
def task_obj(r): return dict(r)
@app.get('/api/dashboard')
def dashboard(u=Depends(current)):
    con=db(); projects=[project_obj(con,r) for r in con.execute('SELECT * FROM projects ORDER BY created_at DESC')]; tasks=[task_obj(r) for r in con.execute('SELECT * FROM tasks ORDER BY deadline')]; total=len(tasks); completed=sum(t['status']=='Completed' for t in tasks); overdue=sum(bool(t['deadline']) and t['deadline']<date.today().isoformat() and t['status']!='Completed' for t in tasks)
    return {'stats':{'projects':len(projects),'tasks':total,'completed':completed,'pending':sum(t['status']=='To Do' for t in tasks),'in_progress':sum(t['status']=='In Progress' for t in tasks),'overdue':overdue,'completion':round(completed/total*100) if total else 0},'projects':projects,'tasks':tasks[:8],'activities':[dict(r) for r in con.execute('SELECT * FROM activities ORDER BY id DESC LIMIT 6')],'upcoming':[t for t in tasks if t['status']!='Completed'][:5]}
@app.get('/api/projects')
def projects(u=Depends(current)):
    con=db(); return [project_obj(con,r) for r in con.execute('SELECT * FROM projects ORDER BY id DESC')]
@app.post('/api/projects')
def add_project(x:ProjectIn,u=Depends(current)):
    con=db(); cur=con.execute('INSERT INTO projects(name,description,start_date,end_date,color,owner_id) VALUES (?,?,?,?,?,?)',(x.name,x.description,x.start_date,x.end_date,x.color,u['sub'])); con.executemany('INSERT OR IGNORE INTO project_members(project_id,member_id) VALUES (?,?)',[(cur.lastrowid,m) for m in x.member_ids]); log(con,f'Project “{x.name}” was created','project'); con.commit(); return project_obj(con,con.execute('SELECT * FROM projects WHERE id=?',(cur.lastrowid,)).fetchone())
@app.put('/api/projects/{pid}')
def edit_project(pid:int,x:ProjectIn,u=Depends(current)):
    con=db(); con.execute('UPDATE projects SET name=?,description=?,start_date=?,end_date=?,color=? WHERE id=?',(x.name,x.description,x.start_date,x.end_date,x.color,pid)); con.execute('DELETE FROM project_members WHERE project_id=?',(pid,)); con.executemany('INSERT OR IGNORE INTO project_members(project_id,member_id) VALUES (?,?)',[(pid,m) for m in x.member_ids]); log(con,f'Project “{x.name}” was updated'); con.commit(); return {'ok':True}
@app.delete('/api/projects/{pid}')
def del_project(pid:int,u=Depends(current)):
    con=db(); con.execute('DELETE FROM tasks WHERE project_id=?',(pid,)); con.execute('DELETE FROM project_members WHERE project_id=?',(pid,)); con.execute('DELETE FROM projects WHERE id=?',(pid,)); con.commit(); return {'ok':True}
@app.get('/api/tasks')
def tasks(q:str='',status:str='',priority:str='',u=Depends(current)):
    con=db(); sql='SELECT * FROM tasks WHERE 1=1'; args=[]
    if q: sql+=' AND title LIKE ?'; args.append('%'+q+'%')
    if status: sql+=' AND status=?'; args.append(status)
    if priority: sql+=' AND priority=?'; args.append(priority)
    return [task_obj(r) for r in con.execute(sql+' ORDER BY deadline',args)]
@app.post('/api/tasks')
def add_task(x:TaskIn,u=Depends(current)):
    con=db(); cur=con.execute('INSERT INTO tasks(title,description,status,priority,deadline,project_id,assignee_id,completed_at) VALUES (?,?,?,?,?,?,?,?)',(x.title,x.description,x.status,x.priority,x.deadline,x.project_id,x.assignee_id, time.strftime('%Y-%m-%d') if x.status=='Completed' else None)); log(con,f'Created task “{x.title}”'); con.commit(); return dict(con.execute('SELECT * FROM tasks WHERE id=?',(cur.lastrowid,)).fetchone())
@app.put('/api/tasks/{tid}')
def edit_task(tid:int,x:TaskIn,u=Depends(current)):
    con=db(); con.execute('UPDATE tasks SET title=?,description=?,status=?,priority=?,deadline=?,project_id=?,assignee_id=?,completed_at=? WHERE id=?',(x.title,x.description,x.status,x.priority,x.deadline,x.project_id,x.assignee_id,time.strftime('%Y-%m-%d') if x.status=='Completed' else None,tid)); log(con,f'Updated task “{x.title}”'); con.commit(); return {'ok':True}
@app.delete('/api/tasks/{tid}')
def del_task(tid:int,u=Depends(current)):
    con=db(); con.execute('DELETE FROM tasks WHERE id=?',(tid,)); con.commit(); return {'ok':True}
@app.get('/api/members')
def members(u=Depends(current)):
    con=db(); return [{**dict(r),'tasks':con.execute('SELECT COUNT(*) n FROM tasks WHERE assignee_id=?',(r['id'],)).fetchone()['n']} for r in con.execute('SELECT * FROM members ORDER BY name')]
@app.post('/api/members')
def add_member(x:MemberIn,u=Depends(current)):
    con=db();
    try: cur=con.execute('INSERT INTO members(name,email,role) VALUES (?,?,?)',(x.name,x.email,x.role)); log(con,f'{x.name} joined the team','team'); con.commit(); return dict(con.execute('SELECT * FROM members WHERE id=?',(cur.lastrowid,)).fetchone())
    except sqlite3.IntegrityError: raise HTTPException(400,'That email is already on the team')
@app.put('/api/members/{mid}')
def edit_member(mid:int,x:MemberIn,u=Depends(current)):
    con=db()
    try: con.execute('UPDATE members SET name=?,email=?,role=? WHERE id=?',(x.name,x.email,x.role,mid)); log(con,f'{x.name} updated their profile','team'); con.commit(); return {'ok':True}
    except sqlite3.IntegrityError: raise HTTPException(400,'That email is already on the team')
@app.delete('/api/members/{mid}')
def del_member(mid:int,u=Depends(current)):
    con=db(); con.execute('UPDATE tasks SET assignee_id=NULL WHERE assignee_id=?',(mid,)); con.execute('DELETE FROM project_members WHERE member_id=?',(mid,)); con.execute('DELETE FROM members WHERE id=?',(mid,)); con.commit(); return {'ok':True}
@app.get('/api/analytics')
def analytics(u=Depends(current)):
    con=db(); statuses=['To Do','In Progress','Review','Completed']; priorities=['Low','Medium','High','Urgent']; projects=[project_obj(con,r) for r in con.execute('SELECT * FROM projects')]; members=[dict(r) for r in con.execute('SELECT m.name,COUNT(t.id) tasks FROM members m LEFT JOIN tasks t ON t.assignee_id=m.id GROUP BY m.id ORDER BY tasks DESC')]; weekly=[]
    for offset in range(6,-1,-1):
        day=date.today()-timedelta(days=offset); count=con.execute("SELECT COUNT(*) n FROM tasks WHERE completed_at=?",(day.isoformat(),)).fetchone()['n']; weekly.append({'day':day.strftime('%a'),'completed':count})
    return {'status':[{'name':s,'value':con.execute('SELECT COUNT(*) n FROM tasks WHERE status=?',(s,)).fetchone()['n']} for s in statuses],'priority':[{'name':p,'value':con.execute('SELECT COUNT(*) n FROM tasks WHERE priority=?',(p,)).fetchone()['n']} for p in priorities],'projects':projects,'team':members,'weekly':weekly}

DIST=ROOT/'dist'
if DIST.exists():
    class SPAStaticFiles(StaticFiles):
        async def get_response(self,path,scope):
            try:
                return await super().get_response(path,scope)
            except StarletteHTTPException as exc:
                if exc.status_code==404 and not path.startswith('api/'):
                    return FileResponse(DIST/'index.html')
                raise
    app.mount('/',SPAStaticFiles(directory=DIST,html=True),name='frontend')

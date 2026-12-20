"""Msutong 4 central sync: nick-only scores, protected teacher dashboard."""
import csv,html,io,json,sqlite3
from datetime import datetime,timezone
from fastapi import Request
from fastapi.responses import HTMLResponse,JSONResponse,Response
ORIGIN='https://rainbow-fenglisu-2cc9a4.netlify.app'

def bounded(x,hi=999999):
 try:return max(0,min(hi,int(x)))
 except (TypeError,ValueError,OverflowError):return 0

def install_q4(app,db,require_user):
 def database():
  c=db();c.execute("""CREATE TABLE IF NOT EXISTS q4_progress (
   nick TEXT NOT NULL,display_name TEXT NOT NULL,lesson INTEGER NOT NULL,
   opened INTEGER DEFAULT 0,completed INTEGER DEFAULT 0,seconds INTEGER DEFAULT 0,
   mc_correct INTEGER DEFAULT 0,mc_total INTEGER DEFAULT 10,fill_correct INTEGER DEFAULT 0,fill_total INTEGER DEFAULT 8,
   mc_submitted INTEGER DEFAULT 0,fill_submitted INTEGER DEFAULT 0,
   dict1 INTEGER DEFAULT -1,dict2 INTEGER DEFAULT -1,
   fruit_best INTEGER DEFAULT 0,panda_best INTEGER DEFAULT 0,fruit_plays INTEGER DEFAULT 0,panda_plays INTEGER DEFAULT 0,
   updated_at TEXT NOT NULL,PRIMARY KEY(nick,lesson))""");c.commit();return c
 def cors(req):return {'Access-Control-Allow-Origin':ORIGIN,'Vary':'Origin'} if req.headers.get('origin')==ORIGIN else {}
 @app.options('/api/q4/sync')
 def options(req:Request):
  if req.headers.get('origin')!=ORIGIN:return Response(status_code=403)
  return Response(status_code=204,headers={**cors(req),'Access-Control-Allow-Methods':'POST,OPTIONS','Access-Control-Allow-Headers':'Content-Type'})
 @app.post('/api/q4/sync')
 async def sync(req:Request):
  origin=req.headers.get('origin','')
  if origin not in ('',ORIGIN):return JSONResponse({'ok':False,'error':'origin'},403)
  headers=cors(req);raw=await req.body()
  if len(raw)>70000:return JSONResponse({'ok':False,'error':'too_large'},413,headers=headers)
  try:p=json.loads(raw)
  except (TypeError,ValueError):return JSONResponse({'ok':False,'error':'json'},400,headers=headers)
  if not isinstance(p,dict):return JSONResponse({'ok':False,'error':'payload'},400,headers=headers)
  display=' '.join(str(p.get('nick','')).split()).strip()
  if not 2<=len(display)<=40 or display.casefold() in ('teacher','admin') or any(ord(c)<32 for c in display):
   return JSONResponse({'ok':False,'error':'nick'},400,headers=headers)
  items=p.get('lessons',[])
  if not isinstance(items,list) or len(items)>10:return JSONResponse({'ok':False,'error':'lessons'},400,headers=headers)
  now=datetime.now(timezone.utc).isoformat(timespec='seconds');conn=database();saved=0;seen=set()
  try:
   for d in items:
    if not isinstance(d,dict):continue
    n=bounded(d.get('id'),100)
    if n<1 or n>10 or n in seen:continue
    seen.add(n);scores=d.get('dict_scores') or []
    if not isinstance(scores,list):scores=[]
    scores=(scores+[None,None])[:2];scores=[-1 if v is None else bounded(v,100) for v in scores]
    vals=[bounded(d.get('opened'),1),bounded(d.get('completed'),1),bounded(d.get('seconds'),31536000),bounded(d.get('mc_correct'),10),bounded(d.get('mc_total',10),10),bounded(d.get('fill_correct'),8),bounded(d.get('fill_total',8),8),bounded(d.get('mc_submitted'),1),bounded(d.get('fill_submitted'),1),*scores,bounded(d.get('fruit_best'),100000),bounded(d.get('panda_best'),100000),bounded(d.get('fruit_plays'),100000),bounded(d.get('panda_plays'),100000)]
    conn.execute("""INSERT INTO q4_progress(nick,display_name,lesson,opened,completed,seconds,mc_correct,mc_total,fill_correct,fill_total,mc_submitted,fill_submitted,dict1,dict2,fruit_best,panda_best,fruit_plays,panda_plays,updated_at)
     VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
     ON CONFLICT(nick,lesson) DO UPDATE SET display_name=excluded.display_name,
     opened=MAX(q4_progress.opened,excluded.opened),completed=MAX(q4_progress.completed,excluded.completed),seconds=MAX(q4_progress.seconds,excluded.seconds),
     mc_correct=CASE WHEN excluded.mc_submitted=1 THEN excluded.mc_correct ELSE q4_progress.mc_correct END,
     fill_correct=CASE WHEN excluded.fill_submitted=1 THEN excluded.fill_correct ELSE q4_progress.fill_correct END,
     mc_total=excluded.mc_total,fill_total=excluded.fill_total,
     mc_submitted=MAX(q4_progress.mc_submitted,excluded.mc_submitted),fill_submitted=MAX(q4_progress.fill_submitted,excluded.fill_submitted),
     dict1=MAX(q4_progress.dict1,excluded.dict1),dict2=MAX(q4_progress.dict2,excluded.dict2),
     fruit_best=MAX(q4_progress.fruit_best,excluded.fruit_best),panda_best=MAX(q4_progress.panda_best,excluded.panda_best),
     fruit_plays=MAX(q4_progress.fruit_plays,excluded.fruit_plays),panda_plays=MAX(q4_progress.panda_plays,excluded.panda_plays),updated_at=excluded.updated_at""",
     (display.casefold(),display,n,*vals,now));saved+=1
   conn.commit()
  except sqlite3.Error:
   conn.rollback();return JSONResponse({'ok':False,'error':'database'},500,headers=headers)
  finally:conn.close()
  return JSONResponse({'ok':True,'saved':saved},headers=headers)
 def rows():
  conn=database()
  try:return [dict(r) for r in conn.execute('SELECT * FROM q4_progress ORDER BY lower(display_name),lesson')]
  finally:conn.close()
 @app.get('/teacher/q4',response_class=HTMLResponse)
 def dashboard(req:Request):
  require_user(req,'teacher');rs=rows();groups={}
  for r in rs:groups.setdefault(r['nick'],[]).append(r)
  h=lambda v:html.escape(str(v),quote=True)
  content=[]
  for entries in groups.values():
   lines=[]
   for x in entries:
    a=f"{x['mc_correct']}/{x['mc_total']}" if x['mc_submitted'] else 'Chưa nộp'
    b=f"{x['fill_correct']}/{x['fill_total']}" if x['fill_submitted'] else 'Chưa nộp'
    d=f"{x['dict1'] if x['dict1']>=0 else '—'}% / {x['dict2'] if x['dict2']>=0 else '—'}%"
    lines.append(f'<tr><td>Bài {x["lesson"]}</td><td>{"✓ Hoàn thành" if x["completed"] else "Đang học" if x["opened"] else "Chưa học"}</td><td>{x["seconds"]//60} phút</td><td>{h(a)}</td><td>{h(b)}</td><td>{h(d)}</td><td>🍉 {x["fruit_best"]} · 🐼 {x["panda_best"]}</td></tr>')
   total=sum(x['seconds'] for x in entries)//60
   content.append(f'<details><summary><b>👤 {h(entries[0]["display_name"])}</b> · {total} phút · Cập nhật {h(max(x["updated_at"] for x in entries)[:16])}</summary><div class="scroll"><table><thead><tr><th>Bài</th><th>Trạng thái</th><th>Thời gian</th><th>Trắc nghiệm</th><th>Nhớ từ</th><th>Nghe chép</th><th>Điểm trò chơi</th></tr></thead><tbody>{"".join(lines)}</tbody></table></div></details>')
  body=''.join(content) if content else '<p class="empty">Chưa có dữ liệu Quyển 4 từ học viên. Cần tải bản Netlify có đồng bộ và hoàn thành bài học.</p>'
  return HTMLResponse(f'''<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Giáo viên · Quyển 4</title><style>
  *{{box-sizing:border-box}}body{{font:15px/1.65 system-ui,sans-serif;background:#f6f4fb;margin:0;color:#2c2641}}main{{max-width:1100px;margin:auto;padding:25px 18px}}a{{color:#6a4ac2}}h1{{font-size:clamp(24px,4vw,36px);margin-bottom:4px}}.muted{{color:#746e81}}.stats{{display:flex;gap:12px;flex-wrap:wrap;margin:18px 0}}.stats div,details,.empty{{background:white;border:1px solid #e5dff2;border-radius:15px;padding:16px;box-shadow:0 8px 20px #38235812}}.stats div{{flex:1;min-width:145px}}.stats b{{font-size:26px;display:block;color:#7658cd}}details{{margin:12px 0}}summary{{cursor:pointer;font-size:17px}}.scroll{{overflow:auto;margin-top:12px}}table{{border-collapse:collapse;width:100%;min-width:750px}}th,td{{text-align:left;border-top:1px solid #eee8f5;padding:10px}}th{{background:#f7f2ff}}.muted,small{{color:#786e8d}}.note{{padding:13px;background:#ede7fb;border-radius:12px}}
  </style></head><body><main><a href="/teacher">← Trang giáo viên</a> · <a href="/teacher/q4.csv">↓ Xuất CSV</a><h1>📚 Msutong Quyển 4 – Theo dõi lớp</h1><p class="muted">Điểm và tiến độ tự động gửi từ website Netlify, lưu trong Railway.</p><section class="stats"><div><b>{len(groups)}</b>Học viên</div><div><b>{sum(x['opened'] for x in rs)}</b>Bài đã mở</div><div><b>{sum(x['completed'] for x in rs)}</b>Bài hoàn thành</div></section>{body}<p class="note">Học viên chỉ dùng nick, không có xác minh danh tính; người biết nick có thể gửi bài dưới nick đó. Chỉ dùng điểm này để luyện tập, không dùng thi chính thức.</p></main></body></html>''',headers={'Cache-Control':'no-store'})
 @app.get('/teacher/q4.csv')
 def export_csv(req:Request):
  require_user(req,'teacher');f=['display_name','lesson','opened','completed','seconds','mc_correct','mc_total','fill_correct','fill_total','mc_submitted','fill_submitted','dict1','dict2','fruit_best','panda_best','fruit_plays','panda_plays','updated_at'];s=io.StringIO();w=csv.DictWriter(s,fieldnames=f,extrasaction='ignore');w.writeheader();w.writerows(rows());return Response('\ufeff'+s.getvalue(),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename="vanbeijing_quyen4.csv"','Cache-Control':'no-store'})

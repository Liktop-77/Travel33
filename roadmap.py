"""Two costed itineraries with shared stops and JSON Canvas export."""
import json,secrets
from flask import request,session,abort,redirect,Response

def graph(c,t,money):
    tid=t['id']
    prefs=c.execute('SELECT a,b,chosen FROM route_options WHERE trip=?',(tid,)).fetchone()
    a,b,chosen=prefs or ('Аренда авто','Поезда','a')
    names={'a':a,'b':b}
    rows=[dict(r) for r in c.execute("""SELECT r.*,s.clock,s.estimate,coalesce(l.lane,'both') lane
        FROM route r LEFT JOIN schedule s ON s.item=r.id LEFT JOIN route_lane l ON l.item=r.id
        WHERE trip=? ORDER BY day,coalesce(nullif(clock,''),'99'),r.id""",(tid,))]
    totals={}
    for k in names:
        part=[r for r in rows if r['lane'] in (k,'both')]
        n=sum(r['estimate'] or 0 for r in part)
        totals[k]=dict(value=n,price=money(n),missing=sum(r['estimate'] is None for r in part),
                       count=len(part),limit=money(abs(t['cap']-n)),over=n>t['cap'])
    nodes,edges=[],[]
    def node(col,lane,title,subtitle,price,kind,item=None):
        uid=secrets.token_hex(8)
        nodes.append(dict(id=uid,x=30+col*300,y={'both':128,'a':26,'b':230}[lane],
            lane=lane,title=title,subtitle=subtitle,price=price,kind=kind,item=item))
        return uid
    def connect(src,dst,lane):
        edges.append(dict(id=secrets.token_hex(8),src=src,dst=dst,lane=lane))
    start=node(0,'both',t['place'],'Старт · '+t['start'],'Лимит '+money(t['cap']),'start')
    last=dict.fromkeys(names,start)
    cols=dict.fromkeys(names,0)
    def join(target):
        if last['a']==last['b']:
            connect(last['a'],target,'both')
        else:
            for k in names: connect(last[k],target,k)
    def fork(col):
        for k in names:
            nxt=node(col,k,names[k],'Вариант '+('А' if k=='a' else 'Б'),totals[k]['price'],'option')
            connect(last[k],nxt,k)
            last[k],cols[k]=nxt,col
    fork(1)
    for row in rows:
        k=row['lane']
        col=(max(cols.values()) if k=='both' else cols[k])+1
        n=row['estimate']
        row['input']='' if n is None else f'{n//100},{n%100:02}'
        nxt=node(col,k,row['place'],row['day']+' · '+(row['clock'] or 'Без времени'),
                 money(n) if n is not None else 'Указать стоимость','stop',row)
        if k=='both':
            join(nxt)
            last=dict.fromkeys(names,nxt)
            cols=dict.fromkeys(names,col)
        else:
            connect(last[k],nxt,k)
            last[k],cols[k]=nxt,col
    finish=node(max(cols.values())+1,'both','Финиш',t['end'],totals[chosen]['price'],'end')
    join(finish)
    return dict(nodes=nodes,edges=edges,names=names,chosen=chosen,totals=totals,
                diff=money(abs(totals['a']['value']-totals['b']['value'])),width=nodes[-1]['x']+250)

def canvas(g):
    colors={'a':'5','b':'6','both':'4'}
    nodes=[]
    for n in g['nodes']:
        k=n['lane']
        label=n['subtitle']
        if n['kind']=='option':
            label+=' · с общими пунктами'
            if g['totals'][k]['missing']: label+=' · неполная сумма'
            if k==g['chosen']: label+=' · выбран'
        if n['kind']=='end':
            label+=' · '+g['names'][g['chosen']]
            if g['totals'][g['chosen']]['missing']: label+=' · неполная сумма'
        note=n['item']['note'] if n['item'] else ''
        nodes.append(dict(id=n['id'],type='text',x=n['x']*2,y=n['y']*2,width=500,height=270,
            color=colors[k],text=f"### {n['title']}\n{label}\n\n**{n['price']}**\n\n{note}"))
    edges=[dict(id=e['id'],fromNode=e['src'],toNode=e['dst'],fromSide='right',toSide='left',
                toEnd='arrow',color=colors[e['lane']]) for e in g['edges']]
    return dict(nodes=nodes,edges=edges)

def register(app,db,money):
    @app.get('/<int:tid>/route.canvas')
    def export_canvas(tid):
        if tid>2**63-1: abort(404)
        t=db().execute('SELECT * FROM trips WHERE id=?',(tid,)).fetchone()
        if not t: abort(404)
        return Response(json.dumps(canvas(graph(db(),t,money)),ensure_ascii=False,indent=2),
            mimetype='application/json',headers={'Content-Disposition':f'attachment; filename=trip-{tid}.canvas'})

    @app.post('/<int:tid>/route/options')
    def route_options(tid):
        f=request.form
        if not session.get('csrf') or f.get('csrf')!=session['csrf']:abort(400)
        if tid>2**63-1 or not db().execute('SELECT id FROM trips WHERE id=?',(tid,)).fetchone():abort(404)
        a,b,k=f.get('a','').strip(),f.get('b','').strip(),f.get('chosen')
        if not (0<len(a)<=45 and 0<len(b)<=45 and k in ('a','b')):abort(422)
        with db() as c:
            c.execute('INSERT OR REPLACE INTO route_options VALUES(?,?,?,?)',(tid,a,b,k))
        target={'plan':'plan#branchBudget','guide':'route?guide=1#branchBudget'}.get(f.get('back'),'route#map')
        return redirect(f'/{tid}/{target}',303)


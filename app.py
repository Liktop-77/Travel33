import roadmap
import planner
import dated
import sources
import abroad
import destination
import freeguide
import flightcards, cityinfo
import places
from itsdangerous import URLSafeTimedSerializer, BadSignature
from guide import picks
import os, secrets, sqlite3, csv, io, re
from pathlib import Path
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from flask import Flask, request, session, abort, redirect, render_template, Response, g

root = Path(__file__).parent
app = Flask(__name__)
app.config.update(SECRET_KEY=os.getenv('SECRET_KEY') or secrets.token_hex(32),
                  DATABASE=root/'travel.sqlite', SESSION_COOKIE_SAMESITE='Strict')
tabs = dict(trips='Поездки', plan='Бюджет', expenses='Расходы', route='План по дням')
fields = dict(trips='title place start end cap'.split(), plan=['category','amount'],
              expenses='day category amount comment'.split(), route='day place note'.split())
labels = dict(title='Название', place='Место', start='Начало', end='Конец', cap='Лимит, ₽',
              category='Категория', amount='Сумма, ₽', day='Дата', comment='Комментарий', note='Заметка')

def db():
    if 'db' not in g:
        g.db = sqlite3.connect(app.config['DATABASE'])
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys=ON')
        g.db.executescript((root/'schema.sql').read_text(encoding='utf8'))
    return g.db

planner.register(app,db)

@app.teardown_appcontext
def close(error):
    if 'db' in g:
        g.db.close()

@app.template_filter()
def money(n):
    return f'{Decimal(n)/100:,.2f}'.replace(',', ' ').replace('.', ',')+' ₽'

roadmap.register(app,db,money)

def report(t, plans, costs, cats):
    days = (date.fromisoformat(t['end'])-date.fromisoformat(t['start'])).days+1
    total = sum(x['amount'] for x in costs)
    planned = sum(x['amount'] for x in plans)
    rows, checks = [], []
    for key,name in cats.items():
        p = [x['amount'] for x in plans if x['category']==key]
        payments = [x['amount'] for x in costs if x['category']==key]
        f = sum(payments)
        checks.append((Decimal(f)/len(payments)).quantize(Decimal(1),rounding=ROUND_HALF_UP) if payments else None)
        rows.append((name,sum(p),f,f-sum(p),not p and f>0))
    avg = (Decimal(total)/days).quantize(Decimal(1),rounding=ROUND_HALF_UP) if days>0 else None
    return dict(days=days,total=total,planned=planned,left=t['cap']-total,avg=avg,rows=rows,checks=checks)

def validate(tab,t,cats):
    data, errors = {}, {}
    for key in fields[tab]:
        v = request.form.get(key,'').strip()
        if not v:
            errors[key]='Заполните поле'
            continue
        if key in ('cap','amount'):
            if not re.fullmatch(r'[0-9]{1,14}([.,][0-9]{1,2})?',v):
                errors[key]='Введите неотрицательную сумму до 14 цифр и до двух знаков после запятой'
                continue
            v=int(Decimal(v.replace(',','.'))*100)
            if tab=='expenses' and not v:
                errors[key]='Расход должен быть больше нуля'
        elif key in ('day','start','end'):
            try:
                if date.fromisoformat(v).isoformat()!=v:
                    raise ValueError
            except ValueError:
                errors[key]='Введите дату в формате ГГГГ-ММ-ДД'
                continue
            if key=='day' and not t['start']<=v<=t['end']:
                errors[key]='Дата за пределами поездки'
        elif key=='category':
            if v not in map(str,cats):
                errors[key]='Выберите категорию'
                continue
            v=int(v)
        data[key]=v
    if tab=='trips' and data.get('start','')>data.get('end','9999-12-31'):
        errors['end']='Конец раньше начала'
    if tab=='route':
        try: planner.timing(request.form)
        except ValueError as ex: errors['note']=str(ex)
    return data,errors

def export(tab,items,cats):
    buf=io.StringIO()
    writer=csv.writer(buf,delimiter=';')
    columns=fields[tab]+(['place'] if tab=='plan' else [])
    writer.writerow([labels[k] for k in columns])
    for row in items:
        values=[]
        for key in columns:
            v=row[key] if row[key] is not None else ''
            if key=='category':
                v=cats[v]
            elif key=='amount':
                v=money(v)[:-2].replace(' ','')
            elif v.lstrip().startswith(('=','+','-','@')):
                v="'"+v
            values.append(v)
        writer.writerow(values)
    return Response('\ufeff'+buf.getvalue(),content_type='text/csv; charset=utf-8',
                    headers={'Content-Disposition':f'attachment; filename={tab}.csv'})

@app.route('/',defaults={'tab':'trips','tid':0},methods=['GET','POST'])
@app.route('/<int:tid>/<tab>',methods=['GET','POST'])
def page(tab,tid):
    if tid > 2**63-1 or tab not in tabs or (tab=='trips')!= (tid==0):
        abort(404)
    token=session.setdefault('csrf',secrets.token_hex(24))
    if request.method=='POST' and request.form.get('csrf')!=token:
        abort(400,'Обновите страницу и повторите ввод')
    con=db()
    cats=dict(con.execute('SELECT id,name FROM categories ORDER BY id'))
    t=con.execute('SELECT * FROM trips WHERE id=?',(tid,)).fetchone()
    if tid and not t:
        abort(404)
    errors={}
    # Имена таблиц и полей берутся только из tabs и fields.
    if request.method=='POST':
        if 'delete' in request.form:
            if request.form.get('confirm')!='yes':
                abort(400,'Подтвердите удаление')
            with con:
                if tid:
                    if tab=='route':
                        con.execute('DELETE FROM plan WHERE trip=? AND id IN (SELECT plan_id FROM route_charge WHERE item=?)',(tid,request.form['delete']))
                    con.execute(f'DELETE FROM {tab} WHERE id=? AND trip=?',(request.form['delete'],tid))
                else:
                    con.execute('DELETE FROM trips WHERE id=?',(request.form['delete'],))
            return redirect(request.path)
        data,errors=validate(tab,t,cats)
        if tab=='route':
            lane=request.form.get('lane','both')
            if lane not in ('a','b','both'): abort(422)
            if request.form.get('editing') and not errors:
                rid=request.form['editing']
                linked=con.execute('SELECT plan_id FROM route_charge JOIN plan ON plan.id=plan_id WHERE item=? AND trip=?',(rid,tid)).fetchone()
                if linked and not request.form.get('estimate'):
                    errors['note']='Для связанной статьи укажите стоимость. Для бесплатного пункта введите 0.'
            if request.form.get('editing') and not errors:
                with con:
                    if linked:
                        con.execute('UPDATE plan SET amount=? WHERE id=?',(planner.timing(request.form)[1],linked[0]))
                        con.execute('UPDATE guide_plan SET place=? WHERE plan_id=?',(data['place'],linked[0]))
                    cur=con.execute('UPDATE route SET day=?,place=?,note=? WHERE id=? AND trip=?',
                        (data['day'],data['place'],data['note'],rid,tid))
                    if not cur.rowcount: abort(404)
                    con.execute('INSERT OR REPLACE INTO schedule VALUES(?,?,?)',(rid,*planner.timing(request.form)))
                    con.execute('INSERT OR REPLACE INTO route_lane VALUES(?,?)',(rid,lane))
                return redirect(request.path+'#map',303)
        if not tid:
            cc=request.form.get('country','') or destination.country(data.get('place',''))
            if cc and cc not in destination.currencies:
                errors['place']='Выберите страну из списка'
        if not errors:
            if tid:
                data['trip']=tid
            with con:
                created=con.execute(f"INSERT INTO {tab} ({','.join(data)}) VALUES ({','.join('?' for _ in data)})",list(data.values()))
                if tab=='route':
                    con.execute('INSERT INTO schedule VALUES(?,?,?)',(created.lastrowid,*planner.timing(request.form)))
                    con.execute('INSERT INTO route_lane VALUES(?,?)',(created.lastrowid,lane))
                if not tid and cc:
                    con.execute('INSERT INTO destinations VALUES(?,?)',(created.lastrowid,cc))
            return redirect(request.path)
    pricing=None
    if tid:
        opt=con.execute('SELECT a,b,chosen FROM route_options WHERE trip=?',(tid,)).fetchone()
        a,b,active=opt or ('Аренда авто','Поезда','a')
        all_plans=con.execute('''SELECT p.*,g.place,coalesce(l.lane,'both') lane FROM plan p
            LEFT JOIN guide_plan g ON g.plan_id=p.id
            LEFT JOIN route_charge rc ON rc.plan_id=p.id
            LEFT JOIN route_lane l ON l.item=rc.item WHERE p.trip=? ORDER BY p.id''',(tid,)).fetchall()
        pricing=dict(names={'a':a,'b':b},active=active,totals={
            k:sum(r['amount'] for r in all_plans if r['lane'] in ('both',k)) for k in ('a','b')})
    def records(name):
        if name=='plan':
            return [r for r in all_plans if r['lane'] in ('both',active)]
        order='day,id' if name in ('expenses','route') else 'id'
        return con.execute(f'SELECT * FROM {name} WHERE trip=? ORDER BY {order}',(tid,)).fetchall()
    stats=None
    if tid:
        plans,costs=records('plan'),records('expenses')
        stats=report(t,plans,costs,cats)
        items=plans if tab=='plan' else costs if tab=='expenses' else records('route')
        if request.method=='GET' and tab in ('expenses','plan') and request.args.get('csv'):
            return export(tab,items,cats)
    else:
        items=con.execute('SELECT * FROM trips ORDER BY start,id').fetchall()
    periods={'all':'Все','current':'Текущие','future':'Будущие','past':'Завершённые'}
    period=request.args.get('period','all')
    if period not in periods:
        period='all'
    counts={}
    if not tid:
        now=planner.today().isoformat()
        groups={k:[] for k in periods}
        groups['all']=items
        for row in items:
            key='past' if row['end']<now else 'future' if row['start']>now else 'current'
            groups[key].append(row)
        counts={k:len(rows) for k,rows in groups.items()}
        items=groups[period]
        if period=='past':
            items=sorted(items,key=lambda row:row['end'],reverse=True)
    spent={}
    if not tid:
        for trip,amount in con.execute('SELECT trip,amount FROM expenses'):
            spent[trip]=spent.get(trip,0)+amount
    selected=None
    if tid:
        dest=con.execute('SELECT country FROM destinations WHERE trip=?',(tid,)).fetchone()
        selected=dest[0] if dest else abroad.resolve(t['place'],None)[1]
    arrival=sources.airport(*abroad.resolve(t['place'],selected)) if t else ''
    future=bool(t and date.fromisoformat(t['start'])>=date.today())
    hotel_url=dated.hotel_search(dict(t,country=selected)) if future and stats['days']>1 else ''
    about=cityinfo.read(t['place'],selected) if tab=='route' and request.args.get('about')=='1' else None
    return render_template('page.html',pricing=pricing,graph=roadmap.graph(con,t,money) if tab=='route' else None,periods=periods,counts=counts,period=period,tools=planner.context(con,t,stats,costs) if t else None,about=about,future=future,hotel_url=hotel_url,arrival=arrival,selected=selected,currencies=destination.currencies,online=places.enabled(),spent=spent,picks=picks,tab=tab,t=t,tabs=tabs,keys=fields[tab]+(['place'] if tab=='plan' else []),labels=labels,
                           cats=cats,items=items,s=stats,errors=errors,token=token)


@app.get('/cover/<int:tid>')
def cover(tid):
    if tid>2**63-1:
        abort(404)
    trip=db().execute('SELECT place,country FROM trips LEFT JOIN destinations ON trips.id=destinations.trip WHERE trips.id=?',(tid,)).fetchone()
    if not trip:
        abort(404)
    city,cc=abroad.resolve(trip['place'],trip['country'])
    if not city or not cc:
        return {}
    try:
        return sources.cover(city)
    except (OSError,ValueError,TypeError,AttributeError,EOFError):
        return {}


@app.post('/<int:tid>/flights')
def airfare(tid):
    if not session.get('csrf') or session['csrf']!=request.form.get('csrf'):
        abort(400)
    if tid>2**63-1:
        abort(404)
    trip=db().execute('SELECT * FROM trips WHERE id=?',(tid,)).fetchone()
    if not trip:
        abort(404)
    codes=[]
    for field in ('origin','target'):
        value=request.form.get(field,'').strip()
        code=value.upper() if re.fullmatch('[a-zA-Z]{3}',value) else sources.airport(*abroad.resolve(value,None))
        if not code or not re.fullmatch('[A-Z]{3}',code):
            return 'Город не распознан. Укажите трёхбуквенный код аэропорта или города.',422
        codes.append(code)
    if codes[0]==codes[1]:
        return 'Выберите разные города.',422
    link=dated.flight_search(*codes,trip['start'],trip['end'])
    if not link:
        return 'Дата вылета уже прошла',422
    if request.form.get('open')=='yes':
        return redirect(link,303)
    google=flightcards.search_link(*codes,trip['start'],trip['end'])
    avia=request.form.get('provider')!='google'
    options=(flightcards.aviasales(*codes,trip['start'],trip['end']) if avia
             else flightcards.find(google,trip['start'],trip['end']))
    try:
        fares=[] if options or not avia else sources.flights(*codes,trip['start'],trip['end'])
    except (OSError,ValueError,TypeError,EOFError):
        fares=[]
    nearby=[f for f in fares if not f['exact'] and f['back'] and f['outbound']>=date.today()][:3]
    return render_template('fares.html',avia=avia,nearby=nearby,google=google,options=options,fares=[f for f in fares if f['exact'] and f['back']],src=codes[0],dst=codes[1],link=link,trip=trip)


@app.get('/cities')
def cities():
    return {'items':destination.suggest(destination.norm(request.args.get('q','')))}


@app.get('/rate/<cc>')
def exchange(cc):
    if cc not in destination.currencies:
        abort(404)
    return destination.quote(cc)


@app.post('/<int:tid>/itinerary')
def itinerary(tid):
    if not session.get('csrf') or request.form.get('csrf') != session['csrf']:
        abort(400)
    if tid > 2**63-1:
        abort(404)
    con=db()
    trip=con.execute('SELECT * FROM trips WHERE id=?',(tid,)).fetchone()
    if not trip:
        abort(404)
    route,errors=validate('route',trip,{})
    include=request.form.get('include')=='yes'
    lane=request.form.get('lane','both')
    if lane not in ('a','b','both'):
        errors['lane']='Выберите ветку маршрута.'
    estimate=None
    if not include and request.form.get('amount'):
        try: estimate=planner.cents(request.form['amount'])
        except ValueError as ex: errors['amount']=str(ex)
    if include:
        plan,issues=validate('plan',trip,{1,2,3,4})
        errors.update(issues)
    if errors:
        return {'errors':errors},422
    with con:
        rid=con.execute('INSERT INTO route(trip,day,place,note) VALUES(?,?,?,?)',
                    (tid,route['day'],route['place'],route['note'])).lastrowid
        con.execute('INSERT INTO schedule VALUES(?,?,?)',(rid,request.form.get('clock',''),plan['amount'] if include else estimate))
        con.execute('INSERT INTO route_lane VALUES(?,?)',(rid,lane))
        if include:
            pid=con.execute('INSERT INTO plan(trip,category,amount) VALUES(?,?,?)',
                            (tid,plan['category'],plan['amount'])).lastrowid
            con.execute('INSERT INTO guide_plan VALUES(?,?)',(pid,route['place']))
            con.execute('INSERT INTO route_charge VALUES(?,?)',(rid,pid))
    return {'redirect':f'/{tid}/route#map'}


def photo_tokens():
    return URLSafeTimedSerializer(app.secret_key, salt='guide-photo')


@app.post('/<int:tid>/recommend/<topic>')
def recommend(tid, topic):
    queries = {'1':'Отели','2':'Рестораны','3':'Достопримечательности и развлечения'}
    if not session.get('csrf') or request.form.get('csrf') != session['csrf']:
        abort(400)
    if topic not in queries or tid > 2**63-1:
        abort(404)
    trip = db().execute('SELECT place,country,start,end FROM trips LEFT JOIN destinations ON trips.id=destinations.trip WHERE trips.id=?',(tid,)).fetchone()
    if not trip:
        abort(404)
    if topic=='1' and request.args.get('dates')=='1':
        start,end=date.fromisoformat(trip['start']),date.fromisoformat(trip['end'])
        url=dated.hotel_search(trip)
        if not url or start<date.today() or end<=start:
            return '',204
        cards=dated.rooms(url,(end-start).days,int(dated.time.time()//600))
        if not cards:
            return '',204
        return Response(render_template('free.html',cards=cards),headers={'Cache-Control':'no-store'})
    try:
        if not places.enabled():
            city,cc=abroad.resolve(trip['place'],trip['country'])
            if cc and cc!='RU':
                cards=abroad.find(city,cc,topic)
            else:
                cards=freeguide.find(trip['place'],topic)
            return Response(render_template('free.html',cards=cards),headers={'Cache-Control':'no-store'})
        cards = places.find(trip['place'],queries[topic])
        for card in cards:
            if card['photo']:
                card['photo']=photo_tokens().dumps(card['photo'])
    except (OSError,ValueError,TypeError,KeyError,AttributeError,ArithmeticError,EOFError):
        return 'Подборка временно недоступна',503
    return Response(render_template('venues.html',cards=cards),headers={'Cache-Control':'no-store'})


@app.get('/guide-photo/<token>')
def guide_photo(token):
    if not places.enabled():
        abort(404)
    try:
        url=places.photo_url(photo_tokens().loads(token,max_age=3600))
    except (BadSignature,OSError,ValueError,TypeError,AttributeError):
        abort(404)
    if not url:
        abort(404)
    response=redirect(url)
    response.headers['Cache-Control']='no-store'
    return response


@app.cli.command()
def demo():
    seed_demo()

def seed_demo():
    con=db()
    with con:
        for i,city in enumerate(['Сочи','Казань']):
            if con.execute('SELECT 1 FROM trips WHERE sample=?',(city,)).fetchone():
                continue
            prefix=f'2026-0{i+6}-0'
            tid=con.execute('INSERT INTO trips VALUES(NULL,?,?,?,?,?,?)',
                ('К морю' if not i else 'Выходные',city,prefix+'1',prefix+('5' if not i else '2'),
                 5000000 if not i else 900000,city)).lastrowid
            for c,n in enumerate(([6000,20000,6000,3000] if not i else [3000,5000,2000]),1):
                con.execute('INSERT INTO plan VALUES(NULL,?,?,?)',(tid,c,n*100))
            rows=[(1,2,23000,'Отель'),(1,1,3000,'Поезд'),(1,3,700,'Ужин'),(2,3,800,'Обед'),
                  (2,4,1000,'Дендрарий'),(3,3,900,'Кафе'),(3,5,500,'Сувениры'),(4,4,1200,'Музей'),
                  (4,3,900,'Ужин'),(5,1,3000,'Поезд')] if not i else [
                  (1,1,2000,'Билет'),(1,2,5000,'Номер'),(1,3,900,'Обед'),(2,4,700,'Музей'),(2,1,2000,'Билет')]
            for d,c,n,note in rows:
                con.execute('INSERT INTO expenses VALUES(NULL,?,?,?,?,?)',(tid,prefix+str(d),c,n*100,note))
            if not i:
                for d,p in enumerate(['Отель','Дендрарий','Набережная','Музей','Вокзал'],1):
                    con.execute('INSERT INTO route VALUES(NULL,?,?,?,?)',(tid,prefix+str(d),p,
                        ['Заселиться','Посетить парк','Прогулка у моря','Посмотреть выставку','Отправление домой'][d-1]))
    print('Учебные данные готовы')

if __name__=='__main__':
    app.run(host='127.0.0.1',port=5000,debug=False)


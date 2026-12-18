from datetime import date, datetime, timezone, timedelta
from collections import Counter
import json,re
from urllib.parse import urlencode
from flask import request, session, abort, redirect, flash
import sources,destination

def today():
    return datetime.now(timezone(timedelta(hours=3))).date()

def cents(v):
    if not re.fullmatch(r'[0-9]{1,14}([.,][0-9]{1,2})?',v):
        raise ValueError('Укажите сумму в рублях, максимум две цифры после запятой.')
    a,_,b=v.replace(',','.').partition('.')
    return int(a)*100+int(b.ljust(2,'0'))

def clock(v):
    if v and not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',v):
        raise ValueError('Укажите время от 00:00 до 23:59.')
    return v

def timing(form):
    return clock(form.get('clock','')),cents(form['estimate']) if form.get('estimate') else None

def analyze(t,s,costs,now):
    start,end=map(date.fromisoformat,(t['start'],t['end']))
    daily=Counter()
    for x in costs:
        daily[x['day']]+=x['amount']
    elapsed=max(0,min(s['days'],(now-start).days+1))
    remaining=max(0,min(s['days'],(end-now).days+1))
    spent=sum(n for d,n in daily.items() if d<=now.isoformat())
    forecast=None
    if elapsed and (spent or now>=end):
        forecast=max(s['total'],(2*spent*s['days']+elapsed)//(2*elapsed))
    return dict(remaining=remaining,elapsed=elapsed,finished=now>end,
        allowance=max(0,s['left'])//remaining if remaining else None,forecast=forecast,
        expensive=daily.most_common(3),over=sorted((r for r in s['rows'] if r[3]>0),key=lambda r:-r[3]))

def context(c,t,s,costs):
    tid=t['id']
    alt=dict(c.execute('SELECT category,amount FROM alternative WHERE trip=?',(tid,)))
    notes=c.execute('SELECT * FROM organizer WHERE trip=? ORDER BY day,clock,id',(tid,)).fetchall()
    days={}
    for x in c.execute("SELECT r.*,s.clock,s.estimate FROM route r LEFT JOIN schedule s ON s.item=r.id LEFT JOIN route_lane l ON l.item=r.id WHERE r.trip=? AND coalesce(l.lane,'both') IN ('both',coalesce((SELECT chosen FROM route_options WHERE trip=r.trip),'a')) ORDER BY day,coalesce(nullif(clock,''),'99'),r.id",(tid,)):
        days.setdefault(x['day'],[]).append(x)
    amounts=Counter()
    for x in costs:
        amounts[x['day']]+=x['amount']
    start,end=map(date.fromisoformat,(t['start'],t['end']))
    if (end-start).days<90:
        for i in range((end-start).days+1):
            amounts.setdefault((start+timedelta(days=i)).isoformat(),0)
    return dict(series=sorted(amounts.items()),peak=max(amounts.values(),default=0),**analyze(t,s,costs,today()),alt=alt,notes=notes,days=days)

def register(app,db):
    def trip(tid):
        if tid>2**63-1: abort(404)
        t=db().execute('SELECT * FROM trips WHERE id=?',(tid,)).fetchone()
        if not t: abort(404)
        return t

    @app.post('/<int:tid>/tools/save')
    def save(tid):
        f=request.form
        if not session.get('csrf') or f.get('csrf')!=session['csrf']: abort(400)
        t=trip(tid)
        c=db()
        op=f.get('op')
        dest=f'/{tid}/route?desk=1'
        try:
            with c:
                if op=='compare':
                    dest=f'/{tid}/plan#compare'
                    for k in range(1,6):
                        c.execute('INSERT OR REPLACE INTO alternative VALUES(?,?,?)',(tid,k,cents(f.get(str(k),''))))
                elif op in ('task','booking','favorite'):
                    name=f.get('title','').strip()
                    if not name: raise ValueError('Введите название.')
                    day=f.get('day','')
                    if op=='booking' and (not t['start']<=day<=t['end'] or date.fromisoformat(day).isoformat()!=day):
                        raise ValueError('Дата брони должна входить в поездку.')
                    category=f.get('category','5')
                    if category not in ('1','2','3','4','5'): abort(400)
                    amount=cents(f['amount']) if f.get('amount') else None
                    c.execute('INSERT INTO organizer(trip,kind,title,detail,day,clock,category,amount) VALUES(?,?,?,?,?,?,?,?)',
                        (tid,op,name,f.get('detail','').strip(),day,clock(f.get('clock','')),int(category),amount))
                    if op=='favorite': return {'saved':True}
                elif op in ('toggle','remove','transfer'):
                    row=c.execute('SELECT * FROM organizer WHERE trip=? AND id=?',(tid,f.get('id'))).fetchone()
                    if not row: abort(404)
                    if op=='toggle':
                        c.execute('UPDATE organizer SET done=1-done WHERE id=?',(row['id'],))
                    elif op=='remove':
                        c.execute('DELETE FROM organizer WHERE id=?',(row['id'],))
                    elif row['kind']=='favorite':
                        day=f.get('day','')
                        if not t['start']<=day<=t['end'] or date.fromisoformat(day).isoformat()!=day:
                            raise ValueError('Выберите дату в пределах поездки.')
                        lane=f.get('lane','both')
                        if lane not in ('a','b','both'): abort(422)
                        when,n=timing(f)
                        rid=c.execute('INSERT INTO route VALUES(NULL,?,?,?,?)',(tid,day,row['title'],row['detail'] or 'Из избранного')).lastrowid
                        c.execute('INSERT INTO schedule VALUES(?,?,?)',(rid,when,n))
                        c.execute('INSERT INTO route_lane VALUES(?,?)',(rid,lane))
                        if f.get('include'):
                            if n is None: raise ValueError('Укажите цену для сметы.')
                            pid=c.execute('INSERT INTO plan VALUES(NULL,?,?,?)',(tid,row['category'],n)).lastrowid
                            c.execute('INSERT INTO guide_plan VALUES(?,?)',(pid,row['title']))
                            c.execute('INSERT INTO route_charge VALUES(?,?)',(rid,pid))
                        dest=f'/{tid}/route#map'
                else: abort(400)
        except ValueError as ex:
            if op=='favorite': return {'saved':False},422
            flash(str(ex) if 'isoformat' not in str(ex) else 'Проверьте дату.')
        return redirect(dest,303)

    @app.get('/<int:tid>/tools/weather')
    def weather(tid):
        t=trip(tid)
        name=t['place'].split(',')[0].strip()
        cc=db().execute('SELECT country FROM destinations WHERE trip=?',(tid,)).fetchone()
        country=cc[0] if cc else destination.country(name)
        try:
            params=dict(name=name,count=10,language='ru')
            if country: params['countryCode']=country
            locations=json.loads(sources.source('https://geocoding-api.open-meteo.com/v1/search?'+urlencode(params)))
            loc=next(x for x in locations['results'] if not country or x['country_code']==country)
            params=dict(latitude=loc['latitude'],longitude=loc['longitude'],timezone='auto',forecast_days=16,
                daily='temperature_2m_min,temperature_2m_max,precipitation_probability_max,weather_code,wind_speed_10m_max,uv_index_max',wind_speed_unit='ms')
            d=json.loads(sources.source('https://api.open-meteo.com/v1/forecast?'+urlencode(params)))['daily']
            days=[]
            for i,day in enumerate(d['time']):
                lo,hi,rain,code,wind,uv=[d[key][i] for key in params['daily'].split(',')]
                if lo is not None and hi is not None:
                    days.append(dict(day=day,lo=lo,hi=hi,rain=rain,code=code,wind=wind,uv=uv))
            period=[r for r in days if t['start']<=r['day']<=t['end']]
            if days:
                return {'days':period or days[:7],'trip':bool(period),'city':loc['name']}
        except (ValueError,TypeError,KeyError,OSError,EOFError,StopIteration):
            pass
        return {'message':'Прогноз пока недоступен. Попробуйте позже.'}


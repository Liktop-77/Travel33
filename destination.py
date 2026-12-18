"""Local GeoNames index and CBR exchange rates."""
import json
import re
import time
from pathlib import Path
from decimal import Decimal
from functools import lru_cache
from urllib.request import urlopen
from xml.etree import ElementTree

root = Path(__file__).parent
currencies = json.loads((root/'currency.json').read_text(encoding='utf8'))
cities = json.loads((root/'cities.json').read_text(encoding='utf8'))
index = {}
preferred = {'Moscow':'Москва','Saint Petersburg':'Санкт-Петербург','Kazan':'Казань',
             'Dubai':'Дубай','Istanbul':'Стамбул','Tbilisi':'Тбилиси','Tokyo':'Токио',
             'Paris':'Париж','Antalya':'Анталья','London':'Лондон','Rome':'Рим',
             'New York City':'Нью-Йорк','Bangkok':'Бангкок','Berlin':'Берлин'}

def norm(value):
    return value.lower().strip().replace('ё','е')

for _,cc,names in cities:
    if names[0] in preferred and preferred[names[0]] in names:
        names.insert(1,preferred[names[0]])
    for alias in names:
        index.setdefault(norm(alias),set()).add(cc)


def country(place):
    key = norm(re.sub(r'^г\.\s*','',place.split(',')[0].strip()))
    matches = index.get(key,set())
    return next(iter(matches)) if len(matches)==1 else ''


@lru_cache(maxsize=256)
def suggest(q):
    if not q or len(q)>60:
        return []
    found=[]
    for _,cc,names in cities:
        if cc not in currencies:
            continue
        name=next((n for n in names if norm(n).startswith(q)),None)
        if name:
            found.append((norm(name)!=q,name,cc))
            if len(found)>=40 and q not in index:
                break
    return list(dict.fromkeys((n,c) for _,n,c in sorted(found,key=lambda v:v[0])))[:7]


def parse_rates(raw):
    tree=ElementTree.fromstring(raw)
    rates={}
    for item in tree.findall('Valute'):
        nominal=int(item.findtext('Nominal'))
        value=Decimal(item.findtext('Value').replace(',','.'))
        if value>0 and nominal>0:
            rates[item.findtext('CharCode')]=(nominal,value)
    return tree.attrib['Date'],rates


from threading import Lock
rate_lock=Lock()
snapshot=None
retry=0

def quote(cc):
    with rate_lock:
        return _quote(cc)

def _quote(cc):
    global snapshot,retry
    code=currencies[cc]
    info=dict(currency=code)
    if code=='RUB':
        return info
    now=time.monotonic()
    if now>=retry:
        retry=now+60
        try:
            with urlopen('https://www.cbr.ru/scripts/XML_daily.asp',timeout=5) as r:
                snapshot=parse_rates(r.read(250000))
            retry=now+3600
        except (OSError,ValueError,KeyError,ElementTree.ParseError,ArithmeticError,AttributeError):
            if snapshot:
                snapshot=(*snapshot[:2],True)
    if not snapshot:
        return dict(info,error='Курс временно недоступен')
    if code not in snapshot[1]:
        return dict(info,error='Нет курса в ежедневной таблице ЦБ РФ')
    nominal,value=snapshot[1][code]
    return dict(info,date=snapshot[0],nominal=nominal,value=str(value),cached=len(snapshot)>2)

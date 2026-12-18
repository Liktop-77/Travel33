"""Foreign listings from Wikivoyage, CC BY-SA 4.0. No API credentials."""
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from threading import Lock
from urllib.parse import quote, unquote
from urllib.request import Request, urlopen
from html import unescape
import gzip, re, time, hashlib, json
from pathlib import Path
import destination
import dining
import sources

BASE='https://en.wikivoyage.org/wiki/'
SECTIONS={'See':'3','Do':'3','Eat':'2','Sleep':'1'}
CENTRES={'Milan':'Centro_Storico','Paris':'1st_arrondissement',
         'Istanbul':'Historical_Peninsula','Dubai':'Bur_Dubai',
         'Rome':'Old_Rome','London':'Westminster','Tokyo':'Shinjuku',
         'New_York_City':'Manhattan/Midtown_East'}
ALIASES={'стамбул':'Istanbul','милан':'Milan','дубай':'Dubai','париж':'Paris',
         'лондон':'London','рим':'Rome','венеция':'Venice','пхукет':'Phuket',
         'анталья':'Antalya','бангкок':'Bangkok','нью-йорк':'New York City'}
SYMBOLS={'EUR':'€','USD':'$','GBP':'£','TRY':'₺','THB':'฿','JPY':'¥','AED':'د.إ','GEL':'₾'}
locks=[Lock() for _ in range(32)]


@lru_cache(maxsize=256)
def resolve(place,cc):
    name=destination.norm(re.sub(r'^г\.\s*','',place.split(',')[0].strip()))
    for _,country,names in destination.cities:
        if cc and country!=cc:
            continue
        if any(destination.norm(n)==name for n in names):
            return ALIASES.get(name,names[0]).replace(' ','_'),country
    return (place.strip().title().replace(' ','_') if name.isascii() else ''),cc


def clean(raw):
    return ' '.join(unescape(re.sub('<[^>]*>','',raw)).split())


def part(block,key):
    match=re.search(r'class="[^"]*\blisting-'+key+r'\b[^"]*">(.*?)</span>',block,re.S)
    return clean(match[1]) if match else ''


def parse(html,url):
    chunks=re.split(r'<h2\b[^>]*\bid="([^"]+)"[^>]*>',html)
    for title,body in zip(chunks[1::2],chunks[2::2]):
        if title not in SECTIONS:
            continue
        for block in re.split(r'<(?:span|bdi) class="vcard"[^>]*>',body)[1:]:
            name=part(block,'name')
            if not name:
                continue
            anchor=re.search(r'<span id="([^"]+)" class="[^"]*listing-name',block)
            file=re.search(r'\[\[File:([^|\]]+\.(?:jpg|jpeg|png))\|',block,re.I)
            image=credit=''
            if file:
                filename=unescape(file[1]).replace(' ','_')
                key=hashlib.md5(filename.encode()).hexdigest()
                path=quote(filename,safe='')
                image=f'https://upload.wikimedia.org/wikipedia/commons/thumb/{key[0]}/{key[:2]}/{path}/500px-{path}'
                credit='https://commons.wikimedia.org/wiki/File:'+path
            yield SECTIONS[title],dict(name=name,address=part(block,'address'),
                url=url+'#'+(anchor[1] if anchor else title),source='Wikivoyage',
                rating=None,image=image,credit=credit,raw=part(block,'price'))


def fetch(page):
    url=BASE+quote(page,safe='/()_-')
    with urlopen(Request(url,headers={'User-Agent':'Travel33/1.0 (educational local travel planner)'}),timeout=6) as r:
        raw=r.read(8000000)
        if raw.startswith(b'\x1f\x8b'):
            raw=gzip.decompress(raw)
        return raw.decode('utf8'),r.url


@lru_cache(maxsize=48)
def load(city,hour):
    groups={k:{} for k in '123'}
    def collect(page):
        html,url=fetch(page)
        for key,card in parse(html,url):
            groups[key].setdefault(card['name'],card)
        return html
    centre=CENTRES.get(city)
    if centre:
        try:
            collect(city+'/'+centre)
        except OSError:
            pass
    if min(map(len,groups.values()))<3:
        try:
            html=collect(city)
        except OSError:
            html=''
        links=re.findall(r'href="(?:https://en.wikivoyage.org/wiki/|/wiki/|\./)([^"#?]+)"',html)
        pages=list(dict.fromkeys(unquote(p) for p in links if unquote(p).startswith(city+'/')))
        for page in pages[:3]:
            if min(map(len,groups.values()))>=3:
                break
            if page!=city+'/'+str(centre) and '..' not in page:
                try:
                    collect(page)
                except OSError:
                    continue
    return groups


def price(raw,rate):
    if raw.lower().strip(' .')in ('free','free of charge','free entry','free admission'):
        return 'Бесплатно',0
    code=rate.get('currency','')
    symbol=SYMBOLS.get(code,code)
    if not raw or not code:
        return 'Цена не указана',None
    unit='(?:'+re.escape(symbol)+'|'+code+')'
    m=re.fullmatch(r'(?:(?:doubles?(?: rooms?)? )?from )?(?:'+unit+r'\s*)?(\d+(?:[.,]\d{1,2})?)\s*(?:'+unit+r')?',raw,re.I)
    if not m or not re.search(unit,raw,re.I) or 'value' not in rate:
        return (raw if len(raw)<90 else 'Уточните цену у источника'),None
    value=Decimal(m[1].replace(',','.'))*Decimal(rate['value'])/rate['nominal']
    cents=int((value*100).quantize(Decimal(1),rounding=ROUND_HALF_UP))
    label=('от ' if 'from' in raw.lower() else '')+m[1]+' '+code
    return label+' ≈ '+f'{cents//100}'+','+f'{cents%100:02d} ₽',cents


def find(city,cc,topic):
    if not city:
        return []
    if topic in ('1','3'):
        options=sources.listings(city,cc,topic)
        if options:
            return options
    if topic=='2':
        restaurants=dining.find(city,cc)
        if restaurants:
            return restaurants
    with locks[hash(city)%len(locks)]:
        group=load(city,int(time.time()//3600))[topic]
    if not group:
        cached=json.loads(Path(__file__).with_name('backup.json').read_text(encoding='utf8'))
        group={c['name']:dict(c,source='Wikivoyage · копия') for c in cached.get(city,{}).get(topic,[])}
    rate=destination.quote(cc) if cc in destination.currencies else {}
    cards=[]
    for card in group.values():
        text,amount=price(card['raw'],rate)
        cards.append(dict(card,price=text,amount=amount))
    return sorted(cards,key=lambda x:(x['amount'] is None,not x['image']))[:20]


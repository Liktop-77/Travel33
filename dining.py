"""Restaurant Guru public city listings. No credentials or per-venue requests."""
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from threading import Lock
from urllib.parse import quote
from urllib.request import Request, urlopen
import gzip
import json
import re
import time
import unicodedata

import destination
from freeguide import field, safe

SYMBOLS={'EUR':'€','GBP':'£','USD':'$','JPY':'¥','THB':'฿','TRY':'₺','PLN':'zł',
         'CNY':'¥','INR':'₹','GEL':'₾','KRW':'₩','VND':'₫','ILS':'₪','IDR':'Rp'}
gate=Lock()
last=0


def check(text,rate):
    code=rate.get('currency')
    if not code or not text:
        return '',None
    units=[code,SYMBOLS.get(code,code)]
    marker='(?:'+'|'.join(map(re.escape,units))+')'
    number=r'(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?'
    text=' '.join(text.split())
    ceiling=text.startswith('up to ')
    parts=re.split(r'\s*[-–—]\s*',text.removeprefix('up to '))
    if len(parts)>2 or not re.search(marker,text):
        return '',None
    values=[]
    for part in parts:
        match=re.fullmatch(rf'{marker}?\s*({number})\s*{marker}?',part)
        if not match:
            return '',None
        values.append(Decimal(match[1].replace(',','')))
    if values[0]>values[-1] or values[0]<=0:
        return '',None
    label=('до ' if ceiling else '')+'–'.join(str(n).replace('.',',') for n in values)+' '+code
    if not rate.get('value'):
        return label,None
    cents=[int((n*100*Decimal(rate['value'])/rate['nominal']).quantize(Decimal(1),rounding=ROUND_HALF_UP)) for n in values]
    formatted=[f'{n//100:,}'.replace(',',chr(160))+f',{n%100:02d}' for n in cents]
    return label+' ≈ '+('до ' if ceiling else '')+'–'.join(formatted)+' ₽',cents[-1]


def canonical(value):
    return ''.join(c for c in unicodedata.normalize('NFKD',value.casefold()) if c.isalnum())


def parse(html,city,cc):
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',html,re.S):
        data=json.loads(block)
        if not isinstance(data,dict) or data.get('@type')!='CollectionPage':
            continue
        about=data.get('about',{})
        if about.get('address',{}).get('addressCountry')!=cc or canonical(about.get('name',''))!=canonical(city):
            return []
        break
    else:
        return []
    found={}
    for block in html.split('click-item card card--rest')[1:]:
        image,sep,details=block.partition('class="card__title"')
        if not sep:
            continue
        details=details[:1800]
        url=safe(field(r'href="([^"]+)"',details),['restaurantguru.com'])
        photo=safe(field(r'data-src="([^"]+)"',image),['restaurantguru.com'])
        name=field(r'title="([^"]+)"',details)
        score=field(r'card__rating-star">([0-5](?:\.\d+)?)<',details)
        votes=field(r'card__votes">([\d, ]+)',details).replace(',','').replace(' ','')
        raw=field(r'average price ([^)]{1,60})\)',details)
        if not (url and name and score and raw and photo) or Decimal(score)>5:
            continue
        found[url]=dict(name=name,source='Restaurant Guru',url=url,image=photo,
            rating=format(Decimal(score)*2,'.1f'),count=votes,raw=raw,address=city.replace('_',' '))
    return list(found.values())


@lru_cache(maxsize=32)
def load(city,cc,hour):
    global last
    slug=city.replace('_','-')
    if not re.fullmatch(r'[\w-]{1,70}',slug):
        return []
    url='https://restaurantguru.com/'+quote(slug)
    with gate:
        delay=last+1.05-time.monotonic()
        if delay>0:
            time.sleep(delay)
        last=time.monotonic()
        request=Request(url,headers={'User-Agent':'Travel33/1.0 (educational local travel planner)'})
        with urlopen(request,timeout=6) as response:
            raw=response.read(5000000)
    if raw.startswith(b'\x1f\x8b'):
        raw=gzip.decompress(raw)
    return parse(raw.decode('utf8'),city,cc)


def find(city,cc):
    try:
        entries=load(city,cc,int(time.time()//3600))
        rate=destination.quote(cc)
        cards=[]
        for entry in entries:
            price,amount=check(entry['raw'],rate)
            if price:
                cards.append(dict(entry,price='Средний чек · '+price,amount=amount))
        return sorted(cards,key=lambda c:(-Decimal(c['rating']),-int(c['count'] or 0)))
    except (OSError,ValueError,TypeError,KeyError,AttributeError,ArithmeticError,EOFError):
        return []

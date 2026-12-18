"""Read public city listings. Only the city slug leaves the application."""
from decimal import Decimal
from html import unescape
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import gzip
import json
import re
import time
from functools import lru_cache

LETTERS = dict(zip('абвгдеёжзийклмнопрстуфхцчшщъыьэюя',
    'a b v g d e e zh z i y k l m n o p r s t u f h ts ch sh sch - y - e yu ya'.split()))
ALIASES = {'москва':('msk','moskva'),'санкт-петербург':('spb','sankt-peterburg'),
    'нижний новгород':('nnovgorod','nizhniy_novgorod'),'екатеринбург':('ekaterinburg','ekaterinburg'),
    'ростов-на-дону':('rostov-na-donu','rostov-na-donu'),'сочи':('sochi','sochi')}
CITIES = {'спб':'санкт-петербург','мск':'москва','питер':'санкт-петербург',
          'saint petersburg':'санкт-петербург','moscow':'москва'}


def slug(place,hotel):
    city=place.split(',')[0].strip().lower().replace('ё','е')
    city=re.sub(r'^(?:г\.|город |г )\s*','',city)
    city=CITIES.get(city,city)
    if city in ALIASES:
        return ALIASES[city][int(hotel)]
    value=''.join(LETTERS.get(c,c) for c in city if c not in 'ьъ')
    value=re.sub(r'\s+','_' if hotel else '-',value)
    return value if re.fullmatch('[a-z][a-z_-]{0,62}',value) else ''


def field(pattern, text):
    match=re.search(pattern,text,re.I)
    return unescape(match[1]).strip() if match else ''


def safe(url,domains):
    parsed=urlsplit(url)
    return url if parsed.scheme=='https' and any(parsed.hostname==d or
        (parsed.hostname or '').endswith('.'+d) for d in domains) else ''


def hotels(html,slug):
    for text in html.split('itemprop="image"')[1:]:
        path=field(r'<a [^>]*href="([^"]+)"[^>]*itemprop="url"',text)
        if not path.startswith('/main/cities/'+slug+'/'):
            continue
        price=field(r'itemprop="priceRange" content="([^"]+)',text)
        yield dict(name=field(r'itemprop="name"[^>]*>([^<]+)',text),
            address=field(r'itemprop="streetAddress"[^>]*>([^<]+)',text),
            url='https://101hotels.com'+path,source='101Hotels',
            image=safe(field(r'src="([^"]+)"',text[:450]),['101hotelscdn.ru','101hotels.com']),
            rating=field(r'itemprop="ratingValue">([0-9.]+)',text),
            count=field(r'itemprop="reviewCount" content="(\d+)',text),
            price=price.replace('руб. средняя цена за номер','₽ за номер') or 'Уточните цену на даты поездки')


def afisha(html,slug,food):
    ratings={}
    if not food:
        for part in html.split('data-test="ITEM"')[1:]:
            path=field(r'href="([^"]+)"',part)
            ratings[path]=field(r'aria-label="Рейтинг: ([0-9.]+)"',part)
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',html,re.S):
        try:
            data=json.loads(block)
        except ValueError:
            continue
        if not isinstance(data,dict):
            continue
        items=[x.get('item') for x in data.get('itemListElement',[])] if food else data.get('@graph',[])
        for obj in items:
            if not isinstance(obj,dict) or obj.get('@type') not in ('Place','Restaurant','CafeOrCoffeeShop','BarOrPub','FoodEstablishment','FastFoodRestaurant'):
                continue
            url=safe(obj.get('url',''),['afisha.ru'])
            path=urlsplit(url).path
            if not path.startswith('/'+slug+'/'):
                continue
            image=obj.get('image') or ''
            if isinstance(image,dict):
                image=image.get('url','')
            rating=obj.get('aggregateRating') or {}
            price=obj.get('priceRange')
            yield dict(name=obj.get('name'),address=(obj.get('address') or {}).get('streetAddress',''),
                rating=rating.get('ratingValue') or ratings.get(path),count=rating.get('reviewCount'),
                source='Афиша',url=url,image=safe(image,['afisha.ru','rl0.ru']) if isinstance(image,str) else '',
                price='Средний чек · '+price if food and price else 'Цена не указана')


@lru_cache(maxsize=64)
def load(city,topic,period):
    hotel=topic=='1'
    url=('https://101hotels.com/main/cities/'+city if hotel else
         'https://www.afisha.ru/'+city+('/restaurants/' if topic=='2' else '/museum/'))
    request=Request(url,headers={'User-Agent':'Travel33/1.0 (educational local travel planner)'})
    with urlopen(request,timeout=7) as response:
        if response.url.rstrip('/')!=url.rstrip('/'):
            return []
        raw=response.read(7000000)
    if raw.startswith(b'\x1f\x8b'):
        raw=gzip.decompress(raw)
    html=raw.decode('utf8')
    results=hotels(html,city) if hotel else afisha(html,city,topic=='2')
    cards={c['url']:c for c in results if c['name']}
    def rank(c):
        return (bool(c['image']),bool(c['rating']),c['price']!='Цена не указана',
                int(c['count'] or 0)>=5,Decimal(str(c['rating'] or 0)))
    return sorted(cards.values(),key=rank,reverse=True)


def find(city,topic):
    value=slug(city,topic=='1')
    return load(value,topic,int(time.time()//3600)) if value else []

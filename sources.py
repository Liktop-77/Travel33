"""Public listings with reference prices, no reservations."""
import gzip,json,re,time
from html import unescape
from functools import lru_cache
from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import quote,urljoin,unquote,urlsplit
from urllib.request import Request,urlopen
from pathlib import Path
from datetime import date
import destination
from dining import canonical
from freeguide import safe

AIR=json.loads(Path(__file__).with_name('airports.json').read_text(encoding='utf8'))
LANDMARKS={'Milan':'Milan_Cathedral','Kazan':'Kazan_Kremlin','Sochi':'Sochi',
 'Istanbul':'Hagia_Sophia','London':'Tower_Bridge',
 'Dubai':'Burj_Khalifa','Rome':'Colosseum','Moscow':'Saint_Basil%27s_Cathedral',
 'Saint_Petersburg':'Winter_Palace','Tokyo':'Tokyo_Tower','Barcelona':'Sagrada_Família',
 'New_York_City':'Statue_of_Liberty','Berlin':'Brandenburg_Gate','Sydney':'Sydney_Opera_House'}

@lru_cache(maxsize=72)
def page(url,hour):
    req=Request(url,headers={'User-Agent':'Travel33/1.0 (educational local travel planner)'})
    with urlopen(req,timeout=7) as r:
        raw=r.read(8000000)
        if raw.startswith(b'\x1f\x8b'):
            raw=gzip.decompress(raw)
        return raw.decode('utf8')


def source(url):
    return page(url,int(time.time()//3600))


def structured(text):
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',text,re.S):
        try:
            item=json.loads(block,strict=False,parse_float=Decimal)
        except ValueError:
            continue
        if isinstance(item,dict):
            yield item


def hotels(city,cc):
    base='https://www.hotelscombined.com'
    text=source(base+'/Place/'+quote(city,safe='')+'.htm')
    for d in structured(text):
        if d.get('@type')!='Hotel':
            continue
        a=d.get('address',{})
        if canonical(a.get('addressLocality',''))!=canonical(city) or a.get('addressCountry') not in [AIR['countries'].get(cc)]+(['Türkiye (Turkey)','Türkiye'] if cc=='TR' else []):
            continue
        price=re.fullmatch(r'\$([0-9,]+)',d.get('priceRange',''))
        if price:
            yield d,price[1].replace(',',''),'USD',urljoin(base,d.get('image','')),a.get('streetAddress') or a['addressLocality']


def tickets(city,cc):
    slug=city.replace('_','-').lower()
    text=source('https://www.civitatis.com/en/'+quote(slug,safe='')+'/')
    for d in structured(text):
        if d.get('@type')!='ItemList' or urlsplit(d.get('url','')).path.rstrip('/')!='/en/'+slug:
            continue
        for row in d.get('itemListElement',[]):
            item=row.get('item',{})
            offer=item.get('offers',{})
            if not isinstance(offer,dict) or not offer.get('price') or 'InStock' not in offer.get('availability','InStock'):
                continue
            yield item,offer['price'],offer.get('priceCurrency'),item.get('image',''),city.replace('_',' ')


TICKET_PAGES={('Milan','IT'):'milan-attractions-c71749',('Paris','FR'):'things-to-do-in-paris-c66746',
 ('Istanbul','TR'):'istanbul-attractions-c79079',('Dubai','AE'):'dubai-attractions-c60005',
 ('Rome','IT'):'rome-attractions-c71631',('London','GB'):'london-attractions-c67458',
 ('Barcelona','ES'):'barcelona-attractions-c66342',('New_York_City','US'):'new-york-attractions-c260932'}


def admission(city,cc):
    slug=TICKET_PAGES.get((city,cc))
    if not slug:
        return
    for data in structured(source('https://www.tiqets.com/en/'+slug+'/')):
        for group in data.get('@graph',[]):
            for row in group.get('itemListElement',[]):
                obj=row.get('item',{})
                if not obj.get('image') or not obj.get('aggregateRating'):
                    continue
                offer=obj.get('offers',{})
                if not offer.get('price') or 'InStock' not in offer.get('availability',''):
                    continue
                obj['aggregateRating'].setdefault('bestRating',5)
                yield obj,offer['price'],offer.get('priceCurrency'),obj['image'][0]+'&w=650',city.replace('_',' ')


def listings(city,cc,topic):
    if topic=='1':
        return collect(city,cc,'HotelsCombined','hotelscombined.com',hotels)
    direct=collect(city,cc,'Tiqets','tiqets.com',admission)
    return direct+collect(city,cc,'Civitatis','civitatis.com',tickets)


def collect(city,cc,provider,domain,reader):
    hotel=reader==hotels
    cards={}
    try:
        for d,price,code,image,address in reader(city,cc):
            rating=d.get('aggregateRating') or {}
            score=Decimal(str(rating.get('ratingValue') or 0))
            scale=Decimal(str(rating.get('bestRating') or 10))
            url=safe(d.get('url',''),[domain])
            photo=safe(image,['aws-tiqets-cdn.imgix.net'] if reader==admission else [domain])
            value=Decimal(str(price))
            if not url or not photo or not 0<score<=scale or value<=0:
                continue
            key=next((k for k,v in destination.currencies.items() if v==code),cc)
            if destination.currencies.get(key)!=code:
                continue
            rate=destination.quote(key)
            amount=None
            label=('За ночь · ' if hotel else 'Билет от ' if reader==admission else 'Билет / тур · ')+str(value).replace('.',',')+' '+code
            if 'value' in rate:
                rubles=value*Decimal(rate['value'])/rate['nominal']
                amount=int((rubles*100).quantize(1,rounding=ROUND_HALF_UP))
                local=destination.quote(cc) if cc in destination.currencies else {}
                if code!=local.get('currency') and local.get('value'):
                    local_value=(rubles*local['nominal']/Decimal(local['value'])).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)
                    label=label.replace(str(value).replace('.',',')+' '+code,str(local_value).replace('.',',')+' '+local['currency'])
                label+=' ≈ '+f'{amount//100:,}'.replace(',',chr(160))+f',{amount%100:02d} ₽'
            cards[url]=dict(name=unescape(d['name']),url=url,image=photo,address=address,
                admission=reader==admission,rating=str((score*10/scale).quantize(Decimal('0.1'),rounding=ROUND_HALF_UP)),
                count=rating.get('reviewCount') or rating.get('ratingCount'),price=label,
                amount=amount,source=provider)
    except (OSError,ValueError,TypeError,KeyError,AttributeError,ArithmeticError,EOFError):
        pass
    return list(cards.values())


def airport(city,cc):
    return AIR['codes'].get(str(cc)+':'+city.replace('_',' ').lower(),'')


def flights(origin,target,start,end):
    url='https://www.aviasales.ru/routes/'+origin.lower()+'/'+target.lower()
    text=unescape(source(url))
    pairs={}
    for block in re.findall(r'\{[^{}]{0,4000}"origin_airport_iata"[^{}]{0,1200}\}',text):
        try:
            item=json.loads(block)
            if item.get('origin_airport_iata')!=origin or item.get('destination_airport_iata')!=target:
                continue
            day=date.fromisoformat(item['depart_date'])
            ret=item.get('return_date','')
            if ret:
                date.fromisoformat(ret)
            cost=int(item['price'])
            if cost<=0 or 'expected_price_currency=rub' not in block.lower():
                continue
            exact=day.isoformat()==start and (not ret or ret==end)
            pairs[day,ret,cost]=dict(outbound=day,day=day.strftime('%d.%m.%Y'),back=date.fromisoformat(ret).strftime('%d.%m.%Y') if ret else '',
                amount=cost*100,exact=exact,delta=abs((day-date.fromisoformat(start)).days))
        except (ValueError,KeyError,TypeError):
            continue
    return sorted(pairs.values(),key=lambda x:(not x['exact'],not x['back'],x['delta'],x['amount']))[:12]


def cover(city):
    title=LANDMARKS.get(city,city)
    data=json.loads(source('https://en.wikipedia.org/api/rest_v1/page/summary/'+quote(unquote(title),safe='')))
    src=data.get('thumbnail',{}).get('source','').split('?')[0]
    if '/commons/thumb/' not in src or not safe(src,['wikimedia.org']):
        return {}
    filename=src.split('/')[-2]
    return dict(image=re.sub('/330px-','/960px-',src).replace('thumb.wikimedia.org','upload.wikimedia.org'),
                small=src,credit='https://commons.wikimedia.org/wiki/File:'+filename)


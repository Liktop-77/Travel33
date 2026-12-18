"""Date-specific outbound searches and public room offers."""
from datetime import date
from functools import lru_cache
import re,time
from urllib.parse import urlsplit, parse_qs, urlencode
from threading import Semaphore
import sources
import abroad
from freeguide import safe

slots=Semaphore(2)
COUNTRIES={'RU':'russia','TR':'turkey','US':'usa','AE':'united_arab_emirates','GB':'united_kingdom'}
CITIES={'Saint_Petersburg':'st_petersburg','New_York_City':'new_york'}


def hotel_search(trip):
    city,cc=abroad.resolve(trip['place'],trip['country'])
    country=COUNTRIES.get(cc,sources.AIR['countries'].get(cc,'').lower().replace(' ','_'))
    slug=CITIES.get(city,city.lower())
    if not country or not re.fullmatch('[a-z0-9_-]+',slug) or not re.fullmatch('[a-z_]+',country):
        return ''
    period='-'.join(date.fromisoformat(trip[k]).strftime('%d.%m.%Y') for k in ('start','end'))
    return f'https://ostrovok.ru/hotel/{country}/{slug}/?dates={period}&guests=1'


def flight_search(origin,target,start,end):
    a,b=map(date.fromisoformat,(start,end))
    if a<date.today() or b<a:
        return ''
    if (b-date.today()).days>=365:
        return f'https://www.kayak.com/flights/{origin}-{target}/{start}/{end}/1adults'
    return f'https://www.aviasales.ru/search/{origin}{a:%d%m}{target}{b:%d%m}1'


READ_ROOMS="""nodes=>nodes.map(node=>{
 const el=k=>node.querySelector('[data-testid="hotel-card-'+k+'"]');
 const txt=k=>el(k)?.innerText||'';
 return {url:el('gallery-link')?.href||'',name:txt('name'),address:txt('distance-address'),
 rating:txt('rating-content')||txt('rating'),image:node.querySelector('img')?.src||'',
 price:txt('regular-price-value')||txt('price-value'),span:txt('rate-description')};
})"""


def clean_rooms(rows,url,nights):
    cards={}
    expected=urlsplit(url)
    dates=parse_qs(expected.query)['dates']
    for row in rows:
        parsed=urlsplit(row['url'])
        query=parse_qs(parsed.query)
        if (parsed.hostname!='ostrovok.ru' or not parsed.path.startswith(expected.path+'mid')
            or query.get('dates')!=dates or query.get('guests')!=['1'] or not row['name']):
            continue
        if not re.search(rf'\b{nights}\s+ноч',row['span']) or not re.search(r'\b1\s+гост',row['span']):
            continue
        value=re.fullmatch(r'([\d\s]+)₽',row['price'].strip())
        if not value:
            continue
        total=int(''.join(value[1].split()))
        rating=re.search(r'\b(10|[0-9](?:[,.]\d)?)\b',row['rating'])
        params={'dates':dates[0],'guests':'1'}
        room=query.get('room',[''])[0]
        if re.fullmatch(r'[a-zA-Z0-9_-]{1,160}',room):
            params['room']=room
        cards[parsed.path]=dict(name=row['name'],address=row['address'],
            image=safe(row['image'],['ostrovok.ru','worldota.net']),
            rating=rating[1].replace(',','.') if rating else None,
            amount=total*100,stay=True,price=f'{total:,} ₽ за весь срок'.replace(',',' '),
            url='https://ostrovok.ru'+parsed.path+'?'+urlencode(params),source='Островок')
    return list(cards.values())


@lru_cache(maxsize=24)
def rooms(url,nights,period):
    if not slots.acquire(timeout=1):
        return []
    try:
        from playwright.sync_api import sync_playwright,Error
        with sync_playwright() as pw:
            try:
                browser=pw.chromium.launch(channel='chrome',headless=True)
            except Error:
                browser=pw.chromium.launch(channel='msedge',headless=True)
            try:
                tab=browser.new_page(locale='ru-RU')
                tab.goto(url,wait_until='domcontentloaded',timeout=15000)
                cards=tab.locator('[class*="HotelCard_container"]')
                tab.locator('[data-testid="hotel-card-rate-description"]').first.wait_for(timeout=20000)
                return clean_rooms(cards.evaluate_all(READ_ROOMS),url,nights)
            finally:
                browser.close()
    except Exception as exc:
        if isinstance(exc,(ImportError,OSError)) or exc.__class__.__module__.startswith('playwright'):
            return []
        raise
    finally:
        slots.release()

"""Read the public round-trip search for one adult. No bookings."""
import base64
import re
import time
from functools import lru_cache
from threading import Lock
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, Error
import dated

lock=Lock()


def search_link(origin,target,start,end):
    def leg(a,b,day):
        return (b'\x1a\x1e\x12\x0a'+day.encode()+b'\x6a\x07\x08\x01\x12\x03'+a.encode()
                +b'\x72\x07\x08\x01\x12\x03'+b.encode())
    query=(b'\x08\x1c\x10\x02'+leg(origin,target,start)+leg(target,origin,end)
           +b'\x40\x01\x48\x01\x70\x01\x82\x01\x0b\x08'+b'\xff'*9+b'\x01\x98\x01\x01')
    return 'https://www.google.com/travel/flights/search?hl=ru&curr=RUB&tfs='+base64.urlsafe_b64encode(query).decode().rstrip('=')


def parse(text):
    lines=[' '.join(v.split()) for v in text.splitlines() if v.strip()]
    options={}
    for i,departure in enumerate(lines):
        if not re.fullmatch(r'\d\d:\d\d',departure) or i+7>=len(lines):
            continue
        sep,arrival,company,duration,path,stops=lines[i+1:i+7]
        if sep not in ('–','-') or not re.fullmatch(r'\d\d:\d\d(?:\+\d)?',arrival):
            continue
        if not re.fullmatch('[A-Z]{3}[–-][A-Z]{3}',path):
            continue
        if not re.fullmatch(r'Прямой рейс|\d+ пересад(?:ка|ки|ок)',stops):
            continue
        transfer='' if stops=='Прямой рейс' else lines[i+7]
        for j in range(i+7,min(i+16,len(lines)-1)):
            if re.match(r'^\d\d:\d\d|Цена неизвестна',lines[j]):
                break
            if lines[j+1]=='туда и обратно' and re.fullmatch(r'[\d ]+₽',lines[j]):
                price=int(lines[j][:-1].replace(' ',''))*100
                if price:
                    options[path,departure,arrival,company,price]=dict(
                        path=path,departure=departure,arrival=arrival,company=company,
                        duration=duration,stops=stops,transfer=transfer,amount=price)
                break
    return sorted(options.values(),key=lambda x:x['amount'])[:12]


@lru_cache(maxsize=24)
def fetch(url,start,end,period):
    with dated.slots, sync_playwright() as pw:
        try:
            browser=pw.chromium.launch(channel='chrome',headless=True)
        except Error:
            browser=pw.chromium.launch(channel='msedge',headless=True)
        try:
            tab=browser.new_page(locale='ru-RU')
            tab.set_default_timeout(12000)
            tab.goto(url,wait_until='domcontentloaded')
            if urlsplit(tab.url).hostname=='consent.google.com' or tab.get_by_text('Отклонить все',exact=True).first.is_visible():
                tab.get_by_text('Отклонить все',exact=True).first.click()
            tab.locator('[aria-label*="Цена за билет туда и обратно"]').first.wait_for(state='attached')
            tab.locator('[aria-label*="с отправлением туда"]').first.wait_for(state='attached')
            dates=tab.locator('[aria-label*="с отправлением туда"]').evaluate_all("els=>els.map(e=>e.getAttribute('aria-label'))")
            if not any(f'туда {start} и обратно {end}' in d for d in dates):
                return []
            return parse(tab.locator('body').inner_text())
        finally:
            browser.close()


def find(url,start,end):
    try:
        with lock:
            return fetch(url,start,end,int(time.time()//600))
    except (Error,OSError,ValueError):
        return []

def avia_rows(data,origin,target,start,end):
    from datetime import datetime
    if not isinstance(data,dict) or data.get('currency')!='rub' or not data.get('success'):
        return []
    rows=[]
    for f in data.get('data') or []:
        try:
            if (f['origin'],f['destination'])!=(origin,target):
                continue
            out,back=(datetime.fromisoformat(f[k]) for k in ('departure_at','return_at'))
            if (out.date().isoformat(),back.date().isoformat())!=(start,end):
                continue
            price,n,minutes=f['price'],int(f['transfers']),int(f['duration_to'])
            if not isinstance(price,int) or price<=0 or n<0 or minutes<=0:
                continue
            rows.append(dict(path=f"{f['origin_airport']}–{f['destination_airport']}",
                departure=out.strftime('%H:%M'),arrival='',company=f"{f['airline']} {f['flight_number']}",
                duration=f'{minutes//60} ч {minutes%60} мин',amount=price*100,
                stops='Прямой рейс' if not n else f'Пересадок · {n}',transfer=f'Обратно в {back:%H:%M}'))
        except (ValueError,TypeError,KeyError):
            continue
    return sorted(rows,key=lambda x:x['amount'])[:12]


def aviasales(origin,target,start,end):
    import os,json
    from urllib.request import Request,urlopen
    from urllib.parse import urlencode
    token=os.getenv('TRAVELPAYOUTS_TOKEN')
    if not token:
        return []
    query=urlencode(dict(origin=origin,destination=target,departure_at=start,return_at=end,
        one_way='false',market='ru',currency='rub',sorting='price',limit=30,unique='false'))
    try:
        req=Request('https://api.travelpayouts.com/aviasales/v3/prices_for_dates?'+query,
                    headers={'X-Access-Token':token})
        with urlopen(req,timeout=6) as response:
            return avia_rows(json.load(response),origin,target,start,end)
    except (OSError,ValueError,TypeError,EOFError):
        return []

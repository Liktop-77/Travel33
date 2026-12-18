"""Optional Google Places integration. Only the server reads the API key."""
import json
import os
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

BASE = 'https://places.googleapis.com/v1/'
MASK = ','.join('places.' + f for f in (
    'displayName', 'formattedAddress', 'rating', 'userRatingCount',
    'priceRange', 'priceLevel', 'googleMapsUri', 'photos', 'attributions'))


def enabled():
    return os.getenv("TRAVEL_PROVIDER") == "google" and bool(os.getenv('GOOGLE_PLACES_API_KEY', '').strip())


def api(path, body=None):
    headers = {'X-Goog-Api-Key': os.environ['GOOGLE_PLACES_API_KEY']}
    if body is not None:
        headers.update({'Content-Type':'application/json','X-Goog-FieldMask':MASK})
    data = json.dumps(body).encode() if body is not None else None
    with urlopen(Request(BASE+path, data, headers), timeout=5) as response:
        return json.load(response)


def link(url):
    return url if url and urlsplit(url).scheme == 'https' else ''


def price(place):
    values = place.get('priceRange') or {}
    parts = []
    for key in ('startPrice','endPrice'):
        amount = values.get(key)
        if amount and amount.get('currencyCode'):
            fraction = str(amount.get('nanos',0)).zfill(9).rstrip('0')
            value = str(int(amount.get('units',0))) + (','+fraction if fraction else '')
            parts.append(value+' '+amount['currencyCode'].replace('RUB','₽'))
    if parts:
        prefix = '' if len(parts)==2 else ('от ' if values.get('startPrice') else 'до ')
        return 'Цены · '+prefix+' – '.join(parts)
    return {'PRICE_LEVEL_FREE':'Бесплатно','PRICE_LEVEL_INEXPENSIVE':'Недорого',
            'PRICE_LEVEL_MODERATE':'Умеренные цены','PRICE_LEVEL_EXPENSIVE':'Дорого',
            'PRICE_LEVEL_VERY_EXPENSIVE':'Очень дорого'}.get(place.get('priceLevel'),'Цена не указана')


def find(city, topic):
    result = api('places:searchText', {'textQuery':topic+' в городе '+city,
                 'languageCode':'ru','pageSize':2})
    cards = []
    for place in result.get('places',[]):
        name = place.get('displayName',{}).get('text')
        if not name:
            continue
        photo = (place.get('photos') or [{}])[0]
        cards.append(dict(name=name,address=place.get('formattedAddress',''),
            rating=place.get('rating'),count=place.get('userRatingCount',0),
            price=price(place),url=link(place.get('googleMapsUri')),
            photo=photo.get('name'),authors=[(a.get('displayName'),link(a.get('uri')))
                for a in photo.get('authorAttributions',[])],
            sources=[(a.get('provider'),link(a.get('providerUri')))
                for a in place.get('attributions',[])]))
    return cards


def photo_url(name):
    if not re.fullmatch(r'places/[A-Za-z0-9_-]+/photos/[A-Za-z0-9_-]+',name):
        return ''
    return link(api(name+'/media?maxWidthPx=720&skipHttpRedirect=true').get('photoUri'))

import unittest, tempfile
from pathlib import Path
from app import app, db, demo, report

class Acceptance(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        old=app.config['DATABASE']
        self.addCleanup(app.config.update,DATABASE=old)
        app.config.update(DATABASE=Path(tmp.name)/'test.db')
        for _ in range(2):
            self.assertEqual(app.test_cli_runner().invoke(demo).exit_code,0)
        self.client=app.test_client()
        self.client.get('/')
        with self.client.session_transaction() as s:
            self.token=s['csrf']

    def test_examples(self):
        with app.app_context():
            c=db()
            self.assertEqual([c.execute('SELECT count(*) FROM '+n).fetchone()[0] for n in
                              ['trips','categories','expenses','route']],[2,5,15,5])
            s=report(c.execute('SELECT * FROM trips WHERE id=1').fetchone(),
                     c.execute('SELECT * FROM plan WHERE trip=1').fetchall(),
                     c.execute('SELECT * FROM expenses WHERE trip=1').fetchall(),
                     dict(c.execute('SELECT * FROM categories')))
            self.assertEqual((s['days'],s['total'],s['left'],s['avg']),(5,3500000,1500000,700000))
            self.assertEqual(s['rows'][1][1:4],(2000000,2300000,300000))
            self.assertTrue(s['rows'][4][-1])
        self.assertIn('Превышение',self.client.get('/2/plan').text)

    def test_validation(self):
        self.assertEqual(self.client.post('/1/expenses').status_code,400)
        for tab in ['expenses','route']:
            data=dict(csrf=self.token,day='2026-06-06',category='1',amount='1',comment='x',place='x',note='x')
            self.assertIn('за пределами',self.client.post('/1/'+tab,data=data).text)
        data.update(day='2026-06-05',amount='1.234')
        self.assertIn('двух знаков',self.client.post('/1/expenses',data=data).text)
        self.assertIn('15 000,00',self.client.get('/1/plan').text)
        self.assertEqual(self.client.post('/',data=dict(csrf=self.token,delete='1')).status_code,400)

    def test_reopen(self):
        self.client.post('/1/plan',data=dict(csrf=self.token,category='1',amount='20000'))
        self.client.post('/1/expenses',data=dict(csrf=self.token,day='2026-06-01',category='1',amount='0,01',comment='=1+1'))
        new=app.test_client()
        page=new.get('/1/plan').text
        self.assertIn('План превышает',page)
        self.assertIn('14 999,99',page)
        csv=new.get('/1/expenses?csv=1').text
        self.assertIn("'=1+1",csv)
        self.assertNotIn('Номер',csv)

    def test_bounds(self):
        self.assertEqual(self.client.get('/9223372036854775808/plan').status_code,404)
        for tab in ('expenses','route'):
            data=dict(csrf=self.token, day='2026-05-31',category='2',amount='1',comment='x',place='x',note='x')
            self.assertIn('за пределами',self.client.post('/1/'+tab+'?csv=1',data=data).text)
        self.assertIn('20000,00',self.client.get('/1/plan?csv=1').text)
        self.assertIn('1 600,00',self.client.get('/2/plan').text)
        with app.app_context():
            for table,count in [('expenses',15),('route',5)]:
                self.assertEqual(db().execute('SELECT count(*) FROM '+table).fetchone()[0],count)

    def test_guide_and_average(self):
        for tid,name in [(1,'Жемчужина'),(2,'Ногай')]:
            page=self.client.get(f'/{tid}/route?guide=1').text
            self.assertIn(name,page)
            self.assertEqual(page.count('class="choose"'),6)
        self.assertIn('825,00 ₽',self.client.get('/1/plan').text)
        self.client.post('/1/expenses',data=dict(csrf=self.token,day='2026-06-02',category='5',amount='0,01',comment='Тест'))
        self.assertIn('250,01 ₽',self.client.get('/1/plan').text)

    def test_places(self):
        from unittest.mock import patch
        import re
        import places
        item=dict(displayName={'text':'Кафе <тест>'},rating=4.7,userRatingCount=50,
            photos=[dict(name='places/abc/photos/def',authorAttributions=[{'displayName':'Автор'}])],
            priceRange={'startPrice':{'currencyCode':'RUB','units':'700'}})
        with patch('places.enabled',return_value=True), patch('places.api',return_value={'places':[item]}) as api:
            path='/1/recommend/2'
            self.assertEqual(self.client.post(path).status_code,400)
            html=self.client.post(path,data=dict(csrf=self.token)).text
            self.assertIn('Сочи',api.call_args.args[1]['textQuery'])
            for field in ('4.7','от 700 ₽','Автор','&lt;тест&gt;'):
                self.assertIn(field,html)
            url=re.search('src="([^"]+)"',html)[1]
            api.return_value={'photoUri':'https://example.org/photo'}
            self.assertEqual(self.client.get(url).location,'https://example.org/photo')
            self.assertEqual(self.client.get(url+'x').status_code,404)
            api.side_effect=TimeoutError()
            self.assertEqual(self.client.post(path,data=dict(csrf=self.token)).status_code,503)
        self.assertEqual(places.price({}),'Цена не указана')

    def test_itinerary(self):
        data=dict(csrf=self.token,day='2026-06-06',place='Тест',note='Обед',category='3',amount='800,19',include='yes')
        for change in ({},{'day':'2026-06-02','amount':'1.234'},{'day':'2026-06-02','category':'99'}):
            self.assertEqual(self.client.post('/1/itinerary',data=data|change).status_code,422)
        self.assertNotIn('Тест',self.client.get('/1/route').text)
        self.assertNotIn('Тест',self.client.get('/1/plan?csv=1').text)
        data['day']='2026-06-02'
        self.assertEqual(self.client.post('/1/itinerary',data=data).status_code,200)
        self.assertIn('Питание;800,19;Тест',self.client.get('/1/plan?csv=1').text)
        self.assertIn('Тест',self.client.get('/1/route').text)
        self.assertIn('15 000,00',self.client.get('/1/plan').text)
        self.assertNotIn('Тест',self.client.get('/2/plan').text)

    def test_destination(self):
        from destination import parse_rates
        self.assertIn(['Стамбул','TR'],self.client.get('/cities?q=стам').json['items'])
        self.assertEqual(self.client.get('/rate/RU').json,{'currency':'RUB'})
        self.assertEqual(self.client.get('/rate/ZZ').status_code,404)
        data=dict(csrf=self.token,title='Каникулы',place='Стамбул',country='TR',start='2027-01-30',end='2027-02-02',cap='12000')
        self.assertEqual(self.client.post('/',data=data).status_code,302)
        self.assertIn('data-cc="TR"',app.test_client().get('/3/plan').text)
        xml=b'<ValCurs Date="12.12.2026"><Valute><CharCode>TRY</CharCode><Nominal>10</Nominal><Value>16,2183</Value></Valute></ValCurs>'
        nominal,value=parse_rates(xml)[1]['TRY']
        self.assertEqual(str(value/nominal),'1.62183')

    def test_foreign(self):
        import abroad
        from unittest.mock import patch
        self.assertEqual(abroad.resolve('Милан',None),('Milan','IT'))
        self.assertEqual(abroad.resolve('Париж','FR'),('Paris','FR'))
        self.assertEqual(abroad.price('€15',dict(currency='EUR',nominal=1,value='90.1234'))[1],135185)
        self.assertIsNone(abroad.price('€10 or €15',dict(currency='EUR',nominal=1,value='90'))[1])
        with app.app_context():
            c=db()
            c.execute("UPDATE trips SET place='Милан' WHERE id=1")
            c.commit()
        with patch('sources.listings',return_value=[]), patch('dining.find',return_value=[]), patch('abroad.load',return_value={k:{} for k in '123'}), patch('destination.quote',return_value={}), patch('places.enabled',return_value=False):
            for topic in '123':
                r=self.client.post('/1/recommend/'+topic,data={'csrf':self.token})
                self.assertIn('Wikivoyage · копия',r.text)
                self.assertIn('/Milan/',r.text)

    def test_dining(self):
        import dining
        rate=dict(currency='TRY',nominal=10,value='16.2183')
        self.assertEqual(dining.check('TRY 800 - TRY 1,400',rate)[1],227056)
        self.assertEqual(dining.check('up to TRY 510',rate)[1],82713)
        self.assertIsNone(dining.check('€50',rate)[1])
        self.assertIsNone(dining.check('TRY 50',{'currency':'TRY'})[1])
        html="""<script type="application/ld+json">{"@type":"CollectionPage","about":{"name":"Milan","address":{"addressCountry":"IT"}}}</script>
        <div class="click-item card card--rest"><img data-src="https://img02.restaurantguru.com/example.jpg">
        <h2 class="card__title"><a title="Example" href="https://restaurantguru.com/example">Example</a></h2>
        <span class="card__rating-star">4.7</span><span class="card__votes">115 votes</span>
        <span title="Moderate (average price €20 - €30)"></span></div>"""
        self.assertEqual(dining.parse(html,'Milan','US'),[])
        card=dining.parse(html,'Milan','IT')[0]
        self.assertEqual((card['rating'],card['count'],card['raw']),('9.4','115','€20 - €30'))

    def test_travel_prices(self):
        import sources
        from unittest.mock import patch
        self.assertEqual(sources.airport('Milan','IT'),'MIL')
        route='{"signature":"expected_price_currency=rub","origin_airport_iata":"MOW","destination_airport_iata":"MIL","depart_date":"2027-01-01","return_date":"2027-01-06","price":15100}'
        with patch('sources.source',return_value=route):
            result=sources.flights('MOW','MIL','2027-01-01','2027-01-05')
            self.assertFalse(result[0]['exact'])
            self.assertEqual(result[0]['amount'],1510000)
            self.assertEqual(sources.flights('LED','MIL','2027-01-01','2027-01-05'),[])
        def fake(city,cc):
            yield dict(name='Тест',url='https://example.org/place',aggregateRating=dict(ratingValue='4.4',bestRating=5)), '15','USD','https://example.org/photo','Адрес'
        with patch('destination.quote',side_effect=lambda cc:dict(currency='EUR',value='100',nominal=1) if cc=='IT' else dict(currency='USD',value='80',nominal=1)):
            item=sources.collect('Milan','IT','Test','example.org',fake)[0]
            self.assertEqual(item['amount'],120000)
            self.assertIn('12,00 EUR',item['price'])
            self.assertEqual(item['rating'],'8.8')

    def test_exact_dates(self):
        import dated
        from datetime import date,timedelta
        start=date.today()+timedelta(days=12)
        end=start+timedelta(days=5)
        first,last=start.isoformat(),end.isoformat()
        url=dated.hotel_search(dict(place='Дубай',country='AE',start=first,end=last))
        period=f'{start:%d.%m.%Y}-{end:%d.%m.%Y}'
        self.assertIn(period,url)
        self.assertTrue(dated.flight_search('MOW','DXB',first,last).endswith(f'MOW{start:%d%m}DXB{end:%d%m}1'))
        self.assertFalse(dated.flight_search('MOW','DXB','2020-01-01','2020-01-02'))
        row=dict(url=url.replace('/?','/mid123/test/?')+'&room=room_54',name='Hotel',address='Dubai',image='',rating='9,1',price='12 345 ₽',span='за 5 ночей для 1 гостя')
        offer=dated.clean_rooms([row],url,5)[0]
        self.assertEqual(offer['amount'],1234500)
        self.assertIn('room=room_54',offer['url'])
        self.assertFalse(dated.clean_rooms([row],url,4))
        self.assertFalse(dated.clean_rooms([row|dict(url=row['url'].replace(period,'other'))],url,5))

    def test_air_cards(self):
        import flightcards
        from unittest.mock import patch
        from datetime import date,timedelta
        row='07:55\n–\n19:05\nOman Air\n10 ч 10 мин\nSVO–DXB\n1 пересадка\n2 ч 40 мин MCT\n51 907 ₽\nтуда и обратно\n'
        offers=flightcards.parse(row+row.replace('51 907 ₽','Цена неизвестна').replace('07:55','11:30'))
        self.assertEqual(len(offers),1)
        self.assertEqual(offers[0]['amount'],5190700)
        self.assertEqual(offers[0]['transfer'],'2 ч 40 мин MCT')
        with app.app_context():
            start=date.today()+timedelta(days=12)
            c=db()
            c.execute('UPDATE trips SET start=?,end=? WHERE id=1',(str(start),str(start+timedelta(days=5))))
            c.commit()
        data=dict(origin='MOW',target='DXB',provider='google',csrf=self.token)
        with patch('flightcards.find',return_value=offers):
            page=self.client.post('/1/flights',data=data).text
            self.assertIn('07:55',page)
            self.assertIn('data-unit="5190700"',page)
        with patch('flightcards.find',return_value=[]),patch('sources.flights',return_value=[]):
            self.assertIn('Ввести цену',self.client.post('/1/flights',data=data).text)

    def test_city_guide(self):
        import cityinfo
        from unittest.mock import patch
        self.assertIn('Что попробовать',self.client.get('/1/route?about=1').text)
        self.assertIn('утки',cityinfo.read('Пекин','CN')['food'])
        with patch('sources.source',side_effect=OSError):
            self.assertFalse(cityinfo.read('Париж','FR')['food'])

    def test_aviasales_dates(self):
        from flightcards import avia_rows
        row=dict(origin='MOW',destination='DXB',origin_airport='SVO',destination_airport='DXB',
                 departure_at='2027-01-10T12:40:00+03:00',return_at='2027-01-20T15:10:00+04:00',
                 transfers=0,duration_to=320,price=45000,airline='SU',flight_number='520')
        data=dict(success=True,currency='rub',data=[row,row|dict(destination='BJS'),row|dict(return_at='2027-01-21')])
        args=('MOW','DXB','2027-01-10','2027-01-20')
        result=avia_rows(data,*args)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['amount'],4500000)
        self.assertEqual(result[0]['departure'],'12:40')
        self.assertFalse(avia_rows(data|dict(currency='usd'),*args))

    def test_city_photos(self):
        import cityinfo
        for city,cc in cityinfo.LOCAL:
            cards=cityinfo.read(city,cc)['photos']
            self.assertEqual(len(cards),3)
            self.assertTrue(all(c['image'].startswith('https://upload.wikimedia.org/') for c in cards))
        article='<figure><img src="//upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Test.jpg/250px-Test.jpg"><figcaption id="x">Город</figcaption></figure>'
        self.assertEqual(cityinfo.gallery(article)[0]['title'],'Город')

    def test_budget_pace(self):
        import planner
        from datetime import date
        t=dict(start='2027-01-01',end='2027-01-05')
        s=dict(days=5,total=1500001,left=3499999,rows=[])
        def check(day):
            return planner.analyze(t,s,[dict(day='2027-01-01',amount=1500001)],date(2027,1,day))
        self.assertEqual(check(2)['forecast'],3750003)
        self.assertEqual(check(2)['allowance'],874999)
        self.assertEqual(check(5)['forecast'],1500001)
        self.assertIsNone(check(6)['allowance'])
        s['left']=-1
        self.assertEqual(check(3)['allowance'],0)

    def test_organizer_atomicity(self):
        path='/1/tools/save'
        self.client.post(path,data=dict(op='favorite',csrf=self.token,title='Museum',category=4))
        with app.app_context():
            c=db()
            day=c.execute('SELECT start FROM trips WHERE id=1').fetchone()[0]
            count=c.execute('SELECT count(*) FROM route').fetchone()[0]
        self.client.post(path,data=dict(op='transfer',csrf=self.token,id=1,day=day,include='on'))
        self.client.post(path,data=dict(op='compare',csrf=self.token,**{'1':'100','2':'-1'}))
        with app.app_context():
            self.assertEqual(db().execute('SELECT count(*) FROM route').fetchone()[0],count)
            self.assertEqual(db().execute('SELECT count(*) FROM alternative').fetchone()[0],0)

    def test_trip_tabs_boundaries(self):
        from datetime import date,timedelta
        from unittest.mock import patch
        with app.app_context():
            t=db().execute('SELECT * FROM trips WHERE id=1').fetchone()
        start,end=map(date.fromisoformat,(t['start'],t['end']))
        for day,active in [(start-timedelta(days=1),'future'),(start,'current'),(end,'current'),(end+timedelta(days=1),'past')]:
            with patch('planner.today',return_value=day):
                for key in ('current','future','past'):
                    html=self.client.get('/?period='+key).text
                    self.assertEqual('href="/1/plan"' in html,active==key)

    def test_route_branches(self):
        import roadmap
        from app import money
        with app.app_context():
            c=db()
            t=c.execute('SELECT * FROM trips WHERE id=2').fetchone()
            for lane,amount in [('both',100),('a',510),('b',215)]:
                rid=c.execute("INSERT INTO route VALUES(NULL,2,?,'Место','Заметка')",(t['start'],)).lastrowid
                c.execute('INSERT INTO schedule VALUES(?,?,?)',(rid,'10:00',amount))
                c.execute('INSERT INTO route_lane VALUES(?,?)',(rid,lane))
            c.commit()
            g=roadmap.graph(c,t,money)
            self.assertEqual([g['totals'][k]['value'] for k in ('a','b')],[610,315])
        self.assertEqual(self.client.post('/2/route/options',data={}).status_code,400)
        data=self.client.get('/2/route.canvas').json
        nodes={n['id'] for n in data['nodes']}
        self.assertTrue(all(e['fromNode'] in nodes and e['toNode'] in nodes for e in data['edges']))

    def test_linked_charges(self):
        def add(name,lane,price):
            return self.client.post('/1/itinerary',data=dict(csrf=self.token,day='2026-06-02',
                place=name,note=name,category='3',amount=price,include='yes',lane=lane))
        def csv():
            return self.client.get('/1/plan?csv=1').text
        self.assertEqual(add('Ошибка','x','10').status_code,422)
        for args in [('Общий','both','10'),('ВеткаА','a','7,03'),('ВеткаБ','b','23,17')]:
            self.assertEqual(add(*args).status_code,200)
        self.assertIn('ВеткаА',csv())
        self.assertNotIn('ВеткаБ',csv())
        self.client.post('/1/route/options',data=dict(csrf=self.token,a='Авто',b='Поезд',chosen='b'))
        self.assertIn('23,17;ВеткаБ',csv())
        self.assertNotIn('ВеткаА',csv())
        self.assertEqual(csv().count('Общий'),1)
        with app.app_context():
            rid=db().execute("SELECT id FROM route WHERE place='ВеткаБ'").fetchone()[0]
        self.client.post('/1/route',data=dict(csrf=self.token,delete=rid,confirm='yes'))
        self.assertNotIn('ВеткаБ',csv())
        self.assertEqual(csv().count('Общий'),1)

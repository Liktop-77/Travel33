"""Short local guides, supplemented by attributed Wikivoyage paragraphs."""
import re, json, hashlib
from pathlib import Path
from urllib.parse import unquote
from html import unescape
from urllib.parse import quote
import abroad
import sources

SPOTS=json.loads(Path(__file__).with_name('landmarks.json').read_text(encoding='utf8'))

def photo(file,title,detail):
    name=unquote(file)
    h=hashlib.md5(name.encode(),usedforsecurity=False).hexdigest()
    base=f'https://upload.wikimedia.org/wikipedia/commons/thumb/{h[0]}/{h[:2]}/{file}/'
    return dict(title=title,detail=detail,image=base+'960px-'+file,small=base+'330px-'+file,
                credit='https://commons.wikimedia.org/wiki/File:'+file)

def gallery(html):
    result=[]
    for block in re.findall(r'<figure\b.*?</figure>',html,re.S):
        pic=re.search(r'/commons/thumb/\w/\w\w/([^/"?]+\.(?:jpe?g|webp))/',block,re.I)
        caption=re.search(r'<figcaption[^>]*>(.*?)</figcaption>',block,re.S)
        if pic and caption:
            label=unescape(re.sub('<[^>]+>','',caption[1])).strip()
            if label:
                result.append(photo(pic[1],label,''))
        if len(result)==3:
            break
    return result

LOCAL={
('Sochi','RU'):(
'Чай в горах','В Уч-Дере знакомятся с традицией сочинского чаепития. К местному чаю подают варенье и выпечку.',
'Попробуйте черноморскую барабульку и хачапури по-аджарски. В горячую сырную начинку вмешивают желток и масло, затем отламывают края лепёшки.',
'Начните у Морского вокзала и пройдите вдоль моря до Зимнего театра.',
'https://dagomystea.ru/teahouses'),
('Kazan','RU'):(
'Татарское чаепитие','В татарском доме за чаем встречают гостей. На стол ставят и сытную выпечку, и сладости. В музее «Бик тәмле, бик матур» можно познакомиться с этой традицией.',
'Эчпочмак — треугольный пирожок с мясом, картофелем и луком. К чаю возьмите чак-чак из маленьких кусочков теста с мёдом.',
'Пройдите от озера Нижний Кабан по улице Каюма Насыри мимо деревянных домов Старо-Татарской слободы.',
'https://go.kzn.ru/places/dom-muzei-bik-tamle-bik-matur-1'),
('Milan','IT'):(
'Вечер на каналах','Перед ужином в Милане встречаются за аперитивом. На набережных Навильи к напитку часто предлагают небольшие закуски. Спросите, что входит в цену.',
'У ризотто по-милански золотистый цвет благодаря шафрану. К нему часто подают оссобуко — телячью голяшку, тушённую с овощами.',
'К закату пройдите от гавани Дарсена к каналу Навильо-Гранде и загляните в переулок прачек Виколо-деи-Лавандаи.',
'https://www.yesmilano.it/en/articles/risotto-alla-milanese','https://www.yesmilano.it/esplora/luoghi/quartiere-navigli'),
('Yerevan','AM'):(
'Как пекут лаваш','В Армении тонкие листы теста прикладывают к раскалённым стенкам тонира. Традицию совместной выпечки лаваша передают в семье.',
'Заверните в лаваш свежую зелень и сыр. На горячее попробуйте толму в виноградных листьях, а к кофе — гату со сладкой рассыпчатой начинкой.',
'От площади Республики пройдите по Северному проспекту к Опере и дальше к лестницам Каскада.',
'https://armenia.travel/destination/lavash-the-preparation-meaning-and-appearance-bread-as-an-expression-of-culture-in-armenia/'),
('Dubai','AE'):(
'Кофе с финиками','Арабский кофе с кардамоном подают в маленьких чашках, часто вместе с финиками. Чашку принято брать правой рукой и слегка покачать, когда больше не хочется кофе.',
'Мачбус — рис с пряностями, сушёным лаймом и мясом или рыбой. На десерт ищите лукаймат — тёплые шарики из теста с финиковым сиропом.',
'Рассмотрите ветряные башни в квартале Аль-Фахиди, затем пересеките Дубай-Крик на лодке абра к рынкам Дейры.',
'https://www.visitdubai.com/en/explore-dubai/local-culture-and-heritage','https://www.visitdubai.com/things-to-do/eat-and-drink/discover-emirati-cuisine-in-dubai'),
('Beijing','CN'):(
'Храмовые ярмарки','В дни Праздника весны в парках Пекина проходят ярмарки мяохуэй. Туда идут за уличными закусками, народными представлениями и изделиями мастеров.',
'Ломтики утки по-пекински заворачивают в тонкие блинчики с соусом и зелёным луком. Для быстрого обеда попробуйте чжацзянмянь — лапшу с густым бобовым соусом и овощами.',
'Пройдите от Барабанной башни к озёрам Шичахай по хутунам. Многие дворы жилые, поэтому любоваться ими лучше с улицы.',
'https://english.beijing.gov.cn/beijinginfo/videos/202606/t20260608_4691225.html','https://english.beijing.gov.cn/latest/news/202602/t20260218_4524489.html')
}

def paragraph(html,sections):
    for name in sections:
        part=html.partition('<h2 id="'+name+'">')[2].split('<h2 ',1)[0]
        for p in re.findall(r'<p\b[^>]*>(.*?)</p>',part,re.S):
            text=' '.join(unescape(re.sub('<[^>]+>','',p)).split())
            if len(text)>55 and '[dead link]' not in text:
                return text if len(text)<460 else text[:450].rsplit(' ',1)[0]+'…'
    return ''

def read(place,country):
    key=abroad.resolve(place,country)
    url='https://ru.wikivoyage.org/wiki/'+quote(place.split(',')[0].strip().replace(' ','_'),safe='')
    if key in LOCAL:
        title,culture,food,walk,*links=LOCAL[key]
        intro,tip,*spots=SPOTS[key[0]]
        return dict(intro=intro,tip=tip,photos=[photo(*s) for s in spots],title=title,culture=culture,food=food,walk=walk,links=links,url=url)
    try:
        html=sources.source(url)
    except (OSError,ValueError,EOFError):
        html=''
    return dict(photos=gallery(html),intro=paragraph(html,['История','География']),tip=paragraph(html,['Транспорт']),title='Культура и история',culture=paragraph(html,['Традиции','Культура','Понять']),
                food=paragraph(html,['Еда','Кухня']),walk=paragraph(html,['Достопримечательности','Чем_заняться','Районы']),
                links=[],url=url)

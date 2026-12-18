"""Launch the README example with a temporary database."""
import sys
import tempfile
from pathlib import Path
from werkzeug.serving import make_server

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import app, db, seed_demo


def prepare():
    with app.app_context():
        seed_demo()
        with db() as con:
            con.execute("INSERT INTO trips VALUES(3,'Неделя в Италии','Милан','2027-06-01','2027-06-07',10000000,NULL)")
            con.execute("INSERT INTO destinations VALUES(3,'IT')")
    client = app.test_client()
    client.get('/')
    with client.session_transaction() as session:
        token = session['csrf']
    for day, name, amount, lane, category in [
        (1, 'Перелёт', 40000, 'both', 1),
        (1, 'Отель в Милане', 35000, 'both', 2),
        (2, 'Аренда авто', 16450, 'a', 1),
        (2, 'Поезда', 11050, 'b', 1),
        (3, 'Кафе и рестораны', 10000, 'both', 3),
    ]:
        response = client.post('/3/itinerary', data=dict(
            csrf=token, day=f'2027-06-{day:02}', place=name, note=name,
            category=category, amount=amount, include='yes', lane=lane))
        if response.status_code != 200:
            raise RuntimeError(name)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        app.config['DATABASE'] = Path(folder) / 'demo.sqlite'
        prepare()
        with make_server('127.0.0.1', 0, app) as server:
            print(f'http://127.0.0.1:{server.server_port}/3/route', flush=True)
            server.serve_forever()

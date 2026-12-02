import math
import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
import oracledb

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / '.env', interpolate=False)
app = Flask(__name__, static_folder=None)


def connect():
    wallet_dir = os.getenv('DB_WALLET_DIR')
    wallet_password = os.getenv('DB_WALLET_PASSWORD')
    if wallet_dir and wallet_password:
        wallet_path = (
            str((BASE / wallet_dir).resolve())
            if not Path(wallet_dir).is_absolute()
            else wallet_dir
        )
        return oracledb.connect(
            user=os.environ['DB_USER'],
            password=os.environ['DB_PASSWORD'],
            dsn=os.getenv('DB_TNS_ALIAS', 'ecored_low'),
            config_dir=wallet_path,
            wallet_location=wallet_path,
            wallet_password=wallet_password,
        )
    return oracledb.connect(
        user=os.environ['DB_USER'],
        password=os.environ['DB_PASSWORD'],
        dsn=os.environ['DB_DSN'],
    )


def fields(data, limits):
    if not isinstance(data, dict):
        raise ValueError('Envía los datos del formulario.')
    result = {}
    for key, max_len in limits.items():
        value = data.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f'Campo obligatorio: {key}')
        value = value.strip()
        if len(value) > max_len:
            raise ValueError(f'Campo demasiado largo: {key}')
        result[key] = value
    return result


@app.errorhandler(ValueError)
def bad_request(error):
    return jsonify(error=str(error)), 400


@app.errorhandler(oracledb.Error)
def db_error(error):
    app.logger.exception('Error de Oracle: %s', error)
    code = getattr(error.args[0], 'code', None) if error.args else None
    if code == 1:
        return jsonify(error='Ya existe un registro con ese NIT.'), 409
    if code == 2291:
        return jsonify(error='La empresa seleccionada no existe.'), 400
    return (
        jsonify(
            error=(
                'No fue posible completar la operación en Oracle. Revisa la'
                ' conexión y las tablas.'
            )
        ),
        503,
    )


@app.get('/')
def index():
    return send_from_directory(BASE / 'frontend', 'index.html')


@app.get('/<any(styles.css,app.js):filename>')
def assets(filename):
    return send_from_directory(BASE / 'frontend', filename)


@app.get('/api/estado')
def status():
    with connect() as conn, conn.cursor() as cur:
        cur.execute('SELECT USER FROM DUAL')
        schema = cur.fetchone()[0]
    return jsonify(estado='ok', esquema=schema)


@app.get('/api/empresas')
def list_companies():
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            'SELECT id_empresa, nombre, nit, ciudad, sector FROM empresas ORDER'
            ' BY nombre'
        )
        rows = cur.fetchall()
    return jsonify([
        dict(id=str(i), name=n, nit=nit, city=c, sector=s)
        for i, n, nit, c, s in rows
    ])


@app.post('/api/empresas')
def add_company():
    d = fields(
        request.get_json(silent=True),
        {'name': 120, 'nit': 30, 'city': 80, 'sector': 80},
    )
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            'INSERT INTO empresas (nombre,nit,ciudad,sector) VALUES'
            ' (:name,:nit,:city,:sector)',
            d,
        )
        conn.commit()
    return jsonify(estado='creado'), 201


@app.get('/api/materiales')
def list_materials():
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            'SELECT'
            ' id_material,id_empresa,tipo_material,cantidad,unidad,ubicacion'
            ' FROM materiales ORDER BY id_material DESC'
        )
        rows = cur.fetchall()
    return jsonify([
        dict(
            id=str(i),
            company=str(c),
            type=t,
            quantity=float(q),
            unit=u,
            location=l,
        )
        for i, c, t, q, u, l in rows
    ])


@app.post('/api/materiales')
def add_material():
    data = request.get_json(silent=True)
    d = fields(data, {'company': 30, 'type': 80, 'unit': 30, 'location': 120})
    try:
        d['company'] = int(d['company'])
    except ValueError:
        raise ValueError('Selecciona una empresa válida.') from None
    quantity = data.get('quantity')
    if (
        isinstance(quantity, bool)
        or not isinstance(quantity, (int, float))
        or not math.isfinite(quantity)
        or not 0 < quantity < 1e20
    ):
        raise ValueError('Ingresa una cantidad positiva válida.')
    d['quantity'] = quantity
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            'INSERT INTO materiales'
            ' (id_empresa,tipo_material,cantidad,unidad,ubicacion) VALUES'
            ' (:company,:type,:quantity,:unit,:location)',
            d,
        )
        conn.commit()
    return jsonify(estado='creado'), 201


if __name__ == '__main__':
    for key in ('DB_USER', 'DB_PASSWORD'):
        if not os.getenv(key):
            raise RuntimeError(f'Configura {key} en .env')
    if not (os.getenv('DB_WALLET_DIR') and os.getenv('DB_WALLET_PASSWORD')) and not os.getenv('DB_DSN'):
        raise RuntimeError('Configura DB_DSN o bien DB_WALLET_DIR y DB_WALLET_PASSWORD en .env')
    app.run(host='0.0.0.0', port=5000, debug=False)
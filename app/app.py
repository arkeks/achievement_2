from flask import Flask, request, jsonify
import os
import logging
import urllib.parse
import time
import psycopg2
from psycopg2 import errors
from psycopg2.extras import RealDictCursor

app = Flask(__name__)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MAX_NUMBER = int(os.environ.get('MAX_NUMBER', '1000000'))


def _db_config_from_env():
    url = os.environ.get('DATABASE_URL')
    if url:
        p = urllib.parse.urlparse(url)
        return {
            'host': p.hostname or 'postgres',
            'port': str(p.port or 5432),
            'database': (p.path or '').lstrip('/') or 'appdb',
            'user': urllib.parse.unquote(p.username or ''),
            'password': urllib.parse.unquote(p.password or ''),
        }
    return {
        'host': os.environ.get('DB_HOST', 'postgres'),
        'port': os.environ.get('DB_PORT', '5432'),
        'database': os.environ.get('DB_NAME', 'appdb'),
        'user': os.environ.get('DB_USER', 'appuser'),
        'password': os.environ.get('DB_PASSWORD', ''),
    }


DB_CONFIG = _db_config_from_env()


def get_db_connection():
    max_retries = 5
    for attempt in range(max_retries):
        try:
            conn = psycopg2.connect(**DB_CONFIG)
            logger.info("Successfully connected to PostgreSQL")
            return conn
        except psycopg2.OperationalError as e:
            if attempt < max_retries - 1:
                logger.warning(f"Database connection failed, retrying... ({attempt + 1}/{max_retries})")
                time.sleep(5)
            else:
                logger.error(f"Failed to connect to database after {max_retries} attempts: {e}")
                raise


def init_database():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute('''
            CREATE TABLE IF NOT EXISTS processed_numbers (
                id SERIAL PRIMARY KEY,
                number INTEGER UNIQUE NOT NULL,
                result INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
        cur.close()
        conn.close()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")


@app.route('/process', methods=['POST'])
@app.route('/increment', methods=['POST'])
def increment_number():
    try:
        data = request.get_json(silent=True)

        if not data or 'number' not in data:
            return jsonify({'error': 'Missing number in request'}), 400

        number = data['number']

        # type(...) is int, а не isinstance — чтобы True/False не проходили как 1/0
        if type(number) is not int or number < 0:
            return jsonify({'error': 'Number must be a natural number (>= 0)'}), 400

        if number > MAX_NUMBER:
            return jsonify({'error': f'Number must be <= {MAX_NUMBER}'}), 400

        logger.info(f"Received number: {number}")

        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute('SELECT number FROM processed_numbers WHERE number = %s', (number,))
        if cur.fetchone():
            error_msg = f"Number {number} has already been processed"
            logger.warning(error_msg)
            cur.close()
            conn.close()
            return jsonify({'error': error_msg}), 400

        cur.execute('SELECT MAX(number) as max_number FROM processed_numbers')
        max_number_result = cur.fetchone()
        last_processed_number = (
            max_number_result[0] if max_number_result[0] is not None else None
        )

        if last_processed_number is not None and number < last_processed_number:
            error_msg = f"Number {number} is less than last processed number {last_processed_number}"
            logger.warning(error_msg)
            cur.close()
            conn.close()
            return jsonify({'error': error_msg}), 400

        result = number * 2

        try:
            cur.execute(
                'INSERT INTO processed_numbers (number, result) VALUES (%s, %s)',
                (number, result),
            )
            conn.commit()
        except errors.UniqueViolation:
            conn.rollback()
            cur.close()
            conn.close()
            return jsonify({'error': f'Number {number} has already been processed'}), 400

        cur.close()
        conn.close()

        logger.info(f"Processed {number} -> {result} (saved to DB)")

        return jsonify({
            'original_number': number,
            'result': result,
            'message': f'Successfully processed number {number} and saved to database',
        }), 200

    except Exception as e:
        logger.error(f"Error processing request: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/health', methods=['GET'])
def health_check():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute('SELECT 1')
        cur.close()
        conn.close()
        return jsonify({'status': 'healthy', 'database': 'connected'}), 200
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return jsonify({'status': 'unhealthy', 'database': 'disconnected'}), 500


@app.route('/status', methods=['GET'])
def get_status():
    try:
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)

        cur.execute('''
            SELECT COUNT(*) as total_processed,
                   MAX(number) as last_processed_number
            FROM processed_numbers
        ''')
        stats = cur.fetchone()

        cur.execute('''
            SELECT number, result, created_at
            FROM processed_numbers
            ORDER BY created_at DESC
            LIMIT 10
        ''')
        recent_numbers = cur.fetchall()

        cur.close()
        conn.close()

        return jsonify({
            'total_processed': stats['total_processed'],
            'last_processed_number': stats['last_processed_number'],
            'recent_numbers': recent_numbers,
        }), 200

    except Exception as e:
        logger.error(f"Status check failed: {e}")
        return jsonify({'error': 'Failed to get status'}), 500


@app.route('/reset', methods=['POST'])
def reset():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute('DELETE FROM processed_numbers')
        conn.commit()
        cur.close()
        conn.close()
        logger.info("Database reset successfully")
        return jsonify({'message': 'Database reset successfully'}), 200
    except Exception as e:
        logger.error(f"Reset failed: {e}")
        return jsonify({'error': 'Reset failed'}), 500


if __name__ == '__main__':
    init_database()
    port = int(os.environ.get('PORT', 8000))
    host = os.environ.get('HOST', '0.0.0.0')
    logger.info(f"Starting application on {host}:{port}")
    app.run(host=host, port=port, debug=False)

from flask import Flask, request, jsonify
from flask_cors import CORS
import math

app = Flask(__name__)
CORS(app)

# In-memory player state: { user_id: { 'ema_diff': float, 'ema_rally': float, 'games': int } }
STATE = {}
ALPHA = 0.3  # EMA smoothing

def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x))

def map_difficulty_to_params(d):
    """Map difficulty d in [0,1] → AI params."""
    ai_max_speed = 3 + d * 7           # 3..10
    reaction_delay_ms = 220 - d * 180  # 220..40
    miss_prob = 0.22 - d * 0.20        # 0.22..0.02
    return {
        'aiMaxSpeed': round(ai_max_speed, 2),
        'reactionDelayMs': round(reaction_delay_ms, 2),
        'missProb': round(max(0.0, min(0.6, miss_prob)), 3)
    }

def get_user_state(uid):
    if uid not in STATE:
        STATE[uid] = { 'ema_diff': 0.0, 'ema_rally': 0.0, 'games': 0 }
    return STATE[uid]

@app.get('/params')
def params():
    uid = request.args.get('user', '')
    st = get_user_state(uid)
    d = sigmoid(st['ema_diff'] * 0.9)
    return jsonify(map_difficulty_to_params(d))

@app.post('/event')
def event():
    data = request.get_json(force=True)
    uid = data.get('user', '')
    etype = data.get('type', '')

    if etype == 'game_over':
        p = int(data.get('player_score', 0))
        a = int(data.get('ai_score', 0))
        avg_rally = int(data.get('avg_rally', 0))

        st = get_user_state(uid)
        diff = p - a  # positive means player is stronger
        # Update EMAs
        st['ema_diff'] = (1 - ALPHA) * st['ema_diff'] + ALPHA * diff
        st['ema_rally'] = (1 - ALPHA) * st['ema_rally'] + ALPHA * avg_rally
        st['games'] += 1

        # Difficulty from ema_diff + small rally boost
        base_d = sigmoid(st['ema_diff'] * 0.9)
        rally_boost = min(0.15, st['ema_rally'] / 1000.0)
        d = max(0.0, min(1.0, base_d + rally_boost))

        return jsonify(map_difficulty_to_params(d))

    return jsonify({ 'ok': True })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000, debug=True)

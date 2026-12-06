import sqlite3
from app import app

conn = sqlite3.connect('cafe_management.db')
cur = conn.cursor()
cur.execute("INSERT OR IGNORE INTO users (name, email, password, role) VALUES (?, ?, ?, ?)", ('RewardUser', 'rewarduser@example.com', 'x', 'staff'))
row = cur.execute("SELECT id FROM users WHERE email=?", ('rewarduser@example.com',)).fetchone()
user_id = row[0]
conn.commit()
conn.close()

client = app.test_client()
with client.session_transaction() as sess:
    sess['user'] = 'RewardUser'
    sess['user_id'] = user_id
    sess['role'] = 'staff'

first = client.post('/spin-wheel', json={'reward': 'Free Coffee'})
second = client.post('/spin-wheel', json={'reward': 'Free Tea'})
print('FIRST', first.status_code, first.get_json())
print('SECOND', second.status_code, second.get_json())

conn = sqlite3.connect('cafe_management.db')
reward_id = conn.execute("SELECT id FROM customer_rewards WHERE user_id=? ORDER BY created_at DESC LIMIT 1", (user_id,)).fetchone()[0]
conn.close()
redeem = client.post(f'/reward/redeem/{reward_id}')
print('REDEEM', redeem.status_code, redeem.location)
print('DAILY_LIMIT_OK', second.get_json().get('success') is False)
print('REDEEM_OK', redeem.status_code == 302)

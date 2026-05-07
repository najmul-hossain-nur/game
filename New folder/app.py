from flask import Flask, request, jsonify, session
from flask_cors import CORS
import json
import os
from datetime import datetime
import secrets

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
CORS(app)

# ডেটা ফাইল
DATA_FILE = "users_data.json"
DEPOSITS_FILE = "deposits.json"
ADMIN_FILE = "admin.json"

def load_users():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_users(users):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(users, f, ensure_ascii=False, indent=2)

def load_deposits():
    if os.path.exists(DEPOSITS_FILE):
        with open(DEPOSITS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []

def save_deposits(deposits):
    with open(DEPOSITS_FILE, 'w', encoding='utf-8') as f:
        json.dump(deposits, f, ensure_ascii=False, indent=2)

def load_admin():
    if os.path.exists(ADMIN_FILE):
        with open(ADMIN_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"username": "admin", "password": "admin123"}

def load_user(username):
    users = load_users()
    return users.get(username)

# সাইনআপ এপিআই
@app.route('/api/signup', methods=['POST'])
def signup():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    name = data.get('name', '').strip()
    
    if not username or not password or not name:
        return jsonify({'success': False, 'message': 'সব তথ্য প্রয়োজন'}), 400
    
    users = load_users()
    
    if username in users:
        return jsonify({'success': False, 'message': 'এই ইউজারনেম ইতিমধ্যে ব্যবহৃত হয়েছে'}), 400
    
    # নতুন ইউজার তৈরি করুন
    users[username] = {
        'password': password,
        'name': name,
        'balance': 0,
        'bonus_balance': 0,
        'created_at': datetime.now().isoformat(),
        'total_won': 0,
        'check_in_streak': 0,
        'referrals': 0,
        'status': 'active'
    }
    
    save_users(users)
    
    return jsonify({
        'success': True,
        'message': 'একাউন্ট তৈরি সফল',
        'user': {
            'username': username,
            'name': name,
            'balance': 0
        }
    })

# লগইন এপিআই
@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    
    if not username or not password:
        return jsonify({'success': False, 'message': 'ইউজারনেম এবং পাসওয়ার্ড প্রয়োজন'}), 400
    
    user = load_user(username)
    
    if not user or user['password'] != password:
        return jsonify({'success': False, 'message': 'ভুল ইউজারনেম বা পাসওয়ার্ড'}), 400
    
    if user.get('status') == 'deleted':
        return jsonify({'success': False, 'message': 'এই অ্যাকাউন্ট মুছে ফেলা হয়েছে'}), 400
    
    session['username'] = username
    
    return jsonify({
        'success': True,
        'message': 'লগইন সফল',
        'user': {
            'username': username,
            'name': user['name'],
            'balance': user['balance'],
            'bonus_balance': user['bonus_balance']
        }
    })

# প্রোফাইল তথ্য পান
@app.route('/api/profile', methods=['GET'])
def get_profile():
    username = session.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': 'লগইন প্রয়োজন'}), 401
    
    user = load_user(username)
    
    if not user:
        return jsonify({'success': False, 'message': 'ইউজার পাওয়া যায়নি'}), 404
    
    return jsonify({
        'success': True,
        'user': {
            'username': username,
            'name': user['name'],
            'balance': user['balance'],
            'bonus_balance': user['bonus_balance'],
            'total_won': user['total_won'],
            'check_in_streak': user['check_in_streak'],
            'referrals': user['referrals']
        }
    })

# ডিপোজিট করুন (পেন্ডিং)
@app.route('/api/deposit', methods=['POST'])
def deposit():
    username = session.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': 'লগইন প্রয়োজন'}), 401
    
    data = request.json
    amount = data.get('amount', 0)
    provider = data.get('provider', '')
    phone = data.get('phone', '')
    
    if amount <= 0:
        return jsonify({'success': False, 'message': 'বৈধ পরিমাণ প্রয়োজন'}), 400
    
    users = load_users()
    user = users[username]
    
    # ডিপোজিট রিকোয়েস্ট সংরক্ষণ করুন (পেন্ডিং)
    tx_id = f"TX{int(datetime.now().timestamp())}{secrets.token_hex(4)}"
    
    deposits = load_deposits()
    deposits.append({
        'tx_id': tx_id,
        'username': username,
        'amount': amount,
        'provider': provider,
        'phone': phone,
        'status': 'pending',
        'created_at': datetime.now().isoformat(),
        'confirmed_at': None
    })
    
    save_deposits(deposits)
    
    return jsonify({
        'success': True,
        'message': 'ডিপোজিট রিকোয়েস্ট পাঠানো হয়েছে। অ্যাডমিন কনফার্ম করছে...',
        'tx_id': tx_id,
        'status': 'pending'
    })

# ডিপোজিট কনফার্ম (অ্যাডমিন)
@app.route('/api/confirm-deposit', methods=['POST'])
def confirm_deposit():
    admin_user = session.get('admin_username')
    
    if not admin_user:
        return jsonify({'success': False, 'message': 'অ্যাডমিন লগইন প্রয়োজন'}), 401
    
    data = request.json
    tx_id = data.get('tx_id')
    
    deposits = load_deposits()
    deposit = next((d for d in deposits if d['tx_id'] == tx_id), None)
    
    if not deposit:
        return jsonify({'success': False, 'message': 'ডিপোজিট খুঁজে পাওয়া যায়নি'}), 404
    
    if deposit['status'] != 'pending':
        return jsonify({'success': False, 'message': 'এই ডিপোজিট পেন্ডিং নয়'}), 400
    
    # ডিপোজিট কনফার্ম করুন
    users = load_users()
    user = users[deposit['username']]
    
    bonus = deposit['amount'] * 2 if user['balance'] == 0 else deposit['amount'] * 0.5
    bonus = min(bonus, 5000)
    
    user['balance'] += deposit['amount']
    user['bonus_balance'] += bonus
    
    save_users(users)
    
    # ডিপোজিট স্ট্যাটাস আপডেট করুন
    deposit['status'] = 'confirmed'
    deposit['confirmed_at'] = datetime.now().isoformat()
    save_deposits(deposits)
    
    # অ্যাকাউন্ট অটোমেটিক্যালি ডিলিট করুন
    user['status'] = 'deleted'
    user['balance'] = 0
    user['bonus_balance'] = 0
    save_users(users)
    
    return jsonify({
        'success': True,
        'message': 'ডিপোজিট কনফার্ম হয়েছে - অ্যাকাউন্ট অটোমেটিক ডিলিট হয়েছে',
        'bonus': bonus,
        'account_deleted': True
    })

# অ্যাডমিন লগইন
@app.route('/api/admin-login', methods=['POST'])
def admin_login():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    
    admin = load_admin()
    
    if username != admin['username'] or password != admin['password']:
        return jsonify({'success': False, 'message': 'অ্যাডমিন লগইন ব্যর্থ'}), 400
    
    session['admin_username'] = username
    
    return jsonify({
        'success': True,
        'message': 'অ্যাডমিন লগইন সফল'
    })

# পেন্ডিং ডিপোজিট পান
@app.route('/api/pending-deposits', methods=['GET'])
def get_pending_deposits():
    admin_user = session.get('admin_username')
    
    if not admin_user:
        return jsonify({'success': False, 'message': 'অ্যাডমিন লগইন প্রয়োজন'}), 401
    
    deposits = load_deposits()
    pending = [d for d in deposits if d['status'] == 'pending']
    
    return jsonify({
        'success': True,
        'deposits': pending
    })

# সব ইউজার পান (অ্যাডমিন)
@app.route('/api/all-users', methods=['GET'])
def get_all_users():
    admin_user = session.get('admin_username')
    
    if not admin_user:
        return jsonify({'success': False, 'message': 'অ্যাডমিন লগইন প্রয়োজন'}), 401
    
    users = load_users()
    user_list = []
    
    for username, user in users.items():
        user_list.append({
            'username': username,
            'name': user['name'],
            'balance': user['balance'],
            'created_at': user['created_at'],
            'status': user.get('status', 'active')
        })
    
    return jsonify({
        'success': True,
        'users': user_list
    })

# অ্যাকাউন্ট ডিলিট করুন (অ্যাডমিন)
@app.route('/api/delete-account', methods=['POST'])
def delete_account():
    admin_user = session.get('admin_username')
    
    if not admin_user:
        return jsonify({'success': False, 'message': 'অ্যাডমিন লগইন প্রয়োজন'}), 401
    
    data = request.json
    username = data.get('username', '').strip()
    
    users = load_users()
    
    if username not in users:
        return jsonify({'success': False, 'message': 'ইউজার পাওয়া যায়নি'}), 404
    
    # অ্যাকাউন্ট মুছে ফেলুন
    users[username]['status'] = 'deleted'
    users[username]['balance'] = 0
    users[username]['bonus_balance'] = 0
    
    save_users(users)
    
    return jsonify({
        'success': True,
        'message': 'অ্যাকাউন্ট সফলভাবে মুছে ফেলা হয়েছে'
    })

# লগআউট
@app.route('/api/logout', methods=['POST'])
def logout():
    session.pop('username', None)
    session.pop('admin_username', None)
    return jsonify({'success': True, 'message': 'লগআউট সফল'})

# চেক-ইন
@app.route('/api/checkin', methods=['POST'])
def checkin():
    username = session.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': 'লগইন প্রয়োজন'}), 401
    
    users = load_users()
    user = users[username]
    
    user['check_in_streak'] += 1
    user['bonus_balance'] += 50
    
    save_users(users)
    
    return jsonify({
        'success': True,
        'message': 'চেক-ইন সফল',
        'streak': user['check_in_streak'],
        'bonus': 50
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000)

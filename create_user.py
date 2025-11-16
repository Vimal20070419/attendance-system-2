from pymongo import MongoClient

client = MongoClient('mongodb://localhost:27017/')
db = client['sentinel_db']
db.users.insert_one({'username': 'admin', 'password': 'admin'})
print('User created')

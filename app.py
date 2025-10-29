from flask import Flask, render_template, request, redirect, url_for, jsonify
from flask_sqlalchemy import SQLAlchemy 
from datetime import datetime, timedelta
from flask_jwt_extended import JWTManager, create_access_token, jwt_required,create_refresh_token
import os 
from faker import Faker
from datetime import datetime 
import time 
import tracemalloc
from flask_caching import Cache 


app = Flask(__name__)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

db_path = os.path.join(BASE_DIR, "blog.db")

app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'

db = SQLAlchemy(app)
app.config['JWT_SECRET_KEY'] = os.environ.get('JWT_SECRET_KEY', 'dev-secret-key')
app.config['CACHE_TYPE'] = 'RedisCache'
app.config['CACHE_REDIS_HOST'] = "127.0.0.1"
app.config['CACHE_REDIS_PORT'] = 6379
app.config['CACHE_REDIS_DB'] = 0 
app.config['CACHE_REDIS_URL'] = 'redis://127.0.0.1:6379/0'
jwt = JWTManager(app)
faker = Faker()
cache = Cache(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key = True)
    username = db.Column(db.String(50), unique = True, nullable = False)
    password = db.Column(db.String(50), nullable= False)

class Blogpost(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(50))
    subtitle = db.Column(db.String(50))
    author = db.Column(db.String(20))
    date_posted = db.Column(db.DateTime)
    content = db.Column(db.Text)

@app.route('/')
def index():
    posts = Blogpost.query.order_by(Blogpost.date_posted.desc()).all()
    return render_template('index.html', posts=posts)

@app.route("/login", methods=["POST"])
def login():
    username = request.form.get("username")
    password = request.form.get("password")

    user = User.query.filter_by(username=username, password=password).first()
    if not user:
        return jsonify({"msg": "Bad username or password"}), 401

    access_token = create_access_token(identity=username, expires_delta=timedelta(hours=1))
    refresh_token = create_refresh_token(identity=username)
    
    return jsonify(access_token=access_token, refresh_token=refresh_token), 200

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/post/<int:post_id>')
def post(post_id):
    post = Blogpost.query.filter_by(id=post_id).one()
    return render_template('post.html', post=post)

@app.route('/add')
def add():
    return render_template('add.html')

@app.route('/delete')
def delete():
    posts = Blogpost.query.order_by(Blogpost.date_posted.desc()).all()
    return render_template('delete.html', posts=posts)

@app.route('/addpost', methods=['POST'])
def addpost():
    title = request.form['title']
    subtitle = request.form['subtitle']
    author = request.form['author']
    content = request.form['content']

    post = Blogpost(title=title, subtitle=subtitle, author=author, content=content, date_posted=datetime.now())

    db.session.add(post)
    db.session.commit()

    return redirect(url_for('index'))

@app.route('/deletepost', methods=['DELETE','POST'])
def deletepost():
    post_id = request.form.get("post_id")

    post = Blogpost.query.filter_by(id=post_id).first()

    db.session.delete(post)
    db.session.commit()
    
    return redirect(url_for('index'))

@app.route('/populate', methods = ["POST"])
@jwt_required()
def populate_database():
    tracemalloc.start()
    start_time = time.time()
    try:
        posts = [
            Blogpost(
                title = faker.sentence(nb_words=6),
                subtitle = faker.sentence(nb_words=10),
                author = faker.name(),
                content = faker.paragraph(nb_sentences=5),
                date_posted = faker.date_time_this_year()
            )
            for _ in range(1000)
        ]
        db.session.bulk_save_objects(posts)
        db.session.commit()
        end_time = time.time()
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        return jsonify({
            'msg': " Successfully populated the database",
            "execution_time":f"{end_time-start_time:.6f} seconds",
            "current_memory_usage":f"{current/1024:.2f} KB",
            'peak_memory_usage':f"{peak/1024:.2f} KB"
        })
    except Exception as  e:
        return jsonify({"error":str(e)}), 500

@app.route("/view_without_cache", methods = ['GET'])
@jwt_required()
def view_posts_without_cache():
    tracemalloc.start()
    start_time = time.time()
    try:
        page = int(request.args.get('page',1))
        per_page = int(request.args.get('per_page', 10))
        posts_query = Blogpost.query.with_entities(Blogpost.id, Blogpost.title, Blogpost.date_posted).order_by(Blogpost.date_posted.desc()).paginate(page=page, per_page=per_page)
        posts = [{
            "id":post.id,
            "title": post.title,
            "date_posted":post.date_posted.strftime('%Y %m %d %H:%M:%S')
        }
        for post in posts_query.items
        ]
        end_time = time.time()
        current, peak = tracemalloc.get_traced_memory()
        return jsonify({
            "execution_time":f'{end_time-start_time:.6f} seconds',
            "current_memory_usage":f'{current/1024}',
            "peak_memory_usage":f'{peak/1024:.2f} KB',
            "total_posts":len(posts),
            "data":list(posts)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
@app.route("/view", methods = ['GET'])
@cache.cached(query_string=True)
@jwt_required()
def view_posts():
    tracemalloc.start()
    start_time = time.time()
    try:
        page = int(request.args.get('page',1))
        per_page = int(request.args.get('per_page', 10))
        posts_query = Blogpost.query.with_entities(Blogpost.id, Blogpost.title, Blogpost.date_posted).order_by(Blogpost.date_posted.desc()).paginate(page=page, per_page=per_page)
        posts = [{
            "id":post.id,
            "title": post.title,
            "date_posted":post.date_posted.strftime('%Y %m %d %H:%M:%S')
        }
        for post in posts_query.items
        ]
        end_time = time.time()
        current, peak = tracemalloc.get_traced_memory()
        return jsonify({
            "execution_time":f'{end_time-start_time:.6f} seconds',
            "current_memory_usage":f'{current/1024}',
            "peak_memory_usage":f'{peak/1024:.2f} KB',
            "total_posts":len(posts),
            "data":list(posts)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

with app.app_context():
    db.create_all()
    if not User.query.filter_by(username="admin").first():
        db.session.add(User(username="admin", password="password"))
        db.session.commit()
        
if __name__ == '__main__':
    app.run(debug=True)